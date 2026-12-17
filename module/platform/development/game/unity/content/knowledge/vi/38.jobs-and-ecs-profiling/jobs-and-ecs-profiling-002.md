# Đo thời gian xử lý và cấp phát của bản MonoBehaviour sau giai đoạn khởi động

> **Chương:** Đo hiệu năng Jobs và ECS  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject, prefab; lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Dựng một **baseline MonoBehaviour** có số lượng đối tượng, dữ liệu và hành vi cố định để so sánh với Jobs/ECS ở các bước tiếp theo.
2. Phân biệt **chi phí khởi động** (tạo GameObject, khởi tạo component và dữ liệu) với **chi phí ổn định mỗi frame** sau warm-up.
3. Đo **Main Thread CPU time**, vùng `BehaviourUpdate`/`MonoBehaviour.Update`, **GC Alloc**, P50/P95 và các spike bằng Unity Profiler; không nhầm allocation với memory retained.
4. Tổ chức khoảng đo, gắn marker khi cần, tránh **Deep Profile/Editor/Profiler overhead** làm sai kết luận.
5. Viết C# tạo một số lượng tác nhân xác định, cập nhật vị trí trong `Update` và cho biết khi nào hết warm-up.
6. Kiểm chứng bằng NUnit/Play Mode tests rằng dữ liệu và hành vi bản MonoBehaviour **đúng** trước khi tính toán lợi ích của Jobs/Burst/ECS.
7. Lập bảng đo nhiều lượt trên **player build và thiết bị đích**, sẵn sàng so sánh công bằng với phiên bản data-oriented về sau.

## 1. Vì sao phải đo MonoBehaviour **sau** khởi động?

Giả sử một scene có **2.048 tác nhân**, mỗi tác nhân dùng một `MonoBehaviour.Update()` đọc vận tốc và tăng vị trí `Transform`. Khi vào scene, Unity phải tạo GameObject, gắn component, khởi tạo đối tượng managed, đăng ký đối tượng vào engine, cấp phát dữ liệu và có thể tải prefab/asset. Những công việc đó thường không xảy ra với cùng tần suất trong các frame gameplay tiếp theo.

Nếu chụp Profiler ngay lúc mới vào scene rồi đối chiếu với phiên bản Jobs/ECS đã được làm nóng, bạn có thể nhầm **chi phí khởi động** thành **chi phí xử lý hàng frame**. Ngược lại, nếu chỉ so thời gian một phép cộng vectơ, bạn lại bỏ qua chi phí gọi `Update` và ghi `Transform` thực tế.

Chúng ta cần hai phép đo tách biệt:

| Giai đoạn | Tải công việc | Số liệu nên thu | Không nên kết luận |
| --- | --- | --- | --- |
| **Cold/startup** | `Instantiate`/`AddComponent`, `Awake`, `OnEnable`, `Start`, tải asset, tạo danh sách và tên đối tượng. | Thời gian tạo scene, GC Alloc, native memory, spike đầu phiên. | Đây là chi phí lặp ở mỗi frame ổn định. |
| **Warm-up** | Bắt đầu có đủ tác nhân, chạy nhiều frame, ổn định hệ render/physics/caches. | Quan sát nguồn spike, tiến trình async, FPS/thời gian đang ổn định dần. | Số frame ấm máy cố định chắc chắn đủ cho mọi thiết bị. |
| **Steady state** | Cùng số tác nhân thực hiện công việc lặp lại ở mỗi frame. | Main Thread P50/P95, CPU Timeline/Hierarchy, GC Alloc/frame, GPU/frame time. | Ít allocation nghĩa là ít CPU; FPS thấp chắc chắn do MonoBehaviour. |

**Phạm vi bài này:** đo bản **MonoBehaviour làm baseline**, không chuyển hệ thống sang Jobs/ECS. Khi so với Jobs, Burst hoặc ECS sau này, phải giữ chung **công thức, số tác nhân, dữ liệu, cách áp kết quả và điều kiện thiết bị** hoặc tách riêng chi phí chuyển đổi.

```mermaid
flowchart TD
    A[Load scene / tạo 2.048 tác nhân] --> B[Startup: có cấp phát và callback]
    B --> C[Warm-up: nhiều frame sau khi spawn xong]
    C --> D{Đã ổn định và không còn tải nền?}
    D -->|Chưa| C
    D -->|Rồi| E[Capture 300 frame ổn định]
    E --> F[Đọc CPU / GC Alloc / P50 / P95]
    F --> G[Kiểm thử correctness và lưu baseline]
    G --> H[So công bằng với Jobs/Burst/ECS về sau]
```

## 2. Xác định chính xác cái gì được đo

Một “frame” không phải một lời gọi `Update` duy nhất. Unity có nhiều phần việc: `PlayerLoop`, animation, physics, UI, render submission, audio, jobs, đồng bộ GPU và các hệ thống riêng của engine.

| Chỉ số | Ý nghĩa | Cách đọc thận trọng |
| --- | --- | --- |
| **CPU Main Thread time** | Thời gian/hoạt động trên luồng chính của mỗi frame theo Profiler. | Bao gồm nhiều phần ngoài `MonoBehaviour.Update`; có thể có chờ/synchronization. |
| **BehaviourUpdate / ScriptRunBehaviourUpdate** | Vùng PlayerLoop gọi các `Update` đang active. | Có thể gồm script khác; chọn call tree/marker con để phân biệt workload. |
| **Self Time** | Thời gian trực tiếp của sample, không tính child samples theo cách công cụ thống kê. | Không cộng Self và Total lẫn nhau; profiler thường hiển thị cả hai. |
| **Total Time** | Thời gian bao gồm các sample con theo cây call. | Dễ đếm trùng nếu cộng tổng của parent và child. |
| **GC Alloc** | Byte managed được cấp phát trong vùng đo/frame. | 0 B không có nghĩa không dùng RAM, không có native allocation hoặc không có GC collection. |
| **GC Collection spike** | Thời gian hoặc đợt thu gom managed memory. | Một frame không alloc vẫn có thể chịu GC từ các frame trước. |
| **CPU P50 / P95** | Trung vị và phân vị 95 của nhiều frame. | P95 phản ánh phần đuôi chậm; không phải frame chậm nhất. |
| **GPU frame time** | Thời gian xử lý đồ họa khi backend hỗ trợ đo. | CPU tối ưu chưa chắc tăng FPS nếu GPU đang chặn. |

