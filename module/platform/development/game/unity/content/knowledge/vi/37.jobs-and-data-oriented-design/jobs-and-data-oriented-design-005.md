# Sử dụng Burst cho mã đáp ứng các giới hạn hỗ trợ

> **Chương:** Jobs và dữ liệu  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject, prefab; lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Unity C# Job System**, **Burst Compiler** và **Entities/DOTS**; biết khi nào Burst có lợi thay vì gắn `[BurstCompile]` tùy ý lên mọi script.
2. Nhận diện mã Burst có thể biên dịch: dữ liệu **unmanaged/blittable**, `NativeArray<T>`, `Unity.Mathematics`, phép toán thuần và job không truy cập trực tiếp các API Unity chỉ chạy ở main thread.
3. Viết `IJobParallelFor` có `[BurstCompile]` để xử lý vị trí hàng loạt, dùng `[ReadOnly]` đúng cách và tránh race condition.
4. Thiết kế lifecycle **cấp phát → schedule → Complete → đọc kết quả → Dispose**, nhất là khi scene hoặc GameObject bị disable trong khi job đang chạy.
5. Viết NUnit test kiểm tra kết quả Burst-job trước và sau tối ưu, kể cả trường hợp thời gian bằng 0 và biên dữ liệu.
6. Đọc dấu hiệu liên quan đến Burst trong Jobs/Burst Inspector/Profiler, so sánh cùng workload khi Burst bật và tắt; không suy diễn FPS từ nhãn Burst-enabled.
7. Biết những trường hợp **không dùng Burst**: ít dữ liệu, phần lớn thời gian dành cho Unity object/graphics/I/O, cần tham chiếu managed hoặc phải đồng bộ job ngay khiến overhead lấn át lợi ích.

## 1. Burst giải quyết bài toán nào?

Một game có 5.000 kẻ địch cần tính vị trí mới mỗi frame. Nếu mỗi `MonoBehaviour.Update()` đọc một loạt `Transform`, gọi các phương thức C# khác nhau và thực hiện tính toán nhỏ, chi phí có thể nằm ở **số lần gọi**, **truy cập object**, **độ phân tán dữ liệu** và phần toán.

Giải pháp data-oriented là gom các giá trị cần tính vào những mảng liên tục rồi cho một job quét từng phần tử. **Burst Compiler** có thể biên dịch tập con C# phù hợp thành mã máy hiệu quả, hỗ trợ vectorization và tối ưu nhiều phép toán. Nhưng **Burst không tự chuyển 5.000 `MonoBehaviour` thành 5.000 job song song** và cũng không tự quản lý GameObject.

```mermaid
flowchart TD
    A[Main thread: lấy dữ liệu scene] --> B[NativeArray / native containers]
    B --> C[Schedule IJobParallelFor]
    C --> D[Burst biên dịch Execute thành mã máy phù hợp]
    D --> E[Job workers thực thi các phần dữ liệu]
    E --> F[JobHandle.Complete trước khi đọc]
    F --> G[Main thread: áp kết quả tới gameplay / Transform]
    G --> H[Dispose theo vòng đời owner]
```

| Khái niệm | Vai trò | Điều nó **không tự** làm |
| --- | --- | --- |
| **C# Job System** | Schedule công việc, xử lý phụ thuộc `JobHandle`, chia việc sang worker threads khi thích hợp. | Không đảm bảo mỗi job chạy trên thread riêng hoặc chắc chắn giảm frame time. |
| **Burst Compiler** | Biên dịch **mã được hỗ trợ** (như `Execute` của job) thành native code tối ưu. | Không hỗ trợ tùy ý các tham chiếu managed, `MonoBehaviour`, `Debug.Log` hoặc toàn bộ .NET API trong hot path. |
| **NativeArray / Unity Collections** | Chứa giá trị native liên tục, có allocator và quy tắc truy cập song song. | Không tự Dispose hoặc tự đồng bộ tất cả consumer. |
| **Unity.Mathematics** | Các kiểu `float2`, `float3`, `math.*` thuận tiện cho tính toán dữ liệu. | Không thay `Transform`, Rigidbody, NavMesh hoặc MonoBehaviour. |
| **Entities/ECS** | Kiến trúc tổ chức entity/component/system theo dữ liệu, có tích hợp Burst phù hợp. | **Không bắt buộc** để dùng Burst với `IJob`/`IJobParallelFor` thông thường. |

Một game dựa trên **GameObject/MonoBehaviour** vẫn có thể dùng Job System + Burst cho các phép tính theo lô rồi áp kết quả trở lại scene ở main thread. Đây là phạm vi bài học; không yêu cầu chuyển toàn bộ project sang ECS.

## 2. Kiểm tra điều kiện trước khi dùng Burst

### Chuẩn bị package và môi trường

1. Mở **Window > Package Manager** và kiểm tra package **Burst** (`com.unity.burst`), **Collections** (`com.unity.collections`) và **Mathematics** (`com.unity.mathematics`) tương thích với phiên bản Unity đang dùng. Các assembly/API về Job System thường được cung cấp cùng Unity; chi tiết package và phiên bản tùy project.
2. Tạo một project/scene thực hành bình thường. Đảm bảo compile C# không có lỗi và kiểm tra Burst được bật ở chế độ mà bạn cần đo; menu Burst/Jobs và tùy chọn compilation có thể khác nhau theo Unity.
3. Phân biệt **Editor** và **player build**: trong Editor, Burst có cơ chế compile/JIT riêng và có thể có thời gian compile lúc chạy; trong player build hỗ trợ, Burst thường dùng luồng **AOT** phù hợp nền tảng. Đừng lấy lần chạy đầu của Editor làm benchmark tốc độ runtime.
4. Để test tính đúng, bật **safety checks** trong giai đoạn phát triển. Việc tắt chúng có thể đổi thời gian đo và giảm khả năng phát hiện đọc/ghi trái quy tắc; test đúng trước, đo có ghi rõ cấu hình sau.
5. Nếu cần xác nhận mã Burst thực sự được biên dịch, tìm job trong **Burst Inspector** hoặc chức năng tương đương của package; xem thông báo compiler/assembly khi phiên bản hỗ trợ.

**Quan trọng:** cú pháp API trong bài dùng các thành phần tương đối ổn định của Unity Jobs, Burst, Collections và Mathematics. Tên menu, tương thích backend/platform và các tùy chọn optimization cần kiểm tra theo phiên bản Unity/package của project thực tế.

### Phân loại mã nào được đưa vào job

