# Sử dụng object pooling cho đối tượng có vòng đời lặp lại

Trong một trò chơi Unity, đạn, hiệu ứng va chạm, kẻ địch xuất hiện theo đợt, thông báo sát thương và các phần tử giao diện có thể liên tục được **tạo → sử dụng → loại bỏ**. Nếu mỗi lần cần đều gọi `Instantiate` và khi xong lại `Destroy`, trò chơi có thể phát sinh chi phí cấp phát, khởi tạo Component, đăng ký/hủy callback và thu gom bộ nhớ. **Object pooling** giúp tái sử dụng những đối tượng đã tạo để giảm phần việc lặp lại đó.

Bài học thuộc chương **GameObject và Transform** của **GAME_UNITY**. Kỹ thuật này kết nối việc tổ chức Scene, GameObject và Prefab với mã C# trên `MonoBehaviour`, đồng thời có thể áp dụng cho hiệu ứng hình ảnh, âm thanh, đối tượng có vật lý hoặc UI. Hiệu quả cần được đo trong bối cảnh trò chơi thực tế, đặc biệt trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vòng đời **lấy từ pool (`Get`) → khởi tạo trạng thái → sử dụng → trả về pool (`Release`)** và phân biệt nó với `Instantiate`/`Destroy`.
- Nhận diện đối tượng phù hợp để pool, cùng chi phí đổi lại về bộ nhớ, quản lý trạng thái và độ phức tạp.
- Sử dụng `UnityEngine.Pool.ObjectPool<T>` để tái sử dụng một Prefab chứa `MonoBehaviour`.
- Tổ chức các đối tượng đang hoạt động và đối tượng đang nằm chờ; đặt lại `Transform`, vận tốc, thời gian sống và các trạng thái liên quan khi tái sử dụng.
- Tránh lỗi **trả về hai lần**, hủy trực tiếp đối tượng do pool quản lý, dùng lại trạng thái cũ hoặc lẫn quyền sở hữu khi Scene bị hủy.
- Kiểm thử bằng Hierarchy, Console và Profiler; biết các giới hạn của `defaultCapacity`, `maxSize` và việc prewarm.

## 2. Object pooling giải quyết vấn đề gì?

Giả sử một vũ khí bắn 5 viên đạn mỗi giây; mỗi viên tồn tại 2 giây. Nếu mỗi lần bắn tạo một GameObject từ Prefab và hết 2 giây thì hủy, một phút chơi có thể phát sinh khoảng **300 lần tạo và 300 lần hủy** (bỏ qua các viên còn tồn tại ở ranh giới thời gian). Với nhiều vũ khí, kẻ địch và hiệu ứng, các thao tác này có thể tập trung vào những khung hình không thuận lợi.

**Cách thông thường:**

```csharp
// Ví dụ ý tưởng, không phải hệ thống bắn hoàn chỉnh.
GameObject shot = Instantiate(projectilePrefab, spawnPosition, spawnRotation);
Destroy(shot, 2f);
```

**Cách dùng pool:** tạo sẵn hoặc tạo khi cần một tập đối tượng, cho mượn khi phát sinh đạn và nhận lại khi đạn hết vòng đời sử dụng. Khi cần bắn tiếp, pool ưu tiên trả về một instance đã được giữ lại.

```mermaid
flowchart LR
    A["Pool: đối tượng nhàn rỗi"] -->|"Get()"| B["Khởi tạo lại vị trí và trạng thái"]
    B --> C["Đang hoạt động trong Scene"]
    C -->|"Hết thời gian / trúng mục tiêu"| D["Reset + Release()"]
    D --> A
    E["Không có đối tượng nhàn rỗi"] -->|"createFunc"| B
    D -.->|"Pool đã đầy"| F["Hủy instance dư"]
```

**Object pooling không có nghĩa là không bao giờ `Instantiate` hay `Destroy`.** Pool vẫn có thể tạo instance khi nhu cầu tăng, và vẫn có thể hủy những instance vượt giới hạn lưu trữ hoặc khi pool kết thúc vòng đời.

### 2.1. Khi nào nên cân nhắc pooling?

| Tình huống | Pool có thể có ích? | Điều cần cân nhắc |
| --- | --- | --- |
| Đạn/laser/viên năng lượng xuất hiện liên tục | Thường có | Số lượng đồng thời, Collider/Rigidbody, trạng thái va chạm và thời gian sống. |
| ParticleSystem cho hiệu ứng trúng đòn | Thường có | Dừng/clear hệ hạt, callback báo hiệu hoàn thành, không trả khi hiệu ứng còn chạy. |
| Popup sát thương, thông báo UI ngắn hạn | Thường có | Reset text, animation, alpha, vị trí và sự kiện click. |
| Kẻ địch spawn theo các đợt liên tiếp | Có thể | HP, AI, đăng ký event, vật lý, animation, trạng thái chết và cơ chế reset phức tạp. |
| Âm thanh ngắn dùng nhiều AudioSource | Có thể | Dừng clip cũ, tránh cắt âm đang phát, quản lý số kênh tối đa. |
| Đối tượng chỉ xuất hiện một lần trong màn chơi | Thường ít lợi ích | Chi phí giữ sẵn instance có thể lớn hơn chi phí tạo/hủy một lần. |
| Asset lớn cần tải từ đĩa/mạng | Pool GameObject chưa đủ | Phân biệt tái sử dụng instance với cơ chế tải và quản lý Asset, chẳng hạn Addressables. |

Pooling có thể giảm giật khung hình do việc tạo/hủy liên tục, nhưng **giữ thêm đối tượng trong bộ nhớ**. Nếu đối tượng rất nặng hoặc hiếm khi tái sử dụng, pool lớn có thể làm tăng áp lực bộ nhớ, đặc biệt trên thiết bị di động.

## 3. Vòng đời và quyền sở hữu của một đối tượng trong pool

Hãy xem một Prefab đạn có Component `PooledProjectile`. Đối tượng được quản lý qua hai trạng thái chính:

1. **Inactive / available:** pool đang giữ instance để cho mượn; GameObject thường được `SetActive(false)`, không hiển thị và không chạy các callback hoạt động như `Update`.
2. **Active / in-use:** gameplay đang mượn instance; nó có vị trí, hướng bắn, tốc độ và thời gian sống của **lượt bắn hiện tại**.

