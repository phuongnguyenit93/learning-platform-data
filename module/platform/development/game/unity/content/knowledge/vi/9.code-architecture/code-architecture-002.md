# Thiết kế component có trách nhiệm rõ ràng và ít phụ thuộc

Unity khuyến khích xây dựng trò chơi bằng cách **ghép nhiều component lên GameObject**. Một nhân vật có thể chứa `Transform`, `Rigidbody`, `Collider`, script điều khiển di chuyển, hệ thống máu, âm thanh và hiệu ứng. Tuy nhiên, việc Unity hỗ trợ component không tự bảo đảm code được chia hợp lý: một script `PlayerController` dài hàng nghìn dòng vẫn có thể tự đọc input, tính sát thương, cập nhật giao diện, phát âm thanh, lưu tiến trình và chuyển scene.

Trong chương **Kiến trúc mã** của module **GAME_UNITY**, mục tiêu bài này là thiết kế mỗi component có **một trách nhiệm rõ ràng** và chỉ biết đến các hệ thống thật sự cần thiết. Cách làm này giúp scene và prefab dễ tái sử dụng, logic C#/`MonoBehaviour` dễ kiểm thử, và các hệ thống vật lý, hình ảnh, âm thanh, tài nguyên có thể thay đổi mà không kéo theo hàng loạt sửa đổi.

Sau bài học, bạn có thể:

- Phân biệt **trách nhiệm**, **mức độ gắn kết nội bộ (cohesion)** và **mức độ phụ thuộc giữa component (coupling)**.
- Nhận ra các dấu hiệu một `MonoBehaviour` đang làm quá nhiều việc hoặc dựa vào phụ thuộc ngầm.
- Chọn giữa tham chiếu qua Inspector, `GetComponent`, interface, event và service dùng chung.
- Thiết kế một ví dụ nhiều component có thể chạy: **máu nhân vật → va chạm gây sát thương → thanh HP**.
- Quản lý đăng ký sự kiện, vòng đời scene/prefab và chi phí tìm component trong runtime.
- Phân định khi nào nên tách component và khi nào việc tạo thêm lớp chỉ khiến dự án khó hiểu hơn.

## 1. “Một trách nhiệm” được hiểu như thế nào?

**Single Responsibility Principle (SRP)** thường được diễn đạt là một thành phần nên có **một lý do chính đáng để thay đổi**. Trong Unity, đây là một hướng dẫn thiết kế, không phải quy tắc “mỗi script chỉ có một hàm” hay “mỗi tính năng phải tách thành mười component”.

Hãy xem một script `PlayerEverything` làm tất cả:

```csharp
// MÃ MINH HỌA KIẾN TRÚC KHÓ BẢO TRÌ, KHÔNG PHẢI SCRIPT HOÀN CHỈNH.
public class PlayerEverything : MonoBehaviour
{
    // Đọc input, di chuyển Rigidbody, tính sát thương, tạo âm thanh,
    // cập nhật HP slider, gọi SaveManager và tải scene GameOver.
}
```

Script này có thể phải sửa khi thay đổi **input**, **luật tính máu**, **UI**, **thiết kế âm thanh**, **định dạng save** hoặc **luồng scene**. Mỗi thay đổi tạo nguy cơ ảnh hưởng logic khác, và rất khó dùng lại hệ thống máu cho enemy không có input hoặc giao diện giống người chơi.

Một cách phân chia dễ hiểu hơn:

| Component / thành phần | Trách nhiệm chính | Không nên tự làm |
| --- | --- | --- |
| `PlayerInputReader` | Chuyển thao tác người chơi thành lệnh di chuyển/tấn công. | Tính HP, ghi save, đổi scene. |
| `CharacterMotor` | Áp dụng chuyển động theo cơ chế Transform/Rigidbody đã chọn. | Đọc trực tiếp mọi loại thiết bị nhập, sửa UI. |
| `Health` | Duy trì máu hiện tại, giới hạn và quy tắc nhận sát thương. | Tìm Slider, phát âm thanh, tải GameOver. |
| `DamageOnTrigger` | Phát hiện tiếp xúc phù hợp và yêu cầu đối tượng nhận sát thương. | Quản lý HP của toàn bộ nhân vật, tạo giao diện. |
| `HealthSliderView` | Biểu diễn trạng thái máu lên UI. | Quyết định quy tắc sát thương hay lưu tiến trình. |
| `DeathFeedback` | Thực hiện một phản ứng cụ thể khi đối tượng chết. | Định nghĩa lại điều kiện tử vong trong nhiều nơi. |
| `SaveService` | Lưu/khôi phục dữ liệu tiến trình theo hợp đồng. | Biết chi tiết nút bấm UI, render hình ảnh. |

Điểm quan trọng là **ranh giới trách nhiệm**. Component `Health` có thể chứa cả `ApplyDamage`, `Heal` và `SetToMaximum`: các hàm này vẫn phục vụ một trách nhiệm chung là **quản lý trạng thái máu**. Không cần tách một file cho từng phép toán.

## 2. Cohesion cao, coupling thấp và “độ sâu phụ thuộc”

- **Cohesion cao:** các field và phương thức của component cùng phục vụ một mục tiêu. `Health.maxHealth`, `Health.Current` và `Health.ApplyDamage` liên quan trực tiếp.
- **Coupling thấp:** component cần biết ít chi tiết triển khai của các component khác. Ví dụ logic máu chỉ công bố thay đổi, không cần biết UI dùng Slider, TextMeshPro hay thanh máu 3D.
- **Phụ thuộc tường minh:** nhìn vào Inspector, constructor hoặc API công khai có thể thấy thành phần đang cần gì. Phụ thuộc ngầm qua tên GameObject, tag tự đặt hoặc singleton toàn cục khiến lỗi khó phát hiện.
- **Ranh giới sở hữu dữ liệu:** chỉ một nơi nên quyết định trạng thái có thẩm quyền. Nếu `Health` và `HealthSliderView` đều tự trừ HP, hai giá trị có thể lệch nhau.

