# Thêm marker để theo dõi hệ thống gameplay bằng Unity Profiler

Trong một scene Unity, FPS giảm khi 300 kẻ địch đồng thời tìm mục tiêu. Unity Profiler cho thấy `PlayerLoop` hoặc `BehaviourUpdate` tốn nhiều thời gian, nhưng một nhóm lớn các script đều chạy trong `Update()` nên khó biết **AI quét mục tiêu**, **tính sát thương**, **spawn prefab** hay **cập nhật HUD** mới là nút thắt. Thêm **Profiler Marker** vào những ranh giới công việc có ý nghĩa giúp biến một khối thời gian mơ hồ thành các phép đo có tên, số lần gọi và vị trí trong CPU Timeline.

Bài thuộc chương **Đo hiệu năng** của module **GAME_UNITY**: phát triển và phát hành game bằng Unity, tổ chức scene, GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm không phải đặt marker ở mọi dòng, mà là **đặt đúng nơi, đọc đúng số và dùng dữ liệu để quyết định tối ưu**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **custom Profiler Marker** là gì, khác log và đồng hồ đo FPS ra sao.
2. Dùng `Unity.Profiling.ProfilerMarker` và `Auto()` để đo phạm vi mã C# đồng bộ.
3. Thiết kế tên marker ổn định theo hệ thống, giai đoạn và loại công việc.
4. Đọc **CPU Usage: Timeline/Hierarchy**, phân biệt **Total, Self, Calls** và GC allocations.
5. Đặt marker phù hợp cho AI, combat, spawn, UI, physics query và hệ thống gameplay.
6. Tránh đo sai khi coroutine, `async/await`, Jobs/Burst và các thread khác tham gia.
7. Dùng `ProfilerRecorder` có kiểm soát để lấy mẫu cho kiểm thử hiệu năng khi phiên bản hỗ trợ.
8. Chạy profiling trên **Development Player build** thay vì chỉ dựa vào Play Mode trong Editor.
9. Tạo một phép thử A/B, xem median và spike/p95, không tối ưu dựa trên một frame ngẫu nhiên.
10. Chẩn đoán marker thiếu, scope lồng sai, overhead do instrumentation và các trường hợp CPU marker không phản ánh GPU.

## 2. Marker đo gì và không đo gì?

`ProfilerMarker` tạo một **vùng lấy mẫu có tên** trong profiler. Vùng đó bắt đầu khi ta vào đoạn mã và kết thúc khi ra khỏi scope. Trong CPU Profiler, nó giúp định vị công việc và tương quan với mẫu cha, số lần gọi và các hoạt động bên trong.

~~~mermaid
flowchart TD
    A[PlayerLoop] --> B[BehaviourUpdate]
    B --> C[Gameplay.Frame]
    C --> D[Gameplay.EnemyScan]
    C --> E[Gameplay.HUDRefresh]
    B --> F[Gameplay.DamageResolve từ callback]
    F --> G[Gameplay.HitFeedback]
~~~

| Công cụ / thông tin | Có ích để trả lời | Điều không tự chứng minh |
| --- | --- | --- |
| **ProfilerMarker** | Khối mã C# mất bao nhiêu CPU time, xuất hiện ở đâu, gọi mấy lần | Bản thân nó không cho biết GPU đã vẽ mất bao lâu |
| **CPU Usage – Timeline** | Marker nằm trên thread nào, trước/sau tác vụ nào, spike xảy ra khi nào | Một scope trên main thread không bao trọn worker thread |
| **CPU Usage – Hierarchy** | Tổng/Self time, Calls, GC của các mẫu theo frame | Một số chi phí native/async có thể xuất hiện ở nhánh khác |
| **GPU Profiler / Frame Debugger** | Rendering/shader/draw calls tốn gì | Không trực tiếp đo luật gameplay C# |
| **Memory Profiler** | Đối tượng, native allocations và bộ nhớ còn giữ | Không chỉ ra mỗi lần gọi AI mất bao nhiêu CPU |
| **Log/telemetry nghiệp vụ** | Có bao nhiêu enemy/hit/đơn vị gameplay | Không thay thế thời gian CPU đo được |

**Tình huống:** đặt marker quanh lệnh `ParticleSystem.Play()` chỉ đo chi phí CPU của lệnh gọi và phần xử lý đồng bộ đi kèm. Chi phí mô phỏng hạt về sau hoặc GPU transparent overdraw có thể nằm ở hệ thống khác. Không kết luận “VFX chỉ tốn 0,02 ms” từ marker quanh một lệnh `Play()`.

### Marker không phải Stopwatch dùng cho mọi thứ

`Stopwatch` có thể đo thời gian thực (wall-clock) trong mã riêng, nhưng không tự nằm trong **Unity Profiler Timeline** theo hệ phân cấp mẫu của engine. `ProfilerMarker` phục vụ phân tích trong Profiler; khi cần đo thời gian tải mạng hoặc chờ người dùng, dùng **đồng hồ thời gian thực riêng** và ghi kết quả nghiệp vụ. Không giữ marker mở suốt vài giây chờ I/O.

## 3. Đọc CPU Usage trước khi thêm marker

Một workflow đo hợp lý:

1. Mở **Window → Analysis → Profiler** (vị trí menu tùy Unity version).
2. Chọn module **CPU Usage**, xem **Timeline** để biết frame/spike đến từ main thread, render thread hay worker.
3. Chọn **Hierarchy** để xem những nhóm sample có tổng thời gian cao và số lần được gọi.
4. Xác định khối còn mơ hồ: ví dụ nhiều `EnemyAI.Update` nhưng chưa biết phần nào tốn công.
5. Chỉ thêm marker vào **ranh giới công việc cần phân tách**.
6. Chụp lại cùng kịch bản và xem marker mới có giúp trả lời câu hỏi ban đầu không.

