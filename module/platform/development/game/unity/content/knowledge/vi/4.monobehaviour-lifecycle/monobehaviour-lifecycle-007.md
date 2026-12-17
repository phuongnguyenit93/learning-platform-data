# Kiểm soát phụ thuộc thứ tự thực thi và tránh khởi tạo ngầm trong MonoBehaviour

> **Chương:** MonoBehaviour  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject, prefab, lập trình C# với `MonoBehaviour`; tích hợp vật lý, đồ họa, âm thanh, tài nguyên và kiểm tra hiệu năng trên thiết bị phát hành.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận ra phụ thuộc ngầm giữa các callback `Awake`, `OnEnable`, `Start` của nhiều component và lý do lỗi chỉ xuất hiện ở một số lần chạy.
2. Phân biệt **thứ tự Unity gọi callback** với **thứ tự một thành phần thật sự sẵn sàng phục vụ thành phần khác**.
3. Thiết kế phụ thuộc tường minh bằng tham chiếu trên Inspector, khởi tạo có kiểm tra và một thành phần điều phối (*bootstrap/composition root*).
4. Xử lý trường hợp prefab được `Instantiate` lúc chạy, scene nạp thêm, GameObject được bật/tắt và dữ liệu được tải bất đồng bộ.
5. Dùng Script Execution Order đúng mục đích; phát hiện các cách khởi tạo ngầm qua singleton, getter, truy tìm đối tượng và static state.
6. Dựng kịch bản kiểm tra có thể lặp lại trên Editor và player build để xác nhận việc khởi tạo và dọn dẹp không phụ thuộc vào may mắn.

## 1. Lỗi thường gặp: cả hai script đều dùng `Awake`

Một game có `Inventory` quản lý dữ liệu đồ vật và `InventoryHud` hiển thị số đồ vật. Người viết chọn `Awake` ở cả hai script vì muốn chúng “được chuẩn bị sớm”.

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class Inventory : MonoBehaviour
{
    public List<string> ItemIds { get; private set; }

    private void Awake()
    {
        ItemIds = new List<string>();
    }
}
```

```csharp
using UnityEngine;

public sealed class InventoryHud : MonoBehaviour
{
    [SerializeField] private Inventory inventory;

    private void Awake()
    {
        Debug.Log($"Số vật phẩm: {inventory.ItemIds.Count}");
    }
}
```

Giả sử cả hai GameObject đều đang active trong cùng scene. Nếu `InventoryHud.Awake` chạy **trước** `Inventory.Awake`, `ItemIds` vẫn là `null`. Kết quả có thể là `NullReferenceException`, dù tham chiếu `inventory` đã được kéo đúng vào Inspector. Cũng có trường hợp scene chạy ổn nhiều lần, khiến lỗi khó tái hiện.

Điều đáng chú ý: `[SerializeField]` chỉ khiến Unity lưu tham chiếu, **không tự khởi tạo trạng thái** của component được tham chiếu. Sự tồn tại của GameObject/component cũng **không chứng minh** nó đã hoàn tất mọi bước chuẩn bị.

Đối với hai GameObject active trong một scene được nạp ngay từ đầu, chuyển đoạn đọc của HUD từ `Awake` sang `Start` có thể giải quyết tình huống cụ thể này, vì các `Awake` khởi đầu của scene xảy ra trước `Start`. Tuy nhiên, đó **không phải quy tắc đủ dùng cho mọi hệ thống**: prefab có thể được tạo giữa trận, scene có thể được nạp bổ sung, component có thể bị tắt và công việc tải dữ liệu có thể hoàn thành muộn.

**Nguyên tắc chính:** không dựa vào việc “script kia chắc đã chạy rồi”; hãy xác định **khi nào phụ thuộc trở nên sẵn sàng**, ai kiểm tra điều kiện đó và ai cho phép bắt đầu dùng nó.

## 2. Hiểu đúng các callback và ranh giới bảo đảm

### 2.1. Bảng callback liên quan

| Callback | Thời điểm, mục đích chính | Điều không nên giả định |
| --- | --- | --- |
| `Awake` | Unity gọi khi instance script được nạp/khởi tạo theo trạng thái hoạt động của GameObject; thường dùng để chuẩn bị dữ liệu **nội bộ** và tìm component cùng GameObject. | `Awake` của GameObject khác đã chạy xong; dịch vụ bên ngoài đã có dữ liệu. |
| `OnEnable` | Khi component được enabled và GameObject active; có thể lặp lại sau mỗi lần bật. | Chỉ chạy một lần; mọi hệ thống khác đã `Awake` hoặc `Start`. |
| `Start` | Gọi một lần trước `Update` đầu tiên của một component đang enabled; phù hợp cho bước phụ thuộc vào các `Awake` ban đầu của scene. | Mọi component ở scene khác, prefab tạo sau hoặc tác vụ async đều đã sẵn sàng; có thứ tự `Start` xác định giữa các script. |
| `FixedUpdate` | Được Unity gọi theo nhịp bước vật lý khi behaviour hợp lệ; số lần gọi có thể khác với số frame render. | Một lần mỗi frame; dịch vụ phụ thuộc được phép truy cập chỉ vì đã sang vòng physics. |
| `Update` / `LateUpdate` | Vòng gameplay / công việc sau `Update` trên các behaviour đang active và enabled. | Có thể tự động bỏ qua mọi đối tượng chưa được khởi tạo; `LateUpdate` thay được hợp đồng sẵn sàng. |
| `OnDisable` | Khi behaviour/GameObject bị vô hiệu hóa hoặc trong quá trình hủy; thích hợp để hủy đăng ký đã tạo tương ứng. | Tức là đối tượng đã bị hủy vĩnh viễn; sẽ không có lần `OnEnable` tiếp theo. |
| `OnDestroy` | Giai đoạn Unity hủy đối tượng đủ điều kiện nhận callback; dùng dọn tài nguyên vòng đời đối tượng. | Luôn được gọi trong mọi tình huống dừng bất thường hoặc dành cho mọi đối tượng chưa từng active. |

Trong scene khởi đầu có các GameObject **active**, Unity bảo đảm các `Awake` ban đầu xảy ra trước các `Start`; **không bảo đảm** thứ tự `Awake` giữa các GameObject khác nhau. `OnEnable` của một component có thể chạy trong quá trình kích hoạt trước khi component khác hoàn tất `Awake`. Khi một GameObject ở trạng thái inactive, thời điểm callback phụ thuộc việc nó được kích hoạt; đừng dùng quy tắc của toàn bộ scene active để suy ra callback của đối tượng đang tắt.

### 2.2. Sơ đồ thời điểm ở một scene đơn giản

```text
Nạp scene gồm A và B (đều active)
             |
             +-- A.Awake ----- A.OnEnable --+
             |                             |
             +-- B.Awake ----- B.OnEnable --+  thứ tự giữa A/B không cố định
                                           |
                              Bắt đầu Start của các behaviour hợp lệ
                                   A.Start / B.Start
                                           |
                               Update / FixedUpdate / LateUpdate ...
