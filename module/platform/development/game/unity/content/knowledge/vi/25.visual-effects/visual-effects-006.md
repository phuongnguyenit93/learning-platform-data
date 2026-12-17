# Thiết kế hiệu ứng dùng lại và quản lý bằng object pool

## Mục tiêu học tập

Trong game Unity, một viên đạn trúng tường có thể tạo **bụi**, một đòn đánh tạo **tia lửa**, và mỗi Enemy chết sinh **vụ nổ**. Nếu mỗi sự kiện đều gọi `Instantiate` cho prefab hiệu ứng rồi `Destroy` sau một khoảng thời gian cố định, game có thể xuất hiện giật khung hình, phân bổ/rác bộ nhớ và hiệu ứng cũ còn sót khi tái sử dụng sai cách.

Bài thuộc chương **Hiệu ứng hình ảnh** của module **GAME_UNITY**. Trọng tâm là **thiết kế VFX prefab có thể tái sử dụng**, quản lý vòng đời bằng **object pool** với C#/MonoBehaviour và Particle System, phân biệt với **Visual Effect Graph**, đồng thời đo CPU/GPU, bộ nhớ và chất lượng hiển thị trên thiết bị đích. Những hệ thống scene, GameObject, prefab, âm thanh và tài nguyên tải động sẽ được liên kết vào cùng quy tắc sở hữu.

Sau bài này, bạn có thể:

1. Chọn VFX thích hợp cho pooling và xác định **spawn, play, finish, reset, return**.
2. Tạo prefab Particle System dùng nhiều lần mà không để lại hạt/trail, âm thanh hoặc callback của lần trước.
3. Dùng `UnityEngine.Pool.ObjectPool<T>`, **prewarm**, **max inactive** và **max active** đúng ý nghĩa.
4. Viết pool có **giới hạn số hiệu ứng đang chạy**, tránh trả đối tượng hai lần và thu hồi khi scene kết thúc.
5. Chọn cách kết thúc hiệu ứng theo `ParticleSystem.IsAlive` hoặc `OnParticleSystemStopped`, hiểu các trường hợp sub-emitter/loop.
6. Phân biệt pooling cho Particle System và VFX Graph, kể cả cách reset tài nguyên GPU.
7. Thử nghiệm trong cảnh nhiều Enemy, thu thập số liệu Profiler và kiểm tra chất lượng ở 30/60 FPS.

> **Nguyên tắc:** pool tái sử dụng **GameObject instance**, nhưng mọi lần phát phải có **trạng thái mới sạch**. Pool không tự làm Particle System rẻ hơn trên GPU và cũng không tự giới hạn số hiệu ứng cùng xuất hiện.

---

## 1. Vì sao cần dùng lại VFX?

### Cách tạo/hủy liên tục

~~~csharp
// Minh họa đơn giản, KHÔNG dùng như giải pháp chính
// cho hàng trăm hit mỗi giây.
GameObject spawned = Instantiate(hitPrefab, hitPosition, Quaternion.identity);
Destroy(spawned, 1.5f);
~~~

Ưu điểm: code ngắn, dễ hiểu, phù hợp prototype hoặc hiệu ứng rất hiếm. Nhược điểm khi gọi nhiều:

- `Instantiate` phải tạo GameObject, Transform, ParticleSystem, Renderer và các component liên quan; `Awake/OnEnable` có thể chạy.
- `Destroy` làm đối tượng mất đi, vòng sau cần tạo lại. Việc phân bổ và thu gom bộ nhớ có thể làm tăng spike CPU/GC.
- `Destroy(..., 1.5f)` dựa vào **thời gian giả định**; nếu particle có lifetime/sub-emitter dài hơn, bị cắt; nếu ngắn hơn, object tồn tại thừa.
- Nếu code phụ trợ phát âm thanh, đăng ký sự kiện hoặc tạo một child VFX khác, lệnh Destroy đơn giản có thể không diễn đạt đủ vòng đời sở hữu.
- Tạo hàng chục VFX **trong một frame** vẫn có thể gây spike dù mỗi hiệu ứng tự thân nhỏ.

### Vòng đời của object pool

~~~mermaid
flowchart LR
  Prefab["VFX prefab"] --> Create["Tạo instance khi cần"]
  Create --> Idle["Trong pool: inactive, đã reset"]
  Idle --> Get["Get / lấy object"]
  Get --> Place["Đặt vị trí, rotation, tham số"]
  Place --> Play["Play hiệu ứng"]
  Play --> End{"Đã kết thúc?"}
  End -- Chưa --> Play
  End -- Rồi --> Return["Stop + clear + Release"]
  Return --> Idle
  Return --> Overflow["Nếu pool rảnh đầy: Destroy"]
~~~

**Pool trao đổi CPU spike lấy bộ nhớ giữ sẵn.** Dùng pool hiệu quả khi **cùng một loại prefab** xuất hiện lặp lại thường xuyên. Một cutscene độc nhất dài vài phút hoặc boss VFX có cấu trúc quá khác nhau thường không được lợi nhiều nếu cố nhét vào pool chung.

### Khi nào nên cân nhắc?

| Hiệu ứng | Tần suất | Hướng đề xuất |
| --- | --- | --- |
| Hit spark, bụi đạn, vết chạm nhẹ | Cao, nhiều lần/phút | Pool có giới hạn và có thể bỏ bớt hiệu ứng khi quá tải. |
| Vụ nổ Enemy phổ biến | Vừa/cao | Pool theo loại/prefab, có prewarm vừa đủ. |
| Muzzle flash | Cao, lặp liên tục | Pool hoặc tái sử dụng trực tiếp một emitter gắn vào vũ khí. |
| Vòng lửa tồn tại suốt boss fight | Ít instance, chạy lâu | Một prefab được sở hữu bởi boss; không buộc vào pool one-shot. |
| Cutscene đặc biệt, một lần/màn | Rất hiếm | Instantiate/Destroy thông thường có thể hợp lý. |
| VFX Graph với lượng hạt GPU lớn | Tùy thiết bị | Cân nhắc pool object, đồng thời quản lý lifecycle GPU và profiling riêng. |