### Một số cột phải hiểu đúng

| Cột/khái niệm | Diễn giải |
| --- | --- |
| **Total Time** | Thời gian của sample, bao gồm thời gian con được tính trong phạm vi |
| **Self Time** | Phần thời gian của sample không được gán cho các child samples theo profiler |
| **Calls** | Số lượt marker xuất hiện trong phạm vi thống kê đã chọn, không phải số lượng enemy trong scene |
| **GC Alloc** | Allocation được ghi nhận bởi profiling, không phải toàn bộ memory sống của scene |
| **Frame time** | Thời gian của cả frame; bị ảnh hưởng CPU, GPU, VSync, chờ và các hệ khác |

Ví dụ một frame có `Gameplay.Frame` **Total 2,6 ms**, `Gameplay.EnemyScan` **1,7 ms**, `Gameplay.HUDRefresh` **0,4 ms**. Không cộng tất cả để kết luận gameplay tốn 4,7 ms vì các mẫu con có thể **đã nằm trong Total** của mẫu cha. Dùng **Self Time** và Timeline để tránh đếm hai lần.

**Cảnh báo về nguồn thời gian:** Profiler chủ yếu cho thấy đường CPU. Nếu frame bị chờ GPU hoặc VSync, giảm 1 ms của gameplay có thể chưa làm FPS thay đổi; vẫn cần phân biệt CPU-bound và GPU-bound.

## 4. Thiết kế cây marker theo hệ thống gameplay

Tên marker nên mô tả **một câu hỏi có thể hành động**. Ví dụ:

~~~text
Gameplay.Frame
├── Gameplay.Input.Process
├── Gameplay.EnemyScan
│   ├── Gameplay.EnemyScan.BroadPhase
│   └── Gameplay.EnemyScan.LineOfSight
├── Gameplay.Combat.Resolve
├── Gameplay.SpawnWave
└── Gameplay.HUDRefresh
~~~

### Quy tắc đặt tên

- Dùng **tiền tố ổn định theo tính năng**: `Gameplay.EnemyScan`, `Gameplay.Combat.Resolve`, `Gameplay.Inventory.Commit`.
- Dùng các marker cha/con ở mức có ý nghĩa; **không phân rã mọi câu lệnh C#**.
- Dùng tên tĩnh như `Gameplay.EnemyScan` thay vì tạo chuỗi `"Enemy_" + enemyId` cho từng instance.
- Không đưa **player ID, token, địa chỉ mạng hay dữ liệu cá nhân** vào tên marker.
- Nhóm các công việc theo chức năng và theo **thread** thực thi; đừng tạo tên mang hàm ý sai như `Gameplay.GPUCost` cho một scope thuần C#.
- Khi đổi tên marker, cập nhật dashboard/`ProfilerRecorder`/kịch bản benchmark dựa trên tên đó.

### Chọn phạm vi marker ban đầu

| Phạm vi | Nên đánh dấu? | Lý do |
| --- | --- | --- |
| Toàn bộ vòng `Gameplay.Update` | Có, một marker cha | Biết ngân sách logic tổng quát |
| Scan mục tiêu theo chu kỳ | Có | So với số lượng enemy và scan interval |
| Một lần tính sát thương | Có nếu có nghi vấn spike/số lượt gọi | Tìm combat callback lặp hoặc hitbox phức tạp |
| Tạo một đợt prefab | Có | Gắn spawn burst với spike CPU/GC |
| Cập nhật HUD khi state đổi | Có nếu UI cập nhật nhiều | Phân biệt logic và cập nhật Text/layout |
| Một phép cộng hai số | Thường không | Marker overhead và nhiễu lớn hơn giá trị đo |
| Mỗi enemy ID trong một vòng lặp lớn | Tránh lúc đầu | Làm Timeline quá dày và thêm overhead |

**Một marker tốt phải dẫn tới quyết định cụ thể.** Nếu marker `Gameplay.EnemyScan` tăng theo số enemy, ta có thể thử giảm tần suất scan, chia đợt theo frame, broadphase hoặc tối ưu cấu trúc dữ liệu.

## 5. API cơ bản: ProfilerMarker và AutoScope

Với các phiên bản Unity hiện đại có namespace `Unity.Profiling`, tạo **static readonly ProfilerMarker** để không khởi tạo marker hoặc dựng tên mới trong mỗi frame.

~~~csharp
using Unity.Profiling;
using UnityEngine;

public sealed class PlayerStatusSystem : MonoBehaviour
{
    private static readonly ProfilerMarker TickMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.PlayerStatus.Tick");

    private void Update()
    {
        using (TickMarker.Auto())
        {
            // Đo toàn bộ mã đồng bộ trong scope này.
            UpdateStatus();
        }
    }

    private void UpdateStatus()
    {
        // Logic thật của hệ trạng thái Player.
    }
}
~~~

### Vì sao dùng `using (Marker.Auto())`?

`Auto()` trả về một **scope có thể Dispose**. Khi rời khối `using`, sample kết thúc **kể cả khi có `return` hoặc exception**. Điều này giúp tránh mất cân bằng Begin/End và tạo marker kéo dài không đúng thời gian.

~~~csharp
private static readonly ProfilerMarker EvaluateMarker =
    new ProfilerMarker("Gameplay.Decision.Evaluate");

private bool CanAttack()
{
    using (EvaluateMarker.Auto())
    {
        if (!hasTarget)
            return false;

        return inRange && !isStunned;
    }
}
~~~

**Cần nhớ:** đây là vùng đo **đồng bộ**. Không giữ một scope mở xuyên qua `yield return` hoặc `await` chỉ để đo “thời gian từ bắt đầu tới hoàn thành”; công việc có thể bị tách thành nhiều frame, thread hoặc chờ network. Phần đó cần các marker cho từng giai đoạn và đồng hồ thời gian thực riêng.

