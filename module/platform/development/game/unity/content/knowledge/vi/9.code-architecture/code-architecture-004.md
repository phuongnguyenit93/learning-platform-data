# Sử dụng interface, event và message theo phạm vi phù hợp

## Mục tiêu học tập

Trong game Unity, một đòn đánh có thể làm quái mất máu, phát âm thanh, cập nhật thanh HP và tăng điểm. Nếu viết tất cả trong một `MonoBehaviour` rồi kéo tham chiếu tới mọi GameObject khác, những scene và prefab mới sẽ khó tái sử dụng, thay đổi hệ thống âm thanh có thể khiến code chiến đấu phải sửa, và dễ xuất hiện tham chiếu bị hủy sau khi chuyển scene.

Bài học thuộc chương **Kiến trúc mã** của module **GAME_UNITY**. Mục tiêu là chọn cách các thành phần giao tiếp phù hợp với phạm vi của tính năng, từ hai component trên cùng GameObject đến các hệ thống trong scene và giữa nhiều scene, khi phát triển trò chơi Unity bằng C#, prefab, vật lý, hình ảnh, âm thanh và tài nguyên.

Sau khi học, bạn có thể:

1. Phân biệt **gọi phương thức trực tiếp**, **interface**, **C# event**, **UnityEvent** và **message/event channel**.
2. Dùng interface để định nghĩa một **hợp đồng khả năng** mà nhiều loại GameObject có thể thực hiện.
3. Dùng event để một thành phần thông báo thay đổi cho nhiều người nghe mà không phải biết họ là ai.
4. Chọn phạm vi **component/prefab**, **scene**, **phiên chơi** hoặc **toàn ứng dụng** cho một kênh thông điệp.
5. Đăng ký/hủy đăng ký đúng vòng đời `MonoBehaviour`; tránh gọi nhầm object cũ khi unload scene hoặc tái sử dụng prefab.
6. Hiểu giới hạn của `SendMessage` và cách tránh tạo hệ thống event bus toàn cục quá lớn.
7. Kiểm thử thứ tự phát thông báo, dữ liệu đầu vào, thiếu listener, object bị vô hiệu hóa và hiệu năng trên thiết bị đích.

> **Nguyên tắc:** Chọn cơ chế có **phạm vi nhỏ nhất vẫn đáp ứng nhu cầu**. Khi đã có tham chiếu tới một đối tượng cụ thể và cần yêu cầu nó làm việc, gọi phương thức qua class/interface thường rõ ràng. Khi nhiều hệ thống cần **biết một sự kiện đã xảy ra**, event hoặc message có kiểu dữ liệu rõ nghĩa sẽ phù hợp hơn.

---

## 1. Bốn cách giao tiếp thường gặp trong Unity

Hãy xét game có một `Player`, nhiều `Enemy`, thanh máu UI và hệ thống phát âm thanh:

| Cơ chế | Bên gửi cần biết gì? | Ví dụ | Phạm vi thường phù hợp |
| --- | --- | --- | --- |
| **Gọi trực tiếp** | Tham chiếu tới một component và phương thức cụ thể. | `door.Open()` | Một đối tượng cụ thể; liên kết chặt có chủ đích. |
| **Interface** | Tham chiếu tới đối tượng có thể thực hiện một **hợp đồng**. | `IDamageable.TakeDamage(10)` | Giao tiếp giữa các loại component cùng thực hiện một khả năng. |
| **Event** | Nơi đăng ký nhận một loại thông báo; bên phát không cần biết listener nào. | `HealthChanged` báo HP mới cho UI và âm thanh. | Một object, prefab, nhóm script hoặc scene. |
| **Message/event channel** | Địa chỉ kênh và kiểu dữ liệu thông điệp. | `CoinCollectedMessage` được đưa lên kênh của màn chơi. | Khi nhiều hệ thống không nên tham chiếu trực tiếp lẫn nhau. |

**Message** trong kiến trúc ở đây là **dữ liệu mô tả một điều đã xảy ra hoặc một yêu cầu**, được gửi qua một cơ chế nào đó. **Event** thường là cơ chế thông báo. Vì vậy, một thông điệp `CoinCollectedMessage` hoàn toàn có thể được vận chuyển bằng **C# event**; chúng không phải hai mô hình loại trừ nhau.

Unity còn có API **`GameObject.SendMessage`**, vốn gọi phương thức bằng **tên chuỗi** trên những `MonoBehaviour` cùng GameObject. API này khác với khái niệm **message bus** có thông điệp kiểu mạnh. Hai khái niệm sẽ được tách riêng ở phần sau.

### Phân biệt yêu cầu hành động và thông báo sự kiện

- **Command/yêu cầu:** “hãy trừ 10 HP của mục tiêu”. Bên gọi thường cần biết **mục tiêu nào**, kết quả hoặc điều kiện thất bại. Dùng `IDamageable.TakeDamage(10)` phù hợp.
- **Event/sự kiện:** “HP của mục tiêu vừa đổi thành 30”. Bên phát chỉ thông báo dữ kiện đã xảy ra. Có thể có 0, 1 hoặc nhiều listener.
- **Query/truy vấn:** “HP hiện tại là bao nhiêu?”. Hãy đọc trạng thái từ đối tượng sở hữu dữ liệu, ví dụ `health.CurrentHealth`. **Event thông thường không giữ lịch sử**, nên người nghe đăng ký trễ cần đọc snapshot ban đầu.

Một lỗi thiết kế phổ biến là phát một event `RequestTakeDamage` rồi mong nó chắc chắn có đúng một người nghe. Nếu không có listener, yêu cầu bị mất. Nếu có nhiều listener cùng trừ máu, mục tiêu nhận sát thương lặp. Khi phải hướng tới **một đối tượng cụ thể**, hãy ưu tiên tham chiếu và interface.

## 2. Interface: định nghĩa năng lực thay vì phụ thuộc vào class cụ thể

**Interface C#** là bản hợp đồng các thành viên một kiểu phải cung cấp; nó **không tự là component Unity**, không được gắn trực tiếp lên GameObject trong Inspector và không tự chạy theo vòng đời `Awake`/`Update`.

Ví dụ, đạn có thể gây sát thương cho Enemy, thùng gỗ hoặc Boss. Nếu script viên đạn gọi `EnemyHealth.TakeDamage`, lần sau nó sẽ phải sửa khi gặp thùng gỗ. Ta có thể đặt hợp đồng chung `IDamageable`.

### 2.1. Định nghĩa hợp đồng

Tạo file `IDamageable.cs`:

~~~csharp
public interface IDamageable
{
    void TakeDamage(int amount);
}
~~~

Interface này nói rằng mọi đối tượng triển khai nó phải có phương thức `TakeDamage(int)`. Interface **không quyết định** nội bộ sẽ giảm HP, kích hoạt animation, phát âm thanh hay tạo hiệu ứng.

Tạo file `EnemyHealth.cs`:

~~~csharp
using System;
using UnityEngine;

public sealed class EnemyHealth : MonoBehaviour, IDamageable
{
    [SerializeField, Min(1)]
    private int maxHealth = 50;

    public int MaxHealth => Mathf.Max(1, maxHealth);
    public int CurrentHealth { get; private set; }

    public event Action<int> HealthChanged;
    public event Action Died;

    private void Awake()
    {
        CurrentHealth = MaxHealth;
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || CurrentHealth == 0)
            return;

        CurrentHealth = Mathf.Max(0, CurrentHealth - amount);
        HealthChanged?.Invoke(CurrentHealth);

