# Quản lý NativeContainer, cấp phát và thời điểm Dispose

## 1. NativeContainer giải quyết điều gì trong Unity Jobs?

Một game Unity có 20.000 viên đạn, hàng trăm NPC và nhiều phép tính khoảng cách cần chạy mỗi frame. Dữ liệu gameplay ban đầu nằm trong `MonoBehaviour`, `Transform` và `List<T>` của C#. Khi đưa phép tính sang **Unity Job System**, các job chạy ngoài main thread **không thể tùy tiện đọc/ghi GameObject hoặc UnityEngine.Object**. Ta thường cần chuyển một phần dữ liệu sang cấu trúc liên tục trong bộ nhớ để job xử lý an toàn.

`NativeArray<T>`, `NativeList<T>`, `NativeParallelHashMap<TKey, TValue>` và các **NativeContainer** khác cung cấp cách quản lý vùng nhớ native phục vụ công việc này. Chúng tạo khả năng xử lý dữ liệu bằng Job System và có thể kết hợp **Burst** để tối ưu tính toán, nhưng đánh đổi bằng trách nhiệm về **vòng đời bộ nhớ, dependency và thời điểm Dispose**.

Một lỗi quan trọng là:

> Job vẫn đang đọc mảng trong worker thread, nhưng `MonoBehaviour.OnDisable()` đã gọi `Dispose()` trên mảng đó.

Một lỗi khác ít dễ thấy hơn: tạo `NativeArray` mới trong mỗi `Update()` mà quên Dispose khi một nhánh `return` hoặc exception xảy ra. Trên thiết bị đích, lỗi có thể biểu hiện thành memory growth, crash, dữ liệu hỏng hoặc kết quả không ổn định.

Bài này thuộc chương **Jobs và dữ liệu** của module `GAME_UNITY`. Nó liên hệ trực tiếp với C#, `MonoBehaviour`, prefab/Scene, quản lý tài nguyên, tính toán AI/vật lý tự viết và đo CPU/bộ nhớ trên thiết bị phát hành.

Sau bài học, bạn có thể:

1. Giải thích NativeContainer và vì sao **không được coi nó là List C# có GC**.
2. Chọn `Allocator.Temp`, `Allocator.TempJob` hay `Allocator.Persistent` theo thời gian sử dụng.
3. Phân biệt **bộ nhớ được cấp phát**, **struct container giữ handle**, **view/alias** và **owner có trách nhiệm giải phóng**.
4. Dùng `JobHandle.Complete()` hoặc `Dispose(JobHandle)` để sắp xếp đúng thứ tự job và cleanup.
5. Áp dụng lifecycle `OnEnable`/`OnDisable`/`OnDestroy` khi một Component giữ Persistent container.
6. Phát hiện leak, double-dispose, use-after-dispose, race condition bằng safety checks, Profiler và phép thử lặp.

## 2. Mô hình tư duy: dữ liệu sống ngoài managed heap

```mermaid
flowchart TD
    Owner[Owner: MonoBehaviour / System / Feature] --> Allocate[Cấp phát NativeContainer]
    Allocate --> Buffer[Native memory: NativeArray / NativeList]
    Owner --> Schedule[Schedule job và lưu JobHandle]
    Buffer --> Job[Worker job đọc / ghi vùng nhớ]
    Schedule --> Job
    Job --> Complete[JobHandle.Complete hoặc dependency]
    Complete --> Read[Đọc kết quả an toàn]
    Read --> Dispose[Dispose ngay hoặc theo JobHandle]
    Dispose --> Invalid[Không còn sử dụng container]
```

`NativeArray<float3>` là **struct** mô tả một vùng nhớ native, không phải mảng managed `float3[]`. Bản thân struct có thể được sao chép như một giá trị C#, nhưng các bản sao có thể **trỏ vào cùng một vùng dữ liệu**.

| Đối tượng | Nằm ở đâu? | Ai giải phóng? |
| --- | --- | --- |
| `float[]` hoặc `List<float>` | Managed memory (GC heap) | GC theo reachability; vẫn có vấn đề allocation/GC nếu lạm dụng. |
| `NativeArray<float>` dùng allocator | Bộ nhớ native có handle/safety metadata | **Code sở hữu** phải gọi `Dispose` đúng một lần sau khi mọi job phụ thuộc kết thúc. |
| `NativeSlice<T>` hoặc view tạo từ container khác | View vào dữ liệu do container khác sở hữu | Không tự giải phóng backing buffer; owner container gốc chịu trách nhiệm. |
| `NativeList<T>` | Native buffer có count/capacity, có thể resize theo API | Owner của NativeList phải Dispose; các view trích từ list có thể mất hiệu lực khi resize. |
| `NativeParallelHashMap<K,V>` | Vùng nhớ native quản lý hash table | Owner chịu trách nhiệm Dispose; truy cập song song phải theo quy tắc container và job. |
| `JobHandle` | Handle theo dõi dependency/scheduling | Không phải vùng nhớ của container, nhưng giúp bảo đảm không Dispose quá sớm. |

### Điều quan trọng về GC

GC quản lý **tham chiếu managed**, không thể thay việc dọn bộ nhớ được cấp phát qua `Allocator.Persistent`/`TempJob`. Khi Component bị Destroy, đừng mong GC tự biết phải giải phóng một `NativeArray` do script bỏ quên.

Ngược lại, việc tạo và Dispose NativeContainer đúng không nhất thiết khiến **reserved process memory** lập tức giảm: native allocator có thể giữ capacity. Vì vậy khi kiểm tra leak phải kết hợp **container count/lifecycle**, Unity Profiler, Memory Profiler và memory footprint của hệ điều hành.

## 3. Ba allocator: chọn theo vòng đời, không chọn theo cảm giác

