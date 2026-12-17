# Kiểm soát trạng thái khi pause, đổi scene và kết thúc phiên chơi

> **Chương:** Hệ thống gameplay  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; quản lý scene, GameObject và prefab, viết hành vi C# với `MonoBehaviour`, kết hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

Trong một màn chơi, người chơi bấm **Pause** giữa lúc nhân vật đang chạy, sau đó chọn **Restart**. Nếu chỉ đặt `Time.timeScale = 0` mà không quản lý trạng thái, màn chơi mới có thể tiếp tục bị đóng băng. Nếu hai nút cùng gọi tải scene, game có thể phát sinh yêu cầu chuyển cảnh trùng. Nếu cổng chiến thắng và sát thương chí mạng cùng được xử lý gần nhau, màn hình thắng và thua có thể cùng xuất hiện.

Giải pháp là xác định **một nguồn trạng thái phiên chơi** và quy tắc chuyển trạng thái rõ ràng. Bài này xây dựng ví dụ Unity có bốn trạng thái **Playing**, **Paused**, **Transitioning** và **Finished**, cùng một manager tồn tại khi đổi scene. Hệ thống tách biệt trạng thái gameplay, thời gian mô phỏng, UI và dữ liệu cần giữ lại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng sơ đồ chuyển trạng thái cho một phiên chơi, tránh pause/resume/finish/đổi scene cùng tác động không kiểm soát.
2. Hiểu chính xác `Time.timeScale = 0` dừng những gì và **không dừng** những gì.
3. Cho menu pause tiếp tục nhận input và chạy animation bằng **unscaled time**.
4. Dùng `SceneManager.LoadSceneAsync` để chuyển scene có kiểm soát, chặn yêu cầu trùng và tránh kẹt timeScale.
5. Dùng `DontDestroyOnLoad` đúng vòng đời, không tạo nhiều instance manager hoặc giữ reference tới object scene cũ.
6. Bảo đảm kết quả thắng/thua chỉ được chấp nhận **một lần**, không cho tiếp tục cộng điểm hay nhận sát thương sau khi kết thúc.
7. Phân biệt dữ liệu giữ giữa scene, trạng thái UI tạm thời và dữ liệu cần ghi xuống ổ lưu.
8. Kiểm thử pause, đổi scene, restart và kết thúc phiên bằng ma trận tình huống có thể lặp lại.

## 2. Chọn một mô hình trạng thái duy nhất

### 2.1. Các trạng thái và quyền thực hiện hành động

| Trạng thái | Ý nghĩa | Cho phép | Không cho phép |
| --- | --- | --- | --- |
| **Playing** | Gameplay đang hoạt động. | Nhận input chơi, cộng điểm, sát thương, pause, finish, đổi scene. | Không tự hiển thị menu kết thúc. |
| **Paused** | Người chơi chủ động tạm dừng. | Resume, restart hoặc chọn scene khác. | Tiếp tục xử lý tương tác gameplay và nhận sát thương mới. |
| **Transitioning** | Đang yêu cầu tải scene khác. | Hiển thị loading UI, chờ kết quả tải. | Pause, finish, tải scene lần thứ hai, ghi thêm kết quả gameplay. |
| **Finished** | Phiên đã có kết quả thắng hoặc thua. | Xem kết quả, restart, chuyển level/menu. | Cộng điểm, nhận sát thương, phát kết quả lần hai hoặc resume như đang pause. |

Mô hình **Finished khác Paused**: cả hai có thể dùng `timeScale = 0`, nhưng người chơi ở Finished không được bấm Resume để tiếp tục chạy từ trạng thái đã thắng/thua.

```mermaid
stateDiagram-v2
    [*] --> Playing
    Playing --> Paused: Pause
    Paused --> Playing: Resume
    Playing --> Finished: Win / Lose
    Playing --> Transitioning: Đổi scene
    Paused --> Transitioning: Restart / Menu
    Finished --> Transitioning: Restart / Next
    Transitioning --> Playing: Scene sẵn sàng
    Transitioning --> Paused: Tải lỗi, trở về Paused
    Transitioning --> Finished: Tải lỗi, trở về Finished
    Transitioning --> Playing: Tải lỗi, trở về Playing
```

**Một yêu cầu không hợp lệ phải được từ chối mà không gây tác dụng phụ.** Ví dụ bấm Pause hai lần khi đã Paused không được ghi đè giá trị `timeScale` cần phục hồi. Gọi Finish hai lần không được cộng thưởng hoặc mở hai cửa sổ kết quả.

### 2.2. Trạng thái không đồng nghĩa Time.timeScale

`Time.timeScale` là hệ số thời gian của Unity; nó **không biểu diễn đầy đủ** người chơi đang ở màn hình kết quả hay đang đổi scene. Nếu nhiều script dùng biểu thức `Time.timeScale == 0` để đoán “đã pause”, chúng sẽ không phân biệt được:

- Người chơi mở pause menu;
- Game vừa kết thúc;
- Game đang tải scene trong khi gameplay bị đóng băng;
- Một cơ chế slow-motion cố ý đặt timeScale nhỏ hơn 1.

Do đó, **phase enum là nguồn quyết định quyền gameplay**; `timeScale` chỉ là một công cụ thực thi chính sách thời gian tương ứng.

### 2.3. Ai được phép chuyển trạng thái?

Hệ thống minh họa đặt quyền chuyển phase tại **`GameSessionManager`**. UI và các component khác chỉ **gửi yêu cầu**:

- Pause Button → `TryPause()`;
- Resume Button → `TryResume()`;
- Trigger cổng đích → `TryFinish(true)`;
- Health giảm về 0 → `TryFinish(false)`;
- Restart/Next Button → `RequestScene(...)`.

Không để mỗi UI Button tự viết `Time.timeScale = 1` hoặc mỗi object tự gọi `SceneManager.LoadScene`. Những quyết định phân tán dễ tạo xung đột về thời gian và kết quả.

## 3. Pause đúng nghĩa trong Unity