```

Sơ đồ biểu diễn **nhóm giai đoạn**, không ấn định A phải chạy trước B. Trên cùng một component, `Awake` đi trước `OnEnable`; nhưng không có nghĩa `OnEnable` của A phải chờ `Awake` của B.

Một cách đọc đúng: “`Awake` của mọi đối tượng active được nạp ban đầu xảy ra trước `Start` của những đối tượng đó” **khác** câu “mọi phụ thuộc trong game đã được khởi tạo và tải xong trước `Start`”.

### 2.3. Thử quan sát thứ tự bằng log

Gắn script sau lên hai GameObject khác nhau; đổi tên chúng thành `A` và `B`, sau đó bật/tắt một GameObject trong Play Mode:

```csharp
using UnityEngine;

public sealed class LifecycleTrace : MonoBehaviour
{
    private bool loggedFirstUpdate;

    private void Awake() =>
        Trace("Awake");

    private void OnEnable() =>
        Trace("OnEnable");

    private void Start() =>
        Trace("Start");

    private void Update()
    {
        if (loggedFirstUpdate) return;
        loggedFirstUpdate = true;
        Trace("First Update");
    }

    private void OnDisable() =>
        Trace("OnDisable");

    private void OnDestroy() =>
        Trace("OnDestroy");

    private void Trace(string callbackName)
    {
        Debug.Log(
            $"{gameObject.name}.{callbackName}, frame={Time.frameCount}",
            this);
    }
}
```

Các log giúp phát hiện **thứ tự thực tế của một lần chạy**. Không được dùng lần quan sát “A luôn đứng trước B” để biến thành bảo đảm kỹ thuật; hãy thay đổi cách tạo/enable đối tượng và thử cả bản build trên thiết bị đích.

## 3. Những loại phụ thuộc thứ tự cần nhận diện

### 3.1. Phụ thuộc khởi tạo giữa hai component

Ví dụ `PlayerAttack.Awake` đọc `WeaponStats.Damage`, trong khi `WeaponStats.Awake` mới nạp/chuẩn hóa giá trị. Nếu cả hai cùng cần dữ liệu của nhau ngay trong `Awake`, ta có thể gặp **phụ thuộc vòng**:

```text
PlayerAttack.Awake cần WeaponStats sẵn sàng
WeaponStats.Awake cần PlayerAttack sẵn sàng
           => Không tồn tại thứ tự Awake nào thỏa mãn cả hai
```

Tăng độ ưu tiên của một script trong Script Execution Order chỉ có thể đổi bên gặp lỗi. Cần tách **việc tạo dữ liệu nền** khỏi **việc liên kết giữa các thành phần**. Chẳng hạn, `WeaponStats` có thể tự tạo cấu hình độc lập, sau đó một bootstrap mới kết nối `PlayerAttack` với nó.

### 3.2. Phụ thuộc runtime khi tạo prefab

`Instantiate` một prefab **đang active** có thể gọi `Awake` và `OnEnable` trên các component của instance **trước khi `Instantiate` trả về**. Vì vậy, đoạn mã sau không an toàn nếu `Enemy.OnEnable` đòi hỏi `session` đã được gán:

```csharp
// Đoạn minh họa trong method của factory, với các biến đã khai báo:
Enemy enemy = Instantiate(enemyPrefab);
enemy.Initialize(session); // OnEnable của prefab active có thể đã chạy.
```

Có hai chiến lược:

1. Giữ `Awake`/`OnEnable` chỉ xử lý việc không cần `session`. Các thao tác gameplay kiểm tra cờ `IsInitialized` và chỉ bắt đầu sau `Initialize`.
2. Với prefab được thiết kế **inactive từ trước**, factory tạo instance, truyền cấu hình, rồi chủ động kích hoạt sau khi sẵn sàng. Kiểm tra rằng `Initialize` không cần điều kiện mà chỉ `Awake` mới thiết lập; ở một số đối tượng inactive, `Awake` có thể chưa được gọi vào thời điểm injection.

Đừng tin rằng tắt `MonoBehaviour.enabled` sẽ ngăn mọi method do script khác gọi; một method C# công khai vẫn có thể được gọi trực tiếp. Điều kiện “ready” cần được xác định ở API hoặc bộ điều phối.

### 3.3. Phụ thuộc theo thời gian: async và các scene

Nạp asset bằng Addressables, tải save file, kết nối backend, tải audio, lấy thông tin người chơi hoặc nạp scene theo chế độ additive đều có thể hoàn thành **sau** `Start` của một component. Với một nhiệm vụ bất đồng bộ, trạng thái thật là:

```text
Chưa bắt đầu -> Đang tải -> Sẵn sàng
                      \-> Thất bại / Hủy