**Không gộp mọi VFX vào một pool toàn cục cùng kiểu.** Mỗi nhóm prefab nên có cấu hình **capacity, reset và lifetime** đúng riêng. Ví dụ spark mảnh không nên chiếm hết chỗ của vụ nổ lớn.

## 2. Thiết kế prefab VFX "sạch" trước khi viết pool

Một prefab cho **vụ nổ ngắn 3D**, dùng Particle System, có thể được cấu trúc:

~~~text
PF_VFX_HitSpark
├── ParticleSystem (root)
├── PooledParticleFx (adapter kiểm soát reset)
├── SparkSecondary (child ParticleSystem, optional)
├── Trail (child TrailRenderer, optional)
└── Mesh/SpriteRenderer phụ (nếu có)
~~~

### Cấu hình cốt lõi trong Inspector

| Thành phần | Cấu hình ban đầu | Tại sao |
| --- | --- | --- |
| **Main > Looping** | **Off** cho root và mọi child emitter cần tự kết thúc. | Pool có thể nhận biết hiệu ứng hoàn tất. |
| **Main > Play On Awake** | **Off**. | Không phát hạt lúc instantiate/prewarm hoặc khi vừa bật object. |
| **Main > Duration** | Theo thiết kế hiệu ứng, ví dụ `0,25 s`. | Thời lượng phát, **không phải tổng thời gian tồn tại mọi hạt**. |
| **Main > Start Lifetime** | Theo từng phần tử, ví dụ `0,35–0,60 s`. | Hạt có thể sống sau khi emission ngừng. |
| **Main > Stop Action** | **None** khi pool tự quản lý. | Không để ParticleSystem tự `Destroy`/`Disable` object ngoài ý muốn. |
| **Simulation Space** | `World` hoặc `Local` theo loại hiệu ứng. | World giữ hạt tại vị trí thế giới; Local đi theo Transform emitter. |
| **Emission/Bursts** | Số hạt đủ cho cảnh đọc được. | Đây là nhân tố chi phí render/simulation. |
| **Renderer/Material** | Shader/texture hợp pipeline (URP/HDRP/Built-in). | Pool không sửa được shader thiếu hoặc overdraw. |
| **Culling Mode** | Kiểm tra offscreen behavior theo loại. | VFX one-shot có thể cần tiếp tục tính để có thể tự kết thúc. |

**Thí nghiệm về lifetime:** với Duration = `0,25 s` và một số hạt sống `0,60 s`, đừng thu hồi object ở mốc `0,25 s`. Cần chờ **mọi hạt đã chết và không còn hạt mới được tạo**; nếu có child emitter/sub-emitter, cần tính cả chúng.

### Phân biệt các trạng thái khi đặt lại

- **`Stop(…, StopEmitting)`**: ngừng phát hạt mới nhưng để các hạt hiện có sống tiếp; phù hợp tắt ngọn lửa và cho khói tan.
- **`Stop(…, StopEmittingAndClear)`**: ngừng phát và **xóa hạt đang sống**, phù hợp **reset giữa hai lần sử dụng**.
- **`Play(withChildren: true)`**: phát hệ gốc và các Particle Systems con theo cấu trúc prefab.
- **`IsAlive(withChildren: true)`**: hỏi còn hạt sống hoặc còn khả năng sinh hạt không; giúp quyết định lúc trả pool.
- **`ParticleSystemStopAction.Callback`**: có thể gọi `OnParticleSystemStopped` khi hệ thống kết thúc, nhưng đòi cấu hình đúng ở **Main > Stop Action**.

Nguồn: [ParticleSystem.Stop](https://docs.unity3d.com/6000.0/ScriptReference/ParticleSystem.Stop.html), [ParticleSystem.IsAlive](https://docs.unity3d.com/6000.0/ScriptReference/ParticleSystem.IsAlive.html), [OnParticleSystemStopped](https://docs.unity3d.com/6000.0/ScriptReference/MonoBehaviour.OnParticleSystemStopped.html).

### Local/World và hiệu ứng dùng lại

Một hit spark thường được spawn tại **world position** trúng đạn. Nếu pool root nằm dưới một GameObject có scale khác `(1,1,1)`, vị trí/kích cỡ instance có thể khác dự kiến. Dùng pool root có **Transform scale = (1,1,1)** và khôi phục scale của prefab khi lấy ra.

Khi thiết kế **muzzle flash theo nòng súng**, một cách đơn giản hơn pooling nhiều instance là giữ **một emitter cố định** trên muzzle rồi gọi Stop/Clear/Play khi bắn. Nếu cần VFX bay theo đạn, phải định nghĩa lúc nào nó detach khỏi viên đạn và trả về pool; không gắn một instance đang chờ thu hồi vào object sắp bị Destroy.

## 3. Pool của Unity: những giới hạn dễ hiểu sai

Unity cung cấp `UnityEngine.Pool.ObjectPool<T>` để tái sử dụng object; API có các callback:

~~~text
ObjectPool<T>(
    createFunc,
    actionOnGet,
    actionOnRelease,
    actionOnDestroy,
    collectionCheck,
    defaultCapacity,
    maxSize)
~~~

| Tham số | Ý nghĩa |
| --- | --- |
| `createFunc` | Tạo instance khi pool không có object rảnh. |
| `actionOnGet` | Chuẩn bị object được lấy ra. |
| `actionOnRelease` | Reset, disable khi object được trả về. |
| `actionOnDestroy` | Dọn object **không còn chỗ để giữ** khi Release. |
| `collectionCheck` | Kiểm tra Release trùng trong **Editor**, giúp phát hiện lỗi vòng đời. |
| `defaultCapacity` | Dung lượng dữ liệu nội bộ ban đầu, **không phải prewarm số GameObject này**. |
| `maxSize` | Giới hạn **số object rảnh được giữ trong pool**, không phải giới hạn hiệu ứng đang chạy. |

Giả sử `maxSize = 24`: nếu code gọi `Get()` 100 lần và chưa Release lần nào, pool vẫn có thể tạo **100 instance đang active**. Muốn giới hạn 30 vụ nổ đồng thời, phải có **quota hoạt động riêng**:

~~~text
ActiveCount >= MaxActive?
   Có  → Bỏ bớt VFX phụ / chọn LOD / trì hoãn theo chính sách.
   Không → Lấy từ pool và phát.
~~~

Không âm thầm mở rộng pool vô hạn khi người chơi bắn liên tục. Với VFX phụ mang tính trang trí, **drop** hiệu ứng khi quá ngân sách thường tốt hơn tạo thêm 100 clone. Với VFX báo hiệu gameplay quan trọng, phải có phương án **giảm chất lượng nhưng vẫn giữ thông tin**, ví dụ flash nhỏ thay vì hoàn toàn biến mất.

Nguồn: [ObjectPool<T>](https://docs.unity3d.com/6000.0/ScriptReference/Pool.ObjectPool_1.html), [ObjectPool<T> constructor](https://docs.unity3d.com/6000.0/ScriptReference/Pool.ObjectPool_1-ctor.html).

## 4. C# thực hành: adapter reset cho prefab

Tạo `PooledParticleFx.cs` và gắn lên **root GameObject có ParticleSystem**. Adapter này giữ danh sách các Particle System và Trail Renderer thuộc prefab để không phải tìm component mỗi lần phát.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(ParticleSystem))]
public sealed class PooledParticleFx : MonoBehaviour
{
    private ParticleSystem root;
    private ParticleSystem[] systems;
    private TrailRenderer[] trails;