## 6. Ví dụ hoàn chỉnh: gắn marker vào một gameplay loop

Ta tạo một component đo ba giai đoạn riêng: **khung Update**, **quét các enemy gần Player theo chu kỳ** và **cập nhật HUD khi dữ liệu thay đổi**. Khi có damage, marker riêng đo phần xử lý sát thương.

### GameplayProfilingProbe.cs

~~~csharp
using System;
using TMPro;
using Unity.Profiling;
using UnityEngine;

public sealed class GameplayProfilingProbe : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private Transform[] enemyTargets =
        Array.Empty<Transform>();
    [SerializeField] private TMP_Text hudText;

    [SerializeField, Min(1)] private int maxHp = 5;
    [SerializeField, Min(0.02f)] private float scanInterval = 0.2f;
    [SerializeField, Min(0f)] private float scanRadius = 12f;

    private static readonly ProfilerMarker FrameMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.Frame");

    private static readonly ProfilerMarker EnemyScanMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.EnemyScan");

    private static readonly ProfilerMarker DamageMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.DamageResolve");

    private static readonly ProfilerMarker HudMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.HUDRefresh");

    private float scanElapsed;
    private int hp;
    private int nearbyTargets;
    private bool hudDirty;

    private void Awake()
    {
        hp = Mathf.Max(1, maxHp);
        hudDirty = true;
    }

    private void Update()
    {
        using (FrameMarker.Auto())
        {
            scanElapsed += Time.deltaTime;

            if (scanElapsed >= scanInterval)
            {
                scanElapsed -= scanInterval;
                ScanTargets();
            }

            if (hudDirty)
                RefreshHud();
        }
    }

    private void ScanTargets()
    {
        using (EnemyScanMarker.Auto())
        {
            Vector3 origin = player != null
                ? player.position : transform.position;

            float radiusSquared = scanRadius * scanRadius;
            int found = 0;

            if (enemyTargets != null)
            {
                for (int i = 0; i < enemyTargets.Length; i++)
                {
                    Transform candidate = enemyTargets[i];

                    if (candidate == null)
                        continue;

                    Vector3 delta =
                        candidate.position - origin;

                    if (delta.sqrMagnitude <= radiusSquared)
                        found++;
                }
            }

            if (found != nearbyTargets)
            {
                nearbyTargets = found;
                hudDirty = true;
            }
        }
    }

    // Do hệ combat gọi khi đã có yêu cầu damage hợp lệ.
    public void ApplyDamage(int amount)
    {
        using (DamageMarker.Auto())
        {
            if (amount <= 0 || hp <= 0)
                return;

            hp = Mathf.Max(0, hp - amount);
            hudDirty = true;
        }
    }

    private void RefreshHud()
    {
        using (HudMarker.Auto())
        {
            if (hudText != null)
                hudText.text =
                    $"HP: {hp} | Địch ở gần: {nearbyTargets}";

            hudDirty = false;
        }
    }
}
~~~

### Cấu hình và đọc kết quả

1. Tạo GameObject `GameplayProbe`, gắn `GameplayProfilingProbe`, gán Player, array các Transform enemy và TMP_Text nếu cần hiển thị.
2. Ban đầu dùng **100 enemy**, `scanInterval = 0.2` giây, `scanRadius = 12` mét. Chạy Player build có profiler.
3. Chọn frame bình thường; `Gameplay.Frame` xuất hiện mỗi lần component Update.
4. `Gameplay.EnemyScan` xuất hiện **khi đến hạn quét**, không phải mọi frame. Nếu game chạy 60 FPS, kỳ vọng xấp xỉ 5 lượt quét/giây ở interval 0,2 s; tần suất thực có sai lệch khi frame time thay đổi.
5. `Gameplay.HUDRefresh` chỉ xuất hiện khi dữ liệu hiển thị thay đổi; không nên có chi phí dựng text mọi frame.
6. Gọi `ApplyDamage(1)` từ một nút/hitbox test; `Gameplay.DamageResolve` xuất hiện trong call stack của caller, có thể **không là con của `Gameplay.Frame`** nếu sự kiện đến từ physics callback.
7. Tăng array lên 500 enemy rồi 1.000 enemy, giữ camera/device tương đương, so thời gian của `Gameplay.EnemyScan`.

**Giới hạn cố ý:** phép quét này chỉ đếm **Transform trong bán kính**, không xét tầm nhìn bị tường che, NavMesh hay AI thực. Đây là ví dụ đo CPU quét danh sách, **không phải giải pháp hoàn chỉnh để tìm mục tiêu**. Trong game thực, thêm `Physics.OverlapSphereNonAlloc`, spatial partition, LOS raycast hoặc AI decision logic vào các marker tương ứng và chú ý duplicate colliders, buffer capacity.

### Vì sao dùng `sqrMagnitude`?

Để so khoảng cách với bán kính, không cần tính căn bậc hai bằng `Vector3.Distance`. Điều đó có thể giảm chi phí trong vòng lặp nhiều phần tử. Nhưng **không suy kết quả tối ưu chỉ từ việc thay công thức**: đo trên đúng số lượng enemy và thiết bị, vì bottleneck có thể là truy cập Transform hoặc cách tổ chức scene.

## 7. Đặt marker tại nơi spawn, combat và physics query

Hệ gameplay thường có những spike **không xuất hiện mỗi frame**: spawn một đợt enemy, áp sát thương diện rộng, kích hoạt collider hoặc khởi tạo prefab.

### Đo một lần spawn

~~~csharp
using Unity.Profiling;
using UnityEngine;

public sealed class EnemyWaveSpawner : MonoBehaviour
{
    [SerializeField] private GameObject enemyPrefab;
    [SerializeField] private Transform spawnRoot;

    private static readonly ProfilerMarker SpawnMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.SpawnWave");

