# Đánh giá singleton, service locator và các rủi ro về trạng thái toàn cục

Trong một dự án **Unity**, nhiều script `MonoBehaviour` ở các scene và prefab khác nhau có thể cần dùng chung âm thanh, dữ liệu phiên chơi, cấu hình, lưu tiến trình hoặc hệ thống mạng. Khi lập trình bằng C#, một giải pháp thường gặp là tạo biến `static` như `GameManager.Instance` để truy cập từ bất kỳ script nào. Giải pháp khác là **service locator**, nơi code yêu cầu dịch vụ qua một registry dùng chung, ví dụ `Services.Get<IAudioService>()`.

Các mẫu này có thể làm prototype nhanh nhưng cũng tạo ra **trạng thái toàn cục** và phụ thuộc ẩn. Khi game tăng số scene, GameObject, prefab và người phát triển, lỗi xuất hiện ở thời điểm khởi tạo, chuyển scene, reset Play Mode, test độc lập hoặc hủy tài nguyên có thể trở nên khó truy vết. Bài học này giúp người học **đánh giá điều kiện sử dụng** singleton và service locator, nhận diện chi phí thiết kế, rồi chọn cách tổ chức dependency phù hợp với vòng đời và hiệu năng trên thiết bị đích.

## 1. Bắt đầu từ hai câu hỏi: ai sở hữu và ai được quyền thay đổi?

Trong kiến trúc mã, **dependency** là thành phần mà một đối tượng cần để hoạt động. Ví dụ `EnemyHealth` có thể cần một dịch vụ phát âm thanh khi bị đánh, còn `GameSession` cần nơi lưu tiến trình. Có nhiều cách truyền những dependency ấy vào code:

- **Truy cập toàn cục:** `AudioDirector.Instance.PlayHit()`; nơi gọi tự tìm đối tượng được mặc định là đã tồn tại.
- **Service locator:** `Services.Get<IAudioFeedback>().PlayHit()`; nơi gọi tự truy vấn kho đăng ký dùng chung.
- **Tham chiếu trực tiếp:** một field `[SerializeField] private AudioFeedback audio;` được gán trong Inspector.
- **Dependency injection (DI):** một đối tượng bên ngoài tạo và truyền dịch vụ vào constructor hoặc phương thức `Initialize` của nơi dùng.

Trong game Unity, cần hỏi thêm **dependency tồn tại trong phạm vi nào**:

| Phạm vi sở hữu | Ví dụ | Vòng đời và quản lý phù hợp |
| --- | --- | --- |
| Một GameObject/prefab | Sức khỏe của từng kẻ địch, animator, vũ khí đang cầm | Component hoặc model riêng của prefab instance |
| Một scene | Điều phối combat, HUD, camera của màn chơi | Scene root/installer, liên kết Inspector, khởi tạo và dọn khi unload |
| Một phiên ứng dụng | Session của người chơi, bộ điều phối chuyển scene | Session root có quyền sở hữu rõ, có thể dùng `DontDestroyOnLoad` khi cần |
| Nội dung dùng chung | Định nghĩa vũ khí, chỉ số cân bằng | Asset `ScriptableObject` được nhiều prefab đọc; tránh ghi state phiên chơi vào asset |
| Dữ liệu bền vững | Checkpoint, tiền, thành tích, thiết lập người chơi | DTO và hệ thống lưu/khôi phục; không dựa vào `static` để lưu qua lần mở app |
| Dịch vụ nền tảng | Âm thanh, analytics, networking | Adapter/service do bootstrap tạo; phạm vi tồn tại theo yêu cầu sản phẩm |

**Một dependency được dùng ở nhiều nơi không tự động phải là singleton toàn cục.** Nếu chỉ hai GameObject trong cùng scene cần dịch vụ, một tham chiếu được gán từ Inspector có thể đơn giản hơn. Nếu yêu cầu truy cập xuyên scene, hãy xác định ai tạo, ai hủy và ai thay thế dịch vụ khi cấu hình hoặc phiên chơi thay đổi.

## 2. Singleton là gì trong C# và Unity?

**Singleton** là mẫu thiết kế giới hạn **một instance được quản lý trong một phạm vi đã xác định**, kèm điểm truy cập chung. Trong C# thuần túy, có thể tạo singleton bằng `static` field/property và constructor riêng. Trong Unity, nhiều nhóm dùng một `MonoBehaviour` gắn trên GameObject, giữ tham chiếu `static Instance` và có thể gọi `DontDestroyOnLoad`.

Đây là hai trường hợp **khác nhau về vòng đời**. Một class C# thông thường được GC quản lý; `MonoBehaviour` thuộc hệ thống `UnityEngine.Object`, phải do Unity tạo trên GameObject và có native lifetime riêng. Không tạo `new AudioDirector()` để thêm component vào scene.

### 2.1. Ví dụ singleton MonoBehaviour có kiểm soát bản sao

Giả sử game muốn một nguồn âm thanh UI/combat đơn giản tiếp tục tồn tại khi chuyển scene. Tạo `AudioDirector.cs`:

```csharp
using UnityEngine;

public sealed class AudioDirector : MonoBehaviour
{
    public static AudioDirector Instance { get; private set; }

    [SerializeField] private AudioSource audioSource;
    [SerializeField] private AudioClip hitClip;

    // Reset tham chiếu static khi bắt đầu phiên chạy.
    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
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

    public void PlayHit()
    {
        if (audioSource == null || hitClip == null)
        {
            Debug.LogWarning("AudioDirector chưa được cấu hình.", this);
            return;
        }

        audioSource.PlayOneShot(hitClip);
    }

    private void OnDestroy()
    {
        if (Instance == this)
        {
            Instance = null;
        }
    }
}
```

