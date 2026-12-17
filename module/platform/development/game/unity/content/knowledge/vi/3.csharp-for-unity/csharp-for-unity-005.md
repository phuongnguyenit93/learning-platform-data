# Áp dụng delegate, event và lambda cho giao tiếp giữa các thành phần

> **Chương:** C# cho Unity  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **delegate**, **event** và **biểu thức lambda** trong C#; nêu được mối quan hệ giữa chúng.
2. Thiết kế giao tiếp kiểu **phát sự kiện – nhận sự kiện** giữa các `MonoBehaviour` để tránh một thành phần phải điều khiển trực tiếp mọi thành phần khác.
3. Dùng `Action`, `Func`, `event`, toán tử `+=`/`-=` và `?.Invoke(...)` trong ví dụ Unity có thể chạy được.
4. Đăng ký và hủy đăng ký đúng vòng đời đối tượng, đặc biệt khi bật/tắt GameObject, đổi scene hoặc dùng sự kiện `static`.
5. Viết lambda có tham số, biến được capture và biết cách tránh lỗi hủy đăng ký bằng lambda khác instance.
6. Chọn giữa gọi phương thức trực tiếp, C# event và `UnityEvent` theo nhu cầu tổ chức gameplay, UI và công cụ Inspector.

## 1. Bài toán: một thay đổi, nhiều thành phần cần phản ứng

Giả sử trong trò chơi Unity, nhân vật bị trừ máu. Ít nhất ba hệ thống có thể cần biết việc đó:

- **HUD** cập nhật thanh máu trên Canvas.
- **Âm thanh** phát hiệu ứng khi nhân vật chết.
- **Game flow** chuyển sang trạng thái thua hoặc hiện màn hình kết thúc.

Cách đơn giản là cho `PlayerHealth` giữ tham chiếu tới `HealthBarUI`, `AudioSource` và `GameManager`, rồi gọi từng đối tượng. Cách này vẫn dùng được với dự án nhỏ, nhưng càng nhiều hệ thống cần phản ứng thì `PlayerHealth` càng phải biết về những thành phần vốn không thuộc trách nhiệm quản lý máu. Thêm hoặc bỏ một hiệu ứng có thể buộc sửa mã quản lý máu.

Với **event**, `PlayerHealth` chỉ thông báo **đã có chuyện gì xảy ra**. Các thành phần khác tự quyết định có lắng nghe và phản ứng hay không:

```mermaid
flowchart TD
    D[Gameplay gây sát thương] --> H[PlayerHealth.TakeDamage]
    H --> C{Máu có thay đổi?}
    C -- Có --> E[Phát HealthChanged]
    E --> U[HealthBarUI cập nhật thanh máu]
    E --> V[Hiệu ứng cảnh báo máu thấp]
    C -- Máu vừa về 0 --> X[Phát Died]
    X --> A[DeathSoundListener phát âm thanh]
    X --> G[Điều khiển màn hình Game Over]
```

Mô hình này thường được gọi là **publisher–subscriber** (bên phát – bên đăng ký nhận). Bên phát không cần biết danh sách cụ thể những lớp giao diện hoặc âm thanh đang quan tâm tới sự kiện. Bên nhận vẫn cần cách lấy tham chiếu tới bên phát, chẳng hạn qua trường `[SerializeField]` trong Inspector, một đối tượng điều phối hoặc cơ chế cung cấp phụ thuộc khác. Event giảm sự phụ thuộc **theo chiều bên phát → bên nhận**, không tự làm mất mọi phụ thuộc trong hệ thống.

## 2. Delegate: tham chiếu có kiểu tới phương thức

**Delegate** là kiểu đại diện cho một hoặc nhiều phương thức có chữ ký tương thích. Chữ ký gồm kiểu tham số và kiểu trả về. Delegate cho phép **truyền hành vi như dữ liệu**: lưu phương thức vào biến, chuyển nó cho hàm khác hoặc gọi sau khi một điều kiện được đáp ứng.

```csharp
using System;
using UnityEngine;

public class DelegateDemo : MonoBehaviour
{
    private delegate void MessageHandler(string message);

    private void Start()
    {
        MessageHandler handler = PrintMessage;
        handler += PrintWithPrefix;
        handler("Mở màn chơi");
    }

    private void PrintMessage(string message)
    {
        Debug.Log(message);
    }

    private void PrintWithPrefix(string message)
    {
        Debug.Log("[GAME] " + message);
    }
}
```