### 3.1. Time.timeScale = 0 tác động ra sao?

| Hoạt động | Khi `Time.timeScale = 0` | Điều cần xử lý |
| --- | --- | --- |
| `Time.deltaTime` | Gần như bằng 0. | Gameplay nhân deltaTime thường đứng yên. |
| `FixedUpdate` / physics thông thường | Không tiếp tục thực hiện các bước mô phỏng theo nhịp scaled-time. | Không được coi Update là bị dừng; nếu có physics mô phỏng thủ công, cần chính sách riêng. |
| `Update` và input/UI | **Vẫn có thể được gọi**. | Script gameplay phải kiểm tra phase, không dựa hoàn toàn vào timeScale. |
| `WaitForSeconds` | Chờ theo scaled-time nên không tiến triển trong pause. | Dùng `WaitForSecondsRealtime` cho menu/timeout phải chạy khi pause. |
| `Time.unscaledDeltaTime` | Vẫn biểu diễn thời gian thực giữa frame. | Dùng cho animation/timer UI không phụ thuộc pause. |
| `Animator` | Tùy **Animator Update Mode** và cấu hình. | UI Animator cần `Unscaled Time` nếu vẫn phải chạy. |
| `AudioSource` / DSP audio | Không mặc nhiên tắt toàn bộ âm thanh. | Thiết kế riêng tạm dừng nhạc/SFX/mixer. |
| `Task.Delay` hoặc tác vụ mạng | Không tự bị hủy bởi timeScale. | Quản lý cancellation, lifetime và kết quả trả về muộn. |
| `SceneManager.LoadSceneAsync` | Không phải coroutine dựa trên `WaitForSeconds`. | Có thể tiến hành tải khi gameplay được đóng băng; loading UI dùng thời gian unscaled. |

**Ví dụ:** một `MonoBehaviour.Update` vẫn được gọi lúc pause. Nếu nó đọc `InputAction` và trực tiếp cộng score khi nhấn nút, `timeScale = 0` **không ngăn** hành vi đó. Cần kiểm tra `GameSessionManager.Instance.Phase == SessionPhase.Playing` trước khi xử lý gameplay.

### 3.2. Hai đồng hồ cần phân biệt

```csharp
// Trong một MonoBehaviour UI:
private float elapsed;

private void Update()
{
    // Menu vẫn tự cập nhật khi gameplay đang pause.
    elapsed += Time.unscaledDeltaTime;
}
```

Trường hợp cần chờ:

```csharp
// Trong một coroutine UI:
yield return new WaitForSecondsRealtime(0.5f);

// Đối chiếu: WaitForSeconds(0.5f) dùng scaled time.
```

Nếu gameplay dùng slow motion `Time.timeScale = 0.25f`, khi tạm pause rồi resume bạn có thể cần khôi phục **0,25**, không cố định 1. Trong code mẫu, manager nhớ `timeScaleBeforePause` cho Resume. **Riêng khi chuyển sang level mới**, ví dụ chủ động đặt timeScale về **1** để level mới không thừa hưởng tốc độ của level cũ.

### 3.3. UI, Input System và âm thanh

- **UI Buttons** và EventSystem thường vẫn có thể nhận click ở timeScale 0, miễn input actions/UI input module vẫn được bật. Với Input System mới, kiểm tra `InputSystemUIInputModule` và action map cho menu.
- **Animator của menu**: chọn **Unscaled Time** nếu transition/fade vẫn phải chạy lúc pause. Không dùng animator gameplay để làm đồng hồ cho menu.
- **Audio**: `AudioListener.pause = true` là một lựa chọn tạm dừng nhiều audio sources; một số âm UI có thể dùng `AudioSource.ignoreListenerPause`. Audio Mixer snapshots là cách khác để giảm/duck tiếng gameplay. Nếu tự thay trạng thái audio, phải **lưu và khôi phục** theo chính sách, không giả định `Time.timeScale` sẽ làm thay.
- **Cursor**: với game điều khiển chuột để quay camera, pause menu thường cần hiện và mở khóa con trỏ; Resume phải khóa lại khi phù hợp. Đây là UX riêng, không phải hiệu ứng tự động của timeScale.

Trong thí nghiệm chính, chỉ manager điều khiển `Time.timeScale`; phần audio/cursor là **tùy chọn cần tích hợp theo từng dự án** để tránh một ví dụ nhỏ tự tắt mọi hệ thống UI.

## 4. Đổi scene: một yêu cầu, một quá trình chuyển tiếp

### 4.1. LoadSceneAsync và lỗi chồng yêu cầu

Một đoạn code gọi `SceneManager.LoadScene("Level02")` từ nhiều button hoặc callback có thể khiến màn chơi chuyển đi khi tác vụ khác còn dang dở. Với scene lớn, nên có một **đường chuyển scene duy nhất**, từ chối yêu cầu thứ hai khi đang Transitioning.

Quy trình:

1. Kiểm tra scene đích có trong **Build Settings/Build Profiles Scene List** tương thích phiên bản Unity.
2. Kiểm tra phase không phải Transitioning.
3. Đặt phase **Transitioning** và đóng băng gameplay cũ.
4. Gọi `SceneManager.LoadSceneAsync(sceneName, LoadSceneMode.Single)` từ manager không bị hủy khi đổi scene.
5. Chờ operation hoàn tất; khi scene mới đã sẵn sàng, khởi tạo trạng thái phiên mới/tiếp tục theo chính sách và đặt `Time.timeScale = 1`.
6. Nếu không khởi tạo được operation, khôi phục phase/timeScale trước đó và báo lỗi.

**Đừng dùng `WaitForSeconds` để “đợi scene” khi timeScale đang 0.** Chờ `AsyncOperation` của Unity, hoặc coroutine `while (!operation.isDone) yield return null` như ví dụ.

### 4.2. Ý nghĩa Single và Additive