    private void Awake()
    {
        root = GetComponent<ParticleSystem>();
        systems = GetComponentsInChildren<ParticleSystem>(true);
        trails = GetComponentsInChildren<TrailRenderer>(true);
    }

    public void ResetForPool()
    {
        if (systems != null)
        {
            foreach (ParticleSystem ps in systems)
            {
                if (ps != null)
                    ps.Stop(false,
                        ParticleSystemStopBehavior.StopEmittingAndClear);
            }
        }

        if (trails != null)
        {
            foreach (TrailRenderer trail in trails)
            {
                if (trail != null)
                    trail.Clear();
            }
        }
    }

    public void PlayEffect()
    {
        if (root != null)
            root.Play(true);
    }

    public bool IsAlive()
    {
        if (systems == null)
            return false;

        // Kiểm tra cả child emitter, không chỉ root.
        foreach (ParticleSystem ps in systems)
        {
            if (ps != null && ps.IsAlive(false))
                return true;
        }
        return false;
    }
}
~~~

**Thiết kế có chủ đích:** `ResetForPool` xóa sạch mọi child emitter và trail được đóng gói bên dưới prefab; chỉ root `Play(true)` sẽ kích hoạt hệ gốc và các child Particle System phù hợp. Script này **không quản lý SoundSource, Animator hay VFX Graph** nếu bạn tự thêm chúng vào prefab; các thành phần đó cần adapter/reset tương ứng.

**Giới hạn:** nếu gameplay tự tạo **Particle System child mới sau Awake**, mảng cached không tự cập nhật. Mẫu phù hợp prefab có hệ thống con xác định từ trước. Với effect phụ thuộc **sub-emitter bên ngoài prefab**, phải đưa nó vào quyền sở hữu của pool hoặc quản lý hoàn tất riêng; nếu không, hiệu ứng có thể còn phát sau khi root được tái sử dụng.

## 5. C# thực hành: pool theo scene, có quota active và prewarm

Tạo `PooledParticleFxPool.cs` trên **GameObject manager thuộc scene**. Gắn `PooledParticleFx` lên prefab đã tạo; dùng **một manager cho mỗi loại VFX prefab** cần giới hạn độc lập.

~~~csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;

public sealed class PooledParticleFxPool : MonoBehaviour
{
    [SerializeField] private PooledParticleFx prefab;

    [Header("Giới hạn")]
    [SerializeField, Min(0)] private int prewarmCount = 8;
    [SerializeField, Min(1)] private int maxActive = 24;
    [SerializeField, Min(1)] private int maxInactive = 16;

    private ObjectPool<PooledParticleFx> pool;
    private readonly HashSet<PooledParticleFx> active =
        new HashSet<PooledParticleFx>();

    private readonly Dictionary<PooledParticleFx, Coroutine> waiters =
        new Dictionary<PooledParticleFx, Coroutine>();

    public int ActiveCount => active.Count;
    public int InactiveCount => pool == null ? 0 : pool.CountInactive;

    private void Awake()
    {
        if (prefab == null)
        {
            Debug.LogError("Chưa gán prefab VFX.", this);
            enabled = false;
            return;
        }

        // Mẫu dành cho hiệu ứng một lần, không looping.
        foreach (ParticleSystem ps in
                 prefab.GetComponentsInChildren<ParticleSystem>(true))
        {
            if (ps.main.loop || ps.main.playOnAwake)
            {
                Debug.LogError(
                    "Prefab phải tắt Looping và Play On Awake.",
                    prefab);
                enabled = false;
                return;
            }
        }

        pool = new ObjectPool<PooledParticleFx>(
            CreateInstance,
            OnGet,
            OnRelease,
            OnDestroyInstance,
            collectionCheck: true,
            defaultCapacity: Mathf.Max(1, maxInactive),
            maxSize: maxInactive);

        // Get N object KHÁC nhau rồi mới Release N object;
        // nếu Get/Release từng cặp sẽ chỉ prewarm một object.
        int warmCount = Mathf.Min(
            prewarmCount, Mathf.Min(maxActive, maxInactive));

        var warming = new List<PooledParticleFx>(warmCount);
        for (int i = 0; i < warmCount; i++)
            warming.Add(pool.Get());

        foreach (PooledParticleFx fx in warming)
            pool.Release(fx);
    }

    private PooledParticleFx CreateInstance()
    {
        PooledParticleFx fx = Instantiate(prefab, transform);
        fx.gameObject.SetActive(false);
        return fx;
    }

    private void OnGet(PooledParticleFx fx)
    {
        fx.gameObject.SetActive(true);
        fx.ResetForPool();
    }