Ở mục tiêu **60 FPS**, ngân sách một frame là \(1000/60\approx16{,}67\) ms. Với **30 FPS**, khoảng \(33{,}33\) ms. Đó là **ngân sách toàn frame**, không phải thời gian tối đa riêng của một `Update`.

### GC Alloc, heap size và tổng RAM khác nhau

- `GC Alloc = 1 KiB/frame` nói về **managed bytes mới được cấp phát**, không nói app đã giữ thêm vĩnh viễn 1 KiB RAM mỗi frame.
- Managed heap **reserved** có thể vẫn lớn dù dữ liệu không còn reachable vì allocator giữ vùng nhớ để dùng lại.
- `GameObject`, `Transform`, texture và nhiều cấu trúc engine còn có **native memory**; phần này không thể suy hết từ GC Alloc.
- Một thay đổi giảm GC Alloc nhưng cache ngày càng lớn có thể làm memory usage **tệ hơn**. Cần Memory Profiler và đo qua nhiều chu kỳ khi nghiên cứu retention.

**Câu hỏi đầu tiên:** game đang **CPU-bound, GPU-bound, chờ VSync** hay có spike tải asset/GC? Nếu chỉ nhìn FPS hoặc `GC Alloc` rồi suy toàn bộ nguyên nhân, một kế hoạch tối ưu Jobs/ECS có thể nhắm sai chỗ.

## 3. Thiết kế kịch bản baseline tái hiện được

Chúng ta dựng một **scene 3D hoặc 2D không cần renderer**, trong đó mỗi tác nhân là một GameObject có `Transform` và một `MonoBaselineAgent`. Không thêm SpriteRenderer, Collider, Animator, NavMeshAgent hoặc AudioSource trong lượt đo cơ sở: mục tiêu là tách **chi phí callback và Transform update** trước khi phân tích render/physics.

| Thuộc tính | Giá trị bài tập |
| --- | --- |
| Số tác nhân | **2.048 GameObject** active, mỗi cái có một `MonoBaselineAgent` enabled. |
| Dữ liệu ban đầu | `System.Random(2026)` tạo vị trí và vận tốc theo thuật toán ổn định trong bản C# demo. |
| Logic mỗi frame | `position = position + velocity × Time.deltaTime`. |
| Phạm vi phép toán | Một bước di chuyển theo vận tốc; **không** tính va chạm, culling, pathfinding. |
| Warm-up ban đầu | **120 frame** tính từ khi spawn hoàn tất; tiếp tục chờ nếu load/GC/hiệu ứng nền chưa ổn định. |
| Khoảng đo ổn định | **300 frame liên tiếp** có cùng số tác nhân và trạng thái scene. |
| Thiết bị | Ghi Unity version, platform/graphics API, script backend, quality, FPS cap, nhiệt độ và build options. |
| Biến thể tương lai | Jobs/ECS cần xử lý cùng số tác nhân, cùng bước thời gian và cùng chính sách xuất kết quả. |

**120 và 300 là dữ kiện thực hành**, không phải chuẩn bắt buộc cho mọi game. Sau 120 frame, scene demo có thể được xem là đủ ổn định vì không tải asset bất đồng bộ; với scene thật có Addressables, shader compilation hoặc spawn theo đợt, phải dùng thêm **điều kiện hệ thống đã sẵn sàng**.

### Đúng hành vi trước khi đo

Với vị trí \(\mathbf p=(2,3,0)\), vận tốc \(\mathbf v=(4,-2,0)\) world units/giây và \(\Delta t=0{,}25\) giây:

\[
\mathbf p_\text{mới}=\mathbf p+\mathbf v\Delta t=(3,\ 2{,}5,\ 0).
\]

Đây là phép tính **tuyến tính không xét vật cản**; khi chuyển sang Jobs/ECS, phải giữ hợp đồng này ở mọi chỉ số tác nhân. Khi đo runtime, `Time.deltaTime` thay đổi theo frame; **không** thay nó bằng hằng số 0,25 chỉ để làm FPS đẹp hơn.

## 4. C# — một tác nhân MonoBehaviour có hợp đồng rõ ràng

Tạo **`MonoBaselineAgent.cs`** trong runtime assembly. Mỗi instance có **một `Update`**, một vận tốc và một `Transform`; không dùng `new List`, `ToArray`, nối chuỗi hay `Debug.Log` trong đường nóng.

```csharp
using UnityEngine;

[DisallowMultipleComponent]
public sealed class MonoBaselineAgent : MonoBehaviour
{
    private Vector3 velocity;

    // Bộ đếm giúp test quan sát callback; chi phí tăng int
    // là một phần workload của baseline này.
    public int UpdateCalls { get; private set; }

    public void Initialize(Vector3 startPosition, Vector3 speed)
    {
        transform.position = startPosition;
        velocity = speed;
        UpdateCalls = 0;
    }

    // Công thức thuần để kiểm thử nhanh trong Edit Mode.
    public static Vector3 Advance(
        Vector3 current, Vector3 speed, float deltaTime)
    {
        return current + speed * deltaTime;
    }

    private void Update()
    {
        transform.position = Advance(
            transform.position, velocity, Time.deltaTime);
        UpdateCalls++;
    }
}
```

**Hợp đồng đo:** tất cả instance đều enabled, GameObject active, có cùng loại `Update` và được gọi theo PlayerLoop. Đây không phải bài toán có va chạm hoặc AI; nếu bật thêm SpriteRenderer/Animator cho các instance, hãy ghi thành **kịch bản khác** vì render/animation có thể làm CPU/GPU time đổi.

Việc đếm `UpdateCalls` tự nó tốn một ít CPU, vì vậy các phiên bản so sánh về sau phải xác định: **so hệ thống đầu-cuối** (cùng kết quả chức năng, không cần cùng mã đo phụ trợ), hay **so phần toán thuần** (bỏ chi phí hỗ trợ và đo riêng). Không tuyên bố toàn bộ chênh lệch là do Burst/ECS nếu hai kịch bản có lượng công việc khác nhau.

### Một phép tính tay

Với `startPosition=(2,3,0)`, `velocity=(4,-2,0)` và `deltaTime=0.25`, gọi:

```csharp
Vector3 next = MonoBaselineAgent.Advance(
    new Vector3(2f, 3f, 0f),
    new Vector3(4f, -2f, 0f),
    0.25f);
// next = (3, 2.5, 0)
```

