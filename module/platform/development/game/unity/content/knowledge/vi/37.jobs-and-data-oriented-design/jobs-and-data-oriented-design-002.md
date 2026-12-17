# Sử dụng Job System với dữ liệu và phụ thuộc rõ ràng

Giả sử hệ AI trong Unity cần chọn các NPC nằm **trong bán kính quan sát** và có **mức đe dọa đủ cao**. Có hai phép tính độc lập: tính khoảng cách từ NPC đến người chơi và tính điểm đe dọa. Kết quả của cả hai phải sẵn sàng trước khi lọc ứng viên; sau đó mới đếm số NPC đủ điều kiện. Nếu đưa cả bốn thao tác vào các job rồi `Schedule` tùy ý, chương trình có thể đọc dữ liệu chưa được ghi xong hoặc tạo race condition.

Bài thuộc chương **Jobs và dữ liệu** của **GAME_UNITY** — phát triển và phát hành trò chơi Unity, tổ chức Scene, GameObject, Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Chúng ta tập trung vào **hợp đồng đọc–ghi dữ liệu, thứ tự phụ thuộc và vòng đời NativeContainer** để Job System tạo kết quả đúng trước khi nói đến việc có chạy nhanh hay không.

**Kết luận cần nhớ trước:** job chỉ được chạy song song khi dữ liệu cho phép; `JobHandle` diễn tả các quan hệ **phải chạy sau**; `Complete()` là ranh giới nhận kết quả trở lại main thread. **`Schedule()` không phải lời cam kết rằng output đã sẵn sàng ngay lập tức.**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một yêu cầu gameplay thành sơ đồ công việc **DAG (directed acyclic graph)** và xác định job nào độc lập, job nào phải chờ.
- Phân biệt `IJob` và `IJobParallelFor`; hiểu thứ tự các lần `Execute(index)` **không được bảo đảm**.
- Chỉ định dữ liệu đầu vào bằng `NativeArray<T>` và khai báo quyền `[ReadOnly]`, `[WriteOnly]` đúng với hành vi.
- Thiết kế mỗi iteration **ghi chỉ số riêng**, không cùng ghi `counter[0]++` gây race.
- Dùng `JobHandle` để nối A → C, `JobHandle.CombineDependencies` để nối A và B → C, rồi C → D.
- Phân biệt `Schedule`, `JobHandle.ScheduleBatchedJobs`, `IsCompleted` và `Complete`.
- Quản lý NativeArray theo **owner**, `Allocator`, vòng đời `OnEnable/OnDisable` và trạng thái job pending.
- Tách đọc `Transform` ở main thread khỏi phép tính dữ liệu thuần trên worker, rồi áp dụng kết quả trên main.
- Viết một pipeline **hai nhánh độc lập → lọc → tổng hợp**, kiểm tính đúng bằng dữ kiện có thể tính tay.
- Chẩn đoán lỗi safety/dependency và đo chỗ chờ job trong CPU Profiler trước khi tối ưu.

## 2. Từ yêu cầu gameplay tới đồ thị phụ thuộc

Giả sử có `N` mục tiêu. Đầu vào của mỗi mục tiêu `i` là vị trí `P[i]`, mức đe dọa gốc `T[i]` và cờ hợp lệ `V[i]`. Có vị trí người quan sát `C`, bán kính `R`, hệ số đe dọa `m` và ngưỡng `tMin`.

Ta tính:

\[
D[i]=\begin{cases}
\|P[i]-C\|^2 & V[i]=1,\\
+\infty & V[i]=0,
\end{cases}
\qquad
S[i]=T[i]\times m.
\]

Ứng viên hợp lệ khi cả hai điều kiện đúng:

\[
F[i] = [D[i]\le R^2]\land[S[i]\ge t_{\min}],
\qquad
\text{count}=\sum_{i=0}^{N-1}F[i].
\]

**Bốn job:**

1. **A — DistanceJob:** đọc `positions, valid` → ghi `distanceSq`.
2. **B — ThreatJob:** đọc `baseThreat` → ghi `scaledThreat`.
3. **C — FilterJob:** đọc `distanceSq, scaledThreat` → ghi `flags`.
4. **D — CountJob:** đọc `flags` → ghi `count[0]`.

```mermaid
flowchart TD
    P["Snapshot ở main thread<br/>positions / valid / baseThreat"]
    A["A: DistanceJob<br/>distanceSq[i]"]
    B["B: ThreatJob<br/>scaledThreat[i]"]
    J["CombineDependencies(A, B)"]
    C["C: FilterJob<br/>flags[i]"]
    D["D: CountJob<br/>count[0]"]
    M["Complete(D)<br/>Main thread đọc count"]
    P --> A
    P --> B
    A --> J
    B --> J
    J --> C --> D --> M
```

A và B không đọc output của nhau, không ghi cùng container nên **có thể chạy đồng thời**. C phải đợi **cả A lẫn B**; D phải đợi C. Main thread chỉ đọc `count[0]` sau khi hoàn tất handle của D. Đó là toàn bộ hợp đồng phụ thuộc.

### 2.1. Tại sao không dùng một job cho cả bài?

Một `IJobParallelFor` duy nhất có thể đọc vị trí và threat, tính cờ trên từng index rồi trả về mảng flags. Cách đó **có thể đơn giản và nhanh hơn** trong sản phẩm vì ít bước lập lịch. Bốn job ở đây được tách có chủ ý **để học và kiểm chứng dependency DAG**, cũng như để minh họa tình huống thực tế khi distance và threat thuộc hai hệ khác nhau.

**Không tạo thêm job chỉ để có thêm nhiều thread.** Số node và đường phụ thuộc là quyết định thiết kế; tăng số job nhỏ làm tăng scheduling overhead và có thể kéo dài critical path.

## 3. Hợp đồng đọc–ghi quan trọng hơn số lượng worker

`NativeArray<T>` là vùng dữ liệu unmanaged có thể chuyển tới job, kèm cơ chế kiểm tra an toàn. Unity mặc định xem một NativeContainer được chuyển vào job là **có khả năng đọc và ghi** nếu bạn không khai báo khác. Sử dụng `[ReadOnly]` khi job chỉ đọc giúp job scheduler cho phép nhiều reader cùng truy cập và phát hiện những xung đột cần dependency.

| Quyền của hai job lên cùng container | Có thể chạy cùng lúc? | Cách tổ chức |
| --- | --- | --- |
| **Read / Read** | Có, nếu các điều kiện khác cho phép. | Đánh dấu cả hai `[ReadOnly]`. |
| **Read / Write** | Không được truy cập chồng lấn nếu writer đang thay dữ liệu mà reader cần. | Nối `JobHandle` để reader chạy sau writer hoặc ngược lại theo ý nghĩa dữ liệu. |
| **Write / Write** | Không an toàn nếu dùng cùng container mà không có phân hoạch/contract phù hợp. | Thường dùng output riêng và dependency; đừng tắt safety để vượt lỗi. |
| **Main read/write / Job còn sở hữu container** | Không được tùy tiện truy cập. | Main đợi `Complete` trước khi dùng lại; hoặc thiết kế buffer riêng cho frame tiếp theo. |