    private void OnRelease(PooledParticleFx fx)
    {
        fx.ResetForPool();
        fx.transform.SetParent(transform, false);
        fx.gameObject.SetActive(false);
    }

    private void OnDestroyInstance(PooledParticleFx fx)
    {
        if (fx != null)
            Destroy(fx.gameObject);
    }

    // Được gọi tại hitpoint với orientation tùy hiệu ứng.
    // null nghĩa là không phát vì hết budget/manager chưa sẵn.
    public PooledParticleFx PlayAt(
        Vector3 worldPosition, Quaternion worldRotation)
    {
        if (!isActiveAndEnabled || pool == null ||
            active.Count >= maxActive)
            return null;

        PooledParticleFx fx = pool.Get();
        active.Add(fx);

        fx.transform.SetPositionAndRotation(
            worldPosition, worldRotation);
        fx.transform.localScale = prefab.transform.localScale;

        fx.ResetForPool();
        fx.PlayEffect();

        waiters.Add(fx, StartCoroutine(ReturnWhenFinished(fx)));
        return fx;
    }

    private IEnumerator ReturnWhenFinished(PooledParticleFx fx)
    {
        // IsAlive: còn hạt sống hoặc còn khả năng phát hạt.
        while (fx != null && fx.IsAlive())
            yield return null;

        if (fx != null)
        {
            waiters.Remove(fx);
            ReturnInternal(fx);
        }
        // Không Destroy instance của pool từ code bên ngoài:
        // nếu bị Destroy đột ngột, bộ đếm pool sẽ không còn đúng.
    }

    public void StopAndReturn(PooledParticleFx fx)
    {
        if (fx == null || !active.Contains(fx))
            return;

        if (waiters.TryGetValue(fx, out Coroutine routine))
        {
            StopCoroutine(routine);
            waiters.Remove(fx);
        }

        ReturnInternal(fx);
    }

    private void ReturnInternal(PooledParticleFx fx)
    {
        // Guard Release trùng, kể cả callback hoàn tất nhiều lần.
        if (!active.Remove(fx))
            return;

        pool.Release(fx);
    }

    private void OnDisable()
    {
        StopAllCoroutines();
        waiters.Clear();

        if (pool == null)
            return;

        // Copy vì ReturnInternal sửa HashSet.
        var outstanding = new List<PooledParticleFx>(active);
        foreach (PooledParticleFx fx in outstanding)
        {
            if (fx != null)
                ReturnInternal(fx);
        }
    }

    private void OnDestroy()
    {
        // OnDisable đã trả active; Clear dọn các item rảnh.
        if (pool != null)
            pool.Clear();
    }
}
~~~

### Phân tích từng trách nhiệm

**Pool được xây trong Awake**: chỉ làm việc khi đã có prefab hợp lệ, kiểm tra mọi emitter tắt Looping/Play On Awake. Mẫu này **không áp dụng cho hiệu ứng looping lâu dài**; loại đó cần policy Stop/Return riêng.

**Prewarm thật sự**: lấy `warmCount` item cùng lúc để buộc ObjectPool tạo đủ instance, sau đó mới Release. Nếu chỉ `Get() → Release()` lặp tám lần, bạn thường chỉ tái sử dụng **một** instance, không tạo tám instance.

**`maxInactive` và `maxActive`**: khi số object rảnh vượt maxSize, callback OnDestroy dọn phần dư; khi số đang phát vượt maxActive, `PlayAt` trả null. Giới hạn active ở đây là **giới hạn cho một pool** và không chặn chi phí những hiệu ứng khác trong scene.

**Reset bắt buộc**: gọi Stop+Clear, xóa Trail, đưa về pool root rồi disable. Khi lấy ra, gán world position/rotation và khôi phục scale; tránh hiển thị vệt từ lần trước.

**Hoàn tất**: coroutine chờ mọi cached Particle System không còn sống rồi Release. Không chờ một số giây cố định; với child emitter có lifetime dài, đây là cách chờ phù hợp **nếu toàn bộ hệ thống con đã được đóng gói trong prefab**.

**Đời sống scene**: pool thuộc scene; khi manager bị disable/unload, coroutine dừng, các instance active được trả về và inactive bị dọn khi pool hủy. Mẫu giả định **không có script khác tự Destroy, SetActive(false), thay parent hoặc giữ dài hạn instance đang thuộc pool**. Nếu gameplay cần cắt VFX sớm, gọi `StopAndReturn(fx)` qua owner.

**Lưu ý kỹ thuật**: `ObjectPool<T>` không thread-safe; chỉ gọi các API GameObject/ParticleSystem và pool này trên **Unity main thread**. Trong build thực tế, cần thử khi scene unload, pause và object đã bị phá hủy bởi hệ khác; những hành động đó phải theo policy owner, không để pool tự đoán.

### Nếu cần một VFX đi theo mục tiêu

Mẫu `PlayAt` spawn **theo world position**, không tự gắn vào Player/Enemy. Để tạo aura đi theo Player:

- Chọn cách đơn giản: một emitter cố định trên prefab Player, bật/tắt theo trạng thái.
- Hoặc mở rộng pool với `AttachTo(Transform target)` và `Detach/Return`: lưu/khôi phục parent, scale, local transform, hủy liên kết khi target bị despawn.
- Với hạt World Space, di chuyển emitter không làm các hạt cũ di chuyển theo như Local Space; lựa chọn simulation space phải là quyết định thiết kế hiệu ứng.

## 6. Gọi từ gameplay đúng ranh giới

Ví dụ hit-scan dùng một HitPoint trong world space:

~~~csharp
// Đoạn nối trong phương thức xác nhận va chạm của vũ khí.
// pool là PooledParticleFxPool đã gán qua Inspector.
if (pool != null)
{
    Quaternion orientation =
        Quaternion.FromToRotation(Vector3.up, hitNormal);

    pool.PlayAt(hitPosition, orientation);
}
~~~

