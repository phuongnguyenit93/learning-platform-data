# Lưu tham chiếu và tránh tìm kiếm đối tượng trong đường chạy nóng

## 1. Bài toán: một lệnh tìm kiếm nhỏ có thể thành chi phí lớn

Trong một game Unity có 150 kẻ địch, mỗi kẻ địch chạy `Update()` để tìm Player, quay mặt về phía Player và kiểm tra khoảng cách tấn công. Một cách viết nhanh thường thấy là gọi `GameObject.FindWithTag("Player")`, `GetComponent<Animator>()` hoặc `GetComponent<Rigidbody2D>()` mỗi lần cập nhật. Khi thử với một Enemy, khó nhận ra vấn đề; khi có hàng trăm instance, các truy vấn lặp lại, cấp phát phụ hoặc cách dò tìm cấu trúc Scene có thể góp phần tăng CPU frame time.

Tuy nhiên, **không phải cứ thấy `GetComponent` là mã chậm**, và cũng không phải “cache mọi thứ” là tốt. Câu hỏi đúng là: *đường code này chạy bao nhiêu lần trong một frame; dữ liệu cần tìm có thay đổi không; và chi phí thực tế là bao nhiêu trên thiết bị đích?*

Chương **Tối ưu CPU** trong module `GAME_UNITY` gắn bài toán này với `GameObject`, `Component`, Prefab, C# và `MonoBehaviour`, vật lý, AI, UI và quản lý Scene. Mục tiêu là **giảm công việc dò tìm lặp lại mà không làm hỏng vòng đời đối tượng**, rồi xác nhận bằng Profiler trên Player build.

Sau bài học, bạn có thể:

1. Nhận diện **hot path** trong `Update`, `FixedUpdate`, `LateUpdate` và callback được gọi thường xuyên.
2. Phân biệt tham chiếu Inspector, `GetComponent`, tìm theo tag/tên, API tìm object theo kiểu và service/registry.
3. Cache các `Component` ổn định trong `Awake` hoặc nhận dependency qua hàm khởi tạo Prefab.
4. Cập nhật tham chiếu động bằng sự kiện khi mục tiêu spawn/despawn, đổi Scene hoặc quay về object pool.
5. Tránh cache bị lỗi do object đã bị Destroy, Prefab bị tái sử dụng hay quản lý singleton sai.
6. Đo số lần lookup và CPU time bằng Unity Profiler, custom `ProfilerMarker` và phép thử A/B có thể lặp lại.

## 2. Đường chạy nóng là gì, và chi phí tích lũy ra sao?

**Hot path** là đoạn code được thực thi với tần suất lớn trong gameplay hoặc trên nhiều instance, không chỉ đoạn code trông phức tạp. Một thao tác có chi phí nhỏ nhưng được gọi hàng chục nghìn lần mỗi giây vẫn đáng kiểm tra.

```mermaid
flowchart TD
    Frame[Gameplay frame / Fixed step] --> N[Hàng trăm MonoBehaviour]
    N --> Search[Find / GetComponent / GetComponents...]
    Search --> Traverse[Truy cập hierarchy / registry / component metadata]
    Traverse --> Work[AI / movement / animation]
    Work --> Render[Chuẩn bị frame tiếp theo]
    Ref[Tham chiếu được gán hoặc cache] --> Work
    Event[Spawn / Despawn / TargetChanged] --> Ref
```

Ví dụ giả định có **200 Enemy**, mỗi `Update()` gọi **2 lần tìm object** ở tốc độ 60 FPS:

```text
Số lookup/giây = 200 Enemy × 2 lookup/frame × 60 frame/giây
                = 24.000 lookup/giây
```

Nếu Enemy tương tự tìm trong `FixedUpdate()` và project dùng bước vật lý mặc định `0,02 s` trong điều kiện bắt kịp thời gian thực, số fixed step danh nghĩa là **50 lần/giây**, dẫn tới khoảng **20.000 lookup/giây**. `FixedUpdate` có thể chạy **0, 1 hoặc nhiều lần trong một frame render**, nên không được nhân bừa mọi chi phí `FixedUpdate` với FPS hiển thị.

Hai con số trên là **số lời gọi**, không phải mili-giây CPU. Chi phí thực phụ thuộc API tìm kiếm, số GameObject, hierarchy, Unity version, IL2CPP/Mono, cache nội bộ engine và thiết bị. Không suy ra “24.000 lookup = 24 ms” nếu chưa đo.

### 2.1. Những chỗ cần kiểm tra đầu tiên

| Đường code | Vì sao có thể nóng? | Ví dụ thao tác đáng nghi |
| --- | --- | --- |
| `Update()` trên hàng trăm Enemy | Gọi một lần mỗi frame/instance hoạt động | `GameObject.FindWithTag`, `Camera.main`, `GetComponent` lặp. |
| `FixedUpdate()` với nhiều Rigidbody | Gọi theo nhịp mô phỏng vật lý, có thể nhiều bước/frame | Tìm Player, Collider hoặc Rigidbody mỗi bước. |
| `LateUpdate()` trên hàng chục UI marker | Camera và target thường được truy cập mỗi frame | `FindObject...` hoặc `GetComponentInChildren` để lấy anchor. |
| Vòng lặp qua hàng nghìn viên đạn | Một logic ngắn chạy trên rất nhiều phần tử | Dò target theo tên cho từng viên đạn. |
| `OnTriggerStay`/`OnCollisionStay` | Có thể được gọi liên tục cho nhiều cặp va chạm | Tìm manager trong Scene sau mỗi contact. |
| UI inventory được refresh liên tục | Một action có thể bind hàng chục/hàng trăm row | Tìm toàn bộ child Text/Image mỗi lần cập nhật. |
| `Instantiate`/Spawn hàng loạt | Không nhất thiết mỗi frame, nhưng có thể tạo spike | Chạy nhiều truy vấn hierarchy trong `Awake` của từng Prefab. |

**Quy tắc thực tế:** tần suất × số instance × chi phí mỗi lời gọi là cơ sở ưu tiên đo. Đừng tối ưu một `GetComponent` chỉ chạy đúng một lần lúc tải Scene trong khi 300 script đang tạo 5.000 lần truy vấn mỗi frame.

## 3. Phân biệt các cách lấy đối tượng và Component