Đặt script lên **root GameObject** `AudioDirector` trong scene khởi động, thêm `AudioSource` và gán `hitClip` bằng Inspector. Với một ứng dụng đơn giản, nơi gọi có thể viết:

```csharp
if (AudioDirector.Instance != null)
{
    AudioDirector.Instance.PlayHit();
}
```

Trong mẫu này:

1. `Instance` là **tham chiếu static**: mọi code đọc cùng điểm truy cập, nhưng chỉ instance mà `Awake` chọn mới được giữ.
2. `DontDestroyOnLoad(gameObject)` giữ GameObject khi thay scene trong cùng phiên; nó **không lưu trạng thái ra đĩa** và áp dụng phù hợp nhất cho root GameObject hoặc một component trên root theo yêu cầu API.
3. Khi có bản sao từ scene mới, nhánh `Destroy(gameObject)` yêu cầu hủy bản sao. Nếu GameObject bản sao chứa component **khác**, toàn bộ GameObject ấy cũng bị hủy; nên đặt singleton trong root riêng.
4. `OnDestroy` xóa tham chiếu khi đối tượng đang được giữ làm Instance bị hủy, tránh giữ reference tới wrapper Unity đã hết hiệu lực.
5. `RuntimeInitializeOnLoadMethod(...SubsystemRegistration)` giúp reset field static khi bắt đầu Play Mode, đặc biệt trong cấu hình tắt **Domain Reload**. Cần kiểm tra thêm khi dự án thay đổi cả tùy chọn **Scene Reload** hoặc có đối tượng sống từ vòng Play trước.
6. Việc dùng `Instance != null` ở đây dựa vào toán tử so sánh `UnityEngine.Object`, có xét trạng thái đối tượng native bị hủy. `ReferenceEquals`, `is null`, `?.` và `??` không có cùng ngữ nghĩa **Unity fake null**.

Ví dụ này chỉ là **một triển khai tối giản**, không đảm bảo các script khác luôn chạy sau `AudioDirector.Awake`. Nếu một script gọi `Instance` trong `Awake` của nó, thứ tự `Awake` giữa các GameObject có thể khiến `Instance` chưa được gán. Trong game thật, hãy tạo dịch vụ ở một **bootstrap scene hoặc composition root** rồi chỉ kích hoạt gameplay sau khi các dependency bắt buộc sẵn sàng.

### 2.2. Singleton không tự bảo đảm duy nhất

`Instance` chỉ là một biến tham chiếu. Unity vẫn có thể tạo nhiều GameObject `AudioDirector` từ nhiều prefab/scene, và các bản sao có thể tham gia một phần vòng đời trước khi bị hủy. Sự tồn tại của `static Instance` **không thay thế quy tắc đặt prefab, tránh tạo lặp và xác định chủ sở hữu**.

Cần đánh giá các tình huống:

- Mở trực tiếp scene `Dungeon` trong Editor, bỏ qua scene khởi động: `AudioDirector.Instance` có thể chưa tồn tại.
- Chuyển `MainMenu → Dungeon → MainMenu`, mỗi scene đều chứa một prefab `AudioDirector`: bản sao mới sẽ bị hủy, đôi khi mang cấu hình khác với instance cũ.
- Dùng `LoadSceneMode.Additive`: nhiều scene có thể đồng thời chứa manager, camera, UI hoặc hệ thống xử lý input.
- Player đăng xuất/đăng nhập tài khoản khác trong **cùng phiên chạy**: singleton vẫn sống nhưng state cũ phải được reset có chủ đích.
- Hủy một scene/prefab chứa component nhưng một static field vẫn giữ wrapper Unity: thao tác với đối tượng đã hủy có thể phát sinh `MissingReferenceException`.

Một singleton hợp lệ trong gameplay cần định nghĩa rõ **phạm vi duy nhất**. “Một bản trong toàn bộ ứng dụng” khác với “một bản cho mỗi trận đấu”, “mỗi người chơi” hoặc “mỗi scene”. Nếu cần hai người chơi co-op với hai kho vật phẩm, dùng một `PlayerInventory.Instance` là dấu hiệu kiến trúc có thể sai phạm vi.

### 2.3. Lợi ích và chi phí của singleton

Singleton có thể phù hợp khi:

- Dịch vụ thật sự có **một owner** trong phiên chạy, chẳng hạn bộ điều phối ứng dụng hoặc adapter của hệ thống âm thanh toàn phiên.
- Chi phí bootstrap và kiểm tra trùng lặp nhỏ; vòng đời tạo/hủy rõ.
- Giao diện API hẹp, nhiệm vụ đơn nhất, ít state gameplay mutable.
- Có cơ chế đặt lại giữa phiên, đổi profile người chơi và kiểm thử.

Đổi lại, code gọi `AudioDirector.Instance` **không công khai dependency qua constructor/field**. Test phải tạo môi trường Unity hoặc can thiệp singleton; scene không chứa manager có thể lỗi; dependency bị ràng buộc vào kiểu cụ thể; và các thay đổi toàn cục có thể gây tác động ngoài phạm vi.

**Không biến mọi manager thành singleton** chỉ vì cần gọi nhanh. Singleton là quyết định về **quyền sở hữu và khả năng truy cập**, không phải một công cụ cải thiện hiệu năng tự động.

## 3. Service locator: tìm dịch vụ theo kiểu hoặc khóa

**Service locator** là một điểm trung tâm biết cách tìm hoặc trả về các dịch vụ đã đăng ký. Nơi dùng yêu cầu `IService` mà không cần biết dịch vụ cụ thể nằm trên GameObject nào. Có thể xem nó là một lớp tra cứu dependency.