        if (CurrentHealth == 0)
            Died?.Invoke();
    }
}
~~~

Class này vừa là **Unity component** (kế thừa `MonoBehaviour`), vừa thực hiện **hợp đồng nhận sát thương**. Ta dùng hai event để những thành phần khác có thể phản ứng khi HP thay đổi hoặc quái chết mà `EnemyHealth` không phải giữ tham chiếu trực tiếp tới UI, âm thanh hay điểm số.

### 2.2. Viên đạn gọi qua interface

Tạo file `DamageTrigger2D.cs`:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class DamageTrigger2D : MonoBehaviour
{
    [SerializeField, Min(1)]
    private int damage = 10;

    private bool consumed;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (consumed)
            return;

        // Ví dụ giả định script IDamageable
        // nằm cùng GameObject với Collider2D được phát hiện.
        IDamageable target = other.GetComponent<IDamageable>();

        if (target == null)
            return;

        consumed = true;
        target.TakeDamage(damage);
        Destroy(gameObject);
    }
}
~~~

Khi collider của viên đạn chạm vào một GameObject có component triển khai `IDamageable`, nó gọi `TakeDamage` mà không biết đó là Enemy hay thùng gỗ. `GetComponent<IDamageable>()` dùng được với các interface được Unity tìm thấy trên component của GameObject.

**Cấu hình để chạy thử:**

1. Tạo Enemy có `Collider2D`, `EnemyHealth` và `Rigidbody2D`/thành phần physics theo thiết kế.
2. Tạo prefab Projectile có `Collider2D` bật **Is Trigger**, `DamageTrigger2D` và cấu hình Rigidbody2D/cặp layer để Unity phát callback trigger 2D.
3. Gắn script `DamageTrigger2D` vào Projectile. Điều chỉnh `damage` trong Inspector.
4. Cho Projectile đi vào vùng Collider2D của Enemy và kiểm tra `CurrentHealth` giảm đúng một lần.

**Lưu ý với prefab phức tạp:** nếu Collider2D nằm ở GameObject **con** còn `EnemyHealth` ở root, `other.GetComponent<IDamageable>()` trên object con sẽ trả `null`. Hãy thiết kế một **damage receiver/adapter** ngay tại collider, hoặc lấy component ở cha theo đúng cấu trúc prefab; đừng giả định mọi collider đều gắn lên root. Trong tình huống cần tìm interface ở cha, kiểm tra phiên bản Unity và dùng `GetComponentInParent<IDamageable>()` khi phù hợp.

### 2.3. Kết hợp interface với tham chiếu cụ thể

Nếu một cửa luôn được điều khiển bởi **một** nút cụ thể trong cùng prefab, việc có một field kiểu class `DoorController` được gán qua Inspector là hoàn toàn hợp lý; không nhất thiết phải tạo interface cho mọi phương thức.

Interface có lợi khi:

- Nhiều loại object cùng thực hiện một khả năng, ví dụ `IDamageable`, `IInteractable` hoặc `ISaveable`.
- Một hệ thống nên phụ thuộc vào **hợp đồng** hơn là implementation cụ thể, ví dụ hệ thống sát thương không cần biết đó là Boss hay Enemy thường.
- Cần thay thế implementation để viết test hoặc tạo phiên bản khác cho nền tảng.

**Không tạo interface chỉ để giảm số ký tự khi gõ:** nếu chỉ có một loại component, không có nhu cầu đổi implementation và gọi trực tiếp đã rõ ràng, một class tham chiếu cụ thể thường dễ bảo trì hơn.

### 2.4. Giới hạn của interface trong Inspector

Unity serialize các tham chiếu `UnityEngine.Object` như `MonoBehaviour`, `GameObject` và `ScriptableObject` theo quy tắc của serializer. Một field như:

~~~csharp
// Không giả định field interface này sẽ
// được Inspector mặc định serialize như MonoBehaviour.
[SerializeField] private IDamageable target;
~~~

thường **không** được hỗ trợ bằng cơ chế object-reference thông thường, vì interface không kế thừa `UnityEngine.Object`. Muốn kéo thả component có interface từ Inspector, một cách đơn giản là serialize `MonoBehaviour` rồi xác thực:

~~~csharp
using UnityEngine;

public sealed class DamageSender : MonoBehaviour
{
    [SerializeField]
    private MonoBehaviour targetBehaviour;

    private IDamageable target;

    private void Awake()
    {
        target = targetBehaviour as IDamageable;

        if (target == null)
        {
            Debug.LogError(
                "Target phải là MonoBehaviour thực hiện IDamageable.",
                this);
        }
    }

    public void Hit(int amount)
    {
        // Kiểm tra cả Unity Object thật sự còn sống.
        if (targetBehaviour == null || target == null)
            return;

        target.TakeDamage(amount);
    }
}
~~~

Đoạn code trên kiểm tra `targetBehaviour == null` theo ngữ nghĩa **Unity Object** trước khi gọi interface. Nếu object Unity được destroy trong lúc chạy, một interface reference có thể giữ managed wrapper; riêng toán tử `?.` trên interface C# không thay thế kiểm tra này. Vẫn cần quản lý vòng đời và bỏ tham chiếu khi object bị hủy. Nếu chỉ cần một component cụ thể, field typed `EnemyHealth` sẽ đơn giản hơn. `[SerializeReference]` cũng **không phải giải pháp thay thế trực tiếp** cho tham chiếu component Unity nằm trong scene.

## 3. C# event: một nơi phát, nhiều thành phần phản ứng

Một `event Action<int> HealthChanged` là cơ chế **publish/subscribe**:

~~~mermaid
flowchart LR
    Damage["Projectile<br/>IDamageable.TakeDamage"] --> Health["EnemyHealth<br/>sở hữu CurrentHealth"]
    Health --> Event["HealthChanged(newHp)"]
    Event --> UI["HealthView<br/>cập nhật Slider"]
    Event --> FX["HitVFX<br/>đổi hiệu ứng"]
    Event --> Audio["AudioListener<br/>phát âm thanh"]
~~~

`EnemyHealth` chỉ biết nó đã đổi HP; nó không biết có bao nhiêu người quan sát. Vì vậy, việc thêm một UI hoặc VFX không làm script quản lý HP phải kéo thêm tham chiếu và gọi nhiều phương thức riêng.

### 3.1. Subscriber nhận trạng thái đúng cách

Tạo file `EnemyHealthView.cs` (dùng Unity UI/uGUI để có `Slider`):

~~~csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class EnemyHealthView : MonoBehaviour
{
    [SerializeField] private EnemyHealth target;
    [SerializeField] private Slider slider;

    private bool initialSyncDone;

    private void OnEnable()
    {
        if (target == null)
            return;

        target.HealthChanged += UpdateHealth;

        // Khi UI bật lại sau lần Start đầu tiên,
        // đồng bộ với giá trị mới nhất.
        if (initialSyncDone)
            UpdateHealth(target.CurrentHealth);
    }

    private void Start()
    {
        initialSyncDone = true;

        // Với Enemy đang active trong scene nạp ban đầu,
        // Awake của Enemy đã có cơ hội khởi tạo CurrentHealth.
        if (target != null)
            UpdateHealth(target.CurrentHealth);
    }

    private void OnDisable()
    {
        if (target != null)
            target.HealthChanged -= UpdateHealth;
    }

    private void UpdateHealth(int newHealth)
    {
        if (slider == null || target == null)
            return;

        slider.minValue = 0f;
        slider.maxValue = target.MaxHealth;
        slider.value = newHealth;
    }
}
~~~