| Cách | Phạm vi | Cách dùng hợp lý | Điều cần lưu ý |
| --- | --- | --- | --- |
| `[SerializeField] Transform target` | Reference do Scene/Prefab/Inspector lưu | Target biết trước trong Scene; dependency tường minh | Prefab asset không thể tự giữ reference tới một Scene object bất kỳ khi dùng như asset tái sử dụng; phải inject sau khi spawn. |
| `GetComponent<T>()` | Component trên cùng GameObject | Tìm `Rigidbody2D` hoặc `Animator` trong `Awake` | Có chi phí tra cứu; kiểm tra null khi Component là optional. |
| `TryGetComponent<T>(out T)` | Tương tự `GetComponent`, trả bool | Thành phần tùy chọn, tránh code null-check rời rạc | Hiệu năng/GC tùy tình huống; không cần gọi liên tục nếu cấu trúc ổn định. |
| `GetComponentInChildren<T>()` | Chính GameObject và hierarchy con theo quy tắc API | Camera anchor, child renderer khi khởi tạo | Nếu hierarchy thay đổi, reference cần cập nhật; `includeInactive` ảnh hưởng kết quả. |
| `GetComponents<T>()` | Mảng Component khớp kiểu | Cache nhiều Collider/Renderer của cùng object một lần | Có thể tạo mảng mới theo overload; dữ liệu cache không tự cập nhật khi thêm/xóa Component. |
| `GameObject.Find("Name")` | Tìm GameObject theo tên/path trong tập object được API hỗ trợ | Prototype, công cụ khởi tạo hiếm | Dễ vỡ khi đổi tên/hierarchy; không đưa vào hot path. |
| `GameObject.FindWithTag("Player")` | Tìm một GameObject đang hoạt động phù hợp tag | Bootstrap tạm khi chưa có dependency rõ | Tag phải tồn tại; nhiều object cùng tag không cho quy tắc chọn target gameplay đáng tin cậy. |
| `GameObject.FindGameObjectsWithTag` | Tạo danh sách các GameObject khớp tag | Quét một lần theo sự kiện/chế độ tải | Kết quả có thể phát sinh allocation; không quét mỗi frame chỉ để tìm nearest target. |
| `FindFirstObjectByType<T>()` / `FindAnyObjectByType<T>()` | Tìm object theo kiểu trong Scene | Bootstrap/truy vấn hiếm ở bản Unity hỗ trợ | Không tự xác định scope logic gameplay, thứ tự tải hoặc quyền sở hữu; thay thế các API FindObjectOfType cũ theo phiên bản. |
| **Registry / dependency injection** | Tham chiếu do hệ gameplay cung cấp | Đối tượng xuất hiện/biến mất theo vòng đời | Cần quy tắc đăng ký, hủy đăng ký và fallback chính xác. |

Trong Unity nhiều phiên bản, `FindObjectOfType` và `FindObjectsOfType` cũ có lựa chọn mới như `FindFirstObjectByType`, `FindAnyObjectByType` và `FindObjectsByType`; tên và overload phụ thuộc Unity version. **Không đổi API theo tên rồi mặc định đã giải quyết hot path:** tìm toàn Scene thường vẫn khác hẳn việc dùng một reference đã biết.

**`Camera.main`:** cú pháp gọn nhưng bản chất phải xác định camera được đánh tag `MainCamera`. Một số phiên bản Unity có tối ưu nội bộ khi truy xuất; không nên khẳng định mỗi lần gọi luôn thực hiện một cuộc quét Scene đầy đủ. Dù vậy, nếu 100 UI marker cần một Camera cố định, **truyền reference Camera** vẫn làm phụ thuộc rõ ràng, tránh lỗi nhiều camera/split-screen và giúp đo ít bất định hơn.

### 3.1. Lookup theo tên và tag còn rủi ro về tính đúng

Một level có hai Player, Camera phụ và Enemy sử dụng Object Pool. `FindWithTag("Player")` có thể trả về một đối tượng không phải Player mà Enemy đang cần. `GameObject.Find("Player")` phụ thuộc tên và cách sắp hierarchy; Prefab rename hoặc Scene additive có thể làm logic đứt.

Vì vậy, lý do chính để thay hot lookup không chỉ là CPU: **tham chiếu tường minh giúp kiến trúc rõ phạm vi và hạn chế bug do Scene thay đổi**.

## 4. Tham chiếu ổn định: gán Inspector hoặc cache trong Awake

Một `Rigidbody2D` gắn cố định trên Enemy là dependency **ổn định suốt vòng đời Component**. Tìm nó một lần trong `Awake` hợp lý hơn dò lại trong mỗi bước vật lý.

### Ví dụ chưa tối ưu

```csharp
using UnityEngine;

// Ví dụ để nhận diện vấn đề, KHÔNG khuyến nghị dùng production.
public sealed class EnemyChaseRepeatedLookup : MonoBehaviour
{
    [SerializeField] private float speed = 3f;

    private void FixedUpdate()
    {
        GameObject player = GameObject.FindWithTag("Player");
        Rigidbody2D body = GetComponent<Rigidbody2D>();
        if (player == null || body == null) return;

        Vector2 direction = ((Vector2)player.transform.position -
                             body.position).normalized;
        body.MovePosition(
            body.position + direction * speed * Time.fixedDeltaTime);
    }
}
```

Với 200 Enemy ở khoảng 50 fixed steps/giây, mẫu này thực hiện tối đa **10.000 lần `FindWithTag` và 10.000 lần `GetComponent` mỗi giây** trong điều kiện tất cả đều hoạt động. Mỗi Enemy đã biết Rigidbody của chính nó, nên không có lý do tra lại ở từng `FixedUpdate`.