| Mã/cấu trúc | Có phù hợp trong job Burst? | Giải thích |
| --- | --- | --- |
| `float`, `int`, `bool`, `float2`, `float3`, struct unmanaged | **Có, khi theo quy tắc hỗ trợ của Burst.** | Dữ liệu dạng value type, không giữ object graph managed. |
| `NativeArray<float2>` và `NativeArray<int>` | **Có.** | Container native, cần khai báo quyền đọc/ghi và quản lý lifetime. |
| Các phép `+`, `*`, `math.dot`, `math.lengthsq` | **Có.** | Phép toán thuần trên giá trị, Burst có thể tối ưu. |
| `GameObject`, `Transform`, `MonoBehaviour`, `AudioSource` | **Không dùng trực tiếp trong `Execute`.** | UnityEngine.Object và nhiều API chỉ hợp lệ trên main thread. |
| `List<T>`, `Dictionary<K,V>`, `string`, managed array trong struct job | **Không phù hợp như dữ liệu job Burst thông thường.** | Chứa reference managed/GC; dùng NativeArray hoặc container được Burst hỗ trợ. |
| `Debug.Log`, ghi file, truy cập UI/SceneManager | **Không thực hiện trong Burst job.** | Side effect và API managed/main-thread không thuộc phần tính toán được hỗ trợ. |
| `new SomeClass()`, LINQ, reflection, delegate managed tùy ý | **Không.** | Cấp phát object managed và runtime feature không có trong tập con Burst job. |
| `NativeList<T>`, `NativeParallelHashMap<K,V>` | **Có thể**, theo package/qui tắc truy cập. | Phải hiểu capacity, thread-safety, ParallelWriter và lifecycle. |
| `throw`, `try/catch`, gọi bất kỳ API .NET | **Không dùng như đường xử lý lỗi bình thường trong Burst job.** | Hỗ trợ ngoại lệ/diagnostics có giới hạn và khác giữa Editor và player. Validate đầu vào ngoài job. |

Không phải cứ `struct` là an toàn: struct chứa **field kiểu `string`, class, managed array hoặc tham chiếu object** vẫn có dữ liệu managed. Đồng thời, thuộc tính `[BurstCompile]` không biến các đoạn **chưa được Burst biên dịch** (ví dụ `MonoBehaviour.Update` bình thường) thành mã native Burst.

## 3. Nguyên tắc thiết kế dữ liệu và ownership

Với ví dụ di chuyển tác nhân 2D, ta cần hai mảng `float2`:

- `positions[i]`: vị trí hiện tại của tác nhân thứ `i`.
- `velocities[i]`: vận tốc của **cùng tác nhân** (world units/giây).
- `DeltaTime`: khoảng thời gian bước mô phỏng (giây), do main thread truyền vào.

Hợp đồng tính toán cho mỗi chỉ số:

\[
\mathbf{p}_{i,\mathrm{new}}=\mathbf{p}_{i,\mathrm{old}}+\mathbf{v}_{i}\,\Delta t.
\]

Với mỗi `i`, job chỉ đọc `velocities[i]` và cập nhật **đúng** `positions[i]`. Vì mỗi lượt thực thi `Execute(i)` ghi một phần tử riêng, ví dụ này phù hợp mô hình parallel-for không phải khóa toàn mảng.

**Điều kiện bắt buộc trước khi Schedule:**

1. `positions.Length == velocities.Length`, và tất cả index đọc phải nằm trong phạm vi.
2. Các mảng đã được tạo, chưa Dispose, allocator phù hợp lifetime.
3. Không để main thread (hoặc job khác chưa có dependency) **đọc/ghi** `positions` trong khi job này đang sở hữu quyền ghi.
4. `DeltaTime` và dữ liệu đầu vào được tạo nhất quán trong cùng bước mô phỏng; không truyền `Time.deltaTime` bằng cách gọi trực tiếp từ job.
5. Chủ sở hữu biết **khi nào Complete** và **khi nào Dispose**; không nhờ GC tự giải phóng NativeArray.

### ReadOnly, WriteOnly và race condition

`[ReadOnly]` trên `velocities` nói rõ job chỉ đọc mảng. `positions` cần đọc giá trị cũ rồi ghi giá trị mới nên **không** đánh dấu `[WriteOnly]`. Trong `IJobParallelFor`, scheduler và safety system mong mỗi `Execute(index)` làm việc với phần dữ liệu hợp lệ. Việc viết `positions[index + 1]` từ nhiều worker không chỉ dễ vượt biên mà còn có thể tạo **data race**; không tắt safety checks để “sửa” lỗi tranh chấp.

## 4. C# Burst Job: cập nhật hàng loạt vị trí 2D

Tạo file **`MoveAgentsJob.cs`**:

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