Sơ đồ phụ thuộc của hệ thống máu đơn giản:

```mermaid
flowchart LR
    A["DamageOnTrigger"] -->|"ApplyDamage(amount)"| B["Health"]
    B -. "Changed(current, max)" .-> C["HealthSliderView"]
    B -. "Died" .-> D["DeathFeedback"]
    E["Player / Enemy GameObject"] --- B
```

Mũi tên giữa `DamageOnTrigger` và `Health` là lời gọi có chủ đích. Hai mũi tên nét đứt là sự kiện: `Health` **không giữ tham chiếu trực tiếp tới view hay hiệu ứng chết**. Ta có thể thay đổi hiển thị hoặc thêm âm thanh khi mất máu mà không sửa phép tính sát thương.

**Đừng hiểu “ít phụ thuộc” thành “không phụ thuộc bất kỳ thứ gì”.** Một component không thể làm việc mà không biết hợp đồng nào. Phụ thuộc một kiểu cụ thể và ổn định như `Health` có thể là quyết định hợp lý trong game nhỏ; abstraction chỉ hữu ích khi nó giải quyết một nhu cầu thay đổi, kiểm thử hoặc tái sử dụng có thật.

## 3. Nhận diện dấu hiệu component đang ôm quá nhiều việc

Đọc một script và thử trả lời: *“Nếu thay UI sang giao diện mới, tôi có phải sửa code tính sát thương không?”* Nếu có, hai trách nhiệm có thể đang dính vào nhau.

| Dấu hiệu | Vấn đề thường gặp | Hướng sửa |
| --- | --- | --- |
| Một component có nhiều nhóm field: input, audio, UI, save, scene | Nhiều lý do thay đổi | Tách logic theo hành vi và điều kiện thay đổi. |
| `ApplyDamage` gọi thẳng `healthSlider.value = ...` | Logic gameplay phụ thuộc cách hiển thị | Công bố event thay đổi máu để view tự cập nhật. |
| Nhiều script trực tiếp chỉnh `currentHealth` public | Trạng thái có nhiều nơi sở hữu | Giữ field private; cung cấp API có kiểm tra quy tắc. |
| Mỗi lần bấm nút đều `GameObject.Find("Player")` | Phụ thuộc tên đối tượng và cấu trúc scene | Gán tham chiếu tường minh hoặc thiết lập lúc spawn. |
| Script nằm trên prefab nhưng tự tìm Canvas của một scene cụ thể | Prefab khó tái sử dụng ở scene khác | Đưa liên kết UI vào scene installer hoặc view của scene. |
| Logic cập nhật gameplay và I/O, tải asset nằm chung trong `Update` | Khó kiểm soát thời điểm và lỗi bất đồng bộ | Tách service tải dữ liệu, thông báo trạng thái sẵn sàng. |
| Một sự kiện gây phản ứng trùng nhiều lần | Subscribe chồng hoặc quên unsubscribe | Đăng ký và hủy đăng ký theo vòng đời nhất quán. |

**Không tách chỉ vì file dài.** Một thuật toán đơn nhất có thể dài nhưng vẫn cohesion cao; ngược lại một class ngắn gọi cả `SceneManager` và `AudioSource` lẫn ghi save vẫn có nhiều trách nhiệm.

## 4. Chọn cách liên kết component trong Unity

| Cách liên kết | Phù hợp khi | Điểm phải chú ý |
| --- | --- | --- |
| `[SerializeField]` tham chiếu trực tiếp | Đối tượng và phụ thuộc được cấu hình trong scene/prefab. | Kiểm tra null, tránh prefab asset trỏ trực tiếp tới scene object không hợp lệ. |
| `GetComponent<T>()` | Phụ thuộc nằm **cùng GameObject** và cấu trúc component đã rõ. | Nên cache khi dùng thường xuyên; báo lỗi khi thiếu. |
| `GetComponentInParent<T>()` / `GetComponentInChildren<T>()` | Phụ thuộc nằm trong hierarchy có hợp đồng rõ ràng. | Có thể tìm nhầm khi cấu trúc prefab thay đổi; kiểm tra kết quả. |
| Interface C# | Có nhiều cách triển khai một hành vi, ví dụ `IDamageable` cho nhân vật và vật thể phá hủy. | Unity không serialize trực tiếp field kiểu interface như tham chiếu component thông thường; cần cách bind phù hợp. |
| C# event / `UnityEvent` | Một trạng thái thay đổi có thể cần nhiều phản ứng độc lập. | Quản lý vòng đời subscriber, thứ tự và lỗi callback. |
| Service hoặc context dùng chung | Nhu cầu ứng dụng rộng như save, cấu hình âm thanh, phiên chơi. | Định nghĩa điểm khởi tạo/sẵn sàng; tránh service locator dùng tràn lan. |
| `ScriptableObject` cấu hình | Nhiều prefab chia sẻ dữ liệu thiết kế như thông số vũ khí, enemy. | Không nhầm asset cấu hình chia sẻ với trạng thái runtime riêng của từng instance. |

### Khi nào dùng Inspector thay vì Find?

Với một camera cần theo nhân vật đã được đặt sẵn trong scene, field sau thường dễ hiểu:

```csharp
using UnityEngine;

public sealed class FollowTarget : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void LateUpdate()
    {
        if (target == null) return;
        transform.position = target.position + new Vector3(0f, 3f, -6f);
    }
}
```

Người thiết kế nhìn Inspector sẽ thấy đối tượng nào là target. Nếu nhân vật được tạo **động sau khi tải scene**, không thể luôn gán tham chiếu scene từ trước; lúc đó cần API `BindTarget(Transform)` hoặc một installer/controller của scene nối các tham chiếu sau khi spawn.

### Vì sao không dùng singleton cho tất cả?

`GameManager.Instance.Player.Health.Current` giúp viết nhanh, nhưng biến những scene và hệ thống khác nhau thành phụ thuộc vào một chuỗi đối tượng toàn cục. Khi chạy riêng một scene, khi người chơi respawn hoặc khi thêm chế độ multiplayer, chuỗi này có thể không tồn tại hay trỏ tới nhân vật sai. Hãy giữ service global cho những trách nhiệm thực sự có phạm vi toàn ứng dụng và có hợp đồng khởi tạo rõ ràng.

## 5. Ví dụ thực hành 1 — component Health chỉ quản lý máu

Tạo file **`Health.cs`**, gắn vào GameObject nhân vật hoặc enemy. Đoạn mã dùng các API Unity/C# thông thường, không phụ thuộc UI hoặc thư viện ngoài:

```csharp
using System;
using UnityEngine;

public sealed class Health : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public int MaxHealth => maxHealth;
    public int Current { get; private set; }
    public bool IsDead => Current <= 0;

    // Phát khi lượng máu thay đổi: (máu hiện tại, máu tối đa).
    public event Action<int, int> Changed;
    public event Action Died;

    private void Awake()
    {
        // Bảo vệ cả dữ liệu cũ hoặc giá trị gán từ code.
        maxHealth = Mathf.Max(1, maxHealth);
        Current = maxHealth;
    }

    public void ApplyDamage(int amount)
    {
        if (amount <= 0 || IsDead)
            return;

        int next = Mathf.Max(0, Current - amount);
        if (next == Current)
            return;

        Current = next;
        Changed?.Invoke(Current, maxHealth);

        if (IsDead)
            Died?.Invoke();
    }

    public void Heal(int amount)
    {
        if (amount <= 0 || IsDead)
            return;

        int next = Mathf.Min(maxHealth, Current + amount);
        if (next == Current)
            return;

        Current = next;
        Changed?.Invoke(Current, maxHealth);
    }
}
```

Hợp đồng của `Health`:

1. **Sở hữu dữ liệu:** `Current` chỉ có setter private; các component khác phải gọi `ApplyDamage` hoặc `Heal`.
2. **Bảo vệ bất biến:** `maxHealth ≥ 1`, `0 ≤ Current ≤ maxHealth` và lượng sát thương/hồi phục phải dương.
3. **Công bố sự kiện:** `Changed` nhận hai số nguyên; `Died` phát khi từ trạng thái đang sống chuyển về 0. Các lần `ApplyDamage` tiếp theo khi đã chết không phát lặp `Died`.
4. **Không biết công nghệ hiển thị:** không có `Slider`, `AudioSource`, `SceneManager` hay code lưu tệp trong `Health`.

Trong ví dụ này, **chết là trạng thái kết thúc**: `Heal` không hồi sinh sau khi `Current = 0`. Nếu game cần hồi sinh, hãy thêm một thao tác `Revive` có quy tắc rõ ràng trong `Health` hoặc một hệ thống điều phối vòng đời nhân vật; không cho view tự sửa `Current`. Để khôi phục HP từ savegame, nên bổ sung một API nạp có giới hạn và thời điểm khởi tạo rõ ràng thay vì đưa field ra `public`.

**Chú ý số nguyên:** hiệu ứng trừ hai số `int` trong phần lớn game có miền giá trị HP nhỏ; nếu API nhận giá trị tùy ý từ bên ngoài và cần chịu giá trị số nguyên cực lớn, phải kiểm soát overflow và giới hạn đầu vào theo hợp đồng. Trong bài thực hành, chỉ sử dụng các giá trị nhỏ dương.

## 6. Ví dụ thực hành 2 — vùng gây sát thương chỉ phát hiện va chạm

Tạo file **`DamageOnTrigger.cs`**. Trách nhiệm của component này là biến một sự kiện va chạm thành **yêu cầu gây sát thương**; nó không lưu lượng HP và không sửa giao diện.

```csharp
using UnityEngine;

public sealed class DamageOnTrigger : MonoBehaviour
{
    [SerializeField, Min(1)] private int damage = 10;

    private void OnTriggerEnter(Collider other)
    {
        // Nhân vật có thể đặt collider ở một GameObject con.
        Health health = other.GetComponentInParent<Health>();

        if (health == null)
            return;

        health.ApplyDamage(damage);
    }
}
```

Để `OnTriggerEnter` hoạt động trong hệ vật lý **3D**, các collider phải đáp ứng điều kiện nhận trigger event của Unity: có cặp Collider tương tác, ít nhất một Collider được đánh dấu **Is Trigger** và cấu hình Rigidbody/Collider phù hợp (thông dụng nhất là một đối tượng trong cặp có `Rigidbody`). Hai collider tĩnh không có Rigidbody thường không tạo trigger callback như mong muốn. Component `DamageOnTrigger` nên được gắn vào chính GameObject tham gia trigger và nhận callback, chẳng hạn vùng bẫy có `BoxCollider` chọn `Is Trigger`.

Với thiết lập ví dụ:

```text
Level01
├── Player
│   ├── Rigidbody
│   ├── CapsuleCollider
│   └── Health
└── SpikeTrap
    ├── BoxCollider (Is Trigger = true)
    └── DamageOnTrigger (damage = 10)
```

Khi Player đi vào vùng bẫy, `DamageOnTrigger` tìm `Health` trên Collider hoặc các đối tượng cha, rồi gọi `ApplyDamage(10)`. Nếu Player rời vùng bẫy rồi vào lại, nó có thể nhận thêm 10 HP sát thương. Đây là **sát thương theo lần đi vào trigger**, không phải sát thương liên tục theo giây. Để xử lý sát thương liên tục, cần thiết kế thêm logic thời gian và kiểm soát tần suất riêng.

**Ranh giới đơn giản mà hữu ích:** `DamageOnTrigger` biết `Health` cụ thể vì trò chơi thử nghiệm chỉ có một kiểu mục tiêu nhận sát thương. Khi có nhiều đối tượng khác nhau như thùng gỗ, khiên hoặc boss với cơ chế riêng, có thể cân nhắc interface `IDamageable`; không cần triển khai interface và bộ tìm kiếm phức tạp chỉ để xử lý một loại nhân vật.

## 7. Ví dụ thực hành 3 — HealthSliderView chỉ cập nhật UI

Tạo file **`HealthSliderView.cs`**. Ví dụ dùng **Unity UI (uGUI)** với `UnityEngine.UI.Slider`; dự án cần có package Unity UI phù hợp và một Canvas chứa Slider. Component này **đọc trạng thái** của `Health` và nghe sự kiện `Changed`, không được quyết định sát thương.

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthSliderView : MonoBehaviour
{
    [SerializeField] private Health health;
    [SerializeField] private Slider slider;

    private void OnEnable()
    {
        if (health != null)
            health.Changed += UpdateSlider;

        Refresh();
    }

    private void Start()
    {
        // Với scene object, Health.Awake có thể xảy ra sau
        // OnEnable của view. Lúc Start, các Awake ban đầu
        // trong scene đã hoàn thành.
        Refresh();
    }

    private void OnDisable()
    {
        if (health != null)
            health.Changed -= UpdateSlider;
    }

    private void Refresh()
    {
        if (health == null || slider == null)
            return;

        UpdateSlider(health.Current, health.MaxHealth);
    }

    private void UpdateSlider(int current, int maximum)
    {
        if (slider == null)
            return;

        slider.minValue = 0f;
        slider.maxValue = Mathf.Max(1, maximum);
        slider.value = current;
    }
}
```

**Vì sao cần hai lần Refresh trong ví dụ?** Component `HealthSliderView` không nên dựa vào thứ tự `Awake` giữa các GameObject của scene; lần Refresh trong `Start` giúp đồng bộ dữ liệu sau pha khởi tạo ban đầu. Khi view tắt rồi bật lại, `OnEnable` đăng ký sự kiện và làm mới những thay đổi có thể xảy ra khi view không lắng nghe. Hai lượt cập nhật Slider lúc bắt đầu là đơn giản và có chi phí nhỏ trong ví dụ; hệ thống UI lớn có thể tổ chức bước bind rõ ràng hơn.

Mẫu này giả định `health` và `slider` đã được **gán trong Inspector** trước khi view bật. Nếu nhân vật được sinh ra sau khi menu/Canvas đã mở, nên cung cấp phương thức `Bind(Health newTarget)` để **unsubscribe target cũ, subscribe target mới, rồi refresh**. Không chỉ gán field sang một target mới khi đang bật, vì subscriber sẽ còn gắn với event của target cũ.

Nhờ dùng event, `Health` vẫn chạy bình thường khi scene không có UI hoặc khi build chế độ server. Nếu UI đổi từ `Slider` sang thanh máu 3D, chỉ view mới cần thay đổi.

### Thêm một phản ứng chết mà không sửa Health

Muốn hiện panel `Game Over` khi `Died` phát ra, tạo một component khác chỉ xử lý phản ứng này:

```csharp
using UnityEngine;

public sealed class DeathPanelFeedback : MonoBehaviour
{
    [SerializeField] private Health health;
    [SerializeField] private GameObject gameOverPanel;

    private void OnEnable()
    {
        if (health != null)
            health.Died += ShowPanel;
    }

    private void Start()
    {
        if (gameOverPanel == null || health == null)
        {
            Debug.LogError(
                "[DEATH_PANEL_BINDING_MISSING] Chưa gán Health/Panel.",
                this);
            enabled = false;
            return;
        }

        gameOverPanel.SetActive(health.IsDead);
    }

    private void OnDisable()
    {
        if (health != null)
            health.Died -= ShowPanel;
    }

    private void ShowPanel()
    {
        if (gameOverPanel != null)
            gameOverPanel.SetActive(true);
    }
}
```

Đặt `gameOverPanel` là một đối tượng **đang tắt** dưới Canvas; gắn script `DeathPanelFeedback` trên một GameObject **vẫn active** trong scene. Nếu đặt script trên chính panel đang tắt, nó không nhận `OnEnable` và không lắng nghe event `Died`. Với hệ thống sản xuất, phải phân định ý nghĩa cái chết của **player** và **enemy** trước khi gán panel Game Over; không nên dùng chung một phản ứng cho mọi Health mà không xem ngữ cảnh.

## 8. Liên kết sự kiện theo vòng đời, tránh rò rỉ tham chiếu

C# event là cơ chế phát tín hiệu. Bên phát giữ danh sách delegate tới subscriber; nếu subscriber không hủy đăng ký trong trường hợp publisher sống lâu hơn, subscriber có thể còn bị tham chiếu và nhận callback ngoài ý muốn.

Một nguyên tắc phổ biến cho `MonoBehaviour`:

```csharp
private void OnEnable()
{
    // publisher.SomeEvent += HandleEvent;
}