### Ví dụ lưu Component và nhận Player từ bên ngoài

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class EnemyChaseCached : MonoBehaviour
{
    [SerializeField] private Rigidbody2D body;
    [SerializeField, Min(0f)] private float moveSpeed = 3f;

    // Dependency động; được gán lúc spawn hoặc đổi mục tiêu.
    private Transform target;

    private void Awake()
    {
        // Mỗi instance tự cache Component ở cùng GameObject.
        if (body == null)
            body = GetComponent<Rigidbody2D>();
    }

    public void SetTarget(Transform newTarget)
    {
        target = newTarget;
    }

    private void FixedUpdate()
    {
        if (body == null || target == null) return;

        Vector2 delta = (Vector2)target.position - body.position;
        if (delta.sqrMagnitude < 0.0001f) return;

        Vector2 direction = delta.normalized;
        body.MovePosition(
            body.position +
            direction * moveSpeed * Time.fixedDeltaTime);
    }

    private void OnDisable()
    {
        // Được gọi cả khi trả Prefab về pool.
        // Instance tái sử dụng phải được SetTarget lại.
        target = null;
    }
}
```

**Lợi ích:** không còn tìm Player hay Rigidbody ở mỗi fixed step; mỗi Enemy chỉ đọc hai reference đã biết. Dấu `[RequireComponent]` giúp Inspector thêm Rigidbody2D khi attach script trong workflow thông thường, nhưng **không thay null-check**, không bảo đảm field `body` không thể bị mất tham chiếu do thay đổi prefab hoặc script khác.

**Giới hạn:** mã minh họa chạy di chuyển vật lý bằng `Rigidbody2D.MovePosition`. Với một game thực, AI/pathfinding, Rigidbody2D body type, colliders và giới hạn chuyển động cần được thiết kế tương ứng. Phần tính hướng ở đây để tập trung vào dependency lookup, không phải hệ AI tránh vật cản hoàn chỉnh.

### 4.1. Spawn Prefab và inject reference đúng lúc

Prefab asset của Enemy thường không được phép gắn trực tiếp một `Transform` của Player trong Scene vì asset cần tái sử dụng qua các level. Nhà máy spawn hoặc manager đang sở hữu Player là nơi biết đúng target.

```csharp
using UnityEngine;

public sealed class EnemySpawnFactory : MonoBehaviour
{
    [SerializeField] private EnemyChaseCached enemyPrefab;
    [SerializeField] private Transform currentPlayer;

    public EnemyChaseCached Spawn(Vector3 position)
    {
        if (enemyPrefab == null || currentPlayer == null)
            return null;

        EnemyChaseCached enemy =
            Instantiate(enemyPrefab, position, Quaternion.identity);
        enemy.SetTarget(currentPlayer);
        return enemy;
    }
}
```

Tại đây, `Instantiate` **vẫn là thao tác tạo GameObject có chi phí**, nhưng không phải vấn đề của việc cache target. Khi bắn nhiều đạn hoặc spawn rất nhiều Enemy, kết hợp **object pool** và cấp reference trong hàm lấy từ pool để giảm chi phí tạo/hủy.

**Đặt trách nhiệm đúng chỗ:** Prefab Enemy không tự tìm xem “Player nào đang là chính”; factory hoặc hệ quản lý phiên chơi phải quyết định Player nào là mục tiêu, nhất là với multiplayer/split-screen.

## 5. Awake, OnEnable, Start: cache vào đâu?

| Thời điểm | Phù hợp với | Không phù hợp khi |
| --- | --- | --- |
| `Awake` | Component cùng GameObject, reference cấu trúc không đổi | Target động chưa được tạo hoặc chưa inject. |
| `OnEnable` | Subscribe event, refresh state khi Prefab được bật lại | Mỗi lần enable lại quét toàn Scene không cần thiết. |
| `Start` | Phụ thuộc cần đợi các Awake khác hoàn tất trong vòng khởi tạo thông thường | Object được spawn và dùng API ngay trước Start hoặc từ pool có vòng đời khác dự kiến. |
| Phương thức `Initialize`/`Configure` | Tham chiếu do factory/DI container chuyển vào khi spawn/reuse | Caller quên gọi hoặc dùng object trước khi cấu hình hoàn tất. |
| Callback `OnTargetChanged` | Player respawn, đổi phe/target, Scene transition | Sự kiện không được unsubscribe hoặc nguồn sự kiện bị Destroy. |
| `OnDisable`/`OnDestroy` | Gỡ subscription, bỏ reference session tạm và tài nguyên | Vội xóa luôn reference cấu trúc vẫn cần khi tái bật component. |

**Lưu ý thứ tự:** với `Instantiate(prefab)` ở trạng thái active, Unity có thể gọi `Awake` và `OnEnable` của bản sao trước khi factory gọi `SetTarget`. Do đó code Enemy phải chịu được một khoảng ngắn target chưa được gán; không truy cập target vô điều kiện trong `Awake`/`OnEnable`. Nếu gameplay cần cấu hình *trước* khi đối tượng hoạt động, dùng Prefab inactive/pool hoặc mẫu khởi tạo có thứ tự chặt hơn.

`Start` chỉ chạy một lần trong đời Component khi đáp ứng điều kiện khởi tạo, còn `OnEnable` có thể chạy nhiều lần. **Không đặt logic phụ thuộc vào Start để cập nhật tham chiếu sau mỗi lần lấy từ pool.**

## 6. Phân biệt reference cấu trúc và reference phiên chơi

Chia các reference thành hai nhóm:

| Nhóm | Ví dụ | Nơi lấy/cache | Khi nào phải làm mới? |
| --- | --- | --- | --- |
| **Cấu trúc ổn định** | `Rigidbody2D`, `Animator`, `SpriteRenderer` trên cùng Prefab | Inspector hoặc `Awake` | Khi component/hierarchy thực sự bị thay đổi; thường không trong gameplay thông thường. |
| **Quan hệ phiên chơi** | Player, camera active, target đang lock-on, boss hiện tại, HUD của Scene | Spawn manager, scene coordinator, provider có event | Khi spawn/despawn/respawn, Scene load/unload hoặc camera switch. |

Khi giữ reference **cấu trúc** lâu, CPU tốt hơn và dữ liệu rõ ràng. Khi giữ reference **phiên chơi** quá lâu mà không cập nhật, AI có thể chạy theo Transform đã bị Destroy, UI marker không đổi camera hoặc âm thanh còn trỏ vào AudioListener của Scene cũ.

### Unity Object có “fake null”

Một `UnityEngine.Object` có thể vẫn tồn tại dưới dạng wrapper C# sau khi native object bị Destroy, nhưng so sánh `target == null` theo overload của Unity có thể trả true. Đừng giả định mọi reference đều là object C# thuần. Tránh dùng toán tử null-coalescing `??` hoặc null-conditional `?.` thay thế mù quáng cho kiểm tra Unity lifetime, vì chúng dựa trên semantics C# reference và không luôn tương ứng với cách `UnityEngine.Object` báo đã Destroy.

Với `Transform target` hoặc `Component` bị Destroy, kiểm tra `if (target == null)` và có chính sách bỏ/rebind reference. **Null-check ngăn lỗi sử dụng reference cũ nhưng không tự tìm được Player mới.** Việc rebind phải có owner.

## 7. Target đổi trong runtime: dùng sự kiện thay vì Find mỗi frame

Một Enemy có thể được spawn trước Player, Player có thể chết và respawn, hoặc scene gameplay được tải additive. Một cách “vá nhanh” là trong `Update`, nếu target null thì tìm Player theo tag. Điều này vẫn biến *trường hợp lỗi* thành một phép quét lặp lại trên nhiều Enemy.

Một thiết kế rõ ràng hơn là có **provider** quản lý target hiện tại và phát sự kiện mỗi khi target đổi. Enemy đọc reference đã cache; khi Player bị thay, provider báo cho các subscriber.

### `ActivePlayerTarget.cs`

```csharp
using System;
using UnityEngine;