Ví dụ cơ chế tối giản, chỉ nhằm mô tả mẫu:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public static class Services
{
    private static readonly Dictionary<Type, object> entries =
        new Dictionary<Type, object>();

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetRegistry()
    {
        entries.Clear();
    }

    public static void Register<T>(T service) where T : class
    {
        if (ReferenceEquals(service, null))
            throw new ArgumentNullException(nameof(service));

        entries[typeof(T)] = service;
    }

    public static T Get<T>() where T : class
    {
        if (!entries.TryGetValue(typeof(T), out object value))
            throw new InvalidOperationException(
                "Chưa đăng ký dịch vụ: " + typeof(T).Name);

        return (T)value;
    }

    public static void Unregister<T>(T service) where T : class
    {
        if (entries.TryGetValue(typeof(T), out object current) &&
            ReferenceEquals(current, service))
        {
            entries.Remove(typeof(T));
        }
    }
}
```

Với interface:

```csharp
public interface IAudioFeedback
{
    void PlayHit();
}

// Khi bootstrap:
Services.Register<IAudioFeedback>(audioImplementation);

// Trong một script bất kỳ:
Services.Get<IAudioFeedback>().PlayHit();
```

`audioImplementation` phải là một object đã được tạo và còn hợp lệ, có triển khai `IAudioFeedback`. Đoạn code trên **không tự tạo đối tượng** nếu service chưa đăng ký. `Register<T>` ở đây thay thế registration cùng kiểu mà không báo lỗi; một bản production cần chính sách về **đăng ký trùng, thời điểm replace, phạm vi và dọn tài nguyên**.

Registry dùng `object` nên khi dịch vụ là `MonoBehaviour` bị hủy, `Get<IAudioFeedback>()` vẫn có thể trả về một **managed wrapper** không còn native object. Việc kiểm tra `ReferenceEquals` chỉ xử lý tham chiếu CLR, không xác nhận `UnityEngine.Object` còn hợp lệ. Nếu dùng kiểu Unity làm implementation, cần quy tắc unregister ở `OnDisable` hoặc `OnDestroy` và kiểm tra vòng đời khi truy xuất.

### 3.1. Service locator không phải dependency injection

Hai mẫu có thể cùng sử dụng interface, nhưng khác **hướng tìm dependency**:

```text
Service locator
EnemyHealth ── gọi Get<IAudioFeedback>() ──► Global Services Registry
                                               │
                                               └──► Audio implementation

Explicit dependency injection
Scene bootstrap ── truyền IAudioFeedback ──► EnemyHealth / use case
       │
       └───────────────────────────────────► Audio implementation
```

Trong service locator, **bên sử dụng chủ động đi tìm**; trong dependency injection, **bên tạo/ghép hệ thống chủ động cung cấp**. Một dependency ẩn có thể chỉ bị phát hiện khi code chạy tới lời gọi `Get<T>()`. Một dependency được khai báo trong constructor hoặc phương thức `Initialize` dễ nhận biết khi đọc API và dễ thay bằng bản giả trong test.

Một DI container đôi khi cung cấp cả API tra cứu; việc dùng container **bên trong composition root** để ghép object graph khác với việc mọi component trong gameplay tự gọi `Container.Resolve<T>()` hoặc `Services.Get<T>()` khắp nơi. Tiêu chí chính là **nơi chịu trách nhiệm tạo và truyền dependency**, không phải tên thư viện.

### 3.2. Rủi ro riêng của service locator

| Tình huống | Dấu hiệu | Hệ quả |
| --- | --- | --- |
| Chưa đăng ký dịch vụ | `Get<T>()` phát sinh lỗi khi scene bắt đầu | Lỗi runtime chỉ lộ ở nhánh thực thi cụ thể |
| Thứ tự đăng ký không ổn định | Một `Awake` gọi `Get<T>()` trước `Awake` đăng ký | Lỗi phụ thuộc thứ tự load scene/khởi tạo |
| Cùng interface có nhiều ứng viên | Hai scene đăng ký `IAudioFeedback` | Dịch vụ bị thay âm thầm hoặc không biết chọn instance nào |
| Dịch vụ đã bị hủy | Registry vẫn giữ interface tham chiếu `MonoBehaviour` | Truy cập wrapper Unity không còn hợp lệ |
| Test chạy liên tiếp | Registry còn dữ liệu của test trước | Test không độc lập, kết quả phụ thuộc thứ tự |
| Hai phiên người chơi | Locator giữ inventory/session của profile cũ | Rò dữ liệu trạng thái giữa các phiên |
| Gameplay code gọi locator ở nhiều nơi | Không có danh sách dependency rõ ràng | Khó tìm phạm vi ảnh hưởng khi thay hệ thống |

Locator có thể hữu ích ở **lớp tích hợp legacy** hoặc phần bootstrap của ứng dụng nhỏ, khi đội đã có cơ chế sở hữu và reset rõ ràng. Tuy nhiên, nếu mỗi hệ thống gameplay phải truy vấn locator, ranh giới phụ thuộc bị ẩn và phạm vi toàn cục trở thành mặc định.

## 4. Trạng thái toàn cục: nhiều hình thức hơn một biến static

**Trạng thái toàn cục** là dữ liệu hoặc đối tượng có thể bị nhiều nơi truy cập/thay đổi mà không có đường sở hữu rõ ràng. Nó có thể xuất hiện dưới nhiều dạng:

- `static int Coins`, `static bool IsPaused`, `static List<Enemy> ActiveEnemies`.
- `GameManager.Instance.CurrentPlayer` và các field public mutable.
- `Services.Get<IInventory>()` trả về cùng instance cho mọi người chơi.
- Một `ScriptableObject` asset dùng chung bị gameplay ghi trực tiếp vào field mutable.
- `static event Action OnRoundEnded` giữ delegate của component đã unload.
- Cache tĩnh lưu `Transform`, `GameObject`, `Texture` hoặc handle tài nguyên mà không release.

Không phải **mọi static đều xấu**: hằng số (`const`), hàm thuần túy (`static int Clamp...`) hoặc dữ liệu bất biến có thể an toàn và rõ ràng. Nguy cơ chính nằm ở **state có thể thay đổi và không có chủ sở hữu/lifetime rõ ràng**.

### 4.1. Ví dụ lỗi: tiền của người chơi bị chia sẻ vô tình

```csharp
public static class PlayerWallet
{
    public static int Coins;
}
```

Nếu trò chơi có hai slot save hoặc hai người chơi, mọi nơi gọi `PlayerWallet.Coins += reward` đều thao tác với **cùng một biến**. Khi bắt đầu một phiên mới mà quên reset, tiền của phiên cũ có thể được mang qua. Khi test A cập nhật biến trước test B, kết quả B có thể phụ thuộc thứ tự chạy.

Thay vào đó, tiền nên thuộc một đối tượng phiên hoặc người chơi:

```csharp
public sealed class PlayerWallet
{
    public int Coins { get; private set; }