| Load mode | Hành vi | Trách nhiệm |
| --- | --- | --- |
| `LoadSceneMode.Single` | Chuyển sang scene mới và unload các scene hiện hành theo quy tắc Unity, giữ object `DontDestroyOnLoad`. | Dọn event/reference tới scene cũ; khởi tạo scene mới. |
| `LoadSceneMode.Additive` | Tải thêm scene mà không tự bỏ scene cũ. | Chủ động quản lý `UnloadSceneAsync`, active scene và tài nguyên. |

Bài dùng **Single** để minh họa vòng đời dễ kiểm soát. Với game chia scene thành menu/gameplay/lighting additively, cần state machine tương tự nhưng có kế hoạch rõ về scene nào sở hữu camera, Player, HUD và object dùng chung.

### 4.3. Persistent manager khác persistent scene data

`DontDestroyOnLoad(gameObject)` giữ **GameObject có manager** sống khi `LoadSceneMode.Single`. Nó không tự làm các reference trong manager trỏ tới object ở scene mới.

Ví dụ: một field serialized trong manager trỏ tới HUD của Level01. Sau khi chuyển Level02, HUD cũ bị Destroy, reference có thể thành **Missing**. Vì vậy:

- Manager giữ **data nguyên thủy**, quy tắc phiên và service có vòng đời dài.
- HUD, Enemy, Level Exit và Collider thuộc **scene**, subscribe vào manager khi tồn tại.
- Khi scene unload, component scene **unsubscribe/cancel/cleanup**.
- Scene mới tạo HUD và đăng ký vào manager tương ứng.
- Nếu cần tham chiếu tới Player mới spawn, truyền reference qua hệ thống setup/spawn; tránh `GameObject.Find("Player")` dựa vào tên dễ trùng.

### 4.4. Không chấp nhận kết quả bất đồng bộ từ scene cũ

`SceneManager.LoadSceneAsync` không phải công việc bất đồng bộ duy nhất. Một scene có thể đang tải ảnh, gọi mạng, đọc save hoặc chạy Task khi người chơi rời đi.

Khi scene cũ bị unload:

- `OnDestroy`/`OnDisable` của object scene yêu cầu hủy coroutine, task hoặc đăng ký event theo ownership.
- Kết quả trả về muộn phải kiểm tra **lifetime hoặc generation ID**, không áp lên Player/HUD ở scene mới chỉ vì callback vẫn tồn tại.
- Mỗi `Addressables` handle, `UnityWebRequest`, event listener hoặc prefab instance phải có đường giải phóng đúng API.
- Đừng ngắt công việc thực sự thuộc manager toàn cục chỉ vì một panel con đóng; phân định **chủ sở hữu công việc** trước.

**Một manager sống lâu không có nghĩa mọi callback mà nó đăng ký phải sống lâu.** Cần rõ ràng việc đăng ký/hủy đăng ký, nhất là khi dùng `SceneManager.sceneLoaded` hoặc event trong C#.

## 5. Kết thúc phiên: thắng và thua phải độc quyền

Một game có thể phát sinh hai sự kiện gần nhau:

- Nhân vật vào `GoalTrigger` → yêu cầu thắng;
- Một viên đạn chạm nhân vật → sát thương làm máu bằng 0 → yêu cầu thua.

Nếu cả hai đều hiển thị UI và lưu kết quả mà không kiểm tra, người chơi có thể thấy hai màn hình hoặc nhận thưởng trùng.

**Quy tắc mẫu:** chỉ khi phase là **Playing** mới được chuyển sang **Finished**. Lời gọi hợp lệ đầu tiên được chấp nhận; các lời gọi tiếp theo trả về `false` và không tạo hiệu ứng phụ. Đây là chính sách **first accepted result wins**. Nếu sản phẩm yêu cầu ưu tiên “thua” khi thắng/thua cùng một bước vật lý, phải định nghĩa **thứ tự xử lý riêng** thay vì trông vào thứ tự callback ngẫu nhiên.

Khi `Finished`:

- Lưu `Outcome = Victory/Defeat` trong session.
- Đặt `timeScale = 0` để dừng mô phỏng gameplay của ví dụ.
- Gửi một sự kiện đổi phase để HUD hiển thị kết quả.
- Không nhận thêm điểm hoặc sát thương.
- Cho phép **Restart** hoặc **Next Scene**, nhưng không Resume như từ Paused.

**Session result khác save game:** một kết quả thắng/thua trong RAM mất khi ứng dụng thoát. Nếu cần lưu kỷ lục, mở khóa level hoặc tiếp tục sau khi thoát, phải có hệ lưu trữ riêng với phiên bản dữ liệu và thời điểm ghi.

## 6. Thực hành: hai level, menu pause và kết quả

### 6.1. Chuẩn bị scene và GameObject

Tạo **hai scene** để nhìn thấy chuyển cảnh:

- `Assets/Scenes/Level01.unity`: có Player, Coin, Goal và Canvas.
- `Assets/Scenes/Level02.unity`: bố trí khác, có Player và Canvas; có thể tái sử dụng Goal/Coin prefab.

Đưa **cả hai scene vào Scene List dùng để build**, đúng tên `Level01` và `Level02`. Ở Unity cũ, kiểm tra **File → Build Settings**; ở Unity 6, kiểm tra **Build Profiles** và Scene List của profile phù hợp.

Trong `Level01`:

1. Tạo Empty GameObject `GameSessionManager`, gắn script `GameSessionManager.cs` ở mục 7.
2. Tạo một Player đơn giản có `Collider`, `Rigidbody`/`CharacterController` theo cơ chế chuyển động đã chọn; đặt **Tag = Player**.
3. Tạo Coin là Cube/Sphere có **Collider Is Trigger = true**, gắn `SessionCoin.cs`.
4. Tạo Goal là GameObject có **Collider Is Trigger = true**, gắn `SessionGoal.cs`.
5. Tạo Canvas (Screen Space Overlay) gồm **PauseButton**, **PausePanel** (Resume, Restart) và **ResultPanel** (Restart, Next Level). Có thể thêm **LoadingPanel** hiển thị thông báo chuyển cảnh.
6. Gắn `SessionMenuUI.cs` lên Canvas, gán ba panel và tên next scene là `Level02`. Trong Inspector, nối từng Button tới các public method tương ứng.
7. Lưu scene, thử mở `Level01` qua Play. Nếu muốn chạy trực tiếp Level02 độc lập trong Editor, tạo manager prefab và đặt vào scene đó; code sẽ **hủy bản trùng** khi có instance persistent.