public sealed class ActivePlayerTarget : MonoBehaviour
{
    public event Action<Transform> TargetChanged;

    public Transform Current { get; private set; }

    // Gọi từ hệ spawn/respawn Player hoặc scene coordinator.
    public void SetCurrent(Transform target)
    {
        if (Current == target) return;

        Current = target;
        TargetChanged?.Invoke(Current);
    }

    private void OnDestroy()
    {
        // Các subscriber không nên giữ provider bị Destroy.
        TargetChanged = null;
        Current = null;
    }
}
```

Provider có thể tồn tại trong gameplay Scene hoặc được quản lý bởi phiên chơi persistent. Nó **không tìm Player** và không tự xác định target đúng; hệ sở hữu Player gọi `SetCurrent` khi spawn/respawn và `SetCurrent(null)` trước khi bỏ target hiện tại.

### `EnemyChaseWithTargetProvider.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class EnemyChaseWithTargetProvider : MonoBehaviour
{
    [SerializeField] private Rigidbody2D body;
    [SerializeField, Min(0f)] private float moveSpeed = 3f;

    private ActivePlayerTarget provider;
    private Transform currentTarget;

    private void Awake()
    {
        if (body == null) body = GetComponent<Rigidbody2D>();
    }

    public void Configure(ActivePlayerTarget newProvider)
    {
        // Có thể Configure lại khi Enemy được dùng lại từ pool.
        if (provider != null && isActiveAndEnabled)
            provider.TargetChanged -= HandleTargetChanged;

        provider = newProvider;
        currentTarget = provider != null ? provider.Current : null;

        if (provider != null && isActiveAndEnabled)
            provider.TargetChanged += HandleTargetChanged;
    }

    private void OnEnable()
    {
        if (provider == null) return;
        provider.TargetChanged += HandleTargetChanged;
        currentTarget = provider.Current;
    }

    private void OnDisable()
    {
        if (provider != null)
            provider.TargetChanged -= HandleTargetChanged;

        currentTarget = null;
    }

    private void OnDestroy()
    {
        if (provider != null)
            provider.TargetChanged -= HandleTargetChanged;
    }

    private void HandleTargetChanged(Transform target)
    {
        currentTarget = target;
    }

    private void FixedUpdate()
    {
        if (body == null || currentTarget == null) return;

        Vector2 delta =
            (Vector2)currentTarget.position - body.position;
        if (delta.sqrMagnitude < 0.0001f) return;

        body.MovePosition(
            body.position +
            delta.normalized * moveSpeed * Time.fixedDeltaTime);
    }
}
```

**Áp dụng:** khi factory tạo hoặc lấy Enemy từ pool, gọi `Configure(provider)`. Khi Player respawn, owner gọi `provider.SetCurrent(newPlayerTransform)` **một lần**; mỗi Enemy đang đăng ký nhận đúng target mới mà không dò Scene trong `FixedUpdate`.

**Lifecycle phải kiểm thử:** `Configure` có thể được gọi khi object đã active hoặc còn disabled; cặp `OnEnable`/`OnDisable` phải đăng ký/gỡ handler đúng. Khi provider bị Destroy trước Enemy, thiết kế scene coordinator/factory phải **cấp provider mới** cho Enemy tiếp tục tồn tại; `UnityEngine.Object` null-check giúp tránh truy cập native object mất hiệu lực nhưng không tự làm sống lại quan hệ.

Nếu game có nhiều Player, provider “Player chính” chỉ là một ví dụ. AI cần chọn mục tiêu theo đội, khoảng cách, aggro hoặc tầm nhìn thì dùng **target selection system** đúng nghiệp vụ và chỉ phát event khi lựa chọn thay đổi. Không dùng một `FindWithTag` trên toàn Scene làm quy tắc aggro multiplayer.

### So sánh lookup định kỳ với event

| Thiết kế | Khi hoạt động | Đánh đổi |
| --- | --- | --- |
| Find Player mỗi `FixedUpdate` | 200 Enemy × 50 lần/s | Truy vấn lặp dày, chọn target không tường minh. |
| Find khi `target == null` mỗi frame | Bình thường ít truy vấn; sau respawn/mất target có thể truy vấn liên tục | Dễ tạo spike cùng lúc và không xác định ownership. |
| Lấy target qua factory một lần | Khi spawn Enemy | Rất đơn giản, nhưng phải rebind khi target thay. |
| Provider + sự kiện | Khi target thay; mỗi Enemy đọc cache mỗi bước | Thêm trách nhiệm quản lý subscribe/unsubscribe và vòng đời provider. |
| Registry cập nhật theo chu kỳ/priority | Khi AI cần chọn lại target giữa nhiều ứng viên | Có chi phí truy vấn ứng viên, nhưng được kiểm soát tần suất và scope. |

**Không cần event bus phức tạp chỉ để cache một Rigidbody.** Dùng giải pháp đơn giản nhất đáp ứng đúng vòng đời.

## 8. Component tìm trong hierarchy: cache đúng nhưng phải biết khi nào nó thay đổi

Một Prefab Player có `Animator` ở root, `SpriteRenderer` ở child `Body` và một `Transform` `WeaponMuzzle` ở child `Weapon`. Code có thể tìm các reference trong `Awake`:

```csharp
using UnityEngine;

public sealed class CharacterVisualCache : MonoBehaviour
{
    [SerializeField] private Animator animator;
    [SerializeField] private SpriteRenderer bodyRenderer;
    [SerializeField] private Transform weaponMuzzle;

    private static readonly int RunningId =
        Animator.StringToHash("Running");

    private void Awake()
    {
        if (animator == null)
            animator = GetComponent<Animator>();

        if (bodyRenderer == null)
            bodyRenderer = GetComponentInChildren<SpriteRenderer>(true);
    }

    public void SetRunning(bool running)
    {
        if (animator != null)
            animator.SetBool(RunningId, running);
    }

