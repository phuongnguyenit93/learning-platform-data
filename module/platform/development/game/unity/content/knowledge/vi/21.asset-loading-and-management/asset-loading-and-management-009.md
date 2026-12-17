# Phối hợp object pool với vòng đời asset đã tải

Trong trò chơi Unity, hàng chục viên đạn hoặc hiệu ứng va chạm có thể được tạo rồi biến mất mỗi giây. **Object pooling** giúp tái sử dụng GameObject thay vì liên tục `Instantiate` và `Destroy`. Tuy nhiên, nếu Prefab được tải bằng **Addressables**, việc trả GameObject về pool **không có nghĩa** đã giải phóng asset, texture, material hay AudioClip mà Prefab sử dụng. Ngược lại, nếu gọi `Addressables.Release` quá sớm trong khi pool còn instance, những instance đó có thể mất tài nguyên phụ thuộc.

Bài thuộc chương **Tải và quản lý tài nguyên** của **GAME_UNITY**, phục vụ phát triển và phát hành trò chơi Unity với Scene, GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ kết hợp **Addressables.LoadAssetAsync**, **UnityEngine.Pool.ObjectPool<T>** và một quy trình **mở pool → thuê/trả instance → đóng pool → release handle** có kiểm soát.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Asset/Prefab gốc**, **instance của Prefab**, **instance đang hoạt động** và **instance đang nằm chờ trong pool**.
- Giải thích vai trò của `AsyncOperationHandle`, reference count và các dependency khi tải Prefab qua Addressables.
- Chọn giữa `Addressables.InstantiateAsync` và `Addressables.LoadAssetAsync` rồi `Object.Instantiate` khi muốn pooling.
- Giữ **handle tải Prefab** đủ lâu để mọi instance dùng chung asset đó vẫn an toàn.
- Dùng `ObjectPool<GameObject>` với các callback tạo, lấy ra, trả về, hủy khi pool đầy và xóa pool.
- Thiết lập hợp đồng `OnSpawn`/`OnDespawn` hoặc tương đương để reset trạng thái ParticleSystem, Rigidbody, Coroutine, AudioSource và listener.
- Xử lý tải bất đồng bộ, thao tác spawn trước khi sẵn sàng, unload Scene và shutdown giữa lúc đang tải.
- Dựng một Scene thực hành, kiểm tra số instance active/inactive và đánh giá bộ nhớ/CPU bằng Profiler.

## 2. Hai vòng đời độc lập nhưng có quan hệ phụ thuộc

Một Prefab VFX Addressable có thể tham chiếu tới Mesh, Texture, Material, AudioClip và shader. Khi tải Prefab, bạn có **asset được giữ sống bởi handle**; khi instantiate, bạn có **GameObject runtime**. Object pool chỉ quyết định giữ hay hủy **GameObject instance**, không tự tăng/giảm reference count của Prefab đã tải.

| Đối tượng | Ai sở hữu vòng đời? | Được tạo bởi | Được giải phóng bằng |
| --- | --- | --- | --- |
| **Prefab asset đã tải** | Thành phần tải tài nguyên / pool owner | `Addressables.LoadAssetAsync<GameObject>` | `Addressables.Release(handle)` **đúng một lần** cho lượt load này. |
| **Prefab instance đang dùng** | Gameplay đã thuê instance từ pool | `Object.Instantiate(prefab)` hoặc `pool.Get()` khi cần tạo mới | `pool.Release(instance)` để tái sử dụng; cuối vòng đời mới `Destroy`. |
| **Prefab instance đang chờ** | Pool owner | Một instance đã được trả về pool | `pool.Clear()` hoặc callback hủy khi quá sức chứa. |
| **Dependency (texture/material/audio...)** | Addressables và các bên còn tham chiếu chúng | Được load cùng asset phụ thuộc | Có thể trở thành ứng viên unload khi mọi handle liên quan đã release; không nhất thiết rời RAM ngay. |

**Bất biến quan trọng:**

> Nếu một instance vẫn có thể sử dụng texture, material, mesh hoặc AudioClip của Prefab Addressable, thì pool owner phải giữ quyền sở hữu load handle tương ứng. **Chỉ release handle sau khi không còn instance đang dùng hoặc đang chờ trong pool.**

```mermaid
flowchart LR
    L["LoadAssetAsync Prefab<br/>giữ AsyncOperationHandle"]
    P["ObjectPool<GameObject><br/>tạo từ Prefab"]
    A["Active instances<br/>đạn / VFX đang dùng"]
    I["Inactive instances<br/>đang chờ tái sử dụng"]
    D["Destroy tất cả instances"]
    R["Addressables.Release<br/>Prefab handle"]
    L --> P
    P -->|"Get"| A
    A -->|"Release về pool"| I
    I -->|"Get lần nữa"| A
    A -->|"Shutdown / scene teardown"| D
    I -->|"Clear"| D
    D -->|"sau khi hủy hoàn tất"| R
```

Gọi `SetActive(false)` **không giải phóng GameObject instance**, càng không giải phóng dữ liệu của Prefab. Pool có thể làm giảm cấp phát runtime, nhưng đồng thời **giữ nhiều đối tượng và asset trong bộ nhớ lâu hơn**.

## 3. Hai chiến lược với Addressables

### 3.1. Chiến lược A: `InstantiateAsync` cho từng instance

```csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

// Ví dụ đặt trong coroutine của MonoBehaviour.
AsyncOperationHandle<GameObject> instanceHandle =
    Addressables.InstantiateAsync("VFX/Explosion");

yield return instanceHandle;

if (instanceHandle.Status == AsyncOperationStatus.Succeeded)
{
    GameObject spawned = instanceHandle.Result;
    // Sau khi xong việc: Addressables.ReleaseInstance(spawned)
    // hoặc ReleaseInstance(instanceHandle) theo cách theo dõi handle.
}
else
{
    Addressables.Release(instanceHandle);
}
```

Mỗi lời gọi `InstantiateAsync` tạo một operation/instance riêng. Nếu **giữ các instance trong pool**, bạn cũng phải **giữ các handle hoặc cơ chế tracking của chúng trong suốt thời gian pool sở hữu chúng**. Khi một instance chỉ được trả về pool, **chưa** gọi `ReleaseInstance`; vì API này có ý nghĩa **hủy instance và giải phóng lượt tham chiếu Addressables**.

Nếu dùng `trackHandle = false`, cần lưu operation handle để release; không giả định `ReleaseInstance(gameObject)` xử lý được instance không được Addressables tracking. Hơn nữa, `ReleaseInstance` không phải cách trả đối tượng về pool để tái sử dụng.

**Hợp lý khi:** số instance ít, tần suất tạo thấp, hoặc mỗi instance có vòng đời riêng rõ ràng. Có thể xây pool trên cách này nhưng phải quản lý từng handle, tăng độ phức tạp.

### 3.2. Chiến lược B: tải Prefab một lần, instantiate bằng Unity