private void OnDisable()
{
    // publisher.SomeEvent -= HandleEvent;
}
```

Các dòng trên là **mẫu cấu trúc**, cần thay `publisher` và `HandleEvent` bằng thành phần có thật. Với những subscriber cần tiếp tục lắng nghe khi GameObject bị disable, phải định nghĩa vòng đời khác, ví dụ bind/unbind tại `Awake`/`OnDestroy` hoặc một lifecycle controller. Quan trọng là **vòng đời đăng ký phải tương ứng với vòng đời sử dụng**.

Các lỗi dễ gặp khi dùng event:

- **Subscribe hai lần:** mỗi lần mở menu đều thêm handler mà không hủy; một sự kiện cập nhật nhiều lần.
- **Publisher chết rồi subscriber còn giữ tham chiếu:** sau khi unload scene, một `UnityEngine.Object` có thể đã bị hủy; listener cần thiết lập liên kết mới khi scene mới xuất hiện.
- **Subscriber sinh ra sau event:** event không phải trạng thái được lưu lại. View nên vừa subscribe vừa đọc giá trị hiện tại như `Health.Current` để không bỏ lỡ thông tin.
- **Callback ném exception:** exception trong một subscriber có thể gián đoạn quá trình phát event; ở hệ thống cần cô lập, coordinator cần chính sách xử lý lỗi. Không im lặng nuốt mọi exception.
- **Sửa dữ liệu ngược từ view:** view nhận `Changed` nhưng tự gọi `ApplyDamage` khi cập nhật slider gây vòng lặp bất ngờ. Hãy giữ hướng dữ liệu một chiều.

`UnityEvent` cho phép cấu hình listener trong Inspector và thích hợp với sự kiện UI đơn giản. C# event có hợp đồng kiểu rõ, dễ viết code và xử lý subscribe/unsubscribe bằng C#. Cả hai đều có thể sử dụng; chọn một kiểu cho mỗi luồng có lý do cụ thể, tránh bọc chồng nhiều lớp sự kiện chỉ để chuyển tiếp cùng một giá trị.

## 9. Khi nào sử dụng interface và hướng phụ thuộc?

Giả sử trò chơi có nhân vật, thùng gỗ và khiên. Tất cả đều có thể nhận sát thương nhưng mỗi loại xử lý khác nhau. Lúc đó contract tối thiểu có thể là:

```csharp
public interface IDamageable
{
    void ApplyDamage(int amount);
}
```

`Health` có thể triển khai `IDamageable`; thùng gỗ cũng có thể triển khai interface trên một component khác. Bên gây sát thương chỉ cần hợp đồng `IDamageable`, nhờ đó không phụ thuộc loại mục tiêu cụ thể.

Tuy nhiên, **Unity không cho kéo một component bất kỳ vào field `[SerializeField] private IDamageable target;` như cách dùng reference `MonoBehaviour` thông thường trong Inspector mặc định**. Cách triển khai cần phù hợp với kiến trúc, ví dụ:

- Bind đối tượng qua code lúc spawn, hoặc nhận từ một installer khi scene đã sẵn sàng.
- Lưu tham chiếu `MonoBehaviour` trên Inspector rồi kiểm tra `component is IDamageable` khi khởi tạo; báo lỗi rõ nếu không đáp ứng interface.
- Tìm component phù hợp từ Collider/hierarchy tại điểm tương tác (với tần suất thấp, như `OnTriggerEnter`), rồi kiểm tra interface; với hệ thống lớn cân nhắc cache/registry.

Không dùng `[SerializeReference]` để giải quyết trực tiếp việc kéo thả `MonoBehaviour` hoặc `GameObject` vào field interface: `[SerializeReference]` dành cho managed objects phù hợp, không thay thế cơ chế tham chiếu `UnityEngine.Object`.

**Interface có giá trị khi có sự đa dạng triển khai thật sự hoặc khi kiểm thử cần fake dependency.** Nếu dự án chỉ có một kiểu `Health`, việc thêm `IHealth`, `IHealthProvider`, `IHealthFactory` và nhiều lớp wrapper chưa chắc làm giảm coupling có ý nghĩa.

### Quy tắc hướng phụ thuộc

Một hệ thống dễ duy trì thường đi theo hướng:

```text
Input / Trigger / UI / Audio / Scene flow
               |
               v
       Gameplay state / contracts
               |
               v
        Core rules / data