Ở đây `MessageHandler` có chữ ký `void (string)`; cả `PrintMessage` và `PrintWithPrefix` đều phù hợp. Toán tử `+=` thêm một phương thức vào **danh sách gọi** của multicast delegate; khi gọi `handler(...)`, các phương thức được thực thi theo thứ tự đăng ký. `-=` loại bỏ một mục phù hợp khỏi danh sách gọi. Delegate có thể bằng `null` nếu chưa được gán phương thức nào.

C# cung cấp sẵn các kiểu generic thông dụng để không cần khai báo delegate mới cho mọi trường hợp:

| Kiểu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `Action` | Phương thức không nhận tham số, trả về `void`. | `Action onDeath` |
| `Action<T>` | Nhận một tham số kiểu `T`, trả về `void`. | `Action<int> onScoreChanged` |
| `Action<T1, T2>` | Nhận hai tham số, trả về `void`. | `Action<int, int> onHealthChanged` |
| `Func<TResult>` | Không nhận tham số, trả về `TResult`. | `Func<bool> isPaused` |
| `Func<T, TResult>` | Nhận một tham số, trả về một kết quả. | `Func<int, bool> isPositive` |
| Delegate tự định nghĩa | Hữu ích khi muốn đặt tên có ý nghĩa cho một chữ ký hoặc cần kiểu delegate riêng. | `delegate void DamageReceived(int amount);` |

Ví dụ sử dụng `Action` và `Func`:

```csharp
Action<int> reportScore = score => Debug.Log($"Điểm: {score}");
reportScore(100);

Func<int, int, int> add = (a, b) => a + b;
int total = add(4, 6); // 10
```

`Func` thường dùng khi muốn nhận kết quả tính toán; event thông báo biến cố thường dùng delegate trả về `void` như `Action`. Có thể kết hợp nhiều phương thức vào delegate trả về giá trị, nhưng khi gọi thông thường chỉ **giá trị trả về của phương thức cuối** được nhận; do đó multicast delegate không phải cách phù hợp để tổng hợp nhiều câu trả lời.

## 3. Event: cho phép đăng ký mà bảo vệ quyền phát thông báo

Khai báo một trường delegate public như sau có rủi ro:

```csharp
public Action<int> ScoreChanged;
```

Mã ở lớp khác có thể vô tình gán đè `ScoreChanged = ...`, xóa toàn bộ listener bằng `ScoreChanged = null`, hoặc tự gọi nó để giả lập thay đổi điểm. Thay bằng **C# event**:

```csharp
public event Action<int> ScoreChanged;
```

Đối với một event thông thường được khai báo theo dạng này, mã ở bên ngoài lớp phát chỉ có thể **đăng ký bằng `+=`** và **hủy đăng ký bằng `-=`**. Việc gọi event hay gán lại toàn bộ danh sách handler thuộc quyền của lớp khai báo event.

```csharp
// Trong lớp phát sự kiện:
ScoreChanged?.Invoke(newScore);

// Trong lớp nghe sự kiện:
scoreSystem.ScoreChanged += HandleScoreChanged;
scoreSystem.ScoreChanged -= HandleScoreChanged;
```

Biểu thức `?.Invoke(...)` có nghĩa là **chỉ gọi nếu có người đăng ký** (event khác `null`). Mỗi listener được gọi **đồng bộ** trong lần phát đó; event không tự tạo luồng mới, không tự trì hoãn sang frame sau và không ghi nhớ thông báo để gửi cho listener đăng ký muộn. Nếu một listener ném exception chưa được xử lý, việc phát có thể bị ngắt trước khi các listener còn lại nhận sự kiện.

### Chọn tên và dữ liệu sự kiện

Một tên dạng quá khứ như `HealthChanged`, `Died`, `ItemCollected` biểu đạt **điều vừa xảy ra**. Dữ liệu đi kèm nên đủ để listener làm việc mà không phải liên tục hỏi ngược lại bên phát. Chẳng hạn `HealthChanged` mang `(currentHealth, maxHealth)`; `ItemCollected` có thể mang mã vật phẩm hoặc thông tin cụ thể mà hệ thống khác cần.