| Allocator | Thời gian sử dụng dự kiến | Ví dụ phù hợp | Lưu ý |
| --- | --- | --- | --- |
| `Allocator.Temp` | Cực ngắn, thường trong phạm vi frame/hàm | Tính toán tạm đồng bộ trên main thread hoặc scratch cục bộ được API cho phép | Không dùng để truyền dữ liệu sống qua nhiều frame hay schedule job cần giữ buffer; không lưu làm field lâu dài. |
| `Allocator.TempJob` | Vùng nhớ dùng cho các job ngắn | Đầu vào/đầu ra của một job hoặc pipeline job ngắn | Theo hướng dẫn Unity phổ biến cần Dispose trong **4 frame**; Editor có thể cảnh báo nếu sống quá lâu. |
| `Allocator.Persistent` | Vùng nhớ sống lâu hơn nhiều frame | Buffer AI, dữ liệu simulation, pool/native cache thuộc Scene/session | Cấp phát thường đắt hơn Temp; bắt buộc định nghĩa owner và cleanup đúng vòng đời. |

**TempJob trong bốn frame** là một quy tắc an toàn/lifetime phổ biến của Unity Collections, **không phải lời hứa rằng job tự hoàn thành sau bốn frame**. Nếu workload có thể kéo dài qua nhiều frame hoặc đang chờ streaming, chọn `Persistent` và thiết kế dependency rõ ràng.

**Temp không dùng để vượt qua giới hạn:** Allocator.Temp không phải “TempJob nhanh hơn nên có thể giữ đến lúc worker thread xong”. Giữ buffer Temp ngoài thời gian hợp lệ hoặc truyền nó sang job không phù hợp có thể tạo lỗi safety khó tái hiện, đặc biệt trên Player build không bật tất cả kiểm tra.

### Quy tắc chọn nhanh

```text
Cần NativeContainer?
  ├─ Không: dữ liệu nhỏ, thuần C#, chỉ dùng đồng bộ -> có thể không cần.
  └─ Có:
      ├─ Scratch cục bộ trong phạm vi rất ngắn -> Temp.
      ├─ Job ngắn, bảo đảm Dispose đúng hạn -> TempJob.
      └─ Dùng nhiều frame / Scene / session -> Persistent + owner.
```

**Đừng chọn Persistent chỉ để khỏi nghĩ về Dispose.** Persistent vẫn leak nếu không dọn và có thể khiến bộ nhớ luôn cao hơn cần thiết. Đừng chọn TempJob cho buffer của một loading pipeline có thể treo nhiều giây.

## 4. Ownership: mỗi allocation cần một người chịu trách nhiệm

Khái niệm quan trọng nhất là **quyền sở hữu vùng nhớ (ownership)**. Một hệ có thể truyền `NativeArray` cho nhiều job cùng đọc, nhưng chỉ **một owner rõ ràng** chịu trách nhiệm cuối cùng gọi Dispose.

| Tình huống | Owner được khuyến nghị | Thời điểm Dispose |
| --- | --- | --- |
| Một batch tính khoảng cách khi spawn | Hàm điều phối batch | Sau khi complete/read kết quả hoặc schedule cleanup phụ thuộc job. |
| Bộ đệm chuyển động 5.000 NPC | System/Component giữ buffer | Khi session/Scene kết thúc, hoặc resize theo quy trình có Complete và migrate. |
| Cache kết quả tìm đường qua nhiều lượt | Hệ Navigation data | Khi cache bị invalidated hoặc owner ngừng hoạt động. |
| Buffer trong một job chain | Controller tạo pipeline | Sau **job cuối cùng đọc/ghi buffer**, không phải sau job đầu tiên. |
| Một `NativeSlice` từ NativeArray | Owner NativeArray gốc | Slice chỉ là view; không giải phóng riêng backing memory. |
| Buffer do đối tượng pool giữ | Pool manager hoặc instance owner theo thiết kế | Khi pool clear/destroy, không nhất thiết mỗi lần Disable. |

### Bẫy sao chép struct

```csharp
var a = new NativeArray<int>(8, Allocator.Persistent);
var b = a; // Bản sao struct: thường tham chiếu cùng backing buffer.

// Không làm:
// a.Dispose();
// b.Dispose(); // Double-dispose/use-after-dispose.

a.Dispose();
// Sau đây không được đọc b[0], không được coi b là owner khác.
```

**Không xem `IsCreated` là cơ chế ownership độc lập cho mọi alias.** Một bản sao struct có thể giữ metadata/pointer đã cũ sau khi bản chính bị Dispose; safety checks có thể phát hiện truy cập bất hợp lệ, nhưng không được thiết kế hai “owner” gọi Dispose dựa trên `IsCreated` của từng bản sao.

Một **quy ước đơn giản** là đặt tên và giới hạn scope của owner, không cung cấp API public cho code khác tự ý `Dispose`. Nếu trả view ra ngoài, phải nêu view chỉ sống tới lúc owner thay buffer hoặc Dispose.

## 5. Ví dụ đầu tiên: một job ngắn với TempJob và try/finally

Bài thử: có `N` giá trị vận tốc, tính bình phương từng giá trị bằng một `IJobParallelFor`. Cả input/output là NativeArray, job chỉ nhận dữ liệu unmanaged; không đụng `Transform` hoặc `GameObject`.

### `SquareValuesJob.cs`

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;

// Bỏ [BurstCompile] nếu project chưa cài Burst package.
[BurstCompile]
public struct SquareValuesJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> Input;
    [WriteOnly] public NativeArray<float> Output;

    public void Execute(int index)
    {
        float x = Input[index];
        Output[index] = x * x;
    }
}
```

Ở đây `[ReadOnly]`/`[WriteOnly]` khai báo ý định truy cập để hệ thống safety/dependency kiểm tra; chúng không thay thế quy tắc thuật toán. Mỗi invocation `Execute(index)` chỉ ghi `Output[index]`, không ghi phần tử của thread khác. `[BurstCompile]` là tối ưu **tùy package**; mã dưới dùng Job System cả khi bạn chưa muốn bật Burst.

### `ShortJobRunner.cs`

```csharp
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;

public sealed class ShortJobRunner : MonoBehaviour
{
    [SerializeField, Min(1)] private int sampleCount = 4096;