Trong runtime, phương thức `Update` dùng `Time.deltaTime`; kết quả sau **120 frame** phụ thuộc thời gian thực tế giữa các frame, không thể lấy `120 × 0.25` nếu bạn không chạy mô phỏng với bước cố định.

## 5. C# — tạo 2.048 GameObject và chặn giai đoạn warm-up

Tạo **`MonoBaselineSpawner.cs`**. Để bảo đảm lượt chơi lặp lại cho cùng input, script dùng `System.Random` với seed cố định, **không** dùng `UnityEngine.Random` chung với gameplay.

```csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class MonoBaselineSpawner : MonoBehaviour
{
    [SerializeField, Min(1)] private int agentCount = 2048;
    [SerializeField, Min(0)] private int warmupFrames = 120;
    [SerializeField] private int randomSeed = 2026;

    private MonoBaselineAgent[] agents;
    private int spawnedAtFrame;

    public int SpawnedCount => agents == null ? 0 : agents.Length;
    public bool ReadyForCapture { get; private set; }

    // Có thể gọi từ fixture test TRƯỚC Start;
    // không thay kích thước workload giữa lúc đang đo.
    public void ConfigureBeforeStart(int count, int warmup)
    {
        if (agents != null)
            throw new InvalidOperationException(
                "Không thay cấu hình sau khi đã spawn.");

        agentCount = Mathf.Max(1, count);
        warmupFrames = Mathf.Max(0, warmup);
    }

    private void Start()
    {
        int count = Mathf.Max(1, agentCount);
        agents = new MonoBaselineAgent[count];
        var rng = new System.Random(randomSeed);

        for (int i = 0; i < count; i++)
        {
            GameObject go = new GameObject($"BaselineAgent_{i:D4}");
            go.transform.SetParent(transform, true);

            MonoBaselineAgent agent =
                go.AddComponent<MonoBaselineAgent>();

            float x = (float)(rng.NextDouble() * 100.0 - 50.0);
            float y = (float)(rng.NextDouble() * 100.0 - 50.0);
            float vx = (float)(rng.NextDouble() * 4.0 - 2.0);
            float vy = (float)(rng.NextDouble() * 4.0 - 2.0);

            agent.Initialize(
                new Vector3(x, y, 0f),
                new Vector3(vx, vy, 0f));
            agents[i] = agent;
        }

        spawnedAtFrame = Time.frameCount;
        ReadyForCapture = false;
    }

    private void Update()
    {
        if (agents == null || ReadyForCapture)
            return;

        if (Time.frameCount - spawnedAtFrame >= warmupFrames)
            ReadyForCapture = true;
    }
}
```

### Khởi tạo và dọn vòng đời

- Script này gắn các tác nhân làm **con của GameObject spawner**. Khi xóa GameObject spawner hoặc unload scene, Unity hủy các con theo hierarchy; không tạo một static list mới giữ reference của scene cũ.
- Nếu **chỉ disable riêng component `MonoBaselineSpawner`**, các GameObject con vẫn active và tiếp tục `Update`; đó **không phải thao tác kết thúc benchmark**. Để dừng tất cả, disable GameObject cha hoặc unload scene.
- `ConfigureBeforeStart` chỉ gọi trước lần `Start` đầu tiên, ví dụ trong test tạo spawner trên một GameObject mới rồi cấu hình ngay. Không đổi `agentCount`, warm-up hoặc seed giữa khoảng đo.
- Cờ `ReadyForCapture` chuyển true sau khi đủ số frame theo bài tập. **Nó không tự nhấn nút Record Profiler**, không tự kiểm tra shader compilation, GPU hoặc streaming; khi có tác vụ nền chưa hoàn tất, vẫn phải đợi scene thật sự ổn định.
- Tạo 2.048 tên GameObject bằng chuỗi và `new GameObject` gây **allocation lúc khởi động**; đây là chi phí có chủ đích để phân biệt với steady state. Vùng đo chính không có vòng lặp tạo đối tượng sau đó.

### Các bước chạy scene

1. Tạo scene mới với một GameObject rỗng `MonoBaselineRoot`, gắn `MonoBaselineSpawner`. Đặt `agentCount = 2048`, `warmupFrames = 120`, `randomSeed = 2026`.
2. Không cần gán `Renderer`, collider hoặc prefab có hiệu ứng; giữ workload gồm **một component `MonoBaselineAgent` + `Transform`** cho mỗi tác nhân.
3. Bấm Play và chờ `ReadyForCapture == true` trong Inspector/Debugger. Sau khi đạt điều kiện, bắt đầu ghi **300 frame tiếp theo**, không bao gồm frame spawn.
4. Ghi lại tổng số instance active, resolution, quality, FPS cap, thời gian đo và mọi sự kiện bất thường của Editor/player.
5. Dừng đo, thoát Play Mode hoặc unload scene để kiểm tra không còn các object được sinh trong vòng chơi cũ.

**Không tạo bản benchmark với Editor Scene View đang render hàng nghìn gizmo** rồi đối chiếu với player build headless/không renderer: đó là hai điều kiện khác nhau. Khi đo trong Editor, ưu tiên Game View và ghi tác động của Editor; kết luận cuối cùng cần player build.

## 6. Đặt marker và đọc CPU Profiler mà không tự làm sai phép đo

Mở **Window > Analysis > Profiler** (đường dẫn có thể khác theo phiên bản), dùng **CPU Usage / Timeline** hoặc **Hierarchy** để xem `PlayerLoop`, `ScriptRunBehaviourUpdate`, các `MonoBaselineAgent.Update` và những công việc khác. Khi nhiều script khác cùng chạy, cần chụp **call hierarchy** hoặc thêm `ProfilerMarker` có chủ đích.

Một marker tùy chọn giúp lọc phần tính của mỗi agent:

```csharp
// Đoạn chèn VÀO MonoBaselineAgent.cs khi cần điều tra chi tiết;
// không phải một class/file hoàn chỉnh.
using Unity.Profiling;

private static readonly ProfilerMarker AgentStepMarker =
    new ProfilerMarker("Baseline.MonoAgent.Step");

// Thay thân Update lúc điều tra:
private void Update()
{
    using (AgentStepMarker.Auto())
    {
        transform.position = Advance(
            transform.position, velocity, Time.deltaTime);
        UpdateCalls++;
    }
}
```

**Lưu ý sử dụng:** đoạn trên là **các mảnh cần chèn vào class**, không được dán `using` vào giữa thân class C#. Đặt `using Unity.Profiling;` ở đầu file. Gắn marker **2.048 lần mỗi frame** có overhead do instrumentation/số sample; dùng nó để **tìm đúng vùng code**, không so số mili giây của bản có marker với bản không marker như một benchmark công bằng.