[BurstCompile]
public struct MoveAgentsJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float2> Velocities;
    public NativeArray<float2> Positions;
    public float DeltaTime;

    public void Execute(int index)
    {
        Positions[index] =
            Positions[index] + Velocities[index] * DeltaTime;
    }
}
```

### Giải thích từng lựa chọn

- `[BurstCompile]` cho phép Burst biên dịch `Execute` của job **khi Burst compiler hoạt động và job phù hợp**; chỉ thêm attribute không chứng minh code đang chạy dưới Burst trong mọi cấu hình.
- `IJobParallelFor` thực thi `Execute(index)` cho từng phần tử; hệ thống chia phần việc theo `batchSize` ở chỗ `Schedule`, không cam kết thứ tự gọi `Execute` giữa các index.
- `[ReadOnly]` bảo vệ quyền truy cập `Velocities`; `Positions` là mảng đọc/ghi độc lập theo chỉ số.
- `float2` là kiểu value type từ `Unity.Mathematics`, có thể truyền trong native container; không cần lưu `Transform`/`GameObject` trong struct job.
- `DeltaTime` là **giá trị chụp từ main thread**, không đọc `Time.deltaTime` trong worker.

Từ công thức, nếu `position=(2,3)`, `velocity=(4,-2)` và `DeltaTime=0.25 s`, kết quả là `(3,2.5)`. Phép tính **không tự kiểm tra va chạm hoặc NavMesh**: đây là một bước tích phân vận tốc đơn giản để minh họa Burst, không phải controller vật lý hoàn chỉnh.

### Lưu ý về lỗi và dữ liệu đầu vào

Trong `Execute` không nên kiểm tra lỗi bằng cách `throw` rồi hy vọng thông báo ngoại lệ giống managed C#. Trước khi schedule, main thread phải đảm bảo hai mảng **cùng chiều dài**, allocator còn hiệu lực, `DeltaTime` hữu hạn/không âm theo hợp đồng và không có job khác tranh quyền ghi. Nếu dữ liệu vận tốc lấy từ user input/network, validate ở tầng trước khi copy vào native arrays.

Burst không được dùng làm lý do để tắt mọi safety checks. Cách hiệu quả là **viết mã có quyền truy cập đúng trước**, kiểm chứng output, sau đó đo với những tùy chọn build tương ứng để đánh giá hiệu năng.

## 5. MonoBehaviour quản lý vòng đời `Schedule → Complete → Dispose`

Burst job ở mục 4 không thể tự sửa `Transform`. Một lớp điều phối **trên main thread** chịu trách nhiệm tạo input, schedule, chờ hoàn tất trước khi đọc output và cập nhật hình ảnh.

Tạo file **`MoveAgentsController.cs`**:

```csharp
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class MoveAgentsController : MonoBehaviour
{
    [SerializeField, Min(1)] private int agentCount = 1024;
    [SerializeField, Min(1)] private int batchSize = 64;
    [SerializeField] private Transform[] visualTargets;

    private NativeArray<float2> positions;
    private NativeArray<float2> velocities;
    private JobHandle scheduledHandle;
    private bool jobPending;

    // Chỉ dùng để kiểm thử vòng đời, không để gameplay đọc mỗi frame.
    public bool HasNativeBuffers =>
        positions.IsCreated && velocities.IsCreated;

    private void OnEnable()
    {
        int count = Mathf.Max(1, agentCount);
        positions = new NativeArray<float2>(
            count, Allocator.Persistent);
        velocities = new NativeArray<float2>(
            count, Allocator.Persistent);

        // Input xác định, không phụ thuộc Random/scene.
        for (int i = 0; i < count; i++)
        {
            positions[i] = new float2(i % 32, i / 32);
            velocities[i] = (i % 2 == 0)
                ? new float2(1f, 0f)
                : new float2(0f, 1f);
        }
    }

    private void Update()
    {
        if (!positions.IsCreated || !velocities.IsCreated)
            return;

        // Bảo vệ cả khi một nhánh gameplay đổi lịch Complete.
        CompletePending();

        float deltaTime = Time.deltaTime;
        if (deltaTime <= 0f) return; // Pause: không cần schedule.

        var job = new MoveAgentsJob
        {
            Positions = positions,
            Velocities = velocities,
            DeltaTime = deltaTime
        };

        scheduledHandle = job.Schedule(
            positions.Length, Mathf.Max(1, batchSize));
        jobPending = true;
    }

    private void LateUpdate()
    {
        CompletePending();

        // Đọc sau Complete; mọi Transform đều cập nhật trên main thread.
        if (!positions.IsCreated || visualTargets == null)
            return;

        int visibleCount = Mathf.Min(
            positions.Length, visualTargets.Length);

        for (int i = 0; i < visibleCount; i++)
        {
            Transform target = visualTargets[i];
            if (target == null) continue;

            float2 p = positions[i];
            float z = target.position.z;
            target.position = new Vector3(p.x, p.y, z);
        }
    }

    private void CompletePending()
    {
        if (!jobPending) return;
        scheduledHandle.Complete();
        jobPending = false;
    }

    private void OnDisable()
    {
        ReleaseBuffers();
    }

    private void OnDestroy()
    {
        // An toàn khi đã được dọn ở OnDisable.
        ReleaseBuffers();
    }

    private void ReleaseBuffers()
    {
        CompletePending();
        if (positions.IsCreated) positions.Dispose();
        if (velocities.IsCreated) velocities.Dispose();
    }
}
```

### Cách dựng scene

1. Tạo một GameObject `MovementJobs` và gắn `MoveAgentsController`. Để `agentCount = 1024`, `batchSize = 64`.
2. Tạo **một vài GameObject hình ảnh** trong scene (SpriteRenderer hoặc cube). Kéo Transform của chúng theo **thứ tự index** vào `visualTargets` nếu muốn thấy chuyển động.
3. Chạy Play Mode. Toàn bộ `1024` phần tử vẫn được xử lý trong hai NativeArray, nhưng chỉ những object trong `visualTargets` mới được đưa về `Transform` mỗi frame.
4. Tắt/bật component hoặc GameObject để kiểm tra mảng native được Dispose và cấp lại. Nếu áp vào game thật, phải thiết kế **khôi phục vị trí theo session** thay vì mặc định reset state mỗi lần OnEnable như demo.

**Đừng đưa 1024 Transform vào `Execute`:** mọi lệnh truy cập `Transform.position`, `GetComponent`, `Instantiate`, `Destroy` và các API scene thông thường phải ở main thread hoặc qua API job/transform chuyên dụng được Unity hỗ trợ theo phiên bản và điều kiện riêng. Trong demo, việc cập nhật vị trí các visual targets vẫn là công việc **main-thread**, có thể trở thành nút thắt nếu số Transform lớn.

### Điều gì thực sự xảy ra giữa `Update` và `LateUpdate`?

`Schedule` yêu cầu Job System xử lý việc tính toán, nhưng **không bảo đảm job đã chạy xong ngay**. `Complete` ở `LateUpdate` đồng bộ trước khi đọc dữ liệu; nếu workers chưa hoàn tất, main thread có thể phải **chờ**. Điều này giúp demo dễ hiểu và đúng ownership nhưng **không phải cấu trúc tối ưu nhất** cho mọi workload.

Ở hệ lớn, có thể schedule sớm hơn rồi chỉ complete tại **điểm đầu tiên thực sự cần output**, đồng thời khai báo `JobHandle` dependency cho job đọc/ghi cùng dữ liệu. Tổ chức pipeline một hoặc nhiều frame phải giữ đúng **thời điểm gameplay**, tránh đổi luật cập nhật chỉ để tạo thêm thời gian cho worker.

### Bảo đảm không Dispose khi job còn chạy

`OnDisable`/`OnDestroy` gọi `CompletePending` **trước** `Dispose`. Nếu đổi scene trong lúc job đang xử lý, việc gọi `Dispose()` ngay có thể khiến worker vẫn truy cập memory đã được giải phóng. Một số NativeContainer có API dispose theo dependency phù hợp, nhưng không tự suy diễn rằng container an toàn nếu job vẫn đang giữ handle. Với ví dụ cơ bản, **Complete rồi Dispose** là quy tắc dễ kiểm tra nhất.

## 6. Nhiều job dùng cùng dữ liệu: khai báo dependency thay vì tự đoán thứ tự

Giả sử sau khi tích phân vận tốc, game cần kẹp vị trí trong vùng bản đồ. Không thể schedule hai job cùng **ghi** `Positions` rồi hy vọng job thứ hai luôn chạy sau job thứ nhất. Hãy đưa `JobHandle` của bước cập nhật vào lệnh `Schedule` của bước clamp.

Tạo **`MoveAndClampJobs.cs`**, sử dụng `MoveAgentsJob` ở mục 4:

```csharp
using System;
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