```

Một component gọi `Start` không làm tốc độ mạng nhanh hơn và không biến dữ liệu chưa tải thành dữ liệu hợp lệ. Hãy để phương thức tải trả kết quả hoặc phát tín hiệu hoàn thành, rồi chỉ gọi `Initialize` của người tiêu thụ khi đã có dữ liệu. Cần dự phòng nhánh thất bại/hủy để người chơi không bị kẹt ở trạng thái “loading” mãi mãi.

Đặc biệt với scene nạp additively, không giả định mọi component của mọi scene sẽ tuân theo một thứ tự callback toàn cục duy nhất. Scene quản lý trò chơi nên làm rõ **khi nào scene phụ được phép sử dụng dịch vụ** hoặc cung cấp API đăng ký vào một session sẵn sàng.

## 4. Làm rõ hợp đồng: tham chiếu, trạng thái và người điều phối

### 4.1. Tham chiếu tường minh trước khi cần dùng

Ưu tiên gán phụ thuộc ổn định qua Inspector:

```csharp
using UnityEngine;

public sealed class CameraFollow : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void LateUpdate()
    {
        if (target == null) return;
        transform.position = target.position;
    }
}
```

`target` được gán trên prefab/scene. Không cần mỗi frame gọi `GameObject.Find("Player")` rồi hy vọng Player đã spawn. Tuy nhiên, một `target` khác `null` **chưa chứng minh** nhân vật đã có trạng thái gameplay hợp lệ; nếu camera cần dữ liệu từ hệ thống nhân vật, hãy kiểm tra ready hoặc truyền dữ liệu sau initialization.

Với dependency **trên cùng GameObject**, `GetComponent`/`TryGetComponent` trong `Awake` thường hợp lý để **lấy tham chiếu**. `[RequireComponent(typeof(Rigidbody))]` giúp đảm bảo component được yêu cầu khi gắn script trong Editor. Hai cơ chế này không đảm bảo dữ liệu của component kia đã được khởi tạo hoàn chỉnh và không thay thế kiểm tra runtime.

### 4.2. Ba giai đoạn có ý nghĩa khác nhau

Một cách chia trách nhiệm:

| Giai đoạn | Ai làm? | Được phép làm gì? | Đã có thể sử dụng từ bên ngoài? |
| --- | --- | --- | --- |
| **Tạo/nạp instance** | Unity, khi dựng scene hoặc instantiate prefab | Gán field serialized, gọi callback vòng đời; tự chuẩn bị dữ liệu **độc lập**. | **Chưa chắc**. |
| **Liên kết và Initialize** | Bootstrap/factory hoặc mã điều phối có thứ tự đã biết | Kiểm tra dependency, truyền cấu hình, đăng ký quan hệ cần thiết; xác nhận thành công. | Có, khi hợp đồng sẵn sàng đạt. |
| **Vận hành và giải phóng** | Consumer/gameplay và các callback sau khi đã ready | Xử lý input, sát thương, UI, audio; hủy đăng ký, trả tài nguyên khi kết thúc. | Chỉ khi còn đúng session/vòng đời. |

Cờ `IsInitialized` hữu ích, nhưng nó cần đi kèm quy định: gọi hai lần thì sao, thiếu dependency thì sao, lỗi giữa chừng xử lý thế nào, và có được khởi tạo lại sau khi trả về pool không? Một API rõ ràng hơn việc dùng getter bất kỳ để “tự động làm hết”.

## 5. Ví dụ hoàn chỉnh: khởi tạo một hệ thống máu có thứ tự rõ ràng

Trong ví dụ sau, một scene có ba GameObject: `Player` (component `PlayerHealth`), `HUD` (component `HealthLogPresenter`) và `Boot` (component `SceneBootstrap`). HUD sẽ ghi log thay cho giao diện đồ họa để bài tập không phụ thuộc package UI; trong dự án thật có thể thay `Debug.Log` bằng cập nhật Text hoặc thanh máu trên Canvas.

Luồng khởi tạo mong muốn:

```mermaid
flowchart TD
    A[Unity tạo các GameObject trong scene] --> B[SceneBootstrap.Start]
    B --> C{Đủ tham chiếu?}
    C -- Không --> E[Log lỗi và dừng bootstrap]
    C -- Có --> D[PlayerHealth.Initialize]
    D --> F[HealthLogPresenter.Initialize]
    F --> G[Đánh dấu IsReady]
    G --> H[Gameplay/UI được phép dùng API]
```

### 5.1. `PlayerHealth.cs` — không dựa vào `Awake` của đối tượng khác

```csharp
using System;
using UnityEngine;

public sealed class PlayerHealth : MonoBehaviour
{
    private bool initialized;
    private int maxHealth;
    private int currentHealth;

    public bool IsInitialized => initialized;
    public event Action<int> HealthChanged;

    public int CurrentHealth
    {
        get
        {
            EnsureInitialized();
            return currentHealth;
        }
    }