```csharp
AsyncOperationHandle<GameObject> prefabHandle =
    Addressables.LoadAssetAsync<GameObject>("VFX/HitSpark");

yield return prefabHandle;

if (prefabHandle.Status == AsyncOperationStatus.Succeeded)
{
    GameObject prefab = prefabHandle.Result;
    GameObject copy = Object.Instantiate(prefab);

    // Có thể đưa copy vào ObjectPool để tái sử dụng.
    // Khi không dùng nữa: Object.Destroy(copy).
    // Sau khi TẤT CẢ copy đã hủy: Addressables.Release(prefabHandle).
}
else
{
    Addressables.Release(prefabHandle);
}
```

**Đây là hướng được dùng trong bài thực hành.** Các bản sao tạo bằng `Object.Instantiate` **không được Addressables tự đếm**. Do đó:

1. Pool owner giữ **một handle** cho Prefab và các dependency.
2. Trong khi Prefab handle hợp lệ, pool có thể tạo và tái sử dụng nhiều instance đồng bộ.
3. Khi kết thúc lượt sử dụng, pool ngừng cấp instance mới và hủy toàn bộ instance.
4. **Sau khi hủy xong**, pool owner mới `Addressables.Release(prefabHandle)`.

**Không gọi `Addressables.ReleaseInstance(copy)` cho bản sao tạo bằng `Object.Instantiate`**; nó không phải instance được tạo/tracking theo đường `Addressables.InstantiateAsync`. Trong ví dụ B, hủy clone bằng `Object.Destroy` và release **handle Prefab** bằng `Addressables.Release`.

### 3.3. So sánh

| Tiêu chí | InstantiateAsync từng instance | Load Prefab + Instantiate + Pool |
| --- | --- | --- |
| Đơn vị Addressables theo dõi | Mỗi yêu cầu instance/handle. | Lượt load của Prefab và dependency, **không theo dõi clone**. |
| Tạo instance mới | Theo API Addressables, xử lý dependency trước. | `Instantiate(prefab)` đồng bộ sau khi Prefab sẵn sàng. |
| Trả về pool | Giữ handle của instance chưa hủy. | `pool.Release(instance)`; Prefab handle tiếp tục được giữ. |
| Dọn kết thúc | `ReleaseInstance` cho từng instance, đúng cơ chế tracking. | Hủy tất cả clone, sau đó `Release` handle Prefab. |
| Phù hợp | Số instance vừa phải, quản lý per-instance. | Spawn dày, cùng loại Prefab tái sử dụng thường xuyên. |
| Rủi ro | Quên handle cho một instance; release quá sớm. | Release Prefab handle khi vẫn có clone; pool giữ quá nhiều bộ nhớ. |

## 4. Sở hữu và reference count: không có “release theo cảm giác”

Addressables dùng cơ chế **reference count** trên các kết quả tải và dependency. Mỗi lời gọi load thành công tương ứng một quyền sở hữu cần release. Khi ref-count xuống 0, asset có thể **đủ điều kiện** để unload, nhưng **không nhất thiết biến mất khỏi bộ nhớ ngay tức khắc** nếu có tham chiếu hoặc hệ lưu trữ/bundle khác còn giữ.

Ví dụ game có hai hệ dùng chung Prefab:

```text
LevelVfxPool → LoadAssetAsync("VFX/HitSpark") → Handle A
BossVfxPool  → LoadAssetAsync("VFX/HitSpark") → Handle B

BossVfxPool kết thúc → Release(B)
LevelVfxPool còn dùng → giữ Handle A
LevelVfxPool kết thúc → Destroy clones → Release(A)
```

Điểm cần nhớ:

- Không release **Handle A** thay cho **Handle B** nếu không rõ chủ sở hữu.
- Không gọi `Addressables.Release` hai lần trên cùng một handle.
- Không dùng `handle.Result` sau khi release; handle đã không còn hợp lệ.
- Handle nên được lưu trong **service có vòng đời ít nhất bằng những instance mà service cấp ra**.
- Nếu nhiều pool chia sẻ một asset load duy nhất, cần cơ chế **lease/reference ownership** riêng, không cho từng pool tự release handle chung một cách độc lập.

### 4.1. Một bảng theo dõi ownership hữu ích

| Thành phần | Nắm gì? | Được phép làm gì? |
| --- | --- | --- |
| **AssetPoolOwner** | Prefab handle; pool và danh sách đang thuê. | Load, tạo, cho thuê, thu hồi, đóng và release. |
| **Projectile/VFX** | Tham chiếu owner và trạng thái runtime của chính nó. | Tự yêu cầu trả về owner khi hết vòng đời; không release asset. |
| **Spawner/Weapon** | Tham chiếu pool owner. | Gọi `TrySpawn`; không Destroy/ReleaseInstance trực tiếp. |
| **SceneCoordinator** | Thứ tự đóng scene, dừng spawner. | Gọi shutdown rồi mới unload Scene. |

Chủ sở hữu rõ ràng giúp tránh hai lỗi đối nghịch: **rò rỉ handle** do không ai release, và **asset bị nhả sớm** vì nhiều nơi cùng nghĩ mình được quyền release.

## 5. Bốn trạng thái của một pool

Một pool tải Prefab bất đồng bộ nên có vòng đời rõ:

| Trạng thái | Ý nghĩa | Hành vi khi nhận yêu cầu Spawn |
| --- | --- | --- |
| **Loading** | Đang thực hiện `LoadAssetAsync`. | Trả thất bại có kiểm soát hoặc queue có giới hạn; **không block main thread**. |
| **Ready** | Prefab đã tải, ObjectPool đã tạo. | Cho thuê instance. |
| **Closing** | Không nhận thuê mới, đang thu hồi/hủy instance. | Từ chối spawn; đối tượng không được tái thuê. |
| **Closed/Failed** | Handle đã release hoặc load lỗi. | Không spawn; cần khởi tạo một lượt load mới nếu muốn sử dụng lại. |

```mermaid
stateDiagram-v2
    [*] --> Loading
    Loading --> Ready: Load thành công
    Loading --> Closed: Load lỗi / bị hủy yêu cầu
    Ready --> Closing: Chuyển Scene / tắt tính năng
    Closing --> Closed: Destroy all + Release handle
    Closed --> [*]
```

**Loading không phải Ready.** Đừng gọi `LoadAssetAsync` rồi dùng ngay `handle.Result` ở cùng dòng như thể tải luôn đồng bộ. Hạn chế dùng `WaitForCompletion()` trên gameplay path: nó có thể gây khựng frame hoặc không phù hợp với content tải từ xa.

## 6. Thiết kế ObjectPool và quy tắc reset instance

`UnityEngine.Pool.ObjectPool<T>` cung cấp các callback:

| Callback/phương thức | Khi được gọi | Việc hợp lý |
| --- | --- | --- |
| `createFunc` | Pool rỗng khi `Get`. | Instantiate Prefab đã tải. |
| `actionOnGet` | Instance được lấy ra. | Chuẩn bị trạng thái “đang thuê”; **chưa nhất thiết bật Active ngay**. |
| `actionOnRelease` | Instance được trả vào pool. | Dừng Coroutine/SFX/VFX, disable, đưa về parent giữ object. |
| `actionOnDestroy` | Instance không được giữ do pool đầy, hoặc `Clear`. | `Destroy(instance)`; không release Prefab handle tại đây. |
| `Get` | Gameplay xin một instance. | Gắn position/rotation, reset trạng thái, kích hoạt. |
| `Release` | Gameplay trả instance. | Đưa về nhóm inactive, hoặc Destroy nếu vượt `maxSize`. |
| `Clear`/`Dispose` | Dọn các instance **đang ở trong pool**. | Không tự hủy những instance **đã lấy ra mà chưa trả**. |

Đối với GameObject, **trật tự khởi tạo quan trọng**:

1. `Get` một instance **chưa active**.
2. Thiết lập Transform/parent và khôi phục trạng thái gameplay.
3. Gán owner, reset vận tốc, ParticleSystem, AudioSource, Coroutine, timer và các biến một lần.
4. Cuối cùng mới `SetActive(true)` để `OnEnable` không chạy với vị trí/trạng thái cũ.

Khi tạo instance mới từ Prefab **đang active**, `Instantiate` có thể kích hoạt `Awake/OnEnable` **trước** khi code kịp disable. Vì vậy Prefab dùng trong demo nên được **tác giả đặt root inactive**, hoặc mọi Component phải có quy tắc không thực hiện logic khi chưa được `Prepare`.

### 6.1. Những thứ không được để sót khi tái sử dụng

- **Rigidbody/Rigidbody2D:** vận tốc và vận tốc góc cũ, trạng thái ngủ, lực còn tồn.
- **ParticleSystem/TrailRenderer:** hạt hoặc vệt trail của lần trước; reset/clear theo hiệu ứng.
- **AudioSource:** OneShot hoặc clip đang phát; dừng hoặc fade đúng thiết kế.
- **Coroutine/timer:** lượt thuê cũ không được tự trả instance ở lượt thuê mới.
- **Event/delegate:** hủy đăng ký listener để không nhận event hai lần.
- **Collider/hit list:** reset cờ `hasHit`, tập mục tiêu đã trúng và các layer/collision-ignore đã đổi tạm thời.
- **Animator/Renderer:** reset parameter, material-property state, màu/tint và visibility nếu gameplay đã thay.

Một object inactive trong pool vẫn có thể giữ tài nguyên managed/native. **Pooling không phải công cụ giảm RAM mặc định**; nó chủ yếu giảm chi phí tạo/hủy lặp.

## 7. Thực hành: pool VFX Addressable với một handle Prefab

Đây là demo dành cho Unity có **Addressables package** tương thích và namespace `UnityEngine.Pool` (ví dụ Unity 2021.3 LTS trở lên). Tên API/package có thể khác giữa các bản; kiểm tra Package Manager của chính dự án trước khi sao chép.

### 7.1. Chuẩn bị Asset và Scene

1. Trong **Window > Package Manager**, cài/kiểm tra **Addressables** (`com.unity.addressables`) đúng phiên bản dự án.
2. Tạo Prefab `HitSpark` với root **inactive**; có một ParticleSystem hoặc một Sprite/Mesh ngắn và Component `PooledLifetimeEffect` ở mục 7.3.
3. Trong Addressables Groups, đánh dấu Prefab là Addressable, gán address đúng **`VFX/HitSpark`**. Để ý các dependency của Prefab.
4. Tạo Scene có GameObject `VfxPool` gắn script `AddressableVfxPool`; giữ Object pool owner **active** trong suốt thời gian load và sử dụng.
5. Tạo Empty `SpawnPoint` và `VfxPoolDemo`, gắn script demo ở mục 7.4.
6. Dùng Play Mode Script/Build phù hợp để thử Addressables. Nếu dự án đang thử remote bundle, kiểm tra đường tải và cache theo cấu hình.

```text
Scene: PoolLifecycleLab
├── Main Camera
├── Directional Light
├── VfxPool              (AddressableVfxPool)
├── SpawnPoint           (Transform)
└── VfxPoolDemo          (VfxPoolDemo)

Addressables:
└── VFX/HitSpark         (Prefab asset, PooledLifetimeEffect)
```

### 7.2. Code 1 — `AddressableVfxPool.cs`

