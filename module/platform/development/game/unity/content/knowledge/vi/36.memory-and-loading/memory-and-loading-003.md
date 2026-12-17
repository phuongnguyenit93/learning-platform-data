# Tìm đối tượng, asset và sự kiện giữ tham chiếu ngoài ý muốn

> **Chương:** Bộ nhớ và tải  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject, prefab; lập trình C# với MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bộ nhớ managed**, **native của Unity**, **GPU/graphics memory** và **asset được giữ do phụ thuộc hoặc reference count**.
2. Giải thích vì sao một `GameObject` đã bị `Destroy` không đồng nghĩa mọi object C#, delegate, texture hoặc AssetBundle liên quan đã được giải phóng.
3. Dùng Unity **Memory Profiler** để chụp hai snapshot, so sánh object count/size và truy theo **đường tham chiếu** thay vì chỉ nhìn tổng RAM.
4. Nhận ra các nguồn giữ tham chiếu ngoài ý muốn: **static event**, lambda/closure, `UnityEvent`, singleton sống qua scene, coroutine/task, collection và callback tải asset.
5. Viết một `MonoBehaviour` đăng ký/hủy đăng ký event đúng vòng đời, kèm Play Mode test chứng minh listener không tồn tại sau khi đóng UI hoặc chuyển scene.
6. Phân biệt việc **hủy instance**, **release handle Addressables**, **thả reference tới asset**, **unload asset không còn dùng** và **GC**.
7. Thực hiện quy trình tái hiện → đo → tìm owner → sửa → đo lại, bảo đảm không gây lỗi “asset bị unload khi còn dùng”.

## 1. “Không còn thấy trên màn” không có nghĩa đã được giải phóng

Một màn Inventory được đóng, UI biến mất nhưng bộ nhớ vẫn tăng mỗi lần mở lại. Trong Unity có nhiều nguyên nhân khác nhau:

- `InventoryView` đã bị hủy về phía Unity, nhưng một **event của service sống lâu** vẫn giữ delegate đến object C# của view.
- Một `List<GameObject>` hoặc cache trong singleton tiếp tục giữ reference của object scene cũ.
- `Addressables.LoadAssetAsync` thành công, sprite được dùng xong nhưng **handle chưa được `Release`**.
- `Addressables.InstantiateAsync` tạo prefab mới cho mỗi lần vào shop mà không được **`ReleaseInstance`**.
- Code dùng `renderer.material` liên tục khiến sinh **material instance** rồi không quản lý vòng đời.
- Một `RenderTexture` hoặc `Texture2D` được tạo bằng `new`/`Create` ở runtime nhưng không được giải phóng theo cơ chế phù hợp.

Các triệu chứng có thể giống nhau: Memory Profiler thấy số object tăng, GC heap lớn hơn hoặc hệ điều hành giết ứng dụng vì thiếu RAM. **Cách sửa lại khác nhau** tùy chủ sở hữu tham chiếu và loại tài nguyên.

```mermaid
flowchart LR
    A[Scene / Prefab / UI] --> B[MonoBehaviour và managed object]
    S[Service sống lâu / static field / event] -->|Delegate, List, cache| B
    B --> C[UnityEngine.Object wrapper]
    C --> D[Native Unity object / Texture / Mesh]
    E[Addressables handle] -->|Giữ dependency| F[AssetBundle / Asset]
    B -->|Reference khác| F
    D --> G[Graphics driver / GPU resources]
```

Sơ đồ mô tả **đường tham chiếu có thể tồn tại**, không khẳng định mọi tài nguyên luôn có đủ các lớp trên. Memory Profiler, GC và AssetBundle/Addressables quản lý những phần khác nhau của quá trình sống/chết đó.

## 2. Hiểu các loại bộ nhớ và “đường giữ sống”

| Loại dữ liệu | Ví dụ | Ai ảnh hưởng vòng đời? | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Managed heap** | `List<T>`, class C#, delegate, closure | GC khi object **không còn được tham chiếu từ các root** | Static fields, event publishers, cache, task/coroutine, instance fields. |
| **Native Unity objects** | `Texture2D`, `Material`, `Mesh`, `GameObject`, `AudioClip` | Unity engine, `Destroy`, asset lifecycle, dependency rules | Có instance/asset native còn sống hay không; chúng do ai sở hữu? |
| **GPU/graphics memory** | Texture upload, buffers, render targets | Renderer/driver, graphics API, Unity resources | RT chưa `Release`/`Destroy`, texture còn dùng hoặc driver giữ bộ nhớ tạm. |
| **Managed-to-native wrapper** | Biến C# kiểu `UnityEngine.Object` | GC quản lý wrapper; Unity quản lý native object | Wrapper còn tồn tại sau khi native object bị Destroy. |
| **Addressables/AssetBundle dependency** | Handle tải prefab kéo theo texture/material | Bộ đếm tham chiếu của hệ tải asset | Handle còn được giữ, instance chưa release, dependencies vẫn đang dùng. |
| **Memory pool / cache chủ đích** | Object pool, atlas preload, shared inventory data | Service/owner định nghĩa chính sách cache | Số phần tử có giới hạn? Thả khi unload scene hoặc memory pressure? |

### Cơ chế “đường giữ sống”

Trong managed C#, GC thường giữ một object nếu nó còn **reachable** từ một GC root: stack đang thực thi, static field, handle của runtime hoặc một object khác đang reachable. Với event:

```text
Static / DontDestroyOnLoad GameManager
└── event HealthChanged (publisher)
    └── delegate đến InventoryHud.OnHealthChanged
        └── InventoryHud instance
            └── fields: item models / icon references / UI state
```

Khi đóng màn bằng `Destroy(hud.gameObject)` nhưng không tháo event, **delegate vẫn có thể giữ managed target**. Điều đó không chứng minh tất cả texture native còn được giữ, nhưng là dấu hiệu ownership sai và có thể làm leak managed objects hoặc gây callback tới `UnityEngine.Object` đã bị hủy.

**Unity “fake null”:** đối tượng kế thừa `UnityEngine.Object` có so sánh `obj == null` đặc biệt: wrapper managed có thể còn tồn tại sau khi native object đã bị Destroy và phép so trả `true`. Đừng lấy `obj == null` làm bằng chứng GC đã thu hồi managed wrapper hay mọi reference đã được gỡ. Đối với một class C# thông thường không kế thừa `UnityEngine.Object`, cơ chế này không áp dụng.

### Không nhầm leak với cache hoặc sự dao động của allocator

Tổng reserved memory của Unity/managed heap có thể **không giảm ngay** sau khi object được giải phóng. Allocator có thể giữ vùng nhớ đã cấp phát để tái sử dụng; graphics driver cũng có cache riêng. Vì vậy:

- **Một snapshot RAM lớn** không đủ chứng minh leak.
- **Dữ liệu tăng qua nhiều chu kỳ mở/đóng lặp lại**, đặc biệt số instance của class không trở về mức ổn định, là dấu hiệu đáng điều tra.
- Cần xem **đối tượng cụ thể và đường giữ reference**, không chỉ một con số tổng.
- Không gọi `GC.Collect()` mỗi lần đóng menu để “chữa leak”: nếu vẫn còn reference giữ object, GC không thể giải phóng nó; ép GC còn có thể gây hitch.

