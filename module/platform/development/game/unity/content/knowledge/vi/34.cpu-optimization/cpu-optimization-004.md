# Tối ưu Instantiate, Destroy và vòng đời bằng object pool trong Unity

Trong một game bắn súng, mỗi giây có hàng chục viên đạn, mảnh vỡ và hiệu ứng trúng đích xuất hiện rồi biến mất. Cách dễ viết nhất là gọi `Instantiate` khi bắn và `Destroy` khi đạn hết thời gian sống. Cách đó **không tự động sai**; vấn đề xuất hiện khi số lần tạo/hủy trong một khung hình làm tăng thời gian CPU, thay đổi bộ nhớ và gây các đợt giật hình. **Object pooling** chuyển một phần chi phí tạo object sang thời điểm chuẩn bị, tái sử dụng instance và kiểm soát số lượng tồn tại.

Bài thuộc chương **Tối ưu CPU** của **GAME_UNITY**, trong quy trình phát triển/phát hành game bằng Unity với Scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ví dụ tập trung vào **projectile 3D**, nhưng cùng nguyên tắc có thể áp dụng cho hiệu ứng, âm thanh một lần hoặc đối tượng UI được tạo nhiều lần. Trọng tâm không phải “pool mọi thứ”, mà là **đo đúng nút thắt, thiết kế vòng đời an toàn và chứng minh cải thiện bằng dữ liệu**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chi phí của `Instantiate/Destroy`, cấp phát bộ nhớ managed, đối tượng native Unity và hoạt động garbage collection (GC).
2. Xác định loại object nào phù hợp pooling, loại nào chỉ nên tạo/hủy bình thường.
3. Giải thích vòng đời `Awake`, `OnEnable`, `Start`, `OnDisable`, `OnDestroy` và sự khác biệt giữa **disable để tái sử dụng** với **Destroy thật**.
4. Dùng `UnityEngine.Pool.ObjectPool<T>`, callback tạo/lấy/trả/hủy, `CountActive` và `CountInactive`.
5. Prewarm đúng cách, ngăn **double release**, reset biến trạng thái/Trail/Physics và đặt quy tắc khi pool đạt giới hạn hoạt động.
6. Tính ngân sách số instance từ **tốc độ spawn × thời gian sống** và kiểm tra bằng NUnit EditMode.
7. Viết PlayMode test tái sử dụng instance, không giữ trạng thái cũ và dọn pool khi chuyển Scene.
8. So sánh A/B trên Player build bằng **CPU Profiler, GC Alloc, frame-time percentile và bộ nhớ** thay vì chỉ nhìn FPS trung bình.

## 2. Khi nào `Instantiate`/`Destroy` trở thành vấn đề?

Mỗi GameObject không chỉ là một đối tượng C# nhỏ. Một prefab có thể chứa Transform, Renderer, Collider, Rigidbody, MonoBehaviour, tài nguyên được tham chiếu và các đăng ký vào hệ thống nội bộ. Unity phải dựng hoặc giải phóng các phần liên quan khi tạo/hủy.

| Hoạt động | Việc có thể phát sinh | Điều cần kiểm |
| --- | --- | --- |
| `Instantiate(prefab)` | Tạo bản sao native/managed, khởi tạo component, liên kết parent/transform và chạy lifecycle callbacks theo trạng thái active. | CPU spike, allocations, số component trên prefab, chi phí `Awake/OnEnable`. |
| `Destroy(gameObject)` | Đánh dấu hủy, gọi cleanup lifecycle và giải phóng đối tượng khi Unity xử lý hủy. | Phân phối frame time, references mồ côi, asset/native memory. |
| `SetActive(false)` | Ngừng hoạt động các component phù hợp và phát `OnDisable` khi trạng thái trong hierarchy đổi. | Không giải phóng object để có thể dùng lại; chi phí enable/disable vẫn có. |
| `SetActive(true)` | Khôi phục activeInHierarchy, phát `OnEnable` cho component enabled. | Reset/đăng ký sự kiện; render/physics cost khi trở lại Scene. |
| Pool `Get/Release` | Lấy và trả object đã tồn tại, chạy callback của pool. | Giảm tạo/hủy lặp nhưng vẫn có reset, activation, memory và bookkeeping. |

**Không có công thức “pool luôn nhanh hơn”.** Nếu chỉ tạo một boss ở đầu level và hủy ở cuối level, pool giữ cả boss inactive trong bộ nhớ có thể vô ích. Nếu một số prefab lớn cần dựng rất nhiều lần trong giao tranh, pool thường đáng thử **sau khi đo**.

### 2.1. Managed GC không phải toàn bộ chi phí

Object Unity kết hợp **wrapper C# managed** và phần engine/native. Cấp phát managed tạo áp lực lên garbage collector, nhưng CPU cost của `Instantiate` còn có phần native, đăng ký Renderer/Collider và callback người lập trình. Ngược lại, `Destroy` không đồng nghĩa “GC chạy ngay lập tức” hoặc “texture được unload tức khắc”.

Không nên gọi `GC.Collect()` khi mỗi đợt đạn kết thúc để “giảm lag”: việc ép thu gom có thể tạo spike lớn hơn. Hướng đúng là **giảm allocations và vòng đời không cần thiết**, sau đó xem GC/Profiler theo thiết bị.

### 2.2. Các dấu hiệu đáng đo

- `CPU Usage > Timeline` cho thấy spike tại `Instantiate`, `Destroy`, `GameObject.Activate` hoặc callbacks liên quan.
- `GC Alloc` tăng theo số lần bắn (đôi khi do `string`/LINQ/logging trong code bắn, **không nhất thiết do Instantiate**).
- `GC.Collect` hoặc tương đương xuất hiện trong frame đang chơi, gây đột biến frametime.
- Số GameObject/Component tăng liên tục sau khi trận đấu kết thúc: có thể bị **rò instance hoặc không trả pool**.
- Hệ physics/render chiếm phần lớn CPU/GPU khi có nhiều object **đang hoạt động**: pool không giảm chi phí update của những object còn đang bay.

## 3. Chọn đối tượng nào đáng dùng pool