**`[ReadOnly]` không tạo snapshot tự động.** Nếu A đọc `positions`, main thread không được thay `positions` khi A đang chạy, dù field trong job được đánh dấu ReadOnly. ReadOnly chỉ là **lời khai quyền truy cập của job**.

### 3.1. Quy tắc ghi theo chỉ số

Ví dụ một job đúng:

```csharp
using Unity.Collections;
using Unity.Jobs;

public struct PositiveFlagJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> Input;
    [WriteOnly] public NativeArray<byte> Output;

    public void Execute(int index)
    {
        Output[index] = (byte)(Input[index] > 0f ? 1 : 0);
    }
}
```

Mỗi `Execute(index)` ghi **đúng `Output[index]`**, không phụ thuộc vào thứ tự chạy. Một thiết kế **sai** là cho mọi iteration cùng ghi `sharedCount[0]++`: phép đọc–tăng–ghi không nguyên tử, nhiều worker có thể ghi đè kết quả của nhau.

**Cách thay thế:** ghi cờ/giá trị theo index rồi chạy **reduction job** hoặc tổng hợp trên main thread **sau khi Complete**. Đừng thêm `[NativeDisableParallelForRestriction]` hay tắt safety checks chỉ để một đoạn code bị race biên dịch được.

### 3.2. Tách Unity Object khỏi job

Không đưa một `Transform[]`, `MonoBehaviour[]` hay tham chiếu `GameObject` vào `Execute` để gọi `transform.position` hoặc `GetComponent` từ worker. Hợp đồng của bài:

1. Main thread đọc `Transform.position` và dữ liệu cấu hình khi snapshot.
2. Job nhận `NativeArray<Vector3>`, `NativeArray<float>`, `NativeArray<byte>`; chỉ dùng toán học trên value types.
3. Sau `Complete`, main thread quyết định hành động AI/Animator/Physics/UI.

Các API chuyên biệt như `TransformAccessArray` / `IJobParallelForTransform` có quy tắc riêng, không phải quyền chung để gọi bất kỳ API UnityEngine nào từ job.

## 4. JobHandle: thứ tự “phải xảy ra trước”

Đây là mẫu tối giản cho hai job có quan hệ phụ thuộc:

```csharp
// Giả sử jobA và jobB đã được tạo với NativeArrays hợp lệ.
JobHandle a = jobA.Schedule(length, 64);
JobHandle b = jobB.Schedule(length, 64, a);

// Khi main thật sự cần output của B:
b.Complete();
```

`Schedule` trả về **handle**, không trả về kết quả phép tính. Truyền `a` làm dependency của B nghĩa là B chỉ chạy sau khi A hoàn thành.

Khi C phụ thuộc cả A và B **vốn độc lập**, phải hợp nhất:

```csharp
JobHandle a = jobA.Schedule(length, 64);
JobHandle b = jobB.Schedule(length, 64);

JobHandle bothReady = JobHandle.CombineDependencies(a, b);
JobHandle c = jobC.Schedule(length, 64, bothReady);

// c.Complete() chỉ khi cần đọc dữ liệu mà C tạo.
```

**Không gọi `a.Complete(); b.Complete();` chỉ để C có thể chạy.** Cách đó đồng bộ sớm lên main thread và làm mất cơ hội A/B chạy chồng lấn với công việc khác. Hãy khai báo dependency trên handle của C rồi đợi ở **điểm tiêu thụ kết quả**.

### 4.1. Nhìn DAG như hợp đồng sở hữu dữ liệu

| Bước | Đọc | Ghi | Handle cần có khi schedule |
| --- | --- | --- | --- |
| A | positions, valid | distanceSq | Không có từ các job của ví dụ. |
| B | baseThreat | scaledThreat | Không có từ các job của ví dụ. |
| C | distanceSq, scaledThreat | flags | **Combine(A, B)**. |
| D | flags | count[0] | **C**. |
| Main apply | count[0] | state gameplay | Chỉ sau **Complete(D)**. |

Khi một hệ khác sở hữu hoặc cũng đang ghi `positions`, A **phải phụ thuộc thêm** vào handle hoàn thành ghi dữ liệu đó; snapshot của bài hiện được tạo hoàn toàn trên main thread trước khi schedule nên không cần dependency trước A.

### 4.2. Phân biệt bốn thao tác thường nhầm

| API/trạng thái | Có ý nghĩa gì? | Không phải điều gì? |
| --- | --- | --- |
| `Schedule(...)` | Lập lịch thực thi và trả `JobHandle`. | Không làm output sẵn ngay. |
| `JobHandle.ScheduleBatchedJobs()` | Đưa các job đã lập lịch trong batch tới worker sớm hơn khi cần. | Không chờ kết quả; gọi quá thường xuyên có overhead. |
| `handle.IsCompleted` | Thông báo job đã hoàn thành việc tính theo scheduler. | **Không thay thế** `Complete` để lấy lại quyền sử dụng container và dọn bookkeeping. |
| `handle.Complete()` | Đợi job/những dependency cần thiết và trả quyền truy cập dữ liệu cho main. | Không phải “nên gọi ngay sau mỗi Schedule”. |

Thời điểm hợp lý: **Schedule sớm, Complete muộn** — nhưng chỉ khi main thread còn việc **độc lập với buffer job đang sử dụng**. Một `Complete` dài có thể là do job chưa được dispatch, worker đang bận hoặc dependency chưa hoàn tất, không chỉ do thuật toán `Execute` chậm.

## 5. NativeContainer và vòng đời dữ liệu phải rõ owner

Một `NativeArray<T>` có bộ nhớ unmanaged không được C# GC giải phóng theo cách của `byte[]`. Struct C# chỉ giữ thông tin truy cập; **owner phải `Dispose` buffer** sau khi mọi job liên quan đã hoàn thành.

| Allocator | Vòng đời | Khi thích hợp |
| --- | --- | --- |
| `Allocator.Temp` | Vùng tạm rất ngắn, giới hạn theo API/callback. | Scratch main-thread; **không truyền Temp vào scheduled job** theo hợp đồng NativeContainer. |
| `Allocator.TempJob` | Container job tạm, cần `Dispose` trong **4 frame**. | Tính một lần/ít frame, không giữ lâu. |
| `Allocator.Persistent` | Giữ qua nhiều frame, explicit lifetime. | Bộ đệm tái sử dụng của một gameplay service/MonoBehaviour. |

Trong ví dụ dưới, **MonoBehaviour là owner duy nhất** của bảy NativeArray Persistent; job **mượn quyền truy cập tạm thời**. Khi MonoBehaviour bị disable/destroy, owner phải hoàn thành handle cuối trước khi Dispose.

### 5.1. Ba bất biến về lifetime

1. **Không dispose sớm:** nếu job đang đọc `positions`, `positions.Dispose()` chưa hợp lệ.
2. **Không ghi đè trong khi job đang đọc:** buffer Persistent có thể tái sử dụng ở frame sau **chỉ khi job cũ đã Complete** (hoặc dùng double buffer và dependencies đúng).
3. **Không quên dispose:** không thể trông chờ Scene unload/GC tự giải phóng mọi NativeArray Persistent. `OnDisable`, `OnDestroy` hoặc service owner phải có con đường cleanup rõ.