## 3. Dùng Unity Memory Profiler để tìm owner giữ object

Trong Unity phiên bản phù hợp, dùng package **Memory Profiler** (`com.unity.memoryprofiler`) và cửa sổ công cụ tương ứng. Tên tab, menu và khả năng truy vết có thể thay đổi theo Unity/package, nhưng phương pháp vẫn giống nhau:

1. **Xác định kịch bản tái hiện:** từ menu chính mở level, tải prefab, quay về menu; lặp lại 5–10 lần mà không reset process. Ghi số scene/asset đang dùng và trạng thái cache có chủ đích.
2. **Snapshot A – baseline:** khi đang ở menu sau warm-up, tải xong các tài nguyên khởi tạo dự kiến, chụp snapshot bộ nhớ.
3. **Thực hiện chu kỳ:** mở Inventory/Level, tương tác, đóng/unload. Đợi việc unload/`Release` bất đồng bộ hoàn tất theo API liên quan và engine xử lý việc hủy cuối frame.
4. **Snapshot B – sau một chu kỳ:** chụp lại đúng trạng thái menu. Tiếp tục nhiều chu kỳ rồi tạo **Snapshot C** để xem xu hướng.
5. **Compare Snapshots:** phân nhóm managed objects, Unity Objects, textures/materials/meshes, object count và dung lượng; tìm loại **tăng đều sau khi scene đã đóng**.
6. **Đi theo references:** chọn object đáng nghi và xem **Referenced By / References / Paths to Root** hoặc các màn tương đương trong phiên bản package; xác định `static`, delegate, collection hay asset owner.
7. **Đưa ra giả thuyết nhỏ:** ví dụ `HealthEvents` ở service persistent còn giữ `InventoryHud`. Thay đúng một chỗ cleanup, chụp lại theo cùng chu kỳ.

### Điều gì không được kết luận từ snapshot?

| Nhìn thấy | Có thể nói | Chưa đủ cơ sở nói |
| --- | --- | --- |
| Managed heap reserved không giảm | Runtime vẫn giữ vùng nhớ đã cấp phát. | Chắc chắn C# leak. |
| Nhiều `InventoryHud` trong Managed Objects | Cần tìm đường giữ object qua GC roots. | Tất cả đều là GameObject native còn sống. |
| `Texture2D` vẫn tồn tại | Có asset/native resource còn sống hoặc được tham chiếu. | Texture ấy chắc chắn bị giữ bởi event này. |
| Addressables ref count còn lớn | Vẫn có handle/instance/dependency cần kiểm tra. | Nên release tất cả ngay lập tức. |
| GC Alloc mỗi frame = 0 | Không có managed allocation ghi nhận ở vùng đo. | Không có native allocation, không có leak, không có tải asset. |

Memory snapshot có thể tốn thời gian, bộ nhớ hoặc làm game dừng tạm để chụp. **Không đo FPS trong khi snapshot**; nên capture trên **player build/thiết bị đích** nếu cần kết luận về RAM mobile, bởi Editor thường nắm thêm asset/preview/inspector và làm dữ liệu khác bản build.

## 4. Event và lambda: một reference rất nhỏ có thể giữ cả màn UI

Trong C#, một **instance event** giữ delegate tới các method đã đăng ký. Delegate của instance method thường giữ reference tới **target**. Nếu publisher sống qua scene (service `DontDestroyOnLoad`, event bus trong singleton hoặc static event), listener của UI scene cũ có thể tiếp tục reachable.

Ví dụ sai thường gặp — **đoạn trích minh họa, không phải một file C# độc lập**:

```csharp
// Trong InventoryHud, khi GameSignals là service sống lâu:
private void OnEnable()
{
    GameSignals.HealthChanged += hp => RefreshHealth(hp);
}

private void OnDisable()
{
    GameSignals.HealthChanged -= hp => RefreshHealth(hp); // SAI.
}
```

Hai biểu thức lambda được tạo ở hai vị trí khác nhau **không bảo đảm là cùng delegate đã đăng ký**; trong trường hợp này không tháo được listener cũ. Mỗi lần bật/tắt UI có thể thêm một callback mới. Nếu lambda còn capture local variables hoặc `this`, đồ thị tham chiếu có thể giữ cả object và dữ liệu khác trong closure.

### Sửa bằng phương thức có tên hoặc lưu delegate

```csharp
// Trong cùng InventoryHud; giả định GameSignals có event Action<int>.
private void OnEnable()
{
    GameSignals.HealthChanged += RefreshHealth;
}

private void OnDisable()
{
    GameSignals.HealthChanged -= RefreshHealth;
}

private void RefreshHealth(int hp)
{
    // Cập nhật UI. Không giữ Asset/Texture ngoài nhu cầu.
}
```

**Quy ước:** nếu subscription phục vụ **chỉ khi component đang hiển thị/active**, đăng ký ở `OnEnable`, tháo ở `OnDisable`. Nếu subscriber cần nghe event khi component đang disable vì lý do thiết kế, phải có **owner dài hạn và cleanup rõ ràng**; có thể đăng ký ở `Awake`/`Start` và tháo `OnDestroy`, nhưng không áp dụng máy móc cho mọi UI. Luôn kiểm tra publisher còn sống khi listener bị hủy.

### Những nơi khác cũng giữ delegate

| Nguồn subscription | Cơ chế có thể giữ listener | Hướng xử lý |
| --- | --- | --- |
| **Static C# event** | Root tĩnh sống tới khi domain/process reset; giữ target delegate. | `-=` đúng handler, reset static state có chủ đích trong vòng đời app/test. |
| **Instance event trên singleton** | Publisher persistent giữ view từ scene cũ. | Chủ động unsubscribe khi UI đóng/unload scene. |
| **UnityEvent.AddListener** | Runtime listener được thêm vào UnityEvent. | `RemoveListener` với cùng method/delegate; đừng dựa vào `RemoveAllListeners` để xóa các callback persistent trong Inspector. |
| **Inspector UnityEvent persistent listener** | Reference được serialize trong scene/prefab. | Kiểm tra Inspector và lifecycle object, không nhầm với runtime listener. |
| **Lambda đóng trên object** | Delegate giữ closure; closure có thể giữ `this`, service và dữ liệu khác. | Dùng method có tên hoặc giữ chính xác một `Action`/`UnityAction` để tháo. |
| **Task/timer/coroutine/tween** | Callback/chờ hoàn tất còn reference tới target. | Quản lý cancellation, stop/kill theo owner và xử lý callback đến muộn. |
| **ScriptableObject event channel** | Asset được load/persistent giữ danh sách callback C#. | Gỡ listener của scene trong `OnDisable`; phân biệt asset reference và listener ownership. |

**Phân biệt:** một `UnityEvent` Inspector đã gắn `Button.onClick` không nhất thiết gây leak sau khi **cả Button và GameObject đều bị hủy**; phải tìm **publisher nào còn sống** và đường reference thật. Tránh xóa tất cả listener mỗi lần chuyển scene khi đó là những listener hợp lệ của các thành phần còn dùng.

