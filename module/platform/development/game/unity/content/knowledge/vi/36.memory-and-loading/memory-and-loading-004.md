# Theo dõi garbage collection và các đợt cấp phát gây giật

## Mục tiêu học tập

Một game Unity có thể chạy ổn định 60 FPS, nhưng cứ vài giây lại khựng một lần khi nhiều viên đạn trúng mục tiêu, inventory mở, hoặc scene mới bắt đầu. Trong Unity Profiler, bạn thấy nhiều mẫu `GC.Alloc` trước đó và một khoảng `GC.Collect` gần lúc frame bị kéo dài. Điều này gợi ý **managed allocations** và **garbage collection (GC)** có liên quan, nhưng **không đủ để kết luận tất cả thời gian giật đều do GC**: Instantiate, Addressables loading, tải texture, rebuild UI, CPU/GPU synchronization và I/O cũng có thể gây spike.

Bài thuộc chương **Bộ nhớ và tải** của module **GAME_UNITY**: làm game bằng Unity với scene, GameObject/prefab, C#/MonoBehaviour, physics, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Sau bài này, bạn có thể:

1. Phân biệt **managed allocation, managed heap used/reserved, GC collection và native/GPU memory**.
2. Giải thích vì sao **GC.Alloc không nhất thiết gây giật ngay cùng frame**, nhưng cấp phát lặp lại làm tăng áp lực thu gom.
3. Dùng **Unity Profiler CPU Timeline/Hierarchy, Memory module, Call Stacks và Memory Profiler** để tìm nguồn cấp phát.
4. So sánh **incremental GC**, non-incremental GC và manual collection, biết rủi ro của việc tắt hoặc ép GC.
5. Dùng **ProfilerRecorder** ghi cửa sổ cấp phát từng frame, không log liên tục làm sai phép đo.
6. Giảm allocation bursts bằng **pooling, reuse buffers, event-driven UI và quản lý tải asset theo giai đoạn**.
7. Lập benchmark có **baseline, p50/p95/p99, frame budget, thời điểm sự kiện** trên Editor và Player Build.
8. Kiểm thử trường hợp combat dày, chuyển scene, đổi UI, gameplay dài và bộ nhớ thấp mà không đánh đổi tính đúng.

> **Nguyên tắc:** mục tiêu không phải làm con số `GC.Alloc` bằng 0 ở mọi hoạt động, mà là **kiểm soát cấp phát trên đường gameplay nhạy độ trễ, có ngân sách cho hoạt động hiếm và xác minh độ mượt bằng dữ liệu trên thiết bị đích**.

---

## 1. Ba tín hiệu khác nhau: cấp phát, bộ nhớ đang giữ và thu gom

~~~mermaid
flowchart LR
    A["Gameplay / UI / Load events"] --> B["new string, array, closure,<br/>object, serializer buffers"]
    B --> C["Managed heap grows / reuses capacity"]
    C --> D["Objects become unreachable"]
    D --> E["Garbage collector processes objects"]
    E --> F["Reusable heap space"]
    B --> G["Profiler: GC.Alloc / GC Allocated In Frame"]
    C --> H["Profiler: GC Used / GC Reserved Memory"]
    E --> I["Profiler: GC.Collect / incremental slices"]
~~~

| Tên quan sát | Biểu diễn điều gì? | Không có nghĩa là |
| --- | --- | --- |
| **`GC.Alloc`** | Managed allocation tại điểm gọi, có thể thấy ở CPU Timeline/Hierarchy. | “GC vừa chạy” hoặc “cấp phát này tạo hitch ngay”. |
| **`GC Allocated In Frame`** | Số byte managed được cấp phát trong một frame; có thể bao gồm nhiều threads. | Mức tăng chính xác của heap retained sau frame đó. |
| **`GC Used Memory`** | Dung lượng managed heap đang được dùng theo bộ đếm Unity. | Tổng RAM thực mà hệ điều hành gán cho cả app. |
| **`GC Reserved Memory`** | Bộ nhớ reserved cho managed heap/GC. | Toàn bộ phần reserved đều chứa object đang sống. |
| **`GC.Collect`** | Hoạt động thu gom managed objects, có thể chia thành slices ở incremental mode. | Bằng chứng mọi giật hình đều do GC. |
| **Total/Native/GPU memory** | Bộ nhớ engine, textures, meshes, driver, plugin, render targets... | Không nhất thiết bị giải phóng bởi `System.GC.Collect()`. |

Một object C# không còn được tham chiếu có thể **đủ điều kiện để GC thu hồi**, nhưng không có nghĩa bộ nhớ reserved lập tức trả về OS. Unity có thể **tái sử dụng không gian heap** cho các lần cấp phát sau; đường `GC Reserved Memory` không hạ ngay sau một lần collection là điều có thể bình thường.

**Không cộng `GC.Alloc` từng frame rồi coi đó là mức RAM app đang giữ:** một phần lớn object tạm có thể đã không còn được tham chiếu; GC thu hồi vùng trong heap để tái dùng.

Tài liệu: [Tracking garbage collection allocations — Unity 6](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/performance-memory/managed-memory/track-garbage-collection), [Memory Profiler module reference](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/memory/memory).

## 2. Cấp phát tạo giật bằng cơ chế nào?

### 2.1. Một timeline tình huống

~~~text
Frame 100...140:    UI thay text mỗi frame -> GC.Alloc nhỏ, lặp lại
Frame 141:         80 hiệu ứng được Instantiate -> burst CPU + allocations
Frame 142...145:    Game tiếp tục, nhiều buffer/chuỗi trở thành garbage
Frame 146...149:    GC chạy/slice, có thể tăng CPU frame time
Frame 150:         Frame trở lại bình thường
~~~

Đây là **ví dụ cơ chế**, không khẳng định GC luôn chạy sau đúng 5 frame. Thời điểm collection phụ thuộc kích thước heap, lượng object còn sống, phân bổ bộ nhớ, GC mode, platform và các lệnh thu gom chủ động. Cấp phát burst còn có thể gây **hitch ngay khi tạo object và khi engine khởi tạo prefab**, trước cả khi GC chạy.

### 2.2. Ví dụ tính lượng allocation

Giả sử một HUD tạo **512 byte managed mỗi frame** ở **60 FPS** trong **5 phút**:

\[
512 \times 60 = 30\,720\ \mathrm{B/s}
= 30\ \mathrm{KiB/s}.
\]

Trong 5 phút:

\[
30\,720 \times 300 = 9\,216\,000\ \mathrm{B}
\approx 8{,}79\ \mathrm{MiB}.
\]

Nếu trong một đợt combat có thêm **300 object tạm**, trung bình **1,5 KiB cấp phát managed/object**, chỉ tính nhóm object ấy đã tạo:

\[
300 \times 1{,}5 = 450\ \mathrm{KiB}
\]

trong thời gian rất ngắn.

**Lưu ý:** đây là **lượng byte được cấp phát tích lũy**, không phải 8,79 MiB “rò rỉ” hay 450 KiB “GC đã thu”. Cùng một số byte có thể gây những đường CPU khác nhau tùy phân bố kích thước object, vòng đời và tần suất thu gom.

### 2.3. Frame budget và spike

| Mục tiêu | Ngân sách lý thuyết | Ví dụ một frame | Kết quả |
| --- | ---: | ---: | --- |
| **60 FPS** | \(\approx16{,}67\) ms | CPU/GPU frame 11 ms | Có headroom trên lý thuyết, cần kiểm cap/VSync. |
| **60 FPS** | \(\approx16{,}67\) ms | Một frame 34 ms | Có hitch thấy được dù FPS trung bình còn cao. |
| **30 FPS** | \(\approx33{,}33\) ms | Frame 34 ms | Vượt budget 30 FPS một chút. |

**Đo frame time, không chỉ FPS trung bình.** Một spike 60 ms mỗi 10 giây có thể bị che bởi chỉ số FPS trung bình 59,7. Đồng thời, CPU có thể đang đợi GPU hoặc VSync, nên phải xác minh **thread và marker tạo spike**.

## 3. Incremental GC khác gì non-incremental GC?

Unity 6 thường dùng **incremental garbage collection** mặc định cho scripting backend **Mono/IL2CPP** có hỗ trợ. Incremental GC chia công việc mark/collection thành nhiều phần nhỏ để giảm pause dài trong một frame.

| Chế độ | Cách chạy | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **Incremental GC** | Chia việc thu gom thành nhiều slices ở nhiều frame. | Thường giảm spike dài do một lượt collect lớn. | Write barriers/reference updates tạo overhead; GC vẫn cần tổng CPU. |
| **Non-incremental GC** | Thu gom kiểu stop-the-world khi collection xảy ra. | Không có một số overhead incremental giữa các lượt GC. | Có thể pause dài hơn tại frame collect. |
| **Manual/disabled GC** | App tự quyết định khi nào bật/chạy collection. | Có thể tránh GC ở một đoạn rất nhạy độ trễ khi workload đã được kiểm soát. | Heap tiếp tục tăng nếu cấp phát; dễ OOM và tạo pause lớn về sau. |

Trong **Project Settings > Player > Other Settings/Configuration**, tùy phiên bản bạn có thể thấy **Use Incremental GC**. **Không tắt incremental để chữa lag theo cảm tính**: một số game ít cấp phát có thể hưởng lợi khi tắt, nhưng nhiều game chịu spike lớn hơn. Hãy A/B trên **cùng Player Build/backend**.

**Quan trọng về phiên bản:** tên/tính khả dụng của GC mode phụ thuộc Unity version và scripting backend (chẳng hạn CoreCLR ở các bản Unity mới có thể có đặc điểm GC khác). Không dựa vào một screenshot từ project khác; kiểm chính xác Editor, backend và player settings của build cần đo.

### Có nên gọi System.GC.Collect()?

~~~csharp
// KHÔNG đặt lệnh này trong Update/FixedUpdate.
System.GC.Collect();
~~~

`GC.Collect()` yêu cầu một lượt thu gom, có thể **chặn gameplay** và gây spike rõ hơn việc để GC tự lên lịch. Nó **không giải phóng thay cho** Addressables handles, Texture2D, RenderTexture hay native memory mà vẫn còn owner. Chỉ cân nhắc collection có chủ đích tại điểm **không nhạy độ trễ** (ví dụ loading screen), khi đã đo, đã giải phóng references, và hiểu chính xác chế độ GC/platform. Đừng gọi “Collect nhiều lần để trả RAM về hệ điều hành” là best practice.

Tương tự, `UnityEngine.Scripting.GarbageCollector.GCMode` có thể tạm thay đổi chế độ trên một số backend; không vô hiệu GC trong toàn buổi chơi nếu chưa kiểm soát mọi allocation và có quy trình khôi phục. Hệ thống không tự hết dùng RAM chỉ vì GC bị tắt.