`NativeArray<T>.Dispose(JobHandle)` cho phép **lập lịch giải phóng sau một dependency**, nhưng khi dùng API đó phải theo dõi **handle giải phóng cuối** và không đọc container sau khi đã giao quyền dispose. Bài lab chọn `Complete → Dispose` đồng bộ để đường đi rõ và dễ kiểm.

## 6. Thực hành Unity: một pipeline AI phụ thuộc hai nhánh

### 6.1. Dựng Scene

Tạo Scene `JobDependenciesLab`:

```text
JobDependenciesLab
├── Main Camera
├── Observer                            (Transform)
├── Targets
│   ├── Target_A                        (Transform)
│   ├── Target_B                        (Transform)
│   ├── Target_C                        (Transform)
│   └── Target_D                        (Transform)
└── JobGraphDemo                        (JobDependencyDemo.cs)
```

Cấu hình thử nghiệm ở Inspector:

| Field của `JobDependencyDemo` | Giá trị |
| --- | --- |
| `Observer` | GameObject Observer tại `(0,0,0)`. |
| `Targets` | Bốn Transform A, B, C, D, đúng thứ tự. |
| `Base Threats` | Bốn số `[0.8, 1.0, 0.2, 0.7]`. |
| `Radius` | `5` world units. |
| `Threat Multiplier` | `1`. |
| `Minimum Threat` | `0.5`. |
| `Batch Size` | `32`. |

Đặt vị trí: A `(3,0,4)`, B `(6,0,0)`, C `(0,0,0)`, D `(-2,0,1)`. Kết quả dự kiến là **2 ứng viên (A và D)**: B quá xa; C quá ít đe dọa. Nếu đưa một slot `Targets` về null, slot đó **không được đếm**. Các đối tượng chỉ cần Transform; không cần Collider, MeshRenderer hay Animator để kiểm toán học này.

### 6.2. Cấu trúc mã

```text
Assets/
└── Scripts/
    └── Jobs/
        └── JobDependencyDemo.cs
Assets/
└── Tests/
    └── EditMode/
        └── JobDependencyTests.cs          (kiểm dữ liệu thuần)
```

**Yêu cầu:** dùng các namespace `Unity.Collections` và `Unity.Jobs` có trong Unity project; khi dùng assembly definitions (`.asmdef`), kiểm chúng được tham chiếu đúng. Bài lab **không bắt buộc Burst** để dễ nhìn cơ chế dependency. Sau khi test tính đúng, có thể đánh giá `[BurstCompile]` với code/job tương thích và package Burst của dự án.

## 7. Code đầy đủ: bốn job và một owner MonoBehaviour

Tạo `Assets/Scripts/Jobs/JobDependencyDemo.cs`. **Tất cả mã trong khối sau thuộc một file**; không dán các ví dụ rời trước đó thành các struct trùng tên.

```csharp
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;

// A: chỉ đọc snapshot vị trí + cờ hợp lệ.
public struct DistanceSquaredJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<Vector3> Positions;
    [ReadOnly] public NativeArray<byte> Valid;
    [WriteOnly] public NativeArray<float> DistanceSquared;
    public Vector3 Observer;

    public void Execute(int index)
    {
        if (Valid[index] == 0)
        {
            DistanceSquared[index] = float.PositiveInfinity;
            return;
        }

        Vector3 delta = Positions[index] - Observer;
        DistanceSquared[index] = delta.sqrMagnitude;
    }
}

// B: độc lập với A; đọc threat gốc, ghi một output riêng.
public struct ThreatScaleJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> BaseThreat;
    [WriteOnly] public NativeArray<float> ScaledThreat;
    public float Multiplier;

    public void Execute(int index)
    {
        ScaledThreat[index] = BaseThreat[index] * Multiplier;
    }
}

// C: phải chờ A và B, bởi vì đọc cả hai output.
public struct CandidateFilterJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> DistanceSquared;
    [ReadOnly] public NativeArray<float> ScaledThreat;
    [WriteOnly] public NativeArray<byte> Flags;
    public float MaximumDistanceSquared;
    public float MinimumThreat;

    public void Execute(int index)
    {
        bool nearEnough =
            DistanceSquared[index] <= MaximumDistanceSquared;
        bool dangerousEnough =
            ScaledThreat[index] >= MinimumThreat;

        Flags[index] = (byte)(
            nearEnough && dangerousEnough ? 1 : 0);
    }
}

// D: reduction, chỉ một IJob ghi Count[0].
public struct CountCandidatesJob : IJob
{
    [ReadOnly] public NativeArray<byte> Flags;
    [WriteOnly] public NativeArray<int> Count;

    public void Execute()
    {
        int result = 0;
        for (int i = 0; i < Flags.Length; i++)
            result += Flags[i];

        Count[0] = result;
    }
}

// Owner của NativeArrays và toàn bộ dependency graph.
public sealed class JobDependencyDemo : MonoBehaviour
{
    [Header("Input from Scene")]
    [SerializeField] private Transform observer;
    [SerializeField] private Transform[] targets;
    [SerializeField] private float[] baseThreats;

    [Header("Gameplay rule")]
    [SerializeField, Min(0.01f)] private float radius = 5f;
    [SerializeField, Min(0f)] private float threatMultiplier = 1f;
    [SerializeField, Range(0f, 1f)]
    private float minimumThreat = 0.5f;

    [Header("Job scheduling")]
    [SerializeField, Range(1, 128)] private int batchSize = 32;

    private NativeArray<Vector3> positions;
    private NativeArray<byte> valid;
    private NativeArray<float> baseThreat;
    private NativeArray<float> distanceSquared;
    private NativeArray<float> scaledThreat;
    private NativeArray<byte> flags;
    private NativeArray<int> count;

    private JobHandle completion;
    private bool pending;

    public int LastCandidateCount { get; private set; }

    private void OnEnable()
    {
        if (targets == null || targets.Length == 0 ||
            baseThreats == null ||
            baseThreats.Length != targets.Length)
        {
            Debug.LogError(
                "Targets và Base Threats cần cùng độ dài > 0.",
                this);
            enabled = false;
            return;
        }

        int length = targets.Length;

        // Buffers Persistent được tạo một lần và dùng lại.
        positions = new NativeArray<Vector3>(
            length, Allocator.Persistent);
        valid = new NativeArray<byte>(
            length, Allocator.Persistent);
        baseThreat = new NativeArray<float>(
            length, Allocator.Persistent);
        distanceSquared = new NativeArray<float>(
            length, Allocator.Persistent);
        scaledThreat = new NativeArray<float>(
            length, Allocator.Persistent);
        flags = new NativeArray<byte>(
            length, Allocator.Persistent);
        count = new NativeArray<int>(
            1, Allocator.Persistent);

        LastCandidateCount = 0;
        pending = false;
    }

    private void Update()
    {
        if (!positions.IsCreated || pending)
            return;

        // Giai đoạn 1: Main thread đọc UnityEngine.Transform.
        for (int i = 0; i < positions.Length; i++)
        {
            Transform target = targets[i];
            bool exists = target != null;
            valid[i] = (byte)(exists ? 1 : 0);
            positions[i] = exists
                ? target.position : Vector3.zero;

            // Clamp dữ liệu Inspector trước khi gửi job.
            float raw = baseThreats[i];
            baseThreat[i] = float.IsNaN(raw)
                ? 0f : Mathf.Clamp01(raw);
        }

        Vector3 center = observer != null
            ? observer.position : transform.position;
        float squaredRadius = radius * radius;
        int length = positions.Length;
        int batch = Mathf.Max(1, batchSize);

        // Giai đoạn 2: Hai job độc lập.
        var distanceJob = new DistanceSquaredJob
        {
            Positions = positions,
            Valid = valid,
            DistanceSquared = distanceSquared,
            Observer = center
        };

        var threatJob = new ThreatScaleJob
        {
            BaseThreat = baseThreat,
            ScaledThreat = scaledThreat,
            Multiplier = threatMultiplier
        };

        JobHandle distanceHandle =
            distanceJob.Schedule(length, batch);
        JobHandle threatHandle =
            threatJob.Schedule(length, batch);

        // Giai đoạn 3: C chỉ chạy khi cả A lẫn B xong.
        JobHandle bothReady = JobHandle.CombineDependencies(
            distanceHandle, threatHandle);

        var filterJob = new CandidateFilterJob
        {
            DistanceSquared = distanceSquared,
            ScaledThreat = scaledThreat,
            Flags = flags,
            MaximumDistanceSquared = squaredRadius,
            MinimumThreat = minimumThreat
        };

        JobHandle filterHandle =
            filterJob.Schedule(length, batch, bothReady);

        // Giai đoạn 4: D đọc flags sau khi C đã ghi.
        var counterJob = new CountCandidatesJob
        {
            Flags = flags,
            Count = count
        };

        completion = counterJob.Schedule(filterHandle);
        pending = true;

        // Bản demo không ép flush từng job nhỏ.
        // Có thể thử JobHandle.ScheduleBatchedJobs()
        // một lần sau cả nhóm nếu profiling chứng minh cần.
    }

    private void LateUpdate()
    {
        if (!pending)
            return;

        // Complete đợi D và tất cả ancestors của D: C, A, B.
        completion.Complete();
        pending = false;

        // Main thread có quyền đọc output trở lại.
        LastCandidateCount = count[0];
    }

    private void OnDisable()
    {
        // Được gọi khi owner kết thúc hoặc component bị tắt.
        if (pending)
        {
            completion.Complete();
            pending = false;
        }

        if (positions.IsCreated) positions.Dispose();
        if (valid.IsCreated) valid.Dispose();
        if (baseThreat.IsCreated) baseThreat.Dispose();
        if (distanceSquared.IsCreated) distanceSquared.Dispose();
        if (scaledThreat.IsCreated) scaledThreat.Dispose();
        if (flags.IsCreated) flags.Dispose();
        if (count.IsCreated) count.Dispose();
    }
}
```