**Lưu ý về chuyển động:** `SessionCoin`/`SessionGoal` chỉ xử lý trigger và phiên chơi. Một motor khác phải đưa Player tới Coin/Goal. Không tạo thêm Rigidbody Dynamic và CharacterController cùng điều khiển Player.

### 6.2. Hợp đồng dữ liệu phiên chơi

Ví dụ dùng:

| Thuộc tính | Giá trị ban đầu | Quy tắc |
| --- | --- | --- |
| `Score` | **0** | Chỉ tăng khi Playing và nhận số điểm dương. |
| `Health` | **3** | Chỉ giảm khi Playing; về 0 → Defeat. |
| `Outcome` | **None** | Chỉ đổi thành Victory/Defeat khi kết thúc; level mới reset thành None. |
| `Phase` | **Playing** | Chuyển theo sơ đồ mục 2. |
| `Time.timeScale` | **1** | Pause/Finished/Transitioning → 0 trong bài mẫu; Playing → 1 hoặc giá trị phục hồi khi Resume. |

**Restart** reset Score/Health về giá trị bắt đầu và tải lại scene hiện hành; **Next Level** giữ Score/Health để minh họa tiến trình liên màn. Trong sản phẩm, bạn có thể chọn reset Health giữa level — phải ghi rõ hợp đồng và kiểm thử thay vì để mỗi scene tự quyết định.

## 7. Script chính: GameSessionManager.cs

Tạo file **`Assets/Scripts/GameSessionManager.cs`**:

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public enum SessionPhase
{
    Playing,
    Paused,
    Transitioning,
    Finished
}

public enum SessionOutcome
{
    None,
    Victory,
    Defeat
}

public sealed class GameSessionManager : MonoBehaviour
{
    public static GameSessionManager Instance { get; private set; }

    [SerializeField, Min(1)] private int startingHealth = 3;

    public SessionPhase Phase { get; private set; }
        = SessionPhase.Playing;

    public SessionOutcome Outcome { get; private set; }
        = SessionOutcome.None;

    public int Score { get; private set; }
    public int Health { get; private set; }

    public event Action<SessionPhase> PhaseChanged;
    public event Action<int, int> StatsChanged;

