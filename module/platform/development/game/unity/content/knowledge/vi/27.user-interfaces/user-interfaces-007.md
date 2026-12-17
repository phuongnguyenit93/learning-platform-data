# Kết nối dữ liệu gameplay với UI mà tránh phụ thuộc vòng

Trong một trò chơi Unity, thanh máu, số vàng, danh sách nhiệm vụ, thời gian đếm ngược và màn hình chiến thắng cần phản ánh **dữ liệu gameplay**. Cách nhanh nhất thường là cho script nhân vật gọi thẳng `Slider.value`, `TMP_Text.text` hoặc tìm một GameObject UI trong scene. Khi game chỉ có một scene, cách ấy có vẻ đơn giản. Nhưng sau khi thêm prefab, đổi màn, respawn hoặc dùng UI cho nhiều người chơi, code dễ xuất hiện **phụ thuộc vòng**: gameplay cần UI để cập nhật, trong khi UI lại cần gameplay để xử lý thao tác.

Bài học thuộc phần **Giao diện người dùng** của GAME_UNITY, tập trung vào cách tổ chức **luồng dữ liệu một chiều**, chọn giữa event và polling, đưa quyền sở hữu về đúng lớp, quản lý vòng đời `MonoBehaviour` và đo chi phí giao diện trên thiết bị đích. Các ví dụ dùng **uGUI** (`Slider`, `Button`) và **TextMeshPro**; nguyên tắc cũng áp dụng cho UI Toolkit, dù API binding của các phiên bản Unity có thể khác.

## 1. Phụ thuộc vòng là gì và vì sao cần tránh?

**Phụ thuộc** ở đây là quan hệ một module/class phải biết hoặc gọi API của module/class khác để làm việc.

Ví dụ không nên dùng:

```text
PlayerHealth ── biết HealthBar và gọi SetValue ──► HealthBar
     ▲                                               │
     └──── HealthBar đọc và sửa trực tiếp HP ─────────┘
```

Nếu `PlayerHealth` phải giữ tham chiếu tới `HealthBar`, còn `HealthBar` lại điều khiển `PlayerHealth`, hai thành phần phụ thuộc lẫn nhau. Kết quả thường gặp:

- Prefab nhân vật khó tái sử dụng vì nó đòi Canvas/UI trong scene cụ thể.
- Hủy hoặc thay UI trong lúc chuyển scene làm gameplay giữ tham chiếu `UnityEngine.Object` đã bị hủy.
- Một UI cho nhiều player khó nối đúng nhân vật, vì mọi thứ giả định chỉ có một thanh máu.
- Test logic sát thương phải dựng cả Unity UI dù bản thân phép tính HP không cần giao diện.
- Thay uGUI bằng UI Toolkit hoặc thiết kế giao diện mới kéo theo sửa code gameplay.

Đích đến **không nhất thiết là mọi thành phần đều không được biết nhau**. Một `HealthHudPresenter` biết một đối tượng cung cấp trạng thái sức khỏe là hợp lý. Điều cần tránh là **gameplay model hoặc luật chiến đấu phải phụ thuộc vào component giao diện**.

### 1.1. Hướng phụ thuộc và hướng dữ liệu không hoàn toàn giống nhau

Mô hình dễ bảo trì:

```text
               Gameplay command
Nút "Hồi máu" ─────────────────────────► Player/Gameplay Service
                                              │
                                              ▼
                                         HealthState
                                              │
                          Changed(current, max)
                                              ▼
                                      HealthHudPresenter
                                              │
                                              ▼
                                       Slider / TMP_Text
```

UI có thể **gửi yêu cầu** (`RequestHeal`, `EquipItem`, `SelectQuest`) tới controller/service, nhưng không tự quyết định kết quả cuối cùng. Game kiểm tra điều kiện, sửa state rồi phát **thông báo thay đổi**. Presenter đưa state thành giá trị hiển thị; dữ liệu từ `Slider` không được dùng ngược làm nguồn HP thật.

Trong hình, mũi tên biểu diễn **luồng xử lý lúc chạy**; code vẫn phải chọn nơi khai báo interface/event để tránh module gameplay phải import namespace hoặc assembly dành riêng cho UI.

## 2. Phân chia trách nhiệm thành bốn lớp