| Đối tượng | Quyết định thường hợp lý | Lý do |
| --- | --- | --- |
| Đạn, vỏ đạn, hit VFX lặp nhiều | **Ứng viên tốt** | Sinh/hủy thường xuyên và vòng đời ngắn. |
| Âm SFX 3D theo vị trí | **Ứng viên tốt** | Giảm tạo emitter nhưng phải trả sau khi âm/effect-tail hoàn tất. |
| Popup sát thương hoặc phần tử UI tạm | **Có thể pool** | Nếu tạo/hủy dày và reset đúng state/layout. |
| Enemy xuất hiện theo wave | **Cân nhắc** | Reset AI, HP, Collider, loot, quest và event khó hơn đạn. |
| Boss một lần trong level | **Thường không cần** | Tần suất thấp, memory giữ lại có thể lớn. |
| Scene nguyên vẹn hoặc service sống suốt game | **Không nên pool bằng mặc định** | Chúng có lifecycle và quyền sở hữu riêng. |
| Texture/AudioClip/Addressables handle | **Không dùng GameObject pool để giải quyết trực tiếp** | Asset loading, reference counting và cache là vấn đề khác. |

**Tiêu chí thực tế:** tần suất tạo/hủy cao, cấu hình instance lặp lại, reset có thể kiểm soát và bộ nhớ giữ lại chấp nhận được. Với object quá nhiều trạng thái phụ thuộc, chi phí duy trì pool và bug reset có thể cao hơn lợi ích.

## 4. Vòng đời Unity khi dùng lại cùng một instance

Một GameObject được tạo và trả về pool nhiều lần **không quay lại trạng thái “mới Instantiate”**. Điều này quyết định nơi đặt code khởi tạo/reset.

| Callback / thao tác | Lần tạo đầu | Lần lấy lại từ pool |
| --- | --- | --- |
| `Awake` | Gọi khi instance được khởi tạo/đưa vào trạng thái thích hợp theo lifecycle của Unity. | **Không** chạy lại chỉ vì lấy từ pool. |
| `OnEnable` | Gọi khi component enabled và object active trong hierarchy. | Chạy lại mỗi lần chuyển từ inactive sang active tương ứng. |
| `Start` | Gọi một lần trước lần Update đầu tiên khi component enabled. | **Không** chạy lại sau khi đã gọi. |
| `Update/FixedUpdate` | Chạy khi component đủ điều kiện hoạt động. | Chạy trong giai đoạn đang active; có thể còn callback từ hệ khác nếu đăng ký riêng. |
| `OnDisable` | Khi disable component hoặc object/hierarchy. | Thường chạy mỗi lần trả object bằng `SetActive(false)`. |
| `OnDestroy` | Khi instance thực sự bị hủy. | **Không** gọi lúc chỉ trả về pool. |

Một số chi tiết phụ thuộc việc prefab ban đầu **active hay inactive**: nếu Instantiate một prefab active, `OnEnable` có thể chạy **trước** khi code caller kịp thiết lập vị trí, hướng bắn và owner. Trong ví dụ bài này, prefab projectile được cấu hình **inactive trong prefab asset**, pool lấy và cấu hình trạng thái **trước khi SetActive(true)**.

### 4.1. Trách nhiệm tách theo giai đoạn

~~~text
Create lần đầu
    Awake / cache Component / đăng ký tham chiếu nội bộ cố định
                  |
                  v
Pool.Get -> MarkTaken -> SetPosition/Rotation
    -> Configure(owner, speed, direction, lifetime)
                  |
                  v
SetActive(true) -> OnEnable / event subscriptions
                  |
                  v
Update/Physics/Gameplay (đạn đang bay)
                  |
          hit hoặc lifetime hết
                  |
                  v
MarkReturned -> Pool.Release
    -> SetActive(false) / OnDisable
    -> reset/stop/clear -> đặt dưới pool root
                  |
                  v
Nằm inactive trong pool, chờ Get lần sau
                  |
                  v
Pool vượt số inactive được giữ hoặc bị hủy theo Scene
    -> Destroy thật / OnDestroy
~~~

**Quy tắc quan trọng:** đừng dùng `OnDisable` để **tự gọi `pool.Release(this)`** nếu callback `Release` lại `SetActive(false)`. Dễ tạo vòng gọi lặp hoặc trả cùng object hai lần. Tạo phương thức `ReturnToPool()` có **guard trạng thái** và chỉ gọi từ các lối thoát gameplay được kiểm soát.

### 4.2. Checklist reset khi trả và khi lấy

| Thành phần / state | Cần làm gì trước lần dùng tiếp? |
| --- | --- |
| Transform | Đặt lại vị trí/hướng/scale theo lần spawn mới; tránh giữ parent sai. |
| Bộ đếm `lifetime`, cooldown, owner | Gán lại hoàn toàn; không cho đạn giữ target của lần bắn trước. |
| `Rigidbody` / `Rigidbody2D` | Reset vận tốc, angular velocity, ngủ/thức và vị trí theo đúng physics API/version. |
| Collider, collision ignore pairs | Phục hồi enable/trigger/layer/cặp collision đã tạm bỏ qua. |
| `TrailRenderer` / `LineRenderer` | `Clear` trail lịch sử và set lại màu/kích thước nếu từng bị đổi. |
| ParticleSystem | `Stop`/`Clear` hoặc setup lại emission/seeds theo chính sách. |
| Animator | Reset trigger/parameter/state cần thiết; không luôn restart Animator tùy ý. |
| AudioSource | `Stop`, clip/mixer settings và thời gian phát; tránh cắt âm nếu effect-tail còn cần. |
| Event subscriptions | Subscribe trên OnEnable và unsubscribe trên OnDisable, hoặc một vòng đời đối xứng khác. |
| Coroutine/`Invoke`/async callback | Dừng hoặc hủy đúng tác vụ có thể chạm tới instance đã trả; guard generation/token khi cần. |
| HP, damage, faction, target, loot, score flags | Reset từ dữ liệu spawn mới; tránh thưởng/trúng đòn nhiều lần. |

**Chỉ dùng một nguồn sự thật:** pool chịu trách nhiệm vòng đời và số lượng, còn projectile chịu trách nhiệm trạng thái gameplay bên trong. Không để một script tắt GameObject trực tiếp và một script khác lại Return cùng object mà không có giao ước.

## 5. `UnityEngine.Pool.ObjectPool<T>` hoạt động thế nào?

Unity cung cấp `ObjectPool<T>` và interface `IObjectPool<T>` trong namespace `UnityEngine.Pool` ở các phiên bản Unity hiện đại. Đây là pool **không thread-safe**, dùng trên luồng chính khi thao tác với GameObject/MonoBehaviour.

~~~csharp
// Sơ đồ khai báo API minh họa, các callback thực sẽ viết ở mục 6.
var pool = new UnityEngine.Pool.ObjectPool<PooledProjectile>(
    createFunc: CreateProjectile,
    actionOnGet: OnGetProjectile,
    actionOnRelease: OnReleaseProjectile,
    actionOnDestroy: OnDestroyProjectile,
    collectionCheck: true,
    defaultCapacity: 16,
    maxSize: 64);