### 7.1. Điểm cần đọc kỹ

| Vị trí trong code | Ý nghĩa |
| --- | --- |
| `OnEnable` | Kiểm dữ liệu Inspector, cấp bảy NativeArray Persistent, owner là một MonoBehaviour. |
| `Update — snapshot` | Đọc Transform/Inspector trên main, viết toàn bộ mảng đầu vào trước khi job nào bắt đầu. |
| `distanceJob.Schedule` | A có quyền đọc `positions`/`valid`, ghi `distanceSquared`. |
| `threatJob.Schedule` | B đọc `baseThreat`, ghi `scaledThreat`; không chạm output A. |
| `CombineDependencies` | Tạo điều kiện “**cả A và B đã hoàn tất**” cho C, không chờ đồng bộ trên main. |
| `filterJob.Schedule(..., bothReady)` | C đọc dữ liệu do hai producer tạo; ghi `flags[index]`. |
| `counterJob.Schedule(filterHandle)` | D chỉ có thể đọc flags sau C; ghi kết quả cuối vào `count[0]`. |
| `LateUpdate → Complete` | Đợi handle cuối, rồi mới đọc output trên main thread. |
| `OnDisable` | Complete job còn pending rồi Dispose mọi native buffer mà component sở hữu. |

**Không có thao tác trên GameObject trong các `Execute`.** Những phép toán `Vector3` trên value type và đọc/ghi NativeArray là công việc tính toán thuần. Khi muốn ứng dụng thật tấn công hoặc điều hướng NPC, hãy giữ ổn định danh tính target và áp dụng trong một hệ gameplay main-thread **sau khi kết quả sẵn sàng**.

### 7.2. Tại sao kết quả bằng 2?

| Mục tiêu | `distance²` | `threat×1` | Qua bán kính 5? | Qua ngưỡng 0,5? | Flag |
| --- | ---: | ---: | --- | --- | ---: |
| A `(3,0,4)` | 25 | 0,8 | Có, kể cả biên | Có | 1 |
| B `(6,0,0)` | 36 | 1,0 | Không | Có | 0 |
| C `(0,0,0)` | 0 | 0,2 | Có | Không | 0 |
| D `(-2,0,1)` | 5 | 0,7 | Có | Có | 1 |
| **Tổng** | | | | | **2** |

Đặt mảng Targets và Base Threats trong Inspector **theo cùng thứ tự**. Nếu bạn đổi thứ tự Targets nhưng không đổi Base Threats, kết quả có thể vẫn là một số hợp lệ nhưng **không còn đúng ý nghĩa**. Khi hệ phát triển, nên sử dụng cấu trúc dữ liệu/ID ổn định để tránh hai mảng song song bị lệch index.

### 7.3. Giới hạn được đặt rõ để tránh đánh lừa

- Bài lab **không hỗ trợ thay đổi độ dài Targets giữa Play Mode**. Muốn spawn/despawn động, cần Complete job pending, cập nhật capacity và tái tạo NativeArrays hoặc dùng data manager có active count/ID.
- Nếu một phần tử bị Destroy **sau snapshot nhưng trước áp dụng**, kết quả đại diện cho **snapshot lúc đầu frame**, không nhất thiết phù hợp với thế giới hiện tại. Trong game thật, kiểm identity/generation ID trước khi áp dụng action.
- Ví dụ chỉ xuất `LastCandidateCount`, không ghi kết quả xuống Animator/Physics/AI. Đây là **test về dữ liệu và phụ thuộc**, chưa phải enemy behavior system.
- Nếu bật/tắt component trong một tình huống phức tạp hoặc job scheduling ném ngoại lệ giữa chừng, code sản phẩm cần lớp owner **theo dõi cả những handle đã schedule một phần** để cleanup an toàn; bài lab giả định scheduling thành công trong cấu hình hợp lệ.
- Số job cố tình là bốn để dạy DAG; khi tối ưu production, có thể **gộp** phép tính và đo lại.

## 8. Điều gì xảy ra nếu bỏ dependency?

Hãy suy luận mà **không cố ý chạy code sai trên dữ liệu quan trọng**:

```text
ĐÚNG:
  A writes distanceSq ──┐
                        ├─ Combine ─► C reads both ─► D reads flags
  B writes threat ──────┘

SAI:
  Schedule A
  Schedule B
  Schedule C (không truyền dependencies)
  Schedule D (không phụ thuộc C)
  Main đọc count ngay lập tức
```

Khi bị thiếu dependency, các job có thể cố đọc output chưa được ghi, hoặc safety system báo xung đột **read/write access** đối với NativeContainer. Trong cấu hình thiếu kiểm tra an toàn, bug có thể cho kết quả lúc đúng lúc sai. **Không coi một lần chạy đúng là bằng chứng code an toàn.**

### 8.1. Các lỗi cần phân biệt

| Lỗi | Ví dụ | Cách sửa |
| --- | --- | --- |
| **Read-before-write** | C đọc `distanceSq` trong khi A còn ghi. | C phải phụ thuộc A. |
| **Partial join** | C đợi A nhưng không đợi B. | Dùng `CombineDependencies(A, B)`. |
| **Data race** | N workers cùng `count[0]++`. | Ghi flags per-index, reduction sau. |
| **Premature main access** | Đọc `flags[0]` trước khi C Complete. | Đợi handle liên quan, thường complete handle cuối. |
| **Dispose-while-in-use** | `positions.Dispose` khi A đang chạy. | Hoàn tất handle bao trùm mọi reader/writer trước khi Dispose. |
| **Stale result** | D trả output cho target đã despawn. | Snapshot có entity ID/generation và kiểm khi apply. |
| **False dependency** | Buộc B chờ A dù độc lập. | Bỏ cạnh không cần thiết; đo tác dụng sau thay đổi. |

Một DAG đúng chứa **đủ cạnh để bảo đảm tính đúng**, nhưng không thêm quan hệ thứ tự không cần thiết vì chúng có thể vô tình làm tuần tự hóa các phần việc có thể chạy song song.

## 9. Kiểm thử bằng dữ liệu cố định trước khi đo tốc độ

Test logic job không cần Scene. Đưa cả bốn struct Job ở mục 7 vào runtime assembly; tạo Edit Mode test assembly tham chiếu tới assembly đó. Dùng các vị trí/điểm threat cố định để kiểm pipeline.

Tạo `Assets/Tests/EditMode/JobDependencyTests.cs`:

```csharp
using NUnit.Framework;
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;

public sealed class JobDependencyTests
{
    [Test]
    public void Graph_CombinesTwoIndependentBranches()
    {
        const int length = 4;
        NativeArray<Vector3> positions = default;
        NativeArray<byte> valid = default;
        NativeArray<float> threat = default;
        NativeArray<float> distances = default;
        NativeArray<float> scaled = default;
        NativeArray<byte> flags = default;
        NativeArray<int> result = default;
        JobHandle lastHandle = default;

        try
        {
            positions = new NativeArray<Vector3>(
                length, Allocator.TempJob);
            valid = new NativeArray<byte>(
                length, Allocator.TempJob);
            threat = new NativeArray<float>(
                length, Allocator.TempJob);
            distances = new NativeArray<float>(
                length, Allocator.TempJob);
            scaled = new NativeArray<float>(
                length, Allocator.TempJob);
            flags = new NativeArray<byte>(
                length, Allocator.TempJob);
            result = new NativeArray<int>(
                1, Allocator.TempJob);

            positions[0] = new Vector3(3f, 0f, 4f);
            positions[1] = new Vector3(6f, 0f, 0f);
            positions[2] = Vector3.zero;
            positions[3] = new Vector3(-2f, 0f, 1f);

            for (int i = 0; i < length; i++)
                valid[i] = 1;

            threat[0] = 0.8f;
            threat[1] = 1.0f;
            threat[2] = 0.2f;
            threat[3] = 0.7f;

            var jobA = new DistanceSquaredJob
            {
                Positions = positions,
                Valid = valid,
                DistanceSquared = distances,
                Observer = Vector3.zero
            };
            var jobB = new ThreatScaleJob
            {
                BaseThreat = threat,
                ScaledThreat = scaled,
                Multiplier = 1f
            };

            JobHandle a = jobA.Schedule(length, 2);
            JobHandle b = jobB.Schedule(length, 2);
            JobHandle both = JobHandle.CombineDependencies(a, b);
            lastHandle = both;

            var jobC = new CandidateFilterJob
            {
                DistanceSquared = distances,
                ScaledThreat = scaled,
                Flags = flags,
                MaximumDistanceSquared = 25f,
                MinimumThreat = 0.5f
            };

            JobHandle c = jobC.Schedule(length, 2, both);
            lastHandle = c;

            var jobD = new CountCandidatesJob
            {
                Flags = flags,
                Count = result
            };
            lastHandle = jobD.Schedule(c);

            // Complete bao gồm tất cả dependencies A/B/C.
            lastHandle.Complete();

            Assert.That(flags[0], Is.EqualTo(1));
            Assert.That(flags[1], Is.EqualTo(0));
            Assert.That(flags[2], Is.EqualTo(0));
            Assert.That(flags[3], Is.EqualTo(1));
            Assert.That(result[0], Is.EqualTo(2));
        }
        finally
        {
            // Trong đường test bình thường, lastHandle bao gồm
            // tất cả job đã Schedule. Khi scheduling bị lỗi
            // giữa chừng, fixture production cần theo dõi
            // từng handle để cleanup đầy đủ.
            lastHandle.Complete();
            if (positions.IsCreated) positions.Dispose();
            if (valid.IsCreated) valid.Dispose();
            if (threat.IsCreated) threat.Dispose();
            if (distances.IsCreated) distances.Dispose();
            if (scaled.IsCreated) scaled.Dispose();
            if (flags.IsCreated) flags.Dispose();
            if (result.IsCreated) result.Dispose();
        }
    }
}
```

**Ý nghĩa:** nếu test này PASS, ta đã kiểm **dữ liệu và dependency của bốn job** trên một đầu vào xác định. Nó **không chứng minh** hệ GameObject snapshot đúng trong mọi Scene, rằng xử lý input/gameplay không race hoặc rằng bốn job nhanh hơn vòng for.

### 9.1. Các ca bổ sung cần tự viết

| Ca | Thay đổi input | Kết quả mong đợi |
| --- | --- | --- |
| Null target | `valid[1]=0` dù vị trí ở tâm. | `flags[1]=0`. |
| Trên biên radius | `P=(3,0,4), R=5`. | Flag bằng 1 nếu threat đạt ngưỡng; so sánh `<=`. |
| Dưới ngưỡng threat | `threat=0.49, min=0.5`. | Flag bằng 0. |
| Hệ số threat 0 | `Multiplier=0, min=0.5`. | Không mục tiêu nào đủ threat. |
| Nhiều lần chạy | Run test nhiều lần. | Flags và count giống nhau. |
| Input đảo thứ tự | Đổi đồng thời vị trí và threat theo cùng index. | Tổng không đổi, flags đổi vị trí tương ứng. |
| Không mục tiêu nào | Mảng rỗng. | Ở mức owner, không schedule; `LastCandidateCount=0`. |
| Disable owner giữa frame | Job đã schedule nhưng chưa `LateUpdate`. | `OnDisable` Complete rồi Dispose; không leak. |
| Spawn/despawn khi job pending | Đổi tập targets sau snapshot. | Không sử dụng kết quả cũ sai identity. |