| Thành phần | Sở hữu việc gì? | Không nên làm |
| --- | --- | --- |
| **Gameplay model/state** | Dữ liệu và bất biến: HP, tiền, cooldown, trạng thái nhiệm vụ | Truy cập `TMP_Text`, `Canvas`, `Button`, `VisualElement` |
| **Controller/service** | Thực thi hành động hợp lệ, nhận input/command, cập nhật state | Chỉnh nhiều widget UI ở các scene khác nhau |
| **Presenter/binder** | Lấy snapshot, đăng ký thông báo, định dạng dữ liệu thành giao diện | Tự trừ HP hoặc quyết định quy tắc gameplay |
| **View** | Hiện text, thanh tiến độ, icon, tương tác người dùng | Tự lưu tiến trình hoặc sửa model không qua controller |

Một `MonoBehaviour` có thể đóng vai trò controller hoặc presenter; không cần tạo một framework MVC/MVVM lớn cho mọi nút. Với màn hình nhỏ, `HealthHudPresenter` vừa nối dữ liệu vừa chỉnh vài widget là đủ. Với dự án lớn, tách `HealthViewModel`/presenter khỏi view giúp thay UI framework và kiểm thử dễ hơn.

**Nguồn chân lý** (*source of truth*) cần rõ: `CurrentHealth` sống trong gameplay state, chứ không phải `healthSlider.value`; số tiền nằm trong state người chơi, chứ không phải chuỗi trên HUD. View có thể hiển thị chậm một frame hoặc dùng animation nội suy nhưng không được tự biến thành dữ liệu lưu game.

### 2.1. Ba hình thức cập nhật giao diện

| Cách nối | Phù hợp khi | Rủi ro/cách phòng tránh |
| --- | --- | --- |
| **Polling trong Update** | Giá trị thay đổi liên tục, tham chiếu đã cache, phép đọc rẻ | Đọc và format mỗi frame dù không thay đổi; nên kiểm tra khác biệt trước khi cập nhật |
| **Event/observer** | HP, tiền, nhiệm vụ thay đổi theo hành động rời rạc | Quên unsubscribe, gọi handler lặp, không dựng lại UI khi subscribe muộn |
| **Snapshot + event** | Phần lớn HUD và panel cần hiện đúng ngay khi mở | Gắn listener và lấy snapshot theo quy trình nhất quán, tránh bỏ sót giá trị đầu |

**Snapshot + event** thường là điểm bắt đầu tốt: khi HUD mở, render **giá trị hiện tại**; về sau chỉ render khi giá trị thật sự thay đổi. Nếu event đến trước khi view đăng ký, snapshot sẽ giúp đồng bộ ban đầu.

Với dữ liệu đến từ thread nền hoặc tác vụ async, **không cập nhật Unity UI trực tiếp từ thread đó**. Đưa kết quả về Unity main thread rồi phát hoặc xử lý thông báo ở ngữ cảnh phù hợp.

## 3. Ví dụ hoàn chỉnh: HealthState → MonoBehaviour → HUD

Ví dụ gồm ba script, mỗi script một trách nhiệm. Giả sử game có một `Player` với máu tối đa cấu hình trong Inspector và một HUD cần hiện `75/100` cùng thanh máu. Bản triển khai **không dùng singleton hoặc event static**; HUD có thể được gắn lại với Player mới sau khi respawn.

### 3.1. Model C# thuần túy: HealthState.cs

```csharp
using System;

public sealed class HealthState
{
    public int MaxHealth { get; }
    public int CurrentHealth { get; private set; }

    // Giá trị mới được truyền cho subscriber, không truyền UI component.
    public event Action<int, int> Changed;

    public HealthState(int maxHealth)
    {
        if (maxHealth < 1)
            throw new ArgumentOutOfRangeException(nameof(maxHealth));

        MaxHealth = maxHealth;
        CurrentHealth = maxHealth;
    }

    public void Damage(int amount)
    {
        if (amount <= 0) return;
        SetCurrent(Math.Max(0, CurrentHealth - amount));
    }

    public void Heal(int amount)
    {
        if (amount <= 0) return;

        // long tránh overflow nếu một nguồn bất ngờ đưa int rất lớn.
        long sum = (long)CurrentHealth + amount;
        SetCurrent((int)Math.Min(MaxHealth, sum));
    }

    private void SetCurrent(int value)
    {
        if (value == CurrentHealth) return;

        CurrentHealth = value;
        Changed?.Invoke(CurrentHealth, MaxHealth);
    }
}
```