[BurstCompile]
public struct ClampPositionsJob : IJobParallelFor
{
    public NativeArray<float2> Positions;
    public float2 Min;
    public float2 Max;

    public void Execute(int index)
    {
        Positions[index] = math.clamp(
            Positions[index], Min, Max);
    }
}

public static class MoveAndClampJobs
{
    // Gọi ở main thread; caller sở hữu các NativeArray và handle.
    public static JobHandle Schedule(
        NativeArray<float2> positions,
        NativeArray<float2> velocities,
        float deltaTime, float2 min, float2 max,
        int batchSize = 64)
    {
        if (!positions.IsCreated || !velocities.IsCreated ||
            positions.Length != velocities.Length ||
            batchSize < 1)
            throw new ArgumentException("Input job không hợp lệ.");

        var move = new MoveAgentsJob
        {
            Positions = positions,
            Velocities = velocities,
            DeltaTime = deltaTime
        };
        JobHandle moveHandle = move.Schedule(
            positions.Length, batchSize);

        var clamp = new ClampPositionsJob
        {
            Positions = positions,
            Min = min,
            Max = max
        };

        // Job thứ hai chỉ bắt đầu sau dependency cần thiết.
        return clamp.Schedule(
            positions.Length, batchSize, moveHandle);
    }
}
```

**Ví dụ gọi từ main thread** (các NativeArray đã có owner và thời gian sống hợp lệ):

```csharp
// Trích trong controller; không phải một script độc lập.
JobHandle finalHandle = MoveAndClampJobs.Schedule(
    positions, velocities, 0.25f,
    new float2(-10f, -10f), new float2(10f, 10f));

finalHandle.Complete();
// Chỉ sau Complete mới đọc Positions hoặc Dispose mảng.
```

**Điểm chính:** job thứ nhất có thể chia dữ liệu cho các workers, job thứ hai cũng vậy, nhưng dependency đảm bảo **không ghi đè dữ liệu chưa hoàn tất**. `Complete` trên **handle cuối** kết thúc chuỗi dependency. Không cần gọi `moveHandle.Complete()` trước khi schedule bước hai; làm thế sẽ tạo điểm chờ không cần thiết.

### Giới hạn của ví dụ

- `MoveAndClampJobs.Schedule` kiểm tra điều kiện cấu trúc tối thiểu ở main thread; với project thật, kiểm thêm `deltaTime`, `min <= max` và dữ liệu không hữu hạn theo hợp đồng gameplay.
- `ClampPositionsJob` đọc và ghi `Positions[index]` của riêng nó; không dùng để tính một phép tổng toàn mảng hay tương tác giữa các phần tử nếu chưa thiết kế cơ chế đồng bộ/phân chia phù hợp.
- Job System không hứa worker chạy theo **thứ tự index 0, 1, 2...**. Nếu cần kết quả xác định theo một thứ tự, hãy dựa vào ánh xạ index đầu ra và luật reduction cụ thể, không dựa vào lịch thread.
- Với các job **đọc cùng mảng** mà không ghi, có thể có nhiều công việc song song theo quy tắc safety; nhưng nếu một job **ghi**, các job phụ thuộc phải được xâu chuỗi hoặc tổ chức quyền truy cập khác.

## 7. Giới hạn của Burst trong dự án MonoBehaviour

Việc Burst hỗ trợ một số API .NET/Unity có thể thay đổi theo **phiên bản compiler**; hãy coi bảng mục 2 là nguyên tắc tối thiểu cho ví dụ, không phải danh sách API được hỗ trợ đầy đủ cho mọi phiên bản. Khi một hàm không được biên dịch, xem diagnostics của Burst Compiler thay vì xóa hết validation hoặc tắt safety.

### Những ranh giới không được đi qua

| Nhu cầu | Cách dễ sai | Cách phù hợp |
| --- | --- | --- |
| Đọc vị trí nhân vật | Giữ `Transform[]` trong job và gọi `.position`. | Sao chép dữ liệu cần tính vào `NativeArray<float2>` ở main thread; hoặc dùng cơ chế transform job chuyên dụng khi phù hợp. |
| Truy vấn physics, NavMesh | Gọi `Physics.Raycast`, `NavMeshAgent` tùy ý trong `Execute`. | Dùng API physics job/query dành riêng được hỗ trợ, hoặc thực hiện bước truy vấn engine ở luồng hợp lệ rồi đưa kết quả thuần vào Burst job. |
| Log/Debug từng phần tử | `Debug.Log` trong `Execute`. | Ghi giá trị chẩn đoán vào native buffer nhỏ có giới hạn rồi đọc/log ở main thread sau `Complete`. |
| Dùng `List<Enemy>` | Đưa managed list/class vào job. | Chuyển sang struct dữ liệu thuần và `NativeArray`, với ánh xạ ID riêng nếu cần. |
| Cấp phát mỗi frame | `new NativeArray` trong mỗi `Update`, rồi để quên. | Cache container theo lifetime thích hợp; `Dispose` đúng thời điểm. |
| Tạo exception từ worker | `throw` trong nhánh lỗi của `Execute`. | Validate dữ liệu trước khi schedule; dùng cờ kết quả native nếu cần báo lỗi về main thread. |
| Sử dụng static state thay đổi liên tục | Job và main thread cùng cập nhật một static field. | Truyền dữ liệu rõ ràng qua struct job, container và dependency. |
| Thay toàn bộ gameplay bằng Burst | Viết UI, animation, scene-loading, audio theo cùng mẫu. | Chỉ đưa **phần tính toán có chi phí đáng kể** sang Burst; orchestration vẫn thuộc engine/gameplay. |

### `[BurstDiscard]` không phải phép biến mọi mã managed thành Burst

Một số phiên bản Burst hỗ trợ đánh dấu phương thức phụ trợ với `[BurstDiscard]` để **bỏ qua phần mã đó** khi biên dịch Burst (thường phục vụ diagnostics hoặc code chung). Không nên dùng nó để che một phương thức **bắt buộc** cho gameplay. Nếu tính toán chính bị bỏ qua ở bản Burst mà chỉ chạy ở bản managed, kết quả giữa hai cấu hình có thể khác nhau. Thay vì làm vậy, tách hẳn phần Unity API/managed ra main thread và giữ `Execute` thuần.

### Độ chính xác của phép toán float

Compiler có thể có tùy chọn **FloatMode/FloatPrecision**, ví dụ chế độ cho phép tối ưu phép toán floating-point mạnh hơn. Các phép toán **không kết hợp tuyệt đối** theo số thực khi dùng `float`:

\[
(a+b)+c\quad\text{có thể khác}\quad a+(b+c)
\]

do làm tròn. Nếu gameplay dùng kết quả float để chọn mục tiêu đúng ngưỡng, mô phỏng lockstep, phát hiện va chạm hay tính điểm cạnh tranh, phải test tolerance/semantics đúng yêu cầu. **Không mặc định Burst luôn cho kết quả bit-for-bit giống Mono/IL2CPP không Burst** ở mọi nền tảng và mọi tùy chọn tối ưu.

## 8. Kiểm thử kết quả trước khi đo hiệu năng

Phép toán vị trí là một bước tính xác định với input cố định; ta nên dùng **NUnit Edit Mode** để kiểm tra đầu ra trước. Tạo test assembly có tham chiếu tới runtime assembly chứa `MoveAgentsJob` và `MoveAndClampJobs`.

Tạo **`MoveAgentsJobTests.cs`**:

```csharp
using NUnit.Framework;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