```

Luật gameplay nên **không phụ thuộc ngược** vào cách hiển thị hay một thiết bị input cụ thể. Trong ví dụ, `Health` là trạng thái gameplay; `HealthSliderView` và `DeathPanelFeedback` là thành phần bên ngoài đọc và phản ứng với trạng thái đó.

## 10. Cấu hình dùng chung, trạng thái riêng và phạm vi scene

Trong Unity, một component có thể nhận **cấu hình thiết kế** từ `ScriptableObject` nhưng vẫn cần **trạng thái runtime** riêng. Ví dụ mỗi enemy cùng loại có `EnemyConfig.MaxHealth` và `EnemyConfig.MoveSpeed` giống nhau, nhưng `Health.Current` của mỗi enemy phải độc lập.

| Loại dữ liệu | Nơi đặt phù hợp | Điều cần tránh |
| --- | --- | --- |
| Thông số enemy/weapon được designer chỉnh | `ScriptableObject` hoặc serialized field trên prefab | Ghi ngược vào asset chia sẻ khi nhận sát thương trong Play Mode. |
| HP và trạng thái chuyển động của từng instance | Component `Health`, `CharacterMotor` tương ứng | Dùng một static field cho nhiều nhân vật khác nhau. |
| Trạng thái phiên chơi tồn tại qua scene | Service/context có vòng đời rõ | Mọi component tự tìm singleton và giả định đã ready. |
| Widget, HUD, camera của màn chơi | Component thuộc scene hiện tại | Đặt tất cả dưới `DontDestroyOnLoad` mà không có cơ chế dọn. |
| Savegame của người chơi | Service chuyên trách lưu/đọc vào dữ liệu bền vững | Để `Health` tự ghi tệp mỗi khi HP thay đổi. |

Khi chuyển scene bằng `SceneManager`, tham chiếu trực tiếp đến GameObject của scene cũ có thể không còn hợp lệ. Một persistent service không nên giữ tham chiếu vô thời hạn tới UI hoặc enemy của scene đã unload. Scene installer/coordinator chịu trách nhiệm **bind các component được tạo trong scene mới**, rồi unsubscribe/dọn tham chiếu khi scene kết thúc.

Với hệ thống dùng chung như âm thanh và save, ranh giới thành phần được thiết kế tương tự: `AudioService` chịu trách nhiệm phát/điều chỉnh âm thanh, `SaveService` chịu trách nhiệm lưu dữ liệu; logic gameplay phát lệnh hoặc sự kiện tương ứng thay vì trực tiếp thao tác chi tiết `AudioSource` và đường dẫn tệp ở mọi nơi.

## 11. Tổ chức file và prefab theo chức năng

Một cấu trúc thư mục ví dụ:

```text
Assets/
  Game/
    Combat/
      Health.cs
      DamageOnTrigger.cs
      HealthSliderView.cs
      DeathPanelFeedback.cs
    Movement/
      CharacterMotor.cs
      PlayerInputReader.cs
    Shared/
      Config/
      Events/
    Prefabs/
      Player.prefab
      SpikeTrap.prefab
    Scenes/
      Bootstrap.unity
      Level01.unity
```

Đây chỉ là ví dụ tổ chức; Unity không yêu cầu tên folder như vậy. Nhóm file theo **tính năng và phạm vi thay đổi** thường giúp tìm và bảo trì hơn việc để tất cả component lẫn trong một folder `Scripts` lớn.

Trong Inspector, một prefab `Player` có thể gắn `Health`, `CharacterMotor`, `Animator` và `AudioSource`. Các component phối hợp thông qua tham chiếu tường minh, sự kiện hoặc installer, thay vì gộp tất cả chức năng vào một script. Nếu prefab phải hoạt động ở nhiều scene, xem xét những reference nào có thể **được lưu trong prefab asset** và reference nào phải được **bind sau khi spawn** (ví dụ Slider của HUD thuộc scene).

Tên component nên diễn đạt **hành vi** hoặc **dữ liệu nó sở hữu**: `Health`, `DamageOnTrigger`, `HealthSliderView` rõ nghĩa hơn `PlayerManager2` hay `Utils`. Nhưng đừng biến tên file thành chuẩn bắt buộc; ranh giới trách nhiệm mới là yếu tố quyết định.

## 12. Bài thực hành tích hợp: bẫy gây sát thương và thanh máu

**Mục tiêu:** tạo một scene Unity 3D để minh họa một logic gameplay được chia thành component có nhiệm vụ riêng, sau đó thay cách hiển thị mà không sửa code tính máu.

**Chuẩn bị:** một dự án Unity 3D có vật lý 3D và Unity UI (uGUI) nếu muốn dùng `Slider`. Tạo bốn script theo mục 5–7 và `DeathPanelFeedback` ở mục 7. Không cần thư viện bên ngoài khác.

1. **Player:** tạo `Capsule` tên `Player`, gắn `Rigidbody` và giữ `CapsuleCollider`. Gắn script `Health`, đặt `Max Health = 100`. Đảm bảo bạn có cách đưa Player đi qua vùng bẫy khi Play, ví dụ di chuyển vị trí thủ công trong một script thử nghiệm hoặc dùng controller đã có; không cần tạo controller phức tạp chỉ để kiểm tra trách nhiệm component.
2. **Bẫy:** tạo `Cube` tên `SpikeTrap`, chỉnh `BoxCollider` thành `Is Trigger = true`, gắn `DamageOnTrigger`, đặt `Damage = 10`. Sắp xếp bẫy để Player có thể đi vào và rời vùng trigger.
3. **UI:** tạo `Canvas` và `Slider`; có thể tắt điều khiển tương tác của Slider vì nó chỉ hiển thị. Tạo GameObject `HealthUI` gắn `HealthSliderView`; kéo `Player/Health` vào ô `Health` và Slider vào ô `Slider` trong Inspector.
4. **Phản ứng chết:** tạo một panel `GameOverPanel` dưới Canvas và đặt **inactive**. Gắn `DeathPanelFeedback` lên một GameObject active trong scene, kéo vào tham chiếu `Health` của Player và panel vừa tạo.
5. **Lưu scene**, Play, đưa Player đi qua bẫy. Kỳ vọng `Current` giảm từ 100 xuống 90, Slider cũng về 90; đi vào lại sẽ giảm thêm 10. Khi HP bằng 0, event `Died` bật panel.
6. **Thử thay view:** tạm disable `HealthSliderView` và quan sát sát thương vẫn diễn ra, vì `Health` và `DamageOnTrigger` không cần Slider để hoạt động. Bật view trở lại; `Refresh` sẽ đồng bộ HP hiện tại.
7. **Thử thay nguồn sát thương:** tạo một script thử nghiệm khác gọi `playerHealth.ApplyDamage(25)` từ một nút debug. `HealthSliderView` không phải sửa vì nó chỉ quan tâm trạng thái `Health` thay đổi.
8. **Tạo prefab bẫy**, đưa sang scene thử nghiệm thứ hai. Bẫy chỉ đòi mục tiêu có `Health` trong hierarchy tại điểm va chạm; nó không phụ thuộc Canvas hay cách tổ chức HUD của scene.

### Mẫu script phụ để gọi ApplyDamage có kiểm soát

Nếu chưa có controller, có thể gắn script `HealthDebugInput` dưới đây lên GameObject active và bấm phím `K` trong Play Mode:

```csharp
using UnityEngine;