### Cách đọc `Hierarchy` và `Timeline`

1. Chọn frame trong đoạn **steady state**, không chọn frame có `Start`, `Instantiate` hoặc lần đầu tải asset.
2. Trong **Hierarchy**, kiểm tra `Calls`, `GC Alloc`, `Total` và `Self`. Một parent chứa child **không được cộng thời gian total hai lần**; số lần gọi nhiều không nhất thiết có nghĩa mỗi lần tốn nhiều.
3. Trong **Timeline**, xem Main Thread có thực thi `Update` nhiều lần hay đang chờ `Gfx.WaitForPresent`, VSync, sync jobs hoặc GPU.
4. Nếu đánh dấu `Baseline.MonoAgent.Step`, đọc tổng vùng marker trên nhiều frame nhưng vẫn xem **thời gian không nằm trong marker** (gọi MonoBehaviour, engine internals, transform sync).
5. Nếu cần thông tin call stack sâu, có thể bật **Deep Profile** trong một lượt chẩn đoán riêng; **tắt** trong lượt đo thời gian chính vì nó gây overhead lớn.

**Điểm cốt lõi:** nếu marker chỉ bao quanh phép tính mà không bao quanh overhead của việc gọi 2.048 component, con số marker là chi phí **đoạn code**, không phải toàn bộ chi phí kiến trúc MonoBehaviour. Khi so với Jobs/ECS, nên báo cáo ít nhất **chi phí toàn frame và chi phí phần toán** như hai đại lượng riêng.

## 7. Đo GC Alloc **sau** khi cấp phát ban đầu

Trong script mẫu, các thao tác `new GameObject`, `new MonoBaselineAgent[]`, `System.Random`, chuỗi tên và `AddComponent` tập trung ở `Start` của spawner. Ngược lại, đường nóng của `MonoBaselineAgent.Update` chỉ thao tác với `Vector3`, `Transform.position`, `Time.deltaTime` và một `int`.

Vì vậy có hai câu hỏi độc lập:

1. **Startup cấp phát bao nhiêu?** Quan sát GC Alloc, native allocations và chi phí của `Start`/tạo các GameObject tại những frame khởi động.
2. **Steady state còn cấp phát managed mỗi frame không?** Chọn **300 frame sau warm-up**, xem GC Alloc/frame của toàn `PlayerLoop` và của vùng `MonoBaselineAgent.Update` khi Profiler thể hiện được.

**Dự đoán hợp lý, không phải kết quả đo:** mã `Update` trong ví dụ không chủ động tạo managed collection hoặc chuỗi mới, nên allocation do **chính thân Update** có thể gần **0 B/frame** sau khởi động. Điều này **không đồng nghĩa** toàn scene có GC Alloc = 0 B, vì Profiler/Editor, script khác, subsystem và diagnostic instrumentation có thể phát sinh allocation.

| Phép đo | Phạm vi | Kết luận có thể rút |
| --- | --- | --- |
| GC Alloc trong `Start` của spawner | Chỉ tạo scene/đối tượng và dữ liệu ban đầu. | Chi phí cấp phát một lần của baseline. |
| GC Alloc của 300 frame ổn định | Toàn frame/PlayerLoop. | Tốc độ tạo rác C# khi trò chơi chạy ở trạng thái đã cố định. |
| GC Alloc của `MonoBaselineAgent.Update` | Chỉ đường code truy vấn/đặt Transform. | Update tự nó có còn cấp phát managed không. |
| Managed heap **Used/Reserved** | Bộ nhớ được sử dụng/dự trữ tại một thời điểm. | Không thể quy trực tiếp thành GC Alloc/frame hay số byte bị leak. |
| Native/graphics memory | GameObjects, Transform, texture/graphics và phần engine. | Cần công cụ Memory Profiler/target; không suy từ GC Alloc. |

### Ba nguồn đo dễ bị trộn

**Frame khởi động:** có cả `Start` và `GameObject` creation nên allocation tăng mạnh; loại khỏi số liệu steady state, nhưng **giữ báo cáo startup riêng**.

**Frame có GC collection:** có thể giật trong khi allocation của riêng frame đó rất thấp; đừng suy rằng GC spike được tạo hoàn toàn trong cùng frame.

**Frame vừa bật Profiler/Deep Profile hoặc mới mở Game View:** instrumentation/Editor và shader/asset warm-up có thể gây thêm việc. Ghi điều kiện đo và bỏ các frame ấy khỏi **đo steady state theo quy tắc xác định trước**, không tùy ý xóa những frame xấu.

### Có nên gọi `GC.Collect()` để bắt đầu phép đo?

Thông thường **không cần** và không nên gọi `GC.Collect()` liên tục trong gameplay. Ép GC làm thay đổi điều kiện thí nghiệm và gây pause. Nếu cần một quy trình đo đặc biệt trước/sau GC, hãy ghi rõ nó là **ca thử riêng**; để baseline steady state phản ánh hành vi game bình thường thì không ép thu gom managed mỗi lượt.

## 8. Lấy P50/P95 và trình bày số liệu không gây hiểu nhầm

Chọn **cùng một loại metric** cho toàn bộ các lần đo: ví dụ Main Thread frame time trong Profiler Timeline/Analyzer, hoặc GC Alloc trên frame. Không ghép Main Thread P50 của máy A với `Update` P95 của máy B rồi gọi đó là chênh lệch chung.

Quy trình tối thiểu:

1. Đợi `MonoBaselineSpawner.ReadyForCapture == true` **và** xác nhận không còn job tải nội dung/spawn nền trong scene thử.
2. Trong Profiler, **Clear** các frame cũ nếu cần, bật ghi hoặc chọn đúng cửa sổ **300 frame liên tiếp** sau warm-up.
3. Ghi thời gian CPU Main Thread và số liệu `GC Alloc` theo từng frame/nhóm; nếu có **Profile Analyzer** hoặc công cụ phân phối phù hợp, lấy P50/P95 trên cùng tập frame.
4. Xem thêm **Timeline** để phân biệt đoạn game code với phần chờ GPU/VSync. Nếu GPU chặn, số FPS có thể không phản ánh chi phí CPU đã đổi.
5. Lặp ít nhất vài lượt độc lập trong cùng scene/build, ghi các số P50/P95 của từng lượt; nếu nhiệt độ thiết bị thay đổi theo thời gian, đừng chỉ so lượt đầu với lượt cuối.

