# Thiết kế API C# dễ kiểm thử và phù hợp vòng đời Unity

Khi viết trò chơi bằng **Unity**, một script thường phải làm đồng thời nhiều việc: đọc input, áp dụng quy tắc gameplay, cập nhật `Transform` hoặc `Rigidbody`, hiển thị giao diện và quản lý tài nguyên của Scene. Nếu dồn tất cả vào `MonoBehaviour.Update()`, hành vi sẽ khó dự đoán, khó thử nghiệm và dễ hỏng khi GameObject bị tắt, Scene được tải lại hoặc trò chơi chuyển sang thiết bị khác.

Trong chương **C# cho Unity** của module **GAME_UNITY**, bài này hướng dẫn thiết kế **API C#** (các phương thức, thuộc tính, sự kiện và hợp đồng giao tiếp giữa các thành phần) để **luật chơi có thể kiểm thử độc lập**, còn phần tương tác với Scene, GameObject, prefab và vòng đời Unity được quản lý có chủ đích. Đây cũng là bước chuẩn bị để tích hợp vật lý, âm thanh, hình ảnh, quản lý tài nguyên và phân tích hiệu năng trên thiết bị đích.

## 1. Mục tiêu và tiêu chí của một API tốt

Sau bài này, người học có thể:

1. Phân biệt **quy tắc gameplay** với **cơ chế vận hành của Unity Editor/runtime**.
2. Chọn đúng `Awake`, `OnEnable`, `Start`, `Update`, `FixedUpdate`, `LateUpdate`, `OnDisable` và `OnDestroy` cho từng loại công việc.
3. Thiết kế lớp C# thuần nhận đầu vào rõ ràng, trả kết quả quan sát được và có thể chạy bằng test không cần GameObject.
4. Dùng `MonoBehaviour` như lớp kết nối với `Time`, input, Scene, UI và component.
5. Đăng ký/hủy sự kiện an toàn, xử lý tái kích hoạt đối tượng và xác định phạm vi state.
6. Viết test **EditMode** cho luật chơi và **PlayMode** cho phần tích hợp với Unity.

Một API dễ sử dụng nên trả lời được bốn câu hỏi: **nó nhận gì, nó làm gì, nó thay đổi trạng thái nào, và khi nào nó hợp lệ để được gọi?** Ví dụ, `TryActivate()` trả `bool` thể hiện hành động được chấp nhận hay bị từ chối; `Tick(float deltaSeconds)` nhận khoảng thời gian do bên gọi cấp; `RemainingSeconds` cho phép quan sát trạng thái mà không mở quyền sửa trực tiếp.

## 2. Hiểu vòng đời của MonoBehaviour

Unity tự gọi các callback vòng đời theo trạng thái của component và GameObject. Lập trình viên **không chủ động gọi** những callback này để khởi tạo trò chơi; thay vào đó, viết logic vào đúng thời điểm Unity sẽ kích hoạt chúng.

| Callback | Khi nào thường chạy? | Công việc phù hợp |
| --- | --- | --- |
| `Awake()` | Khi instance của script được khởi tạo trong trạng thái đủ điều kiện theo vòng đời Unity; mỗi instance thường nhận một lần. | Tạo dữ liệu nội bộ, lấy component trên chính GameObject, kiểm tra cấu hình cục bộ. |
| `OnEnable()` | Mỗi khi component trở thành active và enabled, có thể nhiều lần. | Đăng ký sự kiện, bắt đầu lắng nghe khi đối tượng hoạt động. |
| `Start()` | Trước `Update` đầu tiên của component đang enabled; thường một lần trong vòng đời instance. | Thiết lập bước đầu cần thực hiện trước cập nhật frame đầu tiên. |
| `Update()` | Mỗi frame trong khi component active và enabled. | Đọc input thông thường, tính toán phụ thuộc thời gian khung hình, cập nhật logic không dựa trên physics step. |
| `FixedUpdate()` | Theo bước thời gian vật lý khi component active và enabled; một frame hiển thị có thể có 0 hoặc nhiều bước. | Tương tác vật lý với `Rigidbody` theo vòng cập nhật vật lý. |
| `LateUpdate()` | Sau các lượt `Update` của frame, với component đủ điều kiện. | Camera bám theo nhân vật hoặc xử lý cần biết kết quả cập nhật frame. |
| `OnDisable()` | Khi component/GameObject bị tắt hoặc bị vô hiệu hóa trong vòng đời. | Hủy đăng ký sự kiện, dừng lắng nghe, hủy công việc gắn với trạng thái đang bật. |
| `OnDestroy()` | Khi đối tượng/component bị hủy trong các điều kiện Unity thực hiện callback này. | Dọn tài nguyên mà instance sở hữu, nếu không thể/không cần giải phóng sớm hơn. |

**Phân biệt quan trọng:**