Không cần phát event trong mọi `Update()` nếu giá trị không đổi. Thay vào đó, phát đúng thời điểm trạng thái thật sự thay đổi, như sau khi nhận sát thương, hồi máu hoặc cập nhật điểm.

## 4. Ví dụ Unity đầy đủ: quản lý máu phát hai sự kiện

Ví dụ này dùng ba script riêng: `PlayerHealth` quản lý trạng thái; `HealthBarUI` hiển thị thanh máu; `DeathSoundListener` phát âm thanh khi máu về 0. Các script minh họa cách giao tiếp giữa GameObject trong một scene có hệ thống UI và âm thanh.

### 4.1. Bên phát: `PlayerHealth.cs`

```csharp
using System;
using UnityEngine;

public class PlayerHealth : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public int MaxHealth => Mathf.Max(1, maxHealth);
    public int CurrentHealth { get; private set; }

    public event Action<int, int> HealthChanged;
    public event Action Died;

    private void Awake()
    {
        CurrentHealth = MaxHealth;
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0) return;

        int nextHealth = Mathf.Max(0, CurrentHealth - amount);
        if (nextHealth == CurrentHealth) return;

        CurrentHealth = nextHealth;
        HealthChanged?.Invoke(CurrentHealth, MaxHealth);

        if (CurrentHealth == 0)
        {
            Died?.Invoke();
        }
    }
}
```

**Phân tích:** `Awake()` khởi tạo trạng thái máu; `TakeDamage()` kiểm tra đầu vào, giới hạn máu không xuống dưới 0 và chỉ phát `HealthChanged` sau khi thực sự cập nhật trạng thái. Event `Died` được phát khi máu vừa về 0. Những lần gọi gây sát thương tiếp theo đều thoát sớm, nên không phát `Died` lặp lại. Trường `maxHealth` được chỉnh trong Inspector; `[Min(1)]` hỗ trợ giới hạn khi nhập, còn thuộc tính `MaxHealth` vẫn phòng giá trị nhỏ hơn 1 do mã hoặc dữ liệu không hợp lệ.

Điểm đáng chú ý: `PlayerHealth` **không khai báo biến tham chiếu** tới thanh máu, Canvas, `AudioSource` hay màn hình Game Over. Logic về sức khỏe vẫn có thể hoạt động ngay cả khi không có listener.

### 4.2. Listener cập nhật HUD: `HealthBarUI.cs`

Ví dụ sử dụng `Slider` của `UnityEngine.UI` (hệ UI Canvas/uGUI):

```csharp
using UnityEngine;
using UnityEngine.UI;

public class HealthBarUI : MonoBehaviour
{
    [SerializeField] private PlayerHealth playerHealth;
    [SerializeField] private Slider healthSlider;

    private void OnEnable()
    {
        if (playerHealth == null) return;

        playerHealth.HealthChanged += UpdateSlider;
        Refresh();
    }

    private void Start()
    {
        // Đồng bộ sau khi các Awake của đối tượng đang hoạt động hoàn tất.
        Refresh();
    }

    private void OnDisable()
    {
        if (playerHealth != null)
        {
            playerHealth.HealthChanged -= UpdateSlider;
        }
    }

    private void Refresh()
    {
        if (playerHealth != null)
        {
            UpdateSlider(playerHealth.CurrentHealth, playerHealth.MaxHealth);
        }
    }

    private void UpdateSlider(int current, int maximum)
    {
        if (healthSlider == null) return;

        healthSlider.minValue = 0;
        healthSlider.maxValue = maximum;
        healthSlider.value = current;
    }
}
```

`OnEnable()` đăng ký để UI nhận các lần thay đổi tiếp theo. `Refresh()` cũng đọc **trạng thái hiện tại**, vì một listener đăng ký muộn không tự nhận các event đã diễn ra. `Start()` làm thêm một lần đồng bộ sau giai đoạn khởi tạo các đối tượng đang hoạt động trong scene ban đầu. Nếu UI bị tắt và bật lại, `OnEnable()` đăng ký và đồng bộ lại giá trị. `OnDisable()` hủy đăng ký để listener không còn nhận thông báo khi thành phần bị vô hiệu hóa.

Trong dự án thực tế, cần bảo đảm `playerHealth` và `healthSlider` được gán đúng trước khi sử dụng. Nếu đối tượng phát sự kiện được thay thế ngay trong lúc chơi, hệ thống phải hủy đăng ký với **đối tượng cũ** trước khi đăng ký với đối tượng mới; việc chỉ sửa tham chiếu trong Inspector hoặc trong một biến không tự chuyển listener.