**Vì sao OnEnable/OnDisable đi thành cặp?**

- `OnEnable` chạy mỗi lần component được kích hoạt, nên thêm subscription ở đây phù hợp cho listener chỉ hoạt động trong thời gian enabled.
- `OnDisable` gỡ subscription khi UI bị tắt, khi GameObject bị vô hiệu hóa hoặc khi object đang bị hủy.
- `Start` giúp đồng bộ snapshot ban đầu sau giai đoạn `Awake` của các object active ban đầu. **Event không tự phát lại** các thay đổi diễn ra trước khi subscriber đăng ký.
- Khi UI bật lại sau `Start`, `OnEnable` đọc lại `CurrentHealth`; nếu không, thanh máu có thể hiển thị trạng thái cũ.

Ví dụ này giả định `EnemyHealth` đã tồn tại trong scene và được gán qua Inspector. Với enemy spawn muộn hoặc pooled, xây phương thức `Bind(EnemyHealth newTarget)` để **gỡ event ở đối tượng cũ, thay tham chiếu, đăng ký đối tượng mới và cập nhật snapshot**. Không giữ tham chiếu đến Enemy instance đã bị destroy sau khi dỡ scene.

### 3.2. Những điều C# event không tự làm

| Tính chất | Điều cần hiểu |
| --- | --- |
| **Đồng bộ** | `HealthChanged?.Invoke(value)` gọi listener trên cùng luồng với nơi phát, theo cách gọi thông thường của delegate. |
| **Không lưu lịch sử** | Người đăng ký sau không tự nhận trạng thái trước đó. Đọc `CurrentHealth` để đồng bộ. |
| **Không phải cơ chế gửi mạng** | Event chỉ gọi callback trong quá trình đang chạy; multiplayer cần hệ thống networking riêng. |
| **Không bảo đảm luôn có listener** | Có thể không có ai đăng ký; dùng `?.Invoke` để xử lý null. |
| **Không có cơ chế hủy đăng ký tự động theo scene** | Listener phải gỡ trong vòng đời phù hợp. |
| **Lỗi listener là lỗi thực thi** | Nếu handler ném exception hoặc chạy tác vụ nặng, nó có thể làm gián đoạn chuỗi callback và gây lỗi gameplay. |
| **Không tự chạy trên main thread** | Nếu event được phát từ worker thread, callback chạy trong ngữ cảnh thread đó; không được thao tác API Unity không an toàn ngoài main thread. |

Với thông báo định kỳ mỗi frame cho hàng trăm object, event không tự động hiệu quả hơn một vòng lặp; hãy đo bằng **Unity Profiler**. Các handler nặng, truy vấn scene hoặc cấp phát động ở tần suất cao vẫn có thể làm giảm FPS trên thiết bị di động.

### 3.3. Khi nào dùng event thay vì gọi trực tiếp?

- Sát thương đi vào **một mục tiêu cụ thể**: gọi trực tiếp `target.TakeDamage(amount)` qua `IDamageable`.
- Khi máu **đã thay đổi**: phát `HealthChanged`; UI, âm thanh, hiệu ứng có thể cùng phản ứng.
- Khi **cần xác nhận lệnh mở cửa đã thành công**: gọi một phương thức trả kết quả (hoặc giao thức bất đồng bộ rõ ràng), không chỉ phát event rồi giả định cửa đã mở.
- Khi **cần giá trị hiện tại**: đọc property của chủ sở hữu trạng thái, không chờ event bất kỳ xuất hiện.

## 4. UnityEvent: cho phép nối callback bằng Inspector

Unity có `UnityEngine.Events.UnityEvent`, một loại event **có thể được Unity serialize**, cho phép người thiết kế gắn callback trong Inspector. Nó phù hợp cho các liên kết **cấu hình rõ bằng prefab/scene**, ví dụ nút UI kích hoạt cửa hoặc sự kiện tương tác dùng bởi artist/level designer.