PooledProjectile projectile = pool.Get();
pool.Release(projectile);
~~~

| Callback/tham số | Vai trò |
| --- | --- |
| `createFunc` | Tạo instance khi không có object nhàn rỗi. |
| `actionOnGet` | Chuẩn bị object khi lấy ra. |
| `actionOnRelease` | Tắt và dọn object khi trả vào pool. |
| `actionOnDestroy` | Hủy instance không được giữ lại do pool đầy hoặc lúc dọn pool. |
| `collectionCheck` | Giúp phát hiện thao tác trả object hai lần ở những cấu hình Editor hỗ trợ check. |
| `defaultCapacity` | Dung lượng khởi tạo của **cấu trúc lưu trữ** nội bộ; **không** tự Instantiate sẵn 16 GameObject. |
| `maxSize` | **Giới hạn số object inactive được giữ trong pool**, không chặn số lượng đang active. |
| `CountActive` / `CountInactive` | Quan sát số đang được mượn và số có sẵn để dùng lại. |

**Cảnh báo quan trọng:** `maxSize = 64` **không** ngăn game gọi `Get()` 200 lần liên tiếp và tạo 200 instance active nếu không có object rảnh. Nếu muốn giới hạn số projectile đồng thời để kiểm soát CPU/physics/overdraw, bạn phải viết **policy chặn spawn riêng**, chẳng hạn kiểm `CountActive >= maxConcurrent` trước khi `Get`.

Khi `Release` nhưng pool đã có đủ `maxSize` object inactive, một số object trả về bị `actionOnDestroy` xử lý thay vì được lưu lại. Pool giảm cấp phát lặp trong giới hạn hợp lý; nó **không** làm cho tổng số object luôn tăng mãi.

## 6. Ví dụ C#: pool projectile 3D có vòng đời rõ ràng

Ta viết hai file: `PooledProjectile.cs` trên prefab đạn, và `ProjectilePool.cs` trên GameObject quản lý trong Scene. Ví dụ dùng **Collider đánh dấu Is Trigger** và **Rigidbody Is Kinematic** để đi theo `Rigidbody.MovePosition` trong `FixedUpdate`; nó mô phỏng chuyển động và trả về pool, **chưa xử lý sát thương**. Với đạn bay rất nhanh, cần kiểm thêm Continuous collision detection hoặc raycast/sweep vì trigger có thể bỏ lỡ vật mỏng.

### 6.1. Prefab đạn tự quản lý trạng thái mượn/trả

Tạo prefab `Projectile3D` chứa `Rigidbody`, `Collider` (Is Trigger), `PooledProjectile` và `TrailRenderer` nếu muốn thấy đường đạn. Đặt **Rigidbody Is Kinematic = true**, **Use Gravity = false**; cấu hình **root của prefab inactive** để không chạy logic active trước khi pool thiết lập dữ liệu.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
[RequireComponent(typeof(Collider))]
public sealed class PooledProjectile : MonoBehaviour
{
    [SerializeField] private TrailRenderer trail;

    private Rigidbody body;
    private ProjectilePool owner;
    private Vector3 heading;
    private float unitsPerSecond;
    private float remainingSeconds;
    private bool rented;

    public bool IsRented => rented;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        if (trail == null)
            trail = GetComponent<TrailRenderer>();
    }

    // Pool gọi khi mượn object; chưa bật GameObject.
    public void MarkTaken()
    {
        rented = true;
    }

    public void Configure(
        ProjectilePool poolOwner,
        Vector3 direction,
        float speed,
        float lifetime)
    {
        if (!rented)
        {
            Debug.LogError("Configure khi đạn chưa được Get.", this);
            return;
        }

        owner = poolOwner;
        heading = direction.normalized;
        unitsPerSecond = Mathf.Max(0f, speed);
        remainingSeconds = Mathf.Max(0.01f, lifetime);

        if (body == null)
            body = GetComponent<Rigidbody>();

        // Đảm bảo trạng thái physics đúng vị trí spawn mới.
        body.position = transform.position;
        body.rotation = transform.rotation;

        if (trail == null)
            trail = GetComponent<TrailRenderer>();
        if (trail != null)
            trail.Clear();
    }

    private void FixedUpdate()
    {
        if (!rented || body == null)
            return;

        body.MovePosition(
            body.position +
            heading * (unitsPerSecond * Time.fixedDeltaTime));
    }

    private void Update()
    {
        if (!rented)
            return;

        remainingSeconds -= Time.deltaTime;
        if (remainingSeconds <= 0f)
            ReturnToPool();
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!rented || other.isTrigger)
            return;

        // Ví dụ chỉ trả về pool, chưa gây damage.
        ReturnToPool();
    }

    public void ReturnToPool()
    {
        if (!rented)
            return; // Guard chống double release.

        rented = false; // Đặt trước callback Release.
        ProjectilePool previousOwner = owner;
        owner = null;

        if (previousOwner != null)
            previousOwner.Release(this);
        else
            Destroy(gameObject); // Pool đã bị hủy.
    }

    // Chỉ được pool gọi khi thực sự cất giữ/hủy.
    public void MarkStored()
    {
        rented = false;
        owner = null;
        heading = Vector3.zero;
        unitsPerSecond = 0f;
        remainingSeconds = 0f;

        if (trail != null)
            trail.Clear();
    }
}
~~~

**Vì sao không reset ở `Start()`?** `Start` chỉ chạy một lần trên instance; viên đạn có thể được mượn hàng trăm lần. `Configure` nạp hướng/tốc độ/lifetime cho *lần mượn mới*, còn `MarkStored` xóa dữ liệu dễ sót khi trả. Không dùng `OnDisable` gọi `ReturnToPool` vì chính callback trả pool sẽ tắt GameObject.

**Về vật lý:** đoạn code chủ yếu minh họa vòng đời với kinematic Rigidbody. Với đạn dùng Rigidbody dynamic, phải reset vận tốc tuyến tính/góc, lực, constraints và trạng thái sleep một cách phù hợp với Unity version (ví dụ API `velocity` trong nhiều bản cũ, `linearVelocity` ở Unity mới), sử dụng physics movement thay vì thay Transform trực tiếp. Mẫu không gắn Collider layer/collision matrix cho shooter; game thật phải tránh bắn trúng chính người phát và lọc va chạm hợp lệ.

### 6.2. Pool quản lý việc tạo, prewarm và giới hạn active

Tạo `ProjectilePool.cs`, gắn vào `ProjectilePoolRoot` trong Scene; kéo prefab đã chuẩn bị vào trường `projectilePrefab`.