Về mặt thống kê, **P50** là trung vị; **P95** là giá trị mà khoảng 95% frame có thời gian **không lớn hơn** theo quy ước tính phân vị của công cụ. Với 300 mẫu, phần đuôi khoảng **15 frame chậm nhất** đặc biệt đáng xem. P95 **không phải** thời gian frame chậm nhất và cũng không trực tiếp cho biết nguyên nhân spike.

### Ví dụ tính toán **giả định** (không phải số đo Unity)

Giả sử bạn đã đo được:

| Metric | Ví dụ minh họa | Diễn giải |
| --- | ---: | --- |
| Main Thread P50 | **11,8 ms** | Một nửa số frame có Main Thread time ở hoặc dưới mức gần đó theo cách tính percentile. |
| Main Thread P95 | **20,4 ms** | Khoảng 5% frame có thể chậm hơn mức này. |
| GC Alloc toàn frame P50 | **0 B/frame** | Phần lớn frame không tạo managed garbage mới theo counter ấy. |
| GC Alloc toàn frame P95 | **512 B/frame** | Một số frame khác vẫn tạo rác; phải tìm nguồn. |
| GPU frame time P50 | **18,1 ms** | GPU có thể đang giới hạn mục tiêu 60 FPS dù main thread P50 thấp. |

Tất cả các giá trị trên chỉ minh họa **cách đọc**. Không điền chúng vào phiếu đo thực tế nếu chưa chạy Profiler. Một frame `20,4 ms` vượt ngân sách 60 FPS \(16{,}67\) ms, nhưng CPU và GPU có thể thực thi xen kẽ; cần xem Timeline và đồng bộ để hiểu bottleneck.

### Vì sao phải ghi cả P95?

Nếu P50 tốt nhưng P95 xấu, game có thể chạy mượt phần lớn thời gian rồi **giật định kỳ**. Nguồn spike có thể ở managed GC, asset streaming, render synchronization, log, physics hoặc background tasks. **Đừng chỉ tối ưu phép cộng Vector3** nếu nguyên nhân thực nằm ở nơi khác. Nên ghi thêm P99 hoặc số frame vượt ngân sách khi mục tiêu của game là tính ổn định.

## 9. NUnit và Play Mode: baseline phải đúng trước khi tối ưu

Hợp đồng tính toán thuần có thể kiểm thử bằng **Edit Mode NUnit**, còn việc callback `Update` chạy và spawner chờ warm-up cần **Play Mode UnityTest**.

Tạo **`MonoBaselineMathTests.cs`** trong Edit Mode test assembly có reference đến runtime assembly:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class MonoBaselineMathTests
{
    [Test]
    public void Advance_UsesPositionPlusVelocityTimesDelta()
    {
        Vector3 actual = MonoBaselineAgent.Advance(
            new Vector3(2f, 3f, 0f),
            new Vector3(4f, -2f, 0f),
            0.25f);

        Assert.That(actual.x, Is.EqualTo(3f).Within(0.00001f));
        Assert.That(actual.y, Is.EqualTo(2.5f).Within(0.00001f));
        Assert.That(actual.z, Is.EqualTo(0f).Within(0.00001f));
    }

    [Test]
    public void Advance_WithZeroDelta_LeavesPositionUnchanged()
    {
        Vector3 start = new Vector3(-4f, 8f, 1f);
        Vector3 actual = MonoBaselineAgent.Advance(
            start, new Vector3(100f, -2f, 7f), 0f);

        Assert.AreEqual(start, actual);
    }

    [Test]
    public void Advance_HandlesNegativeVelocity()
    {
        Vector3 actual = MonoBaselineAgent.Advance(
            new Vector3(1f, 1f, 0f),
            new Vector3(-4f, -6f, 0f),
            0.5f);

        Assert.That(actual.x, Is.EqualTo(-1f).Within(0.00001f));
        Assert.That(actual.y, Is.EqualTo(-2f).Within(0.00001f));
    }
}
```

Tạo **`MonoBaselinePlayModeTests.cs`** trong Play Mode test assembly:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class MonoBaselinePlayModeTests
{
    private GameObject root;
    private float originalTimeScale;

    [SetUp]
    public void SetUp()
    {
        originalTimeScale = Time.timeScale;
        Time.timeScale = 1f;
    }

    [UnityTearDown]
    public IEnumerator TearDown()
    {
        Time.timeScale = originalTimeScale;
        if (root != null)
            Object.Destroy(root);
        root = null;
        yield return null;
    }

    [UnityTest]
    public IEnumerator ActiveAgent_ReceivesUpdates_ThenStopsWhenInactive()
    {
        root = new GameObject("AgentTest");
        var agent = root.AddComponent<MonoBaselineAgent>();
        agent.Initialize(Vector3.zero, Vector3.right);

        yield return null;
        yield return null;
        Assert.Greater(agent.UpdateCalls, 0);

        int beforeDisable = agent.UpdateCalls;
        root.SetActive(false);
        yield return null;
        yield return null;
        Assert.AreEqual(beforeDisable, agent.UpdateCalls);

        root.SetActive(true);
        yield return null;
        yield return null;
        Assert.Greater(agent.UpdateCalls, beforeDisable);
    }

    [UnityTest]
    public IEnumerator Spawner_ReportsReadyOnlyAfterWarmup()
    {
        root = new GameObject("SpawnerTest");
        var spawner = root.AddComponent<MonoBaselineSpawner>();
        spawner.ConfigureBeforeStart(4, 3);
        Assert.AreEqual(0, spawner.SpawnedCount);

        yield return null; // Cho Start có cơ hội tạo bốn object.
        Assert.AreEqual(4, spawner.SpawnedCount);

        int frames = 0;
        while (!spawner.ReadyForCapture && frames++ < 12)
            yield return null;

        Assert.IsTrue(spawner.ReadyForCapture);
        Assert.AreEqual(4, spawner.SpawnedCount);
    }
}
```

Trong test thứ hai, spawner chỉ tạo **4 tác nhân** để kiểm tra vòng đời, không phải workload 2.048 tác nhân của benchmark. Đây là hai **ca độc lập**. Cleanup hủy root và các con theo hierarchy; test không tạo singleton sống qua scene.

**Test đã pass chưa đồng nghĩa benchmark đủ tin cậy:** test chỉ xác minh phép toán, cập nhật khi active và điểm warm-up. Nó không chứng minh `GC Alloc == 0` trên thiết bị, FPS đạt mục tiêu hay Jobs/ECS chắc chắn nhanh hơn.