    private float timeScaleBeforePause = 1f;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);

        Health = Mathf.Max(1, startingHealth);
        Score = 0;
        Outcome = SessionOutcome.None;
        Time.timeScale = 1f;
    }

    public bool TryPause()
    {
        if (Phase != SessionPhase.Playing)
            return false;

        timeScaleBeforePause = Time.timeScale > 0f
            ? Time.timeScale
            : 1f;

        Time.timeScale = 0f;
        SetPhase(SessionPhase.Paused);
        return true;
    }

    public bool TryResume()
    {
        if (Phase != SessionPhase.Paused)
            return false;

        Time.timeScale = timeScaleBeforePause;
        SetPhase(SessionPhase.Playing);
        return true;
    }

    public bool TryAddScore(int points)
    {
        if (Phase != SessionPhase.Playing || points <= 0)
            return false;

        Score = checked(Score + points);
        StatsChanged?.Invoke(Score, Health);
        return true;
    }

    public bool TryTakeDamage(int damage)
    {
        if (Phase != SessionPhase.Playing || damage <= 0)
            return false;

        Health = Mathf.Max(0, Health - damage);
        StatsChanged?.Invoke(Score, Health);

        if (Health == 0)
            TryFinish(false);

        return true;
    }

    public bool TryFinish(bool won)
    {
        // Chỉ kết quả ĐẦU TIÊN lúc đang chơi được ghi nhận.
        if (Phase != SessionPhase.Playing)
            return false;

        Outcome = won
            ? SessionOutcome.Victory
            : SessionOutcome.Defeat;

        Time.timeScale = 0f;
        SetPhase(SessionPhase.Finished);
        return true;
    }

    public bool RequestScene(string sceneName, bool newRun)
    {
        if (Phase == SessionPhase.Transitioning)
            return false;

        if (string.IsNullOrWhiteSpace(sceneName) ||
            !Application.CanStreamedLevelBeLoaded(sceneName))
        {
            Debug.LogError(
                "Scene chưa có trong Scene List: " + sceneName, this
            );
            return false;
        }

        SessionPhase previous = Phase;
        float previousTimeScale = Time.timeScale;

        // Đóng băng scene cũ, nhưng UI/async load vẫn hoạt động.
        Time.timeScale = 0f;
        SetPhase(SessionPhase.Transitioning);

        StartCoroutine(
            LoadSceneRoutine(
                sceneName, newRun, previous, previousTimeScale
            )
        );

        return true;
    }

    private IEnumerator LoadSceneRoutine(
        string sceneName,
        bool newRun,
        SessionPhase previous,
        float previousTimeScale)
    {
        AsyncOperation operation = null;

        // Bắt lỗi ở đoạn không có yield.
        try
        {
            operation = SceneManager.LoadSceneAsync(
                sceneName,
                LoadSceneMode.Single
            );
        }
        catch (Exception error)
        {
            Debug.LogException(error, this);
        }

        if (operation == null)
        {
            Time.timeScale = previousTimeScale;
            SetPhase(previous);
            yield break;
        }

        while (!operation.isDone)
        {
            yield return null;
        }

        // Scene mới đã được kích hoạt. Chuẩn bị gameplay mới.
        if (newRun)
        {
            Score = 0;
            Health = Mathf.Max(1, startingHealth);
            StatsChanged?.Invoke(Score, Health);
        }

        Outcome = SessionOutcome.None;
        timeScaleBeforePause = 1f;
        Time.timeScale = 1f;
        SetPhase(SessionPhase.Playing);
    }

    private void SetPhase(SessionPhase next)
    {
        if (Phase == next)
            return;

        Phase = next;
        PhaseChanged?.Invoke(next);
    }

    private void OnDestroy()
    {
        if (Instance != this)
            return;

        Instance = null;
        Time.timeScale = 1f;
    }
}
```

### 7.1. Giải thích các điểm dễ sai

**Singleton theo vòng đời scene:** `Awake` chỉ giữ instance đầu tiên và gọi `DontDestroyOnLoad`. Nếu Level02 chứa prefab manager khác, bản mới tự Destroy; bản persistent cũ không bị reset Score/Health. Không dùng một `static` field không được dọn để giữ tham chiếu tới instance đã Destroy.

**Pause idempotent:** `TryPause` chỉ thành công từ Playing; do đó bấm Pause liên tục không làm `timeScaleBeforePause` bị ghi thành 0. `TryResume` chỉ thành công từ Paused, không mở khóa gameplay đã Finished.

**Thắng/thua độc quyền:** `TryFinish` trả `false` nếu phiên đã Finished/Paused/Transitioning. Những script gọi phải chỉ thực hiện phần thưởng/âm thanh xác nhận khi nhận `true`.

**Chặn tải trùng:** `RequestScene` chuyển phase sang Transitioning **trước khi bắt đầu coroutine**, nên lời gọi tải scene thứ hai bị từ chối. Kiểm tra `Application.CanStreamedLevelBeLoaded` giúp phát hiện tên scene chưa được đưa vào Scene List.

**Không kẹt pause sau scene mới:** manager giữ `Time.timeScale = 0` trong lúc tải, rồi đặt về **1** trước khi phát `PhaseChanged(Playing)`. Nếu bắt đầu operation thất bại, code phục hồi phase và timeScale trước đó; không tự bỏ người chơi vào Playing khi họ vốn đang ở Finished.

**Vòng đời scene mới:** `Awake`/`OnEnable`/`Start` của các object scene mới có thể chạy **trước khi coroutine manager đổi Transitioning → Playing**. Scene code không nên giả định phase đã Playing trong `Awake`; HUD nên subscribe/refresh theo `PhaseChanged` và `StatsChanged`. Nếu cần setup dữ liệu ban đầu trước khi khởi tạo scene mới, xây bootstrap/scene initialization contract rõ ràng hơn.

**Dữ liệu mới/tiếp tục:** `newRun = true` reset Score/Health sau khi scene tải xong; `false` giữ tiến trình. `Outcome` được xóa cho màn mới. Ví dụ là **single-player**; co-op hoặc multiplayer cần per-player state và cơ chế quyền hạn phù hợp.

**Lỗi không được xử lý trong ví dụ:** đây là mẫu chuyển scene đơn giản, không có màn progress, không có timeout/rollback cho operation đã bắt đầu nhưng bị treo, và không áp dụng cho nhiều scene additive. Các trường hợp đó cần một loading coordinator riêng theo yêu cầu sản phẩm.

## 8. UI theo phase, không tự sửa timeScale

Tạo file **`Assets/Scripts/SessionMenuUI.cs`**:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SessionMenuUI : MonoBehaviour
{
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject resultPanel;
    [SerializeField] private GameObject loadingPanel;
    [SerializeField] private string nextSceneName = "Level02";

    private GameSessionManager session;

    private void Start()
    {
        session = GameSessionManager.Instance;

        if (session == null)
        {
            Debug.LogError(
                "Thiếu GameSessionManager trong scene.", this
            );
            enabled = false;
            return;
        }

        session.PhaseChanged += Refresh;
        Refresh(session.Phase);
    }

    private void OnDestroy()
    {
        if (session != null)
            session.PhaseChanged -= Refresh;
    }

    public void PauseClicked()
    {
        if (session != null)
            session.TryPause();
    }

    public void ResumeClicked()
    {
        if (session != null)
            session.TryResume();
    }

    public void RestartClicked()
    {
        if (session != null)
        {
            string currentScene =
                SceneManager.GetActiveScene().name;

            session.RequestScene(currentScene, newRun: true);
        }
    }

    public void NextClicked()
    {
        if (session != null)
            session.RequestScene(nextSceneName, newRun: false);
    }

    private void Refresh(SessionPhase phase)
    {
        if (pausePanel != null)
            pausePanel.SetActive(phase == SessionPhase.Paused);

        if (resultPanel != null)
            resultPanel.SetActive(phase == SessionPhase.Finished);

        if (loadingPanel != null)
            loadingPanel.SetActive(phase == SessionPhase.Transitioning);
    }
}
```

Trong **Button.onClick** của Inspector, nối các method `PauseClicked`, `ResumeClicked`, `RestartClicked` và `NextClicked` tương ứng. Đặt Canvas và EventSystem hoạt động kể cả khi gameplay đang pause.

**Vì sao subscribe/unsubscribe:** manager tồn tại qua scene, HUD của Level01 không tồn tại ở Level02. `OnDestroy` của HUD phải hủy đăng ký `PhaseChanged` để manager không giữ callback tới object đã mất. Nếu HUD được bật/tắt thường xuyên trong cùng scene, có thể dùng cặp `OnEnable/OnDisable` nhưng phải xử lý thứ tự khởi tạo manager và refresh trạng thái cho đúng.

Nếu muốn hiển thị **Victory/Defeat** và Score/Health, đọc `session.Outcome`/`session.Score`/`session.Health` trong `Refresh` và subscribe `StatsChanged` cho HUD; ví dụ giữ UI ngắn để tập trung vào phase. **ResultPanel** chỉ hiển thị khi Finished, không phải khi Paused.

## 9. Script trigger gameplay: cộng điểm và hoàn thành

### 9.1. Coin chỉ được thu thập khi Playing