~~~csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;

public sealed class ProjectilePool : MonoBehaviour
{
    [SerializeField] private PooledProjectile projectilePrefab;
    [SerializeField, Min(0)] private int prewarmCount = 24;
    [SerializeField, Min(1)] private int maxConcurrent = 64;
    [SerializeField, Min(1)] private int maxInactive = 64;
    [SerializeField, Min(0.1f)] private float speed = 18f;
    [SerializeField, Min(0.1f)] private float lifetime = 1.5f;

    private ObjectPool<PooledProjectile> pool;

    public int ActiveCount => pool != null ? pool.CountActive : 0;
    public int InactiveCount => pool != null ? pool.CountInactive : 0;

    private void Awake()
    {
        if (projectilePrefab == null)
        {
            Debug.LogError("Chưa gán projectile prefab.", this);
            enabled = false;
            return;
        }

        int retainedLimit = Mathf.Max(1, maxInactive);
        pool = new ObjectPool<PooledProjectile>(
            Create,
            OnGet,
            OnRelease,
            OnDestroyItem,
            collectionCheck: true,
            defaultCapacity: Mathf.Clamp(
                prewarmCount, 1, retainedLimit),
            maxSize: retainedLimit);
    }

    private void Start()
    {
        Prewarm();
    }

    private PooledProjectile Create()
    {
        PooledProjectile created =
            Instantiate(projectilePrefab, transform);
        created.gameObject.SetActive(false);
        return created;
    }

    private static void OnGet(PooledProjectile item)
    {
        item.MarkTaken();
        // Chưa bật: caller còn cần đặt vị trí/hướng và Configure.
    }

    private void OnRelease(PooledProjectile item)
    {
        item.MarkStored();
        item.gameObject.SetActive(false);
        item.transform.SetParent(transform, false);
    }

    private static void OnDestroyItem(PooledProjectile item)
    {
        if (item != null)
            Destroy(item.gameObject);
    }

    public void Prewarm()
    {
        if (pool == null)
            return;

        int count = Mathf.Min(
            prewarmCount, Mathf.Min(maxConcurrent, maxInactive));

        var borrowed = new List<PooledProjectile>(count);

        // Phải giữ đồng thời các object đã Get để buộc tạo
        // đủ instance khác nhau. Get rồi Release ngay
        // trong vòng lặp sẽ cứ tái dùng cùng một instance!
        for (int i = 0; i < count; i++)
            borrowed.Add(pool.Get());

        for (int i = borrowed.Count - 1; i >= 0; i--)
            pool.Release(borrowed[i]);
    }

    public bool TrySpawn(
        Vector3 worldPosition,
        Vector3 direction,
        out PooledProjectile projectile)
    {
        projectile = null;
        if (pool == null ||
            direction.sqrMagnitude < 0.000001f ||
            pool.CountActive >= Mathf.Max(1, maxConcurrent))
        {
            return false;
        }

        PooledProjectile item = pool.Get();
        item.transform.SetPositionAndRotation(
            worldPosition,
            Quaternion.FromToRotation(
                Vector3.forward, direction.normalized));

        item.Configure(this, direction, speed, lifetime);
        item.gameObject.SetActive(true);

        projectile = item;
        return true;
    }

    // Chỉ PooledProjectile nên gọi khi kết thúc vòng đời.
    public void Release(PooledProjectile item)
    {
        if (item == null)
            return;

        if (pool != null)
            pool.Release(item);
        else
            Destroy(item.gameObject);
    }

    private void OnDestroy()
    {
        if (pool == null)
            return;

        pool.Clear();
        pool = null;
    }
}
~~~

Khi người chơi bắn, controller gọi:

~~~csharp
// firePoint là Transform đầu nòng súng, pool là reference trong Inspector.
if (!pool.TrySpawn(
        firePoint.position, firePoint.forward,
        out PooledProjectile fired))
{
    // Đã đạt giới hạn active: tùy game, bỏ VFX phụ,
    // hoãn hoặc từ chối phát sinh projectile.
}
~~~

**Đọc đúng ba tham số về số lượng:**

- `prewarmCount` là **số instance thực sự tạo sẵn** ở ví dụ (phát sinh chi phí một lần trong `Start`).
- `maxConcurrent` là **giới hạn projectile đang mượn** do ta tự kiểm tra tại `TrySpawn`; đạt giới hạn thì trả `false`.
- `maxInactive` là số object đã trả về mà `ObjectPool` có thể giữ trong bộ đệm; nếu vượt, callback `OnDestroyItem` hủy object dư.

Ví dụ `prewarmCount = 24`, `maxConcurrent = 64`, `maxInactive = 64`: sau warmup có 24 object rảnh; đợt giao tranh có thể tạo thêm tối đa 40 instance đến khi số active đạt 64. Khi chúng kết thúc, pool có thể giữ tối đa 64 inactive. **Không nên đặt maxConcurrent chỉ dựa trên khả năng của CPU desktop** nếu thiết bị mobile mục tiêu có ngân sách khác.

### 6.3. Những giả định và giới hạn cần test

1. **Prefab root inactive** trong Project để `OnEnable` không gây side effect trước `Configure` khi `Instantiate`. Nếu prefab active, đoạn `Create` tắt nó ngay sau Instantiate nhưng một số callback active **đã có thể chạy**; nên chuẩn hóa prefab ngay từ đầu.
2. `Start → Prewarm` tạo một spike có chủ đích. Với pool lớn, gọi Prewarm trong **màn hình tải**, chia thành nhiều frame hoặc chuẩn bị trước khi cho gameplay bắt đầu. Không prewarm hàng nghìn object ở frame đang combat.
3. Chúng ta chọn quản lý pool **theo Scene**: khi Scene unload, pool root và những child đang active/inactive thuộc Scene sẽ bị hủy. Không mang reference pool cũ qua Scene mới nếu chưa thiết kế lifetime dài hạn.
4. Pool chỉ chịu trách nhiệm projectile; **không sở hữu damage, score hay audio effect**. Khi triển khai hit, trả projectile sau khi đã xử lý damage **một lần**; hiệu ứng nổ tiếp tục tồn tại nên được spawn vào **pool VFX riêng**.
5. Test code và gameplay **không gọi `pool.Release` trực tiếp**. Gọi `projectile.ReturnToPool()` để có guard chống trả trùng và tách quyền sở hữu rõ ràng.
6. `ObjectPool<T>` không thread-safe; mọi code chạm GameObject/Transform/Rigidbody vẫn chạy trên main thread theo contract Unity.

## 7. Prewarm: chọn số lượng dựa trên tốc độ spawn và thời gian sống