    public void SpawnWave(int count)
    {
        if (enemyPrefab == null || count <= 0)
            return;

        using (SpawnMarker.Auto())
        {
            for (int i = 0; i < count; i++)
                Instantiate(
                    enemyPrefab, transform.position,
                    Quaternion.identity, spawnRoot);
        }
    }
}
~~~

Một spike lớn trong `Gameplay.SpawnWave` có thể do Instantiate, Awake/OnEnable của prefab, physics/Animator setup hoặc các allocations liên quan. **Marker đo cả khối đồng bộ**, không tự cho biết phần bên trong nào tốn nhất. Nếu muốn phân rã, thêm marker ở những giai đoạn thực sự có ý nghĩa, hoặc mở Timeline để xem child samples đã có.

**Thử nghiệm quan trọng:** đo một lượt **cold spawn** và các lượt lặp đã warm-up riêng. Đừng lấy chi phí đầu tiên do shader loading/asset initialization làm đại diện mọi lần spawn. Khi thử object pool, giữ cùng số enemy và phân biệt **prewarm cost** với **spawn runtime cost**.

### Marker quanh physics query

~~~csharp
private static readonly ProfilerMarker QueryMarker =
    new ProfilerMarker("Gameplay.Targeting.PhysicsQuery");

private int QueryNearby(
    Vector3 position, float radius,
    Collider[] results, LayerMask mask)
{
    using (QueryMarker.Auto())
    {
        return Physics.OverlapSphereNonAlloc(
            position, radius, results, mask,
            QueryTriggerInteraction.Ignore);
    }
}
~~~

`OverlapSphereNonAlloc` tránh cấp phát mảng mới mỗi lần truy vấn, nhưng nếu số collider vượt **capacity của results**, dữ liệu có thể bị cắt. Marker không thay việc kiểm tra kết quả hoặc thiết kế thuật toán tìm mục tiêu. Dùng `ProfilerMarker` để đo query callback **không bao trọn chi phí mô phỏng Physics Engine** của toàn frame; phần đó nằm ở các samples khác.

### Đặt quanh combat transaction

Marker `Gameplay.Combat.Resolve` nên bao trọn **kiểm tra damage, trừ HP và phát sự kiện gameplay**, rồi có thể tách `Gameplay.Combat.Feedback` nếu muốn xem UI/VFX callbacks làm tăng thời gian bao nhiêu. Tránh đổ mọi thứ vào một marker `Gameplay.OnHit` duy nhất nếu cần trả lời “combat logic hay presentation đang tốn CPU?”.

## 8. Scope lồng nhau và cách đọc Total/Self

Giả sử mã:

~~~csharp
using (FrameMarker.Auto())
{
    MovePlayer();  // không có marker riêng

    using (EnemyScanMarker.Auto())
    {
        ScanTargets();
    }

    using (HudMarker.Auto())
    {
        RefreshHud();
    }
}
~~~

Nếu `Gameplay.Frame` total 2,0 ms, `Gameplay.EnemyScan` 1,3 ms và `Gameplay.HUDRefresh` 0,2 ms thì **Self Time của Frame** còn lại xấp xỉ 0,5 ms trong cách quan sát đơn giản. Chi phí tự thân của marker và các native child samples có thể làm số đo thực không khớp đúng phép trừ làm tròn.

| Chỉ số | Giá trị minh họa | Cách hiểu |
| --- | ---: | --- |
| `Gameplay.Frame` Total | 2,0 ms | Bao gồm phần scan và HUD bên trong |
| `Gameplay.EnemyScan` Total | 1,3 ms | Phần quét danh sách |
| `Gameplay.HUDRefresh` Total | 0,2 ms | Phần cập nhật nhãn |
| `Gameplay.Frame` Self | ~0,5 ms | Các công việc còn lại không nằm trong child samples |

**Đây là ví dụ số học, không phải dữ liệu đo từ Unity.** Không cộng ba số Total thành 3,5 ms; đó là đếm chồng thời gian.

### Calls không phải frames

Nếu `Gameplay.DamageResolve` được gọi **20 lần trong một frame** do vụ nổ lan, Hierarchy có thể ghi nhiều Calls. Total cao có thể xuất phát từ:

- Mỗi damage operation chậm hơn trước.
- **Số lần gọi nhiều hơn** dù một lần vẫn rất nhanh.
- Vừa tăng số Calls vừa tăng cost/call.

Do đó, khi so tối ưu, lưu cả **Total time và Calls**. Nếu Total giảm vì tình huống chỉ còn 5 enemy, đó không chứng minh thuật toán đã tốt hơn.

## 9. API cũ BeginSample/EndSample và cách tránh scope lỗi

Một số dự án Unity có code cũ sử dụng `UnityEngine.Profiling.Profiler.BeginSample` và `EndSample`:

~~~csharp
using UnityEngine.Profiling;

private void EvaluateWave()
{
    Profiler.BeginSample("Gameplay.EvaluateWave");
    try
    {
        // Đo công việc đồng bộ tại đây.
        EvaluateWaveContents();
    }
    finally
    {
        Profiler.EndSample();
    }
}
~~~

Dùng `try/finally` để **EndSample luôn được gọi**, kể cả khi exception. Với Unity version hỗ trợ, `ProfilerMarker.Auto()` thường ngắn gọn, dễ dùng và thuận tiện cho việc đặt tên tĩnh.

**Những lỗi cần tránh:**

- `BeginSample` rồi `return` trước `EndSample`.
- Đặt sample ở thread A nhưng kết thúc ở thread B.
- Lồng mở/đóng sai thứ tự hoặc dùng một marker scope đi qua `yield return`.
- Tạo tên bằng string interpolation theo từng frame hoặc enemy ID.
- Bật Deep Profiling cùng hàng trăm custom markers và coi số đo là thời gian của bản release.