### 4.3. Listener độc lập phát âm thanh: `DeathSoundListener.cs`

```csharp
using UnityEngine;

public class DeathSoundListener : MonoBehaviour
{
    [SerializeField] private PlayerHealth playerHealth;
    [SerializeField] private AudioSource audioSource;
    [SerializeField] private AudioClip deathClip;

    private void OnEnable()
    {
        if (playerHealth != null)
        {
            playerHealth.Died += PlayDeathSound;
        }
    }

    private void OnDisable()
    {
        if (playerHealth != null)
        {
            playerHealth.Died -= PlayDeathSound;
        }
    }

    private void PlayDeathSound()
    {
        if (audioSource != null && deathClip != null)
        {
            audioSource.PlayOneShot(deathClip);
        }
    }
}
```

`DeathSoundListener` phản ứng với `Died` nhưng không cần biết phương thức `TakeDamage()` được gọi từ hệ thống va chạm, một bẫy trong màn chơi hay kỹ năng đối thủ. Cần bố trí `AudioSource` trên đối tượng tiếp tục hoạt động đủ lâu để âm thanh phát xong; tắt hoặc hủy ngay GameObject mang nguồn âm có thể làm âm thanh bị ngắt.

### 4.4. Thiết lập và chạy thử trong Unity Editor

1. Tạo GameObject `Player`, thêm component `PlayerHealth`; giữ `Max Health = 100`.
2. Tạo `Canvas` và một UI `Slider`, tạo GameObject mang `HealthBarUI` rồi kéo tham chiếu `Player` cùng `Slider` vào các trường tương ứng trong Inspector.
3. Tạo GameObject `AudioController`, thêm `AudioSource` và `DeathSoundListener`; gán `Player`, `AudioSource` và một `AudioClip` phù hợp. Để `AudioSource` không tự phát khi khởi động, có thể bỏ chọn **Play On Awake**.
4. Gắn script thử dưới đây lên một GameObject, gán tham chiếu `Player`. Khi đang ở **Play Mode**, mở menu ngữ cảnh của component và chọn **Take 25 Damage** bốn lần:

```csharp
using UnityEngine;

public class DamageDebugTrigger : MonoBehaviour
{
    [SerializeField] private PlayerHealth playerHealth;

    [ContextMenu("Take 25 Damage")]
    private void TakeTestDamage()
    {
        if (Application.isPlaying && playerHealth != null)
        {
            playerHealth.TakeDamage(25);
        }
    }
}
```

**Kết quả dự kiến:** thanh máu từ 100 giảm lần lượt còn 75, 50, 25, 0; khi về 0, âm thanh chết được yêu cầu phát một lần. Lần gọi thứ năm không làm giảm máu dưới 0 và không phát thêm `Died`. Nếu không thấy phản hồi, kiểm tra các tham chiếu được kéo trong Inspector, trạng thái bật/tắt của listener, thiết lập `Slider`, `AudioClip` và âm lượng trước khi sửa logic event.

Mô hình này có thể mở rộng: một `GameOverController` khác đăng ký `Died` để hiện menu; không cần thay đổi `PlayerHealth`. Khi chuyển sang hệ thống **UI Toolkit** hoặc cơ chế âm thanh khác, chỉ phải thay cách hiện thực ở listener tương ứng.

## 5. Lambda: viết hành vi ngắn ngay tại nơi sử dụng

**Biểu thức lambda** là cách viết gọn một hàm ẩn danh. Cú pháp `thamSo => bieuThuc` hoặc `(thamSo1, thamSo2) => { ... }` có thể chuyển thành một delegate tương thích. Ví dụ:

```csharp
Action sayHello = () => Debug.Log("Xin chào!");
Action<int> showScore = score => Debug.Log($"Score = {score}");
Func<int, bool> isLow = health => health < 30;

sayHello();
showScore(200);
bool low = isLow(20); // true
```

Trong Unity, lambda hữu ích để phản ứng ngắn, nhất là khi cần **sử dụng thêm tham số hoặc dữ liệu tại vị trí đăng ký**. Ví dụ listener phát cảnh báo khi nhận `HealthChanged`:

```csharp
using System;
using UnityEngine;

public class LowHealthWarning : MonoBehaviour
{
    [SerializeField] private PlayerHealth playerHealth;
    [SerializeField, Range(0f, 1f)] private float warningRatio = 0.3f;

    private Action<int, int> healthHandler;

    private void OnEnable()
    {
        if (playerHealth == null) return;

        healthHandler = (current, maximum) =>
        {
            if (current > 0 && current <= maximum * warningRatio)
            {
                Debug.Log("Cảnh báo: máu đang thấp!", this);
            }
        };

        playerHealth.HealthChanged += healthHandler;
    }

    private void OnDisable()
    {
        if (playerHealth != null && healthHandler != null)
        {
            playerHealth.HealthChanged -= healthHandler;
        }

        healthHandler = null;
    }
}
```

Ví dụ trên minh họa **cú pháp** và cách lưu tham chiếu delegate để gỡ listener; thông báo có thể xuất hiện mỗi lần máu thay đổi trong vùng thấp. Nếu thiết kế yêu cầu **chỉ cảnh báo khi lần đầu vượt qua ngưỡng**, cần lưu trạng thái và so sánh mức trước/sau thay vì log ở mọi lần gọi. Nếu cần cảnh báo ngay lúc UI được bật khi máu đã thấp, cũng phải đọc trạng thái hiện tại vì event không phát lại lịch sử.

### Lambda capture biến từ phạm vi bên ngoài

Lambda có thể dùng biến nằm ngoài thân của nó. C# gọi hành vi này là **capture**; biến được capture có thể tiếp tục tồn tại theo thời gian sống của delegate.

```csharp
int bonus = 10;
Func<int, int> addBonus = score => score + bonus;

Debug.Log(addBonus(5)); // 15
bonus = 20;
Debug.Log(addBonus(5)); // 25, vì lambda tham chiếu biến bonus
```

Điều này tiện khi callback cần tham số cấu hình, nhưng có những hệ quả cần kiểm soát:

- Nếu lambda giữ tham chiếu tới đối tượng lớn hoặc một `MonoBehaviour`, sự kiện sống lâu có thể kéo dài thời gian sống của tham chiếu đó; cần hủy đăng ký khi không còn cần.
- Nếu tạo nhiều lambda trong vòng lặp `for`, tránh dùng trực tiếp biến đếm có thể thay đổi sau khi vòng lặp kết thúc. Hãy tạo một biến cục bộ trong **từng lượt** trước khi capture:

```csharp
var callbacks = new Action[3];

for (int i = 0; i < callbacks.Length; i++)
{
    int itemIndex = i;
    callbacks[i] = () => Debug.Log($"Chọn mục {itemIndex}");
}

callbacks[0](); // Chọn mục 0
callbacks[2](); // Chọn mục 2
```

- Tránh tạo callback mới mỗi frame hoặc trong các đường xử lý rất thường xuyên nếu không cần thiết; các closure có capture có thể tạo cấp phát bộ nhớ và góp phần gây áp lực GC. Hãy dùng phương thức đặt tên hoặc tái sử dụng delegate khi thích hợp, rồi kiểm chứng bằng Profiler trên thiết bị đích.

## 6. Lỗi phổ biến: đăng ký bằng một lambda, hủy bằng lambda khác

Đoạn mã dưới đây **không hủy listener đã đăng ký**:

```csharp
// Sai: đây là hai biểu thức lambda riêng biệt.
playerHealth.HealthChanged += (current, max) => Debug.Log(current);
playerHealth.HealthChanged -= (current, max) => Debug.Log(current);
```

Hai biểu thức lambda viết ở hai vị trí khác nhau thường tạo ra các delegate không tương đương để hủy đăng ký. Khi đối tượng bật/tắt nhiều lần, callback cũ có thể bị giữ lại và log hoặc xử lý lặp. Cách sửa: **đặt tên phương thức** hoặc **lưu đúng delegate instance** đã sử dụng với `+=`.

```csharp
// Cách A: dùng phương thức có tên, dễ đọc và dễ gỡ.
playerHealth.HealthChanged += HandleHealthChanged;
playerHealth.HealthChanged -= HandleHealthChanged;

// Cách B: dùng cùng một biến delegate đã lưu.
healthHandler = (current, max) => Debug.Log(current);
playerHealth.HealthChanged += healthHandler;
playerHealth.HealthChanged -= healthHandler;
```