**Damage không được phụ thuộc việc VFX có được phát hay không.** Nếu quota đầy và `PlayAt` trả null, hệ thống combat vẫn phải xử lý trúng đòn, máu, knockback và multiplayer state bình thường. VFX là **phần trình bày**, không phải nguồn sự thật cho logic gameplay.

### Phân nhóm hiệu ứng theo mức quan trọng

| Nhóm | Ví dụ | Khi quota đầy |
| --- | --- | --- |
| **Quan trọng để đọc gameplay** | Cảnh báo vùng nổ, đòn phản công, telegraph boss. | Giữ phương án hiển thị nhỏ hơn/đơn giản hơn; không bỏ thông tin nguy hiểm. |
| **Tác động phản hồi** | Tia lửa trúng đạn, vụ nổ Enemy thường. | Giảm số lượng hạt, chọn loại Lite hoặc bỏ bớt lần liên tiếp. |
| **Trang trí** | Bụi chân, lá rơi, cát bay. | Có thể bỏ hẳn khi budget đã đầy. |

Một cách nâng cao là cho **pool riêng theo priority** hoặc một hệ thống `FxBudgetService` quyết định ai được phát. Không để toàn bộ VFX hit nhỏ tiêu hết budget khiến hiệu ứng cảnh báo boss bị mất.

## 7. Khi nào dùng Callback thay vì coroutine?

Unity cung cấp `ParticleSystemStopAction.Callback` và `MonoBehaviour.OnParticleSystemStopped()`:

~~~csharp
// Đặt trong component trên CÙNG GameObject với ParticleSystem.
private void Awake()
{
    ParticleSystem ps = GetComponent<ParticleSystem>();
    var main = ps.main;
    main.stopAction = ParticleSystemStopAction.Callback;
}

private void OnParticleSystemStopped()
{
    // Gọi owner pool Return, không Destroy trực tiếp.
}
~~~

**Ưu điểm:** không phải polling `IsAlive` từng frame cho mỗi effect. **Nhược điểm:** callback chạy cho Particle System có Stop Action = Callback trên cùng GameObject; nếu prefab có nhiều child emitters hoặc sub-emitters, callback của **root** chưa chắc trùng thời điểm **toàn bộ hiệu ứng phụ** đã hoàn tất. Phải dùng một coordinator kiểm tra children hoặc thiết kế một thời điểm kết thúc đáng tin cậy.

**Không kết hợp cả callback lẫn coroutine tự Release cùng một instance** mà không có guard. Bản mẫu ở mục 5 chọn **polling** để thể hiện trường hợp có nhiều child emitter; `active.Remove(fx)` là rào chắn chống Release trùng ở API của pool. Với hiệu ứng được kiểm thử chỉ có một ParticleSystem, callback là lựa chọn gọn hơn.

### Những trường hợp không thể "tự kết thúc"

- ParticleSystem `Looping = On`, phát hạt liên tục.
- ParticleSystem có **Emission liên tục** do script hoặc một child đang được phát lặp.
- VFX có Trail/LineRenderer hoặc AudioSource riêng kéo dài hơn ParticleSystem.
- VFX Graph có hệ spawn nội bộ tiếp tục chạy sau khi chỉ tắt GameObject cha theo cơ chế chưa được reset đúng.

Những hiệu ứng này cần **lệnh kết thúc có chủ sở hữu** (`StopEmitting`, event kết thúc, detach, hoặc reset) thay vì kỳ vọng `IsAlive()` sẽ tự về false.

## 8. Phân biệt Particle System và Visual Effect Graph

Unity có hai hệ hiệu ứng phổ biến:

| Khía cạnh | Particle System | Visual Effect Graph |
| --- | --- | --- |
| Kiểu workflow | Component và các module điều khiển hạt. | Graph mô tả spawn/init/update/output, thường tính mô phỏng trên GPU. |
| Mức độ tích hợp 2D/3D | Phổ biến trong nhiều pipeline, phù hợp hiệu ứng nhỏ/vừa. | Tùy SRP/package/platform; phù hợp một số hiệu ứng GPU lượng hạt cao. |
| API thường dùng | `Play`, `Stop`, `Clear`, `IsAlive`, `OnParticleSystemStopped`. | `VisualEffect.Play`, `Stop`, `Reinit`, `SendEvent`, exposed properties. |
| Tiêu chí "kết thúc" | Có thể xem `IsAlive` và child systems. | Cần quy ước riêng với graph/Spawn event; không dùng `ParticleSystem.IsAlive`. |
| Khi pooling | Reset particles, child systems và trails. | Reset graph state, exposed overrides/event, tính đến trạng thái GPU và lịch phát. |

**Visual Effect Graph không phải tên khác của Particle System.** Ví dụ sau chỉ diễn giải cách chuẩn bị một instance VisualEffect đã được quản lý bởi **pool riêng**:

~~~csharp
// Đoạn minh họa trong một adapter VisualEffect,
// yêu cầu package Visual Effect Graph phù hợp.
// using UnityEngine.VFX;

visualEffect.Stop();   // gửi stop event cho Spawn systems
visualEffect.Reinit(); // reset graph và gửi initial event
// Đặt transform/properties trước khi Reinit nếu initial
// event có thể spawn hạt theo vị trí và dữ liệu mới.
~~~

**Cẩn trọng:** `VisualEffect.Stop()` gửi sự kiện ngừng cho Spawn systems, **không đồng nghĩa ngay lập tức tất cả hạt GPU biến mất**. `Reinit()` reset graph nhưng đồng thời **phát initial event**; nếu asset dùng initial event để spawn, lời gọi này có thể tạo hạt ngay. Vì vậy không được áp dụng y nguyên `Stop → Reinit` vào **bước Release** rồi cho rằng object đã đứng yên hoàn toàn. Hãy thiết kế adapter với thứ tự **disable/clear/reset/prepare/activate** phù hợp chính Visual Effect Asset, và thử trong build với chế độ culling/visibility thực tế.

VFX Graph thường sử dụng số liệu GPU, buffers, overdraw và bounds khác Particle System. Dùng Profiler/Frame Debugger/GPU capture để đo thay vì suy ra hiệu năng từ `aliveParticleCount` hoặc CPU marker của MonoBehaviour.