`HealthState` không tham chiếu `UnityEngine` hay `TMPro`. Code gameplay/test C# có thể gọi `Damage` và `Heal` độc lập. `Changed` chỉ phát khi HP thực sự thay đổi, tránh bắt HUD làm việc lại vì những lệnh không hợp lệ hoặc không làm thay đổi giá trị.

Ví dụ sau `new HealthState(100)`, gọi `Damage(25)` tạo `CurrentHealth = 75`; gọi `Heal(10)` đưa HP lên 85. **Constructor không phát event**, vì nơi đăng ký sau khi tạo đối tượng cần lấy snapshot hiện tại để hiển thị đúng.

### 3.2. Đối tượng gameplay: PlayerHealthOwner.cs

```csharp
using System;
using UnityEngine;

public sealed class PlayerHealthOwner : MonoBehaviour
{
    [SerializeField, Min(1)] private int startingMaxHealth = 100;

    public HealthState State { get; private set; }

    // Báo khi source được tạo. HUD có thể đăng ký trước hoặc sau Awake.
    public event Action<HealthState> StateReady;

    private void Awake()
    {
        State = new HealthState(Mathf.Max(1, startingMaxHealth));
        StateReady?.Invoke(State);
    }

    public void ReceiveDamage(int amount)
    {
        State?.Damage(amount);
    }

    public void RequestHeal(int amount)
    {
        // Game thật có thể kiểm tra bình máu, cooldown, inventory...
        State?.Heal(amount);
    }
}
```

Owner là **adapter MonoBehaviour** giữa GameObject trong scene và model C#. Hệ thống combat gọi `ReceiveDamage` khi xác nhận va chạm/sát thương, không cần biết HUD có tồn tại hay không. Phương thức `RequestHeal` nhận ý định từ UI hoặc gameplay; ở game thật, nơi này phải áp điều kiện hồi máu (còn vật phẩm, chưa chết, v.v.) trước khi sửa state.

`State?.Damage` và `State?.Heal` dùng toán tử `?.` với **class C# thuần túy**, không phải `UnityEngine.Object`, nên không có vấn đề Unity *fake null* đặc thù của component đã `Destroy`.

### 3.3. Presenter của UI: HealthHudPresenter.cs

```csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthHudPresenter : MonoBehaviour
{
    [SerializeField] private PlayerHealthOwner owner;
    [SerializeField] private Slider healthSlider;
    [SerializeField] private TMP_Text healthText;

    private HealthState boundState;

    private void OnEnable()
    {
        Connect();
    }

    private void OnDisable()
    {
        Disconnect();
    }

    // Dùng khi player respawn hoặc HUD chuyển sang nhân vật khác.
    public void SetOwner(PlayerHealthOwner next)
    {
        if (ReferenceEquals(owner, next)) return;

        if (isActiveAndEnabled)
            Disconnect();

        owner = next;

        if (isActiveAndEnabled)
            Connect();
    }

    private void Connect()
    {
        if (owner == null)
        {
            Bind(null);
            return;
        }

        // Subscribe trước, sau đó lấy snapshot.
        // Nếu Owner.Awake chưa chạy, StateReady sẽ báo khi sẵn sàng.
        owner.StateReady += OnStateReady;
        Bind(owner.State);
    }

    private void Disconnect()
    {
        // Có thể gỡ C# event trên managed wrapper ngay cả khi native
        // Unity object đã bị hủy; không gọi Unity API ở đây.
        if (!ReferenceEquals(owner, null))
            owner.StateReady -= OnStateReady;

        Bind(null);
    }

    private void OnStateReady(HealthState state)
    {
        Bind(state);
    }

    private void Bind(HealthState next)
    {
        if (!ReferenceEquals(boundState, next))
        {
            if (boundState != null)
                boundState.Changed -= OnHealthChanged;

            boundState = next;

            if (boundState != null)
                boundState.Changed += OnHealthChanged;
        }

        Render();
    }

    private void OnHealthChanged(int current, int maximum)
    {
        Render();
    }

    private void Render()
    {
        if (healthSlider == null || healthText == null)
            return;

        // Đây là thanh chỉ đọc; input không chỉnh HP qua Slider.
        healthSlider.interactable = false;
        healthSlider.minValue = 0f;
        healthSlider.maxValue =
            boundState != null ? boundState.MaxHealth : 1f;

        healthSlider.SetValueWithoutNotify(
            boundState != null ? boundState.CurrentHealth : 0f);

        healthText.text = boundState != null
            ? $"{boundState.CurrentHealth}/{boundState.MaxHealth}"
            : "—/—";
    }
}
```