Đây là **hai lựa chọn độc lập**, không phải mã cần thực hiện đồng thời trong cùng một listener. `HandleHealthChanged` phải là phương thức có chữ ký `void HandleHealthChanged(int current, int max)`.

## 7. Chọn thời điểm đăng ký và hủy theo vòng đời Unity

Một C# event giữ tham chiếu tới handler của những người đăng ký. Nếu nguồn phát còn sống mà listener không còn cần nhận sự kiện, việc không hủy đăng ký có thể gây hành vi thừa, lỗi đối tượng đã bị hủy hoặc giữ tham chiếu ngoài ý muốn.

| Tình huống | Cách tiếp cận thường phù hợp | Điều cần lưu ý |
| --- | --- | --- |
| Listener chỉ phản ứng khi GameObject/component đang bật | `+=` trong `OnEnable()`, `-=` trong `OnDisable()` | Khi bật lại, đồng bộ trạng thái hiện tại nếu trước đó bỏ lỡ thay đổi. |
| Listener cần nhận thông báo ngay cả khi component đang tắt | Đăng ký ở giai đoạn khởi tạo và hủy ở `OnDestroy()` theo thiết kế | Phải hiểu rõ mục đích, thứ tự khởi tạo và thời điểm nguồn phát tồn tại. |
| Listener theo dõi đối tượng có thể thay trong khi chơi | Hủy khỏi nguồn cũ, đổi tham chiếu, rồi đăng ký nguồn mới | `-=` phải dùng đúng **nguồn phát cũ** và đúng delegate đã đăng ký. |
| Event `static`, manager sống qua nhiều scene | Luôn có quy trình hủy đăng ký rõ ràng | Static event sống độc lập với instance, có thể giữ listener của scene cũ. |
| Nhiều listener nhận một event | Giữ handler ngắn, tránh tác dụng phụ không mong muốn | Event mặc định gọi đồng bộ; lỗi hoặc xử lý nặng ở listener ảnh hưởng luồng phát. |

Vòng đời `OnEnable`/`OnDisable` thường phù hợp cho HUD, hiệu ứng hoặc đối tượng tồn tại theo scene. Không đăng ký cùng một handler lặp nhiều lần mà không gỡ tương ứng. Với `static event`, cần cẩn thận thêm khi dùng tùy chọn Editor **Enter Play Mode** tắt Domain Reload: biến và event static có thể tồn tại qua những lần vào Play Mode; vì vậy phải có chính sách reset/hủy phù hợp với kiến trúc dự án.

**Đừng nhầm callback vòng đời Unity với C# event:** `Awake`, `Start`, `Update`, `OnTriggerEnter` là các phương thức thông báo do Unity gọi theo quy tắc engine; một `public event Action ...` là thông báo do **mã của bạn** phát bằng `Invoke`.

## 8. C# event, gọi trực tiếp và UnityEvent khác nhau thế nào?

Unity còn có `UnityEvent` trong namespace `UnityEngine.Events`, thường dùng cho UI hoặc khi muốn cấu hình callback trong Inspector. Đây là cơ chế event do Unity cung cấp, khác với từ khóa `event` của C#.

| Cơ chế | Điểm mạnh | Trường hợp phù hợp |
| --- | --- | --- |
| **Gọi trực tiếp** `target.Method()` | Rõ ràng, đơn giản; phù hợp khi một đối tượng chủ động yêu cầu đối tượng khác làm việc. | `DamageSystem` gọi `PlayerHealth.TakeDamage(10)`. |
| **C# `event Action<...>`** | Bên phát kiểm soát quyền thông báo; listener đăng ký bằng mã; quan hệ một–nhiều. | Thay đổi máu, điểm, nhiệm vụ, trạng thái gameplay. |
| **`UnityEvent`** | Có thể cấu hình các phản ứng trong Inspector; cũng hỗ trợ listener từ mã. | Button UI, tương tác được designer cấu hình trực quan. |

Ví dụ dùng `Button.onClick` của hệ UI Canvas (đây là `UnityEvent`):