Khi sản phẩm có mức bắn tương đối đều, số object đang bay xấp xỉ:

\[
N_{\mathrm{active}}\approx R_{\mathrm{spawn}}\times
T_{\mathrm{lifetime}}
\]

Với tốc độ **40 viên/giây** và thời gian tồn tại **1,5 giây**, kỳ vọng có:

\[
N \approx 40\times1.5=60\text{ viên đang hoạt động.}
\]

Nếu thêm **20% dự phòng**, có thể lập ngân sách **72 instance active**. Một cấu hình demo là `prewarmCount = 60`, `maxConcurrent = 72`, `maxInactive = 72`, nhưng **đây không phải con số cố định cho mọi game**. Bắn theo loạt đồng thời, nhiều kẻ địch và projectile tồn tại lâu hơn dự kiến có thể làm đỉnh cao hơn nhiều.

| Tình huống | Hành động thiết kế |
| --- | --- |
| Spawn đều, lifetime cố định | Dùng công thức làm baseline ban đầu. |
| Boss bắn 100 viên cùng một frame | Đo **burst concurrency**, không chỉ trung bình viên/giây. |
| Đạn mất sớm khi va chạm | Active count thực có thể thấp hơn phép nhân R × T. |
| Projectile tồn tại thêm vì pause/slow-motion | Lifetime theo `deltaTime` kéo dài trên đồng hồ thực; active count có thể tăng. |
| Prewarm quá cao | Thời gian load, memory và số object inactive tăng không cần thiết. |
| Max inactive quá thấp | Burst tiếp theo có thể lại phải Instantiate nhiều instance. |

### 7.1. Tách ba chi phí

- **Chi phí làm nóng**: Instantiate/prewarm và memory được chuyển sang loading/start.
- **Chi phí active**: Update, Physics, Renderer, Audio và interactions **vẫn có** khi object đang hoạt động.
- **Chi phí giữ lại**: object inactive, components và các tham chiếu asset vẫn chiếm memory; Addressables/AssetBundles có thể không được release khi prefab pool còn giữ reference.

Prewarm có thể làm frame gameplay mượt hơn nhưng **tăng startup time và peak memory**. Nếu budget startup hoặc RAM không cho phép, có thể prewarm thấp rồi mở rộng dần hoặc áp chính sách giảm số hiệu ứng thứ cấp khi tải cao.

## 8. Kiểm thử EditMode cho ngân sách pool

Tạo `PoolBudgetMath.cs` trong runtime assembly. Hàm này **chỉ tính ngân sách sơ bộ** từ mức spawn/lifetime dự kiến, không đo trực tiếp số projectile đang có trong Unity.

~~~csharp
using System;

public static class PoolBudgetMath
{
    public static int EstimateConcurrentCapacity(
        int spawnsPerSecond,
        float lifetimeSeconds,
        int reservePercent)
    {
        if (spawnsPerSecond < 0 ||
            float.IsNaN(lifetimeSeconds) ||
            float.IsInfinity(lifetimeSeconds) ||
            lifetimeSeconds < 0f ||
            reservePercent < 0 ||
            reservePercent > 1000)
        {
            throw new ArgumentOutOfRangeException(
                nameof(lifetimeSeconds), "Tham số không hợp lệ.");
        }

        // Làm tròn số đang hoạt động trước khi thêm dự phòng.
        double baseCount = Math.Ceiling(
            (double)spawnsPerSecond * lifetimeSeconds);

        double withReserve = Math.Ceiling(
            baseCount * (100d + reservePercent) / 100d);

        if (withReserve > int.MaxValue)
            throw new OverflowException("Pool quá lớn.");

        return (int)withReserve;
    }
}
~~~

Tạo `PoolBudgetMathTests.cs` trong Test Assembly EditMode dùng NUnit:

~~~csharp
using System;
using NUnit.Framework;

public sealed class PoolBudgetMathTests
{
    [Test]
    public void FortyShotsPerSecond_OnePointFiveSeconds()
    {
        Assert.AreEqual(60,
            PoolBudgetMath.EstimateConcurrentCapacity(
                40, 1.5f, 0));

        Assert.AreEqual(72,
            PoolBudgetMath.EstimateConcurrentCapacity(
                40, 1.5f, 20));
    }

    [Test]
    public void FractionalPeak_IsRoundedUp()
    {
        Assert.AreEqual(19,
            PoolBudgetMath.EstimateConcurrentCapacity(
                37, 0.5f, 0));
    }

    [Test]
    public void ZeroSpawn_NeedsNoCapacity()
    {
        Assert.AreEqual(0,
            PoolBudgetMath.EstimateConcurrentCapacity(
                0, 1.5f, 20));
    }

    [Test]
    public void InvalidInput_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            PoolBudgetMath.EstimateConcurrentCapacity(
                40, -1f, 20));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            PoolBudgetMath.EstimateConcurrentCapacity(
                40, float.NaN, 20));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            PoolBudgetMath.EstimateConcurrentCapacity(
                40, 1f, -10));
    }
}
~~~

Phép tính dùng `reservePercent` nguyên (%), tránh những sai số float nhỏ có thể làm `Math.Ceiling` cho ra **73** thay vì **72** nếu nhân trực tiếp với `1.2f`. Các test đảm bảo logic số học nhưng **không xác nhận prefab được instantiate, animation reset hay bộ nhớ thực tế**; đó là nhiệm vụ của PlayMode và Profiler.

## 9. Kiểm thử PlayMode: thật sự tái sử dụng cùng GameObject

Tạo Scene test `PoolTestArena` chứa **một** `ProjectilePoolRoot` với prefab/Collider/Rigidbody đúng. Chỉ cho phép spawn từ test trong Scene này. Trong Inspector đặt:

~~~text
prewarmCount  = 1
maxConcurrent = 1
maxInactive   = 1
speed         = 10
lifetime      = 5
~~~

Tạo `ProjectilePoolPlayModeTests.cs` trong Unity Test Framework PlayMode assembly:

~~~csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class ProjectilePoolPlayModeTests
{
    [UnityTest]
    public IEnumerator ReusesInstance_AndRejectsExcessSpawn()
    {
        var operation = SceneManager.LoadSceneAsync(
            "PoolTestArena", LoadSceneMode.Single);

        Assert.IsNotNull(operation);
        while (!operation.isDone)
            yield return null;

        yield return null; // Cho Awake/Start/Prewarm chạy.

        ProjectilePool pool =
            Object.FindObjectOfType<ProjectilePool>();
        Assert.IsNotNull(pool);
        Assert.AreEqual(0, pool.ActiveCount);
        Assert.AreEqual(1, pool.InactiveCount);

        Assert.IsTrue(pool.TrySpawn(
            Vector3.zero, Vector3.forward,
            out PooledProjectile first));
        Assert.IsTrue(first.gameObject.activeSelf);
        Assert.IsTrue(first.IsRented);
        Assert.AreEqual(1, pool.ActiveCount);

        // Giới hạn active do TrySpawn, không phải maxSize.
        Assert.IsFalse(pool.TrySpawn(
            Vector3.one, Vector3.forward,
            out PooledProjectile rejected));
        Assert.IsNull(rejected);

        first.ReturnToPool();
        first.ReturnToPool(); // Guard không Release hai lần.
        Assert.AreEqual(0, pool.ActiveCount);
        Assert.AreEqual(1, pool.InactiveCount);
        Assert.IsFalse(first.gameObject.activeSelf);

        Assert.IsTrue(pool.TrySpawn(
            new Vector3(5f, 0f, 0f),
            Vector3.left, out PooledProjectile second));

        Assert.AreSame(first, second);
        Assert.AreEqual(
            new Vector3(5f, 0f, 0f),
            second.transform.position);

        second.ReturnToPool();
        Assert.AreEqual(0, pool.ActiveCount);
    }
}
~~~

**Phạm vi chứng minh:** test chạy `Get → SetPosition → Activate → Return → Get` và xác nhận **cùng instance** được dùng lại, giới hạn active và không trả trùng. Test **chưa xác nhận**:

- Projectile gây sát thương đúng khi va chạm thật hoặc không trúng owner.
- Trail có còn vệt từ lần bắn trước trong mọi render frame.
- Audio, ParticleSystem, Animator và đăng ký event của prefab phức tạp đã reset đủ.
- FPS/CPU tăng trên Android/iOS hay pool có chi phí memory chấp nhận được.

Hãy bổ sung PlayMode case đặt hai mục tiêu có Collider và kiểm tra một phát bắn gây damage **đúng một lần**, test stop/clear VFX, load/unload Scene để kiểm tra pool không giữ các reference đã chết. Nếu test fixture có `PoolTestArena` với một pool trong Scene, chuyển Scene Single và xác nhận pool cũ không còn tồn tại. Với code dùng `FindObjectOfType`, các phiên bản Unity mới có API thay thế như `FindFirstObjectByType`; chọn API phù hợp version dự án.

### 9.1. Kiểm tra ngoại lệ vòng đời

| Tình huống | Assertion/quan sát |
| --- | --- |
| Gọi `ReturnToPool` hai lần | Không ném lỗi, `CountActive` không âm/không bị lệch. |
| Đạn vừa hit vừa hết lifetime | Chỉ trả pool một lần, chỉ xử lý gameplay hit một lần. |
| Đạn được lấy lại | Position, rotation, heading, lifetime, Trail và trạng thái collision mới đúng. |
| Object bị `SetActive(false)` từ script ngoài | Đây là **vi phạm ownership**: nó có thể vẫn bị tính là borrowed. Sửa caller để dùng `ReturnToPool`. |
| Pool root bị destroy/unload Scene | Không để callback muộn gọi vào owner đã chết; asset/scene reference được dọn. |
| Pool tràn `maxConcurrent` | Spawn bị từ chối theo policy, game không crash; đạn gameplay quan trọng có phương án khác nếu cần. |
| Pool nhận object không thuộc nó | Nên kiểm owner/ID pool trong phiên bản production, tránh đưa nhầm instance vào bộ đệm. |

## 10. Đo A/B: chứng minh giảm spike, không chỉ dời chi phí

So sánh hai bản thiết lập **cùng gameplay**:

- **A — Baseline:** mỗi lần bắn gọi `Instantiate`, khi hit/hết lifetime gọi `Destroy`.
- **B — Pool:** mượn/trả instance như mục 6; bản build này có thời gian prewarm và bộ nhớ giữ lại.

Đặt kịch bản cố định, ví dụ **40 viên/giây trong 120 giây**, lifetime trung bình **1,5 giây**, cùng camera, enemy, collider, material, target FPS và thiết bị. Đừng đồng thời giảm số viên đạn, tắt shadow hoặc đổi AI rồi kết luận pool là nguyên nhân duy nhất.

### 10.1. Quy trình đo

1. Chạy **Player build** trên thiết bị đích; Editor có overhead và callbacks không đại diện hoàn toàn.
2. Dùng `Profiler > CPU Usage > Timeline/Hierarchy` để xem `Instantiate`, `Destroy`, `GameObject.Activate`, code lifecycle và `GC Alloc`; thêm marker riêng cho vòng bắn khi cần.
3. Warm up cả hai phương án theo chính sách đã định, ghi riêng **thời gian load/prewarm** rồi mới lấy mẫu combat ổn định.
4. Ghi CPU main-thread p50/p95/p99, các spikes, GC collections, managed allocation và **memory total/native/managed** nếu profiler hỗ trợ.
5. Kiểm tra số object **active/inactive theo thời gian**, đặc biệt sau khi ngừng bắn. Pool không được tăng mãi vì không có đường Return.
6. Lặp lại phép đo trên cùng loại thiết bị và cùng điều kiện nhiệt độ/cap FPS; đo thêm **kịch bản burst 100 viên cùng một frame**.
7. So sánh cả **startup/memory cost** trước khi quyết định dùng pool, không chỉ frametime lúc bắn.

Các số liệu sau là **dữ kiện giả định để luyện đọc Profiler**, không phải benchmark của Unity hay thiết bị cụ thể:

| Chỉ số | Baseline A | Pool B | Cách hiểu |
| --- | ---: | ---: | --- |
| CPU main-thread p95 khi giao tranh | 18,4 ms | 13,7 ms | B cải thiện p95 trong kịch bản mô phỏng. |
| GC Alloc trong 120 giây combat | 3,0 MB | 0,5 MB | B giảm managed allocation, nhưng còn allocations khác. |
| Peak RAM trong cùng lượt chơi | 220 MB | 246 MB | B giữ nhiều instance đã tạo sẵn. |
| Thời gian chuẩn bị màn chơi | 1,2 s | 1,5 s | B dồn một phần chi phí vào loading. |
| Object inactive sau combat | 0 | 60 | Pool giữ object lại để dùng tiếp. |

Với mục tiêu **60 FPS**, tổng ngân sách trung bình một frame gần `16,67 ms`. Nếu CPU p95 giảm từ **18,4 ms** xuống **13,7 ms**, điều đó **có lợi** nhưng chưa đủ bảo đảm 60 FPS: GPU, VSync, physics, rendering thread, p99 và frame pacing vẫn cần kiểm tra. Hai cột A/B chưa chứng minh nhân quả nếu quy trình warmup, settings hay nhiệt độ khác nhau.