## 5. C# mẫu: publisher sống lâu và HUD không để lại listener cũ

Ta mô phỏng một service quản lý HP tồn tại qua các màn và một HUD xuất hiện/tắt theo scene. Mã chỉ kiểm tra **ownership event**, không cần Canvas hay TextMeshPro để chạy test.

Tạo **`LevelHealthEvents.cs`** trong runtime assembly:

```csharp
using System;

public sealed class LevelHealthEvents
{
    public event Action<int> HealthChanged;

    // Chỉ dùng cho test/debug; GetInvocationList tạo mảng tạm.
    public int DebugListenerCount =>
        HealthChanged == null ? 0 : HealthChanged.GetInvocationList().Length;

    public void Publish(int hp)
    {
        HealthChanged?.Invoke(hp);
    }
}
```

`DebugListenerCount` không nên đọc trong `Update`: `GetInvocationList()` cấp phát mảng để quan sát delegate. Trong production có thể dùng marker/diagnostic build hoặc không expose property này. Đoạn demo chỉ có một publisher **C# thuần**, không tạo singleton toàn cục để tránh gây nhiễu các Play Mode tests.

Tạo **`HealthHudListener.cs`** và gắn lên một GameObject khi màn HUD được mở:

```csharp
using UnityEngine;

public sealed class HealthHudListener : MonoBehaviour
{
    private LevelHealthEvents source;
    private bool subscribed;

    public int NotificationCount { get; private set; }
    public int LastHp { get; private set; }

    // Có thể đổi service khi chuyển scene hoặc bắt đầu phiên chơi mới.
    public void Configure(LevelHealthEvents newSource)
    {
        Unsubscribe();
        source = newSource;

        if (isActiveAndEnabled)
            Subscribe();
    }

    private void OnEnable()
    {
        Subscribe();
    }

    private void OnDisable()
    {
        Unsubscribe();
    }

    private void OnDestroy()
    {
        // Idempotent: không lỗi nếu OnDisable đã gỡ listener.
        Unsubscribe();
    }

    private void Subscribe()
    {
        if (source == null || subscribed)
            return;

        source.HealthChanged += OnHealthChanged;
        subscribed = true;
    }

    private void Unsubscribe()
    {
        if (!subscribed)
            return;

        source.HealthChanged -= OnHealthChanged;
        subscribed = false;
    }

    private void OnHealthChanged(int hp)
    {
        NotificationCount++;
        LastHp = hp;
        // Trong HUD thật: gọi presenter cập nhật Text/Slider ở đây.
    }
}
```

### Vì sao cách này an toàn hơn?

1. `Configure()` tháo handler khỏi **publisher cũ** trước khi nhận service khác.
2. `OnEnable` chỉ đăng ký nếu source đã được cấu hình và chưa có đăng ký.
3. `OnDisable` tháo listener khi UI ẩn, component disabled hoặc GameObject bị hủy.
4. `OnDestroy` là lớp bảo vệ thêm, nhưng `Unsubscribe()` **idempotent** nên không tháo hai lần gây sai trạng thái.
5. Không dùng một lambda ẩn danh khó tháo; source được quản lý bởi **owner ngoài HUD**, HUD chỉ mượn reference.

Trong ứng dụng thật, một `HUDService` hoặc scene bootstrapper có thể gọi `listener.Configure(healthEvents)` khi tạo prefab. Khi cần hiển thị HP ngay lúc mở UI, bootstrapper còn phải gọi một phương thức đồng bộ **giá trị hiện tại** từ model; event chỉ thông báo **thay đổi**, không thay thế snapshot trạng thái ban đầu.

### `OnDisable` hay `OnDestroy`?

| Vòng đời mong muốn | Đăng ký | Hủy đăng ký |
| --- | --- | --- |
| HUD chỉ cập nhật khi hiển thị | `OnEnable` | `OnDisable` |
| Component cần nghe khi bị disable nhưng vẫn tồn tại | Khi khởi tạo có source, có chính sách rõ | `OnDestroy` hoặc owner chấm dứt subscription |
| Service dùng scoped subscription theo scene | Khi scene/feature được kích hoạt | Khi scene/feature unload, kể cả UI riêng chưa bị hủy |
| Task bất đồng bộ tải icon/menu | Khi bắt đầu yêu cầu | Khi owner đóng: cancel hoặc đánh dấu không áp kết quả; **vẫn release handle** |

Việc gỡ event không tự giải phóng asset được tải qua Addressables. Ngược lại, việc release Addressables handle không xóa delegate của service. Phải kiểm tra **cả đường tham chiếu** và **vòng đời tài nguyên**.

## 6. Kiểm thử sự kiện bằng Play Mode thay vì đợi leak xuất hiện