```csharp
using UnityEngine;
using UnityEngine.UI;

public class MenuButtonListener : MonoBehaviour
{
    [SerializeField] private Button playButton;

    private void OnEnable()
    {
        if (playButton != null)
            playButton.onClick.AddListener(HandlePlayClick);
    }

    private void OnDisable()
    {
        if (playButton != null)
            playButton.onClick.RemoveListener(HandlePlayClick);
    }

    private void HandlePlayClick()
    {
        Debug.Log("Người dùng chọn Play");
    }
}
```

Với `UnityEvent`, runtime listener được thêm bằng `AddListener` và gỡ bằng `RemoveListener`; với C# event, dùng `+=` và `-=`. `RemoveListener` dùng để gỡ listener thêm bằng mã tương ứng; các listener cấu hình sẵn trong Inspector (persistent listener) được quản lý theo cơ chế khác. Nếu dùng lambda cho `AddListener`, cũng nên giữ đúng tham chiếu `UnityAction` để `RemoveListener` về sau.

**Lưu ý về mục đích:** một lời gọi yêu cầu hành động (ví dụ `TakeDamage(10)`) khác về nghĩa với thông báo hành động đã xảy ra (ví dụ `HealthChanged`). Event phù hợp với phát thông tin về thay đổi; nó không nhất thiết thay thế mọi cuộc gọi phương thức trực tiếp.

## 9. Thiết kế giao tiếp event trong dự án có nhiều hệ thống

Khi xây dựng scene với GameObject/prefab, vật lý, hình ảnh, âm thanh và tài nguyên, nên áp dụng một số nguyên tắc thực tế:

1. **Xác định bên sở hữu trạng thái.** `PlayerHealth` sở hữu máu; hệ thống điểm sở hữu điểm; hệ thống nhiệm vụ sở hữu tiến trình. Bên sở hữu trạng thái là nơi thích hợp để phát thông báo rằng trạng thái đã thay đổi.
2. **Phát event sau khi cập nhật trạng thái.** Listener nhận dữ liệu mới nhất. Nếu một sự kiện biểu diễn *yêu cầu* hoặc *trước khi thay đổi*, hãy đặt tên khác và xác định rõ hợp đồng.
3. **Chọn dữ liệu truyền tối thiểu nhưng đủ dùng.** Tránh buộc HUD phải tìm nhiều component chỉ để tính phần trăm máu khi event đã có thể gửi `(current, maximum)`.
4. **Quản lý vòng đời tham chiếu.** Prefab nhân vật có thể bị tạo lại; các listener phải gắn với đúng instance. Khi scene được dỡ hoặc object bị hủy, xử lý hủy đăng ký tương ứng.
5. **Giữ listener tập trung vào một trách nhiệm.** HUD điều khiển UI, âm thanh điều khiển audio, điều phối gameplay quyết định trạng thái ván chơi. Không để listener vô tình tạo vòng lặp phát sự kiện vô hạn.
6. **Đo lường khi có vấn đề.** Event gọi nhiều listener theo cách đồng bộ có thể làm tăng thời gian xử lý frame. Hãy dùng Unity Profiler và kiểm thử bản build trên thiết bị đích khi tối ưu CPU, cấp phát GC hoặc phản hồi đầu vào.

Đối với dự án lớn, có thể cân nhắc event channel (ví dụ tài nguyên `ScriptableObject` đóng vai trò kênh sự kiện), đối tượng điều phối hoặc kiến trúc truyền thông điệp. Các cách đó có thêm chi phí quản lý và kiểm tra dòng dữ liệu. Bắt đầu từ C# event trên đối tượng thực sự sở hữu trạng thái thường giúp học rõ cơ chế rồi mới mở rộng.

## 10. Thực hành: tách gameplay, HUD và cảnh báo

**Đề bài:** Trong một scene Unity, nhân vật có 100 máu. Mỗi lần thử gây 20 sát thương. Yêu cầu HUD hiển thị lượng máu hiện tại, một listener cảnh báo khi máu còn tối đa 30%, và âm thanh được phát khi máu về 0. Dựa trên ba script chính ở mục 4 và lambda ở mục 5, hãy thực hiện:

1. Dựng `PlayerHealth`, `HealthBarUI`, `DeathSoundListener` và `LowHealthWarning` trên các GameObject hợp lý, nối các tham chiếu qua Inspector.
2. Điều chỉnh thao tác gây sát thương thử nghiệm thành 20 điểm/lần; chạy lần lượt cho tới khi máu về 0 và ghi nhận thứ tự thông báo.
3. Bật/tắt GameObject chứa HUD giữa các lần gây sát thương. Kiểm tra thanh máu có cập nhật về đúng giá trị ngay sau khi bật lại hay không.
4. Thêm một listener dùng phương thức có tên để đếm số lần `HealthChanged` và số lần `Died` được phát; nhớ hủy đăng ký đúng vòng đời.
5. Thử viết một lambda đăng ký và một lambda khác để hủy. Quan sát dấu hiệu callback lặp, sau đó sửa bằng cách giữ cùng một delegate hoặc dùng phương thức có tên.
6. Trình bày vì sao `PlayerHealth` không phải thay đổi khi thêm cảnh báo hoặc HUD mới; nêu ít nhất một điểm vẫn cần tham chiếu giữa các thành phần.

### Gợi ý tự đối chiếu

- Với 5 lần sát thương hợp lệ, máu lần lượt là **80, 60, 40, 20, 0**; `HealthChanged` được phát **5 lần**, `Died` được phát **1 lần**. Những lần sát thương sau khi máu bằng 0 không phát thêm event.
- Với ngưỡng 30% và đoạn mã `LowHealthWarning` đã cho, cảnh báo xuất hiện khi máu xuống **20**; lúc máu bằng 0, điều kiện `current > 0` khiến không in cảnh báo máu thấp. Hệ thống chết xử lý tình trạng này riêng.
- Khi HUD tắt, nó không nhận sự kiện theo mẫu `OnEnable`/`OnDisable`; khi bật lại, `Refresh()` đọc `CurrentHealth` để tránh hiển thị giá trị cũ.
- Nếu một listener liên tục nhận thông báo trùng, hãy kiểm tra số lần đăng ký, việc hủy đăng ký, đối tượng nguồn phát có đúng instance hay không, và cách dùng lambda.

## 11. Câu hỏi ôn tập

1. `Action<int>` khác `Func<int, bool>` ở chữ ký và mục đích sử dụng như thế nào?
2. Điều gì khác nhau giữa `public Action<int> ScoreChanged` và `public event Action<int> ScoreChanged`?
3. Vì sao `HealthBarUI` phải đồng bộ trạng thái hiện tại ngoài việc đăng ký `HealthChanged`?
4. Điều gì có thể xảy ra nếu thêm handler trong `OnEnable()` nhưng quên hủy trong `OnDisable()`?
5. Vì sao hai biểu thức lambda có nội dung nhìn giống nhau vẫn không phải cách đáng tin cậy để đăng ký rồi hủy đăng ký?
6. Khi nào nên gọi `TakeDamage(...)` trực tiếp, và khi nào nên phát `Died` để hệ thống khác phản ứng?
7. `Button.onClick.AddListener(...)` khác gì với `playerHealth.Died += ...`?

**Đáp án định hướng:** (1) `Action<int>` nhận `int` và trả về `void`, còn `Func<int, bool>` nhận `int` và trả về `bool`. (2) Event hạn chế quyền gọi và gán từ bên ngoài lớp khai báo. (3) Event không tự phát lại các thay đổi trước lúc listener đăng ký hoặc khi listener bị tắt. (4) Callback có thể bị nhân đôi hoặc tồn tại ngoài thời gian cần thiết. (5) Cần dùng đúng delegate instance để gỡ listener. (6) Gọi trực tiếp để **yêu cầu gây sát thương**, phát `Died` để **thông báo máu đã về 0**. (7) `onClick` là `UnityEvent` dùng `AddListener`/`RemoveListener`, còn `Died` là C# event dùng `+=`/`-=`.

## Kết luận

**Delegate** định nghĩa chữ ký để lưu và truyền phương thức; **lambda** là cú pháp gọn để tạo hành vi tương thích với delegate; **event** giúp một thành phần thông báo thay đổi và cho phép các thành phần khác đăng ký phản ứng có kiểm soát. Trong Unity, kết hợp `event Action<...>` với `OnEnable()`/`OnDisable()`, dữ liệu sự kiện rõ ràng và quy tắc hủy đăng ký giúp liên kết gameplay, UI, âm thanh, vật lý và luồng trò chơi mà giảm phụ thuộc giữa các hệ thống. Cách tổ chức này vẫn cần được kiểm tra qua Play Mode và bản build trên thiết bị đích, đặc biệt khi số lượng listener, scene và prefab tăng lên.