    public Vector3 GetMuzzlePosition()
    {
        return weaponMuzzle != null
            ? weaponMuzzle.position : transform.position;
    }
}
```

**Lưu ý:**

- Nếu có nhiều `SpriteRenderer` con, `GetComponentInChildren` có thể trả **một renderer không phải Body**. Với cấu trúc quan trọng, **gán reference trong Inspector hoặc component chuyên biệt** rõ ràng hơn quét hierarchy theo loại.
- `includeInactive = true` cho phép tìm Component ở child bị disable khi workflow hỗ trợ; giá trị này chỉ là lựa chọn tìm khi khởi tạo, không bắt engine tự cập nhật reference nếu đổi hierarchy.
- `weaponMuzzle` được để Inspector gán vì nó là một điểm semantic cụ thể; tìm child bằng chuỗi `"Weapon/Muzzle"` trong mỗi lần bắn vừa giòn vừa không cần thiết.
- `Animator.StringToHash` cache ID của tên parameter. Đây là ví dụ cùng nguyên tắc **chuyển công việc lặp lại thành bước chuẩn bị trước**, nhưng không phải tìm GameObject; không gộp mọi cache thành một khẳng định đều mang lại mức tăng FPS như nhau.

### Đối tượng động trong child hierarchy

Nếu Player đổi skin bằng cách **Destroy child Body và Instantiate child mới**, reference `bodyRenderer` đã cache không còn hợp lệ. Có hai hướng:

1. Controller đổi skin biết chính xác renderer mới và gọi `SetBodyRenderer(newRenderer)` hoặc event `SkinChanged`.
2. Một hệ quản lý skin chủ động **làm mới cache một lần tại thời điểm thay skin**.

Không duyệt lại toàn bộ hierarchy trên mọi `LateUpdate` chỉ để đề phòng skin đổi vài lần trong cả phiên chơi.

## 9. GetComponent ở callback va chạm: cân bằng tần suất và cấu trúc

Không phải mọi lần `GetComponent` đều sai. Ví dụ khi viên đạn va vào Collider lạ, hệ thống có thể cần xem Collider đó có `IDamageable` hoặc `Health` không. Nếu mỗi viên đạn chỉ va một lần, tra cứu theo contact có thể hợp lý hơn xây registry toàn bộ Collider chỉ để tiết kiệm một call hiếm.

```csharp
using UnityEngine;

public sealed class ProjectileImpact2D : MonoBehaviour
{
    [SerializeField] private int damage = 10;

    private void OnTriggerEnter2D(Collider2D other)
    {
        // Chỉ một lần cho mỗi sự kiện va chạm liên quan.
        if (!other.TryGetComponent<Health2D>(out var health))
            return;

        health.TakeDamage(damage);
    }
}
```

Trong ví dụ, `Health2D` là **Component gameplay do dự án định nghĩa**, không phải lớp built-in của Unity. Để compile, dự án cần có lớp `Health2D : MonoBehaviour` với hàm `TakeDamage(int)` tương ứng.

**Một vấn đề thực tế:** Collider có thể nằm ở child object, còn `Health2D` ở root. `other.TryGetComponent` chỉ tìm trên cùng GameObject có Collider; nếu mô hình game của bạn đặt Health ở parent, cần dùng một `DamageReceiver` trên hitbox hoặc tra `GetComponentInParent<Health2D>` tại thời điểm contact, rồi cân nhắc cache quan hệ hitbox → chủ sở hữu khi thực sự có nhiều va chạm.

Nếu hệ bullet dùng **pool** và có hàng nghìn contact/giây, đo chi phí trên Player trước khi quyết định đưa `DamageReceiver` trực tiếp lên từng Collider. Caching một quan hệ dài hạn là tốt khi đối tượng ổn định, nhưng có thể sai khi hitbox được chuyển sang owner khác.

## 10. Không cache kết quả động một cách mù quáng

Một cache chỉ đúng nếu có quy tắc **bất biến** hoặc **invalidation**.

| Thứ được cache | Tình huống làm nó cũ | Quy tắc cập nhật đúng |
| --- | --- | --- |
| `Rigidbody2D` cùng Prefab | Script hoặc tool tháo/thay Component runtime | Thiết kế không thay cấu trúc hoặc làm mới lúc có thay đổi. |
| `Transform Player` | Player chết, respawn, đổi avatar | Provider/Factory phát target mới. |
| `Camera` đang render gameplay | Cutscene, split-screen, switch view | Camera coordinator inject camera mới. |
| `Animator`/Renderer child | Đổi model/skin, disable/replace child | Skin system báo thay renderer. |
| `AudioSource` trong Scene | Scene unload, source về pool | Owner Scene dọn/bind lại. |
| Mảng `GetComponentsInChildren` | Spawn thêm child/collider hoặc thay hierarchy | Chạy lại tại sự kiện sửa hierarchy, không mỗi frame. |
| Kết quả `FindGameObjectsWithTag("Enemy")` | Enemy spawn/despawn | Registry đăng ký/hủy đăng ký hoặc quét theo chu kỳ có kiểm soát. |
| `ScriptableObject` cấu hình | Runtime đổi data tham chiếu hoặc hot reload trong Editor | Phân biệt asset config bất biến và state phiên chơi; invalidate có chủ đích. |

**Object pool là phép thử bắt buộc:** một Enemy được Disable rồi đưa về pool; Player chết; Enemy được reuse sau khi Player mới xuất hiện. Nếu Enemy còn giữ target của lượt cũ hoặc subscription cũ, tối ưu cache đã tạo bug. Bản pool phải có hợp đồng `OnAcquire/Configure`, `OnRelease` và cơ chế ownership.

### Không lạm dụng singleton hoặc static cache

`static Player Instance` có thể đơn giản trong game single-player, nhưng dễ có các vấn đề:

- Scene mới có Player khác nhưng field static vẫn trỏ tới object đã Destroy.
- Cấu hình Enter Play Mode không reload domain có thể khiến state static giữ giá trị qua lượt chạy trong Editor nếu không được reset phù hợp.
- Additive Scene hoặc multiplayer có nhiều Player, nên “Instance” không còn nghĩa duy nhất.
- Unit/EditMode tests phải dọn state giữa các ca, nếu không dễ bị phụ thuộc thứ tự chạy.

Static reference không tự sai; vấn đề là **lifetime và quyền sở hữu không rõ**. Với đối tượng phiên chơi, scene/session manager có vòng đời minh bạch và API cấp reference thường dễ kiểm thử hơn global lookup trong mọi script.

## 11. UI, Camera và dịch vụ dùng chung

### 11.1. World-space marker và HUD

Giả sử có 80 thanh máu Enemy dạng UI, mỗi thanh tìm `Camera.main` và `GetComponentInChildren<TextMeshProUGUI>()` trong `LateUpdate`. Có hai dependency khác nhau:

- **Camera** có thể đổi khi cutscene/split-screen: UI manager inject Camera theo mỗi viewport/player.
- **Text/Image Component** của Prefab HUD là cấu trúc ổn định: cache trong `Awake` hoặc gán qua Inspector.

Chỉ cập nhật text khi HP **thật sự thay đổi**. Việc cache TMP reference giúp giảm lookup, nhưng nếu vẫn gán lại string mỗi frame, Canvas/layout/mesh có thể rebuild và CPU/UI vẫn cao. Tối ưu đúng thường gồm **cache reference + update theo sự kiện + giảm số UI đang hiển thị**.

### 11.2. Các manager toàn Scene

Âm thanh, lưu game, nhiệm vụ và UI có thể dùng manager persistent. Thay vì mỗi SFX gọi `FindFirstObjectByType<AudioManager>()`:

1. Game bootstrap tạo manager theo một ownership rõ.
2. Factory/controller inject manager vào hệ con hoặc cấp handle/service interface.
3. Khi Scene unload hoặc session đổi, owner thông báo/hủy reference liên quan.
4. Hạn chế static caches nếu hệ thống phải hỗ trợ nhiều phiên, test và multiplayer.

**Không cần truyền 20 tham chiếu qua mọi constructor để tránh một lookup duy nhất.** Nếu một manager được tìm **một lần lúc mở Scene**, việc xây dependency graph phức tạp chỉ để loại bỏ nó có thể khó bảo trì hơn giá trị hiệu năng. Tập trung vào điểm nóng có bằng chứng.

### 11.3. Vật lý và animation

Khi `FixedUpdate` cần Rigidbody, cache nó. Khi `Update` cần Animator, cache nó; dùng hashed parameter ID nếu cùng tham số được gọi thường xuyên. Nhưng **đừng nhầm lookup với chi phí chính**: AI raycast, `Physics2D` contacts, Animator graph/IK và CPU rendering có thể nặng hơn vài lời gọi GetComponent.

## 12. Benchmark: đo lời gọi và thời gian, không đo bằng cảm giác

### 12.1. Dùng ProfilerMarker để cô lập lookup

Đây là một script **benchmark có chủ đích**, không gắn vào bản game phát hành. Nó tìm Player theo tag khi nhấn nút test, so với đường đọc reference đã gán, và đặt marker rõ trong CPU Profiler. Không dùng thời gian chạy của cả vòng lặp làm “chi phí chính xác của một Find”, vì compiler/engine, cache, profiler overhead và pattern lặp có thể làm kết quả sai lệch.

### `LookupProfilerProbe.cs`

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class LookupProfilerProbe : MonoBehaviour
{
    private static readonly ProfilerMarker FindMarker =
        new ProfilerMarker("GAME_UNITY.Lookup.FindWithTag");

    private static readonly ProfilerMarker CacheMarker =
        new ProfilerMarker("GAME_UNITY.Lookup.CachedAccess");

    [SerializeField] private Transform cachedPlayer;
    [SerializeField, Min(1)] private int iterations = 1000;

    // Kích hoạt qua Context Menu trong Editor hoặc nút QA.
    [ContextMenu("Benchmark Lookups")]
    public void Benchmark()
    {
        // Cần có GameObject mang tag Player trong test Scene.
        int hits = 0;

        using (FindMarker.Auto())
        {
            for (int i = 0; i < iterations; i++)
            {
                GameObject found = GameObject.FindWithTag("Player");
                if (found != null) hits++;
            }
        }

        using (CacheMarker.Auto())
        {
            for (int i = 0; i < iterations; i++)
            {
                if (cachedPlayer != null) hits++;
            }
        }

        Debug.Log(
            $"Lookup probe: iterations={iterations}, hits={hits}", this);
    }
}
```