    public PlayerWallet(int startingCoins)
    {
        Coins = startingCoins >= 0 ? startingCoins : 0;
    }

    public void Add(int amount)
    {
        if (amount <= 0) return;
        Coins += amount;
    }
}
```

Lúc này hai người chơi có thể có hai `PlayerWallet` độc lập. Một session manager **có thể giữ tham chiếu** tới wallet hiện hành, nhưng dữ liệu wallet không cần tự trở thành global static. Khi lưu trò chơi, mã sẽ trích xuất `Coins` vào DTO; bản thân singleton/static không phải nơi lưu bền vững.

### 4.2. Static event giữ component sau khi scene bị unload

Một event C# lưu danh sách delegate và có thể giữ managed reference tới nơi đăng ký. Ví dụ:

```csharp
using System;

public static class CombatEvents
{
    public static event Action<int> DamageTaken;

    public static void PublishDamageTaken(int amount)
    {
        DamageTaken?.Invoke(amount);
    }
}
```

Nếu một HUD đăng ký `CombatEvents.DamageTaken += OnDamage` nhưng không hủy đăng ký, event static có thể giữ wrapper tới `MonoBehaviour` trong scene đã bị unload. Lần chơi sau có thể xuất hiện **callback lặp nhiều lần** hoặc truy cập object Unity đã bị hủy.

Cách quản lý vòng đời điển hình:

```csharp
using UnityEngine;

public sealed class CombatHud : MonoBehaviour
{
    private void OnEnable()
    {
        CombatEvents.DamageTaken += OnDamage;
    }

    private void OnDisable()
    {
        CombatEvents.DamageTaken -= OnDamage;
    }

    private void OnDamage(int amount)
    {
        // Cập nhật UI của scene hiện tại.
    }
}
```

Cặp `OnEnable`/`OnDisable` phù hợp khi HUD chỉ nhận event lúc active. Nếu yêu cầu nhận event lúc disabled, cần chọn thời điểm đăng ký/cleanup khác, nhưng **vẫn phải định nghĩa quyền sở hữu**.

`DamageTaken?.Invoke(...)` là kiểm tra null của **delegate C# bình thường**, không có vấn đề Unity fake null như khi truy cập `UnityEngine.Object?.SomeUnityProperty`.

Trong project có **Enter Play Mode Options** và tắt **Domain Reload**, event static cũng có thể giữ subscriber qua lần Play nếu không reset. Có thể xây dựng điểm reset có kiểm soát:

```csharp
using UnityEngine;