- `Awake` và `Start` **không phải** callback gọi lại mỗi lần GameObject được bật; `OnEnable` và `OnDisable` có thể chạy nhiều lần.
- `Start` xảy ra trước `Update` đầu tiên của chính component, nhưng **không nên giả định** thứ tự callback tùy ý giữa nhiều GameObject/script độc lập. Nếu A bắt buộc phụ thuộc B, hãy thiết kế bước khởi tạo hoặc hợp đồng phụ thuộc rõ ràng.
- Component `enabled = false` hoặc GameObject inactive sẽ không nhận `Update` thường kỳ. Khi bật lại, logic cần quyết định giữ nguyên hay đặt lại state.
- `OnDestroy` không nên là nơi **duy nhất** để bảo đảm lưu dữ liệu quan trọng: một số trường hợp thoát đột ngột không có cơ hội chạy callback dọn dẹp.
- `OnValidate()` được Unity gọi khi dữ liệu serialize thay đổi trong Editor và một số tình huống khác. Chỉ nên dùng để **kiểm tra/chuẩn hóa giá trị**, không làm việc nặng hay chỉnh sửa hàng loạt đối tượng/Scene.

### Hình dung chu kỳ cơ bản

~~~text
Tạo / load đối tượng
        |
      Awake
        |
     OnEnable  <--------------+
        |                     |
      Start *                  |
        |                     |
  Update / FixedUpdate        |
  / LateUpdate               |
        |                     |
     OnDisable ---- bật lại --+
        |
  OnDestroy (khi bị hủy)

* Start chỉ chạy ở lần đầu component được enabled
  và đủ điều kiện bắt đầu cập nhật.
~~~

Sơ đồ là cách nhìn đơn giản hóa: không ngụ ý `Update` chạy đúng một lần giữa mọi callback khác, và thứ tự giữa các đối tượng khác nhau có thể thay đổi.

## 3. Tách quy tắc gameplay khỏi Unity API

Giả sử người chơi có kỹ năng lướt (dash), cần hồi chiêu **2 giây** sau mỗi lần sử dụng. Cách dễ viết nhưng khó kiểm thử là đặt cả input, bộ đếm thời gian, quy tắc hồi chiêu và hiệu ứng trong một `MonoBehaviour` rồi đọc trực tiếp `Time.deltaTime` ở mọi nơi.

Cách dễ kiểm thử hơn có hai lớp trách nhiệm:

| Thành phần | Trách nhiệm | Phụ thuộc vào Unity? |
| --- | --- | --- |
| `CooldownTimer` | Quy tắc: có thể kích hoạt chưa, còn bao nhiêu giây, trừ bao nhiêu thời gian. | **Không**; lớp C# thuần. |
| `DashCooldownBehaviour` | Khởi tạo timer, cung cấp thời gian của frame cho timer, công khai API để component khác gọi. | **Có**; kế thừa `MonoBehaviour`. |
| `DashInputAdapter` | Đọc nút bấm và yêu cầu dash; về sau có thể thay bằng hệ input khác. | **Có**; làm việc với input Unity. |

Một sự kiện gameplay có thể đi theo luồng:

~~~text
Người chơi nhấn Space
        |
DashInputAdapter (đọc input)
        |
DashCooldownBehaviour.TryUse()
        |
CooldownTimer.TryUse()
        |
true / false
        |
Phát hiệu ứng dash nếu true

Mỗi frame:
Time.deltaTime --> DashCooldownBehaviour --> CooldownTimer.Tick(dt)
~~~

Quy tắc trong `CooldownTimer` chỉ biết `float`, không cần biết `GameObject`, `Scene`, `MonoBehaviour` hoặc game đang chạy trên PC hay điện thoại. Vì thế phần lớn lỗi logic có thể bắt bằng test C# chạy nhanh.

## 4. Ví dụ hoàn chỉnh: lớp C# thuần CooldownTimer

Tạo file **`CooldownTimer.cs`**. Lớp này không `using UnityEngine`:

~~~csharp
using System;

public sealed class CooldownTimer
{
    private readonly float durationSeconds;
    private float remainingSeconds;

    public float RemainingSeconds => remainingSeconds;
    public bool IsReady => remainingSeconds <= 0f;

    public CooldownTimer(float durationSeconds)
    {
        if (float.IsNaN(durationSeconds) ||
            float.IsInfinity(durationSeconds) ||
            durationSeconds <= 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(durationSeconds),
                "Cooldown phải là số giây dương và hữu hạn.");
        }

        this.durationSeconds = durationSeconds;
        remainingSeconds = 0f; // Sẵn sàng ngay lúc khởi tạo.
    }

    public bool TryUse()
    {
        if (!IsReady)
        {
            return false;
        }

        remainingSeconds = durationSeconds;
        return true;
    }

    public void Tick(float deltaSeconds)
    {
        if (float.IsNaN(deltaSeconds) ||
            float.IsInfinity(deltaSeconds) ||
            deltaSeconds < 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(deltaSeconds),
                "Bước thời gian phải không âm và hữu hạn.");
        }

        remainingSeconds = Math.Max(0f, remainingSeconds - deltaSeconds);
    }

    public void Reset()
    {
        remainingSeconds = 0f;
    }
}
~~~

### Vì sao API này dễ kiểm thử?