Khi có code cũ chưa chuyển, không cần thay đồng loạt chỉ vì API mới tồn tại; hãy dùng một cách nhất quán và kiểm tra version compatibility của dự án.

## 10. Coroutine, async/await và các Jobs không nằm gọn trong một marker

### Coroutine

Sai về ý nghĩa thời gian khi giữ một marker kéo qua `yield`:

~~~csharp
// KHÔNG KHUYẾN NGHỊ: scope trải qua nhiều frame.
private IEnumerator LoadEnemiesWrong()
{
    using (LoadMarker.Auto())
    {
        PrepareData();
        yield return null;
        InstantiateEnemies();
    }
}
~~~

Thay bằng **mỗi giai đoạn một marker**:

~~~csharp
private static readonly ProfilerMarker PrepareMarker =
    new ProfilerMarker("Gameplay.Wave.Prepare");
private static readonly ProfilerMarker InstantiateMarker =
    new ProfilerMarker("Gameplay.Wave.Instantiate");

private IEnumerator LoadEnemies()
{
    using (PrepareMarker.Auto())
    {
        PrepareData();
    }

    yield return null;

    using (InstantiateMarker.Auto())
    {
        InstantiateEnemies();
    }
}
~~~

Marker phản ánh **CPU mỗi giai đoạn**. Muốn biết người chơi đợi tổng bao lâu từ khi bắt đầu tới khi level hiển thị, đo **elapsed real time** riêng từ start tới completion và ghi cùng bối cảnh, không lấy hai marker làm đồng hồ chờ frame.

### Async/await

`await` có thể trả quyền điều khiển và tiếp tục sau, thậm chí trên thread khác tùy ngữ cảnh. Không mở một marker trước `await` rồi Dispose sau `await` để lấy “network duration”; điều đó có thể làm sample kéo qua khoảng không làm việc hoặc sai thread.

~~~csharp
using (RequestPrepareMarker.Auto())
{
    BuildRequestPayload();
}

await gateway.SendAsync(token);

using (ResultApplyMarker.Auto())
{
    ApplyResponseToGameplayModel();
}
~~~

Trong Unity, chỉ gọi APIs của GameObject/Transform trên **main thread** thích hợp. Một gateway Task không bảo đảm continuation luôn ở main thread nếu code tự thay synchronization context hoặc dùng `ConfigureAwait(false)`; cần chuyển dữ liệu về main thread theo policy của dự án.

### Jobs/Burst

Marker đặt quanh lệnh `job.Schedule()` thường đo **chi phí schedule**, không tự động đo toàn bộ thời gian job thực thi trên worker. Marker quanh `handle.Complete()` có thể đo **thời gian chờ**; không đồng nghĩa đó là chi phí compute thuần của job.

Dùng **CPU Timeline/Jobs-related profiling** theo Unity version để xem worker threads và job execution. Khi muốn profile mã Burst/Job bên trong, kiểm tra API được phép trong Burst, Native Profiler và khả năng instrumentation của phiên bản; không đưa các lệnh Unity main-thread APIs vào job chỉ để có tên marker.

## 11. ProfilerRecorder: đo tự động khi phiên bản hỗ trợ

`ProfilerRecorder` có thể đọc một số profiler counters và markers trong thời gian chạy, hữu ích khi muốn ghi số liệu vào một bài benchmark hoặc automation. Nó **không thay thế quan sát Timeline**, và khả năng lấy dữ liệu phụ thuộc **Unity version, build options, category, marker name và profiling support**.

### GameplayMarkerRecorder.cs

~~~csharp
using Unity.Profiling;
using UnityEngine;

public sealed class GameplayMarkerRecorder : MonoBehaviour
{
    private ProfilerRecorder scanRecorder;

    private void OnEnable()
    {
        scanRecorder = ProfilerRecorder.StartNew(
            ProfilerCategory.Scripts,
            "Gameplay.EnemyScan",
            128);
    }

    private void OnDisable()
    {
        if (scanRecorder.Valid)
            scanRecorder.Dispose();
    }

    // Gọi từ công cụ test/report, không log trong mỗi Update.
    public bool TryGetLatestMilliseconds(out double milliseconds)
    {
        milliseconds = 0;

        if (!scanRecorder.Valid || scanRecorder.Count <= 0)
            return false;

        // Với time-based recorder samples, giá trị thường
        // biểu diễn nanosecond. Kiểm tra unit trong version.
        milliseconds = scanRecorder.LastValue / 1_000_000.0;
        return true;
    }
}
~~~

### Cách diễn giải thận trọng

- Recorder tìm marker theo **category và tên**; nếu đổi tên `Gameplay.EnemyScan` hoặc đánh dấu ở category khác, recorder có thể không thấy dữ liệu.
- `LastValue` là **mẫu gần nhất** theo cách recorder hoạt động; không tự coi nó là tổng thời gian mọi calls trong frame, p95 hay thời gian cập nhật 1 giây.
- Tùy loại sample/version, **đơn vị và tùy chọn tổng hợp** cần kiểm tra. Phép đổi `/1_000_000` trong ví dụ dành cho **giá trị thời gian theo nanosecond**, không áp vào byte count hoặc counter Count.
- `Count = 0` có thể chỉ là chưa có marker nào được ghi, category không được thu, hoặc profiling bị tắt; không tự gán nghĩa “scan mất 0 ms”.
- Gọi `Dispose()` theo vòng đời của component; giữ recorder lâu dài làm tốn buffer và overhead quan sát.
- Nếu cần **thống kê p95/p99**, thu một tập mẫu hợp lệ có xác định số frame/thời gian, loại warm-up và tính percentile rõ ràng. Không đọc một `LastValue` rồi kết luận hệ đạt mục tiêu.