Tạo file **`Assets/Scripts/SessionCoin.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class SessionCoin : MonoBehaviour
{
    [SerializeField, Min(1)] private int points = 10;

    private bool collected;

    private void OnTriggerEnter(Collider other)
    {
        if (collected || !other.CompareTag("Player"))
            return;

        GameSessionManager session = GameSessionManager.Instance;

        if (session == null || !session.TryAddScore(points))
            return;

        collected = true;

        Collider hitbox = GetComponent<Collider>();
        hitbox.enabled = false;

        Destroy(gameObject);
    }
}
```

Trong Inspector của Coin, bật **Is Trigger**. Để callback 3D hoạt động, cặp collider/player phải có thiết lập Rigidbody/CharacterController phù hợp và Layer Collision Matrix cho phép tương tác. Ví dụ dùng **vật lý 3D**; với game 2D phải chuyển sang `Collider2D` và `OnTriggerEnter2D`.

`TryAddScore` trả false nếu không ở Playing; do đó khi Pause/Finished/Transitioning, Coin không bị Destroy hay cộng điểm chỉ vì một callback không đúng thời điểm. Cờ `collected` giúp tránh xử lý lặp trong thời gian `Destroy` chưa hoàn tất.

### 9.2. Cổng đích ghi nhận kết quả một lần

Tạo file **`Assets/Scripts/SessionGoal.cs`**:

```csharp
using UnityEngine;

public sealed class SessionGoal : MonoBehaviour
{
    private bool activated;

    private void OnTriggerEnter(Collider other)
    {
        if (activated || !other.CompareTag("Player"))
            return;

        GameSessionManager session = GameSessionManager.Instance;

        if (session != null && session.TryFinish(won: true))
        {
            activated = true;
            Debug.Log("Phiên chơi hoàn thành: Victory.", this);
        }
    }
}
```

Gắn script lên Goal có **Collider Is Trigger = true**. Một hệ thống máu có thể gọi `GameSessionManager.Instance.TryTakeDamage(amount)`; nếu Health về 0, manager tự gọi `TryFinish(false)`.

Nếu hai nguồn kết thúc cùng được gọi, chỉ yêu cầu đầu tiên khi Playing thành công. Nếu sản phẩm yêu cầu ưu tiên thắng/thua khác, hãy thiết kế bộ xử lý sự kiện gameplay có thứ tự rõ thay vì dựa vào thứ tự vật lý.

## 10. Thử nghiệm và dự đoán kết quả

### 10.1. Test các tương tác trong cùng level

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Pause** | Khi Playing, nhấn Pause. | Phase = Paused; timeScale = 0; PausePanel hiện. |
| **T2 — Resume** | Trong Paused, nhấn Resume. | Phase = Playing; timeScale phục hồi; PausePanel ẩn. |
| **T3 — Pause hai lần** | Gọi TryPause hai lần liên tiếp. | Lần đầu true, lần hai false; resume vẫn phục hồi đúng timeScale. |
| **T4 — UI hoạt động khi pause** | Mở PausePanel và nhấn Restart. | Button được nhận, scene được tải; không kẹt ở timeScale 0. |
| **T5 — Coin** | Nhặt Coin khi Playing. | Score tăng đúng 10 một lần và Coin bị Destroy. |
| **T6 — Goal** | Chạm Goal. | Phase = Finished, Outcome = Victory; ResultPanel hiện. |
| **T7 — Kết thúc hai lần** | Gọi TryFinish(true), rồi TryFinish(false). | Chỉ lần đầu thành công; Outcome vẫn là Victory. |
| **T8 — Không ghi điểm sau Finished** | Gọi TryAddScore(10) khi Finished. | Trả false, Score không đổi. |
| **T9 — Sát thương chí mạng** | Health từ 1 nhận TryTakeDamage(1). | Health = 0, Outcome = Defeat, phase Finished. |

### 10.2. Test đổi scene và dữ liệu

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T10 — Restart khi pause** | Pause ở Level01 → Restart. | Tải lại Level01; Playing, timeScale 1, Score 0, Health 3. |
| **T11 — Restart sau thắng** | Goal → ResultPanel → Restart. | Kết quả cũ xóa; Level01 bắt đầu phiên mới. |
| **T12 — Next Level** | Kết thúc Level01 → Next. | Level02 được load; Score/Health giữ, Outcome reset None. |
| **T13 — Tải hai lần** | Gọi RequestScene hai lần gần như đồng thời. | Chỉ yêu cầu đầu tiên được nhận khi đã Transitioning. |
| **T14 — Scene không tồn tại** | Gọi RequestScene("MissingLevel", true). | Báo lỗi, giữ nguyên phase/timeScale của scene hiện tại. |
| **T15 — Manager trùng** | Đặt prefab manager vào cả Level01 và Level02. | Sau khi load vẫn chỉ có một instance manager persistent hợp lệ. |
| **T16 — Callback cũ** | Scene có task/request đang chờ; đổi scene trước khi hoàn tất. | Task được hủy hoặc kết quả stale bị bỏ; không cập nhật HUD đã Destroy. |

**Quan sát bằng Console:** có thể tạm log phase trong manager tại `SetPhase` khi phát triển, nhưng không spam mỗi frame. Trường hợp pause → restart phải đi qua **Paused → Transitioning → Playing**; finished → next đi qua **Finished → Transitioning → Playing**.

### 10.3. Thử trên player build

Test không nên chỉ diễn ra trong Play Mode của Editor:

- Kiểm tra scene đã được đưa vào **Scene List**, nhất là khi dùng Build Profiles khác nhau.
- Kiểm tra menu vẫn nhận input bằng chuột/gamepad/touch theo nền tảng đích.
- Trên mobile, kiểm tra khi ứng dụng **vào background** rồi trở lại; đây không hoàn toàn giống người chơi bấm Pause.
- Với loading scene lớn, quan sát UI/loading thời gian thực và Profiler; hạn chế spike CPU, GC và memory.
- Kiểm tra kết quả thắng/thua được lưu đúng nếu game có yêu cầu mở khóa màn hoặc lưu tiến trình.

## 11. Các vấn đề mở rộng thường gặp

### 11.1. App background khác pause menu