### 10.2. Gắn marker thay vì log mỗi lần bắn

Khi cần phân biệt chi phí trong custom code, đặt `ProfilerMarker` quanh đoạn Spawn/Return. Đoạn **minh họa** cho phần method đang có:

~~~csharp
using Unity.Profiling;

// Trong class ProjectilePool:
private static readonly ProfilerMarker SpawnMarker =
    new ProfilerMarker("Gameplay.ProjectilePool.Spawn");

// Tại đường gọi TrySpawn trong code đo hiệu năng:
using (SpawnMarker.Auto())
{
    // Gọi phần logic spawn đang được benchmark.
}
~~~

Không viết `Debug.Log` ở mỗi lần bắn trong benchmark: việc format string và Console có thể tạo allocations/CPU cost khiến kết quả bị nhiễu. Với profiling nặng/Deep Profile, ghi nhận tác động overhead của chính profiler và kiểm tra lại bằng phép đo nhẹ hơn trên Player build.

### 10.3. Không tối ưu nhầm bottleneck

| Dấu hiệu Profiler | Hướng điều tra ưu tiên |
| --- | --- |
| `Instantiate/Destroy` lớn đúng lúc spawn | Pool hoặc giảm tần suất spawn. |
| `OnEnable` lớn dù đã pool | Reset/callback của component quá nặng; pooling không chữa phần này. |
| `Physics.Simulate` tăng khi nhiều đạn active | Collision layers, thuật toán hit, projectile count, batch physics. |
| Rendering/GPU quá tải do nhiều particle | Giảm overdraw/material/draw calls, LOD/VFX, không chỉ pooling. |
| GC Alloc tăng từ UI/string/LINQ mỗi frame | Sửa đoạn code tạo allocation; pool projectile không giải quyết. |
| Memory cao sau combat | Xem `CountInactive/maxInactive`, pool lâu sống, asset references và unload strategy. |

## 11. Chuyển Scene, thời gian sống và những lỗi khó thấy

### 11.1. Pool thuộc Scene hay tồn tại xuyên Scene?

Với projectile thuộc một level, **pool theo Scene** là mặc định đơn giản. Khi unload, tất cả projectile phải dừng và không còn callback nhắm vào Player/Enemy của Scene cũ. Nếu dùng `DontDestroyOnLoad` cho pool toàn game:

- Reset các tham chiếu tới world/camera/AI của Scene cũ.
- Quy định object đang active khi chuyển Scene: trả hết, hủy hay chuyển ownership?
- Không để một callback raycast/async tiếp tục gây damage lên object đã bị destroy.
- Bảo đảm event subscriptions và prefab/asset handles không giữ Scene cũ trong memory.

Đừng áp `DontDestroyOnLoad` cho mọi pool theo thói quen. Nhiều Scene có enemy/prefab khác nhau có thể làm bộ đệm toàn cục giữ lượng tài nguyên lớn không cần thiết.

### 11.2. Event, coroutine và async sau khi trả object

Một projectile đăng ký event toàn cục khi active phải **unregister đúng lúc**; nếu chỉ gọi `OnDestroy` để bỏ listener, object trong pool không bao giờ bị Destroy trong lúc chơi và vẫn nhận sự kiện ngoài ý muốn. Thường dùng cặp `OnEnable`/`OnDisable` để đăng ký và hủy đăng ký khi hợp ngữ cảnh.

Coroutine/async callback có thể hoàn thành **sau khi object đã trả rồi được mượn lại**. Ví dụ một coroutine cũ đợi 2 giây, sau đó tắt projectile mới vì cùng một instance. Cần hủy coroutine/tác vụ cũ hoặc dùng **generation token**: mỗi lần mượn tăng một số phiên, callback chỉ được tác động nếu phiên còn khớp. Không suy ra `SetActive(false)` tự hủy mọi Task/callback đang chờ trong game.

### 11.3. Memory và tài nguyên nhập vào

Inactive GameObject không tự unload texture/material/audio clip nó tham chiếu. Nếu pool dùng prefab nạp bằng Addressables, cần xác định **ai sở hữu handle** và chỉ release khi **không còn instance nào dùng**; không release handle ngay khi một object tạm inactive rồi tiếp tục dùng prefab. Object pooling khác **asset caching** và phải phối hợp để không giữ toàn bộ nội dung của những level đã qua.

## 12. Bài thực hành: 40 viên/giây trong một màn

### Đề bài và dữ kiện

Scene `ProjectileArena` có Player bắn đạn 3D theo `firePoint.forward`, vài tường có Collider và camera nhìn theo Player. Bản A tạo/hủy projectile; bản B dùng `ObjectPool<PooledProjectile>`. Tốc độ bắn **40 viên/giây**, lifetime **1,5 giây**, dự phòng **20%**. Trong bản pool, chỉ một projectile prefab được quản lý, không có VFX phụ trong phép đo đầu tiên.

### Các bước thực hiện

1. Tạo `Projectile3D` inactive, có `Rigidbody` kinematic, Collider Is Trigger, script `PooledProjectile`; nếu có TrailRenderer, kéo reference đúng vào Inspector.
2. Tạo `ProjectilePoolRoot`, gắn `ProjectilePool` và prefab. Thiết lập ban đầu `prewarmCount=60`, `maxConcurrent=72`, `maxInactive=72`, speed/lifetime phù hợp.
3. Viết controller bắn gọi `TrySpawn`; thử bắn gần tường để xác nhận projectile trả về khi trigger hợp lệ, hoặc tự hết lifetime.
4. Chạy `PoolBudgetMathTests` và `ProjectilePoolPlayModeTests` trong fixture có **prewarm=1/maxConcurrent=1** để kiểm reuse và limit.
5. Kiểm tra `CountActive` khi bắn đều, khi stop, sau khi đổi Scene; không object nào bị kẹt borrowed.
6. Chạy bản A và B trên **cùng Player build** hoặc hai bản tương đương có cấu hình chỉ khác cơ chế cấp phát; lấy CPU/GPU/GC/memory và thời gian load.
7. Tạo burst 100 viên một frame; so số yêu cầu bị từ chối do `maxConcurrent` và quyết định policy: ưu tiên đạn gây damage, cắt VFX thứ cấp hay hoãn spawn.
8. Thử cố ý gọi `ReturnToPool` hai lần và kích hoạt đạn khi còn TrailRenderer cũ; kiểm không lỗi/không kéo vệt từ vị trí cũ.