public sealed class MoveAgentsJobTests
{
    [Test]
    public void ThreeAgents_MoveByVelocityTimesDeltaTime()
    {
        var positions = new NativeArray<float2>(3, Allocator.TempJob);
        var velocities = new NativeArray<float2>(3, Allocator.TempJob);
        try
        {
            positions[0] = new float2(10f, 5f);
            positions[1] = new float2(-1f, 1f);
            positions[2] = float2.zero;

            velocities[0] = new float2(2f, 0f);
            velocities[1] = new float2(0f, -4f);
            velocities[2] = new float2(3f, 4f);

            var job = new MoveAgentsJob
            {
                Positions = positions,
                Velocities = velocities,
                DeltaTime = 0.25f
            };

            JobHandle handle = job.Schedule(3, 1);
            handle.Complete(); // Bắt buộc trước khi đọc NativeArray.

            AssertPosition(positions[0], 10.5f, 5f);
            AssertPosition(positions[1], -1f, 0f);
            AssertPosition(positions[2], 0.75f, 1f);
        }
        finally
        {
            positions.Dispose();
            velocities.Dispose();
        }
    }

    [Test]
    public void ZeroDeltaTime_DoesNotMoveAgents()
    {
        var positions = new NativeArray<float2>(1, Allocator.TempJob);
        var velocities = new NativeArray<float2>(1, Allocator.TempJob);
        try
        {
            positions[0] = new float2(7f, -3f);
            velocities[0] = new float2(100f, 50f);

            var job = new MoveAgentsJob
            {
                Positions = positions,
                Velocities = velocities,
                DeltaTime = 0f
            };
            job.Schedule(1, 1).Complete();

            AssertPosition(positions[0], 7f, -3f);
        }
        finally
        {
            positions.Dispose();
            velocities.Dispose();
        }
    }

    [Test]
    public void ClampJob_RunsAfterMovement()
    {
        var positions = new NativeArray<float2>(1, Allocator.TempJob);
        var velocities = new NativeArray<float2>(1, Allocator.TempJob);
        try
        {
            positions[0] = new float2(9f, 0f);
            velocities[0] = new float2(8f, -4f);

            JobHandle handle = MoveAndClampJobs.Schedule(
                positions, velocities, 0.5f,
                new float2(-10f, -10f),
                new float2(10f, 10f), 1);
            handle.Complete();

            // Move ra (13, -2), rồi clamp x xuống 10.
            AssertPosition(positions[0], 10f, -2f);
        }
        finally
        {
            positions.Dispose();
            velocities.Dispose();
        }
    }

    private static void AssertPosition(
        float2 actual, float x, float y)
    {
        Assert.That(actual.x, Is.EqualTo(x).Within(0.00001f));
        Assert.That(actual.y, Is.EqualTo(y).Within(0.00001f));
    }
}
```

Ở đây `finally` dọn native arrays sau khi test đã **Complete**. Trong ba ví dụ, mọi đường chạy bình thường đều gọi `Complete` trước khi có assertion. Nếu mở rộng test để cố tình làm job thất bại **sau khi Schedule nhưng trước Complete**, hãy giữ `JobHandle` và chắc chắn hoàn tất dependency trong cleanup trước khi Dispose; không dùng `finally { Dispose(); }` như một cách thay thế đồng bộ khi handle còn pending.

### Một Play Mode test cho lifecycle controller

Edit Mode test chỉ chứng minh **toán và dependency**, không chứng minh `OnDisable` dọn đúng tài nguyên khi GameObject bị tắt trong runtime. Tạo **`MoveAgentsControllerPlayModeTests.cs`** trong Play Mode test assembly:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class MoveAgentsControllerPlayModeTests
{
    private GameObject fixture;

    [UnityTearDown]
    public IEnumerator Cleanup()
    {
        if (fixture != null)
            Object.Destroy(fixture);
        fixture = null;
        yield return null;
    }

    [UnityTest]
    public IEnumerator DisableAndReenable_ManagesNativeBuffers()
    {
        fixture = new GameObject("BurstMovement_Fixture");
        var controller = fixture.AddComponent<MoveAgentsController>();

        Assert.IsTrue(controller.HasNativeBuffers);
        yield return null; // Update/LateUpdate có cơ hội chạy.

        controller.enabled = false;
        Assert.IsFalse(controller.HasNativeBuffers);

        controller.enabled = true;
        Assert.IsTrue(controller.HasNativeBuffers);
        yield return null;
    }
}
```

Khi chạy, `[UnityTearDown]` hủy fixture; `OnDisable`/`OnDestroy` của controller đảm nhận cleanup idempotent. Nếu trong test cần kiểm chứng sâu hơn rằng **không còn native allocation**, dùng Memory Profiler/Jobs Debugger phù hợp. Property `HasNativeBuffers` chỉ là một dấu hiệu nội bộ, không chứng minh tất cả tài nguyên trong player đã được giải phóng.

### Test thành công có chứng minh Burst đang chạy?

**Không.** Các test trên xác nhận **logic của job** khi được schedule. Tùy cấu hình, job có thể chạy bằng fallback không Burst hoặc mã đã được Burst biên dịch. Phải kiểm tra **Burst enable/compile status**, xem diagnostics/Burst Inspector khi phù hợp và đo runtime khi bật/tắt cùng workload.

## 9. Cách so sánh cùng job khi Burst bật và tắt

Mục tiêu là tách ba yếu tố dễ bị lẫn:

1. **Đổi cấu trúc code/data** từ vòng lặp `MonoBehaviour` sang job.
2. **Song song hóa** bằng Job System.
3. **Biên dịch tối ưu** bằng Burst.