    public void Initialize(int startingMaxHealth)
    {
        if (initialized)
            throw new InvalidOperationException(
                "PlayerHealth đã Initialize trong session này.");

        if (startingMaxHealth < 1)
            throw new ArgumentOutOfRangeException(nameof(startingMaxHealth));

        maxHealth = startingMaxHealth;
        currentHealth = maxHealth;
        initialized = true;
    }

    public void TakeDamage(int amount)
    {
        EnsureInitialized();
        if (amount <= 0) return;

        int nextHealth = Mathf.Max(0, currentHealth - amount);
        if (nextHealth == currentHealth) return;

        currentHealth = nextHealth;
        HealthChanged?.Invoke(currentHealth);
    }

    private void EnsureInitialized()
    {
        if (!initialized)
            throw new InvalidOperationException(
                "Gọi PlayerHealth trước khi bootstrap hoàn thành.");
    }
}
```

Điểm chủ chốt: `PlayerHealth` **không tự chạy `FindObjectOfType`, `Resources.Load` hoặc tìm session trong `Awake`**. Nó nói rõ lúc nào được gọi `Initialize` và phản hồi bằng lỗi có ý nghĩa nếu một consumer cố sử dụng trước thời điểm đó. Đối với dự án thích xử lý lỗi bằng kết quả thay vì exception, có thể chuyển API thành `TryInitialize(...)` hoặc `TryTakeDamage(...)`, miễn là hành vi thất bại vẫn minh bạch.

### 5.2. `HealthLogPresenter.cs` — chỉ đăng ký sau khi phụ thuộc sẵn sàng

```csharp
using System;
using UnityEngine;

public sealed class HealthLogPresenter : MonoBehaviour
{
    private PlayerHealth playerHealth;
    private bool initialized;

    public void Initialize(PlayerHealth source)
    {
        if (initialized)
            throw new InvalidOperationException("Presenter đã Initialize.");

        if (source == null || !source.IsInitialized)
            throw new InvalidOperationException(
                "PlayerHealth chưa được cung cấp hoặc chưa sẵn sàng.");

        playerHealth = source;
        playerHealth.HealthChanged += RenderHealth;
        initialized = true;

        // Event không nhất thiết phát cho giá trị khởi đầu.
        RenderHealth(playerHealth.CurrentHealth);
    }

    private void RenderHealth(int health)
    {
        Debug.Log($"HUD - Máu hiện tại: {health}", this);
    }

    private void OnDestroy()
    {
        if (playerHealth != null)
            playerHealth.HealthChanged -= RenderHealth;
    }
}
```

Presenter không truy cập `PlayerHealth.CurrentHealth` trong `Awake`/`OnEnable`; nó đợi `Initialize`. Sau khi đăng ký sự kiện, presenter chủ động render trạng thái đầu tiên, vì không thể mặc nhiên đợi sự kiện `HealthChanged` được phát sau khi nó bắt đầu lắng nghe.

Ở ví dụ này presenter được dùng trong **toàn bộ vòng đời scene**, nên hủy đăng ký trong `OnDestroy`. Nếu HUD bị enable/disable hoặc đi qua object pool nhiều lần, hãy thiết kế cặp đăng ký/hủy trong `OnEnable`/`OnDisable` **sau khi đã có reference hợp lệ**, đồng thời xử lý việc hiển thị lại khi được bật. Không đăng ký trùng nhiều lần rồi quên hủy.

### 5.3. `SceneBootstrap.cs` — một nơi quyết định thứ tự

```csharp
using UnityEngine;

public sealed class SceneBootstrap : MonoBehaviour
{
    [SerializeField] private PlayerHealth playerHealth;
    [SerializeField] private HealthLogPresenter presenter;
    [SerializeField, Min(1)] private int maxHealth = 100;

    public bool IsReady { get; private set; }

    private void Start()
    {
        if (playerHealth == null || presenter == null)
        {
            Debug.LogError(
                "SceneBootstrap thiếu PlayerHealth hoặc Presenter.", this);
            enabled = false;
            return;
        }

        playerHealth.Initialize(Mathf.Max(1, maxHealth));
        presenter.Initialize(playerHealth);
        IsReady = true;
    }