public static class CombatEventReset
{
    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void Reset()
    {
        CombatEvents.ClearListenersForNewSession();
    }
}
```

Để dùng ví dụ này, thêm vào `CombatEvents` một phương thức **chỉ dành cho bootstrap/reset phiên**:

```csharp
public static void ClearListenersForNewSession()
{
    DamageTaken = null;
}
```

Trong C#, event chỉ được gán `null` **bên trong chính lớp khai báo event**, vì thế không thể viết `CombatEvents.DamageTaken = null` từ bên ngoài. Việc reset toàn bộ listener chỉ thích hợp **khi tạo phiên mới**, không nên gọi giữa gameplay vì sẽ xóa cả các subscriber hợp lệ. Với hệ thống lớn, một event bus có phạm vi scene/session và chủ sở hữu rõ có thể dễ kiểm soát hơn event static.

### 4.3. ScriptableObject dùng chung cũng có thể thành “global mutable state”

Giả sử asset `EnemyConfig` lưu `MaxHealth=100`. Khi một enemy nhận 20 sát thương, nếu code sửa `config.MaxHealth -= 20` thì tất cả prefab tham chiếu cùng asset có thể chịu thay đổi. Trong Editor, thao tác runtime trên asset còn có thể tác động tới dữ liệu được dùng trong công cụ biên tập. Hãy giữ **max HP trong config**, còn **current HP trong component/model của từng instance**.

Tương tự, một asset “event channel” dạng ScriptableObject có thể hữu ích để kết nối scene, nhưng nếu nó giữ listener mà không dọn theo scene lifecycle, rủi ro tương tự global event vẫn tồn tại. Đổi dạng lưu từ `static` sang ScriptableObject **không tự giải quyết vấn đề quyền sở hữu**.

## 5. Các lỗi đặc thù Unity khi dùng toàn cục

### 5.1. Không có bảo đảm thứ tự Awake giữa các GameObject

Unity có thứ tự callback vòng đời, nhưng **không bảo đảm hai script trên hai GameObject khác nhau chạy `Awake` theo thứ tự mà người viết mong muốn** nếu không có cơ chế điều phối. Mẫu nguy hiểm:

```csharp
private void Awake()
{
    GameManager.Instance.RegisterPlayer(this);
}
```

Nếu `GameManager` chưa khởi tạo `Instance`, script có thể gặp `NullReferenceException`. Chỉnh **Script Execution Order** là công cụ có thể hữu ích trong trường hợp cụ thể nhưng không thay thế thiết kế lifecycle dependency. Lối tiếp cận bền vững hơn là **bootstrap tạo dịch vụ trước, rồi truyền/khởi tạo các thành phần phụ thuộc** theo thứ tự đã xác định.

### 5.2. DontDestroyOnLoad giữ cả tham chiếu không còn hợp lệ

Một manager giữ qua nhiều scene có thể tiếp tục giữ `Transform` của nhân vật scene cũ hoặc một `Canvas` đã unload. `DontDestroyOnLoad` giữ **manager**, không tự giữ tất cả đối tượng mà manager trỏ tới. Sau khi chuyển scene, phải **rebind tham chiếu scene mới** và ngắt đăng ký event cũ.

Tránh lưu `Transform player` cố định vào singleton nếu có thể đổi nhân vật hoặc tải lại màn. Một ví dụ giải pháp là session service giữ **player ID/dữ liệu C#** và scene loader cung cấp `Transform` mới sau khi spawn. Việc tách “dữ liệu phiên” khỏi “đối tượng scene” còn giúp lưu/khôi phục game dễ hơn.

### 5.3. Unity fake null và interface làm thay đổi phép kiểm tra

Sau `Destroy(gameObject)`, một biến `MonoBehaviour` vẫn có thể giữ managed wrapper. Với kiểu tĩnh là `UnityEngine.Object`, `obj == null` có cơ chế Unity phát hiện đối tượng native không còn hợp lệ. Nhưng khi service được lưu **dưới interface** như `IAudioFeedback`, so sánh `service == null` thường chỉ kiểm tra reference CLR và có thể bỏ sót wrapper đã bị hủy.

Vì vậy, registry và DI code **không nên giữ một component Unity vô thời hạn** nếu scene chứa nó có thể unload. Tốt nhất là dọn đúng vòng đời, đăng ký lại từ bootstrap khi scene được tạo và kiểm tra loại `UnityEngine.Object` khi cần xác định native validity.

### 5.4. Tắt Domain Reload làm static state sống giữa các lượt Play

Trong một số cấu hình Enter Play Mode của Unity, tắt **Domain Reload** giúp vào Play nhanh hơn nhưng static field và event không được reset tự động như khi domain reload đầy đủ. Khi vừa dừng rồi nhấn Play, `static Coins`, registry, cache hoặc listener cũ có thể còn trạng thái trước.

Có thể reset những state của phiên mới ở `RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)`, nhưng cần thiết kế cụ thể với **Scene Reload** và các đối tượng còn sống. Không nên dựa vào “trên máy tôi Play lần đầu vẫn chạy” làm bằng chứng dự án ổn định. Hãy kiểm tra nhiều vòng Play liên tiếp và các tổ hợp tùy chọn Enter Play Mode mà nhóm sử dụng.

### 5.5. Tải scene additive tạo nhiều phạm vi cùng tồn tại

Với `LoadSceneMode.Additive`, nhiều scene có thể đồng thời đang loaded. Nếu mỗi scene tự đăng ký `IEnemySpawner` vào registry global, lần đăng ký cuối sẽ thay thế scene trước trong mẫu registry đơn giản. Khi unload một scene, registry có thể xóa service mà scene còn lại đang cần.

Hãy định nghĩa **scene scope** hoặc truyền dependency theo scene root. Một service mang nhiệm vụ “spawn enemy cho màn A” không nên bị khai báo thành dịch vụ duy nhất của **toàn bộ ứng dụng** chỉ vì interface có tên chung.

### 5.6. Singleton không giải quyết tự động vấn đề thread và hiệu năng

Truy cập `static Instance` thường rẻ hơn tìm kiếm đối tượng bằng `Find*...` lặp trong mỗi frame, nhưng đây **không phải lý do đủ để biến mọi đối tượng thành singleton**. Lợi ích chủ yếu là tránh tìm kiếm động không cần thiết, điều hoàn toàn có thể đạt bằng **cached reference hoặc injected reference**.

Nhiều Unity API thao tác GameObject, Transform, component và scene cần **main thread**. Một service có `static` hoặc được locator trả về không tự trở nên thread-safe; nếu có Job System hoặc async background tasks, phải thiết kế luồng dữ liệu và đồng bộ phù hợp.

## 6. Hướng thay thế: truyền dependency rõ ràng theo phạm vi

### 6.1. Với dependency ổn định trong scene: dùng SerializeField

Với âm thanh chỉ dùng trong scene hiện tại, một tham chiếu trực tiếp có thể dễ hiểu:

```csharp
using UnityEngine;

public sealed class AudioFeedback : MonoBehaviour
{
    [SerializeField] private AudioSource source;
    [SerializeField] private AudioClip hitClip;

    public void PlayHit()
    {
        if (source != null && hitClip != null)
        {
            source.PlayOneShot(hitClip);
        }
    }
}

public sealed class EnemyHitView : MonoBehaviour
{
    [SerializeField] private AudioFeedback audioFeedback;

    public void OnDamaged()
    {
        if (audioFeedback == null)
        {
            Debug.LogWarning("Thiếu AudioFeedback.", this);
            return;
        }

        audioFeedback.PlayHit();
    }
}
```

`EnemyHitView` công khai dependency qua field Inspector. Khi prefab dùng trong scene khác, kiểm tra lại nơi gán: tham chiếu prefab asset tới **scene object** có hạn chế serialization; có thể đặt dependency cùng prefab hoặc để scene installer gán lúc instantiate. Tránh cố ép tham chiếu tới một object nằm ngoài phạm vi hợp lệ của prefab asset.

Dùng `GetComponent<T>()` trong `Awake` để lấy component cùng GameObject cũng là lựa chọn hợp lý khi quan hệ là bắt buộc và ổn định. Có thể thêm `[RequireComponent(typeof(AudioSource))]` cho component sử dụng audio, nhưng thuộc tính này **không thay thế việc kiểm tra field cấu hình** khác như `AudioClip`.

### 6.2. Với gameplay logic cần test: inject interface vào class C# thuần túy

Ví dụ một quy tắc nhận coin vừa cập nhật số tiền vừa phát hiệu ứng âm thanh. Trước hết định nghĩa contract:

```csharp
using System;