Unity có `OnApplicationPause(bool paused)` và `OnApplicationFocus(bool hasFocus)` để thông báo tình huống hệ điều hành/app. Chúng **không đồng nghĩa** với việc người chơi nhấn nút Pause:

- Hệ điều hành có thể tạm ngưng hoặc kết thúc app mà không đi qua quy trình menu thường dùng.
- Khi focus mất, bạn có thể chọn tự pause gameplay hoặc chỉ tắt nhận input tùy loại game.
- Nếu cần lưu tiến trình, nên thực hiện tại các **checkpoint/sự kiện có ý nghĩa** và khi app background nếu phù hợp; **không chỉ đợi `OnApplicationQuit`**.
- Khi app quay lại, cần xử lý lại input, audio, network và asset nếu bị gián đoạn; không resume mù quáng khi màn Result vẫn đang mở.

Ví dụ trong game single-player offline, có thể chuyển từ Playing sang Paused khi `OnApplicationPause(true)`, nhưng điều này phải được thiết kế và thử trên platform thật; không tự áp cho multiplayer online khi game simulation chạy trên server.

### 11.2. Scene state và save data là hai tầng khác nhau

| Dữ liệu | Ví dụ | Nơi giữ phù hợp |
| --- | --- | --- |
| **State runtime của một scene** | Vị trí Coin đã Destroy, enemy tạm thời, reference Camera | Component/scene; biến mất khi unload nếu không serialize riêng. |
| **State phiên chơi qua nhiều scene** | Score, Health, Outcome, level đang mở | Session manager hoặc session model có vòng đời dài. |
| **Save game bền vững** | Level đã mở khóa, điểm cao, checkpoint, cài đặt | Tệp/JSON hoặc hệ lưu có phiên bản và xử lý lỗi. |
| **Asset cấu hình** | EnemyConfig, WeaponStats, SceneConfig | `ScriptableObject`/asset được build cùng game; không dùng như file save runtime mặc định. |

`DontDestroyOnLoad` chỉ giữ object sống **trong phiên ứng dụng hiện tại**. Nó **không** tự ghi dữ liệu lên ổ lưu. `PlayerPrefs` phù hợp cho vài thiết lập nhỏ; với dữ liệu game phức tạp nên có schema/version, xác minh dữ liệu, cách ghi an toàn và xử lý nâng cấp.

Một snapshot đơn giản có thể chứa:

```csharp
[System.Serializable]
public class SessionSnapshot
{
    public int version = 1;
    public string sceneName;
    public int score;
    public int health;
}
```

Đây mới là **kiểu dữ liệu minh họa**, chưa phải hệ thống lưu/khôi phục hoàn chỉnh. Nếu serialize bằng `JsonUtility`, phải quyết định cách ghi file/PlayerPrefs, validate dữ liệu và scene khi load, xử lý version cũ, và chỉ khôi phục ở thời điểm session initialization an toàn. **Không lưu `Time.timeScale = 0` để lần mở game sau tự khởi động trong trạng thái đóng băng.**

### 11.3. Dọn event và tác vụ có vòng đời riêng

Khi đổi scene:

- **HUD** hủy đăng ký sự kiện manager.
- **Coroutine trên GameObject scene** bị ngừng khi object bị Destroy, nhưng resource nó khởi chạy bên ngoài coroutine không tự động được dọn tương ứng.
- **Async Task** được điều phối bởi service persistent phải quan sát token/lifetime; callback scene cũ không được chạm object mới.
- **Addressables** cần `Release`/`ReleaseInstance` theo quyền sở hữu; không coi chuyển scene là phép giải phóng mọi asset.
- **Audio** không nên tiếp tục phát loop của scene cũ nếu owner bị hủy, trừ soundtrack persistent có chủ đích.

Sử dụng event bus hoặc singleton lâu sống không loại bỏ nhu cầu **unsubscribe**. Đây là lỗi thường lộ ra sau vài lần Restart/Next Level, không nhất thiết sau lượt chạy đầu.

### 11.4. Đang paused vẫn có thể cần timer UI

Một màn pause có nút “Tiếp tục sau 3 giây” cần dùng **unscaled time**; một cooldown kỹ năng nên theo **scaled gameplay time** nếu được thiết kế dừng khi pause. Hãy đặt **đồng hồ theo trách nhiệm** thay vì đổi toàn bộ `Time.timeScale` rồi giả định mọi subsystem đều tự xử lý đúng.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Restart xong level mới đứng yên | timeScale vẫn bằng 0 sau pause/finish. | Đặt timeScale về 1 khi chuyển sang Playing của level mới. |
| Bấm Resume trên màn Victory lại chơi tiếp | Chỉ dựa vào timeScale, không phân biệt Finished với Paused. | Kiểm tra phase và chỉ cho Resume từ Paused. |
| Pause không ngăn cộng điểm | Gameplay xử lý trong Update/callback dù timeScale 0. | Guard `Phase == Playing` tại API ghi state. |
| Button menu không click khi pause | EventSystem/input module/action map UI chưa bật. | Kiểm tra UI Input System, active input và focus. |
| Animation UI dừng khi pause | UI Animator dùng scaled update mode. | Chọn `Unscaled Time` hoặc timer theo `unscaledDeltaTime`. |
| Nhạc vẫn phát khi pause | timeScale không tự tạm dừng AudioSource. | Thiết kế AudioListener.pause/Mixer và khôi phục phù hợp. |
| LoadSceneAsync không tìm thấy scene | Tên scene sai hoặc scene không nằm trong Build Settings/Build Profiles list. | Dùng đúng scene name và thêm scene vào profile build. |
| Cùng một nút tạo hai lần tải | Không có trạng thái Transitioning hoặc không chặn click/request trùng. | Dùng một gateway RequestScene và guard phase. |
| HUD cũ nhận event sau khi đổi scene | Quên unsubscribe khỏi singleton persistent. | Hủy event trong OnDestroy/OnDisable theo lifetime. |
| Mỗi lần đổi scene lại có manager mới | Prefab persistent bị instantiate trùng mà không kiểm tra Instance. | Guard singleton trong Awake; dọn đúng bản trùng. |
| Kết quả thắng bị ghi hai lần | Goal/hitbox và logic máu cùng gọi Finish không có guard. | Chỉ chấp nhận TryFinish từ Playing; side effect theo bool trả về. |
| Dữ liệu Score biến mất khi thoát app | Chỉ nằm trong memory của manager. | Tạo save system bền vững nếu sản phẩm yêu cầu. |
| Loading UI kẹt ở 90% | Có thể dùng `allowSceneActivation = false` mà quên bật lại. | Quản lý bước kích hoạt; code bài mẫu không dùng chế độ này. |
| Task của Level01 ghi đè HUD Level02 | Kết quả async trả về muộn, callback giữ reference cũ hoặc service dùng state hiện hành không kiểm tra. | Hủy theo lifetime và kiểm tra request/session generation trước khi apply. |