### Câu hỏi và đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| 40 viên/s, lifetime 1,5 s cần bao nhiêu active cơ sở? | Khoảng **60** viên. |
| Dự phòng 20% của 60 là bao nhiêu? | **12** viên; ngân sách là **72** active. |
| `ObjectPool.maxSize = 64` có tự chặn Get thứ 65 không? | **Không**; nó giới hạn inactive retained. Cần check `maxConcurrent` riêng. |
| `defaultCapacity=24` có tự Instantiate 24 projectile không? | **Không**; chỉ chuẩn bị dung lượng cấu trúc pool. |
| Vì sao prewarm không được `Get → Release` ngay từng vòng? | Vì lần tiếp theo thường mượn lại **chính object vừa trả**, không tạo đủ instance khác nhau. |
| `Start()` có chạy lại khi projectile được lấy lần ba không? | **Không**; dùng Configure/OnEnable theo vòng mượn. |
| Có nên gọi Release từ OnDisable khi callback Release gọi SetActive(false)? | **Không**, dễ double release/vòng lặp. |
| Sau khi bắn xong pool còn 60 inactive có bị coi là memory leak không? | **Không nhất thiết**; đó là cache theo thiết kế, nhưng phải phù hợp ngân sách RAM và policy unload. |
| Pool B giảm CPU p95 nhưng tăng RAM có mâu thuẫn không? | **Không**; pooling đổi chi phí tạo/hủy lấy bộ nhớ giữ sẵn. |
| Một prefab Enemy có quest/loot/AI, chỉ tắt bật có đủ reset không? | **Không**; phải reset đầy đủ gameplay, physics, event, coroutine và side effects. |

### Tình huống mở rộng

Game có **5 loại đạn**, mỗi loại mang material và hành vi khác nhau. Nên dùng một pool chung rồi gán lại mọi component tùy hứng, hay thiết kế pool theo **prefab/loại**? Đáp án gợi ý: bắt đầu với **pool theo prefab hoặc pool key rõ ràng** để giảm sai cấu hình; với biến thể có chung cấu trúc có thể dùng một pool nếu reset đầy đủ được chứng minh bằng test. Việc một instance mang nhầm shader/material, team ID hoặc damage type có thể nghiêm trọng hơn vài mili giây tiết kiệm.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Gọi pool nhưng vẫn spawn spike | Prewarm quá thấp, burst vượt cache hoặc callback OnGet nặng. | Xem CountInactive/CountActive, Profiler và tách prewarm vào loading. |
| Đạn dính vệt sáng từ vị trí cũ | TrailRenderer chưa Clear trước khi kích hoạt. | Reset Trail sau khi đặt vị trí mới, trước SetActive(true). |
| Đạn mới hết lifetime tức thì | Timer cũ chưa reset khi Get. | Gán lifetime riêng mỗi lần Configure. |
| Một hit gây damage hai lần | Nhiều trigger/callback cùng xử lý trước guard. | Ghi nhận hit một lần và đặt rented=false trước release. |
| Crash/exception double-release | Object trả nhiều lần hoặc code khác tự gọi pool.Release. | Một phương thức ReturnToPool có guard; bật collectionCheck khi phát triển. |
| CountActive không giảm nhưng object inactive | Script khác gọi SetActive(false) trực tiếp. | Thống nhất ownership: chỉ return qua pool. |
| OnEnable gọi khi chưa có owner | Prefab active trong lúc Instantiate. | Dùng prefab inactive; Configure trước activation. |
| Coroutine cũ tắt projectile vừa bắn | Callback từ lần mượn trước còn chạy. | Hủy tác vụ hoặc kiểm generation token. |
| Pool giữ reference sang Scene đã unload | Pool sống lâu, event/target references không reset. | Clear/Dispose đúng lifecycle và bỏ đăng ký sự kiện. |
| Runtime memory tăng dù đạn đều kết thúc | Pool giữ inactive quá nhiều hoặc asset handles không release. | Giảm maxInactive, kiểm tra Memory Profiler và ownership. |
| Pool giới hạn active nhưng game vẫn lag | Physics/Renderer/AI của object đang hoạt động mới là bottleneck. | Profile từng hệ; giảm số active và công việc per object. |
| Đạn lọt qua Collider mỏng | Physics timestep/collision mode không phù hợp tốc độ. | Raycast/sweep/Continuous collision detection; không đổ lỗi pooling. |
| GC Alloc vẫn cao dù đã dùng pool | Strings/LINQ/log/closures/temporary arrays trong Update. | Đo allocation call stack và sửa đúng nguồn. |
| Build Editor ổn, mobile giật | Prewarm lớn gây load spike/RAM; GPU/thermal khác. | Test Player trên thiết bị tối thiểu, đo startup và sustained performance. |

## 14. Quy tắc triển khai trong GAME_UNITY

- **Đo trước khi viết pool:** kiểm CPU Timeline, GC Alloc, số object và memory để biết bottleneck thật.
- **Pool các object ngắn hạn, tạo thường xuyên:** không biến mọi service/Scene/boss thành pooled GameObject.
- **Tách Create/Get/Configure/Release/Destroy:** không đặt reset chỉ trong Awake/Start; thiết lập xong rồi mới activate.
- **Có một owner và một đường Return:** xử lý double release, scene unload, các tác vụ/event còn sống.
- **Định nghĩa giới hạn đúng:** prewarm là số tạo sẵn, maxInactive là cache, maxConcurrent là quy tắc game tự chặn.
- **Reset tất cả trạng thái biến thiên:** Transform, physics, VFX, audio, gameplay, timer, quest flags và event subscriptions.
- **Kiểm thử các trường hợp khó:** reuse identity, burst, double return, collider, pause, scene unload và nhiều loại prefab.
- **Ghi nhận trade-off:** CPU có thể giảm trong combat nhưng RAM và startup tăng; chỉ chấp nhận sau A/B Player profile.

## Ghi nhớ

**Object pool tối ưu chi phí tạo/hủy lặp bằng cách tái sử dụng instance, không xóa bỏ chi phí hoạt động của object.** Trong Unity, hãy phân biệt **Instantiate/Destroy** với **SetActive/OnEnable/OnDisable**, dùng `ObjectPool<T>` kèm callback và reset trạng thái rõ ràng, **prewarm có chủ đích**, guard chống double release và tự đặt `maxConcurrent` vì `maxSize` chỉ giới hạn số inactive được giữ. Kết quả đúng cần được kiểm bằng **NUnit, PlayMode và Profiler trên Player build** với cả CPU, GC, memory, startup và các điều kiện giao tranh thực tế.