public interface ICoinSound
{
    void PlayCollected();
}

public sealed class CoinRules
{
    private readonly ICoinSound sound;

    public CoinRules(ICoinSound sound)
    {
        this.sound = sound ??
            throw new ArgumentNullException(nameof(sound));
    }

    public int Collect(int currentCoins, int amount)
    {
        if (amount <= 0) return currentCoins;

        int nextCoins = checked(currentCoins + amount);
        sound.PlayCollected();
        return nextCoins;
    }
}
```

`CoinRules` không biết `GameObject`, `MonoBehaviour` hay static locator. Unity adapter có thể cung cấp âm thanh thật:

```csharp
using UnityEngine;

public sealed class UnityCoinSound : MonoBehaviour, ICoinSound
{
    [SerializeField] private AudioSource source;
    [SerializeField] private AudioClip collectClip;

    public void PlayCollected()
    {
        if (source != null && collectClip != null)
        {
            source.PlayOneShot(collectClip);
        }
    }
}

public sealed class MatchCoinController : MonoBehaviour
{
    [SerializeField] private UnityCoinSound sound;
    [SerializeField, Min(0)] private int startingCoins;

    private CoinRules rules;
    private int coins;

    private void Awake()
    {
        if (sound == null)
        {
            Debug.LogError("Chưa gán UnityCoinSound.", this);
            enabled = false;
            return;
        }

        rules = new CoinRules(sound);
        coins = startingCoins;
    }

    public void Collect(int amount)
    {
        if (rules == null) return;

        coins = rules.Collect(coins, amount);
        // Đồng bộ UI hoặc hệ thống lưu tiến trình ở lớp điều phối.
    }
}
```

Ở ví dụ này, `MatchCoinController` là **composition point nhỏ**: nó chọn implementation `UnityCoinSound` và truyền vào `CoinRules`. Trong dự án lớn, có thể chuyển trách nhiệm ấy sang scene installer/composition root riêng và chỉ cho hệ thống gameplay bắt đầu khi việc liên kết dependency đã hoàn thành.

**Ưu điểm:** có thể kiểm tra `CoinRules` mà không mở Unity Editor, dùng implementation giả:

```csharp
public sealed class FakeCoinSound : ICoinSound
{
    public int Calls { get; private set; }

    public void PlayCollected()
    {
        Calls++;
    }
}

// Minh họa test logic thuần C#:
FakeCoinSound fake = new FakeCoinSound();
CoinRules rules = new CoinRules(fake);

int result = rules.Collect(10, 5);
// Kỳ vọng: result == 15 và fake.Calls == 1.
```

Test còn có thể kiểm tra `Collect(10, 0)` trả về 10 và không gọi âm thanh. Không cần gán `AudioDirector.Instance`, khởi tạo scene hay sửa registry toàn cục. Hãy lưu ý phép `checked` cố ý báo lỗi nếu tổng tiền vượt miền `int`, đây là ví dụ chọn chính sách dữ liệu rõ ràng; game thực tế có thể giới hạn số coin và hiển thị thông báo thay vì để overflow.

### 6.3. Tổ chức composition root và thời điểm sẵn sàng

**Composition root** là nơi tạo và nối các thành phần của một phạm vi. Với Unity, đó có thể là GameObject `SceneInstaller`, bootstrap scene, hoặc một script tạo hệ thống khi chuyển màn. Mục tiêu là tránh mỗi component tự tìm dependency global ở mọi nơi.

Quy trình tham khảo:

```text
[Bootstrap ứng dụng]
    │ tạo dịch vụ cấp ứng dụng và cấu hình
    ▼
[Session root]
    │ tạo state của phiên/người chơi
    ▼
[Scene installer]
    │ gắn AudioFeedback, HUD, Player, Enemy spawners
    │ inject dependency vào gameplay logic
    ▼
[Gameplay Ready]
    │ mở input, bắt đầu mô phỏng
    ▼
[Scene unload]
      unsubscribe event, release scene services