**Không kiểm tính đúng bằng cách chỉ đếm kết quả.** Hai danh sách flags khác nhau vẫn có thể cùng count = 2; hãy assert **từng index** trong unit test, và so với CPU reference nếu dữ liệu lớn hơn.

## 10. Lên lịch xuyên frame: double buffer và kết quả trễ

Ví dụ chính **Complete trong LateUpdate cùng frame**. Đó là đường đi dễ hiểu, nhưng còn một lựa chọn: schedule tại frame N và áp dụng kết quả frame N+1, khi gameplay cho phép **trễ một frame**.

```mermaid
flowchart LR
    subgraph FRAME_N["Frame N"]
        S0["Main snapshot A"]
        J0["Job DAG dùng A"]
        O0["Main làm việc khác"]
        S0 --> J0
        S0 --> O0
    end
    subgraph FRAME_N1["Frame N+1"]
        C0["Complete jobs dùng A"]
        R0["Apply kết quả A"]
        S1["Snapshot vào buffer B"]
        C0 --> R0
        R0 --> S1
    end
    J0 --> C0
```

**Không dùng lại buffer A để ghi dữ liệu frame N+1 trong khi job N vẫn đọc nó.** Một thiết kế double buffer cần:

- Hai bộ input/output đủ capacity (hoặc các tập buffer có owner phù hợp).
- Mỗi bộ gắn với `JobHandle` và **tick ID / entity generation ID**.
- Hoàn thành job cũ **trước khi đọc/ghi lại vùng bộ nhớ đó**.
- Bỏ hoặc tái kiểm kết quả của target đã chết/despawn/thay Scene.
- Biết xử lý Pause, OnDisable, scene unload và async cancellation. `Schedule` một job không cung cấp API “hủy ngay” tùy ý; thường phải **Complete và bỏ qua kết quả**.

**Chọn latency theo gameplay:** AI perception có thể chịu trễ một frame; xác định va chạm authoritative, giao dịch hoặc sự kiện không thể lấy trạng thái cũ nếu yêu cầu kết quả ngay. Pipeline trễ có thể tăng overlap nhưng cũng **tăng memory và độ phức tạp**.

## 11. Race, dependency và tổ chức dữ liệu khi hệ thống lớn dần

### 11.1. Ai sở hữu vị trí NPC?

Trong bài lab, `Transform.position` là nguồn gốc. Mỗi frame, main sao chép vào `NativeArray<Vector3>`. Nếu game đã có simulation dữ liệu dạng native (ví dụ boids hoặc hệ chuyển động khác), có thể loại bỏ bước copy **khi có một source of truth rõ ràng**:

```text
Job Move writes Positions      (handle Move)
             |
             +--> Job Distance reads Positions (depends Move)
             |
             +--> Job VisualData reads Positions (depends Move)

Render/Transform sync trên main sau Complete của các job cần thiết.
```

Khi hai job chỉ **đọc cùng positions**, chúng có thể chạy song song sau Move. Khi một job khác muốn ghi lại positions, phải phụ thuộc vào **toàn bộ reader/writer chưa hoàn tất** theo contract an toàn.

### 11.2. Identity quan trọng như index

`NativeArray` dựa vào chỉ số. Nhưng một pool có thể tái sử dụng slot 17 cho NPC mới:

1. Frame N: job tính kết quả cho entity id `npc_17`, generation `4`.
2. NPC đó despawn; pool tái sử dụng index 17 cho entity generation `5`.
3. Frame N+1: job N Complete.
4. Nếu áp kết quả chỉ theo index 17, nó bị gán nhầm cho NPC mới.

**Cách sửa:** snapshot thêm ID/generation và chỉ apply nếu phiên bản entity hiện tại còn khớp. Job có thể xử lý numeric id như dữ liệu thuần, còn việc xác thực InstanceID/Component ownership ở main.

### 11.3. Native containers không tự ngăn mọi sai lầm

- Safety system kiểm nhiều xung đột truy cập container, nhưng **không suy luận ý nghĩa gameplay** của một `flag` bị stale.
- Code đọc/ghi **mutable static data**, unmanaged pointers hoặc dùng thuộc tính tắt safety có thể vượt khỏi bảo vệ mặc định và gây race nghiêm trọng.
- Một `NativeArray<T>` là struct chia sẻ vùng nhớ native; **copy struct không nhân bản buffer**. Dispose hai bản sao như hai owner độc lập có thể gây lỗi.
- `[ReadOnly]` và dependency không xử lý chuyện **sai owner** (hai service cùng tự cho rằng mình có quyền Dispose).
- Các API UnityEngine có thể có ngoại lệ thread-safe chuyên biệt; chỉ dùng dựa trên tài liệu API cụ thể, không suy từ việc thao tác với struct Vector3.

## 12. Phân biệt Job System, Burst và Data-Oriented Design

| Khái niệm | Giải quyết gì? | Không tự giải quyết gì? |
| --- | --- | --- |
| **Job System** | Lập lịch công việc và dependencies giữa threads. | Không tự thay cấu trúc GameObject thành mảng hiệu quả. |
| **NativeContainer** | Chứa dữ liệu unmanaged có safety/ownership contract. | Không tự giải phóng nếu owner không Dispose. |
| **Burst** | Biên dịch code/job tương thích sang native code tối ưu. | Không sửa dependency thiếu hoặc race. |
| **Data-oriented design** | Tổ chức dữ liệu theo hướng truy cập, cache locality và batch processing. | Không bắt buộc mọi hệ đều có job hoặc chuyển sang ECS. |
| **ECS/DOTS** | Mô hình entity/component data và hệ thống xử lý dựa trên data-oriented workflows. | Không phải điều kiện bắt buộc để dùng `Unity.Jobs` với MonoBehaviour. |

Trong Unity 6, tài liệu mới còn khuyến nghị **`IJobFor`** cho nhiều use case tương đương `IJobParallelFor`; bài lab chọn `IJobParallelFor` vì cú pháp `Schedule(length, batchSize, dependency)` dễ đọc và phổ biến trong nhiều phiên bản Unity. Khi dự án đã dùng phiên bản API mới, có thể chuyển sang `IJobFor.ScheduleParallel` tương ứng **sau khi kiểm package/version**, nhưng **quan hệ dependency và quy tắc quyền truy cập không thay đổi về bản chất**.

**Không nhầm “Job System” với “đa luồng tự do”.** Job là value-type work unit với dữ liệu được khai báo rõ; không tùy ý tạo thread, dùng managed object graph hoặc gọi Unity Scene APIs từ worker.

## 13. Profiler: kiểm đồ thị thực tế có đúng kỳ vọng?

Một DAG đúng về logic chưa chắc cho performance tốt. Bật **Profiler > CPU Usage > Timeline** trong Development Player; xem Main Thread và các Job Worker threads.