    [ContextMenu("Run TempJob Safely")]
    public void RunOnce()
    {
        var input = new NativeArray<float>(
            sampleCount, Allocator.TempJob);
        var output = new NativeArray<float>(
            sampleCount, Allocator.TempJob);

        JobHandle handle = default;
        bool scheduled = false;

        try
        {
            for (int i = 0; i < input.Length; i++)
                input[i] = i * 0.01f;

            var job = new SquareValuesJob
            {
                Input = input,
                Output = output
            };

            handle = job.Schedule(sampleCount, 64);
            scheduled = true;

            // Chỉ đọc output sau khi job đã hoàn tất.
            handle.Complete();
            Debug.Log(
                $"Square result at last index: " +
                $"{output[output.Length - 1]:F3}", this);
        }
        finally
        {
            // Bảo đảm không Dispose khi worker còn dùng buffer.
            if (scheduled) handle.Complete();
            if (output.IsCreated) output.Dispose();
            if (input.IsCreated) input.Dispose();
        }
    }
}
```

### Vì sao cần `finally` và `Complete()`?

1. `Dispose()` là trách nhiệm của code tạo allocation. Nếu validation, log hoặc nhánh code thất bại giữa chừng, `finally` giúp cleanup vẫn được thực hiện.
2. Khi job đã được schedule, **không được đọc/ghi** input/output đồng thời trái với dependency và không được Dispose trước khi job xong.
3. `handle.Complete()` giúp bảo đảm những công việc phụ thuộc trực tiếp vào handle hoàn tất, giải quyết sync và cho phép main thread đọc kết quả an toàn.
4. Nếu output chỉ cần trong một lượt, dispose ngay sau khi đọc, thay vì giữ hai mảng TempJob qua nhiều frame.

**Giới hạn thực hành:** ví dụ này schedule rồi Complete ngay, nên có thể tạo **điểm chờ main thread**. Nó được viết để làm rõ lifecycle, **không phải mẫu hiệu năng tối ưu cho mọi job**. Trong dự án thực, hãy schedule đủ sớm, làm công việc độc lập rồi Complete tại **điểm sử dụng dữ liệu cuối cùng**.

**Lưu ý exception:** lỗi safety hoặc exception bên trong job có thể có cơ chế báo khác exception C# thông thường theo Burst/Jobs/Player. `finally` không phải công cụ tự phục hồi vùng nhớ đã bị ghi sai; phải xử lý lỗi gốc và kiểm thử dưới safety checks.

## 6. JobHandle: quy tắc phụ thuộc quyết định thời điểm Dispose

`JobHandle` không chỉ biểu thị “một tác vụ đang chạy”, mà còn giúp mô tả **job nào cần kết quả của job khác**.

```mermaid
flowchart LR
    Input[Input NativeArray] --> A[Job A: đọc input, ghi intermediate]
    A --> HA[Handle A]
    HA --> B[Job B: đọc intermediate, ghi result]
    B --> HB[Handle B]
    HB --> Complete[Complete B và các dependency]
    Complete --> Read[Main thread đọc result]
    Read --> Dispose[Dispose các buffers còn lại]
```

### Job chain: A → B

Giả sử job A tạo một mảng vị trí mới, job B tính độ dài của từng vị trí. Ta phải truyền `handleA` như dependency khi schedule B:

```csharp
JobHandle handleA = jobA.Schedule(count, 64);
JobHandle handleB = jobB.Schedule(count, 64, handleA);

// Job B và toàn bộ dependency A phải hoàn tất
// trước khi main thread đọc kết quả của B.
handleB.Complete();
```

Đây là **khung mã minh họa**, giả định `jobA`/`jobB` đã được tạo và chia sẻ đúng container; không thể copy nguyên đoạn mà không khai báo job/data. Cú pháp `Schedule(arrayLength, innerloopBatchCount, dependsOn)` dành cho `IJobParallelFor`.

**Không Dispose intermediate sau A nếu B còn đọc.** Thời điểm an toàn là sau **job cuối cùng sử dụng**. Nếu một buffer được ba job cùng đọc, dependency cleanup phải chờ **tất cả** các reader/writer liên quan.

### Kết hợp nhiều JobHandle

Khi hai job độc lập chạy song song và cùng truy cập dữ liệu cho một giai đoạn tiếp theo, sử dụng API kết hợp dependency như `JobHandle.CombineDependencies` khi phù hợp, rồi schedule job sau với combined handle. Quy tắc cốt lõi: **đọc và ghi trên cùng vùng nhớ phải có thứ tự truy cập hợp lệ**, không “hy vọng” jobs chạy lần lượt vì được schedule ở hai dòng C# kế nhau.

## 7. Dispose(JobHandle): dọn bộ nhớ mà không buộc chờ ngay

Nhiều NativeContainer hỗ trợ `Dispose(JobHandle inputDeps)`. Thay vì `Complete()` tức thì rồi `Dispose()` trên main thread, ta **schedule một job cleanup** chỉ chạy sau dependency được truyền.

### `DeferredDisposalExample.cs`

```csharp
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;