**Bẫy:** ProfilerRecorder tự ghi số liệu không đảm bảo dữ liệu tồn tại trong release build khi profiler instrumentation bị vô hiệu hóa. Hãy kiểm tra flag và build thực, không dựa vào recorder để quyết định luật gameplay hoặc chống gian lận.

## 12. Marker thời gian khác counter số lượng và GC

Một marker dạng duration trả lời “đoạn này mất bao nhiêu CPU time”, nhưng có thể thiếu **bối cảnh khối lượng công việc**. Ví dụ ScanMarker mất 1 ms khi có 50 enemy và 2 ms khi có 500 enemy; cần biết **dữ liệu đầu vào thực**.

Có thể thêm counters theo phiên bản Unity như `ProfilerCounterValue<T>` để ghi số lượng enemy sống, số đường raycast, số projectile đang active hoặc số request gameplay. Các API counter/`ProfilerMarkerDataUnit`/flush options thay đổi theo Unity version; hãy xác nhận trước khi dùng trong dự án.

| Dữ liệu | Cách theo dõi | Lưu ý |
| --- | --- | --- |
| Thời gian quét enemy | `ProfilerMarker` | Số call, scope theo thread |
| Số enemy hoạt động | Gameplay counter | Tránh đếm collider như enemy |
| Số lần raycast/frame | Counter hoặc thống kê do hệ sở hữu | Không suy từ số object có Collider |
| Số damage events/frame | Counter | Phân biệt hit detected và damage accepted |
| GC Alloc | CPU/Memory Profiler | Có thể nằm trong UI string, LINQ, logging hoặc callbacks |
| Frame time | CPU/GPU frame metrics | Không cộng dồn nhiều marker lồng nhau |

Ví dụ HUD cập nhật text bằng interpolation trong `Gameplay.HUDRefresh` có thể tạo string allocation. Marker thời gian chỉ nói **mất bao lâu**; cột GC Alloc cho biết vấn đề cấp phát, nhưng memory giữ lâu bởi texture/prefab lại cần công cụ memory riêng.

**Không thêm profiler counter bằng cách tạo List/Dictionary/chuỗi mới trong mỗi frame** nếu cách thu thập của bạn tốn hơn thao tác cần đo.

## 13. Profile trong Editor và Development Player khác nhau

Profiling trong Editor tiện để gỡ lỗi, nhưng Editor có overhead của Play Mode, Inspector, Scene view, domain reload, editor scripting và các thao tác debug. Với ngân sách phát hành, cần đo trên **Player build của đúng thiết bị**.

### Workflow đề xuất

1. Tạo scene benchmark có kịch bản gameplay có thể tái lập.
2. Đảm bảo các marker được đặt ở những phase cần đo.
3. Chạy thử Editor để xác nhận tên marker xuất hiện đúng trong **CPU Usage → Timeline/Hierarchy**.
4. Build **Development Build** và bật hỗ trợ kết nối Profiler/Autoconnect Profiler theo phiên bản.
5. Chạy trong Player tại resolution, quality tier, render pipeline và targetFrameRate giống môi trường mong đợi.
6. Warm up trước khi ghi mẫu: để qua khởi tạo prefab, shader/asset loading và JIT nếu có.
7. Ghi một đoạn ổn định, sau đó gây tình huống nặng (spawn wave, explosion, enemy AI).
8. Dừng capture rồi so **marker duration, call counts, GC và CPU/GPU frame time**.
9. Nếu nghi profiler gây overhead, đo thêm build/cấu hình profiling thấp hơn để đối chiếu; không xem thời gian Development Build là số tuyệt đối của release.

### Lưu metadata cho mỗi lần đo

| Trường | Ví dụ minh họa |
| --- | --- |
| Unity Editor/Player | Phiên bản đang sử dụng, backend Mono/IL2CPP |
| Render pipeline | Built-in / URP / HDRP và package version |
| Device/OS | Loại CPU/GPU, RAM, thermal state |
| Quality/resolution | Preset, 1920×1080 hoặc target mobile |
| Số enemy | 100, 500, 1.000 |
| Scan interval | 0,2 s hoặc 0,05 s |
| VSync/FPS cap | Ghi rõ, vì có thể tạo wait samples |
| Build/profile options | Development Build, Autoconnect, Deep Profiling có bật không |
| Thời gian lấy mẫu | Warm-up bao lâu, capture bao nhiêu frame |

Không đổi số enemy, màn hình và chế độ render đồng thời rồi kết luận riêng một thay đổi về thuật toán giúp giảm CPU. Cần **thử A/B có kiểm soát**.

## 14. Từ marker đến quyết định tối ưu: đo A/B đúng cách

Giả sử một màn thử có 500 Transform enemy. Marker `Gameplay.EnemyScan` trong bản đầu quét mọi frame; bản sau quét mỗi 0,2 giây. Ta quan sát:

| Chỉ số, dữ liệu **giả định** | A: Scan mỗi frame | B: Scan mỗi 0,2 giây |
| --- | ---: | ---: |
| Enemy trong scene | 500 | 500 |
| Tần suất scan ở 60 FPS | ~60 lần/s | ~5 lần/s |
| CPU time một lần scan | 0,25 ms | 0,25 ms |
| CPU tính trung bình do scan mỗi giây | ~15 ms/s | ~1,25 ms/s |
| Độ trễ cập nhật kết quả scan | Nhỏ hơn | Có thể tới ~0,2 s |
| Chất lượng gameplay | Theo phản hồi người chơi | Cần kiểm tra phản ứng AI |

**Số liệu hoàn toàn giả định**, chỉ minh họa đánh đổi. **Giảm tần suất** có thể giảm tổng CPU, nhưng cũng làm AI phản ứng chậm hơn; cần xác nhận thiết kế gameplay cho phép.

### Đừng chỉ đo trung bình