| Quan sát | Ý nghĩa khả dĩ | Kiểm tiếp |
| --- | --- | --- |
| Hai job A/B chạy chồng lấn. | Không có dependency trực tiếp và worker đủ khả năng thực thi song song. | C đợi cả hai hay chạy sớm? |
| C bắt đầu sau khi cả A/B hoàn tất. | DAG phụ thuộc đã được scheduler tôn trọng. | C có đáng là job riêng hay gộp được? |
| D/Complete chặn main lâu. | Job trước chưa hoàn thành, worker bận hoặc Complete đặt sớm. | Critical path, schedule time, batch size, Main active time. |
| Worker ít bận khi main Copy Transform lâu. | Snapshot là nút thắt. | Tối ưu nguồn dữ liệu trước khi thêm job. |
| Nhiều job 0,01 ms nhưng Schedule lớn. | Công việc quá nhỏ so overhead. | Gộp job, dùng CPU loop hoặc giảm số Schedule. |
| Native Memory tăng sau nhiều lần enable/disable. | Persistent containers không Dispose đúng. | Kiểm owner/IsCreated, Memory Profiler, Pending Handle. |
| Có safety exception. | Xung đột read/write, Dispose sớm, ghi sai index. | Sửa contract và handles, không tắt safety. |

### 13.1. Marker và phép đo

Ở bài lab, có thể đặt `ProfilerMarker` quanh **Snapshot, ScheduleGraph, Complete, Apply** để tách từng giai đoạn. Nếu muốn biết mỗi job thực chạy lúc nào, xem **worker lanes** và tên jobs do Profiler hiển thị; một marker đặt quanh `Schedule` **chỉ đo chi phí gọi Schedule**, không phải toàn bộ thời gian worker thực thi.

Để so công bằng:

1. Dùng cùng Scene, số Targets, vị trí, camera và thiết bị.
2. Bỏ qua giai đoạn Editor/Player warm-up.
3. Chụp nhiều frame ổn định và spike, ghi median/p95, CPU main active và wait.
4. So với một **CPU baseline cùng thuật toán**, không chỉ riêng worker compute time.
5. Kiểm kết quả gameplay đồng nhất trước khi đánh giá tốc độ.

Nếu GPU/VSync mới là nút thắt, việc job giảm CPU không nhất thiết tăng FPS. **Mục tiêu của bài vẫn là dependency và tính đúng**; tối ưu hiệu năng là bước kiểm chứng tiếp theo.

## 14. Troubleshooting theo loại lỗi

| Hiện tượng | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| Báo “previous job writes to NativeArray”. | Một reader được schedule khi writer chưa có dependency hoặc writer song song. | Nối JobHandle writer vào reader; cân nhắc CombineDependencies. |
| C cho output thay đổi thất thường. | Thiếu dependency từ A **hoặc** B, input thay giữa lúc chạy. | Kiểm DAG, snapshot và quyền truy cập. |
| C luôn đọc giá trị mặc định. | Job chưa chạy xong; dùng output trước Complete hoặc chưa nối đúng. | Chờ handle cuối; assert từng index. |
| Count sai dù flags đúng. | D chạy trước C hoặc reduction bị nhiều worker ghi chung. | D.Schedule(C), IJob reduction một writer. |
| Unity báo container disposed. | Dispose sớm, copy struct rồi Dispose hai lần. | Một owner, Complete → Dispose. |
| Memory leak sau chuyển Scene. | Persistent NativeArrays của service sống ngoài Scene hoặc không cleanup. | Gắn lifecycle owner đúng Scene/service; kiểm OnDisable/OnDestroy. |
| `IJobParallelFor` lỗi khi gọi `GetComponent`. | Unity object reference/managed API trong job. | Đọc Component trên main vào NativeArray thuần. |
| Schedule báo length/index problem. | Arrays không cùng length, target list đổi sau allocation. | Validate length/capacity, reallocate có kiểm soát. |
| Chọn sai target khi despawn/spawn. | Output áp bằng index cũ. | ID + generation trong snapshot, kiểm khi apply. |
| Job worker gần như không hoạt động. | N nhỏ, tasks quá nhanh hoặc jobs chưa được dispatch sớm. | Xem batch/schedule/flush, so CPU loop. |
| `Complete` dài hơn dự kiến. | Dependencies nhiều, job chạy trễ, worker bận. | Timeline, đặt Schedule sớm và Complete muộn khi có việc độc lập. |
| Test PASS riêng nhưng build Player sai. | Khác scripting backend/worker scheduling làm lộ race. | Giữ safety trong dev, kiểm device Player, không dựa thứ tự Execute. |
| GC ít nhưng Native Memory tăng. | NativeArray/NativeList leak, không liên quan GC managed. | Tìm owner và Dispose. |
| Thêm Burst làm sai logic số thực. | Sai race hoặc giả định thứ tự/float associativity. | Test kết quả có tolerance hợp lý; phân biệt sai logic và rounding. |
| Scene bị unload trong lúc job pending. | Destroy/Dispose ở owner trước job hoàn tất. | Complete/Cancel consuming results theo contract, sau đó dọn NativeContainers. |

**Cách gỡ lỗi tuần tự:** kiểm **đầu vào** → quyền **Read/Write** → các cạnh **A/B → C → D** → **Complete** → owner **Dispose** → identity của object khi áp dụng → mới xem Profiler.

## 15. Bài tập tự kiểm tra

Các bài độc lập. Tự trả lời trước khi xem đáp án.

### Bài 1 — Vẽ đúng DAG

A ghi `distances`, B ghi `threats`; C đọc cả hai và ghi `flags`; D đếm flags. A và B độc lập. Những cạnh phụ thuộc nào là bắt buộc? Có cần gọi Complete(A) rồi Complete(B) trước khi schedule C không?

### Bài 2 — Read/Read

Hai job đều chỉ đọc `NativeArray<Vector3> positions` và ghi hai output khác nhau. Có thể chạy song song không? Cần annotation nào cho `positions`?

### Bài 3 — Read/Write

Job A ghi `positions`, Job B tính khoảng cách từ `positions`. Nếu chúng được schedule độc lập, lỗi có thể xảy ra là gì? Tham số nào phải truyền khi Schedule B?

### Bài 4 — Race reduction

100 iteration cùng chạy `counter[0]++`. Vì sao kết quả có thể khác 100? Nêu một cách thay thế mà không cần C# lock bên trong job.

### Bài 5 — API hoàn tất

`handle.IsCompleted == true`, vậy main có thể bỏ qua `handle.Complete()` rồi Dispose NativeArray không? Vì sao?

### Bài 6 — Tính dữ kiện

Với `Observer=(0,0,0)`, `radius=5`, `minimumThreat=0.5`, `multiplier=1`: A `(3,0,4),0.8`; B `(6,0,0),1.0`; C `(0,0,0),0.2`; D `(-2,0,1),0.7`. Có bao nhiêu ứng viên hợp lệ và là những ai?

### Bài 7 — NativeArray lifetime

MonoBehaviour tạo `NativeArray<byte>` bằng `Allocator.Persistent`, schedule job, sau đó bị disable ngay trong frame khi job vẫn chạy. Trình tự cleanup nào đúng?

### Bài 8 — Missing dependency