    // Chọn từ menu component trong Inspector khi đang ở Play Mode.
    [ContextMenu("Demo Take 20 Damage")]
    private void DemoTakeDamage()
    {
        if (!IsReady)
        {
            Debug.LogWarning("SceneBootstrap chưa ready.", this);
            return;
        }

        playerHealth.TakeDamage(20);
    }
}
```

Thiết lập thử nghiệm:

1. Tạo `Player`, thêm `PlayerHealth`; tạo `HUD`, thêm `HealthLogPresenter`; tạo `Boot`, thêm `SceneBootstrap`.
2. Ở Inspector của `Boot`, kéo đúng hai component vào hai trường serialized và đặt `Max Health = 100`.
3. Nhấn Play; `SceneBootstrap.Start` khởi tạo health rồi mới khởi tạo presenter. Console ghi `HUD - Máu hiện tại: 100`.
4. Trong Play Mode, mở menu context của component `SceneBootstrap` và chọn **Demo Take 20 Damage**. Console ghi `HUD - Máu hiện tại: 80`.
5. Xóa tạm một reference trong Inspector rồi Play để kiểm tra thông báo thiếu dependency. Khôi phục reference sau khi thử.

**Giới hạn cố ý của ví dụ:** `SceneBootstrap.Start` không bảo đảm mọi script **khác** có `Start` đều đợi bootstrap. Những script khác phải tự kiểm tra `IsReady`, được bootstrap kích hoạt sau khi hoàn tất, hoặc được bootstrap gọi `Initialize` theo thứ tự đã định. Chính các consumer trong ví dụ được thiết kế không sử dụng dữ liệu trước bootstrap; nhờ vậy hệ thống không phụ thuộc `Start` của component nào được Unity gọi trước.

Chẳng hạn một script ngoại vi có thể có đường truy cập an toàn:

```csharp
// Ví dụ bên trong phương thức của component đã có reference:
if (bootstrap != null && bootstrap.IsReady)
{
    playerHealth.TakeDamage(5);
}
```

Với logic phức tạp, ưu tiên bootstrap **truyền reference hoặc gửi tín hiệu sẵn sàng một lần** cho consumer, thay vì để hàng trăm `Update` liên tục đi dò dependency. Cờ `IsReady` ở ví dụ là hợp đồng bảo vệ tối thiểu và rất dễ quan sát khi học.

### 5.4. Vì sao không chuyển tất cả sang `Start`?

Đổi `InventoryHud.Awake` thành `InventoryHud.Start` khắc phục được một tình huống khởi tạo cụ thể, nhưng không giải quyết các ca:

- `InventoryHud.Start` và `SceneBootstrap.Start` cùng cần chạy, nhưng thứ tự giữa chúng không được thiết lập.
- Một prefab mới xuất hiện giữa gameplay, và `OnEnable` của nó đọc dữ liệu trước khi factory kịp truyền dependency.
- Dữ liệu cấu hình nằm trong asset hoặc save file đang được tải bất đồng bộ; `Start` đã chạy nhưng dữ liệu vẫn chưa đến.
- Một GameObject bị bật lại; `OnEnable` chạy nhiều lần nhưng `Start` không tự chạy lại.
- Chuyển scene/additive scene tạo vòng đời và thời điểm sẵn sàng mới.

Tóm lại: dùng `Awake` để dựng trạng thái **nội bộ, không phụ thuộc thứ tự của đối tượng khác**; `OnEnable`/`OnDisable` cho ràng buộc theo vòng đời bật/tắt; `Start` cho công việc khởi đầu khi phù hợp; **Initialize có điều phối** cho các phụ thuộc cần một thứ tự đáng tin cậy.

## 6. Script Execution Order: dùng đúng mức độ

Unity có thể điều chỉnh thứ tự thực thi callback giữa **các lớp script khác nhau** bằng **Edit > Project Settings > Script Execution Order** hoặc attribute `[DefaultExecutionOrder]`:

```csharp
using UnityEngine;

[DefaultExecutionOrder(-100)]
public sealed class EarlySystem : MonoBehaviour
{
    private void Awake()
    {
        Debug.Log("EarlySystem Awake");
    }
}
```

Giá trị nhỏ hơn được ưu tiên sớm hơn trong cùng nhóm sự kiện được hỗ trợ. Đây có thể là lựa chọn hợp lý nếu một adapter hoặc lớp cầu nối bắt buộc chạy trước những script khác theo thiết kế engine. Tuy nhiên:

- Script Execution Order chủ yếu sắp xếp **kiểu MonoBehaviour**, không tạo thứ tự tin cậy cho nhiều instance **cùng kiểu**.
- Đặt một class `Awake` chạy sớm không tự làm dữ liệu trong asset, mạng hoặc service bất đồng bộ hoàn thành.
- Khi nạp nhiều scene, thứ tự callback thực tế còn phụ thuộc quá trình nạp/kích hoạt scene; không coi cấu hình này là một hợp đồng duy nhất phủ khắp mọi scene.
- Các quan hệ xếp thứ tự dài như “A trước B trước C trước D” khó bảo trì và dễ hình thành phụ thuộc vòng khi dự án lớn hơn.
- Có thể chỉnh thứ tự trong Project Settings, và attribute trong mã cũng là một nguồn cấu hình; nhóm cần ghi rõ quy ước để tránh ngộ nhận.

**Nên chọn Script Execution Order khi** thực sự cần điều khiển callback của một nhóm lớp có mối quan hệ đã được tài liệu hóa. **Nên chọn `Initialize`/factory/bootstrap khi** cần bàn giao một dependency đã sẵn sàng hoặc cần thông báo lỗi khởi tạo. Hai cơ chế có thể kết hợp, nhưng Script Execution Order không thay được bước kiểm tra ready.

## 7. Những hình thức khởi tạo ngầm nên tránh

Khởi tạo ngầm là khi thao tác có vẻ chỉ **đọc hoặc tìm một đối tượng** lại âm thầm tạo GameObject, tải asset, đăng ký sự kiện, nối mạng hoặc thay đổi trạng thái global. Cách này khiến trình tự xảy ra phụ thuộc vào **ai đọc trước**, khó kiểm thử và khó định vị nguyên nhân lag/spike.

### 7.1. Singleton tự tạo trong property getter

```csharp
// Ví dụ phản diện, không đưa nguyên trạng vào sản phẩm:
public static AudioManager Instance
{
    get
    {
        if (instance == null)
        {
            GameObject go = new GameObject("AudioManager");
            instance = go.AddComponent<AudioManager>();
        }
        return instance;
    }
}
```

Một dòng `AudioManager.Instance.Play(...)` bỗng trở thành nơi tạo GameObject và chạy `Awake`, phụ thuộc vào lần gọi đầu tiên. Nếu scene đã có AudioManager cấu hình sẵn, code có nguy cơ tạo thêm một instance khác. Khi chuyển scene, script tồn tại lâu và script bị hủy có thể tạo ra lỗi khó đoán.

Thiết kế rõ ràng hơn:

- Đặt một `AudioManager` trong scene bootstrap hoặc tạo nó có chủ đích trong composition root.
- Xác định rõ quyền sở hữu, lúc khởi tạo, lúc giải phóng và cách truyền tham chiếu cho consumer.
- Nếu vẫn dùng singleton, quy định rõ vòng đời và xử lý duplicate, `OnDestroy`, nhiều scene và trạng thái static; không biến getter thành nơi lén thực hiện nhiều side effect.

### 7.2. Tìm đối tượng trong `Update` hoặc getter

```csharp
// Minh họa hành vi không nên lặp lại mỗi frame:
Transform player = GameObject.Find("Player")?.transform;
```

Phụ thuộc vào **tên GameObject**, tình trạng active, lúc spawn và scene hiện tại; mỗi lần tìm cũng có chi phí. Với target cố định, serialize reference. Với object sinh ra động, factory hoặc hệ thống spawn nên **cấp reference/sự kiện xuất hiện** cho bên dùng nó.

Nên phân biệt `GetComponent<T>()` trên chính GameObject trong `Awake` (có chủ đích và giới hạn phạm vi) với một getter liên tục tìm đối tượng trên toàn scene. Cả hai trả về reference, nhưng chỉ cái sau dễ che khuất phụ thuộc và tốn chi phí không cần thiết.

### 7.3. Static state và Enter Play Mode Options

Một biến `static` sống theo miền thực thi managed, không phải theo instance GameObject. Khi Unity Editor cấu hình **Enter Play Mode Options** để bỏ Domain Reload, giá trị static/sự kiện static có thể tồn tại từ lần Play trước. Do đó một chương trình “chỉ lỗi lần Play thứ hai” cần kiểm tra cả static state, không chỉ callback:

```csharp
using UnityEngine;