## 13. Bài tập tự luyện

### Bài 1 — Lập bảng chuyển trạng thái

Màn chơi đang ở **Finished**. Người dùng bấm Resume rồi bấm Restart. Lệnh nào nên bị từ chối, lệnh nào hợp lệ? Sau khi scene mới sẵn sàng, phase và timeScale là gì?

### Bài 2 — Tại sao Pause không chặn input?

Đoạn code sau nằm trong `Update`:

```csharp
if (jumpAction.WasPressedThisFrame())
{
    Score += 100;
}
```

Khi `Time.timeScale = 0`, vì sao điểm vẫn có thể tăng? Viết lại theo thiết kế dùng manager để không bỏ qua quy tắc gameplay.

### Bài 3 — Hai lời gọi Finish

Trong một bước simulation, Goal yêu cầu Victory rồi Health System yêu cầu Defeat. Với chính sách “first accepted wins”, kết quả cuối là gì? Nếu game cần **Defeat ưu tiên hơn** trong cùng bước, bạn cần bổ sung cơ chế gì?

### Bài 4 — Giữ dữ liệu khi sang Level02

Người chơi có Score = 50 và Health = 2 ở cuối Level01. Khi nhấn Next, hệ thống gọi `RequestScene("Level02", false)`. Score/Health/Outcome/timeScale dự kiến sau khi Level02 vào Playing là bao nhiêu?

### Bài 5 — Sửa lỗi lifetime

`SessionMenuUI` subscribe `GameSessionManager.PhaseChanged` nhưng không unsubscribe. Sau 5 lần Restart, một thay đổi phase khiến nhiều callback UI cũ được gọi. Hãy chỉ ra nguồn giữ reference và sửa ở lifecycle nào.

### Gợi ý tự đối chiếu

**Bài 1:** Resume từ Finished bị từ chối; Restart được phép, đi Finished → Transitioning → Playing. timeScale của level mới là 1.

**Bài 2:** `Update` và Input System callback có thể vẫn chạy khi timeScale 0. Không tự sửa `Score`; gọi `GameSessionManager.Instance.TryAddScore(100)`, phương thức kiểm tra `Phase == Playing` trước khi ghi.

**Bài 3:** Victory được nhận trước nên Defeat bị từ chối. Muốn Defeat ưu tiên, phải thu thập/giải quyết các event của cùng bước theo thứ tự ưu tiên đã định rồi mới commit kết quả, thay vì dựa vào thứ tự callback.

**Bài 4:** Score = 50, Health = 2, Outcome = None và timeScale = 1 khi Playing ở Level02 (với giao ước của bài). Restart với `newRun = true` mới reset Score/Health.

**Bài 5:** Manager sống qua scene giữ delegate trỏ tới HUD đã bị Destroy. `OnDestroy` của HUD phải `-=` đúng delegate đã `+=`; nếu chọn `OnEnable/OnDisable` thì cặp đăng ký/hủy cũng phải đối xứng và xử lý khởi tạo.

## 14. Checklist trước khi tích hợp vào game thật

- [ ] Có **một nguồn phase phiên chơi** và bảng chuyển trạng thái rõ ràng.
- [ ] Pause/Resume/Finish/RequestScene chỉ được chấp nhận từ các phase hợp lệ.
- [ ] Không dùng riêng `Time.timeScale` để suy luận trạng thái Paused/Finished/Transitioning.
- [ ] UI pause nhận input và dùng unscaled time khi cần; audio/cursor được xử lý theo chính sách riêng.
- [ ] Gameplay mutation (điểm, máu, vật phẩm, mục tiêu) kiểm tra phase trước khi ghi.
- [ ] Chuyển scene không chồng yêu cầu; scene đích được kiểm tra trong Build Settings/Build Profiles.
- [ ] Sau scene mới, timeScale được đặt về giá trị đúng; lỗi khởi tạo không làm phiên kẹt Transitioning.
- [ ] Manager persistent không tạo bản trùng và không giữ reference tới object scene cũ.
- [ ] HUD/event subscriptions/coroutine/request/resource có đường cleanup khi đổi scene.
- [ ] Kết quả Victory/Defeat chỉ commit một lần và side effect dựa vào kết quả trả về.
- [ ] Phân biệt state tạm thời, dữ liệu qua scene và save game bền vững.
- [ ] Đã test Pause → Restart, Finished → Next, Missing Scene, double Finish, callback cũ và ứng dụng background.
- [ ] Đã thử trên player build và thiết bị đích, kiểm tra UI/input/loading, memory và CPU bằng Profiler nếu cần.

**Kết luận:** quản lý phiên chơi không phải chỉ là đặt `Time.timeScale` về 0 rồi gọi LoadScene. Một state machine đơn giản nhưng rõ quyền chuyển, một manager có vòng đời phù hợp và các component scene tự dọn listener/tác vụ sẽ giúp pause, restart, đổi level và ghi nhận thắng/thua hoạt động nhất quán. Đây là nền tảng để GAME_UNITY mở rộng sang lưu tiến trình, UI, âm thanh, prefab, bất đồng bộ và kiểm thử hiệu năng trên thiết bị đích.