- `TryUse()` trả **`true` hoặc `false`** để bên gọi biết hành động được chấp nhận mà không phải đọc một biến ẩn.
- `Tick(deltaSeconds)` nhận khoảng thời gian từ **tham số**, nên test có thể đưa vào chính xác 0,25 giây hay 1,75 giây. Không cần chờ thời gian thực.
- `RemainingSeconds` và `IsReady` là thuộc tính **chỉ đọc từ bên ngoài**: component khác không thể tùy tiện đặt một số âm làm hỏng state.
- Constructor kiểm tra giá trị không hợp lệ ngay tại ranh giới API, thay vì để lỗi lan vào `Update`.
- `Reset()` là thao tác có tên và ý nghĩa rõ ràng; không yêu cầu người dùng sửa trường nội bộ.

Lớp này không tạo GameObject, không gọi `Instantiate`, không phụ thuộc Inspector hay event loop Unity. `Math.Max` đến từ `System`, nên có thể chạy trong test EditMode mà không cần vào Play Mode.

**Hợp đồng thời gian:** timer sẽ giảm đúng theo **tổng các giá trị `deltaSeconds` mà bên gọi cung cấp**. Nếu bạn không gọi `Tick` khi trò chơi bị tạm dừng, timer dừng theo. Nếu muốn timer chạy theo thời gian thực khi pause, lớp adapter phải cấp nguồn thời gian phù hợp; không nên ẩn chính sách này trong core.

## 5. MonoBehaviour đóng vai trò adapter vòng đời

Tạo file **`DashCooldownBehaviour.cs`** trên một GameObject đang hoạt động:

~~~csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class DashCooldownBehaviour : MonoBehaviour
{
    [SerializeField, Min(0.01f)]
    private float cooldownSeconds = 2f;

    private CooldownTimer timer;

    public bool IsReady => timer != null && timer.IsReady;
    public float RemainingSeconds =>
        timer != null ? timer.RemainingSeconds : 0f;

    private void Awake()
    {
        try
        {
            timer = new CooldownTimer(cooldownSeconds);
        }
        catch (ArgumentOutOfRangeException exception)
        {
            Debug.LogException(exception, this);
            enabled = false;
        }
    }

    private void Update()
    {
        if (timer != null)
        {
            timer.Tick(Time.deltaTime);
        }
    }

    public bool TryUse()
    {
        return timer != null && timer.TryUse();
    }

    public void ResetCooldown()
    {
        if (timer != null)
        {
            timer.Reset();
        }
    }

    private void OnValidate()
    {
        if (float.IsNaN(cooldownSeconds) ||
            float.IsInfinity(cooldownSeconds))
        {
            cooldownSeconds = 2f;
        }

        cooldownSeconds = Mathf.Max(0.01f, cooldownSeconds);
    }
}
~~~

Phân chia trách nhiệm trong lớp này:

- `[SerializeField] private` cho phép **Inspector cấu hình** nhưng tránh để script khác gán trực tiếp giá trị tùy ý.
- `Awake` dựng core từ cấu hình và báo lỗi rõ ràng nếu giá trị không hợp lệ.
- `Update` là nơi duy nhất lấy `Time.deltaTime`, rồi chuyển thành tham số cho logic thuần.
- Các phương thức công khai `TryUse()` và `ResetCooldown()` là API cấp component, không phơi bày trường `timer`.
- `OnValidate` chỉ chuẩn hóa số đã serialize; không tìm GameObject hoặc khởi tạo Scene trong Editor.

Với thiết kế này, khi tắt component, `Update` ngừng gọi `Tick` nên **cooldown tạm dừng**. Khi bật lại, `Awake` không khởi tạo lần nữa: timer giữ thời gian còn lại. Nếu game của bạn yêu cầu **reset khi bật lại**, hãy định nghĩa chính sách đó rõ ràng và gọi `timer.Reset()` trong `OnEnable` (sau khi bảo đảm timer đã được tạo). Nếu muốn thời gian vẫn chạy khi component tắt, cần một nguồn cập nhật tồn tại độc lập với component này.

### Tách adapter input khỏi quy tắc

Tạo thêm file **`DashInputAdapter.cs`** và đặt cùng GameObject:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(DashCooldownBehaviour))]
public sealed class DashInputAdapter : MonoBehaviour
{
    private DashCooldownBehaviour cooldown;

    private void Awake()
    {
        cooldown = GetComponent<DashCooldownBehaviour>();
    }

    private void Update()
    {
        // Ví dụ dành cho cấu hình Legacy Input Manager.
        if (Input.GetKeyDown(KeyCode.Space) && cooldown.TryUse())
        {
            Debug.Log("Dash được chấp nhận.", this);
            // Nơi gọi thực thi animation/di chuyển của kỹ năng.
        }
    }
}
~~~

Ví dụ dùng API `Input.GetKeyDown` của **Legacy Input Manager** (phù hợp khi dự án bật Old hoặc Both trong Active Input Handling). Nếu dự án dùng **Input System** mới, thay phần đọc nút bằng callback/`InputAction` tương ứng; **không cần sửa `CooldownTimer`**.

Việc lấy component cùng GameObject trong `Awake` và dùng sau đó trong `Update` tránh phụ thuộc vào thứ tự khởi tạo giữa các script. `[RequireComponent]` giúp yêu cầu component cần thiết khi thêm script trong Editor; với các phụ thuộc qua GameObject khác vẫn cần thiết lập tham chiếu và kiểm tra dữ liệu.