Để đo **lợi ích của Burst**, nên giữ **cùng một job**, cùng data layout, batchSize và số tác nhân; chỉ thay trạng thái biên dịch Burst theo chức năng package/Editor hỗ trợ. Nếu đồng thời chuyển từ 10.000 MonoBehaviour Update sang một job rồi bật Burst, không thể quy toàn bộ cải thiện cho riêng compiler.

### Quy trình đo

1. Dựng scene với một lượng dữ liệu đủ tạo chi phí đo được, ví dụ **4.096 tác nhân**, `batchSize = 64`, không đổi chất lượng đồ họa và số visual targets.
2. Khởi động scene, đợi bước khởi tạo/compile Burst lần đầu ổn định. Chạy các test tính đúng với đầu vào xác định.
3. Trong Editor nếu phiên bản hỗ trợ, tắt/bật **Burst Compilation** qua thiết lập Burst/Jobs tương ứng, giữ **đúng cùng job**. Đo nhiều frame sau warm-up ở mỗi cấu hình. Nếu cần kết luận về player, tạo các **build/config tương ứng** và xác minh Burst thực sự được áp dụng trên target.
4. Dùng **Profiler CPU Usage Timeline** để quan sát thời gian scheduling, worker jobs và đoạn main thread chờ `Complete`. Khi số phần tử nhỏ, chi phí schedule/sync có thể lớn hơn lợi ích biên dịch.
5. Thử thay **batchSize** trong một vòng đo **riêng**: kích thước quá nhỏ có thể tăng scheduling overhead, quá lớn làm phân phối việc kém. Không đổi batchSize cùng lúc đang đo tác dụng Burst on/off.
6. Đo tổng **Main Thread P50/P95, frame time, GC Alloc và memory**, không chỉ thời gian trong một marker. Không ghi kết luận về GPU/FPS nếu workload GPU đang là bottleneck.

| Lượt đo | Mã job | Burst | BatchSize | Dữ liệu | Điều cần giữ |
| --- | --- | --- | ---: | --- | --- |
| **A** | `MoveAgentsJob` | Tắt theo cơ chế cấu hình được hỗ trợ | 64 | 4.096 phần tử | Cùng scene, seed, thời gian bước mô phỏng, thiết bị. |
| **B** | `MoveAgentsJob` | Bật và xác minh compiler hoạt động | 64 | 4.096 phần tử | Chỉ thay Burst, đo sau warm-up. |
| **C** | `MoveAgentsJob` | Bật | 32 | 4.096 phần tử | Chỉ thay batchSize so với B. |
| **D** | `MoveAgentsJob` | Bật | 128 | 4.096 phần tử | Chỉ thay batchSize so với B. |

**Không có số ms/FPS định sẵn ở bảng này:** thời gian thực phụ thuộc CPU, nhiệt độ, backend, job size, scheduling, cấu hình Burst, Unity version và cách apply `Transform`. Bài tập yêu cầu tự đo; đừng trình bày số đo giả định thành kết quả benchmark thật.

## 10. Đọc Profiler và xử lý tình huống Burst không nhanh hơn

### Cần quan sát những phần nào?

| Công cụ/chỉ số | Tín hiệu cần tìm | Câu hỏi giải thích |
| --- | --- | --- |
| **Burst Inspector** | Job/method có được biên dịch và có diagnostics bất thường không? | `[BurstCompile]` thực sự được compiler xử lý trong cấu hình này chưa? |
| **CPU Profiler – Timeline** | Main thread schedule/wait/complete; job workers; marker của PlayerLoop. | Main thread có chờ kết quả quá sớm không? |
| **CPU Profiler – Hierarchy** | Thời gian tổng của script/scheduling, số lần gọi. | Vùng code đã tối ưu có chiếm đủ phần frame để đáng làm không? |
| **GC Alloc** | Cấp phát mỗi frame khi chuyển dữ liệu sang NativeArray/Transform. | Có managed array/ToArray/LINQ/log trong hot path ngoài job không? |
| **Memory Profiler** | Native containers, buffer và những object còn sống sau unload. | `Allocator.Persistent` có được Dispose đúng vòng đời không? |
| **GPU frame time** | Nút thắt GPU còn giữ frame budget? | Tối ưu CPU có cơ hội ảnh hưởng FPS hay không? |
| **Player build** | Trường hợp thực tế trên IL2CPP/nền tảng thiết bị. | Editor measurement có phản ánh thiết bị đích không? |

**Không đồng nhất “worker bận” với “game nhanh hơn”.** Một job tính xong sớm nhưng `LateUpdate` vẫn phải chờ `Complete` hoặc cập nhật hàng nghìn Transform trên main thread có thể chưa cải thiện tổng thời gian.

### Những nguyên nhân hay làm Burst ít lợi

1. **Bài toán quá nhỏ:** 20 phép cộng không bù đủ chi phí schedule, sync, copy input/output.
2. **Main thread Complete ngay:** job chưa kịp chạy song song, main thread chờ; thiết kế pipeline chưa tận dụng khoảng thời gian giữa schedule và lần đọc đầu.
3. **Làm nhiều việc ngoài Burst hơn trong Burst:** copy `Transform.position` vào native arrays và ghi về scene tốn hơn phép cộng trong `Execute`.
4. **Truy cập bộ nhớ rải rác:** dữ liệu không liên tục, container hoặc thuật toán không cho compiler vectorize hiệu quả.
5. **BatchSize không hợp:** quá nhỏ gây nhiều scheduling work; quá lớn giảm khả năng phân tải. Tối ưu batch theo thiết bị và workload, không dựa vào “64 luôn tốt”.
6. **Cấu hình biên dịch:** Editor chưa bật Burst, method không được compiler hỗ trợ, chạy ở fallback, Burst compilation chưa warm-up hoặc backend khác khi build.
7. **GPU bottleneck:** giảm CPU time có thật nhưng FPS vẫn bị giới hạn bởi GPU/VSync/targetFrameRate.

**Ví dụ:** nếu phép tính Burst cần 0,15 ms nhưng chuyển dữ liệu `Transform → NativeArray → Transform` tốn 1,2 ms, cần xem lại **ranh giới dữ liệu** và tần suất cập nhật GameObject thay vì tối ưu tiếp 0,15 ms. Các con số này chỉ minh họa phép cân đối; **không phải kết quả đo** của script trong bài.

### Đánh giá công bằng