public sealed class DeferredDisposalExample : MonoBehaviour
{
    [ContextMenu("Run Deferred Disposal")]
    public void Run()
    {
        const int count = 1024;
        var input = new NativeArray<float>(
            count, Allocator.TempJob);
        var output = new NativeArray<float>(
            count, Allocator.TempJob);

        for (int i = 0; i < count; i++)
            input[i] = i;

        JobHandle work = new SquareValuesJob
        {
            Input = input,
            Output = output
        }.Schedule(count, 64);

        // Không đọc input từ thời điểm này: dọn sau work.
        JobHandle inputCleanup = input.Dispose(work);

        // Complete cleanup cũng bảo đảm work (dependency) xong.
        inputCleanup.Complete();

        // output CHƯA bị Dispose, có thể đọc khi job đã hoàn tất.
        Debug.Log($"Output[10] = {output[10]}", this);
        output.Dispose();
    }
}
```

**Chú ý quan trọng:**

- `Dispose(work)` **không có nghĩa buffer đã được free ngay tại lời gọi**. Nó trả về một JobHandle đại diện cho cleanup sau `work`.
- Sau khi schedule Dispose, code không được tiếp tục dùng container đó, dù một bản sao struct/`IsCreated` trông như còn tồn tại. Chờ `inputCleanup.Complete()` trước khi coi cleanup thật sự xong.
- Trong ví dụ này, `inputCleanup.Complete()` vẫn đồng bộ tại chỗ vì cần output để log. Lợi ích của deferred dispose rõ hơn khi có **công việc độc lập** giữa schedule và điểm Complete, hoặc khi container không cần đọc lại.
- **Đừng Dispose output trước khi work hoàn tất.** Nếu chỉ cần dọn mà không đọc kết quả, có thể schedule disposal cho cả input và output với dependency phù hợp rồi Complete các cleanup handles tại lifecycle boundary.
- Đoạn code tập trung minh họa API; một pipeline production cần thêm xử lý khi **schedule thất bại**, quản lý handle khi shutdown và chính sách exception/cleanup để tránh leak nếu một bước sau schedule ném lỗi.

### Cách lựa chọn

| Tình huống | Phương án |
| --- | --- |
| Main thread cần đọc kết quả **ngay** | `handle.Complete()` → đọc → `Dispose()` trong cleanup. |
| Không cần dữ liệu nữa sau job | `container.Dispose(handle)`; theo dõi cleanup handle tới lúc hoàn tất. |
| Một buffer dùng cho nhiều frame | `Allocator.Persistent`; giữ buffer và complete mọi handle trước Dispose ở lifecycle boundary. |
| Hai job cùng đọc buffer và đang chạy song song | Kết hợp dependencies/handles trước khi schedule Dispose. |
| Job bị cancel/Scene unload | Unity Jobs thông thường không tự hủy instant: cần hoàn tất hoặc tổ chức dependency cleanup; đừng Destroy owner trong lúc buffer còn bị dùng. |

## 8. Persistent NativeContainer trong MonoBehaviour: vòng đời chuẩn

Khi một hệ thống NPC cần giữ buffer vị trí/vận tốc qua nhiều frame, `Allocator.Persistent` hợp lý. Owner ở đây là một `MonoBehaviour`; buffer sống trong khoảng **OnEnable → OnDisable** và có cleanup fallback ở `OnDestroy`.

### `PersistentMovementBuffers.cs`

```csharp
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;

public sealed class PersistentMovementBuffers : MonoBehaviour
{
    [SerializeField, Min(1)] private int entityCount = 2048;

    private NativeArray<float3> positions;
    private NativeArray<float3> velocities;
    private JobHandle pending;
    private bool hasScheduledJob;

    private struct IntegrateJob : IJobParallelFor
    {
        public NativeArray<float3> Positions;
        [ReadOnly] public NativeArray<float3> Velocities;
        public float DeltaTime;

        public void Execute(int index)
        {
            Positions[index] += Velocities[index] * DeltaTime;
        }
    }

    private void OnEnable()
    {
        if (positions.IsCreated || velocities.IsCreated)
            ReleaseBuffers();

        positions = new NativeArray<float3>(
            entityCount, Allocator.Persistent);
        velocities = new NativeArray<float3>(
            entityCount, Allocator.Persistent);

        for (int i = 0; i < velocities.Length; i++)
            velocities[i] = new float3(0.5f, 0f, 0f);
    }

    [ContextMenu("Schedule One Movement Job")]
    public void ScheduleOne()
    {
        if (!isActiveAndEnabled ||
            !positions.IsCreated || hasScheduledJob) return;

        pending = new IntegrateJob
        {
            Positions = positions,
            Velocities = velocities,
            DeltaTime = 0.02f
        }.Schedule(positions.Length, 64);
        hasScheduledJob = true;
    }

    [ContextMenu("Complete And Inspect")]
    public void CompleteAndInspect()
    {
        if (!hasScheduledJob) return;

        CompletePending();
        if (positions.IsCreated)
            Debug.Log($"Position[0]={positions[0]}", this);
    }

    private void CompletePending()
    {
        if (!hasScheduledJob) return;
        pending.Complete();
        hasScheduledJob = false;
        pending = default;
    }

    private void ReleaseBuffers()
    {
        // Có thể chặn main thread: cần hoàn tất mọi job
        // đang truy cập vùng nhớ trước khi giải phóng.
        CompletePending();

        if (velocities.IsCreated) velocities.Dispose();
        if (positions.IsCreated) positions.Dispose();

        velocities = default;
        positions = default;
    }