Sử dụng **Unity Test Framework**, test assembly dành cho **Play Mode**, có reference tới assembly runtime chứa hai lớp trên. Tạo **`HealthHudListenerPlayModeTests.cs`**:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class HealthHudListenerPlayModeTests
{
    private GameObject hudObject;
    private LevelHealthEvents source;

    [SetUp]
    public void SetUp()
    {
        source = new LevelHealthEvents();
    }

    [UnityTearDown]
    public IEnumerator TearDown()
    {
        if (hudObject != null)
            Object.Destroy(hudObject);

        hudObject = null;
        source = null;
        yield return null; // Unity xử lý Destroy trước test sau.
    }

    [UnityTest]
    public IEnumerator DestroyedHud_LeavesNoListener()
    {
        hudObject = new GameObject("HUD_UnderTest");
        var hud = hudObject.AddComponent<HealthHudListener>();
        hud.Configure(source);

        Assert.AreEqual(1, source.DebugListenerCount);
        source.Publish(75);
        Assert.AreEqual(75, hud.LastHp);
        Assert.AreEqual(1, hud.NotificationCount);

        Object.Destroy(hudObject);
        yield return null;

        Assert.AreEqual(0, source.DebugListenerCount);
        source.Publish(60); // Không gọi callback tới HUD đã hủy.
        hudObject = null;
    }

    [UnityTest]
    public IEnumerator DisableEnable_DoesNotDuplicateSubscription()
    {
        hudObject = new GameObject("HUD_Toggle");
        var hud = hudObject.AddComponent<HealthHudListener>();
        hud.Configure(source);

        hud.enabled = false;
        Assert.AreEqual(0, source.DebugListenerCount);

        hud.enabled = true;
        Assert.AreEqual(1, source.DebugListenerCount);

        hud.enabled = false;
        hud.enabled = true;
        Assert.AreEqual(1, source.DebugListenerCount);

        source.Publish(50);
        Assert.AreEqual(1, hud.NotificationCount);
        yield return null;
    }

    [UnityTest]
    public IEnumerator ChangingSource_UnsubscribesTheOldPublisher()
    {
        hudObject = new GameObject("HUD_ChangeSource");
        var hud = hudObject.AddComponent<HealthHudListener>();
        var secondSource = new LevelHealthEvents();

        hud.Configure(source);
        Assert.AreEqual(1, source.DebugListenerCount);

        hud.Configure(secondSource);
        Assert.AreEqual(0, source.DebugListenerCount);
        Assert.AreEqual(1, secondSource.DebugListenerCount);

        source.Publish(10);
        Assert.AreEqual(0, hud.NotificationCount);

        secondSource.Publish(20);
        Assert.AreEqual(1, hud.NotificationCount);
        Assert.AreEqual(20, hud.LastHp);
        yield return null;
    }

    [UnityTest]
    public IEnumerator InactiveGameObject_IsNotListening()
    {
        hudObject = new GameObject("HUD_Inactive");
        var hud = hudObject.AddComponent<HealthHudListener>();
        hud.Configure(source);

        hudObject.SetActive(false);
        Assert.AreEqual(0, source.DebugListenerCount);

        source.Publish(30);
        Assert.AreEqual(0, hud.NotificationCount);

        hudObject.SetActive(true);
        Assert.AreEqual(1, source.DebugListenerCount);
        source.Publish(40);
        Assert.AreEqual(1, hud.NotificationCount);
        yield return null;
    }
}
```

**Điểm được chứng minh:** sau khi HUD bị hủy hoặc disable, publisher còn sống **không giữ listener**; đổi publisher không để callback trên nguồn cũ; bật/tắt nhiều lần không tạo listener trùng. Trong test không giữ instance HUD qua nhiều lượt; teardown hủy mọi GameObject được tạo.

**Giới hạn:** đếm delegate là bằng chứng cho **event cụ thể**, không chứng minh không còn reference từ **static list, coroutine, tween, Addressables handle** khác. `Object.Destroy` xử lý theo vòng đời Unity, nên test đợi frame trước khi xác minh. Test không ép `GC.Collect()` hay yêu cầu RAM ngay lập tức giảm, vì đó không phải hợp đồng của event cleanup.

### Một ca regression quan trọng khi dùng static event

Nếu dự án dùng một event `static`, hãy có test tương tự: mở/đóng HUD nhiều lần rồi kiểm tra số subscription/hiệu ứng callback không tăng. **Dọn static event state giữa các test** bằng một API reset thuộc owner dành cho fixture; đừng gọi `RemoveAllListeners` hoặc gán lại event trong code production mà không xét những subscriber hợp lệ khác. Khi project tắt **Domain Reload** lúc Enter Play Mode, static fields/events có thể tiếp tục tồn tại giữa các lượt chạy Editor; dùng chiến lược khởi tạo/reset thích hợp và test riêng cấu hình đó.

## 7. Object reference, material và asset native

**Vấn đề thứ hai** sau delegate là asset được giữ từ một đối tượng còn sống. Unity phân biệt `GameObject`/`Component` trong scene với một asset dùng chung, ví dụ texture hoặc Material được nhiều prefab tham chiếu.

### `Destroy`, `DestroyImmediate` và GC

```text
Destroy(gameObject)           → Yêu cầu hủy Unity object runtime.
Remove event listener         → Gỡ đường delegate giữ managed target.
Clear managed collection      → Bỏ reference từ collection, nếu owner không cần nữa.
Addressables.Release(handle)  → Giảm quyền sở hữu tài nguyên của một load handle.
Resources.UnloadUnusedAssets  → Yêu cầu Unity dọn asset không còn được xem là sử dụng.
GC                            → Thu managed object không còn reachable, theo lịch runtime.
```

Các thao tác này **không phải từ đồng nghĩa**. `Destroy(gameObject)` không đảm bảo asset texture dùng chung được unload, và `GC.Collect()` không tự giải phóng một `RenderTexture` native vẫn còn owner. Trong runtime bình thường, ưu tiên `Destroy`, **không** dùng `DestroyImmediate` như cách dọn GameObject trong Play Mode.

### Bẫy thường gặp: `renderer.material`

`renderer.material` có thể tạo một **Material instance riêng**. Nếu script chạm thuộc tính này hoặc tự `new Material(...)` mà không xác định owner, số Material runtime có thể tăng. Ví dụ demo cần material tạm cho từng instance:

```csharp
using UnityEngine;

[RequireComponent(typeof(Renderer))]
public sealed class TemporaryMaterialOwner : MonoBehaviour
{
    [SerializeField] private Material sourceMaterial;

    private Material ownedMaterial;
    private Renderer targetRenderer;

    private void Awake()
    {
        targetRenderer = GetComponent<Renderer>();
        if (sourceMaterial == null) return;

        ownedMaterial = new Material(sourceMaterial);
        targetRenderer.sharedMaterial = ownedMaterial;
    }