```

Khi có nhiều scene tải additive, mỗi `SceneInstaller` nên sở hữu dịch vụ phạm vi scene của mình; session root chỉ giữ những dữ liệu cần xuyên scene. Nếu buộc phải sử dụng một container DI, giới hạn các lệnh resolve trong **composition root**, để code gameplay nhận dependency qua constructor/`Initialize`/field rõ ràng.

## 7. So sánh để quyết định kiến trúc

| Tiêu chí | Singleton MonoBehaviour | Global service locator | Tham chiếu/DI theo phạm vi |
| --- | --- | --- | --- |
| Độ nhanh khi viết prototype | Cao | Cao sau khi có registry | Cần nối dependency ban đầu |
| Dependency thể hiện ngay tại nơi dùng | Thường bị ẩn sau `Instance` | Thường bị ẩn sau `Get<T>()` | Rõ qua field, constructor hoặc phương thức khởi tạo |
| Khả năng thay implementation | Thường gắn với kiểu cụ thể | Có thể đăng ký theo interface | Dễ thay qua interface hoặc scene installer |
| Kiểm thử độc lập | Khó nếu logic dùng MonoBehaviour global | Dễ thay registry nhưng phải reset giữa test | Thuận tiện nếu logic thuần C# nhận dependency |
| Kiểm soát scene lifecycle | Cần tự xử lý duplicate, `DontDestroyOnLoad`, destroyed wrapper | Cần register/unregister và phạm vi của registry | Theo owner của scene/session và vòng đời đã chỉ định |
| Nhiều người chơi/nhiều phiên | Nguy cơ dùng chung state sai phạm vi | Có nguy cơ cùng key kiểu trỏ tới sai phiên | Dễ tạo state riêng cho từng player/session |
| Lỗi lúc khởi động | `Instance == null` khi bootstrap chưa chạy | `Get<T>()` thất bại nếu chưa đăng ký | Có thể kiểm tra dependency trong giai đoạn composition |
| Chi phí runtime | Truy cập field static thường nhỏ | Tra cứu dictionary/khóa kiểu tùy code | Tham chiếu trực tiếp, overhead thấp và dễ đo |
| Phù hợp nhất | Dịch vụ thật sự đơn nhất, owner rõ, API hẹp | Lớp tích hợp/legacy có chính sách phạm vi rõ | Phần lớn logic gameplay và hệ thống có thể kiểm thử |

**Không có mẫu nào luôn đúng cho mọi dự án.** Một game solo nhỏ có một `AudioDirector` tồn tại suốt app có thể chấp nhận singleton. Nhưng combat, kho đồ, camera, dữ liệu màn hoặc bộ điều khiển nhân vật thường cần **instance riêng theo scene/player**. Dùng locator thay singleton vẫn có rủi ro nếu cả hai đều dựa vào dữ liệu toàn cục mutable.

### 7.1. Bộ câu hỏi đánh giá trước khi quyết định

1. **Có thật sự chỉ được phép có một instance?** Nếu game chạy co-op, replay, nhiều slot hoặc nhiều scene additive, quyết định này còn đúng không?
2. **Ai tạo và ai hủy?** Scene nào chứa GameObject, component nào đăng ký event, ai release tài nguyên?
3. **Ai biết dependency chưa sẵn sàng?** Dùng bootstrap rõ ràng hay chấp nhận lỗi runtime ở nơi dùng?
4. **Dữ liệu có mutable không?** Đâu là state của phiên, đâu là cấu hình dùng chung và đâu là save data?
5. **Có cần đổi implementation theo thiết bị hoặc môi trường test?** Ví dụ audio thật, audio giả, offline/online.
6. **Có kiểm thử nhiều vòng Play và unload scene không?** Static cache có reset khi Domain Reload bị tắt không?
7. **Có cần nhiều phiên/slot đồng thời không?** Key toàn cục có gây trộn dữ liệu người chơi không?
8. **Tại sao cần truy cập global?** Vì nó thật sự có phạm vi ứng dụng, hay chỉ để khỏi nối một field trong Inspector?

Nếu câu trả lời chưa rõ, hãy bắt đầu từ phạm vi nhỏ và dependency minh bạch. Việc mở rộng sang session service khi có yêu cầu thường dễ hơn việc gỡ bỏ hàng chục lời gọi `GameManager.Instance` đã nằm rải rác.

## 8. Nhận diện và cải thiện dự án đang lạm dụng toàn cục

Một dự án có sẵn nhiều singleton không nhất thiết phải viết lại toàn bộ. Có thể cải thiện từng điểm ảnh hưởng lớn:

1. **Lập bản đồ dependency:** tìm nơi gọi `.Instance`, `Services.Get<...>`, các field/event `static`; phân loại theo scene, player, session và app.
2. **Chốt owner:** với mỗi dịch vụ, ghi rõ ai tạo, phạm vi sử dụng, ai hủy, khi nào reset và cách xử lý khi chưa sẵn sàng.
3. **Tách logic khỏi Unity API:** chuyển quy tắc gameplay sang class thuần C# có dependency đưa qua constructor; giữ `MonoBehaviour` chủ yếu ở vai trò adapter và điều phối.
4. **Thêm composition point:** trong scene mới hoặc hệ thống đang sửa, truyền interface/field thay vì gọi locator từ mọi class.
5. **Bảo vệ chặng chuyển tiếp:** nếu phải giữ singleton/locator, thêm kiểm tra cấu hình, trạng thái ready, duplicate, unregister và reset static.
6. **Chuyển state mutable về đúng phạm vi:** state máu/coin của mỗi player nằm trong model riêng; cấu hình chung vẫn ở asset; save data được ghi riêng.
7. **Kiểm thử kịch bản khó:** vào scene trực tiếp, quay menu rồi chơi lại, load additive, chuyển profile, nhiều Play Mode, destroy manager và build trên thiết bị.
8. **Đo trước/sau:** theo dõi lỗi vòng đời, số listener sống, memory retention, thời gian khởi tạo và frame time; không khẳng định refactor tự làm FPS tăng.

**Tránh đổi tên từ `GameManager.Instance` sang `Services.Get<GameManager>()` rồi coi như đã xử lý coupling.** Nếu code vẫn truy vấn cùng đối tượng toàn cục mutable từ mọi nơi, mối phụ thuộc ẩn và rủi ro vòng đời vẫn còn.

## 9. Bài thực hành: chọn phạm vi và xử lý lỗi toàn cục

### 9.1. Tình huống

Giả sử một game Unity 3D có ba scene: `MainMenu`, `Forest` và `Dungeon`. Game có thể mở trực tiếp `Dungeon` trong Editor để kiểm thử. Mỗi scene gameplay có một prefab `Player`, một HUD, nhiều enemy và một bản đồ riêng. Nhà phát triển đang dùng:

```csharp
public static class GlobalGameState
{
    public static int Coins;
}

public sealed class GameManager : MonoBehaviour
{
    public static GameManager Instance;
    // Awake gán Instance, DontDestroyOnLoad.
}

// Trong một enemy:
GlobalGameState.Coins += 5;
GameManager.Instance.PlayRewardSound();