Một instance chỉ nên thuộc **một pool** và mỗi lần mượn chỉ được **trả đúng một lần**. Khi đối tượng được trả, mã gameplay không nên tiếp tục điều khiển nó như một viên đạn đang bay. Nếu một callback cũ vẫn giữ tham chiếu tới đạn, callback đó phải được hủy hoặc có cơ chế xác minh lượt sử dụng hiện tại.

### 3.1. Khi nào là "hết vòng đời"?

Đối với đạn, những điều kiện phổ biến là:

- Đã bay quá `lifetime`.
- Va chạm mục tiêu hoặc chướng ngại vật.
- Ra khỏi vùng gameplay cần mô phỏng.
- Scene hoặc hệ thống sở hữu pool kết thúc.

Kết thúc **một lượt sử dụng** không đồng nghĩa kết thúc **vòng đời GameObject**: `Release` thường giữ GameObject để dùng lại. Chỉ khi pool quyết định loại bỏ instance, hoặc chủ sở hữu pool bị hủy, `Destroy` mới được dùng.

### 3.2. Vai trò của `OnEnable`, `OnDisable` và `OnDestroy`

Với GameObject được trả về pool bằng `SetActive(false)`:

- `OnDisable` sẽ chạy trên những `MonoBehaviour` đang enabled và active; phù hợp để **ngừng nhận input/event, dừng hiệu ứng phiên sử dụng hoặc hủy đăng ký callback**.
- `OnDestroy` **không chạy chỉ vì trả về pool**. Vì vậy đừng đặt bước reset mà mọi lần trả về đều cần vào `OnDestroy`.
- Khi tái kích hoạt bằng `SetActive(true)`, `OnEnable` chạy lại trên các Component phù hợp; `Awake` không được tự động gọi lại cho mỗi lượt mượn.

Quy tắc thực dụng: phần khởi tạo cần thiết **mỗi lần bắn** phải nằm trong một phương thức rõ ràng như `Launch`; phần reset **mỗi lần trả** nằm trong `ResetForPool` hoặc callback `actionOnRelease`. Các phương thức vòng đời Unity vẫn quan trọng nhưng không nên là nơi duy nhất chứa toàn bộ logic luân chuyển của pool.

## 4. Hiểu API `UnityEngine.Pool.ObjectPool<T>`

Trong các phiên bản Unity có namespace `UnityEngine.Pool` (ví dụ Unity 2021.3 LTS trở lên), bạn có thể dùng `ObjectPool<T>` thay vì tự viết `Queue<GameObject>` và toàn bộ logic quản lý.

```csharp
using UnityEngine.Pool;

// Pool sẽ quản lý các instance PooledProjectile.
ObjectPool<PooledProjectile> pool;
```

Đây là **class C# quản lý một tập đối tượng**, không phải Component tự gắn trực tiếp vào GameObject. Ta thường đặt biến pool trong một `MonoBehaviour` quản lý để gắn Prefab qua Inspector và xác định rõ thời điểm tạo/hủy.

| Thành phần | Ý nghĩa |
| --- | --- |
| `createFunc` | Tạo đối tượng mới khi pool không còn instance nhàn rỗi. Với Unity GameObject thường gọi `Instantiate`. |
| `actionOnGet` | Callback mỗi lần lấy một instance; có thể chuẩn bị các việc chung trước khi gameplay cấu hình riêng. |
| `actionOnRelease` | Callback khi instance được nhận lại và **được giữ trong pool**; thường tắt và reset. |
| `actionOnDestroy` | Callback khi instance được trả nhưng không giữ lại do vượt giới hạn, hoặc khi pool được clear/dispose. |
| `Get()` | Lấy instance nhàn rỗi hoặc tạo mới nếu không có. |
| `Release(item)` | Trả đối tượng đã mượn về pool. |
| `CountActive`, `CountInactive`, `CountAll` | Các số liệu pool quản lý để quan sát số đang mượn, đang giữ chờ và tổng số instance được theo dõi. |
| `Clear()` | Dọn các instance **đang nhàn rỗi** do pool giữ; không tự tìm và thu hồi những instance gameplay đang mượn. |

Ba cấu hình dễ nhầm:

- **`defaultCapacity`** là sức chứa ban đầu của cấu trúc lưu trữ nội bộ, **không tự khởi tạo sẵn** ngần ấy GameObject.
- **`maxSize`** giới hạn số instance **đang nhàn rỗi được giữ lại**. Nó **không giới hạn trực tiếp** số instance có thể đang active khi rất nhiều lần `Get` xảy ra cùng lúc.
- **`collectionCheck: true`** hỗ trợ phát hiện trường hợp trả trùng đối tượng khi dùng các phiên bản/API có hỗ trợ kiểm tra, đặc biệt trong Editor; đây không phải cơ chế quản lý toàn bộ vòng đời nghiệp vụ.

Muốn **prewarm** (tạo sẵn một số GameObject), hãy chủ động gọi `Get` nhiều lần **trước khi `Release`** từng instance về pool. Nếu vừa `Get` rồi `Release` ngay trong từng vòng lặp, bạn thường chỉ tái sử dụng **một** instance và không tạo đủ số lượng mong muốn.

## 5. Thiết kế ví dụ: pool đạn bay theo hướng cố định

Ví dụ thực hành sẽ gồm ba script:

| Script | Trách nhiệm |
| --- | --- |
| `PooledProjectile.cs` | Mô phỏng một viên đạn bay thẳng; ghi nhận tốc độ và thời gian sống; yêu cầu trả về pool khi hết thời gian. |
| `ProjectilePool.cs` | Sở hữu `ObjectPool<PooledProjectile>`, tạo Prefab, prewarm, giao/nhận instance và dọn khi kết thúc. |
| `AutoShooter.cs` | Tạo một lần bắn định kỳ bằng cách gọi `ProjectilePool.Spawn`; không biết pool lưu trữ instance bằng cách nào. |

**Giới hạn được chọn có chủ đích:** viên đạn trong ví dụ di chuyển bằng `Transform`, chưa có Rigidbody, Collider, sát thương hoặc đồ họa phức tạp. Nhờ đó có thể quan sát trực tiếp cơ chế tái sử dụng trước khi kết hợp với vật lý và gameplay.