**Chú ý:** `DashCooldownBehaviour` chỉ kiểm tra cooldown; “dash thành công” ở mức gameplay có thể còn cần kiểm tra trạng thái nhân vật, năng lượng, va chạm. Không nên buộc API này tự xử lý tất cả các điều kiện không thuộc trách nhiệm của nó.

## 6. Quản lý sự kiện theo OnEnable và OnDisable

Khi một đối tượng lắng nghe sự kiện từ đối tượng khác, subscription là một **phụ thuộc có vòng đời**: listener cần đăng ký lúc bắt đầu lắng nghe và hủy đăng ký khi ngừng lắng nghe. Điều này đặc biệt quan trọng nếu GameObject bị bật/tắt nhiều lần trong màn chơi.

Ví dụ file **`GoalSignal.cs`** phát sự kiện khi hoàn thành mục tiêu:

~~~csharp
using System;
using UnityEngine;

public sealed class GoalSignal : MonoBehaviour
{
    public event Action Completed;

    public void CompleteGoal()
    {
        Completed?.Invoke();
    }
}
~~~

File **`GoalListener.cs`** lắng nghe khi đang active:

~~~csharp
using UnityEngine;

public sealed class GoalListener : MonoBehaviour
{
    [SerializeField] private GoalSignal source;

    private void OnEnable()
    {
        if (source != null)
        {
            source.Completed += HandleCompleted;
        }
    }

    private void OnDisable()
    {
        if (source != null)
        {
            source.Completed -= HandleCompleted;
        }
    }

    private void HandleCompleted()
    {
        Debug.Log("Mục tiêu đã hoàn thành.", this);
    }
}
~~~

Trong Inspector, kéo GameObject chứa `GoalSignal` vào trường `source` của `GoalListener` trước khi bật listener. Kịch bản mong đợi: bật listener → đăng ký một lần → sự kiện được phát → xử lý một lần → tắt listener → ngừng nhận sự kiện → bật lại → đăng ký trở lại.

**Tránh đăng ký đồng thời trong `Awake` và `OnEnable`:** mỗi lần đăng ký `+=` đều thêm một handler; nếu không hủy cân đối, một sự kiện có thể gọi cùng handler nhiều lần. Nếu source được **đổi lúc runtime**, phải hủy đăng ký source cũ rồi đăng ký source mới; việc chỉ đổi trường `source` không tự chuyển subscription.

### Static event và Enter Play Mode Options

Sự kiện `static` và state tĩnh có vòng đời dài hơn một GameObject. Khi **Domain Reload** bị tắt trong Enter Play Mode Options, static state có thể **tồn tại qua nhiều lượt Play Mode** trong Editor. Điều đó có thể khiến listener cũ còn được lưu hoặc callback lặp ngoài dự kiến.

Với một nhóm sự kiện tĩnh do chính bạn quản lý, có thể chủ động reset sớm khi vào runtime:

~~~csharp
using System;
using UnityEngine;

public static class GameSignals
{
    public static event Action RoundEnded;

    public static void RaiseRoundEnded()
    {
        RoundEnded?.Invoke();
    }

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetOnPlayStart()
    {
        RoundEnded = null;
    }
}
~~~

Đây là lựa chọn cho **static event thuộc quyền sở hữu của bạn**, không phải chỉ dẫn xóa tùy ý mọi event hệ thống. Component listener vẫn cần đăng ký/hủy đăng ký đúng vòng đời. Nếu ứng dụng có các dịch vụ sống xuyên Scene bằng `DontDestroyOnLoad`, hãy xác định ai sở hữu chúng và lúc nào chúng được khởi tạo, reset, giải phóng.

## 7. Thiết kế hợp đồng API: input, output và dependency

Các quyết định sau giúp hạn chế sự phụ thuộc ẩn:

| Quyết định | Ví dụ nên dùng | Tránh phụ thuộc khó thấy |
| --- | --- | --- |
| Đặt tên theo ý nghĩa nghiệp vụ | `TryUse()`, `ApplyDamage(amount)`, `ResetCooldown()` | `DoStuff()`, `SetFlag()` không nói rõ hành vi. |
| Trả kết quả quan sát được | `bool TryUse()`; thuộc tính `IsReady` chỉ đọc | Bắt phía gọi đoán kết quả từ thay đổi trong Scene. |
| Truyền dữ liệu qua tham số | `Tick(float deltaSeconds)` | Đọc `Time.deltaTime` ngay trong thuật toán thuần. |
| Dùng dependency rõ ràng | Truyền interface qua constructor của lớp C# thuần | `FindObjectOfType` hoặc tìm singleton ngầm ở mọi lời gọi. |
| Giới hạn quyền sửa | `[SerializeField] private` và public getter | Public mutable field bị script khác sửa bất kỳ lúc nào. |
| Quy định giá trị biên | Kiểm tra thời lượng âm/NaN và báo lỗi | Trạng thái âm hoặc không xác định tích lũy đến frame sau. |
| Quản lý vòng đời | Đăng ký ở `OnEnable`, hủy ở `OnDisable` | Đăng ký một chiều làm callback vẫn chạy khi đối tượng tắt. |