Script này sở hữu **đúng một handle** của lượt `LoadAssetAsync`, một `ObjectPool<GameObject>` và tập instance đang thuê. Script không dùng `ReleaseInstance` vì các clone đều được tạo bằng `Object.Instantiate`.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.Pool;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressableVfxPool : MonoBehaviour
{
    [SerializeField] private string prefabAddress = "VFX/HitSpark";
    [SerializeField, Min(0)] private int prewarmCount = 6;
    [SerializeField, Min(1)] private int maxInactive = 24;

    private AsyncOperationHandle<GameObject> prefabHandle;
    private bool ownsHandle;
    private GameObject prefab;
    private ObjectPool<GameObject> pool;
    private readonly HashSet<GameObject> leased = new HashSet<GameObject>();
    private Coroutine initialization;
    private bool closing;

    public bool Ready => !closing && pool != null;
    public int ActiveCount => leased.Count;
    public int InactiveCount => pool != null ? pool.CountInactive : 0;

    private void Awake()
    {
        initialization = StartCoroutine(Initialize());
    }

    private IEnumerator Initialize()
    {
        if (string.IsNullOrWhiteSpace(prefabAddress))
        {
            Debug.LogError("Chưa đặt address cho Prefab.", this);
            yield break;
        }

        prefabHandle = Addressables.LoadAssetAsync<GameObject>(prefabAddress);
        ownsHandle = true;
        yield return prefabHandle;

        if (closing)
            yield break;

        if (prefabHandle.Status != AsyncOperationStatus.Succeeded ||
            prefabHandle.Result == null)
        {
            Debug.LogError("Tải Prefab Addressable thất bại.", this);
            ReleasePrefabHandle();
            yield break;
        }

        prefab = prefabHandle.Result;
        pool = new ObjectPool<GameObject>(
            CreateInstance,
            OnTaken,
            OnRecycled,
            OnDestroyPooled,
            collectionCheck: true,
            defaultCapacity: Mathf.Max(1, prewarmCount),
            maxSize: Mathf.Max(1, maxInactive));

        // Giữ N instance tạm thời rồi trả tất cả để prewarm
        // (Get rồi Release từng cái chỉ tạo lại 1 instance).
        int count = Mathf.Min(prewarmCount, maxInactive);
        var warming = new List<GameObject>(count);

        for (int i = 0; i < count; i++)
            warming.Add(pool.Get());

        foreach (GameObject instance in warming)
            pool.Release(instance);

        Debug.Log("VFX pool Ready. Inactive=" + InactiveCount, this);
        initialization = null;
    }

    private GameObject CreateInstance()
    {
        GameObject instance = Instantiate(prefab, transform);
        instance.name = prefab.name + " (pooled)";
        instance.SetActive(false);
        return instance;
    }

    private void OnTaken(GameObject instance)
    {
        // Để inactive; TrySpawn sẽ đặt vị trí và Prepare trước.
        instance.SetActive(false);
    }

    private void OnRecycled(GameObject instance)
    {
        instance.SetActive(false);
        instance.transform.SetParent(transform, false);
    }

    private void OnDestroyPooled(GameObject instance)
    {
        if (instance != null)
            Destroy(instance);
    }

    public bool TrySpawn(
        Vector3 position, Quaternion rotation, out GameObject instance)
    {
        instance = null;

        if (!Ready)
            return false;

        instance = pool.Get();
        if (instance == null)
            return false;

        leased.Add(instance);
        instance.transform.SetPositionAndRotation(position, rotation);

        PooledLifetimeEffect effect =
            instance.GetComponent<PooledLifetimeEffect>();

        if (effect != null)
            effect.Prepare(this);

        instance.SetActive(true);
        return true;
    }

    public bool Return(GameObject instance)
    {
        if (closing || pool == null || instance == null)
            return false;

        // Không nhận object lạ hoặc bị trả trùng.
        if (!leased.Remove(instance))
        {
            Debug.LogWarning("Instance không thuộc lượt thuê.", this);
            return false;
        }

        pool.Release(instance);
        return true;
    }

    // SceneCoordinator gọi coroutine này TRƯỚC khi unload Scene.
    public IEnumerator Shutdown()
    {
        if (closing)
            yield break;

        closing = true;

        if (initialization != null)
        {
            StopCoroutine(initialization);
            initialization = null;
        }

        DestroyAllInstances();

        // Destroy(runtime) thực sự hoàn tất ở cuối frame,
        // nên chờ ít nhất một frame trước khi release Prefab.
        yield return null;
        ReleasePrefabHandle();
    }

    private void DestroyAllInstances()
    {
        foreach (GameObject instance in leased)
        {
            if (instance != null)
                Destroy(instance);
        }
        leased.Clear();

        // Clear chỉ hủy các instance đang nằm trong pool.
        if (pool != null)
        {
            pool.Clear();
            pool = null;
        }
    }

    private void ReleasePrefabHandle()
    {
        if (!ownsHandle)
            return;

        ownsHandle = false;
        if (prefabHandle.IsValid())
            Addressables.Release(prefabHandle);

        prefab = null;
    }

    private void OnDestroy()
    {
        // Đường dự phòng khi Scene bị unload bất ngờ.
        closing = true;
        if (initialization != null)
            StopCoroutine(initialization);

        DestroyAllInstances();
        ReleasePrefabHandle();
    }
}
```

**Giải thích những điểm dễ sai:**

- `ownsHandle` được bật **ngay khi gọi LoadAssetAsync**, để `OnDestroy` còn có thể release nếu GameObject bị hủy trong lúc đang tải. Với Addressables, release một operation chưa hoàn tất là cách bỏ quyền sở hữu; nó sẽ được giải phóng sau khi công việc bên trong hoàn tất theo cơ chế của package.
- `Ready` chỉ true sau khi load thành công và `ObjectPool` tồn tại. `TrySpawn` trả false trước thời điểm đó, thay vì truy cập một Prefab null.
- Danh sách `warming` giữ đồng thời nhiều instance trong khi prewarm; nếu `Get` rồi `Release` ngay từng lượt, pool có thể chỉ tạo **một** object và lặp lại nó.
- `leased` ghi nhận **mọi instance đang được gameplay giữ**, bao gồm cả instance mới được tạo khi pool hết phần tử.
- `Return` chỉ nhận một instance thuộc `leased`; tránh trả một GameObject hai lần hoặc trả object từ pool khác.
- `maxInactive` chỉ giới hạn **số instance chờ**. Nó **không** giới hạn số instance đang được gameplay lấy ra; nếu cần ngân sách tổng, phải thêm giới hạn `ActiveCount + InactiveCount`/`CountAll` và chính sách khi thiếu.
- `Shutdown` hủy cả **active** lẫn **inactive** instance, chờ một frame để `Destroy` hoàn tất, rồi mới release handle Prefab.

**Ranh giới của demo:** đường `OnDestroy` chỉ là **fallback** trong tình huống unload bất ngờ. Vì `Destroy` runtime bị trì hoãn tới cuối frame, đường fallback **không thay thế** shutdown có phối hợp khi bạn cần đảm bảo thứ tự “instances đã hủy xong → release asset”. Trong sản phẩm, hãy giữ pool owner sống cho tới khi coroutine `Shutdown` kết thúc trước khi unload Scene hoặc giải phóng service.

### 7.3. Code 2 — `PooledLifetimeEffect.cs`: tự trả về sau một lượt

Đặt Component này trên **root Prefab HitSpark**. Nó nhận owner trong `Prepare`, chạy một lượt hoạt động rồi trả object về pool. `OnDisable` hủy Coroutine cũ để không trả nhầm ở lần tái sử dụng tiếp theo.

```csharp
using System.Collections;
using UnityEngine;

public sealed class PooledLifetimeEffect : MonoBehaviour
{
    [SerializeField, Min(0.05f)] private float lifetime = 1.2f;
    [SerializeField] private ParticleSystem particles;

    private AddressableVfxPool owner;
    private Coroutine countdown;
    private bool armed;

    public void Prepare(AddressableVfxPool poolOwner)
    {
        owner = poolOwner;
        armed = true;
    }

    private void OnEnable()
    {
        // Prefab được Instantiate lúc chưa Prepare: không chạy hiệu ứng.
        if (!armed || owner == null)
            return;

        if (particles != null)
        {
            particles.Clear(true);
            particles.Play(true);
        }

        countdown = StartCoroutine(ReturnLater());
    }

    private IEnumerator ReturnLater()
    {
        yield return new WaitForSeconds(lifetime);
        countdown = null;

        if (armed && owner != null)
            owner.Return(gameObject);
    }

    private void OnDisable()
    {
        if (countdown != null)
            StopCoroutine(countdown);

        countdown = null;
        armed = false;

        if (particles != null)
        {
            particles.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
        }
    }
}
```

**Thử nghiệm này dùng `WaitForSeconds`** nên tôn trọng `Time.timeScale`: khi game Pause với `timeScale = 0`, thời hạn trả VFX cũng tạm dừng. Nếu hiệu ứng UI cần tiếp tục trong Pause, cân nhắc `WaitForSecondsRealtime` và chính sách âm thanh/animation tương ứng.

Nếu VFX phát hạt dài hơn `lifetime`, object có thể bị trả pool trước khi hạt cuối tắt. Có thể thay timer bằng `ParticleSystem.IsAlive(true)` trong một coroutine để quyết định khi nào thực sự hoàn tất. Với projectile có Rigidbody, cần reset vận tốc, collision flags và hit-state trong một hợp đồng reset riêng, không chỉ dùng code VFX này.

### 7.4. Code 3 — `VfxPoolDemo.cs`: nút tạo hiệu ứng

```csharp
using UnityEngine;