## 10. Thu thập baseline dùng được cho phép so Jobs/ECS sau này

Khi đã biết hệ MonoBehaviour chạy đúng, hãy lưu một **hồ sơ đo có ngữ cảnh**, không chỉ một ảnh FPS ở góc Game View.

### Phiếu đo mẫu

| Trường | Cần ghi |
| --- | --- |
| Mã nguồn | Commit/build ID, tên scene, bộ script và logic Update. |
| Unity/Package | Phiên bản Unity, CPU Profiler/Profiler Analyzer, Render Pipeline nếu có. |
| Nền tảng | Windows/macOS/Android/iOS, CPU/GPU, OS, scripting backend và kiến trúc. |
| Cấu hình build | Editor hay Development Build, Autoconnect Profiler, Deep Profile, safety/diagnostics. |
| Điều kiện đo | Cùng 2.048 tác nhân, không renderer/collider, seed 2026, warm-up 120 frame, capture 300 frame. |
| Frame control | Resolution, VSync, targetFrameRate, `Time.timeScale`, power mode, nhiệt độ. |
| CPU kết quả | Main Thread P50/P95, `ScriptRunBehaviourUpdate`, Total/Self, số mẫu và range. |
| Memory/GC | GC Alloc/frame P50/P95, GC collection spikes; ghi riêng startup allocations. |
| GPU/bottleneck | GPU frame time và các khoảng CPU wait nếu công cụ/nền tảng cung cấp. |
| Tính đúng | Kết quả NUnit/Play Mode, số object active và công thức di chuyển. |

Nếu đo **Editor**, kết quả có thể chịu chi phí Inspector, Scene View, domain reload và profiler instrumentation. Trên máy đích, dùng **Development Build + Profiler** khi cần điều tra, rồi xác nhận xu hướng bằng **player build đại diện cấu hình phát hành**. Không so Development Build có bật Deep Profile với Release Build tắt mọi instrumentation như hai ứng viên tối ưu tương đương.

### Quy trình từng lượt

1. **Reset tình huống:** mở scene sạch hoặc khởi động player, kiểm tra không có tác nhân của lượt trước, giữ thiết bị và cấu hình cố định.
2. **Khởi động:** tạo đủ 2.048 GameObject, ghi riêng chi phí `Start`/`AddComponent` nếu đang quan tâm load time.
3. **Warm-up:** để chạy ít nhất 120 frame kể từ lúc tạo xong. Nếu có asset-loading hoặc event nền, chờ chúng hoàn tất, không chỉ dựa vào số frame.
4. **Capture:** lấy 300 frame liền nhau sau warm-up, không đổi Game View resolution, camera, scene, số tác nhân, pause hoặc speed trong khoảng này.
5. **Phân tích:** xem Main Thread tổng, `BehaviourUpdate` và `MonoBaselineAgent.Update`; đọc GC Alloc toàn frame cùng spike GC. Nếu có frame chậm, tìm sample con, không chỉ ghi trung bình.
6. **Lặp:** làm nhiều lượt độc lập, so dao động giữa lượt; nếu baseline tự chênh quá lớn, phải sửa phương pháp đo trước khi đầu tư chuyển sang Jobs/ECS.
7. **Lưu bằng chứng:** thông tin môi trường, captures/thống kê và PASS test. Khi làm bản Jobs/ECS, lấy cùng phiếu và điền dữ liệu riêng, không sửa kết quả baseline cũ.

### Hai cấp phép so phải tách biệt

| So sánh | Câu hỏi | Những gì phải tương đồng |
| --- | --- | --- |
| **Phần tính toán thuần** | Cùng phép \(\mathbf p+\mathbf v\Delta t\), Jobs/Burst có xử lý dữ liệu nhanh hơn vòng lặp C# không? | Cùng mảng/vị trí/velocity/step, cùng output, không tính render hoặc Transform apply nếu cả hai phía đều không làm. |
| **Toàn hệ thống** | Một bản 2.048 MonoBehaviour so với một hệ Jobs/ECS hoạt động trong game có giảm thời gian frame không? | Cùng số tác nhân được mô phỏng, cùng cách hiển thị/collider/gameplay và tần suất áp kết quả; tính cả chuyển dữ liệu, schedule, Complete, sync. |

Không so **bản MonoBehaviour đọc và ghi 2.048 Transform** với **bản Jobs chỉ cộng 2.048 `float2` rồi bỏ output** và gọi mọi chênh lệch là “ECS nhanh hơn”. Đó là hai workload không tương đương.

### Một chỉ số kiểm tra phạm vi

Nếu **2.048 MonoBehaviour đều active** và mỗi cái có đúng một `Update` trong **mỗi frame của 300 frame đo**, tổng số lần gọi trên các tác nhân là:

\[
2048\times300=\boxed{614\,400\text{ lần Update}}.
\]

Đây là **phép tính từ giả định**. Nếu test thực tế có component disabled, frame không thuộc khoảng capture hoặc update bị cấu hình khác, phải đếm trên scope thật chứ không lấy 614.400 làm số Profiler đã đo. Mỗi frame có 2.048 phép cập nhật, nhưng tổng frame còn chứa nhiều phần việc engine không nằm trong phép tính đó.

## 11. Bài thực hành: đo baseline MonoBehaviour sau 120 frame

**Tình huống:** nhóm phát triển chuẩn bị đối chiếu phiên bản MonoBehaviour với Jobs/ECS cho hệ cập nhật tác nhân. Bạn được giao **chỉ đo và xác minh bản MonoBehaviour**, chưa thay thuật toán và chưa tối ưu code. Mục tiêu là tạo một baseline có thể tái hiện trên thiết bị đích.

### Dữ liệu bắt buộc

| Thuộc tính | Dữ kiện |
| --- | --- |
| Cấu hình scene | 2.048 tác nhân active, mỗi tác nhân có `MonoBaselineAgent`. |
| Seed vị trí/vận tốc | `2026`, dùng `System.Random` trong spawner. |
| Logic | Cộng vận tốc nhân `Time.deltaTime` vào vị trí mỗi `Update`. |
| Warm-up | Ít nhất **120 frame sau lúc spawn xong**. |
| Cửa sổ capture | **300 frame liền nhau** ở steady state. |
| Phép tính tay độc lập | `(2,3,0) + (4,-2,0) × 0.25`. |
| Metric cần ghi | Main Thread P50/P95, vùng Update, GC Alloc/frame, spike và GPU time nếu có. |
| Bài test | 3 NUnit Edit Mode + 2 UnityTest Play Mode theo mục 9. |