**Diễn giải đúng:** script đặt markers quanh **1.000 lời gọi tuần tự**, không mô phỏng chính xác 100 Enemy chạy AI trong nhiều frame. Đọc sample CPU để nhận biết chi phí tương đối. Sau đó dùng một **Scene thật với 100/200/400 Enemy**, đánh giá tổng main-thread work và frame time trước/sau thay đổi; đây mới là bằng chứng có giá trị cho game.

**Đừng chạy benchmark trong `Update` vô hạn hoặc để `Debug.Log` trong từng vòng lặp.** Việc log/profiling chi tiết có thể làm méo kết quả và tăng GC. Nếu cần microbenchmark độ tin cậy cao, phải có warm-up, nhiều lượt, thứ tự test đảo A/B, giá trị result được sử dụng và công cụ đo phù hợp; vẫn cần xác nhận bằng kịch bản gameplay đại diện.

### 12.2. Phép thử A/B ở mức gameplay

| Nhóm | Cấu hình | Thống nhất điều kiện |
| --- | --- | --- |
| **A — Baseline** | 200 Enemy dùng `FindWithTag` + `GetComponent` trong FixedUpdate | Cùng Prefab, số lượng, camera path, physics step, AI, VFX. |
| **B — Cached + Injected** | 200 Enemy dùng `EnemyChaseCached` và factory inject target | Chỉ thay cách lấy reference; không đổi logic di chuyển. |
| **C — Dynamic Target** | 200 Enemy dùng provider + event, đổi Player giữa bài | Xác nhận có rebind đúng và không tạo spike Find khi respawn. |
| **D — Pool Stress** | Spawn/despawn 200 Enemy qua 10 lượt | Xác nhận không giữ reference, handler hoặc object đã hủy. |

Trên Player build thiết bị đích, ghi **CPU main-thread frame time**, `Scripts`/`FixedUpdate` samples, GPU frame time, GC Alloc, P50/P95/P99 frame interval và hành vi AI. **Thay một biến mỗi lượt**; nếu cùng lúc giảm AI tần suất và particle count, không thể quy cải thiện cho caching.

### 12.3. Công cụ cần dùng