public sealed class VfxPoolDemo : MonoBehaviour
{
    [SerializeField] private AddressableVfxPool pool;
    [SerializeField] private Transform spawnPoint;

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12f, 12f, 325f, 150f),
            GUI.skin.box);

        GUILayout.Label("ADDRESSABLE VFX POOL");

        if (GUILayout.Button("Spawn VFX"))
            SpawnOnce();

        if (pool != null)
        {
            GUILayout.Label("Ready: " + pool.Ready);
            GUILayout.Label("Active: " + pool.ActiveCount);
            GUILayout.Label("Inactive: " + pool.InactiveCount);
        }

        GUILayout.EndArea();
    }

    private void SpawnOnce()
    {
        if (pool == null || spawnPoint == null)
            return;

        Vector3 jitter = Random.insideUnitSphere * 0.7f;

        if (!pool.TrySpawn(
            spawnPoint.position + jitter,
            spawnPoint.rotation,
            out GameObject instance))
        {
            Debug.LogWarning(
                "VFX pool chưa sẵn sàng hoặc đang đóng.", this);
        }
    }
}
```

### 7.5. Lắp ráp và kiểm thử

1. Gắn `AddressableVfxPool` lên `VfxPool`, giữ `Prefab Address = VFX/HitSpark`, **Prewarm Count = 6**, **Max Inactive = 24**.
2. Đảm bảo Prefab root gắn `PooledLifetimeEffect` và **đang inactive** trong Asset. Có thể dùng ParticleSystem với `Play On Awake = false`.
3. Gắn `VfxPoolDemo`, kéo `VfxPool` và `SpawnPoint` vào Inspector.
4. Nhấn Play. Trước khi load xong, **Ready = false**; sau khi load và prewarm xong, **Inactive = 6**, **Active = 0** (nếu không có tác nhân khác).
5. Bấm **Spawn VFX** một lần: Active tăng, Inactive giảm; sau khoảng 1,2 giây game, instance trở về pool và Active giảm.
6. Bấm 10 lần liên tiếp: 6 instance chờ được dùng trước; nếu chưa có instance nào được trả, pool có thể tạo thêm 4 instance.
7. Để các hiệu ứng trả về: có thể thấy **Inactive = 10** nếu chưa vượt maxSize và không có thứ gì hủy object bất thường.
8. So sánh lần phát đầu với các lần tiếp theo: sau prewarm, một số lần phát có thể tránh `Instantiate` tại thời điểm kích hoạt.

**Không cần tạo cả 10 effect bằng Addressables.InstantiateAsync.** Ta đã **load Prefab một lần**, và `ObjectPool` tự quản lý clone. Nếu có Component khác Destroy clone trực tiếp, tập `leased` có thể mất đồng bộ; cần tuân thủ API `Return`.

## 8. Đóng pool trước khi chuyển Scene

Đây là phần chính của **phối hợp hai vòng đời**: chuyển Scene, đổi skin/weapon hoặc rời chế độ chiến đấu có thể làm pool không còn cần Prefab. Trình tự cần rõ:

1. **Chặn yêu cầu spawn mới**: spawner/controller không được tiếp tục gọi `TrySpawn` khi shutdown.
2. **Ngừng hành động đang chạy** hoặc cho chúng kết thúc theo chính sách gameplay. Với demo, `Shutdown` thu hồi bằng cách hủy active.
3. **Hủy instance đang thuê và đang nằm trong pool**.
4. Đợi thao tác `Destroy` runtime hoàn tất; code demo chờ **ít nhất một frame**.
5. **Release handle Prefab đúng một lần**.
6. Chỉ sau đó mới hoàn tất unload Scene/service chứa pool owner.

Ví dụ một SceneCoordinator riêng gọi:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class PoolSceneExit : MonoBehaviour
{
    [SerializeField] private AddressableVfxPool vfxPool;
    [SerializeField] private string nextScene = "MainMenu";
    private bool transitionStarted;

    public void ExitLevel()
    {
        if (!transitionStarted)
            StartCoroutine(ExitRoutine());
    }

    private IEnumerator ExitRoutine()
    {
        transitionStarted = true;

        if (vfxPool != null)
            yield return vfxPool.Shutdown();

        SceneManager.LoadScene(nextScene);
    }
}
```

**Yêu cầu:** Scene `MainMenu` phải được cấu hình để tải (Build Settings/Scene List hoặc quy trình Scene loading hiện dùng). `PoolSceneExit` phải còn sống tới khi `Shutdown` hoàn thành; không hủy/disable GameObject đang chạy coroutine quá sớm. Nếu dự án dùng **Addressables.LoadSceneAsync**, phối hợp `UnloadSceneAsync` và quyền sở hữu handle Scene theo quy trình của hệ đó.

### 8.1. Pool đang loading mà Scene bị đóng

`Shutdown` ở ví dụ có thể dừng coroutine initialize và release handle đã tạo. Khi release một Addressables load operation **chưa hoàn tất**, hệ Addressables xử lý việc giảm quyền sở hữu và kết thúc cleanup khi operation hoàn tất. **Không giả định tải từ CDN có thể bị hủy lập tức ở tầng mạng**.

Không cho callback của lượt load cũ tiếp tục làm `Instantiate` sau khi pool đã đóng. Nếu dùng `Completed += ...` hoặc `async/await` thay coroutine, hãy kiểm tra flag/generation và **release handle tại đường hoàn tất muộn**, không để completion callback tạo object trong Scene mới.

### 8.2. Pool sống qua nhiều Scene

Có trường hợp pool thuộc **service toàn game** (`DontDestroyOnLoad`), ví dụ âm thanh UI hoặc VFX dùng ở mọi Scene. Khi đó:

- Owner phải có vòng đời **dài hơn từng Scene**.
- Spawned objects nên có parent/ownership phù hợp; không bị Scene unload xóa mất nhưng vẫn bị pool tính là active.
- Khi rời game/chuyển profile hoặc thay catalog, thực hiện shutdown của **service**, không release asset chỉ vì một Scene unload.
- Không tạo duplicate global pool mỗi lần Scene được load.

Chọn **pool theo Scene** nếu content chỉ dùng trong một màn; chọn **pool theo service** nếu nhiều Scene dùng chung và có lợi ích thực sự. Giữ tất cả Prefab toàn game trong một pool global sẽ giảm số lượt load nhưng có thể **làm tăng RAM** kéo dài.

## 9. Một số tình huống nguy hiểm

### 9.1. Release handle khi vẫn có clone

```csharp
// SAI: clone còn đang active/pooled nhưng Prefab handle bị release.
var h = Addressables.LoadAssetAsync<GameObject>("VFX/HitSpark");
yield return h;
GameObject effect = Instantiate(h.Result);
Addressables.Release(h); // Quá sớm.
```

Ngay cả khi `effect` vẫn nhìn thấy trong vài frame, điều đó **không chứng minh dependency đã được giữ an toàn**. Dữ liệu AssetBundle, texture hoặc material có thể còn ở RAM một thời gian rồi bị unload, gây lỗi khó tái hiện. Đừng dựa vào độ trễ unload để coi mã này đúng.

### 9.2. Pool.Release và Addressables.Release không cùng nghĩa