Giữ bảng kết quả cho **ít nhất vài trăm frame ổn định** và nhiều lượt đo, ghi P50/P95 thời gian main thread, job worker/sync khi công cụ hỗ trợ, GC/native allocations, GPU time và độ chính xác dữ liệu. Tắt Deep Profile trong lượt timing chính vì instrumentation làm thay đổi overhead. Khi có thể, dùng bản build đại diện trên phần cứng đích và ghi Unity/Burst package version, scripting backend, CPU/OS, mức pin/nhiệt, quality, target FPS và resolution.

Nếu Burst nhanh hơn trên cùng job nhưng một phương án khác dùng **vòng lặp C# thường trên dữ liệu nhỏ** còn nhanh hơn tổng job + synchronization, chọn giải pháp hợp lý theo yêu cầu dự án; không dùng Burst chỉ vì có thể dùng.

## 11. Bài thực hành: di chuyển tác nhân và đo Burst có điều kiện

**Tình huống:** một game Unity mô phỏng hàng nghìn tác nhân 2D. Đội phát triển muốn dùng Burst để tính chuyển động, nhưng cần chắc chắn vị trí đúng, không có data race và không rò native buffers khi chuyển scene. Bài gồm **hai ca riêng**: ca tính tay bốn tác nhân và ca đo trên nhiều tác nhân.

### Dữ kiện ca A — tính tay, độc lập với benchmark

Sử dụng `MoveAgentsJob` với `DeltaTime = 0.5 s`.

| Tác nhân/index | Vị trí ban đầu (x, y) | Vận tốc (x, y), units/s | Vị trí sau bước Move |
| --- | --- | --- | --- |
| A / 0 | `(0, 0)` | `(2, 0)` | *Tự tính* |
| B / 1 | `(5, 2)` | `(-4, 2)` | *Tự tính* |
| C / 2 | `(-3, 1)` | `(0, -2)` | *Tự tính* |
| D / 3 | `(1, -1)` | `(1, 1)` | *Tự tính* |

Trong **ca riêng** chạy chuỗi `MoveAndClampJobs`, dùng cùng đầu vào và hộp giới hạn:

```text
Min = (-2, -1)
Max = ( 4,  2)
DeltaTime = 0.5 s
```

Phép clamp áp **sau Move**. Không coi kết quả đã clamp là expected của bài test chỉ chạy `MoveAgentsJob` mà không chạy job thứ hai.

### Dữ kiện ca B — đo song song

| Thuộc tính | Giá trị |
| --- | --- |
| Số tác nhân | **4.096** |
| Dữ liệu mỗi tác nhân | Hai `float2`: vị trí và vận tốc |
| Kích thước mỗi `float2` | **8 byte** dữ liệu thô (2 × `float` 32-bit) |
| BatchSize ban đầu | **64** |
| Hai lượt đầu | Cùng `MoveAgentsJob`, **Burst tắt/bật** theo cấu hình được hỗ trợ |
| Lượt bổ sung | Burst bật, thử batchSize **32** và **128** |
| Thời gian bước mô phỏng khi kiểm tra correctness | **0.5 s** theo ca A; benchmark runtime sử dụng clock thống nhất theo thiết kế |
| Điều phải giữ | Cùng seed/input, scene, quality, hardware và khoảng frame đo |

### Phần 1 — Chuẩn bị và chạy tính đúng

1. Kiểm tra Burst/Collections/Mathematics, tạo file `MoveAgentsJob.cs`, `MoveAgentsController.cs` và `MoveAndClampJobs.cs`. Đảm bảo Assembly Definition/reference đúng.
2. Tạo test assembly, chạy các NUnit tests ở mục 8. Với ca A, dùng bốn cặp vị trí/vận tốc trong bảng và so **từng tọa độ**, không chỉ so tổng số tác nhân.
3. Dùng Play Mode test để xác nhận `HasNativeBuffers` đúng khi enable/disable; thử đổi scene khi có job pending để controller phải `Complete` rồi mới `Dispose`.
4. Trong scene demo, gắn vài `Transform` vào `visualTargets` để kiểm tra hình ảnh chuyển động, nhưng **không dùng số lượng Transform nhìn thấy** để suy ra số phần tử thực được job xử lý.
5. Đặt `Time.timeScale = 0` trong ca riêng; controller không schedule bước tích phân mới và vị trí phải giữ ổn định. Khôi phục timeScale sau thử.

### Phần 2 — Đo có kiểm soát

1. Đặt `agentCount = 4096`, `batchSize = 64`, giữ số visual targets **như nhau** ở các lượt. Nếu so chi phí tính toán thuần, để `visualTargets` rỗng và ghi điều kiện; nếu so game thật, cập nhật cùng số visual targets trong cả hai.
2. Warm-up một lượt; kiểm tra Burst Inspector/diagnostics và Profiler để xác nhận job đang chạy ở cấu hình cần thử.
3. Đo ca B với Burst tắt và bật trên **cùng job/data**, ghi Main Thread P50/P95, worker/sync, GC Alloc, memory và GPU/frame time. Không đổi batching/camera/shadow cùng lúc.
4. Khi Burst bật, thử batchSize `32` rồi `128`; chụp kết quả độc lập. Kiểm tra có tăng thời gian chờ `Complete` hoặc giảm khả năng phân tải không.
5. Đo lại trong player build trên thiết bị đích nếu cần đưa kết quả vào quyết định tối ưu; không suy FPS target từ một capture Editor.

### Bảng tự đối chiếu

| Câu hỏi | Kết quả đúng |
| --- | --- |
| A: `(0,0) + (2,0) × 0.5` | **`(1,0)`** |
| B: `(5,2) + (-4,2) × 0.5` | **`(3,3)`** |
| C: `(-3,1) + (0,-2) × 0.5` | **`(-3,0)`** |
| D: `(1,-1) + (1,1) × 0.5` | **`(1.5,-0.5)`** |
| Sau Move+Clamp, A | **`(1,0)`** |
| Sau Move+Clamp, B | **`(3,2)`**, do y kẹp ở 2 |
| Sau Move+Clamp, C | **`(-2,0)`**, do x kẹp ở -2 |
| Sau Move+Clamp, D | **`(1.5,-0.5)`** |
| `DeltaTime = 0` | Không thay vị trí trong phép tính; controller có thể bỏ qua schedule. |
| 4.096 tác nhân × 2 `float2` × 8 byte | **65.536 byte = 64 KiB dữ liệu thô**; chưa tính native allocator/Transform/rendering. |
| Chia 4.096 phần tử theo batchSize 64 | **64 nhóm số học** nếu chia đều; không được diễn giải thành 64 worker threads hoặc đúng 64 native tasks. |
| Burst có chắc giảm FPS budget không? | **Không**, còn CPU/GPU bottleneck, overhead và đồng bộ. |