// Trong một hệ thống khác:
Services.Get<IEnemySpawner>().Spawn();
```

Giả sử thêm các điều kiện:

- `GameManager` prefab được đặt ở **cả MainMenu và Dungeon**.
- `IEnemySpawner` do mỗi scene gameplay đăng ký vào registry global.
- HUD đăng ký `static event` cập nhật coin nhưng quên hủy đăng ký khi scene unload.
- Nhóm bật tùy chọn **tắt Domain Reload** để vào Play Mode nhanh.
- Trong tương lai game có thể hỗ trợ **hai người chơi** trên cùng thiết bị, mỗi người có tiền riêng.

**Yêu cầu:**

1. Xác định ít nhất **năm rủi ro** nếu giữ nguyên kiến trúc. Với từng rủi ro, nêu kịch bản tái hiện.
2. Phân loại `Coins`, `GameManager`, `IEnemySpawner`, HUD và âm thanh thành các phạm vi phù hợp. Yếu tố nào **thật sự có thể** giữ như dịch vụ app-wide?
3. Đề xuất thiết kế khi có hai người chơi: state tiền đặt ở đâu và enemy nào biết người chơi nào nhận thưởng?
4. Thay lời gọi toàn cục của một chức năng bằng **dependency khai báo rõ**, chọn field Inspector hoặc constructor injection và giải thích lựa chọn.
5. Viết checklist kiểm thử khi chuyển `MainMenu → Forest → Dungeon → MainMenu`, mở `Dungeon` trực tiếp và lặp Play Mode ba lần.
6. Nếu dùng singleton cho âm thanh, cần làm gì để giảm rủi ro duplicate và tham chiếu Unity đã hủy?

### 9.2. Gợi ý tự đối chiếu

**Câu 1.** Các rủi ro gồm: (a) mở trực tiếp Dungeon mà singleton chưa khởi tạo hoặc khởi tạo trễ; (b) hai GameManager tạo bản sao và cấu hình không nhất quán; (c) registry global trỏ tới spawner của scene đã unload; (d) HUD còn listener static sau unload, khiến update lặp hoặc chạm wrapper đã hủy; (e) `Coins` không reset giữa phiên Play khi Domain Reload bị tắt; (f) hai người chơi dùng chung một biến tiền; (g) một scene thay registration của scene khác nếu tải additive. Có thể bổ sung tình huống save game không lấy state đúng người chơi.

**Câu 2.** `Coins` thuộc **PlayerRuntimeState** riêng mỗi người chơi; `IEnemySpawner` thuộc **scene/level**; HUD thuộc **scene và đúng player**; âm thanh nền hoặc adapter phát âm thanh toàn ứng dụng có thể là service app-wide nếu nó thật sự chỉ có một owner. `GameManager` chỉ nên tồn tại suốt phiên nếu nhiệm vụ là điều phối application/session và không ôm cả state của mọi scene.

**Câu 3.** Tạo `PlayerWallet` cho từng player, lưu trong `PlayerSession` hoặc model có ID người chơi. Enemy/reward system nhận `playerId` hoặc tham chiếu tới `PlayerSession` hợp lệ khi thưởng; không tự cộng vào static coin chung. Khi lưu, DTO có thể ghi từng player theo ID ổn định nếu thiết kế cần lưu cả hai.

**Câu 4.** Ví dụ tạo `IRewardSound` rồi truyền vào một use case `RewardRules` qua constructor; scene bootstrap chọn adapter audio thật. Với UI hoặc component đặt sẵn trong scene, có thể gán `[SerializeField] private RewardAudio audio;` trong Inspector. Cả hai thể hiện dependency cụ thể và không cần `Services.Get<T>()` trong vòng xử lý reward.

**Câu 5.** Kiểm tra số GameManager tồn tại, số listener HUD sống sau unload, spawner thuộc scene hiện tại, state coin có reset giữa phiên và đúng theo player, thao tác khi vào Dungeon trực tiếp, lỗi null trong Console/Player, cùng kết quả khi tắt/bật Domain Reload. Nếu dùng additive, kiểm tra hai scene đồng thời không ghi đè service của nhau.

**Câu 6.** Tạo từ bootstrap có kiểm soát, kiểm tra trùng trong `Awake`, chỉ giữ GameObject root cần thiết qua scene, làm sạch `Instance` trong `OnDestroy`, reset static ở phiên mới phù hợp cấu hình Play Mode, và quy định trạng thái ready trước khi gameplay gọi âm thanh.

### 9.3. Tiêu chí đánh giá

- Phân biệt được **singleton**, **service locator**, **dependency injection** và dependency được gán trực tiếp.
- Giải thích được vì sao global mutable state làm tăng coupling và gây lỗi xuyên scene/player/test.
- Biết đặc thù Unity: `Awake` không có thứ tự tùy ý được đảm bảo, `DontDestroyOnLoad`, static event, fake null và Enter Play Mode không Domain Reload.
- Đề xuất owner và phạm vi rõ cho scene, player, session, app và tài nguyên dùng chung.
- Biết dùng `MonoBehaviour` như adapter/composition point, giữ logic C# dễ test và cleanup event đúng vòng đời.
- Có kịch bản kiểm chứng trong Editor và Player trên thiết bị đích, kể cả scene load/unload và trạng thái sau nhiều lượt chơi.

**Kết quả cần đạt:** người học có thể đọc một dự án Unity dùng `GameManager.Instance` hoặc `Services.Get<T>()`, xác định dependency ẩn và rủi ro state toàn cục, đánh giá nơi singleton thực sự phù hợp, chuyển các dependency gameplay sang phạm vi scene/player/session rõ ràng, và thiết kế kiểm thử giúp hệ thống ổn định khi thay scene, tạo prefab, reset Play Mode và phát hành trên thiết bị đích.