    private void OnDisable() => ReleaseBuffers();
    private void OnDestroy() => ReleaseBuffers();
}
```

**Cách chạy:** gắn script lên `SimulationOwner` trong Scene thử, Play Mode, gọi **Schedule One Movement Job** rồi gọi **Complete And Inspect**. Lặp vài lần, sau đó Disable object hoặc unload Scene. Trong cả hai trường hợp owner hoàn tất job đang pending rồi Dispose đúng buffer.

**Giới hạn của demo:** script cố ý **không** tự schedule mỗi frame; nó minh họa quyền sở hữu, đồng bộ và cleanup. Để triển khai movement cho hàng nghìn GameObject, cần một hệ thống apply kết quả trở lại Transform trên main thread hoặc tích hợp mô hình ECS/Entities phù hợp. Không được truy cập `Transform` tùy ý trong `IJobParallelFor`.

### Điểm cần ghi nhớ khi dùng Pool

`OnDisable` được gọi cả khi một instance quay về pool. Nếu buffer rất đắt để cấp phát lại và được pool **sở hữu lâu dài**, có thể giữ nó qua Disable và chỉ Dispose khi pool clear/shutdown. Khi đó **owner phải là pool manager**, không sao chép nguyên mẫu OnDisable-dispose rồi kỳ vọng cache còn tồn tại. Hãy định nghĩa một trong hai hợp đồng:

- **Per-activation ownership:** OnEnable Allocate, OnDisable Complete + Dispose; dễ an toàn, có chi phí mỗi lần bật.
- **Per-pool ownership:** Pool Create/Prewarm, dùng lại nhiều lượt, chỉ Complete + Dispose lúc pool clear/destroy; cần trần bộ nhớ và quy tắc xử lý Scene unload.

Không pha trộn hai hợp đồng khiến cả instance lẫn pool manager đều gọi Dispose cùng buffer.

## 9. Khi nào một NativeArray không còn hợp lệ?

### 9.1. Dispose xong vẫn giữ bản sao struct

Sau `Dispose()`, không được đọc `array[0]`, gọi `AsArray()` của một NativeList đã Dispose hay dùng `NativeSlice` trỏ vào backing buffer cũ. `IsCreated` trên biến owner là tín hiệu hữu ích để tránh dispose hai lần **trong đúng biến đó**, nhưng không phải chứng chỉ an toàn cho các alias đã được copy.

### 9.2. Job vẫn đang đọc/ghi

Nếu job đang đọc `positions`, main thread không được sửa `positions` trong lúc job chạy, ngay cả khi sửa “phần tử khác” nếu quy tắc safety/dependency và container không cho phép. Với `IJobParallelFor`, writer tại các index độc lập phải tuân thủ cơ chế parallel restriction; không được để hai iterations cùng ghi một ô mà không có thuật toán đồng bộ.

### 9.3. Resize NativeList khi có view

`NativeList<T>` có thể mở rộng capacity; một `NativeArray<T>` view từ `AsArray()` hoặc slice có thể bị **vô hiệu** khi backing allocation di chuyển. Không giữ view lâu hơn vòng đời/đợt resize của list. Không Dispose view như một allocation độc lập.

### 9.4. NativeContainer truyền qua nhiều tầng

Truyền NativeArray qua return value/job struct tạo **bản sao handle**, không tạo bản sao dữ liệu. Việc chia sẻ này rất hữu ích để job truy cập chung buffer, nhưng hợp đồng rõ là:

```text
System owner cấp phát -> truyền view/handle -> jobs đọc/ghi
-> hoàn tất mọi dependency -> owner Dispose -> mọi view hết hạn.
```

Không để một service giữ bản sao “để dùng về sau” rồi quên rằng owner Scene đã Dispose khi unload.

## 10. Ví dụ lỗi và cách sửa

### Lỗi 1: Allocate mỗi frame, quên Dispose

```csharp
// SAI: cấp phát mỗi Update, không có cleanup.
void Update()
{
    var scratch = new NativeArray<int>(1024, Allocator.TempJob);
    // ...
}

// TỐT hơn cho công việc đồng bộ ngắn:
void CalculateOnce()
{
    using (var scratch = new NativeArray<int>(1024, Allocator.Temp))
    {
        // Tính toán trên main thread, không schedule job
        // giữ reference vượt khỏi phạm vi.
    }
}
```

Với hot path cần chạy mỗi frame, nếu mảng có kích thước ổn định nên cân nhắc **một buffer Persistent tái sử dụng** hoặc Temp scratch theo đúng quy tắc lifetime. Việc cấp phát nhỏ có thể không là bottleneck, nhưng **phải Dispose mọi allocation**.

### Lỗi 2: Dispose trước khi Complete

```csharp
// SAI:
var handle = job.Schedule(count, 64);
input.Dispose(); // Job còn có thể đang đọc input.

// ĐÚNG nếu cần đồng bộ ngay:
handle.Complete();
input.Dispose();

// Hoặc schedule cleanup sau handle:
// JobHandle cleanup = input.Dispose(handle);
// cleanup.Complete(); // hoặc giữ handle cho lifecycle owner.
```

Đoạn này là **khung minh họa** với `job`, `input` và `count` đã được định nghĩa trước, không phải script độc lập để copy nguyên file.

### Lỗi 3: Chỉ kiểm tra `IsCompleted` rồi đọc kết quả

```csharp
// KHÔNG đủ:
if (handle.IsCompleted)
{
    // Đọc NativeArray ngay mà chưa Complete.
}