**Ví dụ dependency injection nhỏ:** lưu điểm qua một interface để test có thể thay nơi lưu thực tế bằng fake trong bộ nhớ.

File **`IScoreStore.cs`**:

~~~csharp
public interface IScoreStore
{
    int Load();
    void Save(int score);
}
~~~

File **`ScoreService.cs`**:

~~~csharp
using System;

public sealed class ScoreService
{
    private readonly IScoreStore store;

    public ScoreService(IScoreStore store)
    {
        this.store = store ??
            throw new ArgumentNullException(nameof(store));
    }

    public int AddPoints(int amount)
    {
        if (amount < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(amount));
        }

        int next = checked(store.Load() + amount);
        store.Save(next);
        return next;
    }
}
~~~

Một triển khai dùng Unity có thể lưu điểm vào `PlayerPrefs`:

~~~csharp
using UnityEngine;

public sealed class PlayerPrefsScoreStore : IScoreStore
{
    private const string Key = "player.score";

    public int Load()
    {
        return PlayerPrefs.GetInt(Key, 0);
    }

    public void Save(int score)
    {
        PlayerPrefs.SetInt(Key, score);
    }
}
~~~

Trong lớp adapter Unity, bạn có thể tạo `new ScoreService(new PlayerPrefsScoreStore())` ở một điểm khởi tạo rõ ràng. `ScoreService` không biết dữ liệu được lưu ở `PlayerPrefs`, file hay máy chủ. **`PlayerPrefs` phù hợp cho ví dụ dữ liệu cục bộ đơn giản, không dành cho dữ liệu nhạy cảm hoặc cần chống chỉnh sửa**; nếu cần ghi xuống thiết bị ngay tại một mốc lưu, xem xét gọi `PlayerPrefs.Save()` có chủ đích, tránh ép ghi liên tục mỗi frame.

Không cần tạo interface cho **mọi** class. Nên đưa ra interface khi bạn có một **phụ thuộc biến đổi được hoặc tác dụng phụ** cần thay thế trong test, chẳng hạn nguồn thời gian, input, nơi lưu, giao tiếp mạng hoặc bộ phát âm thanh.

## 8. Tổ chức mã và ranh giới kiểm thử

Có thể tổ chức ví dụ thành các nhóm file:

~~~text
Assets/
  Scripts/
    Gameplay/
      CooldownTimer.cs          // Quy tắc C# thuần
      ScoreService.cs
      IScoreStore.cs
    UnityAdapters/
      DashCooldownBehaviour.cs // MonoBehaviour / Time
      DashInputAdapter.cs      // Input Unity
      PlayerPrefsScoreStore.cs // PlayerPrefs
      GoalSignal.cs
      GoalListener.cs
  Tests/
    EditMode/
      CooldownTimerTests.cs
      ScoreServiceTests.cs
    PlayMode/
      DashCooldownPlayModeTests.cs
~~~

Đường dẫn chỉ là **gợi ý sắp xếp trong ví dụ**, không bắt buộc dự án phải có đúng cấu trúc này. Nếu dự án dùng **Assembly Definition (.asmdef)**, hãy khai báo tham chiếu giữa assembly test và assembly chứa mã cần kiểm thử. Một bộ test EditMode nên tập trung vào logic ít phụ thuộc Unity; PlayMode dùng để xác nhận hành vi thật của GameObject/component và callback vòng đời.

### 8.1. Test EditMode: chạy nhanh, không cần Scene

Dùng **Unity Test Framework** và tạo test assembly kiểu **EditMode**. File **`CooldownTimerTests.cs`**:

~~~csharp
using System;
using NUnit.Framework;

public sealed class CooldownTimerTests
{
    [Test]
    public void TryUse_BlocksUntilCooldownElapsed()
    {
        var timer = new CooldownTimer(2f);

        Assert.IsTrue(timer.IsReady);
        Assert.IsTrue(timer.TryUse());
        Assert.IsFalse(timer.TryUse());

        timer.Tick(0.75f);
        Assert.That(timer.RemainingSeconds,
            Is.EqualTo(1.25f).Within(0.0001f));
        Assert.IsFalse(timer.TryUse());

        timer.Tick(1.25f);
        Assert.IsTrue(timer.IsReady);
        Assert.IsTrue(timer.TryUse());
    }

    [Test]
    public void InvalidTimeValues_ThrowMeaningfulError()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => new CooldownTimer(0f));
        Assert.Throws<ArgumentOutOfRangeException>(
            () => new CooldownTimer(float.NaN));
        Assert.Throws<ArgumentOutOfRangeException>(
            () => new CooldownTimer(-1f));

        var timer = new CooldownTimer(2f);
        Assert.Throws<ArgumentOutOfRangeException>(
            () => timer.Tick(-0.1f));
    }

    [Test]
    public void Reset_ClearsRemainingCooldown()
    {
        var timer = new CooldownTimer(5f);
        timer.TryUse();
        timer.Reset();

        Assert.AreEqual(0f, timer.RemainingSeconds);
        Assert.IsTrue(timer.IsReady);
    }
}
~~~