    private void OnDestroy()
    {
        if (targetRenderer != null &&
            targetRenderer.sharedMaterial == ownedMaterial)
            targetRenderer.sharedMaterial = null;

        if (ownedMaterial != null)
            Destroy(ownedMaterial);
    }
}
```

Đây là ví dụ **owner của Material runtime**; nó không phải khuyến nghị tạo material riêng cho mọi renderer. Nếu chỉ cần thay màu theo object, có thể cân nhắc `MaterialPropertyBlock`, nhưng phải kiểm tra ảnh hưởng tới **SRP Batcher/Instancing** trong pipeline đang dùng. Khi nhiều đối tượng có cùng material, dùng **sharedMaterial** và không chỉnh sửa asset chia sẻ bừa bãi là phương án dễ quản lý hơn.

### Texture, Mesh, AudioClip và RenderTexture

| Tài nguyên | Nguồn có thể giữ sống | Hành động đúng theo owner |
| --- | --- | --- |
| `Texture2D` tải từ Addressables | Load handle, asset dependency, UI/Sprite đang sử dụng | Release handle khi không còn dùng; không tự Destroy asset được hệ tải quản lý. |
| `Texture2D` tạo bằng `new Texture2D` | Script/service đang sở hữu đối tượng native | `Destroy` đối tượng runtime khi không còn dùng, sau khi tháo reference người tiêu thụ. |
| `RenderTexture` tạo bằng code | Camera, UI, service hoặc static cache đang giữ | Gỡ target/consumer, `Release` nếu cần giải phóng GPU surface rồi `Destroy` nếu **instance do code tạo**. |
| `Mesh` clone runtime | MeshFilter/MeshCollider hoặc pool sở hữu | Dọn mesh clone khi owner kết thúc; đừng hủy shared mesh import do asset system quản lý. |
| `AudioClip` preload/stream | AudioSource, loader handle, cache | Ngừng playback/giải phóng handle theo chủ sở hữu; xác minh clip không còn cần cho nguồn khác. |
| `SpriteAtlas`/Material dùng chung | Nhiều prefab/Canvas/renderer tham chiếu | Không unload khi consumer vẫn dùng; theo dõi dependency và tránh cache vô hạn. |

**Không gọi `Resources.UnloadUnusedAssets()` liên tục mỗi lần đóng popup.** Nó là hoạt động bất đồng bộ có chi phí đáng kể, có thể gây hitch; chỉ cân nhắc ở điểm chuyển scene/loading screen phù hợp sau khi **thật sự thả reference**. Nếu một static field hoặc asset handle vẫn giữ object, việc ép unload không giải quyết đúng ownership.

## 8. Addressables: handle là quyền sở hữu tài nguyên, không chỉ là kết quả tải

Với Addressables, code thường nhận một **`AsyncOperationHandle<T>`**. Handle này góp phần quản lý **reference count** cho asset và những dependency mà Addressables tải thay bạn. Sau khi sử dụng xong, phải `Release` hoặc `ReleaseInstance` đúng trường hợp:

| Cách tạo | Bạn đang sở hữu gì? | Khi hết nhu cầu |
| --- | --- | --- |
| `Addressables.LoadAssetAsync<T>(key)` | **Load handle** tới asset dùng chung. | `Addressables.Release(handle)` **đúng một lần** cho lượt tải đó. |
| `Addressables.InstantiateAsync(key)` | **Handle/instance** đã được Addressables tạo và tracking. | `Addressables.ReleaseInstance(handle)` hoặc instance theo API phù hợp; không dùng lẫn hai cách cho cùng ownership. |
| `Object.Instantiate(asset)` sau khi LoadAssetAsync | Một **clone runtime**, đồng thời còn load handle tới asset gốc. | `Destroy(clone)` theo owner, rồi `Release(loadHandle)` khi không còn clone/consumer phụ thuộc. |
| Asset tham chiếu từ nhiều handle | Nhiều bên cùng giữ dependency. | Mỗi owner release handle **của mình**; asset chỉ có thể unload khi không còn đường sử dụng/giữ phù hợp. |

**Không gọi `Release` lên handle khi một object được tạo từ asset ấy vẫn cần dùng những dependency chưa có owner riêng.** Việc reference count giảm về 0 không có nghĩa tất cả bộ nhớ được hệ điều hành trả lại ngay trong cùng frame, nhưng có thể dẫn đến unload khiến renderer/AudioSource/logic còn dùng asset bị lỗi.

### C# mẫu: đóng màn khi prefab Addressables vẫn đang tải

Tạo **`AddressablePopupOwner.cs`**. Mẫu này dùng **một request tại một thời điểm**, không khởi tạo liên tục và có quy tắc **release muộn nếu UI đóng trước khi tải xong**. Cần package **Addressables** và một address key thực sự tồn tại trong catalog.

```csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressablePopupOwner : MonoBehaviour
{
    [SerializeField] private string prefabAddress;
    [SerializeField] private Transform parent;

    private AsyncOperationHandle<GameObject> handle;
    private bool ownsHandle;
    private bool closeRequested;

    // Gọi khi màn cần mở một popup.
    public void Open()
    {
        if (!isActiveAndEnabled || string.IsNullOrEmpty(prefabAddress))
            return;

        if (ownsHandle)
        {
            // Người dùng mở lại khi yêu cầu cũ chưa hoàn tất.
            closeRequested = false;
            return;
        }

        closeRequested = false;
        handle = Addressables.InstantiateAsync(prefabAddress, parent);
        ownsHandle = true;
        handle.Completed += OnCompleted;
    }

    private void OnCompleted(AsyncOperationHandle<GameObject> completed)
    {
        if (!ownsHandle)
            return;

        // Một lượt request/handle được quản lý duy nhất.
        handle.Completed -= OnCompleted;

        if (completed.Status != AsyncOperationStatus.Succeeded ||
            closeRequested || !isActiveAndEnabled)
        {
            ReleaseOwnedHandle();
            return;
        }

        // Instance vẫn cần hiển thị; handle tiếp tục được giữ.
        // Khi người dùng Close hoặc component disable sẽ release.
    }

    public void Close()
    {
        if (!ownsHandle)
            return;

        closeRequested = true;
        if (handle.IsDone)
        {
            handle.Completed -= OnCompleted;
            ReleaseOwnedHandle();
        }
        // Chưa tải xong: chờ OnCompleted đến rồi release.
    }

    private void OnDisable() => Close();
    private void OnDestroy() => Close();

    private void ReleaseOwnedHandle()
    {
        if (!ownsHandle)
            return;

        if (handle.Status == AsyncOperationStatus.Succeeded)
            Addressables.ReleaseInstance(handle);
        else
            Addressables.Release(handle);

        ownsHandle = false;
        closeRequested = false;
    }
}
```

**Cách sử dụng:** gắn script vào một owner tồn tại suốt thời gian popup được quản lý, đặt `prefabAddress` và `parent`; nút Open gọi `Open()`, nút Close gọi `Close()` hoặc disable owner. Prefab được tạo thông qua `InstantiateAsync`; không gọi thêm `Object.Destroy` cho instance rồi `ReleaseInstance` lần nữa.

**Điều cần hiểu:**

- Nếu `Close()` đến khi thao tác vẫn pending, component chỉ ghi nhận yêu cầu đóng; **callback hoàn tất sẽ release**. Không bỏ quên handle chỉ vì coroutine/UI bị disable.
- Nếu load thất bại, `Addressables.Release(handle)` vẫn phải được dùng để kết thúc ownership handle theo API phù hợp; đồng thời thông báo lỗi cho UI ở tầng điều phối thực tế.
- Ví dụ không có retry, cancellation cấp thấp, xử lý instance được reparent sang scene khác hoặc chạy đồng thời nhiều popup; khi dự án phức tạp, thay `bool` bằng **request ID/owner registry** và quản lý mỗi handle riêng.
- Với `parent` là một Transform thuộc scene đang unload, phải thiết kế owner/điểm instantiate rõ. Nếu yêu cầu hoàn thành sau khi parent bị hủy, không được giả định có thể tiếp tục sử dụng popup ấy; release kết quả và kiểm tra Console.
- Package/phiên bản Addressables có thể khác nhau ở chi tiết overload và callback. Điều không thay đổi là **mọi request thành công hoặc thất bại phải có chính sách kết thúc ownership**, và **không để callback đến muộn gắn UI vào scene đã đóng**.

**Lỗi phổ biến khi viết coroutine tải:** trong một coroutine đang `yield return handle`, nếu GameObject bị disable và Unity dừng coroutine trước bước `Release`, handle có thể vẫn được giữ. Vì vậy không đặt toàn bộ cleanup **chỉ sau lệnh yield** mà không có cơ chế xử lý đóng/hủy. Ví dụ `AddressablePopupOwner` dùng completion callback có owner cho chính lý do đó.

### `Resources` và AssetBundle thì sao?

`Resources.Load<T>` trả asset được Unity quản lý. Bạn không có Addressables handle để release; cần thả reference từ owner, quản lý instance và dùng công cụ unload phù hợp khi asset thật sự không còn cần. `Resources.UnloadAsset` có giới hạn loại asset và không phải giải pháp cho mọi prefab/GameObject; kiểm tra API/phiên bản trước khi dùng. Với **AssetBundle**, `AssetBundle.Unload(true/false)` có ngữ nghĩa khác nhau về việc hủy các object đã load; **không gọi `Unload(true)` khi gameplay còn đang dùng asset ấy**.

## 9. Tìm đường giữ tham chiếu khi chuyển scene hoặc dùng pool

Trong project Unity lớn, các owner tồn tại ở nhiều phạm vi:

```text
App lifetime
├─ AudioService / SaveService / EventBus        → sống qua nhiều scene
├─ Asset cache / Addressables handle registry  → sống đến khi có chính sách release
└─ Gameplay session
   ├─ Scene Level_01
   │  ├─ Player / AI / HUD                    → scene lifetime
   │  └─ Enemy pool                           → session hoặc scene lifetime
   └─ Scene Level_02
      └─ Scene-only UI / enemies