```mermaid
classDiagram
    class AutoShooter {
        -ProjectilePool pool
        -Transform muzzle
        +Update()
    }
    class ProjectilePool {
        -ObjectPool~PooledProjectile~ pool
        -HashSet~PooledProjectile~ activeProjectiles
        +Spawn(position, direction)
        +Return(projectile)
    }
    class PooledProjectile {
        -ProjectilePool owner
        -Vector3 direction
        -float remainingTime
        +Launch(owner, direction, speed, lifetime)
        +ResetForPool()
        +Update()
    }
    AutoShooter --> ProjectilePool : Spawn
    ProjectilePool --> PooledProjectile : Get / Release
    PooledProjectile --> ProjectilePool : Return khi hết hạn
```

Đường trách nhiệm rõ ràng: **Shooter chỉ yêu cầu bắn; Pool quản lý vòng đời instance; Projectile chỉ quản lý trạng thái của lượt bay**. Đây là cách tách nhiệm vụ có thể mở rộng cho hiệu ứng, địch hoặc UI.

## 6. Thực hành bước 1 — tạo `PooledProjectile.cs`

Trong **Project**, tạo thư mục `Assets/Scripts` nếu chưa có. Tạo tệp `PooledProjectile.cs` với nội dung:

```csharp
using UnityEngine;

public sealed class PooledProjectile : MonoBehaviour
{
    private ProjectilePool owner;
    private Vector3 direction;
    private float speed;
    private float remainingTime;
    private bool flying;

    public void Launch(
        ProjectilePool newOwner,
        Vector3 newDirection,
        float newSpeed,
        float lifetimeSeconds)
    {
        owner = newOwner;
        direction = newDirection.normalized;
        speed = Mathf.Max(0f, newSpeed);
        remainingTime = Mathf.Max(0.01f, lifetimeSeconds);
        flying = true;
    }

    private void Update()
    {
        if (!flying)
        {
            return;
        }

        transform.position += direction * (speed * Time.deltaTime);
        remainingTime -= Time.deltaTime;

        if (remainingTime <= 0f)
        {
            // Chặn xử lý hết hạn lặp lại trước khi được pool thu hồi.
            flying = false;

            if (owner != null)
            {
                owner.Return(this);
            }
        }
    }

    public void ResetForPool()
    {
        flying = false;
        owner = null;
        direction = Vector3.zero;
        speed = 0f;
        remainingTime = 0f;
    }
}
```

Giải thích:

- `Launch` được gọi **mỗi lần** đạn được mượn, không phụ thuộc `Awake` hay `Start` đã chạy trước đó.
- `direction.normalized` bảo đảm tốc độ không phụ thuộc độ dài vector đầu vào; Pool sẽ chặn hướng có độ dài gần bằng 0.
- `Time.deltaTime` giúp khoảng dịch chuyển tính theo thời gian, giảm sự phụ thuộc trực tiếp vào số frame. Ví dụ này dùng `Transform.position` nên phù hợp với vật thể **không được mô phỏng bằng Rigidbody động**.
- `remainingTime` là thời gian sống **của lần bắn hiện tại**, phải đặt lại khi `Launch`.
- `ResetForPool` xóa dữ liệu lượt cũ để không phát sinh hành vi từ chủ sở hữu hoặc hướng bay trước đó.
- `owner.Return(this)` là cách trả về pool. **Không gọi `Destroy(gameObject)`** từ viên đạn khi hết thời gian sử dụng thông thường.

Trường `flying` giúp ngăn một viên đạn phát nhiều yêu cầu trả về từ cùng logic hết hạn. Nếu sau này có thêm va chạm, hãy cho mọi đường kết thúc của một lần sử dụng đi qua cùng cơ chế bảo vệ để tránh double-release.

## 7. Thực hành bước 2 — tạo `ProjectilePool.cs`

Đây là script quản lý pool. Nó dùng `ObjectPool<T>` của Unity, tạo sẵn một lượng instance, gắn đúng vị trí/hướng mỗi lần lấy và theo dõi những instance đang cho mượn.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;

public sealed class ProjectilePool : MonoBehaviour
{
    [Header("Prefab và sức chứa")]
    [SerializeField] private PooledProjectile projectilePrefab;
    [SerializeField, Min(0)] private int prewarmCount = 12;
    [SerializeField, Min(1)] private int maxInactive = 32;

    [Header("Thông số mỗi lượt bắn")]
    [SerializeField, Min(0.01f)] private float projectileSpeed = 7f;
    [SerializeField, Min(0.01f)] private float lifetimeSeconds = 2f;

    private ObjectPool<PooledProjectile> pool;
    private readonly HashSet<PooledProjectile> activeProjectiles =
        new HashSet<PooledProjectile>();

    private bool shuttingDown;

    private void Awake()
    {
        if (projectilePrefab == null)
        {
            Debug.LogError("ProjectilePool thiếu Projectile Prefab.", this);
            enabled = false;
            return;
        }

        int capacityLimit = Mathf.Max(1, maxInactive);
        int warmupCount = Mathf.Clamp(prewarmCount, 0, capacityLimit);

        pool = new ObjectPool<PooledProjectile>(
            createFunc: CreateProjectile,
            actionOnGet: OnGetProjectile,
            actionOnRelease: OnReleaseProjectile,
            actionOnDestroy: OnDestroyPooledProjectile,
            collectionCheck: true,
            defaultCapacity: Mathf.Max(1, warmupCount),
            maxSize: capacityLimit);

        // Giữ riêng tất cả instance trước khi Release để thật sự prewarm.
        var warmup = new List<PooledProjectile>(warmupCount);
        for (int i = 0; i < warmupCount; i++)
        {
            warmup.Add(pool.Get());
        }

        foreach (PooledProjectile projectile in warmup)
        {
            pool.Release(projectile);
        }
    }

    private PooledProjectile CreateProjectile()
    {
        PooledProjectile projectile = Instantiate(projectilePrefab, transform);
        projectile.gameObject.SetActive(false);
        return projectile;
    }

    private void OnGetProjectile(PooledProjectile projectile)
    {
        // Đạn đang bay dùng tọa độ thế giới, không di chuyển theo Pool Manager.
        projectile.transform.SetParent(null, true);
    }

    private void OnReleaseProjectile(PooledProjectile projectile)
    {
        projectile.gameObject.SetActive(false);
        projectile.ResetForPool();
        projectile.transform.SetParent(transform, false);
    }

    private void OnDestroyPooledProjectile(PooledProjectile projectile)
    {
        if (projectile == null)
        {
            return;
        }

        projectile.ResetForPool();
        Destroy(projectile.gameObject);
    }