Test dùng dữ liệu **cố định** (0,75 giây, 1,25 giây) để kiểm chứng quy tắc. Không cần mô phỏng phím Space, chờ `WaitForSeconds` hoặc khởi tạo Scene. Giá trị số thực được so sánh với **sai số nhỏ** để tránh thất bại do biểu diễn `float`.

Test giả cho `IScoreStore` cũng không cần truy cập `PlayerPrefs`:

~~~csharp
using NUnit.Framework;

public sealed class ScoreServiceTests
{
    private sealed class FakeScoreStore : IScoreStore
    {
        public int Value;

        public int Load() => Value;
        public void Save(int score) => Value = score;
    }

    [Test]
    public void AddPoints_UpdatesStoreAndReturnsNewValue()
    {
        var fake = new FakeScoreStore { Value = 10 };
        var service = new ScoreService(fake);

        int result = service.AddPoints(5);

        Assert.AreEqual(15, result);
        Assert.AreEqual(15, fake.Value);
    }
}
~~~

Đây là **test thay thế dependency**: service thật chạy với nguồn lưu giả có hành vi chủ động kiểm soát. Trong game thật, adapter có thể thay fake bằng `PlayerPrefsScoreStore` mà không thay quy tắc cộng điểm.

### 8.2. Test PlayMode: xác nhận tích hợp với MonoBehaviour

Mã kế thừa `MonoBehaviour` phải gắn vào **GameObject** bằng API Unity như `AddComponent<T>()`; không viết `new DashCooldownBehaviour()`. Trong test assembly **PlayMode**, có thể kiểm tra adapter được khởi tạo và gọi được:

~~~csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class DashCooldownPlayModeTests
{
    [UnityTest]
    public IEnumerator ActiveComponent_InitializesAndAcceptsFirstUse()
    {
        GameObject go = new GameObject("Cooldown test object");

        try
        {
            var adapter = go.AddComponent<DashCooldownBehaviour>();
            // AddComponent trên GameObject active kích hoạt Awake.
            Assert.IsTrue(adapter.IsReady);
            Assert.IsTrue(adapter.TryUse());
            Assert.IsFalse(adapter.TryUse());
        }
        finally
        {
            Object.Destroy(go);
        }

        // Cho Unity xử lý hủy GameObject ở cuối frame.
        yield return null;
    }
}
~~~

Test này kiểm tra **sự phối hợp giữa GameObject, Awake và API component**, còn test EditMode phía trên kiểm tra chính xác toán học của cooldown. Nếu test thời gian bằng frame thực, hãy chấp nhận biến động nhỏ của `deltaTime` và chỉ kiểm chứng hành vi chịu ảnh hưởng bởi scheduler Unity; tránh biến test thành phép đo độ chính xác thời gian thực.

Mở **Window > General > Test Runner** (đường dẫn menu có thể khác giữa các phiên bản Unity) để chạy nhóm EditMode và PlayMode. Bảo đảm dự án đã có **Unity Test Framework** và các test assembly tham chiếu tới assembly chứa mã sản phẩm. Test EditMode không cần chạy game; test PlayMode yêu cầu môi trường Play.

### 8.3. Một tình huống test subscription

Để kiểm tra `GoalListener`, thiết lập một `GoalSignal` đã được gán vào trường `source` và một listener đang enabled:

1. Gọi `CompleteGoal()` một lần khi listener đang enabled: handler xử lý **một lần**.
2. Vô hiệu hóa listener rồi gọi `CompleteGoal()`: handler **không xử lý thêm**.
3. Bật lại listener và gọi `CompleteGoal()`: handler xử lý **đúng một lần nữa**, không nhân đôi.

Nếu muốn tự động kiểm tra thay vì chỉ nhìn `Debug.Log`, hãy để callback cập nhật một biến/test spy có thể quan sát hoặc đưa thao tác xử lý vào một lớp thuần mà test kiểm chứng được. Không nên dùng số lượng dòng log làm nguồn xác thực duy nhất của một test dài hạn.

## 9. Những ranh giới cần giữ khi mở rộng game

### 9.1. Time, input và vật lý

- **`Update` + `Time.deltaTime`:** phù hợp nhiều logic mỗi frame như bộ đếm hồi chiêu, hiệu ứng hoặc điều khiển không dùng physics step.
- **`FixedUpdate` + `Time.fixedDeltaTime`:** thường phù hợp tác động vật lý lên `Rigidbody`. Không tự chuyển mọi logic sang FixedUpdate chỉ vì muốn “ổn định”.
- **`Time.unscaledDeltaTime`:** phù hợp khi một bộ đếm cần chạy dù `Time.timeScale = 0`, chẳng hạn thông báo UI trong menu pause. Hãy chọn chính sách theo yêu cầu thiết kế.
- Input lấy từ **Legacy Input Manager** hoặc **Input System** nên đi qua adapter; core nhận lệnh/giá trị đã xử lý. `Input.GetKeyDown` trong Legacy Input thường cần đọc ở `Update` để không bỏ lỡ trạng thái theo frame.