Tạo file `DoorButton.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.Events;

public sealed class DoorButton : MonoBehaviour
{
    [SerializeField]
    private UnityEvent onPressed = new UnityEvent();

    public void Press()
    {
        onPressed?.Invoke();
    }
}
~~~

Tạo file `DoorController.cs`:

~~~csharp
using UnityEngine;

public sealed class DoorController : MonoBehaviour
{
    public void Open()
    {
        Debug.Log("Cửa được mở.", this);
        // Game thật: bật animation/đổi collider.
    }
}
~~~

Cách dùng:

1. Gắn `DoorButton` lên một GameObject và `DoorController` lên cửa trong **cùng scene** hoặc cùng prefab hierarchy.
2. Trong Inspector của `DoorButton`, mở danh sách `On Pressed`, nhấn `+`.
3. Kéo GameObject chứa `DoorController` vào ô target, chọn phương thức `DoorController.Open()`.
4. Gọi `Press()` từ luồng input thích hợp hoặc từ một nút UI; xem Console.

**Điểm mạnh:** level designer có thể đổi đối tượng nhận callback bằng Inspector mà không sửa code, và liên kết được lưu như một phần dữ liệu scene/prefab.

**Giới hạn:**

- Các callback cấu hình sẵn trong Inspector là **persistent listeners**; callback thêm bằng `AddListener` là **runtime listeners**. `RemoveListener` chỉ gỡ listener runtime tương ứng, không xóa cấu hình persistent trong Inspector.
- Nếu prefab asset cần tham chiếu GameObject chỉ tồn tại trong **một scene khác**, liên kết Inspector không phải tham chiếu bền vững giữa hai scene. Dùng scene controller/bind runtime hoặc channel phù hợp.
- Event vẫn có thể giữ tham chiếu tới target; target Unity đã bị hủy sẽ không còn là người nhận hợp lệ. Khi chuyển scene, kiểm tra dữ liệu liên kết.
- **Không dựa vào thứ tự gọi callback** trong danh sách UnityEvent để thực hiện quy trình có dependency bắt buộc; hãy viết một controller gọi các bước theo thứ tự rõ ràng.
- Dùng UnityEvent cho những điểm **có lợi khi cấu hình bằng Editor**. Với gameplay gọi rất thường xuyên, C# event hoặc phương thức trực tiếp thường dễ theo dõi kiểu dữ liệu và tối ưu hơn.

UnityEvent còn hỗ trợ phiên bản có tham số, ví dụ `UnityEvent<int>`. Khi cần hiển thị trong Inspector hoặc hỗ trợ nhiều Editor khác nhau, có thể định nghĩa class con `[Serializable] : UnityEvent<int>`. Đối với thông điệp phức tạp, cấu trúc dữ liệu C# có kiểu mạnh thường rõ ràng hơn một danh sách callback kéo thả dài.

## 5. Message theo phạm vi scene: tránh các hệ thống ngang hàng biết lẫn nhau

Giả sử một đồng xu được nhặt. Các kết quả mong muốn:

- Hệ thống điểm cộng điểm cho người chơi.
- Hệ thống âm thanh phát hiệu ứng.
- UI cập nhật số điểm.
- Hệ thống nhiệm vụ tăng số xu đã nhặt.

Nếu `CoinPickup` giữ bốn tham chiếu tới bốn manager, mỗi khi thêm tính năng mới nó phải sửa. Một **kênh thông điệp thuộc scene** giúp những hệ thống này chỉ phụ thuộc vào loại thông điệp và kênh chung.

### 5.1. Định nghĩa payload có kiểu mạnh

Tạo `CoinCollectedMessage.cs`:

~~~csharp
using UnityEngine;

public readonly struct CoinCollectedMessage
{
    public readonly int Amount;
    public readonly Vector3 WorldPosition;

    public CoinCollectedMessage(int amount, Vector3 worldPosition)
    {
        Amount = amount;
        WorldPosition = worldPosition;
    }
}
~~~

**Message là một snapshot của sự kiện đã xảy ra.** Nó chứa số xu và vị trí thế giới, không bắt người nghe giữ một `GameObject` coin sắp bị hủy. Với những message tồn tại qua nhiều scene hoặc mạng, ưu tiên **ID/giá trị** thay cho tham chiếu `MonoBehaviour` hay `Transform` của một scene.

### 5.2. Tạo kênh sống trong scene

Tạo `LevelMessages.cs`:

~~~csharp
using System;
using UnityEngine;

public sealed class LevelMessages : MonoBehaviour
{
    public event Action<CoinCollectedMessage> CoinCollected;

    public void PublishCoinCollected(CoinCollectedMessage message)
    {
        CoinCollected?.Invoke(message);
    }
}
~~~

Đặt một GameObject `LevelMessages` ở root scene. Kênh này được **scene sở hữu**: khi scene unload, nó cùng các GameObject thường của scene bị hủy. Không cần static/global nếu chỉ các thành phần trong màn đó quan tâm đến coin.

### 5.3. Đối tượng phát thông điệp

Tạo `CoinPickup2D.cs`:

~~~csharp
using UnityEngine;

public sealed class CoinPickup2D : MonoBehaviour
{
    [SerializeField] private LevelMessages messages;
    [SerializeField, Min(1)] private int amount = 1;

    private bool collected;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected || !other.CompareTag("Player"))
            return;

        collected = true;

        if (messages != null)
        {
            messages.PublishCoinCollected(
                new CoinCollectedMessage(
                    amount, transform.position));
        }
        else
        {
            Debug.LogError(
                "CoinPickup2D chưa được gán LevelMessages.",
                this);
        }

        Destroy(gameObject);
    }
}
~~~

Trong ví dụ, `Player` được gắn tag `Player` trên **đúng GameObject có Collider2D** đi vào trigger. Nếu collider thuộc con còn tag nằm ở root, cần dùng component nhận dạng ở parent hoặc thay quy tắc nhận diện phù hợp. Cấu hình `Collider2D` với **Is Trigger**, `Rigidbody2D` và cặp Layer được Physics 2D cho phép để callback chạy.

### 5.4. Hệ thống điểm chỉ quan tâm thông điệp

Tạo `LevelScore.cs`:

~~~csharp
using UnityEngine;

public sealed class LevelScore : MonoBehaviour
{
    [SerializeField] private LevelMessages messages;

    public int Score { get; private set; }

    private void OnEnable()
    {
        if (messages != null)
            messages.CoinCollected += OnCoinCollected;
    }

    private void OnDisable()
    {
        if (messages != null)
            messages.CoinCollected -= OnCoinCollected;
    }

    private void OnCoinCollected(CoinCollectedMessage message)
    {
        if (message.Amount <= 0)
            return;

        Score += message.Amount;
        Debug.Log("Tổng số xu: " + Score, this);
    }
}
~~~

Một `CoinSoundListener` khác có thể đăng ký cùng event và dùng `message.WorldPosition` để phát âm thanh 3D ở nơi đồng xu được nhặt. Hệ thống nhiệm vụ cũng có thể lắng nghe mà `CoinPickup2D` không cần sửa.

Để UI hiển thị điểm đúng ngay khi mở, nó nên **đọc snapshot từ `LevelScore.Score`** khi bind/enable phù hợp, thay vì chỉ chờ `CoinCollected`. Nếu muốn UI nghe một event `ScoreChanged` riêng của `LevelScore`, đó là hai sự kiện khác trách nhiệm: **CoinCollected** mô tả hành động, **ScoreChanged** mô tả trạng thái tổng điểm mới.

### 5.5. Sơ đồ phạm vi và trách nhiệm

~~~mermaid
flowchart LR
    Coin["CoinPickup2D<br/>nguồn thông điệp"] --> Bus["LevelMessages<br/>lifecycle của scene"]
    Bus --> Score["LevelScore<br/>thay đổi Score"]
    Bus --> Sound["CoinSoundListener<br/>phát SFX"]
    Bus --> Quest["QuestTracker<br/>cập nhật nhiệm vụ"]
    Score --> HUD["ScoreHUD<br/>đọc/nhận ScoreChanged"]
~~~

Message bus không thay thế **chủ sở hữu trạng thái**. Kênh chỉ vận chuyển thông báo; `LevelScore` sở hữu điểm, `QuestTracker` sở hữu tiến độ nhiệm vụ. Nếu kênh cố giữ tất cả state, quản lý scene, ghi save, phát audio và tải prefab, nó sẽ trở thành một **God Object** khó kiểm thử.

### 5.6. Tác động khi chuyển scene

Khi `LoadSceneMode.Single` thay scene, đối tượng `LevelMessages` và các listener của scene cũ thường bị hủy. Không nên giữ event delegate trỏ về `LevelScore` cũ trong một manager `DontDestroyOnLoad`.

Nếu cần mang **điểm số** sang màn khác, hãy chuyển giá trị hoặc ID vào một `RunState`/`GameSession`, rồi dựng lại `LevelScore` của scene mới từ snapshot. **Không dùng một event đã phát như cơ chế lưu trạng thái**.

Trong scene additive, cần xác định message thuộc scene nào: tránh việc hai scene cùng nhặt xu nhưng vô tình cộng vào một điểm không liên quan. Có thể cho mỗi scene một `LevelMessages` hoặc chủ động thiết kế một service theo vùng/thế giới có vòng đời dài hơn.

## 6. Khi nào dùng ScriptableObject event channel?

Đối với những prefab hoặc scene cần trao đổi sự kiện mà không kéo tham chiếu scene sang nhau, **ScriptableObject event channel** là một mẫu kiến trúc do dự án tự xây, dựa trên việc Unity cho phép nhiều object tham chiếu một asset chung. Đây **không phải** hệ thống message bus bắt buộc có sẵn trong Unity.

Tạo `VoidEventChannel.cs`:

~~~csharp
using System;
using UnityEngine;

[CreateAssetMenu(
    fileName = "NewEventChannel",
    menuName = "Game/Events/Void Channel")]
public sealed class VoidEventChannel : ScriptableObject
{
    public event Action Raised;

    public void Raise()
    {
        Raised?.Invoke();
    }
}
~~~

Một publisher:

~~~csharp
using UnityEngine;

public sealed class PauseRequestButton : MonoBehaviour
{
    [SerializeField] private VoidEventChannel pauseRequested;

    public void Click()
    {
        if (pauseRequested != null)
            pauseRequested.Raise();
    }
}
~~~

Một listener:

~~~csharp
using UnityEngine;

public sealed class PausePresenter : MonoBehaviour
{
    [SerializeField] private VoidEventChannel pauseRequested;

    private void OnEnable()
    {
        if (pauseRequested != null)
            pauseRequested.Raised += ShowPause;
    }

    private void OnDisable()
    {
        if (pauseRequested != null)
            pauseRequested.Raised -= ShowPause;
    }

    private void ShowPause()
    {
        Debug.Log("Hiển thị menu Pause.", this);
    }
}
~~~

Tạo một asset từ **Assets > Create > Game > Events > Void Channel**, đặt tên `PauseRequestedChannel`, rồi kéo **cùng asset** vào các field tương ứng của publisher và listener. Đây là cách các prefab có thể biết “kênh sự kiện chung” mà không tham chiếu trực tiếp `PausePresenter` trong scene.

**Giới hạn cần quản lý rõ:**

- C# event `Raised` là **runtime subscription**, không phải danh sách callback serialized trong Inspector. Asset được lưu, còn listener được đăng ký khi chạy.
- Nếu scene listener đã unload mà không hủy đăng ký, channel có thể còn delegate trỏ vào managed object cũ. Luôn ghép `OnEnable` và `OnDisable`.
- Nếu người gửi phát trước khi người nhận xuất hiện, sự kiện bị **bỏ lỡ**. Cần state service/snapshot nếu thông tin phải tồn tại.
- Một asset channel dễ bị nhiều scene dùng chung ngoài ý muốn. Đặt tên theo phạm vi rõ, ví dụ `RunPauseRequested`, thay vì `GlobalEvent`.
- Với các biến thể phức tạp, có thể cần reset subscriptions khi vào Play Mode và xây quy ước khởi tạo rõ ràng. Không dùng channel asset làm nơi lưu `MonoBehaviour` scene cũ.

**Lựa chọn:** dùng event của một component/manager trực tiếp nếu các object đã có tham chiếu rõ ràng và cùng vòng đời; dùng ScriptableObject channel khi các prefab/scene cần ghép bằng asset mà không kéo tham chiếu vào nhau, và nhóm sẵn sàng quản lý vòng đời subscription.

## 7. SendMessage và BroadcastMessage: API khác với event bus

Unity có các API cổ điển:

| API | Phạm vi người nhận | Cơ chế |
| --- | --- | --- |
| `gameObject.SendMessage("Open")` | Các `MonoBehaviour` trên **chính GameObject đó**. | Unity tìm và gọi phương thức mang tên chuỗi. |
| `gameObject.SendMessageUpwards("Open")` | Các `MonoBehaviour` trên GameObject và các object **cha**. | Tìm theo tên qua hierarchy lên trên. |
| `gameObject.BroadcastMessage("Open")` | Các `MonoBehaviour` trên GameObject và các object **con**. | Tìm theo tên trên hierarchy bên dưới. |

Ví dụ:

~~~csharp
using UnityEngine;

public sealed class LegacyOpenCaller : MonoBehaviour
{
    [SerializeField] private GameObject receiver;

    public void TryOpen()
    {
        if (receiver == null)
            return;

        receiver.SendMessage(
            "Open",
            SendMessageOptions.DontRequireReceiver);
    }
}
~~~

`DontRequireReceiver` bỏ yêu cầu phải có phương thức tên `Open`. Với tùy chọn mặc định `RequireReceiver`, Unity báo lỗi nếu không có component phù hợp nhận thông điệp.

Các giới hạn khi dùng cho kiến trúc gameplay:

- Tên `"Open"` là **chuỗi**: trình biên dịch không phát hiện phương thức bị đổi tên hoặc viết sai.
- Thông điệp được gửi cho những component có phương thức trùng tên trong phạm vi hierarchy, **không có hợp đồng C# kiểm tra kiểu rõ ràng** như interface.
- Khó thấy luồng phụ thuộc, tìm nơi gọi trong IDE, xử lý kết quả trả về hay kiểm soát nhiều receiver.
- Không phải công cụ gửi thông điệp giữa mọi scene hoặc qua network.
- Có chi phí lookup/call động; trong logic tốc độ cao hoặc chạy mỗi frame, cần ưu tiên cách có kiểu mạnh và đo hiệu năng nếu vẫn dùng.
- Những object inactive có thể không nhận theo cách SendMessage được Unity quy định.

Thay vào đó, nếu cần mở một cửa có `IDoorOpener`:

~~~csharp
public interface IDoorOpener
{
    void Open();
}
~~~

~~~csharp
using UnityEngine;

public sealed class TypedOpenCaller : MonoBehaviour
{
    [SerializeField] private MonoBehaviour receiver;

    public void TryOpen()
    {
        if (receiver == null)
            return;

        IDoorOpener opener = receiver as IDoorOpener;

        if (opener == null)
        {
            Debug.LogError(
                "Receiver không thực hiện IDoorOpener.",
                this);
            return;
        }

        opener.Open();
    }
}
~~~

Kiểu interface cho phép IDE hiểu tên phương thức, dễ refactor và cho lỗi cấu hình rõ ràng. `SendMessage` vẫn có thể hữu ích khi tích hợp **mã cũ** hoặc thao tác Editor đơn giản; đừng biến nó thành cơ chế mặc định cho hệ thống chiến đấu hoặc quản lý tiến độ.

### Unity "messages" của vòng đời là một khái niệm khác

Những hàm như `Awake`, `Start`, `OnEnable`, `Update` và `OnTriggerEnter2D` thường được tài liệu Unity gọi là **event functions/Unity messages**. Chúng được engine gọi ở những mốc riêng trong vòng đời và hệ thống vật lý. Chúng **không** đồng nghĩa với việc tự tạo kênh `CoinCollectedMessage`, và cũng không phải reason để đặt mọi giao tiếp gameplay vào `Update`.

## 8. Bảng chọn theo phạm vi

### 8.1. Phạm vi nhỏ nhất phù hợp

| Tình huống | Cách ưu tiên | Vì sao? |
| --- | --- | --- |
| Player tương tác với đúng một cửa | Gọi phương thức của `DoorController` hoặc `IDoorOpener` | Có mục tiêu cụ thể; muốn biết kết quả. |
| Đạn chạm bất kỳ đối tượng nhận damage | `IDamageable` | Nhiều implementation cùng năng lực, không cần phụ thuộc class Enemy. |
| UI và VFX của một Enemy nghe thay đổi HP | `EnemyHealth.HealthChanged` | Một publisher có nhiều listener; vòng đời cùng enemy. |
| Nút trong prefab cần kích hoạt animation do designer nối | `UnityEvent` | Cấu hình trực quan trong Inspector. |
| Coin, Score, SFX và Quest trong một màn | `LevelMessages`, message kiểu mạnh | Các hệ thống trong scene có thể thêm listener mà không sửa Coin. |
| Pause từ nhiều prefab/scene | Persistent service hoặc `ScriptableObject` event channel có quy tắc ownership | Không tham chiếu trực tiếp UI instance của scene khác. |
| Chọn nhân vật/điểm số khi chuyển level | Dữ liệu `RunState`/session và rebind tại scene đích | Thông tin phải tồn tại; event không lưu trạng thái. |
| Đổi trạng thái trên nhiều client mạng | Cơ chế networking (RPC/state synchronization) và ID network | Event C# chỉ vận hành trong một runtime, không tự gửi mạng. |
| Tải asset bất đồng bộ cần kết quả hoặc hủy | API async phù hợp và cancellation/ownership | Cần biết hoàn tất/thất bại, không chỉ phát sự kiện rồi bỏ đi. |
| Liên kết một số method bằng tên trên đối tượng cũ | `SendMessage` trong phạm vi hẹp, có kiểm soát | Hữu ích cho tương thích legacy; không khuyến khích mở rộng. |

### 8.2. Thứ tự quyết định đơn giản

~~~text
Tôi có biết đúng receiver cần gọi không?
├─ Có
│  ├─ Chỉ một implementation rõ ràng → gọi trực tiếp
│  └─ Nhiều implementation cùng năng lực → interface
└─ Không / nhiều listener cùng cần biết
   ├─ Một publisher cụ thể → C# event trên publisher
   ├─ Cấu hình bằng Inspector → UnityEvent
   ├─ Nhiều system trong một scene → scene-scoped message hub
   └─ Cần qua scene → dịch vụ có vòng đời rõ / event channel

Thông tin cần được đọc lại sau khi phát?
├─ Có → lưu trong state owner, gửi event chỉ để thông báo thay đổi
└─ Không → event/message một lần có thể đủ
~~~

Một thiết kế nhỏ, dễ theo dõi thường tốt hơn việc xây ngay hệ thống generic `EventBus.Publish<T>` cho mọi thao tác. Khi một event bus toàn cục nhận hàng trăm message mà không có quy tắc ownership, người mới khó biết ai phát, ai nhận và khi nào listener vẫn còn sống.

## 9. Những rủi ro của event và message theo vòng đời Unity

### 9.1. Quên hủy đăng ký khi disable/destroy

Nếu một singleton persistent có:

~~~csharp
public static event Action<int> ScoreChanged;
~~~

và HUD của scene cũ đã đăng ký nhưng không `-=`, khi chuyển scene và tạo HUD mới, publisher có thể còn delegate trỏ tới HUD cũ. Điều này gây callback lặp, tham chiếu `UnityEngine.Object` bị hủy hoặc giữ bộ nhớ managed lâu hơn cần thiết.

**Nguyên tắc:** đăng ký trong `OnEnable` thì gỡ trong `OnDisable`, kể cả khi game dùng object pooling. Nếu đăng ký ở nơi khác (`Awake`, `Bind`, service initialize), phải có điểm gỡ đối xứng (`OnDestroy`, `Unbind`, dispose) và kiểm tra điều kiện rebind.

### 9.2. Static event và Enter Play Mode

Một static event không thuộc vòng đời của một GameObject. Khi Unity Editor tắt **Domain Reload** để vào Play Mode nhanh, static data/delegate có thể còn lại từ phiên Play trước. Cần chủ động reset theo chiến lược khởi tạo của project.

Ví dụ cho dự án *thật sự cần* một static event cấp ứng dụng:

~~~csharp
using System;
using UnityEngine;

public static class GlobalPauseSignal
{
    public static event Action<bool> PauseChanged;

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void Reset()
    {
        PauseChanged = null;
    }

    public static void Publish(bool paused)
    {
        PauseChanged?.Invoke(paused);
    }
}
~~~

Static event không nên chứa tham chiếu tới đối tượng scene cũ. Reset lúc bắt đầu phiên là một lớp phòng vệ, nhưng **không thay thế `-=` của listener** khi scene bị unload hoặc khi component bị disabled trong phiên chạy đó. Chọn **một nơi sở hữu trạng thái pause**; event chỉ thông báo trạng thái.

### 9.3. Pooled object và đổi receiver

Một enemy bị tắt bằng `SetActive(false)` rồi bật lại có thể **không chạy lại `Awake` và `Start`**. Nếu event subscription/reset chỉ có ở `Start`, object được tái sử dụng dễ nhận sự kiện sai. Hãy tách:

- **`Awake`:** lấy component nội bộ cần dùng một lần.
- **`OnEnable`:** đăng ký listener cho chu kỳ hoạt động.
- **`OnDisable`:** gỡ listener.
- **`ResetForSpawn/Initialize`:** nhận dữ liệu mới mỗi lần pool tái sử dụng; có thể reset HP và thông báo state mới khi sẵn sàng.

Nếu listener đang trỏ tới `EnemyHealth` cũ, phải `Unbind` trước khi bind enemy mới. Đừng suy ra một field tham chiếu `EnemyHealth` tự đổi sang instance spawn mới chỉ vì cùng prefab.

### 9.4. Gửi trước khi người nghe sẵn sàng

Giả sử `CoinPickup` phát event trong `Awake`, nhưng `LevelScore` chỉ đăng ký trong `OnEnable`. Thứ tự callback giữa những GameObject khác nhau không phải hợp đồng đảm bảo toàn bộ receiver đã đăng ký. Event có thể mất.

Cách sửa tùy bài toán:

1. Nếu **bắt buộc xử lý lệnh**, gọi service/receiver cụ thể sau bước khởi tạo tường minh, hoặc có queue/ack được thiết kế chủ động.
2. Nếu **thông báo trạng thái**, lưu trạng thái tại owner và để listener đọc snapshot khi bind.
3. Nếu sự kiện chỉ có ý nghĩa sau lúc gameplay sẵn sàng, tổ chức `Bootstrap.Initialize → Subscribe → StartGameplay` thay vì phát ngay trong `Awake` của object ngẫu nhiên.

### 9.5. Thứ tự callback và xử lý lỗi

Không dựa vào thứ tự đăng ký của nhiều listener để tạo chuỗi như:

~~~text
1) Trừ điểm → 2) Ghi save → 3) Chuyển scene
~~~

Nếu thứ tự nghiệp vụ quan trọng, một **coordinator** cần gọi từng bước theo thứ tự và xử lý lỗi rõ ràng. C# delegate invoke thường đồng bộ, nhưng handler có thể ném exception hoặc thay đổi state gây tác động lẫn nhau. UnityEvent cũng không cam kết thứ tự các callback. Event không phải transaction hay message queue bền vững.

### 9.6. Phân biệt thread, async và network

- Unity API điều khiển scene, GameObject, Transform, component, render và đa số gameplay cần chạy trên **main thread**. Nếu nhận sự kiện từ thread khác hoặc callback mạng, đưa công việc Unity về cơ chế dispatcher/scheduler hợp lệ.
- C# event thông thường **không chờ** coroutine, `Task` hoặc async handler hoàn thành. Khi cần kết quả, lỗi hoặc cancellation, thiết kế giao thức async rõ ràng.
- Sự kiện C# không tự nhân bản trạng thái đến client/server. Trong multiplayer, xác định phía có quyền quyết định (authority), dữ liệu gửi qua mạng và ID object trước khi phát event địa phương để cập nhật UI/VFX.

## 10. Thiết kế message: nội dung rõ, nguồn rõ, chủ sở hữu rõ

Một message nên đặt tên theo **điều đã xảy ra**, thể hiện dữ liệu cần thiết mà không bắt receiver tìm lại các GameObject liên quan:

~~~csharp
public readonly struct EnemyDefeatedMessage
{
    public readonly string EnemyTypeId;
    public readonly int ScoreReward;
    public readonly int SpawnSequence;

    public EnemyDefeatedMessage(
        string enemyTypeId,
        int scoreReward,
        int spawnSequence)
    {
        EnemyTypeId = enemyTypeId;
        ScoreReward = scoreReward;
        SpawnSequence = spawnSequence;
    }
}
~~~

Ví dụ `EnemyTypeId` dùng để biết loại quái, `ScoreReward` là điểm cần cộng, `SpawnSequence` là số thứ tự sinh quái do hệ thống quản lý trong một trận. Nếu cần ID bền qua save/network, phải có quy ước rõ cho phạm vi và tính duy nhất; **không dùng `GetInstanceID()` làm ID lâu dài**.

Một số quy tắc thực dụng:

- **Đặt tên event theo điều đã xảy ra:** `HealthChanged`, `CoinCollected`, `WaveStarted`; đặt tên command theo yêu cầu: `RequestPause`, `OpenDoor`.
- **Message nhỏ và đủ dữ liệu:** listener không nên phải tìm lại mọi thứ bằng `GameObject.Find`.
- **Xác định ownership:** ai phát, ai được nghe, kênh sống đến lúc nào, khi nào unsubscribe?
- **Không lưu callback thành dữ liệu save:** save tiến độ bằng model/ID, không serialize delegate chứa scene object.
- **Không mặc định broadcast toàn bộ gameplay:** chỉ mở rộng phạm vi khi có receiver thực sự cần.
- **Nếu có thể phát lại/nhận trùng:** handler phải xử lý **idempotency** hoặc deduplicate theo ID/ngữ cảnh khi bài toán yêu cầu; đặc biệt với network/retry.
- **Quan sát được:** có thể log loại message và sender trong bản debug, nhưng tránh spam log trong `Update` hoặc trên hàng nghìn object ở bản build.

### Vì sao không dùng duy nhất một GlobalEventBus?

Một global bus có vẻ nhanh lúc đầu: mọi script đều có thể publish/subscribe ở bất kỳ đâu. Nhưng nó tạo **phụ thuộc ngầm**:

- Không ai sở hữu vòng đời của bus và listener.
- Một scene mới có thể nhận sự kiện chỉ dành cho scene cũ.
- Các hệ thống có thể nhận sai thứ tự hoặc nhiều lần khi reload/pooling.
- Tìm nơi phát thông điệp khó hơn một tham chiếu trực tiếp.
- Sự kiện quan trọng bị mất nếu chưa có subscriber; bus không tự có replay, persistence hay delivery guarantee.

Một **scene-scoped hub** hoặc **publisher có tên cụ thể** thường dễ gỡ lỗi hơn. Nếu thật sự cần run-level/global bus, hãy tài liệu hóa những điều trên như một API công khai của hệ thống, không dùng vì muốn tránh kéo reference trong mọi trường hợp.

## 11. Ví dụ kiến trúc game: phối hợp nhiều cơ chế mà vẫn rõ ràng

Giả sử game platformer 2D có một nhân vật, enemy, đồng xu, cổng cuối màn, thanh HP và nhạc nền. Đề xuất cách phối hợp:

~~~mermaid
flowchart TB
    Input["PlayerAttack<br/>nhận input"] -->|"gọi IDamageable"| Enemy["EnemyHealth"]
    Enemy -->|"HealthChanged"| HealthHUD["EnemyHealthView"]
    Enemy -->|"Died"| Wave["WaveController"]
    Coin["CoinPickup2D"] -->|"CoinCollectedMessage"| LevelBus["LevelMessages"]
    LevelBus --> LevelScore["LevelScore"]
    LevelBus --> CoinSfx["CoinSfx"]
    LevelScore -->|"snapshot/state changed"| ScoreHUD["ScoreHUD"]
    GateButton["ExitGateButton"] -->|"UnityEvent/Open"| Gate["ExitGateController"]
    GameSession["RunState: score, lives, levelId"] -.-> NextScene["Scene mới bind lại Player/UI"]
~~~

| Quyết định | Lý do |
| --- | --- |
| Projectile gọi `IDamageable` | Cần tác động đúng một đối tượng; các kiểu địch/thùng cùng nhận sát thương. |
| Enemy phát `HealthChanged` và `Died` | UI và hiệu ứng quan tâm đến kết quả, không cần Enemy tham chiếu từng listener. |
| Coin gửi `CoinCollectedMessage` qua `LevelMessages` | Score/SFX/Quest có thể mở rộng trong phạm vi cùng một scene. |
| Button dùng `UnityEvent` | Level designer cấu hình cổng mục tiêu ngay trên Inspector. |
| `RunState` chuyển giá trị giữa scene | Không giữ `Transform`, `Slider` hoặc `EnemyHealth` của scene cũ trong session. |
| Nhạc nền có manager persistent riêng khi cần | Dịch vụ có lý do sống xuyên scene; không kéo toàn bộ Player/HUD theo nó. |

Kiến trúc có thể thay đổi khi game lớn lên. Bản prototype đơn giản chỉ cần phương thức trực tiếp, còn game với nhiều hệ thống cùng phản ứng sự kiện có thể dùng event scoped. **Mục tiêu là giảm phụ thuộc gây lỗi, không phải tối đa hóa số tầng trừu tượng.**

## 12. Quy trình kiểm thử và gỡ lỗi

### 12.1. Các ca tối thiểu

| Ca thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Interface trúng đích | Đạn trigger vào Enemy có `IDamageable`. | HP giảm đúng số `damage` một lần. |
| Đối tượng không hỗ trợ | Đạn trigger vào tường không có `IDamageable`. | Không gọi damage, không ném exception. |
| Cập nhật UI | Enemy bị trừ HP rồi bật/tắt HealthView. | Thanh HP hiển thị giá trị hiện tại; không nhận trùng event. |
| Nhiều listener | LevelScore và listener SFX cùng nghe `CoinCollected`. | Cả hai nhận một message, mỗi hệ thống làm đúng trách nhiệm. |
| Thiếu listener | Tạm tắt LevelScore trước khi nhặt coin. | Event không crash; bài kiểm thử ghi nhận kết quả mất xử lý nếu đây là yêu cầu bắt buộc, và chỉ ra cách sửa. |
| Load scene | Gameplay → Menu → Gameplay. | Listener cũ được gỡ; không phát callback vào object đã hủy. |
| Object pooling | Tắt/bật enemy hoặc UI 5 lần. | Không tăng số handler lặp ngoài ý muốn; state được reset/bind đúng. |
| Inspector UnityEvent | Gắn callback mở cửa, sau đó thay prefab/scene theo thiết kế. | Callback đúng object, không còn Missing target. |
| Message ID | Hai enemy có cùng loại nhưng khác ID runtime/gameplay. | Không cộng điểm/giết sai đối tượng vì chỉ so Tag chung. |
| Build | Chạy trên thiết bị mục tiêu. | Không có lỗi lifecycle, số lượng callback và thời gian xử lý đạt ngân sách. |

### 12.2. Quy trình điều tra lỗi

1. **Xác định publisher:** ai thực sự gọi `Invoke/Publish`, điều kiện nào cho phép nó chạy?
2. **Xác định subscriber:** listener có đăng ký đúng event instance/kênh asset không? `OnEnable` của nó đã chạy chưa?
3. **Kiểm tra vòng đời:** listener có bị tắt, scene bị unload, object bị destroy hoặc pool tái sử dụng không?
4. **Đọc payload:** thông điệp có đúng ID, amount, vị trí và kiểu dữ liệu không? Có object reference thuộc scene cũ không?
5. **Kiểm tra xử lý trùng:** một listener đăng ký nhiều lần, nhiều publisher cùng phát, hay event bị gửi lại?
6. **Tách lỗi handler:** nếu một listener ném exception, ghi lại stack trace, kiểm tra listener còn lại có thực thi hay không.
7. **Đo hiệu năng:** với event phát thường xuyên, dùng Unity Profiler quan sát thời gian handler, phân bổ bộ nhớ và các truy vấn component/phức tạp trong callback.
8. **Kiểm tra build:** hành vi scene/physics/input có thể khác Editor; thử trên thiết bị đích, đặc biệt với code chạy nhiều lần mỗi frame.

Trong một lần điều tra, log ngắn có thể giúp:

~~~csharp
private void OnCoinCollected(CoinCollectedMessage message)
{
    Debug.Log(
        "CoinCollected amount=" + message.Amount +
        ", frame=" + Time.frameCount,
        this);
}
~~~

Nhưng **không dùng log liên tục mỗi frame** để thay phép đo: `Debug.Log` và format chuỗi có chi phí; hãy tắt log debug khi đo CPU, GC và FPS.

## 13. Bài thực hành: thiết kế màn chơi với cơ chế giao tiếp phù hợp

### Đề bài

Một nhóm phát triển game 2D bằng Unity có scene `Forest` với:

- `Player` gây **12 sát thương** mỗi lần đạn trúng.
- Hai prefab `Goblin` và `Crate` đều có thể nhận sát thương.
- `Goblin` bắt đầu với **40 HP**; `Crate` có **20 HP**.
- Khi Goblin mất máu, thanh HP của nó phải cập nhật.
- Khi nhặt đồng xu, hệ thống điểm tăng **5 điểm** và âm thanh nhặt xu được phát **một lần**.
- Một nút trong scene mở `ExitGate`; level designer muốn đổi đối tượng đích bằng Inspector.
- Khi qua scene `NextLevel`, tổng điểm cần được giữ; GameObject/UI của `Forest` được dỡ.
- Phải chịu được việc UI bị tắt/bật hoặc enemy được tái sử dụng bằng object pool mà không đăng ký listener trùng.

**Nhiệm vụ:**

1. Xác định chỗ nào dùng **gọi trực tiếp**, **interface**, **C# event**, **UnityEvent** và **scene message**; viết một đoạn giải thích lý do cho từng lựa chọn.
2. Tạo `IDamageable`, cho Goblin và Crate triển khai. Cho viên đạn gọi cùng một hợp đồng với `amount = 12` mà không cần biết class cụ thể.
3. Thêm `HealthChanged` lên Goblin và một `HealthView` có cơ chế đăng ký/hủy đăng ký đúng vòng đời.
4. Tạo `CoinCollectedMessage` và một hub **thuộc scene `Forest`**, để `ScoreSystem` và `CoinSound` nghe cùng thông điệp; đặt `Amount = 5`. Kiểm tra hệ thống điểm chỉ cộng một lần khi coin bị nhặt.
5. Dùng `UnityEvent` cho `ExitGateButton` để designer nối `ExitGate.Open` trong Inspector.
6. Khi chuyển qua `NextLevel`, chỉ giữ **giá trị score** trong session; xây lại các reference GameObject/UI của scene mới.
7. Bật/tắt UI 3 lần và nhặt thêm một coin; chứng minh không có callback trùng. Tắt/bật Goblin qua pool và nêu nơi reset HP.
8. Chạy trên thiết bị đích (nếu có), đo số callback và ảnh hưởng đến hiệu năng khi có nhiều coin/enemy.

**Sản phẩm cần nộp:** sơ đồ đơn giản của publisher và listener, đoạn mã C# chính, ảnh cấu hình UnityEvent và Inspector, kết quả Console/Play Mode, bảng lựa chọn cơ chế và cách unbind khi chuyển scene.

### Gợi ý tự đối chiếu

- `Projectile` nhắm **một mục tiêu** nên dùng `IDamageable`; không phát “RequestDamage” toàn cục rồi mong đúng một đối tượng xử lý.
- `HealthChanged` thông báo **trạng thái HP mới**, còn HP thực tế vẫn do Goblin sở hữu.
- `CoinCollectedMessage` chứa giá trị **5** và dữ liệu cần thiết, không cần giữ tham chiếu tới coin sắp bị hủy.
- `ScoreSystem` không thể phụ thuộc hoàn toàn vào event để giữ tổng điểm qua scene; phải có state/snapshot.
- UnityEvent mở cửa được cấu hình trong Inspector; không dựa vào thứ tự các callback để thực hiện logic có dependency.
- Listener có `OnEnable/OnDisable` hoặc `Bind/Unbind` đối xứng; không giữ handler của object thuộc `Forest` khi scene đã unload.
- Có kế hoạch tránh duplicate callback sau bật/tắt UI và pool.
- Không dùng `GetInstanceID` làm định danh bền cho save game/network.
- Khi một event không có listener, bài làm chỉ ra điều gì được phép bỏ lỡ và điều gì phải xử lý bằng lệnh có người nhận chắc chắn.

## 14. Ghi nhớ và quy tắc lựa chọn

- **Gọi trực tiếp** khi biết rõ đối tượng đích và cần yêu cầu nó thực hiện hành động.
- **Interface** khi nhiều component cùng có một khả năng và bên gọi không cần biết implementation cụ thể.
- **C# event** khi một publisher có nhiều observer theo một vòng đời rõ ràng.
- **UnityEvent** khi một liên kết callback cần được người làm nội dung cấu hình thuận tiện trong Inspector.
- **Scene-scoped message hub** khi nhiều hệ thống ngang hàng trong một màn cần phản ứng cùng sự kiện, có chủ sở hữu rõ.
- **ScriptableObject event channel / persistent service** khi các prefab hoặc scene cần liên kết qua asset/đời sống dài hơn, với quy tắc unsubscribe và khởi tạo.
- **`SendMessage`** dành cho phạm vi hẹp hoặc mã legacy cần gọi theo tên, không phải lựa chọn đầu tiên cho gameplay có kiểu dữ liệu rõ.
- **State + ID + rebinding** khi thông tin phải tồn tại qua scene hoặc phiên chạy; event không tự lưu lịch sử, không tự ghi save, không tự đồng bộ mạng.

**Giữ phạm vi và vòng đời giao tiếp càng rõ thì càng dễ thay đổi gameplay mà không tạo lỗi phụ thuộc ngầm.** Điều này đặc biệt hữu ích khi tổ chức các scene, prefab, C# components, vật lý, UI, âm thanh và tối ưu trên thiết bị thật.

## Tài liệu tham khảo chính thức

1. Unity, [GameObject fundamentals – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/working-with-gameobjects/gameobject-fundamentals/class-game-object): GameObject, component và các phương thức `SendMessage`/`BroadcastMessage`.
2. Unity, [Configure custom events in the Editor – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/managing-update-order/unity-events): UnityEvent, persistent listener và Inspector.
3. Unity, [UnityEvent<T0> – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/events/unityevent1): event với dữ liệu có kiểu.
4. Unity, [UnityEvent.Invoke – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/events/unityevent/invoke): cơ chế gọi các listener và lưu ý về thứ tự.
5. Unity, [UnityEvent.AddListener – Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/events/unityevent/addlistener): đăng ký listener tại runtime.
6. Unity, [GameObject.SendMessage – Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/GameObject.SendMessage.html): gọi phương thức theo tên trong phạm vi GameObject.
7. Unity, [SendMessageOptions – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/sendmessageoptions): yêu cầu hoặc không yêu cầu receiver.
8. Unity, [Control when your code updates – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/managing-update-order): phân biệt các event function của engine với event custom trong gameplay.
9. Unity, [ScriptableObject data assets – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/get-started/fundamental-unity-types/scriptable-object): asset chia sẻ độc lập với GameObject.
10. Unity, [MonoBehaviour execution order – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/managing-update-order/execution-order): thứ tự `Awake`, `OnEnable`, `Start` và vòng đời.
11. Microsoft, [C# events](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/keywords/event): cơ chế `event`, delegate và giới hạn phát event.
12. Microsoft, [C# interfaces](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/keywords/interface): định nghĩa hợp đồng giữa các kiểu C#.

> Các ví dụ dùng API Unity 6 và C# thông dụng. Khi áp dụng cho Editor khác hoặc dự án có package/plugin riêng, hãy kiểm tra lại khả năng biên dịch, luồng đăng ký sự kiện và hiệu năng trong bản build thực tế; phần Content QA chuyên sâu sẽ được thực hiện ở bước kiểm định riêng.