Nguồn: [Garbage collection modes](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/performance-memory/managed-memory/incremental-garbage-collection), [Configuring garbage collection](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/performance-memory/managed-memory/disabling-garbage-collection), [Unity – Understanding Memory Management](https://learn.unity.com/article/understanding-memory-management-in-unity).

## 4. Quy trình tìm GC spike bằng Unity Profiler

### Bước 1 — Tái hiện trên Player, không chỉ Editor

1. Ghi **scene, số Enemy, action, thời điểm, số lần tái hiện, thiết bị, Unity version/backend**.
2. Trong **File > Build Profiles**, tạo **Development Build** đúng platform; bật Profiler/Autoconnect nếu cần, **không bật Deep Profiling ban đầu**.
3. Mở **Window > Analysis > Profiler**, kết nối tới **Player** chạy trên thiết bị.
4. Bật **CPU Usage** và **Memory**; chỉ bật module khác khi có giả thuyết liên quan.
5. Cho game warm up, tái hiện combat wave/menu/load với đầu vào có thể lặp, capture một khoảng gồm **trước – trong – sau** spike.
6. Lưu capture có version/build flags để đối chiếu sau khi sửa.

**Vì sao ưu tiên Player?** Editor có `EditorLoop`, Inspector, domain reload, asset preview, những cấp phát chỉ xuất hiện trong Editor. Ví dụ API có thể tạo GC.Alloc trong Editor nhưng không tạo trong Player. **Chỉ dùng Editor làm công cụ tìm nhanh**, xác nhận bằng Player Build trước khi kết luận tối ưu.

### Bước 2 — Xem CPU Timeline

- Trong **CPU Usage > Timeline**, chọn frame chậm, mở **Main Thread**, Render Thread và worker threads.
- Tìm **`GC.Collect`** (hoặc marker GC tương đương), xem nó chiếm bao nhiêu **thời gian** và nằm ở thread nào.
- Tìm các cụm **`GC.Alloc`** quanh sự kiện, kể cả các frame **trước khi** GC collect.
- Kiểm thời gian **`Instantiate`, `Canvas.BuildBatch`, `Resources/Addressables loading`, `Physics`, `JobHandle.Complete` và wait markers** nếu có.
- Không cộng thời gian Total của marker cha với Total của marker con vì sẽ đếm trùng.

Nếu một frame 40 ms có **GC.Collect 2 ms** và **Instantiate 18 ms**, chỉ giảm GC chưa chắc xóa hitch. Ngược lại, nếu GC chiếm phần lớn frame chậm, giảm lượng garbage/điều chỉnh thời điểm collection có thể mang lại lợi ích lớn.

### Bước 3 — Xem CPU Hierarchy và GC Alloc

- Sort theo **GC Alloc (B)** để tìm method/marker tạo allocation ở frame nghi vấn.
- Xem **Total vs Self** của CPU time, **Call Count**, các samples và code path.
- Bật **Call Stacks** cho `GC.Alloc` nếu bản Unity/Profiler hỗ trợ, capture một đoạn ngắn; tìm line hoặc method tạo string, array, boxing, closure, serializer buffers.
- Không cần bật **Deep Profile toàn bộ project** ngay: chi phí instrument mọi method C# có thể làm frame time và GC behavior khác hẳn.
- Kiểm trên **nhiều frame**, tránh sửa một event hiếm không liên quan đến spike chính.

### Bước 4 — Đối chiếu Memory module

Memory module có thể hiển thị **GC Allocated In Frame**, **GC Used Memory**, **GC Reserved Memory** và tổng các nhóm memory. Bộ đếm `GC Allocated In Frame` có thể cao hơn GC.Alloc column trong CPU Hierarchy của **một thread**, vì thống kê toàn frame có thêm các thread và Editor-only samples.

**Ba kết luận đúng:**

1. `GC Allocated In Frame` tăng tại lúc menu mở → có một lượng managed allocation mới, chưa đủ kết luận memory leak.
2. `GC Reserved Memory` không giảm sau collect → heap có thể giữ capacity để tái dùng, chưa đủ kết luận leak.
3. `GC Used Memory` tăng qua 10 lần load/unload scene **mà không ổn định lại** → đáng kiểm Memory Profiler snapshots và references đang giữ objects.

Nếu muốn xem **vì sao object còn sống**, dùng **Memory Profiler package** để so snapshots và reference paths; không cố dùng GC.Alloc marker làm công cụ tìm native Texture/AssetBundle ownership.

Nguồn: [Memory Profiler module](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/memory/memory), [Memory analysis tools](https://unity.com/how-to/analyze-memory-usage-memory-profiling-tools).

## 5. Những nguồn cấp phát phổ biến trong game Unity

| Mã hoặc hành vi | Vì sao có thể cấp phát | Thay đổi đáng thử |
| --- | --- | --- |
| `hud.text = $"HP: {hp}"` mỗi `Update` | Chuỗi mới/format lặp dù HP không đổi. | Cập nhật theo event; dùng TMP.SetText overload phù hợp. |
| `new List<T>()` mỗi truy vấn | List object và backing array mới khi thêm. | Cache/reuse List, `Clear` và dự phòng `Capacity`. |
| `ToArray()`, `Where(...).ToList()` mỗi frame | Collection/iterator/mảng mới. | Duyệt trên nguồn, dùng buffer tái sử dụng, đo LINQ cụ thể. |
| `Physics.OverlapSphereAll` gọi liên tục | Trả mảng mới với các collider được tìm. | `Physics.OverlapSphereNonAlloc` với mảng kết quả tái sử dụng; kiểm trường hợp kết quả đầy buffer. |
| `GetComponents<T>()` hoặc `GetComponentsInChildren<T>()` trả mảng | Có thể tạo array kết quả. | Cache references hoặc overload ghi vào List khi API hỗ trợ. |
| `Instantiate/Destroy` 80 projectile VFX cùng lúc | GameObject/component lifecycle, managed + native work. | Pool/prewarm vừa đủ, trả về pool khi hiệu ứng hết. |
| Lambda capture biến trong callback lặp | Tạo closure/delegate object tùy trường hợp. | Đăng ký method một lần, giữ state trong field, unbind đúng vòng đời. |
| Boxing value type qua `object`/non-generic collection | Tạo object bọc int/struct trên managed heap. | Generic collections, API typed; đo xem có boxing thật. |
| `Debug.Log($"Enemy {id}...")` trong combat | Format string, stack trace, Console/Player logs. | Log theo sự kiện lỗi, throttle hoặc tắt trong benchmark. |
| `JsonUtility.ToJson`, `Encoding.UTF8.GetBytes` | Chuỗi và mảng bytes mới khi serialize. | Lưu checkpoint có ngân sách, không serialize trong Update. |
| Instantiate menu/inventory hàng trăm rows | Nhiều objects, text mesh, layout rebuild và GC. | Pool + virtualization, chia dữ liệu theo màn. |
| Load Addressables/scene và convert asset data | Chuỗi, callback, wrapper, buffers, load/decompress. | Preload có kế hoạch, không gom mọi request vào frame gameplay. |

**Không có quy tắc “mọi `foreach` đều GC”.** Với `List<T>`, enumerator thường là struct; nhưng duyệt qua interface `IEnumerable<T>` hoặc dùng LINQ/delegate có thể có chi phí riêng. Tương tự, `GetComponent`/`TryGetComponent` không nên được gán “luôn cấp phát” trên mọi backend: **kiểm Call Stacks và build thực**.

### Dấu hiệu GC.Alloc bị che bởi công cụ đo

- Profiler Record, Call Stacks và Deep Profiling làm tăng số mẫu và chi phí.
- Console mở và đang log nhiều có thể tạo công việc không xảy ra khi tắt log.
- Development Build/Script Debugging khác bản release-like.
- Khi so A/B phải giữ mức instrumentation giống nhau và xác nhận với build ít instrumentation.

## 6. Giảm burst mà không làm mất chức năng

### 6.1. Phân biệt prewarm và che giật

**Prewarm** nghĩa là tạo một lượng instance/buffer cần thiết **trước combat**, ví dụ khi loading màn:

~~~text
Loading / Prepare
  → Load asset references
  → Instantiate 24 HitVFX, set inactive
  → Warm UI panel / shader variants theo thiết kế
  → Bắt đầu gameplay
Combat
  → Lấy HitVFX sẵn có / return pool khi hết
  → Nếu quota đầy: ưu tiên/drop hiệu ứng trang trí
Scene unload
  → Stop/clear, trả pool, Release asset handles đúng owner
~~~

Prewarm **không xóa chi phí**: nó **dịch chi phí sang thời điểm được phép** và tăng memory nếu giữ quá nhiều object. Pool 10.000 GameObject có thể gây tốn RAM/startup hơn cách tạo vài chục object khi cần. Đo peak concurrency trước khi chọn capacity.

### 6.2. Xử lý trong nhiều frame

Đối với danh sách vật phẩm hoặc spawn wave, nếu game cho phép, phân bổ công việc:

| Công việc | Ngay lập tức | Có thể chia theo frame |
| --- | --- | --- |
| Xác nhận hit và trừ HP | **Có**, theo luật combat. | Không được trì hoãn tùy tiện chỉ để bớt GC. |
| Phát HitVFX trang trí | Không luôn cần nếu quota đầy. | Pool/quota hoặc bỏ bớt, không bỏ gameplay damage. |
| Load icon cho menu ngoài màn | Không. | Load theo viewport, preload từng batch. |
| Parse một save checkpoint lớn | Sau khi có snapshot nhất quán. | Serialize/IO ở loading hoặc workflow async phù hợp. |
| Tạo 2.000 UI rows | Không cần tạo tất cả. | Virtualization, bind vài hàng hiện trên màn. |
| Âm thanh báo nguy hiểm | Có nếu là cue quan trọng. | Không xếp vào hàng đợi VFX trang trí rồi bỏ sót. |

**Đừng đưa UnityEngine.Object API tùy ý sang background thread để “giảm GC trên main”.** Nếu xử lý data thuần .NET trên worker, snapshot phải độc lập Unity objects; mọi Transform/GameObject/Scene/Renderer cần tuân thủ thread safety của API, và còn chi phí đồng bộ/commit kết quả.

### 6.3. Dừng allocation lặp, không đánh đổi độ chính xác

Cập nhật UI chỉ khi dữ liệu đổi:

~~~csharp
// Anti-pattern: viết chuỗi ngay cả khi ammo không đổi.
private void Update()
{
    ammoText.text = $"Ammo: {ammo}";
}
~~~

Thay bằng event-driven:

~~~csharp
private int displayedAmmo = int.MinValue;

public void OnAmmoChanged(int newAmmo)
{
    if (displayedAmmo == newAmmo)
        return;

    displayedAmmo = newAmmo;
    ammoText.SetText("Ammo: {0}", (float)newAmmo);
}
~~~

Overload `TMP_Text.SetText` hữu ích khi format số, nhưng **không bảo đảm zero allocations trên mọi package/version và mọi font glyph update**. Mục tiêu chắc chắn hơn là **không gọi UI setter khi dữ liệu không đổi**.

## 7. C# hoàn chỉnh: pool HitVFX để không Instantiate mỗi cú đánh

Ví dụ dùng **ParticleSystem** làm hiệu ứng không ảnh hưởng luật combat. Tạo prefab `PF_HitSpark` có Particle System **Looping=false**; kéo vào field của `HitVfxPool` trong scene.

Tạo `HitVfxPool.cs`:

~~~csharp
using System.Collections.Generic;
using UnityEngine;
using Unity.Profiling;

public sealed class HitVfxPool : MonoBehaviour
{
    [SerializeField] private ParticleSystem prefab;
    [SerializeField, Min(1)] private int prewarm = 24;

    private readonly Stack<ParticleSystem> idle =
        new Stack<ParticleSystem>(32);

    private readonly List<ParticleSystem> active =
        new List<ParticleSystem>(32);

    private static readonly ProfilerMarker PlayMarker =
        new ProfilerMarker("Game.VFX.TryPlayHit");

    private static readonly ProfilerMarker RecycleMarker =
        new ProfilerMarker("Game.VFX.Recycle");

    private void Awake()
    {
        if (prefab == null)
        {
            Debug.LogError("Thiếu HitVFX prefab.", this);
            enabled = false;
            return;
        }

        // Đây là chi phí có chủ đích lúc khởi tạo scene.
        for (int i = 0; i < prewarm; i++)
        {
            ParticleSystem instance = Instantiate(prefab, transform);
            var main = instance.main;
            main.loop = false;
            instance.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            instance.gameObject.SetActive(false);
            idle.Push(instance);
        }
    }

    public bool TryPlay(Vector3 position)
    {
        using (PlayMarker.Auto())
        {
            // Policy demo: hết pool thì bỏ VFX trang trí,
            // không Instantiate ngay giữa combat.
            if (!isActiveAndEnabled || idle.Count == 0)
                return false;

            ParticleSystem effect = idle.Pop();

            if (effect == null)
                return false;

            effect.transform.position = position;
            effect.gameObject.SetActive(true);
            effect.Clear(true);
            effect.Play(true);

            active.Add(effect);
            return true;
        }
    }

    private void LateUpdate()
    {
        using (RecycleMarker.Auto())
        {
            // Swap-back: không dịch toàn bộ List khi xóa.
            for (int i = active.Count - 1; i >= 0; i--)
            {
                ParticleSystem effect = active[i];

                if (effect != null && effect.IsAlive(true))
                    continue;

                int last = active.Count - 1;
                active[i] = active[last];
                active.RemoveAt(last);

                if (effect == null)
                    continue;

                effect.Stop(true,
                    ParticleSystemStopBehavior.StopEmittingAndClear);
                effect.gameObject.SetActive(false);
                idle.Push(effect);
            }
        }
    }

    private void OnDisable()
    {
        for (int i = 0; i < active.Count; i++)
        {
            ParticleSystem effect = active[i];
            if (effect == null)
                continue;

            effect.Stop(true,
                ParticleSystemStopBehavior.StopEmittingAndClear);
            effect.gameObject.SetActive(false);
            idle.Push(effect);
        }

        active.Clear();
    }
}
~~~

Khi một hit được hệ combat xác nhận:

~~~csharp
// Gameplay thực hiện sát thương trước bằng hệ sở hữu HP.
// VFX chỉ là phản hồi trang trí và có thể bị bỏ nếu đầy pool.
if (!hitVfxPool.TryPlay(hitPosition))
{
    // Không giảm damage, không tạo GameObject dự phòng
    // vô điều kiện ở đường nóng.
}
~~~

### Vì sao cách này giảm burst?

- `Instantiate` và khởi tạo `ParticleSystem` được làm trước lúc combat.
- Một sự kiện hit dùng lại instance, không tạo/Destroy GameObject mỗi lần.
- Bộ nhớ chiếm dụng có **ngân sách cố định** theo `prewarm`; khi không đủ slot, nó **bỏ hiệu ứng trang trí** theo policy.
- `Stack<T>`/`List<T>` được reuse; nếu có nhiều VFX hơn capacity hoặc cấu hình prewarm lớn, chúng có thể resize **ở giai đoạn khởi tạo**, không phải giữa combat.
- `ProfilerMarker` đặt tên vùng gọi, giúp đo khác biệt ở `Game.VFX.TryPlayHit`/`Recycle` mà không cần Deep Profile toàn game.

**Giới hạn cần kiểm thử:** Script chỉ phù hợp **ParticleSystem không loop** và các child particles được stop/clear đúng. `IsAlive(true)` còn có thể phụ thuộc sub-emitter/timing. Khi scene chưa xong prewarm mà gameplay đã kích hoạt, hoặc có pool GameObject bị Destroy ở runtime, cần có chính sách tái tạo/quản lý owner. Với HitVFX có trail/audio hoặc async callback, phải cleanup từng component khi return pool. **Không dùng pool này cho projectile gameplay logic** nếu cơ chế va chạm/quyền sở hữu đòi giữ mọi projectile chính xác.

**Quan trọng:** giảm allocations không bảo đảm VFX rẻ GPU/CPU. Việc bật nhiều ParticleSystem cùng lúc vẫn có thể gây overdraw và simulation cost; profile cả CPU/GPU.

## 8. C# hoàn chỉnh: đo cửa sổ cấp phát bằng ProfilerRecorder

Trong Unity 6, `Unity.Profiling.ProfilerRecorder` có thể đọc counter **GC Allocated In Frame** (byte/frame), **GC Used Memory** và **GC Reserved Memory**, tùy khả năng hỗ trợ của build/platform. Với recorder có capacity và WrapAround, ta giữ một cửa sổ mẫu **không phải tự tạo List mỗi Update**.

Tạo `GcAllocationWindow.cs` và gắn vào GameObject debug **chỉ trong Development Build**. Chọn `Window Frames = 240`. Script **không ghi log mỗi frame**; chỉ bấm menu ngữ cảnh một lần sau khi đã tái hiện để in thống kê.

~~~csharp
using System;
using UnityEngine;
using Unity.Profiling;

public sealed class GcAllocationWindow : MonoBehaviour
{
    [SerializeField, Range(8, 2048)] private int windowFrames = 240;

    private ProfilerRecorder allocatedPerFrame;
    private ProfilerRecorder usedHeap;
    private ProfilerRecorder reservedHeap;

    private void OnEnable()
    {
        if (!Debug.isDebugBuild)
            return;

        allocatedPerFrame = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory,
            "GC Allocated In Frame",
            windowFrames,
            ProfilerRecorderOptions.WrapAroundWhenCapacityReached);

        usedHeap = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory, "GC Used Memory");

        reservedHeap = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory, "GC Reserved Memory");
    }

    [ContextMenu("Report GC Allocation Window")]
    public void ReportWindow()
    {
        if (!Debug.isDebugBuild ||
            !allocatedPerFrame.Valid ||
            allocatedPerFrame.Count == 0)
        {
            Debug.LogWarning(
                "GC counter chưa có mẫu: kiểm Unity version, " +
                "Profiler counters hoặc chạy Development Build.",
                this);
            return;
        }

        int count = allocatedPerFrame.Count;

        // Mảng chỉ cấp phát KHI yêu cầu báo cáo, không
        // phải mỗi frame gameplay đang được đo.
        long[] sortedBytes = new long[count];
        long sumBytes = 0;

        for (int i = 0; i < count; i++)
        {
            long bytes = allocatedPerFrame.GetSample(i).Value;
            sortedBytes[i] = bytes;
            sumBytes += bytes;
        }

        Array.Sort(sortedBytes);

        int p95Index = Mathf.Clamp(
            Mathf.CeilToInt(count * 0.95f) - 1,
            0, count - 1);

        double mean = (double)sumBytes / count;
        long p95 = sortedBytes[p95Index];
        long peak = sortedBytes[count - 1];

        string used = GetMiB(usedHeap);
        string reserved = GetMiB(reservedHeap);

        Debug.Log(
            $"[GC window] Frames={count}, " +
            $"Average={mean:F0} B/frame, " +
            $"P95={p95} B/frame, Peak={peak} B/frame, " +
            $"HeapUsed={used}, HeapReserved={reserved}",
            this);
    }

    private static string GetMiB(ProfilerRecorder recorder)
    {
        if (!recorder.Valid || recorder.Count == 0)
            return "N/A";

        double mib = recorder.LastValue /
            (1024.0 * 1024.0);

        return mib.ToString("F2") + " MiB";
    }

    private void OnDisable()
    {
        allocatedPerFrame.Dispose();
        usedHeap.Dispose();
        reservedHeap.Dispose();
    }
}
~~~