### Phần A — Xây và xác minh scene

1. Tạo hai script runtime ở mục 4–5 và một scene chỉ có `MonoBaselineRoot`, `MonoBaselineSpawner` cùng các object thiết yếu của Unity. Đặt `agentCount = 2048`, `warmupFrames = 120`, `randomSeed = 2026`.
2. Chạy Edit Mode tests và so kết quả `Advance` cho trường hợp bình thường, thời gian bằng 0 và vận tốc âm. Nếu chưa pass, sửa tính đúng **trước** khi profiling.
3. Chạy Play Mode tests: xác nhận `Update` chạy khi active, dừng khi inactive, spawner tạo 4 object trong fixture nhỏ và báo `ReadyForCapture` sau warm-up.
4. Chạy scene thật, kiểm tra Hierarchy có 2.048 tác nhân; đừng thêm các prefab có Animator/SpriteRenderer/Collider rồi tiếp tục gọi đó là cùng baseline.

### Phần B — Ghi Profiler đúng giai đoạn

1. Trong **một lượt riêng**, record cả startup để biết các allocation/callback lúc spawn; lưu capture đó với nhãn **STARTUP**, không trộn vào bảng steady state.
2. Bắt đầu lượt **STEADY** mới, đợi `ReadyForCapture`, rồi ghi 300 frame. Xác nhận tổng số tác nhân không đổi, không bấm Pause, không đổi resolution.
3. Chọn CPU Usage Timeline/Hierarchy: xem Main Thread, `ScriptRunBehaviourUpdate`, callback của `MonoBaselineAgent`, các khoảng chờ/synchronization. Với GC Alloc, chọn đúng khoảng đo **đã bỏ startup**.
4. Lấy P50/P95 cho CPU frame time/GC; nếu Profiler hiện một marker có hàng nghìn `Calls`, đọc **Total và Self** theo ý nghĩa riêng.
5. Lặp ít nhất một vài lượt ở điều kiện tương đương. Với device mobile, lưu trạng thái nhiệt/power và tránh rút kết luận từ một lượt quá ngắn.

### Phần C — Lập báo cáo và câu hỏi kết luận

Điền bằng **số liệu thực đo**:

| Thông số | Lượt 1 | Lượt 2 | Lượt 3 |
| --- | --- | --- | --- |
| Main Thread P50 (ms) | ... | ... | ... |
| Main Thread P95 (ms) | ... | ... | ... |
| GC Alloc toàn frame P50 (B/frame) | ... | ... | ... |
| GC Alloc toàn frame P95 (B/frame) | ... | ... | ... |
| `BehaviourUpdate` Total (ms hoặc thống kê cùng phương pháp) | ... | ... | ... |
| GPU frame time P50 (ms; nếu hỗ trợ) | ... | ... | ... |
| Số active agents trong cửa sổ đo | ... | ... | ... |
| Correctness tests | PASS/FAIL | PASS/FAIL | PASS/FAIL |

Sau đó trả lời: bottleneck nằm ở CPU Update, render, GC hay vùng chờ? Startup allocation có lặp trong các frame ổn định không? Liệu có đủ chứng cứ để chuyển phần toán sang Jobs hay trước tiên cần thay phương pháp profiling?

### Tự đối chiếu số liệu suy ra từ đề

| Câu hỏi | Đáp án |
| --- | --- |
| Số tác nhân active theo cấu hình | **2.048** |
| Warm-up tối thiểu | **120 frame** tính từ spawn xong; chưa chắc đủ nếu scene có tải nền. |
| Số frame steady state cần đo | **300 frame**, tách khỏi startup. |
| 2.048 tác nhân × 300 Update mỗi tác nhân | **614.400 lời gọi Update** trong giả định tất cả active suốt khoảng đo. |
| Phép tính tay `(2,3,0) + (4,-2,0)×0.25` | **`(3,2.5,0)`** |
| `Update` có `new List` hay nối chuỗi mỗi frame? | **Không**, nhưng vẫn phải đọc GC Alloc thực đo. |
| Spawner tạo GameObject có allocation lúc nào? | **Khi khởi động/Start**, không phải mỗi frame steady state trong mã mẫu. |
| 60 FPS tương ứng ngân sách toàn frame | Khoảng **16,67 ms**. |
| Dùng P50/P95 của bản Editor để khẳng định mobile nhanh? | **Không**, cần player build trên thiết bị đích. |
| GPU time cao nhưng CPU Update nhanh hơn thì FPS luôn tăng? | **Không**, còn phụ thuộc GPU và đồng bộ/frame cap. |

**Không cộng các ca đo độc lập:** các chỉ số startup không được cộng vào GC Alloc/frame của 300 frame ổn định để rồi coi đó là tốc độ cấp phát dài hạn. Các giá trị 614.400 lần gọi và `(3,2.5,0)` là **kết quả toán học từ giả định**, còn CPU ms/GC byte **phải tự đo bằng công cụ**.