- **Median/p50** cho cảm giác frame thông thường.
- **p95/p99 và max** giúp nhận diện frame spikes, quan trọng với cảm giác giật.
- **Số Calls** giúp phân biệt một thuật toán nhanh hơn với việc ít việc hơn.
- **Tổng CPU frame time và GPU frame time** để xem tối ưu có tác dụng đến hiệu năng toàn game.
- **GC Alloc và Memory** để phát hiện tối ưu CPU làm tăng allocations hoặc bộ nhớ.
- **Độ chính xác gameplay** để đảm bảo không “tối ưu” bằng cách bỏ những phép kiểm tra quan trọng.

Một mục tiêu 60 FPS có khoảng **16,67 ms/frame** và 30 FPS khoảng **33,33 ms/frame**, nhưng không phải toàn bộ ngân sách dành cho gameplay: rendering, physics, audio, UI và jobs còn chiếm phần riêng. Nhóm gameplay nên có **ngân sách con** do đội game đặt theo thiết bị.

## 15. Những lỗi phổ biến khi tự thêm Profiler Marker

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
| --- | --- | --- |
| Marker không xuất hiện | Mã không chạy, tên/category sai, profiler chưa thu | Đặt điểm dừng/test scenario, xem Timeline và tùy chọn profiler |
| `Gameplay.EnemyScan` thỉnh thoảng mất | Scan theo interval, không chạy mỗi frame | Xem nhiều frames, đối chiếu `scanInterval` |
| Marker luôn 0 hoặc rất nhỏ | Công việc quá nhẹ, sampling/độ phân giải, profiler bị tắt | Tăng workload, xác minh capture/build settings |
| Total time lớn nhưng Self time thấp | Có nhiều child samples | Đọc cây Hierarchy, không cộng Total chồng |
| Calls tăng đột biến | Callback trùng, nhiều enemy hoặc cùng event nhiều lần | Đếm input nghiệp vụ, kiểm tra event lifecycle |
| `Gameplay.SpawnWave` spike lớn lần đầu | Warm-up, Awake/OnEnable, asset/shader setup | So cold/warm và Object Pool |
| Marker có thời gian chờ dài | Scope bao quanh `await`/`yield`/blocking operation | Chia các giai đoạn, đo latency riêng |
| Schedule marker thấp nhưng FPS vẫn tụt | Job chạy worker hoặc main thread chờ Complete | CPU Timeline/Jobs/WaitForJobGroup |
| CPU marker thấp nhưng GPU ms cao | Shader, fill-rate, draw calls/VFX | GPU Profiler/Frame Debugger |
| Editor chậm hơn Player nhiều | Editor/Deep Profiling overhead | Development Player và profile options |
| Marker gây tụt FPS khi số lượng lớn | Đặt trong mỗi entity/tên động, quá nhiều samples | Gom marker theo batch/stage |
| GC tăng sau khi thêm đo | Logging/string interpolation/counter code trong hot path | Profiler GC Alloc và so với instrumentation off |
| Dashboard số liệu lạ | Đổi tên marker/unit/ProfilerRecorder LastValue semantics | Kiểm tra category, unit và cách aggregation |
| Tối ưu xong FPS không đổi | Đang GPU-bound/VSync-bound | So CPU/GPU frame metrics và wait samples |

### Gỡ lỗi theo thứ tự

1. **Xác minh marker chạy thật:** trace phải xuất hiện trong frame có workload tương ứng.
2. **Xác minh đúng luồng/cây mẫu:** đồng bộ, coroutine, job, async và thread không bị đo như một scope.
3. **Đọc thời gian cùng Calls và khối lượng công việc:** không so một frame ít enemy với một frame nhiều enemy.
4. **Phân biệt CPU/GPU/GC:** không dùng một marker để kết luận mọi tài nguyên.
5. **So A/B có warm-up:** cùng build, device, scene, resolution, chất lượng và input.
6. **Đánh giá tác động lên gameplay:** scan ít hơn có làm enemy nhìn thấy người chơi chậm không?

## 16. Bài thực hành: tìm chi phí CPU trong một đợt 300 enemy

**Bối cảnh:** dựng scene Unity 3D có Player, 300 enemy prefab đơn giản, một HUD hiển thị HP và số enemy gần Player, một nút gọi đợt spawn, một hệ combat gây 20 damage events trong một khoảng ngắn. Mục tiêu là xác định phần **quét mục tiêu, spawn, combat hay HUD** đang tạo CPU spike.

### Dữ kiện

| Hạng mục | Điều kiện |
| --- | --- |
| Player | 1 Transform có thể di chuyển |
| Enemy | 300 ở bài test chính; thử thêm 100 và 600 |
| Scan radius | 12 m |
| Scan interval | 0,2 s, thử so với 0,05 s |
| HUD | HP và số enemy trong bán kính |
| Damage | 20 calls đến `ApplyDamage` hoặc combat handler thật |
| Spawn | 100 prefab trong một batch thử |
| Marker | `Gameplay.Frame`, `Gameplay.EnemyScan`, `Gameplay.SpawnWave`, `Gameplay.DamageResolve`, `Gameplay.HUDRefresh` |
| Build | Development Player với Unity Profiler |
| Kết quả | Marker duration, Calls, GC, p50/p95/max, frame time |

### Phần A — Gắn marker

1. Tạo `GameplayProfilingProbe`, gán Player, danh sách các enemy và optional TMP_Text.
2. Tạo `EnemyWaveSpawner` có `Gameplay.SpawnWave`, gọi spawn 100 enemy trong một action test.
3. Trong combat controller, dùng `Gameplay.DamageResolve` hoặc gọi `ApplyDamage` theo đường xử lý thực; tránh tự tạo damage vô hạn ở mỗi Update.
4. Nếu gameplay dùng Physics query, đặt `Gameplay.Targeting.PhysicsQuery` riêng bên trong giai đoạn scan.
5. Chạy Editor và mở CPU Usage Timeline. Xác nhận tên marker xuất hiện đúng và phạm vi cha/con phù hợp.