### 9.2. Cấu hình và dữ liệu phiên chơi

- **Inspector/`[SerializeField]`** cung cấp cấu hình cho instance, ví dụ thời gian hồi chiêu. Đừng biến biến public thành giao diện sửa tự do của nhiều script.
- **ScriptableObject** thích hợp chia sẻ *configuration asset*, ví dụ thông số vũ khí. Nếu nhiều nhân vật dùng chung một asset, không mặc định dùng chính asset đó để chứa trạng thái có thể thay đổi riêng từng nhân vật trong runtime.
- Dữ liệu trạng thái riêng như `remainingSeconds` nên thuộc **instance cụ thể** (hoặc hệ thống state riêng). Tài nguyên prefab và asset có vòng đời khác instance đã Instantiate.

### 9.3. Tài nguyên, tác vụ dài hạn và đổi Scene

- Khi tự mở file, stream, native resource hoặc đăng ký dịch vụ bên ngoài, cần xác định nơi **hủy/Dispose** và trạng thái nào kết thúc quyền sở hữu. Đối với listener chỉ cần hoạt động khi enabled, `OnDisable` thường là nơi hủy đăng ký phù hợp.
- Coroutine hoặc tác vụ bất đồng bộ cần có chính sách **hủy** khi component ngừng hoạt động hay khi Scene unload. Đừng tự suy luận mọi coroutine đều dừng chỉ vì `enabled = false`; mức dừng còn tùy GameObject bị vô hiệu hóa hay chỉ tắt component.
- Một số API Unity chỉ được gọi từ **main thread**. Logic chạy trên thread/tác vụ nền không nên chạm trực tiếp `Transform`, `GameObject` hoặc các API engine không được công bố là thread-safe.
- Khi một service sống qua nhiều Scene, đừng giữ tham chiếu tới GameObject đã bị hủy mà không có chiến lược kiểm tra và thay thế. Các đối tượng kế thừa `UnityEngine.Object` còn có **quy tắc so sánh `null` đặc biệt** sau khi native object bị hủy.

### 9.4. Hiệu năng và khả năng bảo trì

Không cần tạo quá nhiều interface hoặc lớp adapter cho một hành vi đơn giản, nhưng khi có logic tính toán lặp lại, tác dụng phụ hoặc nhiều nguồn input, việc tách core thường có lợi. Không gọi `GetComponent`, tìm GameObject hay cấp phát đối tượng mới vô cớ **mỗi frame** khi có thể lưu tham chiếu hợp lệ từ lúc khởi tạo. Dùng **Unity Profiler** trên thiết bị đích để xác minh điểm nghẽn, thay vì tối ưu theo suy đoán.

## 10. Bài thực hành: triển khai và kiểm chứng API cooldown

### Chuẩn bị

Tạo một Scene 3D thử nghiệm. Tạo GameObject rỗng tên **`DashDemo`**, gắn `DashCooldownBehaviour` và `DashInputAdapter`, đặt **Cooldown Seconds = 2** trong Inspector. Sử dụng chế độ input phù hợp với ví dụ hoặc thay input adapter nếu dự án dùng Input System mới.

### Yêu cầu thực hiện

1. Trong `CooldownTimer`, đọc hợp đồng của `TryUse()`, `Tick()`, `Reset()`; giải thích vì sao các phương thức không truy cập `Time.deltaTime` trực tiếp.
2. Vào Play Mode, nhấn **Space** hai lần liên tiếp; quan sát thông báo chỉ xuất hiện khi lượt sử dụng được chấp nhận. Chờ đủ khoảng hồi chiêu và nhấn lại.
3. Dừng Play Mode. Chạy ba test EditMode trong `CooldownTimerTests`, xác nhận trường hợp thành công, bị từ chối, thời gian âm/không hợp lệ và reset.
4. Chạy PlayMode test để bảo đảm `Awake` tạo timer trước khi gọi `TryUse()` trên GameObject active.
5. Trong khi Play Mode, thử tắt `DashCooldownBehaviour` giữa thời gian hồi chiêu, sau đó bật lại. Quan sát chính sách **dừng thời gian khi component bị tắt** trong triển khai hiện tại.
6. Thử sửa adapter để sử dụng `Time.unscaledDeltaTime` thay `Time.deltaTime`, rồi kiểm tra hành vi khi `Time.timeScale` được đặt về 0 trong một phép thử có kiểm soát. Khôi phục `Time.timeScale = 1f` sau phép thử. Ghi lại vì sao chọn mỗi nguồn thời gian.
7. Tạo một GameObject khác với `GoalSignal`, gán cho `GoalListener` và thử tắt/bật listener vài lần trước khi phát sự kiện. Xác nhận số lần callback không bị nhân đôi.

### Tự đối chiếu kết quả