- `pool.Release(instance)`: **đưa instance đã thuê** về pool; asset và handle vẫn sống.
- `Addressables.Release(handle)`: **giảm quyền sở hữu load operation** và dependency; không tự dọn các clone tạo bằng `Object.Instantiate`.
- `Addressables.ReleaseInstance(instance)`: **hủy instance được Addressables.InstantiateAsync theo dõi**, không phải API tái sử dụng của ObjectPool.

Trùng tên `Release` không có nghĩa chúng có cùng phạm vi hoặc cùng cơ chế.

### 9.3. Clear chỉ dọn inactive

`ObjectPool.Clear()` không quản lý những GameObject đã `Get` nhưng chưa `Release`. Nếu chỉ gọi Clear rồi release Prefab handle khi projectile vẫn bay, bạn đã giải phóng asset quá sớm.

Vì vậy demo giữ `HashSet<GameObject> leased` để chủ động dọn những instance **đang hoạt động** khi shutdown.

### 9.4. Pool đầy không có nghĩa từ chối Get

`maxSize` của `ObjectPool<T>` là giới hạn **số instance inactive được giữ**, không phải giới hạn số object có thể Get đồng thời. Nếu 500 đạn cùng bay, pool có thể tạo 500 bản sao bất chấp `maxInactive = 24`. Với game cần ngân sách chặt, thêm kiểm tra tổng số object đã tạo và chính sách từ chối, thu hồi đối tượng cũ hoặc dùng hệ phát bắn khác.

### 9.5. Tài nguyên dùng chung giữa nhiều pool

Một Material hoặc AudioClip có thể được sử dụng bởi nhiều Prefab/Scene. Release handle của một pool không nhất thiết unload ngay tài nguyên đó khi pool khác vẫn giữ dependency. Đừng kết luận “release lỗi” chỉ vì số RAM không giảm tức thì. Xem tổng reference và AssetBundle dependencies bằng công cụ phù hợp.

## 10. Pooling với Rigidbody, audio, ParticleSystem và event

| Thành phần | Khi thuê instance | Khi trả instance |
| --- | --- | --- |
| **Transform** | Đặt parent/position/rotation, scale nếu gameplay đã thay. | Đưa về parent giữ; reset scale/state nếu cần. |
| **Rigidbody** | Reset `linearVelocity`/`velocity` theo phiên bản Unity, `angularVelocity` và trạng thái va chạm phù hợp. | Ngừng mô phỏng/hủy lực theo chính sách, vô hiệu hóa logic va chạm trong lần thuê cũ. |
| **Collider** | Bật đúng layer/mask và `enabled`; reset `IgnoreCollision` tạm thời. | Tắt/hoàn nguyên filter, xóa cờ `hasHit`. |
| **ParticleSystem** | `Clear`/`Play` hoặc reset emitter theo hiệu ứng. | `Stop` và `Clear` để không giữ hạt cũ khi kích hoạt lại. |
| **TrailRenderer** | `Clear` sau khi đổi vị trí để vệt cũ không nối từ lần spawn trước. | Ngừng phát trail, reset dữ liệu. |
| **AudioSource** | Gán clip/volume/mixer phù hợp, chuẩn bị phát. | Stop hoặc chuyển ownership của âm thanh dài, tránh tiếp tục phát khi inactive. |
| **Coroutine/async callback** | Gắn generation/lượt thuê để callback thuộc đúng lần spawn. | Dừng callback cũ, kiểm tra `closing` trước khi áp dụng kết quả muộn. |
| **Event listener** | Đăng ký một lần theo lượt thuê hoặc vòng đời đúng thiết kế. | Hủy đăng ký cân xứng; tránh nhân đôi callback ở các lượt reuse. |

Với projectile vật lý, **đừng tự động viết mọi logic reset trong `OnEnable`** nếu `OnEnable` có thể chạy trước khi vị trí/độ lệch được gán. Một hợp đồng `Prepare/OnSpawn` rõ ràng cho phép tái khởi tạo trước khi active và tách logic gameplay khỏi thao tác load asset.

### 10.1. Callback muộn của lượt thuê cũ

Giả sử viên đạn A được trả về pool sau khi trúng tường, rồi ngay lập tức tái sử dụng thành viên đạn B. Nếu một Coroutine hoặc async callback của A chạy muộn và gọi `Return`, B có thể biến mất giữa đường.

Giải pháp cho hệ phức tạp:

- Mỗi lượt `Get` tăng một **generation/rental token**.
- Coroutine/callback giữ token tại thời điểm bắt đầu.
- Trước khi trả hoặc sửa object, xác nhận token vẫn khớp và pool chưa đóng.
- Dọn Subscription/Coroutine trong `OnDespawn`.

Trong demo, `PooledLifetimeEffect.OnDisable` hủy Coroutine và reset `armed` để giảm lỗi này. Khi thêm animation, mạng hoặc async tải sprite riêng, một token có thể vẫn cần thiết.

## 11. Prewarm, dung lượng pool và mức dùng bộ nhớ

**Prewarm** có nghĩa tạo trước một số instance để giảm `Instantiate` đúng lúc gameplay cao điểm. Nhưng số lượng phù hợp phải dựa trên **đồng thời thực tế**.

Ví dụ game bắn đạn:

- Một người chơi bắn tối đa **8 đạn/giây**.
- Mỗi viên đạn tồn tại khoảng **1,5 giây** trước khi trúng hoặc timeout.
- Số viên có thể hoạt động đồng thời khoảng **8 × 1,5 = 12** trong điều kiện đều đặn.
- Có thể thử **prewarm 12–16**, không nhất thiết 100.

Con số này là **ước tính tải điển hình**, không phải cận trên tuyệt đối: burst, nhiều vũ khí, nhiều NPC hoặc đạn bay lâu có thể làm mức đồng thời tăng. Hãy đo **peak active** và thời gian tồn tại thật khi chạy trên thiết bị đích.

| Chỉ số | Cách diễn giải |
| --- | --- |
| `ActiveCount` | Số instance đang được gameplay thuê. |
| `InactiveCount` | Số instance chờ tái sử dụng. |
| **Tổng số bản sao đã tạo** | Dùng counter riêng hoặc `pool.CountAll` khi quản lý pool; gồm những instance còn do pool sở hữu. |
| **Peak Active** | Mức đồng thời cao nhất trong một lượt chơi; dùng để ước lượng prewarm. |
| **Instantiate trong giờ cao điểm** | Có nhiều lần pool rỗng khiến cấp phát mới giữa gameplay không? |
| **Asset/Bundle memory** | Prefab và dependency có còn được giữ lâu hơn nhu cầu không? |

Khi scene kết thúc, pool nên có khả năng **giảm retention** để trả lại ngân sách RAM cho Scene tiếp theo. Không giữ một pool lớn chỉ vì “đã khởi tạo rồi”.

## 12. Kiểm chứng bằng Profiler và Addressables Event Viewer

Trong Editor, bạn có thể dùng:

- **Window > Analysis > Profiler**, theo dõi **CPU Usage**, **Memory**, `Instantiate/Destroy` và GC.
- **Memory Profiler** (package tương ứng) để so snapshot trước/sau tải pool, sau prewarm, sau sử dụng và sau shutdown.
- **Addressables Event Viewer / Analyze / Build Layout Report** tùy phiên bản để quan sát hoạt động load và reference count của asset/bundle.
- **Development Build + Autoconnect Profiler** hoặc công cụ thiết bị đích để kiểm RAM, CPU/frame hitch khi spawn liên tục.

### 12.1. Kịch bản A/B

| Giai đoạn | Kỳ vọng |
| --- | --- |
| **A: Trước load** | Chưa có Prefab handle, Active=0, Inactive=0. |
| **B: Load xong + prewarm** | Prefab/dependencies trong RAM; 6 clone inactive chờ reuse. |
| **C: Spawn 10 nhanh** | 10 active; có thể tạo thêm 4 clone sau prewarm 6. |
| **D: Return hết** | 10 inactive nếu chưa chạm giới hạn; Prefab handle **vẫn giữ**. |
| **E: Shutdown và chờ** | Clone được hủy; handle Prefab được release đúng một lần. |
| **F: Sau unload/collect khi thích hợp** | Bộ nhớ asset/bundle có thể giảm nếu không còn reference, nhưng không nhất thiết giảm ngay tại frame đó. |

**Quan trọng:** một số chế độ Play Mode của Addressables dùng Asset Database thay vì AssetBundle, nên hành vi và số liệu RAM **không phản ánh hoàn toàn bản build thực tế**. Với bài toán giữ dependency, cần thử trên build dùng content pipeline tương đương thiết bị đích.

### 12.2. Những dấu hiệu sai

- Active trở về 0 nhưng Memory cứ tăng sau mỗi lần vào/ra Scene → kiểm tra Prefab handle đã release chưa, pool có bị nhân bản không.
- Inactive tăng không giới hạn → không có chính sách max/trim, hoặc object trả về nhiều hơn dự kiến.
- VFX mất texture sau chuyển Scene → khả năng Prefab handle đã release khi clone còn tồn tại.
- CPU spike khi phát 100 VFX → pool prewarm thiếu, Component OnEnable quá nặng, ParticleSystem/Audio không được reset hoặc tải Asset chưa sẵn sàng.
- Callbacks xảy ra trên object mới sau khi tái thuê → coroutine/event của lượt trước chưa dọn.

## 13. Troubleshooting theo vòng đời

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `TrySpawn` luôn false | Đang Loading, address sai, chưa build Addressables content, load failed hoặc pool Closing. | Xem Console, state handle/Addressables và `Ready`. |
| VFX đầu tiên bị khựng | Chưa prewarm, lần đầu instantiate/component initialize nặng. | Load và prewarm trước khi gameplay cần hiệu ứng; đo Profiler. |
| VFX active đúng nhưng không thấy | Prefab root inactive không được bật; ParticleSystem chưa Play; vị trí/camera/layer sai. | Kiểm thứ tự Prepare → SetActive(true), Render layer, particle. |
| Instance hiện sai vị trí trong một frame | Pool kích hoạt trong `OnGet` trước khi set Transform. | Giữ inactive trong OnGet, đặt Transform rồi activate. |
| Một viên đạn biến mất ngay sau Spawn | Timer/coroutine hoặc listener của lượt trước vẫn sống. | Dọn khi Return, dùng generation token với callback async. |
| Pool báo trả trùng | Cả OnCollision và timeout cùng gọi Return. | Một nguồn kết thúc lượt thuê; kiểm token/HashSet. |
| Gọi `ReleaseInstance` nhưng clone không được hủy đúng | Clone tạo bằng `Object.Instantiate`, không phải InstantiateAsync. | `Destroy` clone khi shutdown, `Addressables.Release` handle Prefab. |
| Cảnh báo handle invalid | Release hai lần, dùng handle sau Release hoặc nhầm owner. | Theo dõi `ownsHandle`, chỉ một chủ sở hữu, kiểm `IsValid`. |
| Scene mới vẫn giữ asset cũ trong RAM | Pool global còn sống, instance inactive hoặc handle ở nơi khác. | Kiểm owner scope, Event Viewer, shutdown đúng lúc. |
| Texture/material mất sau unload | Prefab handle release sớm trong khi clone còn dùng. | Đảm bảo hủy clone trước khi release lượt load. |
| `ObjectPool.Clear` xong nhưng ActiveCount còn lớn | Clear không bao gồm object đã Get nhưng chưa Return. | Theo dõi `leased` và xử lý các instance đang thuê. |
| Spawn không được giới hạn dù maxInactive nhỏ | `maxSize` chỉ giới hạn số instance chờ, không giới hạn active. | Thêm tổng cap và chính sách từ chối/thu hồi. |
| `Shutdown` không hoàn tất | Coroutine host bị disable/destroy trước khi yield xong. | Để SceneCoordinator/owner sống đến khi hoàn tất, unload sau shutdown. |
| Chuyển cảnh khi load đang pending tạo VFX muộn | Callback load cũ không kiểm flag Closing hoặc không release handle. | Hủy điều phối, kiểm generation, dọn handle khi hoàn tất muộn. |

**Thứ tự debug:** **Load status → Prefab handle owner → ObjectPool state → active/inactive instances → reset/timers → Shutdown → Addressables.Release → Profiler**. Khi đã biết prefab load thành công mà VFX chỉ mất sau lần reuse, thường cần xem trạng thái instance chứ không phải sửa địa chỉ Addressables.

## 14. Bài tập tự kiểm tra

Hãy tự trả lời trước phần đối chiếu. Các ca độc lập, không cộng dồn số instance giữa các bài.

### Bài 1 — Phân biệt hai `Release`

Một VFX đang hoạt động được trả về `ObjectPool<GameObject>`. Hành động đó có tự làm giảm reference count của Prefab đã load qua Addressables không? Tại sao?

### Bài 2 — Sai thứ tự dọn

Pool load Prefab một lần bằng `LoadAssetAsync`, instantiate 15 clone, trong đó 5 active và 10 inactive. Lập trình viên gọi `pool.Clear()` rồi ngay lập tức `Addressables.Release(handle)`. Còn những đối tượng nào chưa được xử lý? Hãy đề xuất thứ tự đúng.

### Bài 3 — Prewarm

`prewarmCount = 6`, `maxInactive = 24`. Sau load, game spawn 10 VFX liên tiếp trước khi bất kỳ VFX nào trả về. Có thể cần tạo thêm bao nhiêu clone? Nếu sau đó tất cả cùng trả, InactiveCount có thể bằng bao nhiêu?

### Bài 4 — Max size

Một pool có `maxInactive = 12`. Gameplay thuê liên tiếp 40 viên đạn. Có chắc Unity chỉ tạo tối đa 12 instance không? Muốn giới hạn tổng 20 viên đồng thời, cần thêm điều kiện gì?

### Bài 5 — Hai pool cùng dùng Prefab