// ĐÚNG:
if (handle.IsCompleted)
{
    handle.Complete(); // hoàn tất dependency/safety bookkeeping.
    // Giờ mới được đọc output nếu mọi dependency đã xong.
}
```

`JobHandle.IsCompleted` có ích để poll, nhưng vẫn cần `Complete()` khi muốn **chuyển quyền truy cập dữ liệu về main thread** theo quy tắc Job System. Đừng dùng vòng while chờ `IsCompleted` trong `Update` để “tránh stall”; đó có thể chỉ là busy-wait.

### Lỗi 4: Double-dispose qua bản sao

```csharp
// SAI nếu cả ownerA và ownerB cùng tin mình sở hữu:
var ownerA = new NativeArray<float>(32, Allocator.Persistent);
var ownerB = ownerA;
ownerA.Dispose();
// ownerB.Dispose(); // tuyệt đối tránh.
```

Giải pháp là **một owner duy nhất**, những phần còn lại chỉ được nhận view/handle trong phạm vi giới hạn.

### Lỗi 5: Dùng `TempJob` cho công việc kéo dài

Một hệ tải map tạo `NativeArray` TempJob rồi chờ network/asset loading vài giây. Trong lúc chờ, buffer vẫn được giữ qua hàng chục/hàng trăm frame. Đây là sai vòng đời; nên dùng Persistent hoặc chia thành các job ngắn, xử lý input khi có và dọn từng batch đúng hạn.

### Lỗi 6: Thay số lượng phần tử khi job còn chạy

Một `NativeList` đang được job đọc nhưng main thread gọi `Add` dẫn tới resize. View trong job có thể bị mất hiệu lực. Trước khi mutate capacity/list, phải đảm bảo các jobs liên quan đã Complete hoặc tổ chức các giai đoạn thao tác qua dependency và container hỗ trợ parallel writer đúng hợp đồng.

## 11. ReadOnly, WriteOnly và race condition

Các annotation của Unity Collections không chỉ phục vụ tối ưu, mà còn mô tả **quy tắc truy cập** giúp safety system kiểm tra dependency khi schedule.

| Pattern | Có thể schedule song song không? | Cách xử lý |
| --- | --- | --- |
| Hai job chỉ đọc cùng `NativeArray` | Thường có thể, nếu không có writer đang xung đột | Dùng `[ReadOnly]` và kết hợp dependency khi cần. |
| Job A ghi, job B đọc cùng array | Không được chạy B trước khi A ghi xong | Schedule B với handle A làm dependency. |
| Hai job ghi cùng array | Có nguy cơ race / safety violation | Tách buffer hoặc thiết kế thứ tự job; chỉ dùng parallel writer phù hợp. |
| `IJobParallelFor` ghi `Output[index]` riêng | Pattern phổ biến, có thể an toàn | Mỗi Execute xử lý index độc lập, không ghi ngoài vùng được phép. |
| Nhiều Execute cùng `counter[0]++` | Race condition | Reduction theo batch/thread và combine, hoặc native container hỗ trợ atomic/parallel writer phù hợp. |
| Main thread đọc trước Complete | Không hợp lệ | `JobHandle.Complete()` trước khi đọc kết quả. |

**Không sử dụng `NativeDisableParallelForRestriction` hoặc các attribute tắt safety checks chỉ để “chạy cho qua”**. Chúng đòi hỏi bạn chứng minh bằng thuật toán rằng các index không tranh chấp; nếu dùng sai, lỗi có thể chỉ lộ ra trên thiết bị hoặc khi build release.

Với Burst, code thường yêu cầu thao tác trên dữ liệu unmanaged/blittable; không truy cập C# `string`, `UnityEngine.Object`, Unity API bất kỳ hoặc managed collections bên trong job nếu không được API hỗ trợ. `NativeArray<float3>` và các struct số học từ `Unity.Mathematics` là lựa chọn thường gặp.

## 12. Đo allocation và lifetime bằng Profiler

Một phương án đúng về chức năng vẫn có thể gây spike lớn do cấp phát/giải phóng quá nhiều. Hãy đo **chi phí của allocation**, **chi phí Complete**, **bộ nhớ còn giữ** và **tải thực tế của job**.

### 12.1. Các marker/counter quan trọng

| Công cụ | Cần xem | Diễn giải |
| --- | --- | --- |
| **Unity Profiler CPU Timeline** | `JobHandle.Complete`, WaitForJobGroup, allocation/Dispose samples theo version | Stall xảy ra vì job chưa hoàn tất hay do quản lý bộ nhớ? |
| **Profiler Jobs/Timeline** | Job scheduling, worker execution, dependency chain | Có job nào chạy song song thực sự hay main thread chờ quá sớm? |
| **Memory Profiler** | Native allocations/Unity tracked memory, retained data | Persistent buffer tồn tại bao lâu, memory có tăng sau vòng Scene không? |
| **Unity Collections safety/leak detection** | Native container not disposed, use-after-dispose, invalid access | Phát hiện sai lifetime trong Editor/Development với cấu hình checks phù hợp. |
| **GC Alloc** | Managed allocations quanh wrapper, closures, log và List khác | NativeArray không do GC quản lý, nhưng code điều phối vẫn có thể allocate managed. |
| **OS process memory** | Peak footprint và growth trên Android/iOS/PC | Không coi allocator reserved tương đương live allocations. |

**Cần biết:** menu/tên chế độ **Native Leak Detection** hoặc các safety checks của Collections/Jobs có thể khác theo Unity Editor và package version. Một số leak diagnostics có overhead đáng kể và nên bật trong **phiên debug**, không mặc định để làm thước đo hiệu năng release.

### 12.2. Kịch bản đo A/B

1. Chạy **Player build** theo build target, graphics API, quality và số NPC xác định.
2. Tạo baseline với `NativeArray` allocate/Dispose một lần cho job ngắn, 10 lần, rồi 1.000 lần ở một thử nghiệm riêng.
3. So với buffer **Persistent tái sử dụng** qua nhiều lượt job. Giữ nguyên số phần tử và tính toán.
4. Ghi CPU main thread khi `Complete`, tổng thời gian job execution, native memory used/reserved, managed GC Alloc và frame time P95.
5. Chạy vòng **enable → schedule → disable → enable** 20 lần; sau mỗi lượt phải hoàn tất job và dọn đúng owner.
6. Chụp snapshot sau warm-up và sau vòng 20; phân biệt **allocated/live buffers** với capacity allocator giữ lại.

**Bẫy đo:** nếu đổi từ `Schedule().Complete()` ngay sang pipeline có một frame latency, CPU time có thể giảm vì tránh điểm chờ nhưng **ngữ nghĩa gameplay đã khác**. Báo rõ input-to-result latency và tính đúng kết quả khi so hai cách.

## 13. Memory leak detection không thay thế thử lỗi vòng đời

Unity Collections có các cơ chế bảo vệ ở cấu hình debug cho một số container/API; nó có thể cảnh báo allocation chưa được Dispose và truy vết stack trong những tình huống hỗ trợ. Nhưng:

- Safety checks có thể bị tắt hoặc giảm trong Player release, nên **không có exception** không chứng minh code an toàn.
- Một buffer `Persistent` còn sống hợp lệ khi Scene đang chạy không phải leak; cảnh báo cuối Play Mode cần xem owner đã được dọn hay chưa.
- Một buffer được Dispose đúng vẫn có thể được truy cập qua alias; use-after-dispose và double-dispose là loại lỗi riêng.
- Code native plugin, graphics resource hoặc một số allocator không hiện đủ trong cùng công cụ; dùng Memory Profiler/OS tool nếu growth còn tồn tại.
- `NativeArray.IsCreated` không cho biết có job nào còn dùng buffer; muốn quyết định lúc Dispose phải theo dõi **JobHandle/dependency**.

### Lỗi liên quan Enter Play Mode Options

Khi Unity Editor bật chế độ không domain reload, **static fields** có thể giữ state qua những lần Play Mode theo chính sách Editor. Nếu lưu NativeContainer trong static singleton, phải có cơ chế reset và Dispose chính xác khi rời phiên. Không dựa vào static constructor chạy lại trên mỗi lần Play. Với code production, ưu tiên session owner rõ và có teardown test được.

## 14. Chuyển Scene, hủy Component và quản lý buffer bền vững

### 14.1. Unload Scene

Khi `SceneManager.UnloadSceneAsync` loại bỏ GameObject/MonoBehaviour thuộc Scene, các job đang chạy không tự “biết” Scene đó đã unload. Trước khi owner biến mất:

1. Ngừng schedule job mới cho dữ liệu của Scene.
2. Đợi các JobHandle liên quan hoàn tất hoặc schedule **deferred disposal** với dependencies đầy đủ.
3. Chỉ đọc kết quả nếu hệ vẫn còn sử dụng; không cố apply transform của Scene đã biến mất.
4. Dispose các NativeContainer mà Scene **sở hữu**.
5. Xóa registry/view và reference tới hệ đã unload.

Nếu buffer thuộc một **persistent simulation manager**, Scene unload không nhất thiết phải Dispose ngay; manager phải chịu trách nhiệm phân tách dữ liệu của Scene cũ và session mới.

### 14.2. Prefab và object pool

Một Prefab Enemy không nên tự cấp phát mảng Persistent 10.000 phần tử cho **mỗi instance** nếu 1.000 Enemy có thể cùng sống. Ước tính trước:

```text
1000 Enemy × 10.000 float3 × 12 byte
≈ 120.000.000 byte ≈ 114,4 MiB (chỉ một buffer!)
```

Nếu mỗi Enemy còn lưu velocities, indices và path nodes, memory tăng thêm. Với dữ liệu số học cho cả đàn NPC, tốt hơn cân nhắc **một buffer do manager sở hữu** với `entity index` rõ ràng, thay vì mỗi MonoBehaviour giữ một NativeArray lớn.

Đổi lại, manager cần xử lý entity spawn/despawn, free slots, compact/reindex và dependency đúng; đó là bài toán **Data-Oriented Design** thật sự, không chỉ thay List bằng NativeArray.

### 14.3. Thay kích thước buffer

Giả sử số Enemy tăng từ 1.000 lên 4.000, cần mở rộng `NativeArray` vốn có độ dài cố định:

```text
Ngừng schedule -> Complete mọi job đang dùng buffer cũ
-> Allocate buffer mới với capacity mới
-> Copy phần dữ liệu cần giữ (đúng length)
-> Cập nhật mọi owner/view/index
-> Dispose buffer cũ -> Schedule job mới.
```

Với `NativeList`, thay đổi capacity dễ hơn về API nhưng **vẫn phải tôn trọng các view và job đang dùng backing memory**. Không resize trong khi job cũ vẫn giữ `NativeArray` view tạo từ list.

## 15. Bài tập thực hành: 60.000 thực thể và ba chính sách cấp phát

**Bối cảnh:** một game Unity 3D chạy simulation cho **60.000 hạt**. Mỗi hạt lưu `float3 position` và `float3 velocity` (giả sử mỗi `float3` chiếm đúng **12 byte dữ liệu payload**). Game dùng một hệ thống job tính `position += velocity × dt`. Tốc độ render mục tiêu **60 FPS**, ngân sách frame `1000/60 ≈ 16,67 ms`. Một trận kéo dài 5 phút; có thể chuyển Scene khi job đang chạy.

Nhóm cân nhắc:

- **A — TempJob mỗi frame:** tạo hai `NativeArray<float3>` dài 60.000, schedule, Complete rồi Dispose trong frame.
- **B — Persistent theo Scene:** allocate hai buffer một lần khi vào Scene, tái sử dụng qua nhiều frame, Complete trước khi Scene/owner bị hủy.
- **C — Persistent thuộc pool manager:** giữ buffer qua nhiều Scene để tránh allocate lại, nhưng phải giới hạn memory và reset index/dữ liệu khi session đổi.

### Yêu cầu

1. Tính dung lượng payload của **một** buffer 60.000 `float3` và **hai** buffer. Quy đổi sang MiB, phân biệt với native allocator overhead và bộ nhớ tiến trình.
2. Với 60 FPS, tính tổng số lần **allocate hai mảng** trong 5 phút nếu mỗi frame cấp phát mới như A; giải thích tại sao số phép allocate lớn không tự chứng minh chậm bao nhiêu ms.
3. Chọn allocator phù hợp cho A, B và C, nêu owner và thời điểm Dispose.
4. Lập sơ đồ phụ thuộc nếu có **Job Integrate** ghi positions rồi **Job CheckBounds** đọc positions. Khi nào được Dispose positions?
5. Nếu user rời Scene ngay sau `Schedule`, nêu thứ tự shutdown để không Dispose buffer khi worker còn dùng.
6. Nếu có hai bản sao struct của `NativeArray` giữ cùng vùng nhớ, trình bày vì sao không được Dispose cả hai.
7. Đề xuất một phép thử **B vs A** so CPU schedule/Complete/Dispose, Job execution time, native memory và P95 frame time; giữ cùng workload.
8. Nếu bật Enter Play Mode Options không reload domain và buffer nằm trong singleton static, cần kiểm thử gì sau hai lần Play?

### Tự đối chiếu

- Một buffer: `60.000 × 12 = 720.000 byte ≈ 0,687 MiB`. Hai buffer: `1.440.000 byte ≈ 1,373 MiB` dữ liệu payload, chưa tính metadata/allocator, vùng reserved và resources khác.
- Năm phút ở 60 FPS = `5 × 60 × 60 = 18.000 frame`. A cấp phát **hai buffer/frame** → `36.000 lần cấp phát`, và cần số lượt Dispose tương ứng nếu không leak.
- A chọn `TempJob` nếu job/cleanup thật sự hoàn tất trong giới hạn lifetime ngắn; B và C chọn `Persistent` với owner lần lượt Scene và pool manager.
- **Job Integrate → Job CheckBounds** phải nối dependency; positions không được Dispose khi CheckBounds còn đọc. Khi cả chuỗi kết thúc mới có thể dọn hoặc tái sử dụng.
- Shutdown phải ngừng schedule mới, hoàn tất các job liên quan, hủy view/alias, Dispose các buffer đúng một lần; C còn phải quyết định pool giữ hay reset qua Scene.
- Một bản sao `NativeArray` không tạo một allocation riêng; double-dispose là sai ownership.
- Không kết luận A chậm hơn B chỉ từ số allocation; xác nhận bằng trace, memory và frame time của Player build.

## 16. Ma trận kiểm thử và lỗi cần phát hiện

| Mã | Tình huống | Dấu hiệu PASS |
| --- | --- | --- |
| N01 | TempJob job ngắn, Complete trong cùng frame | Output đúng, buffer được Dispose, không có leak warning. |
| N02 | Temp scratch dùng trong hàm đồng bộ | Dispose cuối scope, không truyền sang job sống lâu. |
| N03 | Job A ghi, job B đọc cùng NativeArray | Có dependency A→B, kết quả xác định. |
| N04 | Schedule rồi đọc result trước Complete (negative test) | Safety checks phát hiện hoặc test xác minh code production không có đường truy cập đó. |
| N05 | Dispose trước job hoàn tất (negative test) | Lỗi được phát hiện trong debug; production không làm vậy. |
| N06 | `Dispose(JobHandle)` với input job | Cleanup chỉ chạy sau work; không có access sau schedule disposal. |
| N07 | Persistent buffer OnEnable/OnDisable 20 vòng | Không double allocate/dispose, native memory sau cleanup ổn định. |
| N08 | Scene unload lúc job đang pending | Owner Complete/deferred cleanup đúng, không crash/use-after-free. |
| N09 | Pool reuses buffer qua nhiều session | Dữ liệu được reset đúng, số lượng buffer có trần. |
| N10 | `NativeList` resize khi có view | Test phát hiện alias stale; production không giữ view qua resize. |
| N11 | Hai job đọc chung NativeArray | Cho phép theo dependency, không có writer cạnh tranh. |
| N12 | Hai writer cùng dữ liệu không phụ thuộc nhau | Không schedule sai; có reduction hoặc thứ tự xử lý an toàn. |
| N13 | Bật/tắt Burst khi cùng thuật toán | Kết quả số học trong tolerance, không thay lifecycle container. |
| N14 | Cùng workload với TempJob vs Persistent | Ghi CPU allocate/Complete, GC, native memory, frame time P95. |
| N15 | Bật safety/leak detection trong Editor | Sai lifetime có log/exception có thể tái tạo; test cleanup không cảnh báo. |
| N16 | Enter Play Mode không domain reload | Static owner được reset/dispose đúng giữa các lượt chạy. |
| N17 | Android/PC Player build theo mục tiêu | Không lỗi disposed memory, không memory growth theo Scene cycles. |
| N18 | Scene chứa 1.000 prefab mỗi cái định allocate buffer lớn | Tính memory budget và kiểm soát owner; không tạo nghìn buffer không cần thiết. |

Các ca **negative test** phải chạy trong môi trường test cô lập có safety checks, không cố truy cập vùng nhớ đã giải phóng trong build phát hành. Khi test trên thiết bị, dùng đường code an toàn và đo P50/P95/P99, native memory, trạng thái frame pacing; không dựa vào Editor logs làm bằng chứng duy nhất.

## 17. Lỗi thường gặp và chiến lược sửa

| Triệu chứng | Nguyên nhân đáng kiểm tra | Cách sửa |
| --- | --- | --- |
| `A Native Collection has not been disposed` | Nhánh return/exception không dọn; thiếu OnDisable | try/finally, owner lifecycle, Dispose đúng một lần. |
| `The NativeArray has been deallocated` | Alias/view sử dụng sau Dispose | Ràng buộc lifetime của view, không dùng reference cũ. |
| Lỗi safety khi schedule hai jobs | Conflict read/write không có dependency | Dùng JobHandle dependencies, `[ReadOnly]` hoặc tách buffer. |
| Main thread hitch tại `Complete` | Job chưa xong vì schedule quá muộn/khối lượng lớn | Schedule sớm, batch nhỏ vừa đủ, làm việc độc lập trước Complete. |
| TempJob warning sau nhiều frame | Giữ buffer job ngắn quá lâu | Dispose đúng hạn hoặc chuyển sang Persistent với owner. |
| Native memory tăng qua Scene | Persistent container không Dispose, static owner hoặc pool vô hạn | Audit owner, Scene teardown, memory snapshots và pool limits. |
| Job đọc giá trị cũ sau resize | View/alias từ NativeList backing buffer cũ | Complete, resize, tái tạo view, schedule lại. |
| Kết quả khác nhau giữa Editor/Release | Race condition bị safety checks che hoặc Burst floating-point semantics | Kiểm tra dependencies và tolerance, không tắt safety để sửa lỗi. |
| Vẫn không tăng FPS sau đưa sang Jobs | CPU/GPU bottleneck khác hoặc Complete ngay gây stall | Profile whole frame, scheduling, Burst, granularity và data layout. |

## 18. Checklist trước khi đưa NativeContainer vào production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Có biết vì sao cần native memory thay cho C# array chưa? | Dữ liệu dùng cho job/Burst và đã profile hotspot. |
| Mỗi container có một owner rõ không? | Có quy tắc Allocate/Dispose và không double-dispose alias. |
| Allocator có đúng lifetime không? | Temp/TempJob/Persistent phù hợp số frame sử dụng. |
| Các job cùng truy cập container có dependency đúng không? | Không data race, Complete trước main-thread read/write. |
| Có thể giải phóng mà không chặn main thread quá sớm không? | Dùng deferred Dispose khi phù hợp và theo dõi cleanup JobHandle. |
| Scene unload/Disable/pool có được test chưa? | Job dừng đúng vòng đời, owner cleanup, không stale view. |
| Safety checks và Memory Profiler có PASS không? | Không leak warnings/use-after-dispose trong kịch bản hỗ trợ. |
| Đã đo allocation, job execution và frame time trên Player chưa? | Có CPU/GPU/Memory và A/B cùng workload. |
| Buffer size có nằm trong ngân sách thiết bị không? | Đã tính payload và native allocator overhead/peak. |

**Ghi nhớ:** `NativeContainer` không tự trở nên an toàn chỉ vì nó là dữ liệu liên tục trong bộ nhớ. Tốc độ của Unity Jobs phụ thuộc **data layout, dependency, lịch chạy và điểm đồng bộ**; độ ổn định phụ thuộc **ai sở hữu vùng nhớ và khi nào Dispose**. Hãy chọn allocator theo vòng đời, giữ một owner, chờ tất cả job còn dùng dữ liệu và đo trên thiết bị đích. Một pipeline chỉ thực sự hoàn chỉnh khi **kết quả tính đúng, bộ nhớ được giải phóng đúng lúc và không tạo thêm stall hoặc leak**.