### Diễn giải và giới hạn

- `GC Allocated In Frame` là **lượng cấp phát**, không phải thời gian `GC.Collect`. Muốn đo pause GC, phải xem **CPU Timeline/GC markers** và frame time.
- `ProfilerRecorder.LastValue`/các samples được ghi theo chu kỳ profiler; có thể trễ so với thời điểm `MonoBehaviour.Update` gọi. Đừng dùng script này làm logic quyết định reward hay frame scheduling.
- `windowFrames=240` ở 60 FPS chứa khoảng **4 giây mẫu** nếu collector ghi mỗi frame và game đang chạy gần 60 FPS; không tự coi `Count=240` là 240 frame **không gián đoạn** nếu capture/gathering đã bị ngắt.
- `p95` tính trên những bytes/frame được ghi trong recorder: một percentile về **cấp phát**, **không phải p95 frame time**.
- `Array.Sort`, format string và `Debug.Log` trong `ReportWindow()` **tự tạo allocations**. Chỉ gọi **sau** cửa sổ đo, hoặc tạm tắt recording rồi báo kết quả nếu quy trình cần độ sạch cao.
- `ProfilerRecorder` quản lý native resources; phải `Dispose` ở `OnDisable`. Counter có thể **không khả dụng trong Player Release** hoặc một số phiên bản. `Valid`/`Count` là điều kiện đọc bước đầu; nếu counter không có data, ghi **N/A**, không gán 0.
- Nếu cần **số sự kiện GC.Alloc** thay vì bytes/frame, API còn có `ProfilerRecorderOptions.SumAllSamplesInFrame` + `ProfilerRecorderSample.Count` trên `GC.Alloc`; kết quả phụ thuộc marker/category và cấu hình. Không tráo đơn vị “count” với “bytes”.