**Những điểm kiến trúc cần chú ý:**

1. **Không có đường gọi gameplay → UI:** `HealthState` phát dữ liệu `int`, `PlayerHealthOwner` không cần `HealthHudPresenter`. Quan hệ phụ thuộc code đi theo chiều từ UI tới hợp đồng dữ liệu/gameplay.
2. **Không phụ thuộc thứ tự `Awake` giữa GameObject:** presenter subscribe `StateReady` rồi đọc snapshot `State`; dù owner khởi tạo trước hay sau, HUD vẫn có thể nhận trạng thái ban đầu. Trong môi trường một main thread Unity, thao tác subscribe và đọc snapshot này không bị một callback từ thread khác chen vào; nếu có đa luồng, cần cơ chế đồng bộ riêng.
3. **Đăng ký/hủy đăng ký đối xứng:** `OnEnable` kết nối, `OnDisable` ngắt; tránh giữ presenter đã bị hủy qua event của model.
4. **Có khả năng rebind:** `SetOwner` ngắt nguồn cũ và nối nguồn mới. Khi respawn, scene coordinator gọi `hud.SetOwner(newPlayer)`, thay vì mỗi Player phải đi tìm và chỉnh HUD.
5. **Không tạo vòng lặp phản hồi:** `Slider.SetValueWithoutNotify` cập nhật hiển thị mà không bắn sự kiện `onValueChanged`; thanh sức khỏe là read-only. Với slider âm lượng có tương tác thật, cần phân biệt thay đổi từ dữ liệu và từ người dùng.
6. **Hiển thị trạng thái thiếu nguồn:** `"—/—"` giúp UI không im lặng giữ số HP cũ sau khi ngắt liên kết.

Trong bản này, `OnHealthChanged` không dùng trực tiếp hai tham số vì presenter đọc snapshot đã cập nhật từ model. Khi làm UI lớn, bạn có thể dùng payload của event để giảm số lần truy cập property, nhưng cần thống nhất **event được phát sau khi state đã được cập nhật** như ví dụ.

### 3.4. Cách lắp trong Editor

1. Trong scene, tạo GameObject `Player`, gắn `PlayerHealthOwner`, đặt `Starting Max Health = 100`.
2. Tạo Canvas, thêm `Slider` tên `HealthSlider` và TextMeshPro UI tên `HealthLabel`. Đảm bảo package/tài nguyên TextMeshPro đã được cài và import theo phiên bản project.
3. Gắn `HealthHudPresenter` lên một GameObject thuộc UI; kéo `Player`, `HealthSlider`, `HealthLabel` vào các field Inspector.
4. Khi Play, HUD hiển thị **100/100**. Một cơ chế gameplay gọi `PlayerHealthOwner.ReceiveDamage(25)` sẽ dẫn tới **75/100** mà không cần lệnh cập nhật UI trong hệ thống sát thương.
5. Nếu player bị hủy và tạo lại, coordinator tạo player mới rồi gọi `SetOwner(newPlayerOwner)`; nếu chưa có player, có thể gọi `SetOwner(null)` để HUD hiển thị trạng thái chưa liên kết.
6. Kiểm tra `OnDisable` của presenter thực sự ngắt event trước khi unload scene hoặc thay Canvas.

Nếu dùng UI text thường của uGUI thay TextMeshPro, đổi field và import phù hợp; **không cần sửa model**. Tương tự, các thuộc tính UI có thể chuyển sang UI Toolkit mà không thay đổi quy tắc cập nhật `HealthState`.

## 4. UI gửi lệnh về gameplay, không tự sửa dữ liệu

Trong một màn hình inventory có nút **Dùng bình máu**, thao tác đúng là người chơi phát **ý định dùng vật phẩm**, gameplay kiểm tra điều kiện rồi thay đổi HP. Đừng để `Button` tự sửa `Slider.value += 25` và coi đó là hồi máu thật.

Ví dụ một adapter UI đơn giản:

```csharp
using UnityEngine;

public sealed class HealPotionButton : MonoBehaviour
{
    [SerializeField] private PlayerHealthOwner owner;
    [SerializeField, Min(1)] private int amount = 25;

    // Gán vào Button.onClick trong Inspector.
    public void OnClickUsePotion()
    {
        if (owner == null)
            return;

        owner.RequestHeal(amount);
    }
}
```