| Tình huống | Kết quả mong đợi | Kiến thức được kiểm chứng |
| --- | --- | --- |
| Timer mới tạo, `TryUse()` lần đầu | `true`, còn 2 giây | Khởi tạo hợp lệ, có kết quả rõ ràng. |
| `TryUse()` liên tiếp khi chưa `Tick` đủ | `false` | Luật chơi độc lập với số lần nhấn nút. |
| Sau `Tick(0.5f)` | Còn 1,5 giây | API nhận thời gian từ bên ngoài, đo được bằng test. |
| Tiếp tục `Tick(1.5f)` | Còn 0, `IsReady == true` | Tính toán trạng thái deterministic theo dữ liệu đầu vào. |
| Tắt adapter 1 giây rồi bật lại | Thời gian còn lại gần như giữ nguyên trong quãng tắt | Chính sách gắn với vòng đời `Update` hiện tại. |
| Listener tắt khi signal phát | Không gọi handler của listener đang tắt | Hủy subscription tại `OnDisable`. |
| Listener bật lại sau vài lượt | Mỗi signal chỉ gọi một handler | Đăng ký/hủy đăng ký cân bằng. |

**Câu hỏi tự kiểm tra:**

1. Vì sao một test `CooldownTimer` có thể chạy trong EditMode mà không cần Scene? **Vì class chỉ phụ thuộc kiểu C# và tham số đầu vào, không dùng callback Unity.**
2. Có nên dùng `new DashCooldownBehaviour()` để test không? **Không.** `MonoBehaviour` phải được Unity tạo/gắn qua GameObject; hãy dùng PlayMode test cho adapter.
3. Vì sao đặt `+=` trong `OnEnable` mà không có `-=` trong `OnDisable` nguy hiểm? **Mỗi lần bật lại có thể thêm handler, làm callback chạy nhiều lần hoặc giữ tham chiếu ngoài ý muốn.**
4. Khi `Time.timeScale = 0`, bộ đếm dùng `Time.deltaTime` trong `Update` có tiếp tục giảm không? **Không đáng kể hoặc bằng 0 tùy tình huống;** nếu cần chạy trong pause, phải chọn nguồn thời gian không bị scale như `Time.unscaledDeltaTime`.
5. Có cần interface cho `CooldownTimer` không? **Chưa bắt buộc.** API đã thuần và kiểm thử trực tiếp; chỉ thêm abstraction khi xuất hiện phụ thuộc/biến thể có lý do rõ ràng.

## 11. Lỗi thường gặp khi thiết kế API Unity

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Test phải mở Scene và chờ vài giây mới kiểm tra được phép trừ thời gian | Luật chơi đọc `Time.deltaTime` trực tiếp | Tách logic nhận `deltaSeconds` và test bằng giá trị tự cấp. |
| `NullReferenceException` khi một script gọi script khác trong `Awake` | Ngầm phụ thuộc thứ tự khởi tạo giữa đối tượng | Dùng phụ thuộc qua Inspector, cấu hình rõ ràng; khởi tạo có hợp đồng hoặc gọi sau thời điểm sẵn sàng. |
| GameObject tắt rồi bật, callback chạy hai hoặc ba lần | Subscription nhiều lần không cân đối | Cặp `OnEnable`/`OnDisable`, kiểm tra logic thay đổi source. |
| Dữ liệu cooldown mất hoặc không reset như mong muốn | Chưa định nghĩa chính sách tái kích hoạt | Chọn rõ **giữ, reset, hoặc tiếp tục thời gian**; thực thi ở callback phù hợp. |
| PlayMode test `new MonoBehaviour()` không tạo vòng đời thực | Bỏ qua cơ chế GameObject/Component của engine | `new GameObject()` + `AddComponent<T>()` trong môi trường Unity. |
| Luật điểm số ghi thật vào `PlayerPrefs` mỗi lần test | Logic phụ thuộc trực tiếp nơi lưu | Truyền `IScoreStore` và dùng fake trong EditMode test. |
| Nhiều class cùng sửa dữ liệu trên ScriptableObject asset | Nhầm tài nguyên cấu hình chung với state phiên chơi riêng | Đặt trạng thái runtime trong instance hoặc bản sao dữ liệu phù hợp. |
| Static event bị gọi trùng sau nhiều lần Play trong Editor | State giữ qua lượt Play khi Domain Reload tắt | Reset static state có chủ đích và hủy subscription đúng vòng đời. |
| Tối ưu hóa mọi `Update` bằng cache hoặc singleton phức tạp | Chưa xác định điểm nghẽn thực | Dùng Profiler, rồi mới cải tiến đoạn code có số đo. |

## Ghi nhớ

API C# dễ kiểm thử có **đầu vào tường minh, đầu ra có thể quan sát, trạng thái được bảo vệ và phụ thuộc dễ thay thế**. Với Unity, đặt luật gameplay vào lớp C# thuần khi thích hợp, dùng `MonoBehaviour` để kết nối Scene/input/thời gian, khởi tạo trong `Awake`, đăng ký/hủy sự kiện theo `OnEnable`/`OnDisable`, cập nhật theo `Update` hoặc `FixedUpdate` đúng mục đích. **EditMode test** kiểm chứng quy tắc nhanh và xác định; **PlayMode test** kiểm chứng phần tích hợp và vòng đời GameObject. Khi mở rộng sang prefab, vật lý, giao diện, âm thanh và lưu dữ liệu, giữ ranh giới này để hạn chế lỗi theo thời điểm chạy và dễ đo hiệu năng trên thiết bị thực.