Nguồn: [VisualEffect](https://docs.unity3d.com/6000.0/ScriptReference/VFX.VisualEffect.html), [VisualEffect.Stop](https://docs.unity3d.com/6000.0/ScriptReference/VFX.VisualEffect.Stop.html), [VisualEffect.Reinit](https://docs.unity3d.com/6000.0/ScriptReference/VFX.VisualEffect.Reinit.html).

## 9. Asset loading và object pooling

Một prefab VFX có thể được gán trực tiếp qua Inspector, được lấy từ `Resources` hoặc **Addressables**.

### Prefab gán qua Inspector

Ví dụ bài ở mục 5 phù hợp: scene giữ tham chiếu tới prefab asset, khi Play mới prewarm clone. `ObjectPool.Clear` dọn inactive, còn scene dọn manager và các GameObject con còn sống khi unload.

### Prefab tải bằng Addressables

Có hai mô hình cần phân biệt:

1. **`Addressables.LoadAssetAsync<GameObject>` + `Object.Instantiate` nhiều bản sao.** Giữ **asset handle** suốt thời gian pool và các clone có thể dùng dependency; khi dọn, **Destroy toàn bộ clone rồi mới Release handle**. Không release ngay sau một lần Instantiate.
2. **`Addressables.InstantiateAsync` tạo instance được Addressables theo dõi.** Trả instance về pool **không phải ReleaseInstance**; chỉ `ReleaseInstance` khi quyết định loại bỏ clone khỏi pool hoặc dỡ toàn bộ pool. Cần lưu handle/ownership chính xác cho từng instance, tránh double release.

**Với cả hai:** nếu scene bị unload khi asset còn đang tải, phải có **request generation/cancel policy**: không Instantiate vào scene mới bằng kết quả cũ; dọn handle sau khi operation hoàn tất. Không đặt pool persistent một cách tùy tiện rồi lưu Transform của Player/scene đã unload.

### Pool theo scene hay toàn game?

| Kiểu | Lợi ích | Rủi ro |
| --- | --- | --- |
| **Scene-owned** | Dễ dọn khi đổi level; không giữ reference scene cũ. | Có thể cần prewarm lại ở scene mới. |
| **Persistent service** | Dùng chung nhiều scene, giảm prewarm lại. | Phải quản lý scene binding, memory footprint và reset khi chuyển run. |
| **Pool theo chunk/level streaming** | Dùng cho world lớn, dọn theo vùng. | Phải có owner và quy tắc release khi chunk bị unload. |

**Chọn mặc định theo scene** cho VFX phụ thuộc bản đồ và cần kết thúc khi rời level. Chỉ dùng persistent pool khi có lý do đo được; nếu không, các prefab VFX cũ có thể giữ texture/material/bundle không còn cần thiết ở menu.

## 10. Tối ưu mà không làm giảm tính đọc của hiệu ứng

Pool giảm tần suất Instantiate/Destroy nhưng **không tự làm hạt ít hơn**:

| Nút thắt | Điều cần đo và điều chỉnh |
| --- | --- |
| **CPU spawn/GC** | Số lần Instantiate/Destroy, allocations, prewarm, pool occupancy. |
| **CPU Particle simulation** | Số particle/emitters, collision module, noise, sub-emitters, script callbacks. |
| **GPU fill-rate/overdraw** | Số pixel transparent chồng nhau, kích thước particle trên màn hình, blend mode. |
| **GPU shaders** | Texture fetch, soft particles, lighting, distortion, post-processing. |
| **Memory** | Số GameObject nằm rảnh trong pool, particle buffers, mesh/texture, Addressables handles. |
| **Scene loading spikes** | Prewarm quá nhiều trong một frame, shader compilation/upload, Awake/OnEnable. |
| **Visual correctness** | Trails, hạt sót, rotation, simulation space, material, Render Queue. |

### Chiến lược LOD cho VFX

- **Near:** nhiều hạt, sub-emitter và distortion nếu phần cứng cho phép.
- **Mid:** giảm emission count, bỏ các tầng hạt trang trí và một số shader pass đắt.
- **Far:** một burst đơn giản, sprite/flipbook hoặc không phát nếu không ảnh hưởng gameplay.
- **Offscreen:** cân nhắc bỏ **VFX phụ** từ đầu, nhưng không để điều kiện visibility quyết định logic damage/combat.
- **Low-end mobile:** giảm particle size chiếm màn hình, overdraw và số lượng cùng lúc, chọn shader phù hợp.

Một hiệu ứng đẹp trong Scene view có thể gây overdraw lớn trên mobile khi Camera tới gần. Hãy đo **GPU frame time**, không chỉ số lượng particle theo CPU. Các giới hạn chỉ là **tham số thí nghiệm**: project quyết định theo camera/gameplay và thiết bị đích.

### Prewarm có phải lúc nào cũng tốt?

Không. Prewarm dời chi phí tạo clone từ **thời điểm combat** sang **thời điểm khởi tạo pool**. Nếu prewarm 500 instance ngay trong Awake của scene, màn loading có thể giật hoặc kéo dài. Tốt hơn:

- Bắt đầu với mức vừa đủ dựa trên peak concurrent effect **đo được**.
- Có thể prewarm theo **nhiều frame trong loading screen** với scheduler riêng.
- Giữ `maxInactive` thấp hơn hoặc bằng mức có lý do; giảm memory giữ rảnh.
- Đếm **dropped requests** và điều chỉnh quota để không mất tín hiệu gameplay quan trọng.

## 11. Kiểm thử và chẩn đoán

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| **V01** | Gọi 20 hit spark liên tục, dưới quota. | Đúng vị trí/rotation, không có hạt cũ từ lần phát trước. |
| **V02** | Phát lại cùng instance tại hai vị trí xa nhau. | Không có vệt trail/hạt sót nối giữa hai vị trí. |
| **V03** | Prefab có child/sub-emitter sống lâu hơn root. | Không trả pool trước khi child hoàn tất. |
| **V04** | Quota active = 8, gửi 20 request cùng frame. | Không vượt 8 active; request dư theo policy drop/LOD. |
| **V05** | Max inactive = 4, trả 10 instance. | Giữ tối đa 4 inactive; phần dư bị dọn theo callback. |
| **V06** | Cố trả cùng instance hai lần. | Guard không cho double-release; không lỗi state hoặc instance trùng. |
| **V07** | Chuyển scene khi VFX đang phát. | Pool scene-owned dọn active và inactive; không còn object scene cũ. |
| **V08** | Disable rồi enable pool manager. | Không để coroutine/active state cũ gây Release lần hai. |
| **V09** | Pause bằng Time.timeScale = 0. | Particle simulation/timer hành xử theo `useUnscaledTime` và chính sách pause đã định. |
| **V10** | Tạo 100 hit với nhiều effect transparent. | Đo GPU overdraw và frame time; pooling không bị xem là cách sửa fill-rate. |
| **V11** | VFX cần theo Player nhưng Player bị Destroy. | Không giữ Transform cũ; effect được detach/return đúng policy. |
| **V12** | VFX prefab là Addressable, unload scene khi load chưa xong. | Không spawn từ callback cũ; asset/instance handles được dọn. |
| **V13** | VFX Graph dùng initial event để spawn. | Quy trình Reinit/release không tự phát hiệu ứng khi pool đang rảnh. |
| **V14** | Build Android/PC, 30/60 FPS. | Không hitch/GC vượt ngân sách, chất lượng VFX đạt yêu cầu. |

### Ghi log khi cần, không log mỗi frame

~~~text
[FxPool] Spawn type=HitSpark active=7 inactive=2
[FxPool] Drop type=HitSpark reason=MaxActive
[FxPool] Return type=HitSpark active=6 inactive=3
[FxPool] SceneUnload: stop, clear, release
~~~

Trong bản chạy đo hiệu năng, dùng **counters tổng hợp** theo giây/scene thay vì `Debug.Log` cho mỗi hạt. Log thêm `GetInstanceID()` nếu cần debug vòng đời, nhưng **đây không phải định danh bền vững** cho save/replay.

### Công cụ Unity nên dùng

| Công cụ | Câu hỏi trả lời |
| --- | --- |
| **Profiler CPU Usage** | Có spike từ Instantiate/Destroy, Particle simulation, script/coroutine không? |
| **Profiler GPU Usage** | Có nghẽn ở transparent, shader, post-processing hoặc VFX GPU không? |
| **Frame Debugger** | VFX được vẽ qua những pass/Render Queue nào? Có overdraw đáng kể không? |
| **Memory Profiler** | Pool giữ bao nhiêu object/texture/bundle, có tăng theo mỗi chu kỳ scene không? |
| **Game View / Device Build** | VFX có đúng layer/sorting, camera, alpha và chất lượng trên thiết bị thật không? |

## 12. Bài thực hành: 100 lần va chạm trong hành lang

### Dữ kiện

Game hành động 3D Unity có scene `SCN_CombatHall` và hai loại VFX:

| Loại | Prefab | Đặc tính |
| --- | --- | --- |
| **HitSpark** | `PF_VFX_HitSpark` | Burst ngắn, root + child emitter, màu vàng, phục vụ phản hồi va chạm. |
| **EnemyExplosion** | `PF_VFX_EnemyExplosion` | Burst lớn hơn, có trail hoặc sub-emitter, phát khi Enemy chết. |

Dữ liệu thử ban đầu **giả định**, cần điều chỉnh theo build:

- HitSpark: `prewarm = 8`, `maxActive = 20`, `maxInactive = 12`.
- EnemyExplosion: `prewarm = 3`, `maxActive = 6`, `maxInactive = 5`.
- Kịch bản có **100 hit** được phân bố trong **10 giây**, sau đó thử burst **30 hit trong một frame**.
- Test thêm **8 EnemyExplosion** gần như cùng lúc.
- Có một thử nghiệm riêng `Time.timeScale = 0` trong 2 giây khi các hạt đang sống.
- Mục tiêu kiểm tra `30 FPS` và `60 FPS`, thử trên mobile nếu dự án hỗ trợ.
- **Không có số liệu frame time, GC hoặc memory thực đo** trong đề; nhóm phải tự thu từ Profiler/bản build.

### Yêu cầu

1. Tạo hai prefab, tắt Looping và Play On Awake; kiểm tra Stop Action, child systems, Simulation Space, shader/sorting và lifetime.
2. Gắn `PooledParticleFx`, đặt hai `PooledParticleFxPool` riêng ở scene; cấu hình capacity như dữ kiện.
3. Lấy HitSpark từ pool mỗi khi đạn trúng, quay burst theo hit normal. Combat damage phải đúng kể cả khi `PlayAt` trả null do hết quota.
4. Phát 100 hit trong 10 giây. Đếm object được tạo, số đang active, số rảnh và số bị drop. Kiểm tra hai lần spawn xa nhau không nối bằng trail cũ.
5. Gửi 30 hit **trong một frame**; chứng minh HitSpark active không vượt 20. Giải thích tại sao pool `maxInactive = 12` không phải giới hạn 12 active.
6. Phát 8 EnemyExplosion gần nhau: kiểm tra giới hạn 6 active và policy đối với 2 request dư; nếu là tín hiệu gameplay quan trọng, bổ sung fallback rẻ.
7. Kiểm thử child emitter dài hơn root: effect chỉ được trả pool khi tất cả hạt cần thiết đã chết.
8. Chạy pause 2 giây, quan sát `useUnscaledTime` và xác định yêu cầu thiết kế: hạt dừng hay vẫn chạy khi gameplay pause.
9. Chuyển scene đúng lúc có VFX đang sống, kiểm tra OnDisable/OnDestroy của manager và tránh callback trả pool sau scene unload.
10. Nếu dùng VFX Graph thay thế một prefab, xây adapter riêng, xác minh `Stop/Reinit` không phát hạt ngoài ý muốn khi inactive và đo GPU.
11. So sánh **A: Instantiate/Destroy**, **B: Pool**, trong cùng scene, camera, device, số hit. Đo CPU p95 frame time, allocations/GC, GPU frame time và memory sau 5 vòng thử.
12. Viết báo cáo PASS/FAIL cho các ca V01–V14, mô tả actual/expected, cấu hình render pipeline và thiết bị.

### Tự đối chiếu

- Object pool giảm tạo/hủy **instance**, nhưng nếu hiển thị 20 vụ nổ cùng lúc thì shader/particle rendering của 20 vụ nổ vẫn tiêu thụ tài nguyên.
- `ObjectPool.maxSize` giới hạn **inactive**, còn `maxActive` trong code mới giới hạn instance đang chạy.
- Prewarm 8 nghĩa là tạo đủ 8 instance rảnh sau khởi tạo, không phải chỉ lặp Get/Release một instance.
- Không cần `Destroy` sau mỗi hit; chỉ Release khi toàn bộ hệ đã hoàn tất và được reset.
- Dữ liệu prefab dùng chung không bị thay đổi ngoài ý muốn khi đổi màu/texture cho một instance.
- Có chính sách xử lý VFX bị drop, scene unload, pooled object bị disable và tài nguyên Addressables.
- Mọi kết luận hiệu năng được dựa trên **CPU/GPU/memory thực đo** trong điều kiện so sánh công bằng.

## 13. Checklist trước khi đưa VFX pool vào game

- [ ] Đã xác định owner của từng VFX prefab và pool; scene-owned hay persistent rõ ràng.
- [ ] Hiệu ứng one-shot tắt Looping, Play On Awake và StopAction Destroy/Disable ngoài ý muốn.
- [ ] Child Particle Systems, sub-emitters, trails, mesh, audio và callbacks nằm trong chính sách reset.
- [ ] Thời điểm kết thúc dựa trên trạng thái effect thực, không chỉ một Duration giả định.
- [ ] Có quota **maxActive** riêng; không nhầm với `ObjectPool.maxSize`.
- [ ] Có prewarm hợp lý, tránh tạo hàng trăm GameObject đồng loạt trong Awake.
- [ ] Reset vị trí, rotation, scale, emission/particle state, trails và runtime parameters trước khi Play.
- [ ] Chỉ owner gọi Release; guard double-return và không tự Destroy instance đang thuộc pool.
- [ ] Scene unload, pooling của Player/Enemy và Addressables có đường cleanup rõ ràng.
- [ ] VFX Graph có adapter/lifecycle riêng, không dùng API Particle System thay thế.
- [ ] Đã đo CPU spawn/GC, GPU overdraw, memory và p95 frame time trên thiết bị đích.
- [ ] Những VFX mang thông tin gameplay quan trọng không biến mất vô điều kiện khi quá quota.

## 14. Ghi nhớ và tài liệu tham khảo

**Một hiệu ứng tái sử dụng tốt phải trả lời năm câu hỏi:**

1. **Ai sở hữu instance?** Pool nào, scene nào và prefab nào?
2. **Khi nào lấy ra?** Gameplay event nào, có vượt ngân sách không?
3. **Trước Play phải reset gì?** Particle, trail, vị trí, rotation, scale, color, shader properties, audio, callback?
4. **Khi nào hoàn tất?** Root/child/sub-emitter đã dừng chưa? Có loop không?
5. **Khi nào dọn?** Release về pool, dỡ scene, hay Destroy vì pool rảnh quá lớn?

**Tài liệu Unity chính thức:**

1. [ObjectPool<T> — Unity 6](https://docs.unity3d.com/6000.0/ScriptReference/Pool.ObjectPool_1.html): pooling, callback Get/Release/Destroy và số liệu CountActive/CountInactive.
2. [ObjectPool<T> constructor — Unity 6](https://docs.unity3d.com/6000.0/ScriptReference/Pool.ObjectPool_1-ctor.html): ý nghĩa defaultCapacity và maxSize.
3. [ObjectPool<T>.Release](https://docs.unity3d.com/6000.0/ScriptReference/Pool.ObjectPool_1.Release.html): trả object và khi pool đầy.
4. [ParticleSystem.IsAlive](https://docs.unity3d.com/6000.0/ScriptReference/ParticleSystem.IsAlive.html): còn particle sống/còn khả năng phát hạt và withChildren.
5. [ParticleSystem.Stop](https://docs.unity3d.com/6000.0/ScriptReference/ParticleSystem.Stop.html): StopEmitting và StopEmittingAndClear.
6. [OnParticleSystemStopped](https://docs.unity3d.com/6000.0/ScriptReference/MonoBehaviour.OnParticleSystemStopped.html): callback khi Particle System hoàn thành.
7. [Particle System Main module](https://docs.unity3d.com/Manual/PartSysMainModule.html): looping, Stop Action, Culling Mode, Simulation Space.
8. [VisualEffect](https://docs.unity3d.com/6000.0/ScriptReference/VFX.VisualEffect.html), [VisualEffect.Stop](https://docs.unity3d.com/6000.0/ScriptReference/VFX.VisualEffect.Stop.html) và [VisualEffect.Reinit](https://docs.unity3d.com/6000.0/ScriptReference/VFX.VisualEffect.Reinit.html): vòng đời và cách reset VFX Graph.
9. [TrailRenderer.Clear](https://docs.unity3d.com/ScriptReference/TrailRenderer.Clear.html): xóa vệt cũ khi tái sử dụng.
10. [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html) và [Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): kiểm tra CPU/GPU và các lượt vẽ VFX.
11. [Addressables Memory Management](https://docs.unity.cn/Packages/com.unity.addressables%401.21/manual/MemoryManagement.html): giữ/release asset và instance handles khi kết hợp pooling.

> Ví dụ dùng API Unity 6 và áp dụng trực tiếp cho **Particle System one-shot** có cấu trúc con cố định. Một Visual Effect Graph, VFX looping, sub-emitter ngoài prefab hoặc pool persistent cần chính sách bổ sung theo owner. Mã phải được biên dịch và thử trong project thật; vòng Content QA chuyên môn sâu thuộc STEP 6.