## 12. Lỗi thường gặp khi đo bản MonoBehaviour

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| GC Alloc cao ở vài frame đầu, sau đó gần 0 | Khởi tạo GameObject, component, tên và mảng. | Phân tách capture **STARTUP** và **STEADY**; không bỏ qua startup nếu thời gian tải cũng là mục tiêu. |
| `ReadyForCapture` true nhưng FPS còn dao động | Tải asset/compile shader/GC nền chưa xong; warm-up 120 frame chưa đủ. | Chờ các operation thực tế hoàn tất và kiểm tra thêm nhiều frame ổn định. |
| CPU `Update` có hàng nghìn Calls nhưng vẫn không biết bottleneck | Hierarchy hiển thị số lần gọi, không phải toàn bộ chi phí từng phần. | Xem Total/Self, Timeline, GameObject workload và Main Thread tổng. |
| Main Thread cao vì `Gfx.WaitForPresent` | CPU chờ GPU/VSync/giới hạn frame. | Đo GPU và xác định wait time; không quy hết cho script. |
| Profiler Marker làm CPU nặng hơn | Sample per-agent tạo overhead 2.048 lần/frame. | Dùng marker chẩn đoán riêng, so đo chính ở instrumentation giống nhau. |
| Deep Profile báo thời gian tăng mạnh | Instrumentation lồng nhau rất tốn CPU. | Tắt Deep Profile khi đo timing cuối, chỉ bật khi tìm call path. |
| Một lượt P50 thấp, lượt sau cao | Thermal throttling, power mode, tác vụ nền hoặc kịch bản đổi. | Ghi điều kiện, lấy nhiều lượt trên cùng thiết bị. |
| GC Alloc của Update = 0 nhưng ứng dụng tăng RAM | Native GameObjects, texture, pool hoặc managed cache giữ sống. | Dùng Memory Profiler và kiểm tra ownership theo nhiều chu kỳ. |
| Tổng frame không trùng chi phí `Update` | Render, animation, physics, hệ thống khác và đoạn chờ. | Phân biệt sample con, Main Thread total và GPU. |
| Job/ECS nhìn nhanh hơn quá nhiều | Bản mới chỉ cập nhật dữ liệu nhưng không áp vào Transform/hiển thị. | So cùng output và chi phí apply data, hoặc ghi thành phép đo toán thuần riêng. |
| Số tác nhân khi đo không phải 2.048 | Spawner bị disable, script bị lỗi, scene khác hoặc object bị hủy. | Xác minh `SpawnedCount`, Hierarchy và active/enabled trong cửa sổ đo. |
| CPU `Update` thay đổi sau khi thêm renderer | GPU/render submission, culling, transform change propagation thay đổi. | Xem như **kịch bản mới**, không trộn với baseline không renderer. |
| Test xanh nhưng đo trong Build sai | Backend, quality, scene setup hoặc instrumentation khác test Editor. | Ghi Unity/OS/build config, chạy test và profile trên target thích hợp. |
| Không thấy GC Alloc ở một marker | Phiên bản Profiler, call tree, instrumentation hoặc allocation nằm trong hệ khác. | Xem toàn frame, chọn đúng sample và đối chiếu công cụ Memory Profiler. |

### Quy tắc để lần so Jobs/ECS kế tiếp không bị lệch

Trước khi mở nhánh tối ưu mới, xác nhận: số tác nhân/thuật toán giống nhau; dữ liệu đầu vào và thứ tự index giống nhau; frame step hoặc fixed-step giống nhau; cả hai bên làm cùng công việc đọc/ghi kết quả; không thêm/ẩn renderer; cùng số frame warm-up và capture; cùng Profiler/build/thiết bị; test hành vi đều pass. Nếu so **chi phí phần toán thuần** thì ghi riêng, **không** gộp vào kết quả toàn hệ thống.

## 13. Câu hỏi tự kiểm tra

1. Vì sao không lấy frame có `Instantiate`/`Start` làm kết quả CPU bình thường của `MonoBaselineAgent.Update`?
2. `ReadyForCapture` sau 120 frame có bảo đảm mọi asset Addressables trong một scene thật đều tải xong chưa?
3. `GC Alloc/frame` khác `GC Reserved Memory` và native memory thế nào?
4. Vì sao script `MonoBaselineAgent.Update` có thể không tạo GC garbage mới dù có 2.048 GameObject?
5. Vì sao không lấy `MonoBaselineAgent.Update` Total cộng thêm `ScriptRunBehaviourUpdate` Total để ra tổng CPU?
6. Khi Main Thread chủ yếu chờ VSync, chuyển sang Jobs/ECS có chắc tăng FPS không?
7. Trong bảng 300 frame, P95 phản ánh điều gì và có phải frame chậm nhất không?
8. Tại sao Deep Profile hoặc marker gắn cho từng agent có thể khiến benchmark bị nhiễu?
9. Khi so với Job System, vì sao không nên loại bỏ việc ghi Transform ở một bên mà vẫn để ở bên còn lại?
10. Tại sao cần **Edit Mode test** cho công thức di chuyển dù đã kiểm tra FPS?
11. Play Mode test spawner chỉ tạo bốn agent có thay thế phép đo 2.048 agent không?
12. `2.048 × 300` bằng bao nhiêu và cần giả định gì để xem đó là số lần gọi Update?
13. Sau warm-up, số GC Alloc toàn frame vẫn tăng: nên điều tra điều gì trước khi thay architecture?
14. Vì sao một frame chứa GPU time 18 ms và Main Thread P50 11,8 ms không tự cho biết FPS chắc chắn đạt 60?

**Đáp án định hướng:** (1) Startup gồm cấp phát và callback không lặp liên tục. (2) Không; phải kiểm tra readiness và tác vụ nền. (3) Bytes cấp phát mới, vùng heap đã giữ và bộ nhớ native là ba đại lượng khác. (4) Dùng struct `Vector3` và không tạo class/chuỗi/collection trong Update. (5) Parent/child Total có thể đếm trùng. (6) Không, bottleneck có thể là GPU/VSync. (7) Khoảng 95% sample không vượt mức theo quy ước công cụ; không phải maximum. (8) Instrumentation tăng chi phí. (9) Khác workload và output. (10) Hiệu năng không thay thế tính đúng. (11) Không, chỉ xác minh logic/lifecycle. (12) 614.400 nếu mọi agent active và được gọi mỗi frame của 300 frame. (13) Subsystems, logs, allocations ở script khác, GC và native memory. (14) CPU/GPU có chồng lấp, chờ đồng bộ và giới hạn frame khác.

## Kết luận

Để đo thời gian xử lý và cấp phát của một hệ **MonoBehaviour** một cách có giá trị cho chương **Jobs và ECS**, trước hết phải dựng **baseline tái hiện được** và tách **khởi động** khỏi **steady state**. Trong ví dụ 2.048 tác nhân, 120 frame warm-up giúp loại chi phí tạo object ban đầu khỏi cửa sổ 300 frame đo; tuy nhiên readiness của scene thật và ảnh hưởng của Editor/Profiler vẫn phải được xác minh. Đọc **Main Thread/BehaviourUpdate**, Total/Self, **GC Alloc**, P50/P95 và GPU time theo đúng phạm vi, rồi lưu nhiều lượt cùng điều kiện thay vì khẳng định từ một frame. Kết quả chỉ trở thành cơ sở so Jobs/Burst/ECS khi **tính đúng của hành vi**, số tác nhân, dữ liệu, bước thời gian và công việc áp kết quả được giữ tương đương. Mục tiêu không phải chứng minh MonoBehaviour luôn chậm, mà là có số liệu đáng tin để biết **nên tối ưu ở đâu, bằng cách nào và lợi ích thật sự bao nhiêu**.