```

### Những đường reference cần soi

1. **`DontDestroyOnLoad` singleton:** field đang giữ `GameObject`/component của scene cũ; `OnSceneLoaded` hoặc C# event đã đăng ký hai lần.
2. **Static collections:** `Dictionary<int, Enemy>`, `List<InventoryHud>` vẫn giữ entry của những object đã bị hủy; `obj == null` không chứng minh entry được xóa khỏi collection.
3. **Object pool:** GameObject inactive được giữ **có chủ đích**; số lượng pool tăng mãi không giới hạn hoặc không dọn khi session kết thúc là vấn đề khác với một pool ổn định.
4. **ScriptableObject service/event channel:** asset dùng chung nằm ngoài lifetime của một scene, nên callback từ scene phải được tháo độc lập.
5. **Thao tác async:** callback tải asset đến sau khi scene chuyển; cần token/cancellation và release kết quả không còn dùng.
6. **AudioSource, UI Image hoặc material clone:** object có thể còn tham chiếu texture/clip/render target; tháo field/renderer reference trước khi release tài nguyên do owner quản lý.

**Hai loại “vật còn sống” dễ nhầm:** GameObject inactive trong pool có thể vẫn tồn tại hợp lệ, và một C# wrapper của Unity object đã Destroy có thể vẫn nằm trong managed collection. Cách xử lý lần lượt là **giới hạn tuổi thọ/capacity pool** và **xóa reference còn thừa**, chứ không tự gọi `Destroy` thêm lần nữa.

### Kiểm tra bằng một vòng chuyển màn

| Thời điểm | Trạng thái scene | Kỳ vọng về owner |
| --- | --- | --- |
| A – Menu ổn định | Không còn level đang chơi | Không có HUD/enemy scene cũ bị service giữ ngoài ý muốn. |
| B – Vào Level | Player, HUD, enemy, texture được load | Các owner/handle đang dùng phải còn sống hợp lệ. |
| C – Quay Menu | Level đã unload; request async đã được xử lý | Scene listeners được tháo, instance không cần đã release/destroy. |
| D – Menu sau 5–10 vòng | Giống A về chức năng | Các object đáng lẽ chỉ sống trong level không tăng tuyến tính qua mỗi vòng. |

Không kết luận rằng mọi asset native phải biến mất ngay khi về Menu: shader cache, asset dùng chung, pool persistent và allocator reserve có thể tồn tại **đúng chủ đích**. Với một loại object vẫn tăng đều, phải xem **root/owner thực tế** và làm rõ chính sách cache của dự án.

## 10. Quy trình chẩn đoán: từ triệu chứng tới đúng reference cần gỡ

Không bắt đầu bằng câu hỏi “gọi hàm unload nào?”, mà bắt đầu bằng **vật đang được giữ, ai giữ nó và đáng lẽ owner phải kết thúc khi nào**.

```mermaid
flowchart TD
    A[Memory tăng sau chu kỳ đóng/mở] --> B{Loại object tăng?}
    B -->|Managed HUD / model| C[Theo delegate, static field, collection, async callback]
    B -->|Unity Object / native| D[Theo GameObject, asset, material, RT owner]
    B -->|Addressables dependency| E[Theo load/instantiate handle và ref count]
    C --> F[Xác định root đang giữ]
    D --> F
    E --> F
    F --> G[Đổi một cleanup theo owner]
    G --> H[Chạy test hành vi và chụp lại cùng chu kỳ]
    H --> I{Object count ổn định và gameplay đúng?}
    I -->|Không| B
    I -->|Có| J[Ghi kết quả, giữ thay đổi]