Pool A và Pool B mỗi pool tự gọi `LoadAssetAsync` cho cùng một address. Pool A đóng và release handle của A; Pool B vẫn hoạt động. Pool B có phải dừng ngay vì asset đã bị unload không? Giải thích ref-count.

### Bài 6 — Hành vi sau reuse

Một projectile trả về pool khi trúng địch, sau đó tái sử dụng. Coroutine timeout của lượt cũ vẫn chạy và gọi Return lần nữa. Hãy nêu hai biện pháp ngăn tình trạng này.

### Bài 7 — Tải bất đồng bộ

Người chơi vào khu vực mới, Prefab VFX chưa load xong, nhưng hệ combat yêu cầu Spawn ngay. Nên xử lý thế nào để không chặn frame? Nêu hai lựa chọn có kiểm soát.

### Bài 8 — Scene unload

Một global pool tồn tại qua 5 Scene và giữ 100 instance inactive dù chỉ Scene đầu dùng chúng. Đây có chắc là tối ưu? Hãy phân biệt lợi ích/chi phí, đề xuất nơi gọi Shutdown.

### Bài 9 — Chọn chiến lược

Một boss tạo hiệu ứng nổ 2 lần mỗi phút; hệ đạn tạo 80 projectile/giây. Với hai trường hợp, khi nào có thể cân nhắc InstantiateAsync per-instance, khi nào nên thử LoadAssetAsync + pool? Vì sao phải đo trước khi chốt?

### Tự đối chiếu

1. **Bài 1:** Không. `pool.Release` chỉ chuyển ownership của instance sang phần inactive; Addressables chỉ giảm reference count khi release một handle/instance được nó theo dõi tương ứng.
2. **Bài 2:** Năm instance active chưa được `pool.Clear` hủy. Cần chặn spawn, thu hồi/hủy 5 active, Clear 10 inactive, chờ Destroy hoàn tất rồi mới Release Prefab handle.
3. **Bài 3:** Tạo thêm **4** clone nếu tất cả vẫn active; sau khi tất cả trả có thể có **10** inactive do chưa vượt `maxInactive`.
4. **Bài 4:** Không. `maxInactive` không giới hạn Get đang active. Đặt **giới hạn tổng thuê đồng thời** và chính sách khi đạt ngưỡng; có thể từ chối spawn hoặc thu hồi lượt cũ theo thiết kế.
5. **Bài 5:** Không; Pool B giữ handle của chính mình, reference count còn. Chỉ khi các owner release hết và không còn dependency cần giữ mới có thể unload.
6. **Bài 6:** Hủy Coroutine/đăng ký listener khi trả về; dùng **rental generation token** để callback cũ không tác động lên lượt mới.
7. **Bài 7:** Trả false và bỏ qua VFX không quan trọng, hoặc queue yêu cầu có giới hạn rồi phát khi Ready (cần xử lý timeout/scene change). Tránh `WaitForCompletion` trong gameplay.
8. **Bài 8:** Không chắc. Pool global tránh load lại nhưng giữ RAM/instance lâu. Có thể dùng pool scoped theo Scene hoặc shutdown/trim asset không còn cần; đo chi phí load lại với RAM thực tế.
9. **Bài 9:** Boss có thể dùng `InstantiateAsync` per-instance nếu ít và quản lý handle rõ; projectile nên thử load Prefab một lần + pool để tránh tạo/hủy dày, nhưng phải đo prewarm, RAM và CPU trên thiết bị đích.

## 15. Checklist khi ghép ObjectPool với Addressables

- [ ] Xác định **ai sở hữu handle**, ai sở hữu pool và ai được quyền gọi shutdown.
- [ ] Phân biệt clone từ `Object.Instantiate` với instance từ `Addressables.InstantiateAsync`.
- [ ] Mỗi lượt `LoadAssetAsync` có một `Addressables.Release` cân xứng kể cả khi thất bại hoặc bị đóng giữa lúc tải.
- [ ] Prefab và dependency được giữ khi còn bất kỳ instance nào active/inactive.
- [ ] Không cấp instance mới khi pool Loading/Closing/Closed.
- [ ] Tạo instance từ Prefab đã tải trước; sau đó `Get/Release` được thực hiện trên main thread.
- [ ] Khi thuê, reset Transform, runtime state, Rigidbody, ParticleSystem, AudioSource và event listener trước khi active.
- [ ] Khi trả, hủy timer/Coroutine/subscription, tránh double Return và callback từ lượt cũ.
- [ ] Theo dõi **active** ngoài những object nằm trong container pool; Clear không tự hủy object đang thuê.
- [ ] Prewarm và maxInactive dựa trên peak usage thực, không giữ quá nhiều RAM vô cớ.
- [ ] Có chính sách **giới hạn tổng concurrent** nếu gameplay yêu cầu.
- [ ] SceneCoordinator chặn spawn, đóng pool, hủy clone, đợi Destroy, release Prefab handle rồi mới unload Scene.
- [ ] Nếu đang load thì shutdown/cancel sở hữu phải có đường dọn handle, không để callback muộn tạo object.
- [ ] Nếu service sống qua Scene, không vô tình tạo duplicate pool owner hoặc release phụ thuộc khi Scene unload.
- [ ] Đo CPU/GC, Memory, bundle/reference count và số instance active/inactive trên build thiết bị đích.

## 16. Tài liệu tham khảo và ghi nhớ

Tài liệu Unity chính thức về vòng đời Addressables và pooling (hãy mở **đúng phiên bản package của dự án** khi tên API/Inspector thay đổi):

- [Addressables 1.21 — AsyncOperationHandle và release operation](https://docs.unity.cn/Packages/com.unity.addressables@1.21/manual/AddressableAssetsAsyncOperationHandle.html).
- [Addressables — Memory management và vòng đời Prefab instance](https://docs.unity.cn/Packages/com.unity.addressables@1.1/manual/MemoryManagement.html).
- [Addressables 3.1 — Load assets, dùng Instantiate cho bản sao](https://docs.unity.cn/Packages/com.unity.addressables@3.1/manual/load-assets.html).
- [Unity — ObjectPool<T> constructor và callbacks](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Pool.ObjectPool_1-ctor.html).
- [Unity — ObjectPool<T>, Clear và CountInactive](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Pool.ObjectPool_1.html).

**Ghi nhớ:** **Object pool quản lý vòng đời GameObject instance; Addressables quản lý quyền sở hữu asset đã tải.** Trả instance về pool không release Prefab, và release Prefab không tự dọn các clone tạo bằng `Object.Instantiate`. Một hệ thống đúng phải giữ handle xuyên suốt thời gian pool còn instance, rồi dừng spawn, hủy cả active lẫn inactive, hoàn tất cleanup và release handle **đúng một lần**.

Khi áp dụng vào projectile, âm thanh, VFX, UI hoặc các Prefab dùng chung giữa nhiều Scene, hãy đo lợi ích giảm Instantiate/Destroy **cùng với chi phí RAM lưu giữ asset**. Thiết kế vòng đời và ownership rõ ràng sẽ giúp trò chơi Unity ổn định khi tải tài nguyên bất đồng bộ, chuyển Scene và chạy trên thiết bị đích.