public static class SessionCounters
{
    public static int SpawnedEnemies;

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetForPlaySession()
    {
        SpawnedEnemies = 0;
    }
}
```

Đây là ví dụ chủ động reset một giá trị static cho phiên runtime mới. Với **static event**, còn phải dọn subscriber đúng vòng đời; chỉ reset counter không xử lý được callback bị đăng ký nhiều lần. Không lạm dụng static làm nơi chứa state của cả game nếu chưa xác định rõ ai sở hữu và khi nào reset. Khi có nhiều Play Mode setting, hãy thử cả chế độ có/không Domain Reload theo yêu cầu dự án.

### 7.4. `OnValidate`, constructor và hành động ngoài ý muốn

`OnValidate` phục vụ kiểm tra dữ liệu serialized trong Editor; nó không phải bước khởi tạo runtime toàn cục và không phải chỗ tạo hệ thống, tải tài nguyên, gọi SDK hay sửa scene phức tạp. Tránh dùng constructor `new MyBehaviour()` để tạo `MonoBehaviour`; Unity quản lý component thông qua GameObject/`AddComponent`/`Instantiate`, và vòng đời của component không giống object C# thuần.

Việc truy cập `ScriptableObject` chứa cấu hình **không đồng nghĩa** runtime service đã được tạo: asset có thể tồn tại, nhưng service tiêu thụ asset vẫn cần bước khởi tạo/tài nguyên riêng.

## 8. Chiến lược cho hệ thống lớn, object pool và tải bất đồng bộ

| Tình huống | Chiến lược | Cần xác nhận |
| --- | --- | --- |
| Component A và B cùng GameObject | `GetComponent`/`TryGetComponent` để lấy reference; giới hạn việc `Awake` làm với trạng thái nội bộ. | B chưa được coi ready chỉ vì A tìm thấy reference. |
| Scene gameplay có Player, HUD, Camera | Bootstrap chứa serialized references, gọi `Initialize` theo thứ tự và công bố ready. | Thiếu link hoặc lỗi bước giữa phải được log rõ, không tiếp tục vận hành nửa chừng. |
| Spawn enemy từ prefab active | Factory tạo instance, truyền dependency; component không xử lý gameplay trong `OnEnable` trước injection. | `Awake`/`OnEnable` có thể chạy trước lời gọi `Initialize`. |
| Prefab inactive và kích hoạt sau | Factory dựng đối tượng inactive, truyền dependency rồi `SetActive(true)`; thiết kế `Initialize` không cần `Awake` chạy trước. | Khởi tạo hợp lệ cả khi root chưa active; đăng ký callback sau kích hoạt. |
| Object pool tái sử dụng | Phân biệt `Initialize` cho một lần tạo và `OnSpawn`/`OnDespawn` cho mỗi vòng dùng. | Không giữ tham chiếu session cũ, không đăng ký sự kiện trùng, reset vị trí/vật lý/trạng thái. |
| Nạp save/Addressables/backend | Đợi kết quả tải; có trạng thái Ready/Failed/Canceled; chỉ truyền dữ liệu cho consumer khi hợp lệ. | Không giả định `Start` chờ dữ liệu; xử lý scene bị hủy khi tác vụ còn chạy. |
| Nạp scene additive | Thành phần quản lý scene kích hoạt hoặc kết nối consumer khi session và phụ thuộc cross-scene đã sẵn sàng. | Không phụ thuộc vị trí scene trong danh sách hay thứ tự `Awake` ngẫu nhiên. |
| Thay scene và giải phóng | Hủy subscribe, dừng routine/tác vụ, hủy reference thuộc session đã kết thúc. | Không còn callback tới GameObject đã bị hủy hoặc dữ liệu cũ. |

Với đối tượng có vòng đời nhiều lần (ví dụ viên đạn dùng pooling), có thể dùng giao diện tường minh:

```csharp
public interface IPoolLifecycle
{
    void OnSpawn();
    void OnDespawn();
}
```

Factory/pool gọi `OnSpawn` sau khi cấp đủ dữ liệu của lần spawn; gọi `OnDespawn` trước khi trả về pool. Đặt tên method rõ ràng giúp phân biệt **khởi tạo một lần** và **khởi tạo lại theo phiên sử dụng**. Nếu object vẫn được dùng bởi callback đã đăng ký ở service khác, phải hủy đăng ký đúng lúc trả pool, ngay cả khi `OnDestroy` chưa xảy ra.

### Trạng thái và thông báo sẵn sàng

Đối với hệ thống dài hạn, một cờ boolean có thể chưa đủ. Một mô hình trạng thái đơn giản:

```text
NotInitialized
       |
       v
  Initializing ---- lỗi ----> Failed
       |
       v
     Ready
       |
       v
  ShuttingDown ----> Disposed