| Công cụ | Giúp trả lời | Hạn chế |
| --- | --- | --- |
| Unity Profiler CPU Usage/Timeline | Lookup và AI nằm ở đâu trên main thread? Có chờ worker/physics không? | Marker và chi tiết có thể khác theo Unity version. |
| ProfilerMarker do dự án đặt | Đo vùng truy vấn/AI có chủ đích | Đo overhead của instrumentation khi benchmark quá nhỏ. |
| Memory/GC Alloc | Đường tìm mảng/chuỗi có tạo allocation không? | Không mọi API Find đều cấp phát giống nhau; cần đo từng overload/version. |
| Frame Debugger/GPU Profiler | Có phải game thực sự CPU-bound không? | Không trực tiếp đo thời gian lookup C#. |
| Player build + tool hệ điều hành | Hiệu năng thực, thermal và CPU core | Editor/Development Build có overhead; release build mới là phép xác nhận. |

**Một nguyên tắc đo quan trọng:** nếu game bị giới hạn ở 30 FPS và GPU nhàn, giảm 2 ms script có thể vẫn cho FPS 30 vì `WaitForTargetFPS`. Đó không có nghĩa caching không hiệu quả; cần xem **CPU work** và headroom, hoặc đo với limiter được điều chỉnh có kiểm soát trong kịch bản riêng.

## 13. Quy trình refactor an toàn một hệ Enemy

Nếu nhận một dự án có `FindWithTag` khắp nơi, đừng dùng search-replace để đổi tất cả thành singleton ngay. Làm từng bước:

1. **Đo baseline:** xác định bao nhiêu Enemy hoạt động, tần suất `Update/FixedUpdate`, CPU markers và frame time trên thiết bị đích.
2. **Phân loại lookup:** cùng GameObject, child cố định, target Scene, manager persistent, target động hay truy vấn theo sự kiện.
3. **Chọn owner:** reference cấu trúc cache trong `Awake`/Inspector; reference động inject từ spawn manager hoặc provider.
4. **Thay code một hệ:** ví dụ chỉ Enemy movement, giữ nguyên logic điều hướng/va chạm; không refactor AI chiến thuật cùng lúc.
5. **Kiểm tra vòng đời:** tạo Enemy từ Scene và prefab runtime, Disable/Enable, pool reuse, Player chết/respawn, additive Scene unload.
6. **Đo lại:** so main-thread work và P95 với cùng workload; không chỉ kiểm tra FPS trung bình.
7. **Quyết định tiếp:** nếu lookup là tỷ lệ nhỏ của frame, chuyển sang hotspot lớn hơn như Physics, Animator, AI queries hoặc UI rebuild.

### Một checklist review mỗi field cache

| Câu hỏi | Nếu câu trả lời là “không” |
| --- | --- |
| Ai tạo và sở hữu object được tham chiếu? | Cần owner rõ trước khi cache. |
| Object có tồn tại trong suốt thời gian sử dụng không? | Cần invalidation/rebind. |
| Có thể gán reference từ Inspector mà không khóa Prefab vào Scene? | Chuyển sang injection khi spawn. |
| Người chơi có thể đổi Scene/respawn hoặc dùng pool không? | Test reference stale và event unsubscribe. |
| Tìm trong hot path có thật sự đáng kể trên CPU Profiler không? | Ưu tiên hotspot khác, tránh kiến trúc hóa quá mức. |
| Refactor có giữ đúng gameplay của phiên bản trước không? | Dừng tối ưu và sửa correctness trước khi so hiệu năng. |

## 14. Ma trận kiểm thử tính đúng và hiệu năng

| Ca | Điều kiện | Dấu hiệu PASS |
| --- | --- | --- |
| A01 | Enemy Prefab active trong Scene, Rigidbody2D được gán | Di chuyển đúng; không gọi GetComponent mỗi fixed step. |
| A02 | Enemy Prefab thiếu field Rigidbody2D nhưng vẫn có Component | `Awake` cache được fallback; không có NullReference. |
| A03 | Spawn bằng `EnemySpawnFactory` | Enemy nhận đúng Player, không tìm Scene liên tục. |
| A04 | Spawn Enemy trước khi Player xuất hiện | Enemy không crash; sau SetTarget/Configure thì hoạt động. |
| A05 | Player bị Destroy rồi respawn | Provider phát target mới; Enemy không tiếp tục đọc object đã hủy. |
| A06 | Enemy Disable/Enable từ pool | Subscription không trùng, target mới đúng, không giữ target của lượt trước. |
| A07 | Scene gameplay unload khi manager persistent | Manager/Enemy bỏ reference Scene cũ và bind theo session mới. |
| A08 | Camera gameplay đổi khi cutscene | UI/aim dùng Camera mới do coordinator cung cấp, không lấy nhầm camera phụ. |
| A09 | Child renderer được thay bởi skin mới | Cache được invalidated/reassigned đúng một lần theo sự kiện. |
| A10 | Hai Player có cùng tag | Target có thể chọn theo game rules, không phụ thuộc FindWithTag ngẫu nhiên. |
| A11 | 50/200/400 Enemy chạy AI cùng lúc | Có CPU frame time và số lookup trước/sau, không xuất hiện GC bất thường. |
| A12 | `FixedUpdate` chạy nhiều lần trong một render frame | Không lấy FPS × constant sai; physics timestep và AI vẫn đúng. |
| A13 | Enemy tương tác Collider child với Health root | Lookup theo ownership/collision đúng, damage không bị mất. |
| A14 | 10 lần spawn/despawn pool, Scene reload | Không có stale reference/event leak, số Enemy active và provider đúng. |
| A15 | Player build Android/PC theo cấu hình đích | P95 CPU frame time/headroom cải thiện hoặc không xấu đi, gameplay không sai. |
| A16 | Game đạt cap FPS trước/sau refactor | So CPU work/Profiler thay vì báo không thay đổi vì FPS vẫn capped. |

Mỗi ca nên có **build ID, Unity version, thiết bị, số NPC, target FPS, physics timestep, scene/camera path, cách lấy reference và ảnh/log lỗi**. Với profiler, giữ cùng workload, bỏ lượt khởi động chưa ổn định và ghi riêng những frame có load/respawn để không gộp thành số combat ổn định.

## 15. Bài tập: tối ưu 240 Enemy trong một Scene 2D

**Bối cảnh:** game Unity 2D có **240 Enemy** cùng hoạt động trong một level. Mỗi Enemy dùng `FixedUpdate`, gọi `GameObject.FindWithTag("Player")` **một lần**, `GetComponent<Rigidbody2D>()` **một lần** và `GetComponent<Animator>()` **một lần**. Physics timestep đang đặt **0,02 s**. Player có thể chết/respawn; Enemy dùng pool. Thiết bị mục tiêu là Android 30 FPS, ngân sách frame khoảng **33,33 ms**.