    public PooledProjectile Spawn(Vector3 position, Vector3 worldDirection)
    {
        if (shuttingDown || pool == null)
        {
            return null;
        }

        if (worldDirection.sqrMagnitude < 0.000001f)
        {
            Debug.LogWarning("Hướng bắn phải khác vector zero.", this);
            return null;
        }

        Vector3 unitDirection = worldDirection.normalized;
        PooledProjectile projectile = pool.Get();

        projectile.transform.SetPositionAndRotation(
            position,
            Quaternion.FromToRotation(Vector3.forward, unitDirection));

        projectile.Launch(
            this, unitDirection, projectileSpeed, lifetimeSeconds);

        activeProjectiles.Add(projectile);
        projectile.gameObject.SetActive(true);

        return projectile;
    }

    public void Return(PooledProjectile projectile)
    {
        if (shuttingDown || pool == null || projectile == null)
        {
            return;
        }

        if (!activeProjectiles.Remove(projectile))
        {
            Debug.LogWarning(
                "Một Projectile đã trả hoặc không thuộc lượt mượn hiện tại.",
                this);
            return;
        }

        pool.Release(projectile);
    }

    [ContextMenu("Print Pool Counts")]
    private void PrintPoolCounts()
    {
        if (pool == null)
        {
            Debug.Log("Pool chưa được khởi tạo.", this);
            return;
        }

        Debug.Log(
            "Active=" + activeProjectiles.Count +
            ", Inactive=" + pool.CountInactive +
            ", All=" + pool.CountAll,
            this);
    }

    private void OnDestroy()
    {
        shuttingDown = true;

        // Get() đã giao những instance này cho gameplay; Clear không quản lý chúng.
        foreach (PooledProjectile projectile in activeProjectiles)
        {
            if (projectile != null)
            {
                Destroy(projectile.gameObject);
            }
        }

        activeProjectiles.Clear();

        // Clear chỉ xử lý các instance đang nhàn rỗi trong pool.
        if (pool != null)
        {
            pool.Clear();
        }
    }
}
```

### 7.1. Vì sao ví dụ tách `Get`, `Launch` và `SetActive(true)`?

Quy trình ở `Spawn`:

1. `pool.Get()` lấy một instance inactive hoặc tạo mới.
2. Đặt lại vị trí và hướng của `Transform` bằng **tọa độ thế giới**.
3. Gọi `Launch` để cấu hình owner, hướng, tốc độ và thời gian sống **trước khi chạy `Update`**.
4. Ghi nhận instance đang được mượn, sau đó `SetActive(true)`.

Nếu bạn bật GameObject trước rồi mới cấu hình, các callback `OnEnable` của những Component trên Prefab có thể chạy khi dữ liệu vẫn còn từ lượt trước. Thứ tự **reset/cấu hình → active** giúp tránh nhiều lỗi vòng đời.

`CreateProjectile` có gọi `SetActive(false)` sau `Instantiate`. Nếu Prefab gốc đang active, một số callback như `Awake` hoặc `OnEnable` có thể được Unity gọi trong quá trình Instantiate, trước lệnh tắt này. Vì vậy, các Component trên Prefab cũng phải chịu được lần khởi tạo đầu tiên khi chưa có dữ liệu bắn; với một Prefab dành riêng cho pool, có thể đặt trạng thái root inactive trong Prefab và để Pool chủ động bật khi giao cho gameplay.

### 7.2. Vì sao cần `HashSet` theo dõi đối tượng đang mượn?

`ObjectPool<T>` biết các instance đang nhàn rỗi, nhưng **không tự đi tìm** những GameObject đang được gameplay sử dụng khi manager kết thúc. `activeProjectiles` phục vụ hai mục đích:

- Chỉ chấp nhận một lần `Return` nếu instance thật sự đang được pool cho mượn.
- Khi Manager bị hủy, có thể dọn các đạn vẫn đang bay; sau đó `pool.Clear()` xử lý những đạn chưa được mượn.

Trong mã mẫu, tất cả việc mượn và trả đều đi qua `ProjectilePool`. Nếu một script khác tự ý gọi `Destroy(projectile.gameObject)` hoặc cất riêng `pool` để trực tiếp `Release`, theo dõi quyền sở hữu có thể sai. Hãy thống nhất quy tắc: **mọi viên đạn hoạt động đều quay lại đúng Pool Manager**.

### 7.3. Hiểu giới hạn và callback khi pool đầy

Giả sử `maxInactive = 32`:

- Khi 40 viên đạn đang bay, pool vẫn có thể đã tạo 40 instance vì `maxSize` **không giới hạn số đang hoạt động**.
- Khi 40 viên được trả và không còn ai mượn, pool giữ tối đa 32 instance nhàn rỗi; các instance dư có thể được đưa tới `actionOnDestroy` để hủy.
- `actionOnRelease` chỉ chạy cho instance thực sự được giữ lại. Vì vậy, mọi thao tác quan trọng trước khi hủy phải được xử lý ở `actionOnDestroy`, còn quy trình reset cho tái sử dụng thuộc `actionOnRelease`.

`collectionCheck` hỗ trợ phát hiện một số lỗi Release trùng, nhưng không thay thế được quy tắc sở hữu. `HashSet` trong ví dụ chặn yêu cầu trả lại lần thứ hai từ cùng script và giúp dọn các instance còn active khi Manager kết thúc.

## 8. Thực hành bước 3 — tạo `AutoShooter.cs`

Script này tự động bắn đạn để không phụ thuộc thiết lập Input System hoặc cách điều khiển thiết bị.

```csharp
using UnityEngine;

public sealed class AutoShooter : MonoBehaviour
{
    [SerializeField] private ProjectilePool projectilePool;
    [SerializeField] private Transform muzzle;
    [SerializeField, Min(0.05f)] private float fireInterval = 0.25f;

    private float nextFireTime;

    private void OnEnable()
    {
        nextFireTime = Time.time;
    }