**Không có đáp án số ms/FPS cho ca B:** người học phải profile trên cấu hình thực. Ca A và ca B là những tình huống độc lập; `DeltaTime=0.5` ở ca tính tay không phải thời gian của mỗi frame render trong bản game 60 FPS.

## 12. Lỗi thường gặp khi chuyển sang Burst Jobs

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra hoặc sửa |
| --- | --- | --- |
| `[BurstCompile]` có nhưng không thấy cải thiện | Chưa bật compiler, code chưa Burst-eligible, workload nhỏ hoặc sync quá sớm. | Burst Inspector, compiler diagnostics, cùng job khi Burst bật/tắt, Profiler Timeline. |
| Compiler báo kiểu không hỗ trợ | Struct job chứa `List<T>`, `string`, `GameObject` hoặc API managed. | Chuyển phần dữ liệu thuần sang `NativeArray<T>`, giữ Unity API ở main thread. |
| Access violation/safety exception | Đọc/ghi container trước Complete, sau Dispose hoặc index sai. | Giữ JobHandle, kiểm tra ownership, dependency và bounds; bật safety checks. |
| Mảng velocity ngắn hơn position | `Execute(i)` đọc index không tồn tại. | Validate length **trước Schedule**. |
| Kết quả thỉnh thoảng khác nhau | Hai job ghi chung mảng không có dependency hoặc dựa vào thứ tự worker. | Xâu chuỗi handle, phân vùng ghi độc lập. |
| Tắt GameObject gây lỗi native allocation | `Dispose` trước khi job pending hoàn tất, hoặc không Dispose. | `CompletePending()` trước cleanup, idempotent `OnDisable`/`OnDestroy`. |
| Frame time tăng khi bật Jobs | Schedule/Complete overhead lớn hơn lượng toán được chuyển đi. | Batch công việc, giảm điểm sync, đo main thread/worker. |
| GameObject không tự di chuyển dù job chạy | Job chỉ cập nhật NativeArray, không cập nhật Transform. | Apply output sau Complete trên main thread hoặc đường transform-job phù hợp. |
| Kết quả Burst khác C# tại ngưỡng float | Khác cách tối ưu/làm tròn floating point hoặc phép toán không xác định theo thứ tự. | Test biên, chọn precision/semantics theo yêu cầu, không thay đổi luật ngầm. |
| GC Alloc thấp nhưng RAM vẫn tăng | NativeArray/NativeContainer Persistent không Dispose hoặc cache giữ mãi. | Memory Profiler, Native Leak Detection, cleanup theo owner. |
| Physics/AI sai sau tối ưu | Thay thời điểm cập nhật, biến bước fixed thành delta render hoặc bỏ kiểm tra collider. | Test gameplay tại FPS thấp và so thứ tự cập nhật/va chạm. |
| Profiler Editor tốt nhưng mobile không cải thiện | Khác AOT, CPU, số core, compiler config hoặc GPU-bound. | Build trên target và đo lại sau warm-up. |

## 13. Câu hỏi tự kiểm tra

1. Unity Job System, Burst và ECS khác nhau ở trách nhiệm nào?
2. Vì sao thêm `[BurstCompile]` lên một `MonoBehaviour.Update()` bình thường không đủ để biến toàn bộ code thành Burst job?
3. Vì sao `NativeArray<float2>` thích hợp hơn `List<Transform>` để truyền vào `IJobParallelFor`?
4. `[ReadOnly]` dùng với mảng nào trong `MoveAgentsJob`? Tại sao `Positions` không dùng `[WriteOnly]`?
5. Vì sao `Schedule()` không phải lời hứa rằng output đã sẵn sàng để main thread đọc ngay?
6. Khi nào `Complete()` là bắt buộc và vì sao cần trước `Dispose()`?
7. Hai job ghi cùng `Positions` cần truyền dependency như thế nào?
8. Một `Execute` có thể chạy trước `Execute` của index nhỏ hơn không?
9. Vì sao `Debug.Log`, `Transform.position`, `new List<T>()` không nên nằm trong Burst `Execute`?
10. Lợi ích của Burst có bắt buộc đồng nghĩa giảm số draw calls hay tăng FPS không?
11. Muốn so hiệu quả compiler Burst, tại sao phải giữ **cùng job và dữ liệu** giữa hai lượt đo?
12. Job xử lý 4.096 phần tử với batchSize 64 có tự chạy trên 64 thread không?
13. Khi phép toán float ở biên thay đổi sau Burst optimization, nên làm gì trước khi phát hành?
14. Nếu job hoàn tất rất nhanh nhưng hàng nghìn Transform vẫn phải cập nhật ở main thread, nên profile phần nào?

**Đáp án định hướng:** (1) Schedule/dependency; native optimization; kiến trúc entity/data/system. (2) Chỉ code có đường biên dịch được Burst hỗ trợ mới được tối ưu. (3) Dữ liệu value type native, không kéo managed/UnityEngine.Object vào worker. (4) Velocities đọc; Positions đọc và ghi. (5) Schedule bất đồng bộ. (6) Trước khi đọc/ghi conflicting và dọn tài nguyên; tránh worker dùng memory đã giải phóng. (7) Handle của job trước truyền vào Schedule của job sau. (8) Có; không dựa vào thứ tự worker. (9) Các API/kiểu không thuộc phần code Burst job thuần. (10) Không; bottleneck có thể ở sync, GPU, render/engine. (11) Tách tác động compiler khỏi việc đổi thuật toán/số thread. (12) Không, batchSize không phải thread count. (13) Kiểm tra hợp đồng tính đúng/dung sai và cấu hình float. (14) Đo chi phí copy/apply Transform và wait time.

## Kết luận

**Burst có ích khi mã đáp ứng các giới hạn biên dịch và dữ liệu được tổ chức phù hợp**, đặc biệt với các phép toán lặp trên số lượng lớn value types trong `NativeArray`. Trong một dự án Unity dựa trên GameObject, cách triển khai bền vững là tách **job tính toán thuần** khỏi **main thread điều phối scene**, khai báo `[ReadOnly]` và dependency chính xác, rồi luôn **Complete trước khi đọc hoặc Dispose**. Dùng NUnit/Play Mode test để giữ kết quả và vòng đời đúng; dùng Burst Inspector và Profiler để xác nhận compiler hoạt động và lợi ích đủ lớn trên thiết bị đích. Đừng bật Burst như một công tắc giải quyết mọi chậm trễ: hiệu quả cuối cùng còn phụ thuộc chi phí schedule, đồng bộ, chuyển dữ liệu, cập nhật Transform và nút thắt CPU/GPU của chính trò chơi.