Đây là ví dụ UI → controller, **không phải UI → state field**. Trong sản phẩm, `RequestHeal` còn cần xét inventory và server authority (nếu multiplayer online), có thể trả kết quả thành công/thất bại để UI hiển thị phản hồi. Khi có nhiều màn hình, có thể khai báo interface nghiệp vụ như `IUsePotionCommand` và inject implementation từ scene bootstrap để UI không cần phụ thuộc vào lớp `PlayerHealthOwner` cụ thể.

**Không chuyển phụ thuộc vòng thành một service locator toàn cục mới** chỉ để gọi lệnh. Một tham chiếu được gán từ Inspector, interface truyền qua `Initialize` hoặc composition root rõ phạm vi thường dễ kiểm soát hơn gọi `GameManager.Instance.Hud` từ nhiều prefab.

### 4.1. Nút tương tác hai chiều cần tránh phản hồi lặp

Với **slider âm lượng**, người dùng thật sự được phép chỉnh giá trị. Khi dữ liệu settings thay đổi từ nguồn khác (ví dụ nạp cấu hình), UI cũng phải cập nhật:

```text
Player kéo Slider ─► SettingsController.SetVolume(value)
                          │
                          ▼
                       SettingsState
                          │ Changed
                          ▼
                    VolumePresenter
                          │
                          └─ Slider.SetValueWithoutNotify(value)
```

Nếu presenter viết `slider.value = value` và `Slider.onValueChanged` lại gọi `SetVolume`, có thể tạo một chuỗi callback lặp hoặc nhiều công việc không cần thiết. `SetValueWithoutNotify` trên uGUI Slider giúp phân biệt **cập nhật hiển thị bằng code** với **thao tác người dùng**; model vẫn nên bỏ qua giá trị giống hệt cũ để tránh phát event thừa.

Một UI Toolkit control tương tự có thể cung cấp phương thức **`SetValueWithoutNotify`** hoặc data binding theo phiên bản; kiểm tra API control cụ thể. Không giả định mọi property hoặc callback của hai framework hoàn toàn giống nhau.

## 5. Phụ thuộc theo scene, prefab và nhiều người chơi

### 5.1. Không lưu reference UI trong prefab gameplay dùng lại nhiều scene

Một prefab `Enemy` có thể xuất hiện ở 20 scene; nếu `EnemyHealth` chứa:

```csharp
[SerializeField] private Slider sceneHealthSlider;
```

thì prefab phải biết một widget thuộc scene cụ thể, gây khó khăn cho việc tái sử dụng và có thể không tạo được reference hợp lệ từ prefab asset tới scene object. Thay bằng **event, dữ liệu trạng thái hoặc nguồn read-only**, rồi để UI của scene hiện tại quyết định render.

Với health bar **trên đầu mỗi enemy**, có thể đặt UI và component presenter **trong cùng prefab**, nơi cùng một prefab instance sở hữu visual và state. Khi đó quan hệ phụ thuộc không cần global và vòng đời có thể đi cùng nhau. Dù vậy, nguồn HP vẫn phải nằm ở gameplay state, không phải giá trị trên thanh.

### 5.2. Scene load/unload và DontDestroyOnLoad

Nếu một HUD được giữ qua scene bằng `DontDestroyOnLoad` nhưng player cũ bị unload, HUD phải **unbind nguồn cũ và bind nguồn mới**. Một manager sống xuyên scene không tự giữ các GameObject mà nó trỏ tới. Nếu giữ `Transform` hay `MonoBehaviour` đã `Destroy`, biến C# có thể còn wrapper nhưng không còn native object hợp lệ.

Tương tự, một event static hoặc event bus tồn tại toàn phiên có thể giữ delegate trỏ về HUD đã unload nếu thiếu unsubscribe. Mẫu `OnEnable`/`OnDisable` thường phù hợp khi UI chỉ lắng nghe trong thời gian đang hiện; khi cần theo dõi cả lúc ẩn, phải chọn lifetime khác và dọn ở điểm chủ sở hữu bị hủy.

**Đừng tự động đăng ký vào một singleton trong mỗi `Awake` rồi trông chờ GC dọn listener.** Event C# mạnh có thể giữ managed object sống ngoài dự kiến. Cần xác định chính xác nguồn và chủ sở hữu của mỗi subscription.

### 5.3. Hai người chơi không dùng chung nguồn HUD sai phạm vi

Game local co-op có `PlayerA` và `PlayerB`. Mỗi người cần một `HealthState` riêng, mỗi HUD gắn đúng owner:

```text
Player A / HealthState A ──► HUD A
Player B / HealthState B ──► HUD B
```

Một `static PlayerHealthOwner.Instance` thường không diễn đạt đúng bài toán này. Scene coordinator hoặc hệ thống tạo người chơi cần tạo HUD tương ứng, inject tham chiếu và hủy liên kết khi player rời phiên. Với UI tạm chuyển đối tượng quan sát, hãy gọi `SetOwner` để tháo event của nguồn trước, rồi bind nguồn mới.

### 5.4. UI Toolkit và uGUI khác cách lấy widget, không khác nguồn dữ liệu

Trong **uGUI**, view thường là `MonoBehaviour` giữ `Slider`, `TMP_Text` qua Inspector. Trong **UI Toolkit**, code truy vấn thành phần từ `UIDocument.rootVisualElement` theo tên hoặc USS class rồi cập nhật `Label`, `ProgressBar`. UI Toolkit có hệ thống binding theo phiên bản và ngữ cảnh editor/runtime; phải xác nhận tính năng tương thích trước khi dựa vào tự động binding.

Dù framework nào, luồng vẫn nên là:

```text
Gameplay State ──snapshot/Changed──► Presenter/View Binding ──► UI
User Interaction ──command─────────► Gameplay Controller ──► State
```

Tránh để model tự tìm `UIDocument` hoặc `Canvas` bằng `FindObjectOfType` mỗi khi HP thay đổi.

## 6. Thiết kế sự kiện để tránh lỗi vòng đời và trạng thái cũ

### 6.1. Các quy tắc cho event

- **Gắn nguồn trước khi nhận sự kiện; đọc snapshot khi gắn.** Nếu chỉ chờ event, thanh máu sẽ còn giá trị mặc định tới lần nhận sát thương đầu.
- **Một subscription có một điểm tháo tương ứng.** Nếu `OnEnable` thêm `Changed += Handler`, `OnDisable` phải tháo `Changed -= Handler` khỏi **cùng instance state**.
- **Không dùng lambda mới để unsubscribe lambda cũ.** Nên dùng phương thức handler có tên hoặc giữ reference delegate.
- **Không để event phát trước khi bất biến của model hợp lệ.** Cập nhật state xong rồi mới `Changed?.Invoke`.
- **Không phát event mỗi frame nếu không có thay đổi.** Với vài chục/thậm chí hàng trăm thanh máu, đó là công việc và allocation không cần thiết.
- **Nếu UI nhận thông tin từ worker thread**, chuyển về main thread trước khi sửa `GameObject` hoặc widget UI; tránh gọi thẳng `Render` từ callback nền.
- **Không thay nhiều state lẫn nhau ngay trong callback UI** nếu cần tính nhất quán. Với giao dịch lớn (mua đồ, đổi trang bị), controller cập nhật model và phát snapshot cuối theo một chính sách sự kiện rõ ràng.

### 6.2. Event và polling có thể phối hợp

Không phải mọi giá trị đều cần event riêng. Ví dụ:

| Dữ liệu | Nguồn | Cách cập nhật UI nên cân nhắc |
| --- | --- | --- |
| Máu, tiền, vật phẩm mới | Event gameplay rời rạc | Snapshot lúc bind + Changed |
| Thời gian trận đấu đếm lùi | Match clock | Poll từ nguồn clock theo nhịp cố định hoặc event mỗi mốc giây |
| Thanh hồi chiêu mượt | Cooldown state có `startTime`/`duration` | Presenter nội suy theo thời gian mỗi frame khi đang hiển thị |
| Danh sách nhiệm vụ | Quest model | Sự kiện collection thay đổi; cập nhật mục bị ảnh hưởng hoặc rebuild có kiểm soát |
| Vị trí icon mục tiêu trên HUD | World Transform/camera | `LateUpdate` khi cần đồng bộ camera, sử dụng reference đã cache |
| Thông báo không thành công | Command result | Presenter hiện thông điệp từ kết quả, không tự giả định state đã đổi |

Đối với thanh hồi chiêu, gameplay quyết định **thời điểm bắt đầu và thời lượng**, còn UI có thể nội suy hình ảnh ở 60 FPS từ cùng hai giá trị. Như vậy không phải gửi 60 sự kiện mỗi giây chỉ để thanh chạy mượt.

## 7. Hiệu năng và tính đúng của UI

Một UI nhỏ có thể gây chi phí nếu liên tục cập nhật text, rebuild layout hoặc tạo đối tượng mới mỗi frame. Những việc cần chú ý trong Unity:

1. **Không format chuỗi trong mọi `Update` nếu số liệu không đổi.** `healthText.text = ...` chỉ khi HP thay đổi là đủ; đo `GC Alloc` nếu HUD cập nhật thường xuyên.
2. **Tránh rebuild layout ngoài ý muốn.** Thay đổi nhiều `LayoutGroup`, `ContentSizeFitter` và phần tử động có thể khiến Canvas phải tính lại. Cân nhắc tách Canvas động khỏi vùng UI ít thay đổi tùy kết quả Profiler.
3. **Dùng pool khi UI list biến động mạnh.** Danh sách item/notification tạo và hủy liên tục có thể gây cấp phát và spike; pool có thể giúp nhưng phải reset subscription và visual state khi tái sử dụng.
4. **Không lặp `Find`/`GetComponent` trong mỗi lần render.** Cache widget trong presenter. Với binding động, làm thao tác tìm lúc bind rồi tháo khi unbind.
5. **Tránh feedback loop.** Nếu một widget có `onValueChanged`, cập nhật bằng code nên đi qua `SetValueWithoutNotify` khi phù hợp.
6. **Tách logic khỏi animation UI.** Hiệu ứng giảm máu mượt có thể tween từ số cũ sang số mới, nhưng HP thật vẫn do model sở hữu; hủy animation khi nguồn đổi.
7. **Đo trên thiết bị đích.** Xem CPU UI, Canvas rebuild, GC Alloc, GPU overdraw, frame time và input responsiveness bằng Profiler/Frame Debugger tương ứng.

**Tối ưu có mục tiêu:** Một event cập nhật 3 widget khi máu giảm thường đơn giản và đủ nhanh. Không cần triển khai thư viện reactive phức tạp trước khi dự án có nhu cầu rõ hoặc dữ liệu profiling.

## 8. Lỗi thường gặp khi nối gameplay và UI

| Hiện tượng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Thanh HP đứng ở 0 tới lần nhận damage | Presenter subscribe nhưng không đọc trạng thái ban đầu | Gọi `Render` từ snapshot ngay khi bind |
| Hồi máu bấm một lần nhưng tăng hai lần | `Button.onClick` đăng ký trùng hoặc UI tự sửa state và gọi controller | Một handler sở hữu command, kiểm tra listener |
| Quay menu rồi vào game, HUD cập nhật từ player cũ | HUD sống qua scene nhưng không rebind | Gọi `SetOwner(newPlayer)`, ngắt event của nguồn cũ |
| Unload scene báo `MissingReferenceException` | UI hoặc model giữ `MonoBehaviour` đã bị Destroy | Tách managed state, kiểm tra Unity null và cleanup theo lifecycle |
| UI không nhận sự kiện khi respawn | Presenter subscribe `HealthState` cũ | Unbind và bind state của player mới |
| Mỗi lần mở panel, text thay đổi nhiều lần | `OnEnable` subscribe nhưng không unsubscribe `OnDisable` | Gỡ đúng delegate của cùng model |
| Thanh slider thay đổi gây phản hồi lặp | Cập nhật `slider.value` kích `onValueChanged` | `SetValueWithoutNotify`, guard giá trị không đổi |
| Prefab Enemy phụ thuộc UI của scene | Script gameplay giữ reference Canvas ngoài phạm vi prefab | Cho UI binder thuộc scene/prefab phù hợp, state không import UI |
| Hai player hiển thị chung HP | Dùng một singleton state cho cả hai | Player-specific state và HUD binding theo owner |
| UI được cập nhật từ `Task.Run` | Callback nền truy cập Unity API | Chuyển kết quả về main thread trước khi render |
| Tụt FPS khi 200 enemy mất máu | Mỗi event rebuild cả HUD/list hoặc tạo string/canvas liên tục | Profile, chỉ cập nhật phần thay đổi, giới hạn UI active và pooling |

## 9. Bài thực hành: HUD, bình máu và respawn không phụ thuộc vòng

### 9.1. Tình huống và dữ kiện

Trong scene `Forest`, nhân vật có **120 HP tối đa**. Sau khi bị hai đòn sát thương lần lượt **35** và **20 HP**, người chơi dùng một bình hồi **25 HP**. HUD có `Slider` và nhãn dạng `current/max`. Khi player chết, GameObject bị hủy; sau đó scene coordinator tạo một player mới với **120/120 HP** và phải gắn lại HUD. Game dự kiến có thêm chế độ hai người chơi trong bản mở rộng.