    private void Update()
    {
        if (projectilePool == null || Time.time < nextFireTime)
        {
            return;
        }

        nextFireTime = Time.time + Mathf.Max(0.05f, fireInterval);

        Transform origin = muzzle != null ? muzzle : transform;
        projectilePool.Spawn(origin.position, origin.forward);
    }
}
```

`AutoShooter` chỉ biết **yêu cầu một lần bắn** qua `Spawn`. Mã này không gọi `Instantiate`, `Destroy` hay `Release`. Tách biệt trách nhiệm giúp bạn có thể chuyển cơ chế lấy đạn từ pool sang kiểu khác mà không phải sửa mọi vũ khí.

Nếu `muzzle` chưa được gán, script dùng Transform của chính GameObject gắn `AutoShooter`. Hướng bắn là trục **Z dương (forward)** của Transform được chọn.

## 9. Thực hành bước 4 — lắp Prefab và Scene trong Editor

### 9.1. Tạo Prefab đạn

1. Trong **Hierarchy**, tạo **GameObject > 3D Object > Sphere**; đổi tên thành `ProjectileVisual`.
2. Đặt **Scale = (0.2, 0.2, 0.2)**. Mục tiêu là một viên đạn nhỏ, dễ nhìn. Không cần gắn Rigidbody hoặc viết logic va chạm cho bài thực hành này.
3. **Add Component > PooledProjectile** lên Sphere. Nếu script chưa xuất hiện, xem lỗi biên dịch trong Console và bảo đảm tệp có tên `PooledProjectile.cs`.
4. Kéo Sphere từ Hierarchy vào thư mục `Assets/Prefabs` trong Project để tạo Prefab `ProjectileVisual.prefab`.
5. Xóa **instance Sphere trong Hierarchy** để Scene chỉ sinh các viên đạn qua Pool. Giữ nguyên Prefab Asset trong Project.

### 9.2. Tạo Pool Manager

1. Tạo một GameObject rỗng tên `ProjectilePoolRoot`, đặt Position/Rotation về 0 và Scale về (1, 1, 1).
2. Gắn Component `ProjectilePool`.
3. Kéo Prefab `ProjectileVisual` từ **Project** vào trường **Projectile Prefab** của Component.
4. Đặt **Prewarm Count = 12**, **Max Inactive = 32**, **Projectile Speed = 7**, **Lifetime Seconds = 2**.

Pool Manager dùng Transform của chính nó làm cha cho các đối tượng **nhàn rỗi**. Khi một viên đạn được mượn, `OnGetProjectile` đưa nó ra root của Scene với tọa độ thế giới; khi trả về, `OnReleaseProjectile` gắn nó trở lại dưới Pool Manager. Điều này giúp Hierarchy thể hiện tương đối rõ đối tượng nào đang bay và đối tượng nào đang chờ.

### 9.3. Tạo Auto Shooter

1. Tạo GameObject rỗng `ShootingOrigin` với **Position = (0, 0, 0)** và **Rotation = (0, 0, 0)**.
2. Gắn `AutoShooter` vào nó.
3. Kéo `ProjectilePoolRoot` vào trường **Projectile Pool**; để trống trường **Muzzle** hoặc tạo GameObject con `Muzzle` tại vị trí cần bắn.
4. Đặt **Fire Interval = 0.25**. Với hướng forward mặc định, đạn bay dọc trục **Z dương**.
5. Bảo đảm Main Camera nhìn được khu vực bắn: trong Scene, ví dụ đặt Camera ở khoảng `(0, 2, -8)` rồi chỉnh hướng về phía khu vực đạn bay. Có thể dùng Game view để tinh chỉnh.
6. Lưu Scene ở **Edit Mode** vào `Assets/Scenes/ObjectPoolingPractice.unity` (tạo thư mục nếu cần).

Sơ đồ tổ chức sau khi chuẩn bị:

```text
Project
└── Assets
    ├── Prefabs
    │   └── ProjectileVisual.prefab  (chứa PooledProjectile)
    ├── Scripts
    │   ├── PooledProjectile.cs
    │   ├── ProjectilePool.cs
    │   └── AutoShooter.cs
    └── Scenes
        └── ObjectPoolingPractice.unity