Một bạn viết `JobHandle.CombineDependencies(a, b)` nhưng quên **truyền handle kết hợp vào `filter.Schedule`**. DAG thực tế có bảo đảm C chờ A/B không? Thao tác tạo handle có đủ không?

### Bài 9 — Frame latency

Frame N có output cho slot 7; trước frame N+1, slot đó bị tái sử dụng cho NPC khác. Vì sao ứng dụng output theo index 7 là nguy hiểm? Cần snapshot thêm gì?

### Bài 10 — Thiết kế production

Với chỉ 20 mục tiêu và bốn job chạy mất nhiều thời gian Schedule/Complete hơn cả tính toán, bạn nên giữ bốn job vì “đã song song” hay cân nhắc phương án gì? Đo những số liệu nào để quyết định?

### Tự đối chiếu

1. **Bài 1:** A → C, B → C, C → D. C dùng `CombineDependencies(a,b)`; D phụ thuộc C. Không cần Complete(A/B) trên main trước khi schedule C.
2. **Bài 2:** Có thể, nếu không có writer khác đang truy cập; đánh dấu `[ReadOnly]` cho `positions` trong cả hai job. Hai output độc lập.
3. **Bài 3:** Data race/read dữ liệu chưa hoàn chỉnh hoặc safety exception. Schedule B với **handle A** làm dependency.
4. **Bài 4:** `++` là read-modify-write không atomic; nhiều worker ghi chồng. Ghi `flags[index]` rồi reduction job `IJob` (hoặc tổng hợp main sau Complete).
5. **Bài 5:** Không. `IsCompleted` không thay `Complete` để khôi phục ownership/safety bookkeeping; Complete trước khi truy cập hoặc Dispose theo đường đồng bộ phù hợp.
6. **Bài 6:** **2 — A và D**; B xa hơn radius, C dưới ngưỡng threat.
7. **Bài 7:** Owner ghi nhận handle cuối → `Complete()` pending job → bỏ qua result nếu owner đã đóng → `Dispose()` NativeArrays. Không set container về default trước khi Dispose.
8. **Bài 8:** Không. `CombineDependencies` chỉ tạo **handle**, phải truyền nó làm `dependsOn` của `Schedule` C; nếu không đồ thị scheduler không có cạnh cần thiết.
9. **Bài 9:** Slot/index có thể đổi identity dù cùng số. Snapshot **stable entity ID + generation/tick ID** và kiểm khớp trước khi apply.
10. **Bài 10:** Gộp các phép tính vào một job, dùng `IJobFor`/for thường hoặc giữ CPU loop; so **end-to-end frame time, main wait, worker activity, snapshot cost, GC/native memory và correctness** trên Player target.

## 16. Checklist triển khai và nguồn tham khảo

- [ ] Trước khi code, đã vẽ **DAG của input–output** và xác định mọi dependency thật sự.
- [ ] Mỗi job có bảng **reads/writes** rõ; buffer đọc được đánh dấu `[ReadOnly]`, output riêng per-index.
- [ ] Không truyền tùy ý GameObject/MonoBehaviour/Transform/managed references vào `Execute`.
- [ ] Đã kiểm từng `IJobParallelFor.Execute(index)` không phụ thuộc thứ tự và không ghi chung một ô.
- [ ] Những job độc lập không bị nối thứ tự giả; những producer/consumer phụ thuộc được nối đúng `JobHandle`.
- [ ] Khi một consumer cần nhiều producer, dùng `CombineDependencies` **và truyền kết quả vào Schedule**.
- [ ] Reduction/aggregation có writer xác định, không race trên `count[0]`.
- [ ] Main thread snapshot dữ liệu **trước schedule** và chỉ sử dụng output **sau Complete**.
- [ ] `IsCompleted` không bị dùng thay cho `Complete`; không gọi Complete quá sớm nếu còn việc độc lập.
- [ ] NativeArrays cùng length/capacity và được khởi tạo đủ trước khi job đọc.
- [ ] Mọi NativeArray có owner/allocator, Complete trước Dispose; TempJob không sống quá vòng đời cho phép.
- [ ] OnDisable/OnDestroy/scene unload xử lý job pending, không để worker chạm memory đã free.
- [ ] Khi dùng buffer xuyên frame, có kế hoạch double buffer + entity/tick generation chống stale result.
- [ ] Có test dữ liệu cố định và assert **từng flag**, không chỉ một tổng hợp ngẫu nhiên.
- [ ] Đã chạy safety checks, Edit Mode test và Player test trên target khi có thay đổi scheduling.
- [ ] Đo Timeline Main/Worker lanes, Schedule/Complete wait, GC/native memory và frame p95 trước khi gộp/tách jobs để tối ưu.
- [ ] Cấu trúc job đáp ứng gameplay thật; khi quá ít phần tử, **CPU loop có thể là phương án đúng hơn**.

### Tài liệu chính thức Unity

- [Unity — Job dependencies (Unity 6)](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/programming-distribute-work-threads/job-system/job-dependencies): truyền handle, phụ thuộc và CombineDependencies.
- [Unity — Introduction to NativeContainer](https://docs.unity.com/en-us/engine/6000.6/manual/scripting/programming-distribute-work-threads/job-system/thread-safe-types/native-container): ReadOnly, ownership và allocators.
- [Unity — IJobParallelFor](https://docs.unity3d.com/ja/6000.0/ScriptReference/Unity.Jobs.IJobParallelFor.html): Execute(index), Schedule và batchSize.
- [Unity — IJobFor](https://docs.unity.cn/6000.2/Documentation/ScriptReference/Unity.Jobs.IJobFor.html): biến thể API cho for-like jobs ở bản Unity mới.
- [Unity — IJob](https://docs.unity.com/en-us/engine/6000.0/script-reference/unity/jobs/ijob): reduction/tác vụ có một Execute.
- [Unity — Create and run a job](https://docs.unity.cn/Manual/JobSystemCreatingJobs.html): Schedule, Complete và quản lý data access.
- [Unity — NativeArray.Dispose](https://docs.unity.com/en-us/engine/6000.3/script-reference/unity/collections/nativearray1/dispose): giải phóng NativeContainer và Dispose(JobHandle).
- [Unity — ScheduleBatchedJobs](https://docs.unity3d.com/ja/current/ScriptReference/Unity.Jobs.JobHandle.ScheduleBatchedJobs.html): flush batch khi cần.

**Ghi nhớ:** Job System không có khả năng tự suy luận rằng “C cần chờ A và B” từ ý nghĩa gameplay; bạn phải thể hiện điều đó bằng **NativeContainer read/write annotations và JobHandle dependencies**. Một DAG đúng cho phép A/B độc lập, C chạy sau cả hai, D chạy sau C; main đọc kết quả **chỉ sau Complete**.

Trong **GAME_UNITY**, hãy bắt đầu với **quy tắc dữ liệu và ownership**, rồi mới thêm worker: **snapshot trên main → khai báo reads/writes → schedule DAG → Complete tại điểm tiêu thụ → apply đúng entity → Dispose theo owner → kiểm test và Profiler**. Cách làm này giúp bạn vừa dùng được lợi thế của dữ liệu định hướng và Job System, vừa tránh race, kết quả sai và native memory leak.