```

Consumer chỉ gọi API có yêu cầu khi trạng thái `Ready`. Nếu `Initialize` có bước thất bại, ghi nguyên nhân và xử lý retry/rollback theo luật dự án; đừng đặt cờ `Ready` ngay khi bắt đầu tải. Khi gọi bất đồng bộ kết thúc sau lúc scene đã bị unload, phải kiểm tra vòng đời/session hiện tại trước khi chạm vào component.

## 9. Phương pháp phát hiện và kiểm chứng lỗi thứ tự

### 9.1. Ghi dấu mốc có ý nghĩa

Khi cần debug, log tên GameObject, tên component, callback, frame, trạng thái ready và ID của phiên gameplay. Ghi log ở điểm **nhận dependency**, **khởi tạo xong**, **vận hành lần đầu**, **dọn dẹp**, và khi **gọi API trước ready**. Những thông tin này dễ hữu ích hơn một dãy log chung chung “Awake chạy”.

```csharp
Debug.Log(
    $"[{Time.frameCount}] Bootstrap ready={IsReady}",
    this);
```

Chỉ bật log chi tiết khi cần chẩn đoán; không để log mỗi frame trong bản phát hành vì có thể ảnh hưởng CPU và bộ nhớ. Dùng Profiler để xem các spike khi tạo prefab hoặc load asset; cảnh báo performance cần đo **trên thiết bị đích**, không chỉ Editor.

### 9.2. Ma trận kiểm thử

| Kịch bản | Thao tác | Điều kiện đạt |
| --- | --- | --- |
| Cold start scene | Vào Play Mode sau khi vừa mở project, không có trạng thái runtime cũ. | Không có consumer dùng dữ liệu trước `Initialize`; chuẩn bị thành công hoặc lỗi rõ ràng. |
| Bật/tắt component | Disable rồi enable HUD, nhân vật hoặc hệ thống phụ. | Không gọi API sai thời điểm, không đăng ký event trùng; UI/logic phục hồi phù hợp. |
| Spawn giữa game | `Instantiate` một prefab active trong lúc game đang chạy. | Không đọc session trong `OnEnable` trước injection; sau Initialize hành vi đúng. |
| Spawn prefab inactive | Tạo đối tượng inactive, khởi tạo, kích hoạt sau. | Không phụ thuộc `Awake` đã chạy; không bỏ sót bước gắn dependency. |
| Object pool | Spawn → despawn → spawn nhiều lần. | Reset đủ state và sự kiện; không nhận callback từ lượt spawn trước. |
| Scene additive / reload | Nạp scene phụ, unload, rồi nạp lại. | Liên kết/dọn dẹp session đúng; không còn reference tới scene cũ. |
| Async thành công/thất bại | Chủ động cho dữ liệu trả muộn hoặc giả lập lỗi tải. | Consumer đợi ready, xử lý lỗi và hủy đúng. |
| Editor Play liên tiếp | Play/Stop nhiều lần, thử Enter Play Mode Options nếu dự án sử dụng. | Không giữ state/static event từ lần Play cũ. |
| Player build | Build trên Android/iOS/PC hoặc thiết bị mục tiêu thực tế. | Không có lỗi chỉ xảy ra khi build, load hoặc dùng SDK native; hiệu năng trong ngân sách. |

Không cần đoán một thứ tự gọi “mong đợi” giữa các component độc lập trong test. Hãy kiểm tra **bất biến**: consumer không hoạt động trước ready, hệ thống chỉ initialized một lần trong mỗi session, dependency thiếu cho lỗi hữu ích và event không bị subscribe trùng.

## 10. Bài thực hành: xử lý một lỗi xuất hiện thất thường

**Tình huống:** Game 3D dùng Unity có prefab `Enemy`, scene `Arena`, `GameSession` và HUD. `GameSession.Awake` tạo danh sách kẻ địch; `Enemy.OnEnable` đăng ký vào danh sách này qua `GameSession.Instance`; `Hud.Start` đọc số lượng enemy. Khi chơi từ scene `Arena`, mọi thứ đôi khi hoạt động. Khi chuyển từ menu hoặc spawn enemy trong lúc tải scene, `Enemy.OnEnable` có thể gặp danh sách chưa có hoặc một singleton mới bị tạo ngầm. Tắt Domain Reload làm lỗi HUD nhận event lặp lại vào lần Play thứ hai.

**Yêu cầu:**

1. Chỉ ra **ba phụ thuộc thứ tự** và **một dạng khởi tạo ngầm** trong tình huống.
2. Đề xuất vị trí đặt thao tác tạo dữ liệu nội bộ, bước liên kết enemy vào session và bước bắt đầu gameplay.
3. Đề xuất cách thiết kế factory/pool để prefab `Enemy` không cần tự tìm singleton trong `OnEnable`.
4. Nêu cách dọn đăng ký event khi enemy được trả pool và xử lý static event giữa các lần Play.
5. Đưa ra ít nhất **bốn kịch bản thử** có thể tái hiện và đánh giá giải pháp.

### Gợi ý tự đối chiếu (chỉ xem sau khi làm bài)

**(1)** Các phụ thuộc: `Enemy.OnEnable` cần `GameSession` ready; HUD cần danh sách đã tạo và đã liên kết enemy; việc chuyển scene/spawn khác thời điểm thay đổi dữ liệu session. Khởi tạo ngầm là getter `GameSession.Instance` âm thầm tìm hoặc tạo session. Static event tồn tại qua lần Play khi không Domain Reload là phụ thuộc vòng đời khác cần xử lý.

**(2)** `GameSession` chuẩn bị dữ liệu nội bộ độc lập khi tạo hoặc trong phương thức initialize của session; một bootstrap/factory có trách nhiệm cấp session hợp lệ cho enemy, đăng ký enemy và khởi động gameplay khi mọi thành phần cần thiết đã ready. HUD đọc ảnh chụp trạng thái đầu tiên khi được liên kết, rồi theo dõi event mới.

**(3)** Factory tạo enemy, gọi `Initialize(session)` trước khi cho phép gameplay dùng nó; không đọc session trong `OnEnable` của prefab active. Với pool, truyền session ở `OnSpawn` và xóa ở `OnDespawn`; nếu prefab cần injection trước callback enable, chủ động giữ nó inactive đến lúc cấp xong dữ liệu.

**(4)** Hủy đăng ký ở bước despawn/disable thích hợp, không chờ đến lúc GameObject bị destroy. Với static event, dọn subscriber khi vòng đời kết thúc và reset state/sự kiện theo cơ chế Enter Play Mode đã chọn; kiểm tra không có người nghe bị nhân đôi.

**(5)** Test khởi động từ `Arena`, từ menu rồi chuyển vào `Arena`, spawn enemy khi đang tải, thử pool nhiều lượt, reload scene và Play/Stop liên tiếp với Domain Reload tắt. Kết quả đạt là không phát sinh lỗi trước ready và không có số lượng/event bị đếm trùng.

## 11. Checklist trước khi hoàn thành một hệ thống MonoBehaviour

- [ ] Đã chỉ rõ **ai sở hữu** mỗi dependency và đối tượng nào có trách nhiệm cấp reference.
- [ ] `Awake` không đòi trạng thái của một GameObject khác phải khởi tạo trước theo thứ tự không được bảo đảm.
- [ ] `OnEnable`/`OnDisable` an toàn khi chạy nhiều lần; không subscribe trùng hoặc giữ state của lần sử dụng cũ.
- [ ] Mọi API cần dữ liệu sẵn sàng đều kiểm tra hoặc được điều phối qua hợp đồng `Initialize`/`IsReady`.
- [ ] `Instantiate` prefab active không vô tình kích hoạt gameplay trước injection.
- [ ] Tải async và scene additive có đường xử lý thành công, lỗi, hủy và unload.
- [ ] Không dùng getter/property để lén tạo manager, nạp tài nguyên hoặc thực hiện tác vụ nặng.
- [ ] Nếu dùng Script Execution Order, lý do và giới hạn đã được ghi rõ, không che đậy phụ thuộc vòng.
- [ ] Đã cân nhắc static state khi Play liên tiếp, nhất là khi Domain Reload bị tắt.
- [ ] Đã thử bật/tắt, spawn, pool, load scene và player build trên nền tảng đích.

**Ghi nhớ:** Unity quản lý *thời điểm callback được gọi*; nhóm phát triển phải quản lý *thời điểm một hệ thống đủ dữ liệu và đúng vòng đời để được sử dụng*. Khi thể hiện sự phụ thuộc bằng reference, trạng thái sẵn sàng và bước khởi tạo có điều phối, code C# và `MonoBehaviour` ít lệ thuộc vào thứ tự gọi ngẫu nhiên và dễ bảo trì hơn khi game có nhiều scene, prefab và thiết bị phát hành.

## Tài liệu tham khảo

- [Unity Manual — Order of execution for event functions](https://docs.unity3d.com/Manual/ExecutionOrder.html): thứ tự các nhóm callback, các trường hợp có thể thay đổi theo phiên bản Editor.
- [Unity Scripting API — MonoBehaviour.Awake](https://docs.unity3d.com/ScriptReference/MonoBehaviour.Awake.html): ý nghĩa `Awake` và thứ tự giữa GameObject.
- [Unity Scripting API — MonoBehaviour.OnEnable](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnEnable.html): callback khi behaviour được enable.
- [Unity Scripting API — MonoBehaviour.Start](https://docs.unity3d.com/ScriptReference/MonoBehaviour.Start.html): điều kiện gọi `Start`.
- [Unity Scripting API — DefaultExecutionOrder](https://docs.unity3d.com/ScriptReference/DefaultExecutionOrder.html): khai báo ưu tiên callback bằng attribute.
- [Unity Manual — Script Execution Order settings](https://docs.unity3d.com/Manual/class-MonoManager.html): điều chỉnh thứ tự thực thi theo class trong dự án.
- [Unity Manual — Enter Play Mode Options](https://docs.unity3d.com/Manual/ConfigurableEnterPlayMode.html): tác động khi bỏ qua Domain Reload và Scene Reload trong Editor.

> Các bảo đảm chi tiết về callback, Enter Play Mode và API hỗ trợ có thể khác giữa các phiên bản Unity. Trước khi chuẩn hóa cách khởi tạo cho sản phẩm thật, hãy đối chiếu tài liệu đúng phiên bản Editor và kiểm tra trên scene, prefab và player build mà nhóm đang sử dụng.