### Phần B — Lấy số liệu

6. Chạy Development Player trên thiết bị đích; giữ nguyên camera, quality tier và resolution.
7. Warm up 10–20 giây **theo bài tập**, sau đó capture khoảng 300–600 frames ổn định. Những số này là gợi ý kiểm thử, không phải chuẩn của Unity.
8. Với 100, 300 rồi 600 enemy, ghi thời gian `Gameplay.EnemyScan` và số Calls; không thay scan interval cùng lúc.
9. Giữ 300 enemy, đổi interval 0,2 s sang 0,05 s. So tổng CPU/time và độ trễ phát hiện mục tiêu.
10. Gây spawn 100 enemy cùng một frame; đo cold spawn và warm spawn/object pool nếu đã tích hợp.
11. Gửi 20 damage events; ghi Calls và đo xem thời gian combat tăng do xử lý HP hay callbacks VFX/HUD.
12. Đo frame có HUD thay đổi và frame không thay đổi; xác nhận `Gameplay.HUDRefresh` không chạy khi không có dữ liệu mới.

### Phần C — Đánh giá

13. So CPU Timeline, GC Alloc, memory và GPU frame time để xác định bottleneck thật.
14. Thử **một** thay đổi: giảm tần suất scan, batch query, dùng object pool hoặc chỉ update HUD khi dirty.
15. Chạy lại cùng điều kiện, so median/p95 và ghi kết quả gameplay có bị suy giảm hay không.
16. Nếu dùng `ProfilerRecorder`, tạo bảng sample bằng công cụ benchmark nhưng **xác minh đơn vị và thời gian lấy mẫu**, không lấy LastValue làm p95.

### Bảng báo cáo (tự điền)

| Ca | Enemy | Interval | Scan Calls/s | Scan ms/call | Gameplay CPU p95 | GC Alloc/frame | Nhận xét |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A | 100 | 0,2 s | … | … | … | … | … |
| B | 300 | 0,2 s | … | … | … | … | … |
| C | 600 | 0,2 s | … | … | … | … | … |
| D | 300 | 0,05 s | … | … | … | … | … |
| E | 300 + SpawnWave | 0,2 s | … | … | … | … | … |

**Đây là mẫu bảng đo, không phải kết quả benchmark có sẵn.** Cần điền bằng dữ liệu trên thiết bị/build của chính dự án.

### Tiêu chí nghiệm thu

- Các marker xuất hiện ở đúng work stages.
- Có thể chỉ ra **scope nào tốn CPU**, scope nào chỉ gọi nhiều lần, và chi phí nào không nằm trong marker đang nhìn.
- Không cộng chồng Total times của marker cha và marker con.
- Tìm được ít nhất một phép thử A/B có **đơn biến** và cùng khối lượng gameplay.
- Có kiểm tra CPU/GPU bound và GC, không kết luận chỉ từ FPS.
- Tối ưu không làm sai AI, combat, spawn hoặc HUD.
- Báo cáo ghi **Unity version, Player/device, build/profiling settings** và kịch bản tái lập.

## 17. Câu hỏi ôn tập

1. ProfilerMarker giúp trả lời câu hỏi gì mà một con số FPS trung bình không trả lời được?
2. Vì sao nên tạo marker dạng `static readonly` thay vì tạo tên động trong mỗi Update?
3. `ProfilerMarker.Auto()` khác một cặp Begin/End không có finally ở điểm nào?
4. Total Time và Self Time khác nhau ra sao khi marker lồng nhau?
5. Vì sao không cộng Total của `Gameplay.Frame` với Total của `Gameplay.EnemyScan`?
6. Marker `Gameplay.DamageResolve` có thể xuất hiện ở đâu nếu damage được giải quyết trong physics callback?
7. Một marker có Calls tăng nhưng ms/call không tăng nói lên điều gì?
8. Tại sao không nên giữ marker AutoScope qua `yield return` hoặc `await`?
9. Marker quanh `job.Schedule()` đo gì và không đo gì?
10. Vì sao `ProfilerRecorder.LastValue` không tự động bằng p95 của 300 frames?
11. Một timer dùng nanoseconds có thể chuyển sang milliseconds theo phép đổi nào?
12. Vì sao giảm thời gian CPU của enemy scan chưa chắc làm FPS tăng nếu game đang GPU-bound?
13. Khi nào dùng custom counter số enemy thay vì ProfilerMarker thời gian?
14. Lý do nào khiến đo trong Editor khác đo trong Player build?
15. Vì sao Deep Profiling có thể làm kết quả thời gian khác release?
16. Khi chỉ nhìn vào một frame có spawn 100 enemy, vì sao cần phân biệt cold và warm?
17. Nếu `Gameplay.HUDRefresh` tạo GC Alloc, bạn sẽ kiểm tra code nào đầu tiên?
18. Khi thay scan interval từ 0,2 s sang 0,05 s, ngoài CPU còn phải xác minh tác động gameplay nào?

**Kết luận:** Thêm Profiler Marker vào những **ranh giới gameplay có ý nghĩa** – quét enemy, xử lý damage, spawn wave, cập nhật HUD – giúp chuyển câu hỏi “game chậm ở đâu?” thành dữ liệu có thể đối chiếu trên CPU Timeline/Hierarchy. Dùng marker tĩnh và scope đồng bộ, đọc Total/Self/Calls đúng cách, tách async/Jobs thành các giai đoạn và so với GPU/GC khi cần. Cuối cùng, đo A/B trên **Development Player của thiết bị đích** và chỉ chốt tối ưu khi vừa giảm chi phí thật vừa giữ đúng hành vi gameplay.