Nguồn: [ProfilerRecorder](https://docs.unity.com/en-us/engine/6000.5/script-reference/unity/profiling/profilerrecorder), [ProfilerRecorderSample](https://docs.unity.com/en-us/engine/6000.5/script-reference/unity/profiling/profilerrecordersample), [Profiler counters reference](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/counters-reference).

## 9. Dùng Memory Profiler phân biệt spike và leak

Giả sử có ba capture:

| Mốc | Tình huống | Câu hỏi |
| --- | --- | --- |
| **S0** | Vào menu, sau warm-up. | Baseline managed/native/asset memory ở mức nào? |
| **S1** | Vào dungeon, combat xong, quay menu lần 1. | Có object nào không còn gameplay nhưng vẫn được giữ? |
| **S2** | Lặp dungeon 10 lần, quay menu, chờ unload/GC theo policy. | Những object nào tăng số lượng và vẫn có owner? |

Một kết luận đáng tin về leak cần xem **retained objects và reference chains**, không chỉ `GC Reserved Memory`. Ví dụ:

- `static event` giữ callback của MonoBehaviour thuộc scene cũ.
- `List<Transform>` static giữ wrappers của Enemy đã Destroy.
- `UnityEngine.Pool.ObjectPool` vẫn giữ một số GameObjects vì pool maxSize không phù hợp.
- Addressables handle chưa được `Release`, giữ asset/dependencies.
- `Texture2D/RenderTexture` native vẫn còn ref, không được `Release/Destroy` theo ownership.
- Một snapshot có bản thân nó tạo spike memory/CPU khi capture.

**Khi nào không phải leak?** Một pool lớn được tạo một lần rồi giữ cố định qua các lượt scene có thể là **reserved memory có chủ đích**. Nếu bộ nhớ **ổn định ở mức cao** sau warm-up, cần đánh giá budget/peak, không tự kết luận rò rỉ. Nếu số retained objects/heap liên tục tăng theo lượt scene, mới điều tra owner cụ thể.

### Managed vs native ownership

| Tài nguyên | GC C# có xử lý toàn bộ vòng đời? | Chủ thể cần dọn |
| --- | --- | --- |
| `new List<int>` không còn tham chiếu | Có, managed GC khi thu gom. | Tránh tạo lặp; không `Destroy` List. |
| `GameObject` Instantiate | **Không** thể thay `Destroy` chỉ bằng managed GC. | Scene/pool owner gọi Destroy/return pool. |
| Addressables asset handle | **Không** được giải phóng đúng chỉ bởi GC wrapper. | Owner gọi `Addressables.Release` đúng vòng đời. |
| `RenderTexture` cấp phát runtime | Có native/GPU memory. | Owner `Release`/`Destroy` tùy API/ownership. |
| `NativeArray<T>` Allocator.Persistent | Có unmanaged allocation. | `Dispose` khi hết sử dụng và sau jobs liên quan. |
| AudioClip/Texture asset load | Có native/decode data và dependencies. | Đúng load/unload/release ownership, Profiler xác minh. |

**Đừng gọi `Resources.UnloadUnusedAssets` hoặc `GC.Collect` liên tục trong gameplay** với hy vọng giải quyết mọi memory spike. Cả hai có chi phí và phạm vi khác nhau; dùng khi đã xác minh asset references/lifetime và thời điểm phù hợp.

## 10. Theo dõi allocation bursts khi tải scene và tài nguyên

Một scene load có thể kết hợp nhiều nguyên nhân giật:

~~~text
Load scene request
  → Disk/network IO và giải nén AssetBundle (native/IO)
  → Async load / upload texture/mesh (CPU/GPU)
  → Instantiate objects / Awake / OnEnable
  → C# arrays/strings/serialization buffers (managed allocation)
  → UI rebuild, physics initialization
  → GC có thể chạy sau khi object tạm mất reference
  → Scene active, gameplay bắt đầu
~~~

**Async không có nghĩa mọi công việc là background**: scene activation, Awake/OnEnable, GameObject instantiation và GPU resource upload vẫn có thể gây spike ở main/render threads. Một load “mất 90 ms” cần phân rã bằng **CPU Timeline, Loading, File Access, Memory và GPU**; không gán toàn bộ vào GC chỉ vì cùng frame có `GC.Alloc`.

### Thiết kế giảm burst ở thời điểm chuyển scene

1. **Chọn checkpoint/transition an toàn** để làm công việc nặng, có loading UI/animation phù hợp.
2. Preload asset/clip quan trọng trước khi cần trong combat; không load 100 icon lần đầu ngay lúc người chơi mở UI nếu có thể tránh.
3. **Gom một snapshot** dữ liệu save, serialize có ngân sách; tránh tạo 10 phiên bản JSON cùng lúc.
4. Giới hạn số prefab instantiations/row bindings theo frame khi gameplay cho phép; dùng pool/virtualization.
5. Tách **cache có owner** với **leak**: cache được giữ vì còn sử dụng; khi rời scene phải có policy release.
6. Khi hủy scene, hủy đăng ký static events/delegates, stop coroutine/task theo vòng đời, release Addressables handles.
7. Sau transition, kiểm **p95 frame time** và bộ nhớ thực trên thiết bị, không chỉ báo loading “đã xong” khi callback complete.

## 11. Phương pháp benchmark trước/sau và ví dụ định lượng

### 11.1. Các cấu hình đo

| Cấu hình | Điều kiện |
| --- | --- |
| **A – baseline** | Instantiate 60 hit sparks khi 60 Enemy cùng chết; UI format ammo mỗi Update; một scene load thường. |
| **B – VFX pooling** | Prewarm 24 sparks, dùng pool, giữ lại UI/scene như A. |
| **C – B + event UI** | Không format ammo khi giá trị không đổi. |
| **D – C + loading staged** | Giãn preload/instantiate qua loading nếu gameplay cho phép. |

Giữ **đúng scene, số Enemy, vị trí tác động, random seed, graphics quality, resolution, physics settings và thiết bị**. Với mỗi cấu hình, đo:

- CPU frame time **p50/p95/p99**, số frame vượt budget;
- tổng `GC Allocated In Frame`, p95 bytes/frame, peak allocation;
- `GC.Collect` time, số lần/đoạn xuất hiện (tùy marker/backend);
- thời gian Instantiate/VFX/UI/Loading, và GPU time nếu có;
- memory peak/retained sau nhiều lần scene load;
- gameplay correctness: damage, hit feedback, UI value, âm thanh quan trọng.

### 11.2. Ví dụ số liệu giả định để luyện đọc

| Thiết lập | Frame time p95 | Alloc p95 | GC Collect lớn nhất | Tình trạng |
| --- | ---: | ---: | ---: | --- |
| **A – ban đầu** | 31 ms | 18 KiB/frame | 9 ms | Có hitch khi wave spawn. |
| **B – pool VFX** | 24 ms | 8 KiB/frame | 7 ms | Bớt cấp phát, vẫn có UI và load. |
| **C – thêm event UI** | 19 ms | 1 KiB/frame | 4 ms | Đỡ spike idle, còn load. |
| **D – staged loading** | 17 ms | 1 KiB/frame | 3 ms | Tốt hơn, cần kiểm loading UX/peak RAM. |

**Mọi con số là giả định minh họa**, không phải phép đo từ Unity/thiết bị thực tế. Không suy rằng giảm `GC.Alloc` từ 18 xuống 1 KiB/frame luôn giảm p95 từ 31 xuống 17 ms: CPU load, GPU và scene behavior cũng thay đổi giữa các cấu hình.

Nếu ở **60 FPS**, budget \(\approx16{,}67\) ms, thì ngay cả D có p95 17 ms **vẫn vượt** một chút. Cần nhìn p99, nhiệt độ thiết bị và khung hình dài trong những sự kiện hiếm.

### 11.3. Phép đo cần độc lập khỏi công cụ đo

- Không dùng **Deep Profiling** để công bố FPS cuối: instrumentation có thể làm CPU/GC và call distribution khác production.
- Không gọi `ReportWindow` khi đang thu cùng cửa sổ bạn muốn đo.
- Không benchmark ngay lúc Memory Profiler đang **chụp snapshot**, hoặc Frame Debugger đang replay.
- Có thể dùng ProfilerRecorder/counters để chẩn đoán, nhưng số chốt nên được xác nhận với **release-like Player** và mức telemetry nhẹ.
- Kiểm **VSync/targetFrameRate**: `WaitForTargetFPS` có thể là thời gian chờ, không phải công việc gameplay.
- So cả **main thread** và **render/GPU**; giảm allocation không làm GPU particle overdraw tự giảm.

## 12. Ma trận kiểm thử GC và cấp phát

| ID | Thao tác | Tiêu chí PASS |
| --- | --- | --- |
| **G01** | Player idle 60 giây với HUD không đổi. | Có baseline GC Alloc/frame và không cập nhật UI vô ích. |
| **G02** | Đổi ammo mỗi giây rồi tăng 30 lần/giây. | Không tạo string mỗi frame khi ammo đứng yên. |
| **G03** | 60 Enemy cùng trúng đạn và gọi VFX. | Pool không Instantiate ở hot path; damage vẫn chính xác. |
| **G04** | Pool 24 VFX nhận 60 request cùng frame. | Chính sách drop VFX trang trí có thể dự đoán, không bỏ damage. |
| **G05** | VFX có sub-emitter hoặc duration dài. | Chỉ return khi IsAlive(false/true policy) cho phép; không cắt nhầm. |
| **G06** | Mở Inventory 500 item. | Không tạo 500 row không cần hiển thị; test allocations và UI. |
| **G07** | Serialize save khi combat và khi loading. | Biết alloc/số ms của mỗi trường hợp, không gây hitch vượt mục tiêu. |
| **G08** | Load/unload dungeon 10 lần. | Không tăng retained refs/Addressables handles không kiểm soát. |
| **G09** | Bật/tắt Incremental GC giữa hai build thử. | Ghi backend/settings, so GC slices và p95, không suy theo lý thuyết. |
| **G10** | Gọi GC.Collect một lần tại loading test riêng. | Đo blocking/pause; không gọi trong Update hoặc coi giải pháp mặc định. |
| **G11** | ProfilerRecorder capture 240 frames. | Valid/Count, units đúng, Dispose và không log mỗi frame. |
| **G12** | Memory Used/Reserved sau thu gom. | Không kết luận leak chỉ vì Reserved còn cao. |
| **G13** | GC.Alloc trên Editor vs PC/Android Player. | Báo khác biệt Editor-only, không khẳng định chung. |
| **G14** | GPU-bound scene có nhiều particle. | Phân biệt GPU overdraw với GC spike, không chỉ tối ưu C#. |
| **G15** | Burst allocations trên worker thread. | Đọc Memory module toàn frame, không chỉ một CPU Hierarchy thread. |
| **G16** | Thiết bị dung lượng thấp hoặc app suspend/resume. | Không crash/OOM, memory/asset owner cleanup hợp lệ. |
| **G17** | Không có GC counter ở platform đang thử. | Ghi N/A/BLOCKED; không cho 0 giả rồi tuyên bố zero GC. |
| **G18** | So Development và release-like Player. | Kết quả độ mượt đúng, không lấy Deep Profile làm FPS sản phẩm. |

**Lưu kết quả:** scene/build commit, device, Unity version, backend, GC mode, resolution, targetFPS/VSync, profiler modules, khoảng warm-up, sự kiện bắt đầu/kết thúc, frame time p50/p95/p99, GC bytes/frame, screenshot Timeline/Memory và PASS/FAIL. Không xem 18 case này là đã PASS nếu chỉ đọc code.

## 13. Bài thực hành: combat wave và màn chuyển scene

### Bối cảnh

Một game Unity 2D có:

- `SCN_Arena` với 60 Enemy xuất hiện trong vài đợt; mỗi Enemy chết tạo HitVFX.
- Một HUD Ammo và Score, dữ liệu đôi khi giữ nguyên nhiều frame.
- `SCN_Shop` chứa 500 item; chỉ hiển thị khoảng 10 row trong viewport.
- Hai prefab hiệu ứng: `PF_HitSpark` (ParticleSystem không loop) và `PF_Explosion`.
- Target 60 FPS, ngân sách lý thuyết **16,67 ms/frame**; test trên PC và một Android device nếu có.
- Baseline A chưa có pooling; dùng `Instantiate/Destroy` cho VFX và format HUD mỗi Update.
- B dùng pool 24 sparks; C thêm HUD event-driven; D thử preloading/staged loading.
- Bản ghi mẫu để diễn giải: 512 B/frame nếu có, 300 object × 1,5 KiB khi burst; **đây là giả định**, không phải dữ liệu Unity thật.

### Nhiệm vụ thực hành

1. Xây scene tối thiểu và xác định chính xác **đường gọi** khi Enemy chết, HUD đổi, scene được nạp.
2. Profile A bằng Development Build, CPU+Memory modules; capture trước/trong/sau 60 Enemy chết.
3. Ghi marker `GC.Alloc`, `GC.Collect`, `Instantiate` và frame time trong những frame có spike.
4. Sử dụng Call Stacks để truy ra có format string, mảng mới, Instantiate hay serializer trong hot path.
5. Gắn `HitVfxPool`, prewarm 24 instance lúc loading; test 60 yêu cầu cùng frame và kiểm damage gameplay không bị bỏ.
6. Thử `GcAllocationWindow`; chạy combat rồi mới gọi `ReportWindow` và chép thống kê bytes/frame; kiểm đúng đơn vị.
7. Chuyển HUD sang cập nhật theo event; đo sự khác biệt giữa 60 FPS idle và lúc Ammo đổi liên tục.
8. Với 500 item, thay tạo 500 row bằng virtualization/pooling số hàng hiện diện; kiểm scroll, gamepad focus và bản dịch dài.
9. Load/unload Shop/Dungeon 10 vòng, chụp Memory Profiler snapshots ở thời điểm phù hợp; giải thích Used, Reserved và retained objects.
10. Tạo build Incremental GC bật/tắt để so kết quả nếu backend hỗ trợ, **không chỉnh GC mode giữa hai lần đo nếu đang muốn so riêng pooling**.
11. Đo A/B/C/D với cùng kịch bản, ít nhất vài lần. Tổng hợp frame p50/p95/p99, GC bytes/frame, GC.Collect và memory peak.
12. Thử trên mobile, ghi khác biệt Mono/IL2CPP, texture/asset memory, I/O và nhiệt độ thiết bị.
13. Lập bảng PASS/FAIL/BLOCKED cho G01–G18 và viết kết luận: **nguồn cấp phát nào đã xác định, thay đổi nào giúp p95, rủi ro mới do pooling/prewarm**.

### Tự đối chiếu số liệu

- 512 B/frame ở 60 FPS ⇒ **30 KiB/giây** và khoảng **8,79 MiB được cấp phát trong 5 phút**.
- 300 object × 1,5 KiB managed/object ⇒ **450 KiB cấp phát trong đợt**, chưa chắc được thu ngay.
- 60 FPS ⇒ budget lý thuyết **16,67 ms/frame**; một frame 34 ms đã vượt budget.
- Giảm `GC.Alloc` không tự làm `GC Reserved Memory` giảm hoặc bảo đảm không còn spike do Instantiate/GPU/IO.
- Prewarm 24 spark rồi nhận 60 yêu cầu cùng lúc ⇒ mẫu pool tối đa nhận 24 request khi tất cả slot ban đầu rảnh; phần VFX còn lại có thể bị từ chối theo policy, còn combat vẫn phải thực thi.
- Memory leak cần chứng cứ **retained references/objects hoặc tăng theo chu kỳ**, không chỉ nhìn đường Reserved không xuống.
- Số liệu các bảng minh họa không phải kết quả đo trên thiết bị; mọi kết luận cuối phải dựa vào capture thực.

## 14. Checklist trước khi tối ưu hoặc phát hành

- [ ] Phân biệt managed allocation với GC collect và native/GPU memory.
- [ ] Không đổ mọi hitch cho GC chỉ vì cùng frame có `GC.Alloc`.
- [ ] Có đường tái hiện, baseline và đủ frame trước/trong/sau sự kiện.
- [ ] Profile trên Player target; Editor chỉ phục vụ tìm nhanh.
- [ ] Đã kiểm `GC.Collect` time, Instantiate/UI/IO/Render markers thay vì chỉ nhìn bytes.
- [ ] Có Call Stacks cho allocation nóng hoặc custom markers vừa đủ; hạn chế Deep Profile toàn project.
- [ ] Không format string, tạo list/array/delegate lặp khi dữ liệu không đổi.
- [ ] Pool có owner, prewarm/budget/drop policy và cleanup khi scene unload.
- [ ] Tài nguyên Addressables/NativeArray/RenderTexture có đường release riêng.
- [ ] Không bật/tắt Incremental GC hoặc gọi GC.Collect vô điều kiện để chữa giật.
- [ ] ProfilerRecorder kiểm Valid/Count/units, Dispose và không log liên tục khi benchmark.
- [ ] Không coi Used/Reserved/GC allocated là cùng một thước đo.
- [ ] Memory snapshots so sau các vòng load/unload, truy reference paths trước khi kết luận leak.
- [ ] Thử tình huống quota đầy, thiết bị yếu, pause/resume và nhiều scene.
- [ ] Có A/B cùng build flags, VSync, seed, resolution, test event và thiết bị.
- [ ] Đã kiểm frame p95/p99 và tính đúng gameplay trên release-like Player.

## 15. Kết luận và tài liệu tham khảo

**Cấp phát managed và GC cần được quan sát như hai pha liên quan nhưng không đồng nhất.** Một đợt `GC.Alloc` có thể gây công việc tạo object ngay, đồng thời tạo garbage để collector xử lý về sau. Incremental GC thường làm pause ngắn hơn bằng cách trải công việc qua nhiều frame, nhưng vẫn dùng CPU và có overhead; ép hoặc tắt GC không thay thế việc giảm allocations không cần thiết. Mã game nên **reuse buffers, pool những đối tượng có vòng đời ngắn, cập nhật UI theo sự kiện, lên lịch loading theo thời điểm phù hợp**, rồi xác nhận bằng CPU/Memory Profiler trên thiết bị đích.

**Tài liệu Unity chính thức:**

1. [Tracking garbage collection allocations — Unity 6](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/performance-memory/managed-memory/track-garbage-collection) — CPU Usage, Memory, khác biệt Editor/Player.
2. [Memory Profiler module reference — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/memory/memory) — GC Allocated In Frame, GC Used/Reserved.
3. [Garbage collection modes — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/performance-memory/managed-memory/incremental-garbage-collection) — incremental, non-incremental và manual GC.
4. [Configuring garbage collection — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/performance-memory/managed-memory/disabling-garbage-collection) — Incremental GC setting, GCMode và GC.Collect.
5. [Profiler counters reference — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/counters-reference) — đơn vị, phạm vi và khả dụng của memory counters.
6. [ProfilerRecorder](https://docs.unity.com/en-us/engine/6000.5/script-reference/unity/profiling/profilerrecorder) và [ProfilerRecorderSample](https://docs.unity.com/en-us/engine/6000.5/script-reference/unity/profiling/profilerrecordersample) — đo cửa sổ mẫu, Dispose.
7. [SumAllSamplesInFrame](https://docs.unity.com/en-us/engine/6000.6/script-reference/unity/profiling/profilerrecorderoptions/sumallsamplesinframe) — gom samples theo frame.
8. [Optimizing managed memory](https://docs.unity.com/en-us/engine/6000.6/manual/scripting/optimization/performance-optimizing-code-managed-memory) — allocations, strings, collections, GC.
9. [Unity – Understanding Memory Management](https://learn.unity.com/article/understanding-memory-management-in-unity) — heap reuse và hiểu giới hạn ép GC.
10. [Unity Memory Profiling Tools](https://unity.com/how-to/analyze-memory-usage-memory-profiling-tools) — snapshots và retained references.
11. [Unity Profiler introduction](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/introduction) — workflow Player profiling.
12. [Unity Profile Analyzer](https://unity.com/how-to/optimize-your-game-unity-profile-analyzer) — so sánh nhiều frame và phân phối marker.

> **Phạm vi:** nội dung dùng công cụ/API Unity 6 với MonoBehaviour và C#. Hai ví dụ script nhằm thực hành, chưa được biên dịch/chạy Player trong bước viết bài; GC mode và counters có thể thay đổi theo phiên bản/backend. Mọi con số benchmark trong bảng là **giả định để luyện phân tích**, không phải kết quả đo thực. Content QA học thuật chuyên sâu thuộc STEP 6.