Hierarchy (Edit Mode)
├── Main Camera
├── Directional Light
├── ProjectilePoolRoot          (ProjectilePool)
└── ShootingOrigin              (AutoShooter)
```

Các tên GameObject hoặc thành phần Camera/Light có thể khác tùy template Scene; hai GameObject `ProjectilePoolRoot` và `ShootingOrigin` cùng Prefab/script được cấu hình đúng mới là phần cốt lõi của bài.

## 10. Thực hành bước 5 — chạy và xác minh vòng đời

1. Nhấn **Play**. `ProjectilePool.Awake` tạo sẵn 12 viên. Các viên đạn nhàn rỗi ban đầu nằm inactive dưới `ProjectilePoolRoot`; `AutoShooter` phát đạn định kỳ.
2. Quan sát Game view để thấy các Sphere di chuyển theo forward. Mở rộng `ProjectilePoolRoot` trong Hierarchy để nhìn những instance đang chờ.
3. Trong **Inspector** của `ProjectilePoolRoot`, mở menu ngữ cảnh của Component `ProjectilePool` và chọn **Print Pool Counts** khi đang Play. Mở **Console** để đọc một thông báo như `Active=8, Inactive=4, All=12`. **Con số thực tế thay đổi theo thời điểm**, không cố định bằng ví dụ.
4. Chờ đạn đến cuối thời gian sống. Các viên được trả về pool: chúng bị tắt, reset và gắn lại dưới `ProjectilePoolRoot`. Khi có lượt bắn mới, Pool lấy lại một instance nhàn rỗi.
5. Trong Play Mode, tắt ô **Enabled** của `AutoShooter`. Sau khoảng thời gian sống lớn nhất của các viên còn bay, Pool sẽ không còn đạn active và các instance trở về trạng thái chờ. Bật lại AutoShooter để kiểm tra các instance được mượn tiếp.
6. Dừng Play. Chỉnh **Prewarm Count = 0** ở **Edit Mode**, lưu rồi chạy lại. Pool bắt đầu không có đạn nhàn rỗi; mỗi khi cần mà Pool chưa có instance trả về, `createFunc` tạo mới. Điều này minh họa prewarm là hành động tạo sẵn, không phải cùng nghĩa với `defaultCapacity`.
7. Dừng Play. Đổi về **Prewarm Count = 12** và lưu Scene.

**Kỳ vọng trong thử nghiệm:** khi số đạn đang bay đạt trạng thái tương đối ổn định, nhiều lần bắn tiếp theo sẽ **tái sử dụng những instance cũ**. Không cần khẳng định chính xác luôn có 8 viên bay tại mọi frame: số lượng phụ thuộc thời điểm phát, frame rate và cách Unity xử lý lượt cập nhật.

### 10.1. Tự kiểm tra bằng thay đổi thông số

Thử các cấu hình độc lập, khôi phục trạng thái Edit Mode trước mỗi lần:

| Thay đổi | Điều cần quan sát |
| --- | --- |
| Giảm `Fire Interval` từ 0.25 xuống 0.05 giây. | Nhiều đạn hoạt động đồng thời hơn; Pool có thể tạo thêm instance nếu 12 viên prewarm không đủ. |
| Tăng `Lifetime Seconds` từ 2 lên 5. | Mỗi đạn giữ trạng thái active lâu hơn; số instance cần có ở cùng tốc độ bắn tăng. |
| Đặt `Max Inactive = 4` và `Prewarm Count = 12`. | Mã mẫu kẹp số prewarm vào giới hạn lưu trữ, nên chỉ tạo sẵn tối đa 4. Các instance trả về vượt 4 có thể bị hủy. |
| Tắt `ShootingOrigin` trong Hierarchy. | Shooter ngừng tạo lượt bắn mới; đạn đang bay được tách khỏi Shooter nên vẫn chạy và quay về pool theo thời gian sống. |
| Xóa `ProjectilePoolRoot` trong Play Mode. | Pool Manager dọn cả instance đang mượn và nhàn rỗi của nó; Shooter không còn Pool hợp lệ để tạo đạn. |

Khi hoàn thành, dừng Play Mode và lưu lại cấu hình muốn giữ. Các thay đổi Inspector trong lúc Play **thường bị khôi phục** khi thoát Play Mode.

## 11. Reset đầy đủ khi đối tượng phức tạp hơn

Trong bài thực hành, `PooledProjectile.ResetForPool` chỉ cần xóa hướng, tốc độ, timer và owner. Với GameObject thực tế, **SetActive(false) chưa đủ**: nhiều Component có trạng thái sẽ còn đó khi bật lại.

| Loại trạng thái | Khi mượn / trước khi bật | Khi trả về pool |
| --- | --- | --- |
| **Transform** | Gán `position`, `rotation`, scale và parent phù hợp với lượt mới. | Chuyển về container; reset nếu gameplay dựa vào scale/local transform mặc định. |
| **Rigidbody** | Đặt lại vận tốc, tốc độ góc, trạng thái kinematic/sleep cần thiết; cấu hình va chạm hợp lý. | Ngừng vận động và bỏ lực/logic tồn đọng theo quy tắc vật lý; không điều khiển Rigidbody động bằng Transform mỗi frame. |
| **Collider** | Bật và cấu hình hitbox đúng; không cho callback cũ xử lý khi chưa khởi tạo. | Tắt hoặc khóa xử lý va chạm nếu cần. |
| **TrailRenderer** | Bỏ vệt cũ trước khi cho đạn xuất hiện ở vị trí mới. | Có thể gọi `Clear()` vào thời điểm phù hợp, tránh nối vệt qua hai lượt sử dụng. |
| **ParticleSystem** | `Clear`/`Play` khi bắt đầu hiệu ứng mới nếu cần. | `Stop` và `Clear` theo chính sách hiệu ứng. |
| **AudioSource** | Gán clip/volume và phát âm đúng lượt sử dụng. | `Stop` nếu không muốn âm cũ tiếp tục; cân nhắc thời điểm trả đối tượng để không cắt âm quá sớm. |
| **Animator / AI** | Khôi phục trạng thái animation, HP, mục tiêu và máy trạng thái cần thiết. | Hủy logic phiên cũ, reset cờ, timer và event. |
| **UI** | Gán text, icon, alpha, vị trí và sự kiện click cho thông báo mới. | Bỏ callback và dữ liệu liên kết lượt cũ để tránh thao tác nhầm. |

Khi thêm Rigidbody, hãy tách **logic vật lý** sang `FixedUpdate` và dùng API Rigidbody phù hợp với phiên bản Unity, cấu hình mô phỏng và mục đích chuyển động. Đoạn code đạn bay bằng `Transform.position` hiện tại dành cho ví dụ **không dùng Rigidbody động**.

### 11.1. Vì sao không tự `Release` bên trong `OnDisable`?

Mẫu gây rủi ro:

```csharp
private void OnDisable()
{
    owner.Return(this);
}
```

Trong `OnReleaseProjectile`, Pool gọi `gameObject.SetActive(false)`. Điều này lại kích hoạt `OnDisable`, khiến `Return` có thể bị gọi **thêm lần nữa** trong quá trình Release hiện tại. Tùy đường thực thi, nó dẫn đến double-release hoặc chuỗi callback khó kiểm soát.

Hãy dùng sự kiện gameplay có chủ đích (hết thời gian, trúng mục tiêu, hiệu ứng hoàn tất) để gọi `Return`. `OnDisable` chỉ làm công việc dọn callback/tác vụ cần thiết và **không coi mọi lần bị tắt là yêu cầu trả pool mới**.

### 11.2. Callback đến muộn từ lần sử dụng trước

Đối tượng pooled có thể được dùng lại trước khi một callback bất đồng bộ hoặc timer bên ngoài chạy xong. Khi đó callback cũ có thể vô tình thay đổi trạng thái của **lượt sử dụng mới**.

Các cách phòng tránh:

- Hủy đăng ký event, dừng coroutine/timer hoặc phát tín hiệu cancellation khi kết thúc lượt trước.
- Nếu một callback không thể hủy an toàn, lưu **mã phiên sử dụng (generation id)** và kiểm tra mã đó khi callback chạy. Callback chỉ được tác động nếu mã vẫn trùng phiên hiện tại.
- Không giữ tham chiếu lâu tới một viên đạn đã trả về pool rồi sau đó tự ý `Destroy` hoặc đổi Transform của nó.

Đây là lỗi khó thấy ở giao diện, âm thanh hoặc hiệu ứng mạng vì đối tượng đã hoạt động lại trông vẫn hợp lệ, nhưng dữ liệu đi kèm có thể thuộc về một lượt cũ.

## 12. Khi kết thúc Scene hoặc Pool Manager bị hủy

Quyền sở hữu phải rõ ràng:

- **Pool Manager** tạo các instance và quyết định cách trả/dọn; các script gameplay chỉ mượn qua API.
- **Đạn active** đang nằm ngoài container và không nằm trong danh sách idle. Vì vậy khi Manager bị hủy, ví dụ dùng `activeProjectiles` để hủy từng GameObject active còn lại.
- **Đạn idle** đang nằm trong `ObjectPool<T>`; `pool.Clear()` gọi callback dọn để hủy phần còn lại.
- **Prefab Asset gốc trong Project** không bị hủy bởi việc dọn instance trong Scene. Đừng nhầm instance được `Instantiate` với Prefab Asset.

Không nên gọi `Release` trên những instance đang bị hủy cùng Scene chỉ để "đưa chúng về pool": pool cũng đang kết thúc, nên cần đi theo đường **dọn**. Cờ `shuttingDown` trong ví dụ chặn thao tác trả tiếp khi Manager đang đóng.

Nếu Pool Manager dùng `DontDestroyOnLoad` để sống qua nhiều Scene, cần quyết định instance nào cũng được giữ qua Scene và cách khởi tạo lại tham chiếu. Với đạn đang bay như ví dụ, thường dễ quản lý hơn khi Pool Manager **thuộc một Scene cụ thể** và được dọn cùng Scene đó.

## 13. Đo hiệu quả thay vì giả định

Object pooling nhằm cải thiện độ ổn định khung hình trong tình huống phù hợp, nhưng việc khởi tạo trước cũng có chi phí và giữ bộ nhớ lâu hơn.

### 13.1. Thiết kế phép so sánh

1. Chuẩn bị hai kịch bản dùng **cùng Prefab, tốc độ bắn, thời gian sống và điều kiện Scene**:
   - **A:** tạo bằng `Instantiate`, kết thúc bằng `Destroy`.
   - **B:** lấy/trả bằng `ObjectPool<T>`.
2. Chạy đủ lâu để quan sát trạng thái ổn định; tách chi phí **prewarm ban đầu** khỏi chi phí khung hình khi gameplay hoạt động.
3. Dùng **Profiler > CPU Usage** và mục quan sát cấp phát như **GC Alloc** để tìm các đợt cấp phát hoặc chi phí tạo/hủy. Quan sát cả frame time, không chỉ FPS trung bình.
4. Dùng công cụ Memory Profiler khi có để đánh giá số instance giữ lại, Texture/Mesh/Material và tổng bộ nhớ.
5. Lặp thử trên bản build hoặc **thiết bị đích**: kết quả trong Editor có thể khác rõ rệt do overhead của Editor và trình biên dịch/runtime.

### 13.2. Những điều cần cân bằng

| Mục tiêu | Cách tiếp cận |
| --- | --- |
| Giảm đỉnh chi phí tạo khi trận chiến bắt đầu | Prewarm một lượng instance dựa trên nhu cầu thường gặp, có thể chia nhiều bước nếu cần. |
| Tránh giữ quá nhiều đối tượng nhàn rỗi | Chọn `maxSize` theo ngân sách bộ nhớ, dọn pool tại mốc phù hợp. |
| Tránh tạo nhiều instance mới khi cao điểm | Ước lượng **số active đồng thời**, theo dõi `CountActive`/`CountInactive` và điều chỉnh. |
| Tránh callback/tác vụ lặp | Reset trạng thái, hủy đăng ký event, thống nhất một đường Return. |
| Tránh chi phí reset lớn | Chỉ pool các đối tượng có chi phí tạo/hủy đáng kể so với chi phí reset. |

**Ước lượng đơn giản:** nếu tốc độ spawn ổn định là `r` đối tượng/giây và một đối tượng hoạt động trung bình `t` giây, số đối tượng hoạt động đồng thời thường ở mức xấp xỉ `r × t` trong điều kiện đều. Ví dụ `r = 5` viên/giây, `t = 2` giây cho khoảng **10 viên đang bay** ở trạng thái ổn định. Cần dự phòng theo đỉnh bắn thực tế, vì phát theo đợt hoặc kéo dài thời gian sống có thể khiến số active tăng cao hơn dự đoán đơn giản.

Khi `r` và `t` biến thiên lớn, quan sát dữ liệu thực tế quan trọng hơn dùng một công thức duy nhất để quyết định pool size.

## 14. Chẩn đoán vấn đề thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Đạn mới xuất hiện ở vị trí/hướng của viên trước | Không reset Transform khi lấy từ pool. | Gán lại position/rotation/scale cần thiết trước `SetActive(true)`. |
| Đạn vừa bật đã hết thời gian sống | Timer chưa được khởi tạo lại mỗi lượt. | Gán lại `remainingTime` trong `Launch`. |
| Đạn bay có vệt dài nối hai vị trí | `TrailRenderer` giữ vệt cũ. | `Clear()` đúng thời điểm trước khi hiện lại. |
| Một viên bị trả nhiều lần hoặc pool báo lỗi Release | Nhiều callback cùng xử lý trúng đích/hết hạn, hoặc `OnDisable` tự gọi Return. | Một đường trả về có kiểm tra, cờ trạng thái và theo dõi quyền sở hữu. |
| Trong Play, số GameObject tăng liên tục | Nhu cầu active tăng, đạn chưa trả, hoặc lifetime/callback lỗi. | Kiểm tra `Return`, thời gian sống và trạng thái active; theo dõi số active/inactive. |
| Nhiều viên được tạo dù đã đặt `defaultCapacity = 100` | `defaultCapacity` chỉ là dung lượng lưu trữ khởi đầu, không prewarm. | Tạo trước bằng nhiều `Get` rồi `Release` các instance. |
| Dừng Play hoặc đổi Scene thấy lỗi tham chiếu | Callback/timer cũ còn trỏ đối tượng đã hủy; quyền sở hữu pool không nhất quán. | Hủy callback/tác vụ khi trả, dọn active + idle khi Pool Manager kết thúc. |
| Pool giữ nhiều bộ nhớ sau khi ngừng bắn | `maxSize` quá lớn hoặc Pool sống qua nhiều Scene. | Điều chỉnh số idle tối đa, chủ động Clear tại thời điểm an toàn. |
| Pool không nhanh hơn `Instantiate`/`Destroy` | Đối tượng rất nhẹ, số lần spawn ít, reset nặng hoặc thử nghiệm chưa tương đương. | So sánh bằng Profiler dưới cùng tải và trên thiết bị đích. |
| Gọi `Destroy` trực tiếp lên đạn rồi số liệu Pool sai | Bỏ qua API `Return` nên danh sách active vẫn giữ tham chiếu cũ. | Chỉ trả qua Pool Manager; việc dọn thực sự do Pool quản lý. |
| Không thấy namespace `UnityEngine.Pool` | Phiên bản Unity không có API tương ứng hoặc project đang dùng cấu hình không hỗ trợ. | Dùng phiên bản Unity có hỗ trợ, hoặc triển khai queue-based pool phù hợp với dự án. |

## 15. Bài luyện tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Hiểu quy trình

Một viên đạn mới được bắn khi pool đã có 10 instance inactive. Hãy mô tả các bước từ `Get()` tới lúc viên đạn hết thời gian sống và quay về trạng thái inactive. Điều gì khác so với `Instantiate` mỗi lần bắn?

### Bài 2 — Ước lượng số active

Một hệ thống bắn **8 viên/giây**, mỗi viên tồn tại trung bình **3 giây** và tốc độ bắn đều. Ước lượng số viên active ở trạng thái ổn định. Đây có phải số instance tối đa pool phải cho phép đang active trong mọi tình huống không?

### Bài 3 — Phân biệt cấu hình

Giải thích sự khác nhau giữa:

1. `defaultCapacity = 20`.
2. `prewarmCount = 20`.
3. `maxSize = 20`.

Nếu có 30 viên cùng bay, `maxSize = 20` có ngăn viên thứ 21 được tạo không?

### Bài 4 — Phát hiện double-release

Bạn bổ sung `OnTriggerEnter` để trả viên đạn khi va chạm, nhưng vẫn giữ cơ chế trả khi hết thời gian. Cả hai đường có thể chạy gần nhau. Hãy đề xuất cách tổ chức một phương thức kết thúc lượt bắn để chỉ trả về một lần. Vì sao không nên tự `Return` trong `OnDisable`?

### Bài 5 — Reset state

Một Prefab địch có HP, Rigidbody, hiệu ứng cháy, animation và danh sách event từ AI. Đối tượng được trả về pool sau khi chết. Kể ít nhất bốn trạng thái cần xem xét trước khi tái sử dụng và đề xuất nơi đặt logic khởi tạo/cleanup.

### Bài 6 — Kết thúc Scene

Pool có 12 viên đang active và 15 viên inactive. Scene chứa Pool Manager bị unload. Nếu chỉ gọi `pool.Clear()`, nhóm nào chưa được xử lý? Pool Manager cần quản lý nhóm đó như thế nào?

### Bài 7 — Đánh giá hiệu năng

Hai phiên bản trò chơi có cùng số đạn bắn, một phiên bản dùng `Instantiate`/`Destroy`, một phiên bản dùng pooling. Hãy nêu các chỉ số và điều kiện cần giữ giống nhau khi so sánh; vì sao không thể kết luận pooling tốt hơn chỉ vì nó ít gọi `Instantiate` hơn?

### Tự đối chiếu

1. **Bài 1:** Lấy instance nhàn rỗi với `Get`, cấu hình lại Transform và trạng thái, bật GameObject, dùng trong gameplay; hết lifetime thì gọi Return/`Release`, tắt và reset để lưu trong pool. Thường tái sử dụng instance thay vì tạo/hủy mỗi lượt.
2. **Bài 2:** Xấp xỉ `8 × 3 = 24` viên active với tốc độ đều và thời gian sống ổn định. Đây chỉ là ước lượng; đợt bắn cao điểm, va chạm và thay đổi lifetime khiến số đồng thời biến đổi.
3. **Bài 3:** `defaultCapacity` chuẩn bị sức chứa cấu trúc lưu trữ, `prewarmCount` do mã chủ động tạo sẵn, `maxSize` giới hạn số inactive được giữ. `maxSize = 20` không cản 30 viên cùng active nếu gameplay gọi Get đủ nhiều.
4. **Bài 4:** Gom mọi nguyên nhân kết thúc vào `FinishUse` có cờ như `flying`/`returned`, kiểm tra một lần rồi gọi owner.Return. `OnDisable` có thể được kích hoạt do chính Release đang `SetActive(false)`, nên tự Return trong đó dễ lặp.
5. **Bài 5:** Reset HP, vận tốc/tốc độ góc, trạng thái AI, animation, ParticleSystem và event; áp dụng cleanup khi trả về, cấu hình lượt mới khi lấy. Các tài nguyên sở hữu lâu dài chỉ dọn khi thực sự kết thúc vòng đời instance.
6. **Bài 6:** `Clear` chỉ xử lý 15 instance đang inactive, còn 12 đang active do gameplay mượn. Pool Manager phải theo dõi chúng rồi dọn riêng khi kết thúc vòng đời.
7. **Bài 7:** So sánh thời gian CPU/frame time, GC Alloc, số spike, bộ nhớ, lượng instance và hành vi thực tế trong cùng Scene, cùng tải, cùng Prefab trên build/thiết bị tương đương. Pool có chi phí prewarm, reset và giữ bộ nhớ, nên phải đo cả chi phí đổi lại.

## 16. Ghi nhớ và vận dụng

Object pooling biến vòng đời **"tạo rồi hủy mỗi lần"** thành **"mượn → dùng → reset → trả"**. Nó phù hợp với những GameObject có vòng đời sử dụng ngắn nhưng lặp đi lặp lại, chẳng hạn đạn, hiệu ứng, popup UI hoặc kẻ địch xuất hiện theo đợt.

Khi triển khai trong Unity, hãy nhớ:

- Chọn rõ **chủ sở hữu pool**, và chỉ cho gameplay mượn/trả qua API kiểm soát.
- Reset **mọi dữ liệu thuộc lượt sử dụng**, không chỉ `SetActive(false)`.
- Phân biệt **đối tượng đang active** với **đối tượng nhàn rỗi** và dọn cả hai nhóm khi pool kết thúc.
- Hiểu **`defaultCapacity` không tạo sẵn**, **`maxSize` không giới hạn trực tiếp số active**, và **`Get` có thể tạo thêm instance** khi cần.
- Dựa vào **Profiler và thiết bị đích** để chọn kích thước pool phù hợp, thay vì giả định pooling luôn tiết kiệm CPU và bộ nhớ.

Với nền tảng GameObject, Transform, Prefab, C# và `MonoBehaviour`, bạn có thể mở rộng ví dụ sang đạn dùng Rigidbody, ParticleSystem, AudioSource, kẻ địch có AI hoặc UI tái sử dụng. Khi đó, chất lượng của cơ chế **reset trạng thái và quản lý quyền sở hữu** quan trọng không kém việc giảm số lần `Instantiate` và `Destroy`.