public sealed class HealthDebugInput : MonoBehaviour
{
    [SerializeField] private Health health;

    private void Update()
    {
        // Dùng Input Manager cũ; cần bật tương thích nếu dự án chỉ dùng
        // Input System mới.
        if (Input.GetKeyDown(KeyCode.K) && health != null)
            health.ApplyDamage(25);
    }
}
```

Script này chỉ phục vụ kiểm tra và sử dụng **Legacy Input Manager** (`Input.GetKeyDown`). Nếu dự án chọn chế độ **Input System Package (New) only**, hãy dùng hệ input đã cấu hình hoặc một nút debug gọi phương thức phù hợp; không cần đổi toàn bộ kiến trúc gameplay chỉ vì script thử nghiệm này.

### Tiêu chí hoàn thành

- `Health` không có tham chiếu đến Slider, Canvas, âm thanh hoặc tên scene.
- `DamageOnTrigger` chỉ biết cách xác định mục tiêu và yêu cầu gây sát thương.
- `HealthSliderView` có thể tắt/mở hoặc thay bằng view khác mà không làm mất logic máu.
- Event `Died` chỉ được phát **một lần** khi HP từ dương chuyển về 0 trong vòng đời hiện tại.
- Không có handler trùng khi disable/enable view hoặc chuyển scene.
- Các tham chiếu `[SerializeField]` cần thiết được gán, tránh dựa vào tên GameObject cố định.

### Một số kiểm thử có ích

| Tình huống | Kết quả cần quan sát |
| --- | --- |
| `ApplyDamage(0)` hoặc số âm | HP không thay đổi, không phát `Changed`. |
| `ApplyDamage(120)` khi HP=100 | HP thành 0, không âm, phát `Changed` và `Died`. |
| Tiếp tục gọi `ApplyDamage(10)` sau khi chết | Không phát `Died` lần nữa. |
| `Heal(1000)` khi còn sống | HP không vượt `MaxHealth`. |
| View tắt khi HP giảm rồi bật lại | Slider phản ánh HP hiện tại sau `Refresh`. |
| Player không có component `Health` đi vào bẫy | Không có tác động lên HP; script bẫy không ném `NullReferenceException`. |
| Chuyển scene rồi tải lại | Phụ thuộc và subscriber của scene mới được nối đúng; không dùng reference đã destroy. |

Trong bản Player trên thiết bị đích, hãy kiểm chứng trigger thực sự hoạt động với cấu hình Collider/Rigidbody, UI có tỷ lệ đúng, FPS ổn định và event không bị gọi thừa. Nếu sau này bổ sung vật lý 2D, hãy dùng `Collider2D`, `Rigidbody2D` và `OnTriggerEnter2D` tương ứng; không trộn callback vật lý 3D với Collider2D.

## 13. Quy trình refactor một script đang phụ thuộc quá nhiều thứ

Giả sử `PlayerController` hiện có 500 dòng và đang trừ HP, cập nhật Slider, phát âm thanh, tạo hiệu ứng, lưu save. Có thể refactor theo thứ tự:

1. **Liệt kê trách nhiệm hiện có.** Ghi rõ hàm nào thuộc di chuyển, sát thương, UI, âm thanh và lưu dữ liệu. Xác định nơi duy nhất sở hữu HP trước khi sửa.
2. **Xác định hành vi cần giữ.** Ví dụ khi va chạm bẫy, HP giảm 10, UI cập nhật và khi HP=0 thì hiện Game Over. Những điều kiện này giúp đối chiếu trước/sau.
3. **Tách lõi trạng thái.** Chuyển `currentHealth` và luật giới hạn máu sang `Health`. Đưa field thành private và cung cấp API rõ ràng; sửa caller gọi qua API mới.
4. **Tách nguồn tác động.** Đưa xử lý trigger sang `DamageOnTrigger`, input sang input reader và chuyển động sang motor. Mỗi phần chỉ gọi hợp đồng nó cần.
5. **Tách phản ứng phụ.** Chuyển UI, âm thanh, hiệu ứng và game-over logic sang các component subscriber hoặc một coordinator rõ phạm vi.
6. **Chỉ rõ điểm bind.** Gán reference trong prefab/scene hoặc qua installer. Loại bỏ đường tìm GameObject theo tên không còn cần.
7. **Kiểm tra vòng đời.** Xác minh `OnEnable`/`OnDisable` của subscriber, scene load/unload và đối tượng được spawn/destroy không gây event trùng.
8. **Đối chiếu hành vi**, rồi xóa các đoạn code cũ đã được thay thế để tránh hai nơi cùng quản lý HP. Đo hiệu năng nếu cách mới thêm tìm kiếm/tải asset không cần thiết trong `Update`.

Không nên thực hiện một lần “đại phẫu” khi chưa xác định hành vi hiện tại. Tách từng trách nhiệm, cập nhật caller và kiểm tra chính đường gameplay đó thường an toàn hơn.

## 14. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách nhìn chính xác hơn |
| --- | --- |
| “Mỗi script càng ngắn càng tốt.” | Mục tiêu là một trách nhiệm, không phải số dòng cố định. |
| “Muốn coupling thấp phải dùng interface cho mọi component.” | Phụ thuộc trực tiếp rõ ràng cũng hợp lý khi chỉ có một implementation và phạm vi nhỏ. |
| “Event làm các component hoàn toàn độc lập.” | Event giảm phụ thuộc về người nhận, nhưng vẫn có hợp đồng dữ liệu, vòng đời và thứ tự. |
| “Singleton giúp bất kỳ script nào cũng luôn lấy được service.” | Singleton có thể chưa được khởi tạo, đã bị hủy hoặc không phù hợp với nhiều scene/session. |
| “Cứ Find/GetComponent mỗi frame là linh hoạt.” | Tìm kiếm lặp lại gây chi phí và che dấu ranh giới phụ thuộc; cache hoặc bind khi khởi tạo. |
| “Component Health phải biết hết mọi phản ứng khi chết.” | Health nên công bố trạng thái/sự kiện; UI, âm thanh và luồng scene chịu trách nhiệm phản ứng của mình. |
| “ScriptableObject là nơi lưu HP hiện tại của mọi enemy.” | Asset thường phù hợp cấu hình chia sẻ; mỗi instance cần trạng thái runtime riêng. |
| “Chỉ chạy đúng trong Editor là kiến trúc đã tốt.” | Cần kiểm tra scene/prefab, khả năng load, khác biệt Player và thiết bị đích. |

## 15. Tự kiểm tra kiến thức

Hãy trả lời trước khi đọc gợi ý:

1. Vì sao để một `Health` script trực tiếp cập nhật Slider, phát âm thanh và chuyển scene khiến nó có nhiều lý do thay đổi?
2. Điểm khác biệt giữa cohesion cao và coupling thấp là gì? Nêu một ví dụ cụ thể trong Unity.
3. Khi nào dùng `[SerializeField] private Transform target` tốt hơn việc gọi `GameObject.Find` mỗi frame?
4. Vì sao `HealthSliderView` cần hủy đăng ký `Health.Changed` khi disable?
5. Khi Player được spawn sau khi HUD mở, việc chỉ đổi field `health` trên view có đủ để thay listener sự kiện không?
6. Có nên tạo `IDamageable` cho trò chơi chỉ có một kiểu `Health` và không có yêu cầu mở rộng/kiểm thử đặc biệt? Vì sao?
7. Làm thế nào để một enemy prefab có thể dùng lại ở scene khác mà không phụ thuộc Canvas của scene cũ?
8. Một ScriptableObject chứa `MaxHealth=100` và ba enemy đang có HP 80, 60, 30. Những giá trị nào thuộc cấu hình chung, giá trị nào thuộc từng instance?
9. Nếu `DamageOnTrigger` lặp việc trừ HP trong `OnTriggerStay` mỗi frame vật lý, nguy cơ là gì?
10. Khi refactor `PlayerController` cũ, vì sao cần bỏ đoạn code trừ HP cũ sau khi đã tạo component `Health`?

**Gợi ý đối chiếu:**

1. Sửa UI, âm thanh hay luồng chuyển scene đều phải sửa logic máu; một thay đổi nhỏ có thể ảnh hưởng gameplay. Tách phản ứng thành view/subscriber riêng.
2. Cohesion nói các phần **trong cùng component** phục vụ một mục tiêu; coupling nói mức một component phải biết chi tiết của component khác. `Health` chứa luật máu là cohesion cao; không biết Slider là coupling thấp.
3. Khi reference rõ ràng từ scene/prefab hoặc installer và dùng lặp lại, Inspector giúp dễ kiểm tra, tránh chi phí tìm kiếm và phụ thuộc tên đối tượng.
4. Tránh gọi callback trên component không còn hoạt động, tránh giữ reference không cần thiết và tránh đăng ký trùng khi bật lại.
5. **Không.** Phải unsubscribe đối tượng cũ, subscribe đối tượng mới và làm mới view theo trạng thái mới.
6. **Không bắt buộc.** Dùng một phụ thuộc concrete rõ ràng có thể đơn giản hơn; thêm interface khi thật sự có nhiều triển khai hoặc cần seam để kiểm thử.
7. Giữ logic HP trong prefab; component UI ở scene liên kết tới enemy/player sau khi spawn, và hủy liên kết khi scene unload.
8. `MaxHealth=100` thuộc asset cấu hình dùng chung; HP 80, 60, 30 là trạng thái runtime riêng của ba instance.
9. Dễ gây sát thương lặp theo nhịp vật lý, mạnh hơn mong muốn; phải quy định tần suất sát thương và cooldown hoặc dùng `OnTriggerEnter` cho một lần vào vùng.
10. Nếu cả code cũ và `Health` đều trừ HP, dữ liệu có hai nguồn sở hữu, người chơi có thể mất máu hai lần hoặc UI sai trạng thái.

**Nguyên tắc thực hành:** khi thiết kế một component Unity, hãy mô tả bằng một câu **“thành phần này sở hữu trạng thái gì, thực hiện hành vi gì và phụ thuộc tối thiểu vào hợp đồng nào?”**. Một kiến trúc tốt cho phép thêm camera, hiệu ứng, âm thanh, UI hay scene mới bằng cách ghép và cấu hình component, giữ luật gameplay ổn định và dễ kiểm chứng trong Editor lẫn Player trên thiết bị đích.