```

### Cách làm từng bước

1. **Đo hiện tượng:** ví dụ sau 10 vòng Menu → Shop → Menu, số `HealthHudListener` tăng, hay số `Texture2D` runtime tăng? Dùng đúng định danh class/asset trong Memory Profiler.
2. **Giữ một baseline:** chụp snapshot ở Menu sau warm-up. Cùng trạng thái UI, quality, texture streaming, scene và build cho mọi lượt so.
3. **Đi theo đường tham chiếu:** từ object còn sống tìm publisher static, field của `DontDestroyOnLoad` service, collection, closure hoặc Addressables handle. Ghi **tên owner** và vòng đời mà owner đáng lẽ kết thúc.
4. **Đổi đúng một nguyên nhân:** ví dụ thêm `OnDisable -= Handler`, clear cache khi unload hoặc release đúng handle; không đồng thời sửa cả năm hệ rồi mất dấu nguyên nhân.
5. **Test tính đúng:** UI mở lại vẫn nhận một event, texture vẫn còn khi sprite đang hiển thị, audio không bị unload giữa playback, scene mới không dùng prefab đã hủy.
6. **Re-capture:** lặp lại 5–10 vòng với cùng dữ kiện, so số instance/đường reference và memory trend; nếu RAM reserved vẫn lớn nhưng object graph đã ổn định, tiếp tục đánh giá allocator thay vì tuyên bố cleanup thất bại.
7. **Kiểm chứng trên build thiết bị đích:** GC, asset compression, driver graphics memory và Editor tooling có thể khiến kết quả khác nhau.

### Một quy tắc ownership hữu ích

| Owner | Tài nguyên được sở hữu | Điểm kết thúc |
| --- | --- | --- |
| **Scene HUD** | Event subscription, runtime view models, UI instances | `OnDisable`/unload scene hoặc đóng HUD. |
| **Gameplay session** | Enemy pool, level cache, spawned prefabs | Kết thúc session; có thể giữ qua additive scene nếu thiết kế nói rõ. |
| **App-level service** | Settings, audio persistent, shared asset cache | Kết thúc ứng dụng hoặc chính sách eviction riêng, có giới hạn. |
| **Một load request** | Addressables operation handle | Khi consumer không còn dùng hoặc request thất bại/hủy, release đúng API. |
| **Một runtime graphics resource** | Material clone, Texture2D mới, RenderTexture | Khi owner hết nhu cầu, tháo consumer rồi dọn native resource. |

Nếu ownership mập mờ, một giải pháp tạm là **log vòng đời chỉ trong build diagnostic** (ID request, scene, handle, OnEnable/OnDisable và release) để ghép với snapshot. Không để debug log/string formatting chạy mỗi frame trong bản phát hành vì có thể tạo thêm CPU/GC Alloc và che vấn đề đang đo.

## 11. Bài thực hành: UI cũ và icon vẫn bị giữ sau khi đóng Shop

**Tình huống:** một game Unity có `MenuScene` và `ShopScene`. `HealthService` sống qua scene; Shop tạo `HealthHudListener` để hiện HP và một popup prefab Addressables chứa icon vật phẩm. Người chơi vào/ra Shop nhiều lần. Sau khi quay lại Menu, số managed HUD hoặc asset có thể còn tăng nếu cleanup sai.

### Dữ kiện bài tập

| Hạng mục | Giá trị / giả định |
| --- | --- |
| Chu trình | **Menu → Shop → Menu**, lặp **5 vòng**, sau đó có thể mở rộng thành 10. |
| Health publisher | Một instance `LevelHealthEvents` sống qua các vòng. |
| HUD trong Shop | Mỗi lượt vào Shop có **1** `HealthHudListener`, hủy khi rời Shop. |
| Thao tác trong Shop | Publisher gọi `Publish(75)` **một lần** sau khi HUD đã đăng ký. |
| Popup | Một prefab Addressables, mở/đóng **một lần** trong mỗi vòng. |
| Bản dựng | Chụp Memory Profiler trên cùng player/build và cùng vị trí Menu. |
| Chu kỳ đo | Snapshot **A** ở Menu trước vòng 1; **B** sau vòng 1; **C** sau vòng 5. |

**Dữ kiện phụ để tính bộ nhớ, độc lập với snapshot thực:** nếu một texture icon runtime là **512×512 RGBA32 không nén, không mipmap**, dung lượng dữ liệu pixel một lớp là:

\[
512\times512\times4=1\,048\,576\text{ byte}=1\text{ MiB}.
\]

Nếu mỗi vòng vô tình tạo và giữ **một texture độc lập cùng kích thước**, sau 5 vòng có thể tồn tại **5 MiB dữ liệu pixel nguồn** chỉ từ năm bản ấy. Đây **không phải số RAM hay VRAM thực đo**: mipmaps, nén, duplicate CPU/GPU copies, alignment, allocator và driver làm số thực tế khác. Nếu cả năm popup tham chiếu **cùng một asset chia sẻ**, không được nhân 1 MiB lên năm rồi gọi là năm texture.

### Phần A — Tái hiện lỗi event

1. Tạo `LevelHealthEvents` persistent ở bootstrap. Trong mỗi lượt vào Shop, tạo GameObject HUD và gắn `HealthHudListener`; gọi `Configure(events)`.
2. Trước khi phát HP, ghi `DebugListenerCount`: với **chỉ một HUD** thuộc service và không có subscriber hợp lệ nào khác, kỳ vọng **1**.
3. Gọi `Publish(75)` một lần. HUD hiện hành phải có `NotificationCount = 1`, `LastHp = 75`.
4. Rời Shop: disable hoặc `Destroy` HUD rồi chờ Unity xử lý hủy. Tại Menu, kỳ vọng `DebugListenerCount = 0`.
5. Thực hiện 5 vòng; nếu một phiên bản cố tình lỗi vẫn giữ delegate, số listener có thể tăng 1, 2, 3, 4, 5 sau mỗi vòng. **Không đưa bản cố tình lỗi vào sản phẩm**; dùng nó như đối chứng trong một project/test fixture riêng.
6. Chạy bốn Play Mode tests ở mục 6. Chúng phải pass ngay cả khi lặp bật/tắt component và đổi nguồn sự kiện.

### Phần B — Kiểm tra asset và callback đến muộn

1. Tạo một prefab đơn giản được đánh dấu Addressable (icon + UI Image), gắn `AddressablePopupOwner` lên owner của Shop với address key phù hợp.
2. Mở popup rồi **đóng trước khi tải hoàn tất** ở một ca kiểm thử có thể kiểm soát độ trễ; khi callback tới, yêu cầu phải được release, không gắn popup đã cũ vào scene.
3. Trong ca khác, mở popup, sử dụng bình thường rồi Close. Kiểm tra không còn instance do lượt tải ấy sở hữu; các handle khác đang dùng chung dependency vẫn hợp lệ.
4. Thử đi Menu rồi mở Shop lại; kiểm tra prefab vẫn load được. Nếu asset biến mất vì release quá sớm, ghi đó là **regression về chức năng**, không phải tối ưu thành công.
5. Nếu dự án có `Resources.Load` hoặc runtime `new Material`, lập bảng owner tương tự; không lấy số Addressables handle làm bằng chứng cho loại tài nguyên khác.

### Phần C — Chụp và so sánh memory

1. Chụp snapshot A tại Menu khi không có Shop HUD. Ghi class count `HealthHudListener`, số popup instance và số texture/material có nguồn gốc từ Shop; phân biệt asset dùng chung còn được cache có chủ đích.
2. Sau một vòng, đợi unload/release hoàn tất theo API rồi chụp B cũng tại Menu. Sau bốn vòng tiếp theo, chụp C ở cùng trạng thái.
3. Dùng Compare Snapshots và References: nếu có HUD cũ ở C, tìm xem root là event publisher, static cache, coroutine hay field nào.
4. Nếu thấy native texture còn sống, xem **Asset owner và handle**; đừng suy từ delegate mà bỏ qua các tham chiếu của sprite, atlas, cache hoặc prefab.
5. Sửa một vấn đề, chạy lại toàn bộ kịch bản và Play Mode tests. Ghi sự khác biệt về object count, memory và gameplay trước khi chấp nhận thay đổi.

### Tự đối chiếu

| Điều kiện độc lập | Kết quả mong đợi |
| --- | --- |
| Một HUD active được `Configure` với đúng service | **1** listener trên `LevelHealthEvents`. |
| HUD đã disable/Destroy, sau khi callback cleanup hoàn tất | **0** listener do HUD ấy để lại. |
| Bật/tắt cùng HUD ba lần, cuối cùng active | Vẫn chỉ **1** subscription, không tích lũy thêm. |
| Mỗi lần `Publish(75)` tới một HUD đang active | `NotificationCount` tăng **1**, `LastHp = 75`. |
| Đổi source A→B | Source A có **0** listener của HUD; source B có **1**. |
| Kết thúc cả 5 vòng Shop với cleanup đúng | Không có **5 HUD cũ** bị service giữ ngoài ý muốn. |
| Popup Addressables đóng trước khi load xong | Handle được release sau completion, không giữ popup sai scene. |
| 512×512 RGBA32 không mipmap | **1 MiB** dữ liệu pixel không nén của một lớp. |
| 5 texture clone độc lập tương tự bị giữ | **5 MiB** dữ liệu pixel theo giả định; không phải VRAM thực đo. |
| Chỉ có 1 texture asset dùng chung dù 5 consumer | Không nhân số bản texture theo số consumer. |

**Không cộng dồn các ca độc lập:** ví dụ năm clone texture chỉ đúng nếu có **năm object texture độc lập** đang tồn tại. Test event không tự sinh năm texture. Snapshot tăng/giảm thật phải do người học đo, không điền số MB giả định vào cột kết quả.

## 12. Lỗi thường gặp khi truy tham chiếu và giải phóng bộ nhớ

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh và khắc phục |
| --- | --- | --- |
| HUD bị Destroy nhưng callback vẫn chạy | Static/singleton event còn delegate tới listener. | Xem publisher và `GetInvocationList` trong test; `-=` cùng handler ở điểm kết thúc ownership. |
| UI gọi callback hai lần sau khi mở lại | Mỗi `OnEnable` thêm listener, `OnDisable` không tháo hoặc tháo lambda khác. | Dùng method có tên, cờ subscription idempotent và Play Mode regression. |
| `MissingReferenceException` sau chuyển scene | Callback cũ truy cập Unity object đã bị native Destroy. | Theo đường static event/async callback, chặn apply kết quả khi UI đóng. |
| Object trông như `null` nhưng danh sách vẫn dài | Unity fake-null wrapper còn trong `List`/`Dictionary`. | Xóa entry khỏi collection theo lifecycle và kiểm tra count. |
| Texture vẫn tồn tại sau khi `Destroy(GameObject)` | Asset dùng chung, cache, loader handle hoặc consumer khác. | So References, Addressables handle, Sprite/Material owner. |
| Memory tăng mỗi khi tạo hiệu ứng màu riêng | `renderer.material` sinh clone, `new Material` không cleanup. | Đếm runtime Materials, chuyển sang shared/owner có `Destroy`. |
| Popup bị đóng nhưng prefab xuất hiện sau vài frame | Request Addressables hoàn thành muộn, không có cancellation/owner check. | Cờ close/request ID, release instance khi hoàn tất nếu không còn cần. |
| `Release(handle)` rồi icon mất trên popup còn mở | Release quá sớm trong khi consumer đang dùng dependency. | Giữ handle tới khi popup/consumer thực sự đóng; phân quyền handle. |
| Đã gọi `Resources.UnloadUnusedAssets` nhưng RAM không giảm rõ | Còn reference khác hoặc allocator giữ vùng dự trữ; cache bình thường. | Xem native object counts, references, so qua nhiều chu kỳ. |
| Object pool không giảm xuống 0 ở Menu | Pool app-level tồn tại theo thiết kế hoặc chưa có giới hạn. | Xác minh ownership, capacity và chính sách clear khi kết thúc session. |
| `GC.Collect()` gây giật nhưng leak vẫn tăng | Object vẫn reachable hoặc vấn đề thuộc native/asset ref count. | Sửa owner reference, không ép GC trong hot path. |
| Editor ổn, Android/iOS hết RAM | Texture import/graphics copies/driver/asset load trên target khác Editor. | Chụp Memory Profiler bản build, theo dõi native/GPU, thử thiết bị RAM thấp. |
| Teardown Play Mode test vẫn giữ object | Static event, singleton hoặc callback async không dọn. | Tạo fixture có owner rõ và kiểm tra subscription sau teardown. |
| `Destroy` xong chụp snapshot ngay, còn object | Native Destroy hoặc operation release chưa hoàn tất theo engine/frame. | Chờ bước hủy hoặc async operation xong, chụp cùng trạng thái ổn định; không chờ thời gian cố định tùy tiện. |

### Checklist trước khi chấp nhận bản sửa

- Có xác định **đối tượng tăng**, **owner giữ** và **lý do owner sống lâu hơn consumer** bằng snapshot/reference path không?
- Test mở/đóng lại có pass, callback có đúng số lần và asset đang hiển thị vẫn dùng được không?
- Mọi `LoadAssetAsync`/`InstantiateAsync` có **điểm release** cho cả thành công, lỗi và đóng màn trước completion không?
- Material/Texture/RenderTexture tạo ở runtime có chủ sở hữu và cleanup phù hợp không?
- Các singleton, event channel, pool và cache persistent có **giới hạn và thời điểm kết thúc** rõ ràng không?
- Đã đo lại trên cùng điều kiện, phân biệt **managed**, **native**, **GPU**, **asset ref count**, cùng RAM reserved chưa?
- Đã thử bản build và thiết bị mục tiêu, đặc biệt khi tải/unload nhiều scene trong một phiên chơi dài chưa?

## 13. Câu hỏi tự kiểm tra

1. Vì sao `GameObject == null` sau `Destroy` chưa chứng minh wrapper C# đã được GC giải phóng?
2. Khi `Memory Profiler` báo managed heap reserved không giảm, cần xem thêm điều gì trước khi kết luận leak?
3. Cách nào một static event có thể giữ HUD của scene đã unload?
4. Tại sao `+= hp => Update(hp)` và `-= hp => Update(hp)` ở hai nơi khác nhau không phải cách tháo subscription đáng tin cậy?
5. Với HUD chỉ cần nhận event khi hiển thị, nên đăng ký và hủy đăng ký ở callback nào?
6. `UnityEvent.RemoveAllListeners` có phải thao tác xóa tất cả listener persistent từ Inspector không?
7. Vì sao `Addressables.Release(handle)` không có nghĩa một asset native sẽ biến mất ngay khỏi snapshot?
8. Nếu popup đóng khi `InstantiateAsync` chưa xong, owner cần làm gì sau khi request hoàn tất?
9. Khác biệt giữa `Object.Destroy(clone)` và `Addressables.Release(loadHandle)` khi dùng clone từ asset đã load?
10. Khi tạo `new Material(source)` cho mỗi prefab runtime, ai phải dọn material?
11. Vì sao pool với 100 GameObject inactive không mặc nhiên là leak?
12. Một texture 512×512 RGBA32 không mipmap chiếm bao nhiêu byte pixel thô? Có thể lấy số ấy làm tổng GPU memory không?
13. Vì sao sau khi sửa event phải **re-capture snapshot** thay vì chỉ thấy một Play Mode test xanh?

**Gợi ý đáp án:** (1) Unity fake-null khác GC của wrapper. (2) Object counts, growth qua nhiều chu kỳ, reference paths và allocator/cache. (3) Publisher static giữ delegate, delegate giữ target. (4) Hai lambda khác delegate đã đăng ký. (5) `OnEnable`/`OnDisable`. (6) Không; chủ yếu gỡ runtime listeners, persistent listener do serialization quản lý. (7) Dependency/consumer khác, unload bất đồng bộ và allocator caching. (8) Đánh dấu yêu cầu đóng, release đúng handle/instance khi callback tới. (9) Một cái dọn clone runtime; một cái kết thúc quyền sở hữu asset tải. (10) Owner tạo instance phải quản lý `Destroy`. (11) Pool có thể là bộ nhớ dự trữ hợp lệ, cần chính sách giới hạn. (12) **1.048.576 byte = 1 MiB**, chưa tính copies, mipmaps, compression và driver. (13) Test chỉ chứng minh đường event; có thể còn cache/asset/native references khác.

## Kết luận

Tìm rò rỉ bộ nhớ trong Unity là bài toán **truy vết quyền sở hữu và đường tham chiếu**, không chỉ gọi `Destroy`, `Release` hoặc `GC.Collect` rồi nhìn tổng RAM. Một event trên singleton có thể giữ managed HUD của scene cũ; một Addressables handle có thể tiếp tục giữ asset/dependency; một Material clone hoặc RenderTexture runtime lại cần cleanup native theo chủ sở hữu khác. Quy trình đáng tin bắt đầu từ **snapshot baseline**, tái hiện qua nhiều chu kỳ, so object count và **References/Paths to Root**, sau đó gỡ đúng reference hoặc release đúng tài nguyên, kiểm thử hành vi và chụp lại trên cùng điều kiện. Khi phân biệt managed, native, GPU, cache chủ đích và asset lifetime, nhóm phát triển có thể giảm tăng trưởng bộ nhớ mà không làm hỏng gameplay hoặc unload nhầm tài nguyên còn đang sử dụng.