Dữ liệu profiling giả định từ một Player build ở cùng workload:

| Cấu hình | Main-thread work P95 | GPU work P95 | P95 frame interval |
| --- | ---: | ---: | ---: |
| **Trước tối ưu** | 26 ms | 18 ms | 34 ms |
| **Sau cache + injection** | 20 ms | 18 ms | 33,4 ms |

Các số liệu là **giả định của bài tập**, không phải benchmark thực tế của Unity. GPU, CPU và frame interval đo riêng; không cộng 26 + 18 để dự đoán FPS.

### Yêu cầu

1. Tính số lookup `FindWithTag` mỗi giây và tổng số lookup của cả ba API ở trạng thái 50 fixed steps/giây. Phân biệt số lời gọi với số ms CPU.
2. Nêu vị trí cache hợp lý cho `Rigidbody2D` và `Animator`; tại sao không tìm lại Player bằng tag mỗi lần Enemy tái sử dụng?
3. Thiết kế đường truyền target qua Factory/Provider khi Player spawn/respawn và khi một Enemy được lấy từ pool.
4. So P95 main-thread work trước/sau, tính **mức giảm tuyệt đối và phần trăm**; giải thích vì sao P95 frame interval vẫn khoảng 33,4 ms.
5. Đề xuất hai tình huống hồi quy sẽ bắt được cache cũ sau Scene unload/skin change.
6. Viết một bảng A/B ghi build ID, số Enemy, timestep, CPU/GPU/frame interval, GC Alloc và kiểm tra tính đúng của hành vi tấn công.
7. Nêu khi nào nên dừng refactor lookup và chuyển sang tối ưu AI/Physics hoặc GPU.

### Tự đối chiếu

- Với timestep 0,02 giây, nhịp danh nghĩa là **50 FixedUpdate/s**. `240 × 50 = 12.000` lần `FindWithTag`/giây; ba API tương ứng khoảng **36.000 lookup/giây** nếu mọi Enemy chạy đều và không bỏ bước. Đây không phải thời gian CPU.
- `Rigidbody2D` và `Animator` cùng Prefab có thể cache trong `Awake` hoặc gán Inspector. Player là dependency phiên chơi, nên Factory inject và Provider cập nhật khi respawn; pool reuse phải rebind.
- Main-thread work P95 giảm **26 − 20 = 6 ms**, tương ứng `6/26 × 100% ≈ 23,1%`. P95 frame interval gần 33,33 ms có thể do frame cap/pacing và các chi phí khác; không khẳng định chỉ từ bảng rằng caching “không có tác dụng”.
- GPU work không đổi 18 ms là phù hợp vì thay đổi này nhắm vào CPU reference lookup; không mong nó tự giảm overdraw/material shading.
- Test hồi quy: Player Destroy rồi Scene/Provider thay, hoặc body renderer bị thay khi đổi skin; Enemy/marker phải nhận reference mới đúng lúc.
- Có thể dừng tối ưu cache khi trace cho thấy lookup còn rất nhỏ trong CPU budget và AI/Physics/GPU là đường găng; correctness và bảo trì vẫn được ưu tiên.

## 16. Những hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Mọi GetComponent đều phải xóa bằng mọi giá.” | Một lần ở `Awake` hoặc sự kiện va chạm hiếm thường hợp lý; tránh lặp trong hot path khi đã biết reference. |
| “Dùng static cache là giải pháp nhanh nhất.” | Static chỉ hữu ích khi ownership/lifetime rõ; dễ lỗi Scene unload, Play Mode reload và multiplayer. |
| “FindAnyObjectByType mới nên gọi mỗi frame cũng rẻ.” | Tên API không thay thế việc đo; truy vấn Scene và reference trực tiếp có chi phí/ý nghĩa khác nhau. |
| “Nếu target null thì cứ Find lại mỗi frame.” | Có thể tạo spike khi nhiều đối tượng cùng mất target; ưu tiên event/provider hoặc retry có nhịp khi cần fallback. |
| “Cache Component rồi không cần kiểm tra null.” | Native Unity Object có thể bị Destroy; data phiên chơi cần invalidation và rebind. |
| “CPU giảm mà FPS không đổi nghĩa là không cải thiện.” | Game có thể đang capped hoặc GPU-bound; đo main-thread work và headroom. |
| “Cache hết mảng Enemy một lần cho toàn bộ game.” | Enemy spawn/despawn làm mảng cũ; registry phải cập nhật hoặc quét có kiểm soát. |
| “Refactor lookup đồng thời đổi AI để tiết kiệm thời gian test.” | Khó quy nguyên nhân và dễ sai gameplay; thay một yếu tố mỗi lượt. |

## 17. Checklist trước khi hoàn thành tối ưu CPU

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Đã chứng minh đoạn code là hot path chưa? | Có call frequency và CPU Profiler trên kịch bản thật. |
| Reference ổn định có được gán/cache đúng không? | Inspector/`Awake`, không GetComponent lặp mỗi step. |
| Dependency động có owner và lifecycle rõ không? | Factory/provider gán khi spawn và rebind khi target đổi. |
| Pool/Scene unload có làm reference cũ tồn tại không? | Test Disable/Enable, Destroy, respawn, additive Scene. |
| Có quản lý subscription đúng không? | Không event handler trùng hoặc giữ object đã hủy. |
| Lookup bên ngoài hot path có được giữ đơn giản không? | Không thêm registry phức tạp khi chỉ tìm một lần. |
| Có dùng cache trong hot path mà không lặp công việc khác? | Không cập nhật text/material/Animator tham số vô ích mỗi frame. |
| Có so cùng CPU/GPU budget và không nhầm FPS cap không? | Trước/sau giữ workload, dùng Profiler và frame interval đúng. |
| Gameplay còn chính xác không? | Target/đòn đánh, camera, UI, physics và spawn behavior qua test. |

**Ghi nhớ:** tối ưu reference trong Unity không phải “tìm một lần rồi quên”, mà là **chọn nơi giải quyết dependency đúng vòng đời**. Cache `Component` ổn định, inject object thuộc phiên chơi, làm mới khi spawn/despawn và tránh quét Scene trong `Update`/`FixedUpdate`. Khi có bằng chứng từ CPU Profiler và kiểm thử vòng đời, bạn sẽ giảm công việc lặp lại mà vẫn giữ hành vi Scene, Prefab và gameplay đúng trên **thiết bị đích**.