**Yêu cầu:**

1. Vẽ sơ đồ thành phần để gameplay không tham chiếu `Slider` hoặc `TMP_Text`. Xác định nơi chứa HP thật, nơi tiếp nhận lệnh bình máu và nơi cập nhật widget.
2. Tính lần lượt HP sau hai đòn đánh và sau khi hồi, giả sử bình máu được phép sử dụng và không vượt max.
3. Mô tả những bước phải thực hiện khi HUD được bật **sau khi** nhân vật đã nhận sát thương; vì sao chỉ subscribe event không đủ?
4. Khi player cũ bị Destroy và respawn, cần làm gì với `Changed` của `HealthState` cũ, owner mới và giao diện?
5. Một nút chỉnh độ nhạy thuộc menu settings có thể tạo vòng phản hồi như thế nào? Đề xuất API cập nhật UI tương ứng.
6. Nếu mở rộng hai người chơi, nêu cách bảo đảm HUD A không hiển thị HP B và cách thử nghiệm trên prefab/scene.

### 9.2. Gợi ý tự đối chiếu

**Câu 1.** `HealthState` giữ `CurrentHealth`, `MaxHealth`; hệ thống combat gửi damage vào `PlayerHealthOwner` hoặc gameplay service; `HealPotionButton` gửi ý định `RequestHeal` tới controller để kiểm tra điều kiện; `HealthHudPresenter` subscribe `Changed` và chỉnh `Slider/TMP_Text`. Model không biết UI và UI không tự trừ/cộng HP.

**Câu 2.** Bắt đầu 120, sau đòn 35 còn **85**, sau đòn 20 còn **65**, hồi 25 thành **90/120**. Không ghi trực tiếp 90 lên Slider để thay HP trong model.

**Câu 3.** Khi HUD active, nó kết nối owner, đăng ký `StateReady` nếu source chưa khởi tạo, đăng ký `Changed` của `HealthState` và **render snapshot `CurrentHealth` hiện có**. Nếu chỉ đăng ký mà không đọc snapshot, HUD sẽ phải chờ một event HP mới.

**Câu 4.** Coordinator gọi `hud.SetOwner(null)` khi mất nguồn và `hud.SetOwner(newOwner)` sau khi spawn; presenter tháo listener từ model cũ, nối model mới rồi render HP mới. Không giả định vì biến C# vẫn tham chiếu `MonoBehaviour` thì GameObject đã hủy còn hợp lệ.

**Câu 5.** Presenter cập nhật `slider.value`, kích `onValueChanged`, callback lại ghi settings, phát `Changed` và lặp cập nhật. Dùng `Slider.SetValueWithoutNotify` cho thay đổi phát sinh từ model; chỉ callback người dùng gửi command tới settings controller. Model tránh phát sự kiện nếu giá trị không đổi.

**Câu 6.** Tạo hai `HealthState` độc lập cho Player A/B; gắn mỗi HUD vào đúng `PlayerHealthOwner` bằng scene coordinator, không dùng singleton HP toàn cục. Test damage riêng A rồi B, respawn một người và xác nhận HUD còn lại không đổi; tắt/bật từng HUD để kiểm tra không có listener trùng.

### 9.3. Tiêu chí hoàn thành

- Phân biệt **gameplay state**, **controller/command**, **presenter/binder** và **view**.
- Kết nối UI bằng **snapshot + event** khi phù hợp, không tạo dependency gameplay → widget UI.
- Đăng ký và tháo event đúng vòng đời, có khả năng rebind sau respawn/scene unload.
- UI gửi ý định về gameplay; chỉ gameplay thay đổi dữ liệu nguồn và phát thông báo.
- Tránh feedback loop khi đồng bộ Slider/Toggle/InputField và xử lý trường hợp nhiều player.
- Kiểm thử đúng trạng thái sau chuyển cảnh, tái sử dụng prefab, hủy GameObject và đo chi phí cập nhật UI trên thiết bị đích.

**Kết quả cần đạt:** người học thiết kế được luồng dữ liệu gameplay → presenter → UI và luồng lệnh UI → gameplay controller theo phạm vi rõ ràng, tạo HUD không phụ thuộc vòng với logic chiến đấu, quản lý subscription/lifetime của MonoBehaviour và kiểm chứng giao diện đúng khi dữ liệu thay đổi, scene unload, player respawn hoặc có nhiều đối tượng cùng loại.
