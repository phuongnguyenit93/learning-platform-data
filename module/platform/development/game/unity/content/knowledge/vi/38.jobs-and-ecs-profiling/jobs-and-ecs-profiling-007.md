# Tăng số lượng cá theo từng đợt và xác định khi nào chi phí chuyển dữ liệu lấn át phần tiết kiệm

Một trò chơi Unity mô phỏng đàn cá có thể chạy mượt với 250 con nhưng bắt đầu giật khi tăng lên 4.000 hoặc 8.000 con. Chuyển phép tính bơi từ vòng lặp C# sang **Job System + Burst** có thể giảm chi phí tính toán, nhưng nếu vị trí của từng con cá vẫn nằm trong `Transform`, mỗi frame game phải đọc dữ liệu từ scene, chép sang `NativeArray`, chờ job và áp kết quả trở lại GameObject. Với đàn cá ít hoặc thuật toán nhẹ, **chi phí chuyển dữ liệu và đồng bộ có thể lớn hơn phần CPU tiết kiệm được**.

Bài thuộc chương **Đo hiệu năng Jobs và ECS** của module **GAME_UNITY**: phát triển và phát hành game Unity với scene, GameObject/prefab, hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta xây một phép thử **tăng cá theo từng đợt**, giữ thuật toán nhất quán giữa hai đường thực thi, đo các giai đoạn riêng và tìm điểm hòa vốn thực tế.

## 1. Kết quả học tập và phạm vi

Sau bài này, bạn có thể:

1. Thiết kế một bài thử đàn cá tăng từ **250 tới 8.000** con theo các đợt có thể tái lập.
2. Phân biệt thời gian **Gather, CopyIn, Schedule, Execute, Complete, CopyOut và Apply**.
3. Dùng `IJobParallelFor`, `BurstCompile` và `NativeArray<float3>` trong một bài toán cập nhật cá độc lập.
4. Đo đúng chi phí ở **main thread**, **worker threads** và toàn bộ **frame time**.
5. Hiểu vì sao `JobHandle.Complete()` có thể biến công việc song song thành điểm chờ.
6. Tính lượng dữ liệu phải chuyển qua ranh giới managed/native và chi phí buffer cư trú.
7. Tìm **số cá và mức tính toán** mà Job + Burst bắt đầu có lợi.
8. Phân biệt kết luận về **Jobs bọc GameObject** với **ECS dữ liệu đã nằm trong chunks**.
9. Kiểm tra logic bơi, kết quả số học, spawn/despawn, safety và Dispose đúng vòng đời.
10. Viết báo cáo A/B có **p50, p95, Calls, GC, memory và ràng buộc chất lượng gameplay** trên Player build.

**Phạm vi quan trọng:** thuật toán bơi trong bài hướng từng con cá về một mục tiêu và có dao động nhỏ, **không phải boids đầy đủ** với tách đàn, căn hướng, láng giềng hoặc va chạm. Mục đích là làm rõ **chi phí cầu nối dữ liệu và điểm hòa vốn của Jobs**, không phải triển khai toàn bộ AI đàn cá.

## 2. Ba phương án phải phân biệt

| Phương án | Dữ liệu chính nằm ở đâu? | Chi phí đáng chú ý |
| --- | --- | --- |
| **A – MonoBehaviour/C#** | Transform và các mảng C# | Đọc Transform, vòng lặp tính toán, ghi Transform |
| **B – GameObject + Job/Burst** | Transform vẫn là nguồn vị trí; job dùng NativeArrays | Đọc Transform, copy dữ liệu, schedule, chờ, copy kết quả, ghi Transform |
| **C – Data-oriented/ECS** | Trạng thái mô phỏng chủ yếu trong NativeArrays hoặc ECS chunks | Jobs/systems, đồng bộ những thứ cần hiển thị, structural changes, rendering |

**A và B** sẽ được so sánh bằng mã chạy cùng một công thức trên cùng đàn cá. **C** được đánh giá ở mức kiến trúc và phép đo bổ sung: ECS chỉ tiết kiệm chi phí cầu nối nếu trạng thái thật đã được tổ chức theo hướng data-oriented. Đưa `Transform` sang một mảng mới mỗi frame rồi gọi đó là ECS **không làm chi phí copy biến mất**.

## 3. Sơ đồ đường đi dữ liệu của một frame

~~~mermaid
flowchart TD
    A[Fish Transforms + vận tốc đang giữ] --> B[Gather positions trên main thread]
    B --> C{Chế độ xử lý}
    C -- C# --> D[Compute tuần tự trên main thread]
    C -- Jobs --> E[CopyIn positions/velocities vào NativeArrays]
    E --> F[Schedule IJobParallelFor]
    F --> G[Burst Execute trên worker threads]
    G --> H[Complete: chờ dependency]
    H --> I[CopyOut positions/velocities]
    D --> J[Apply Transform + lưu vận tốc]
    I --> J
    J --> K[Frame tiếp theo]
~~~

Đường Jobs phải trả lời đủ bốn câu hỏi:

- **Dữ liệu gốc ở đâu?** Ở `Transform`, một managed simulation array hay ECS component chunks?
- **Dữ liệu nào phải copy?** Toàn bộ vị trí/vận tốc hay chỉ những con cá active/visible?
- **Khi nào cần kết quả?** Ngay trong frame, trước physics step hay chấp nhận trễ một frame?
- **Ai cập nhật vị trí cuối?** Transform, Rigidbody/Physics, animation/root motion hay Entities rendering?

Nếu vừa để Rigidbody điều khiển vị trí vừa để job ghi Transform, kết quả benchmark có thể nhanh nhưng **logic vật lý không đúng**. Trong bài, cá dùng Transform đơn giản; không có Rigidbody điều khiển di chuyển.

## 4. Mô hình chi phí và điểm hòa vốn

Đặt thời gian của một frame:

\[
T_A = T_{\mathrm{gather}} + T_{\mathrm{compute,C\#}} +
T_{\mathrm{apply}}
\]

\[
T_B = T_{\mathrm{gather}} + T_{\mathrm{copyIn}} +
T_{\mathrm{schedule}} + T_{\mathrm{wait}} +
T_{\mathrm{copyOut}} + T_{\mathrm{apply}}
\]

Ở đây `T_wait` là **thời gian main thread ở tại `Complete()`**, không phải số đo tổng CPU của job đang chạy ở worker. Nếu schedule sớm và làm việc độc lập, main thread có thể **che giấu** một phần thời gian job execute. Nếu `Complete()` ngay sau `Schedule()`, main thread có thể đứng chờ gần hết công việc.

Bước tối ưu B đáng cân nhắc khi:

\[
T_{\mathrm{copyIn}} + T_{\mathrm{schedule}} +
T_{\mathrm{wait}} + T_{\mathrm{copyOut}}
< T_{\mathrm{compute,C\#}}
\]

với `Gather`, `Apply` và kết quả gameplay được giữ tương đương. Đây là **điều kiện minh họa**; frame thực còn có dependencies, render/physics và mức sử dụng nhiều CPU cores.

### Dữ liệu giả định để tập suy luận

| Thành phần (ms/frame) | A – C# | B – Job/Burst |
| --- | ---: | ---: |
| Gather | 0,35 | 0,35 |
| Compute C# | 1,60 | — |
| CopyIn | — | 0,32 |
| Schedule | — | 0,08 |
| Complete wait | — | 0,55 |
| CopyOut | — | 0,21 |
| Apply | 0,40 | 0,40 |
| **Tổng** | **2,35** | **1,91** |

Tình huống giả định này B tiết kiệm **0,44 ms/frame**. Nhưng nếu phép bơi đơn giản làm Compute C# chỉ mất **0,30 ms** mà overhead Jobs gần như không đổi, A sẽ nhanh hơn đáng kể.

**Không dùng số giả định làm kết quả Unity.** Học viên phải đo lại trong Player build và xem nhiều frames, đặc biệt là p95/max.

## 5. Tính lượng dữ liệu đi qua cầu nối

Trong phép thử, mỗi cá có vị trí và vận tốc kiểu `float3` (ba số float, thường tương ứng **12 bytes dữ liệu**). Với B, ta chuyển:

- **Input:** N vị trí + N vận tốc, khoảng **24N bytes**.
- **Output:** N vị trí mới + N vận tốc mới, khoảng **24N bytes**.
- **Tổng dữ liệu được sao chép bởi CopyIn/CopyOut:** khoảng **48N bytes/frame**.

| Số cá N | Input + output tối thiểu | Tốc độ chuyển thô nếu 60 FPS |
| ---: | ---: | ---: |
| 250 | 12 KB/frame | 0,72 MB/s |
| 500 | 24 KB/frame | 1,44 MB/s |
| 1.000 | 48 KB/frame | 2,88 MB/s |
| 2.000 | 96 KB/frame | 5,76 MB/s |
| 4.000 | 192 KB/frame | 11,52 MB/s |
| 8.000 | 384 KB/frame | 23,04 MB/s |

Đây là **dung lượng payload tính toán** theo KB/MB thập phân, không phải lượng memory traffic thực trên bus: còn có cache misses, việc đọc/ghi Transform, allocator, alignment và nhiều lớp dữ liệu engine. Khối lượng nhỏ nhìn trên giấy vẫn có thể tốn thời gian nếu truy cập component rải rác.

Trong mẫu code có **bốn mảng `float3[]` managed** và **bốn `NativeArray<float3>`**. Riêng payload của tám buffer này xấp xỉ **96N bytes** ở cùng một thời điểm, chưa kể `Transform`, Renderer, mảng references và overhead. Nếu thiết kế simulation state lâu dài trong native memory, có thể loại bỏ một số bản sao.

## 6. Thiết kế các đợt cá và biến cần kiểm soát

Dùng một prefab cá đơn giản: Transform, Mesh/Renderer, Material được chia sẻ, **không tự động gắn Animator, Rigidbody hoặc nhiều MonoBehaviour script** vào mỗi cá trong phép thử đầu. Khi đã hiểu chi phí của Jobs, mới thêm các hệ thật và đo lại.

| Thông số | Giá trị cho bài thử |
| --- | --- |
| Số cá ban đầu | 0 |
| Mỗi đợt thêm | **250 con** |
| Các mốc báo cáo | **250, 500, 1.000, 2.000, 4.000, 8.000** |
| Mục tiêu bơi | Một Transform cố định hoặc chuyển động được ghi sẵn |
| Compute work/agent | **K = 1, 8, 32** vòng lặp toán |
| Batch size | **32, 64, 128** |
| Delta time | Cùng dãy `deltaTime` hoặc chạy kịch bản cố định |
| Thời gian warm-up | Ví dụ 120 frames trước lấy mẫu |
| Đo chính | 300–600 frames ổn định cho mỗi ca |
| Nền tảng | Desktop Player; thiết bị mobile nếu game hỗ trợ |
| Kết quả | CPU p50/p95, stage markers, worker time, GC, frame time, sai số |

**Không đo một frame đang `Instantiate` 250 cá rồi trộn vào thời gian bơi ổn định.** Spawn là một phép đo khác: ghi spike của bước tạo prefab riêng, chờ warm-up xong mới đo đường Update của đàn cá.

### Nguyên tắc so công bằng

1. A và B có **cùng số cá và cùng vị trí đầu**, cùng điểm mục tiêu.
2. Hai nhánh sử dụng **chính xác cùng hàm tính toán**.
3. Mỗi lần thử A/B **reset đàn cá về seed ban đầu**; không so A sau 3 phút mô phỏng với B từ trạng thái khác.
4. Không đồng thời đổi `N`, `K`, batch, resolution, material hoặc quality rồi suy ra riêng tác động của Jobs.
5. Không bật Deep Profiling trong phép đo tốc độ cuối; instrumentation chi tiết có overhead.
6. Bật Burst compilation đúng backend và build configuration; không so C# Editor với Burst Player.
7. Ghi cả GPU frame time: 8.000 cá có Renderer có thể **GPU-bound**, khiến tối ưu Jobs không tăng FPS.

## 7. Thuật toán bơi dùng chung cho C# và Burst

Để tách chi phí điều phối khỏi phần toán, mỗi cá tiến về điểm mục tiêu với vận tốc thay đổi từ từ và một dao động nhỏ phụ thuộc vị trí. `K` làm lượng tính toán tăng nhưng **không thay số lượng dữ liệu phải copy**.

~~~text
Input:  position, velocity, targetPosition, dt, speed, turnRate, K
        |
        +-- Tính hướng tới target
        +-- K lần tính dao động có tác động thật lên turn factor
        +-- Interpolate velocity
        +-- Tính newPosition
        |
Output: newPosition, newVelocity
~~~

Các cá độc lập theo index nên đây là bài toán phù hợp cho `IJobParallelFor`. Nó **chưa tính neighbor interactions** như separation/alignment/cohesion của boids thực; nếu thêm logic nhìn lân cận O(N²), workload, data access và kết luận điểm hòa vốn sẽ thay đổi.

### FishSwimMath.cs và FishStepJob.cs

~~~csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

public static class FishSwimMath
{
    public static void Step(
        float3 position,
        float3 velocity,
        float3 target,
        float dt,
        float speed,
        float turnRate,
        int workIterations,
        out float3 newPosition,
        out float3 newVelocity)
    {
        float3 towardTarget = target - position;
        float invDistance = math.rsqrt(
            math.lengthsq(towardTarget) + 0.001f);

        float3 desiredVelocity =
            towardTarget * invDistance * speed;

        float wobble = 0f;

        for (int k = 0; k < workIterations; k++)
        {
            float phase = position.x * 0.13f +
                          position.z * 0.17f +
                          k * 0.11f;

            // Đây là phép tính thật: kết quả ảnh hưởng vận tốc.
            wobble += math.sin(phase) * 0.0005f;
        }

        float blend = math.saturate(
            (turnRate + wobble) * dt);

        newVelocity = math.lerp(
            velocity, desiredVelocity, blend);

        newPosition = position + newVelocity * dt;
    }
}

[BurstCompile]
public struct FishStepJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> Positions;
    [ReadOnly] public NativeArray<float3> Velocities;

    [WriteOnly] public NativeArray<float3> NextPositions;
    [WriteOnly] public NativeArray<float3> NextVelocities;

    public float3 Target;
    public float DeltaTime;
    public float Speed;
    public float TurnRate;
    public int WorkIterations;

    public void Execute(int index)
    {
        FishSwimMath.Step(
            Positions[index],
            Velocities[index],
            Target,
            DeltaTime,
            Speed,
            TurnRate,
            WorkIterations,
            out float3 nextPosition,
            out float3 nextVelocity);

        NextPositions[index] = nextPosition;
        NextVelocities[index] = nextVelocity;
    }
}
~~~

**Lưu ý kỹ thuật:**

- `IJobParallelFor.Execute(index)` không đọc `Transform`, không gọi `GetComponent` và không Instantiate GameObject.
- Input có `[ReadOnly]`, output có `[WriteOnly]`; mỗi index chỉ được job của nó ghi, nên không có tranh chấp giữa các cá.
- `math.sin` và phép tính float có thể được Burst tối ưu khác với C# thông thường. **Kết quả cần so với tolerance**, không ép bằng nhau từng bit.
- K quá nhỏ khiến scheduling overhead nổi bật. K tăng đủ lớn giúp quan sát tình huống compute đáng song song hóa.
- Đây là phép mô phỏng bơi **không có Rigidbody**; nếu game dùng Physics hoặc NavMesh, phải xác định system owner và thứ tự áp kết quả trước khi đưa vào sản phẩm.

## 8. Benchmark hoàn chỉnh: C# chính tuyến so với Job + Burst

Component sau **tái sử dụng buffer** khi số cá không đổi, đặt marker cho từng bước và dùng **cùng `FishSwimMath.Step`** trong hai nhánh. Đặt ở GameObject chuyên đo, không trên từng cá.

### FishSwimBenchmark.cs

~~~csharp
using System;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using Unity.Profiling;
using UnityEngine;

public sealed class FishSwimBenchmark : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private bool useJobs = true;
    [SerializeField, Range(1, 64)] private int workIterations = 8;
    [SerializeField, Range(1, 256)] private int batchSize = 64;
    [SerializeField, Min(0f)] private float swimSpeed = 2.5f;
    [SerializeField, Min(0f)] private float turnRate = 3f;

    private Transform[] fish = Array.Empty<Transform>();

    private float3[] positions;
    private float3[] velocities;
    private float3[] nextPositions;
    private float3[] nextVelocities;

    private NativeArray<float3> nativePositions;
    private NativeArray<float3> nativeVelocities;
    private NativeArray<float3> nativeNextPositions;
    private NativeArray<float3> nativeNextVelocities;

    private static readonly ProfilerMarker StepMarker =
        new ProfilerMarker("Fish.Step");
    private static readonly ProfilerMarker GatherMarker =
        new ProfilerMarker("Fish.Gather");
    private static readonly ProfilerMarker MainMarker =
        new ProfilerMarker("Fish.MainCompute");
    private static readonly ProfilerMarker CopyInMarker =
        new ProfilerMarker("Fish.CopyIn");
    private static readonly ProfilerMarker ScheduleMarker =
        new ProfilerMarker("Fish.Schedule");
    private static readonly ProfilerMarker CompleteMarker =
        new ProfilerMarker("Fish.CompleteWait");
    private static readonly ProfilerMarker CopyOutMarker =
        new ProfilerMarker("Fish.CopyOut");
    private static readonly ProfilerMarker ApplyMarker =
        new ProfilerMarker("Fish.Apply");

    public int FishCount => fish.Length;

    // Chỉ gọi khi thay đổi số cá, không gọi mỗi Update.
    public void BindFish(Transform[] population)
    {
        ReleaseBuffers();

        fish = population ?? Array.Empty<Transform>();

        if (isActiveAndEnabled)
            EnsureBuffers();
    }

    private void OnEnable()
    {
        EnsureBuffers();
    }

    private void Update()
    {
        int count = fish.Length;
        if (count == 0)
            return;

        EnsureBuffers();

        float deltaTime = Time.deltaTime;
        if (deltaTime <= 0f)
            return;

        Vector3 goal = target != null
            ? target.position : Vector3.zero;
        float3 goalNative = new float3(
            goal.x, goal.y, goal.z);

        using (StepMarker.Auto())
        {
            using (GatherMarker.Auto())
            {
                for (int i = 0; i < count; i++)
                {
                    // Benchmark yêu cầu cá còn tồn tại.
                    Transform source = fish[i];

                    Vector3 p = source != null
                        ? source.position : Vector3.zero;

                    positions[i] = new float3(
                        p.x, p.y, p.z);
                }
            }

            if (useJobs)
            {
                using (CopyInMarker.Auto())
                {
                    nativePositions.CopyFrom(positions);
                    nativeVelocities.CopyFrom(velocities);
                }

                var job = new FishStepJob
                {
                    Positions = nativePositions,
                    Velocities = nativeVelocities,
                    NextPositions = nativeNextPositions,
                    NextVelocities = nativeNextVelocities,
                    Target = goalNative,
                    DeltaTime = deltaTime,
                    Speed = swimSpeed,
                    TurnRate = turnRate,
                    WorkIterations = workIterations
                };

                JobHandle handle;

                using (ScheduleMarker.Auto())
                {
                    handle = job.Schedule(
                        count, Mathf.Max(1, batchSize));
                }

                using (CompleteMarker.Auto())
                {
                    // Cố ý đợi ngay để đo chi phí đồng bộ.
                    handle.Complete();
                }

                using (CopyOutMarker.Auto())
                {
                    nativeNextPositions.CopyTo(nextPositions);
                    nativeNextVelocities.CopyTo(nextVelocities);
                }
            }
            else
            {
                using (MainMarker.Auto())
                {
                    for (int i = 0; i < count; i++)
                    {
                        FishSwimMath.Step(
                            positions[i],
                            velocities[i],
                            goalNative,
                            deltaTime,
                            swimSpeed,
                            turnRate,
                            workIterations,
                            out nextPositions[i],
                            out nextVelocities[i]);
                    }
                }
            }

            using (ApplyMarker.Auto())
            {
                for (int i = 0; i < count; i++)
                {
                    velocities[i] = nextVelocities[i];

                    Transform destination = fish[i];
                    if (destination == null)
                        continue;

                    float3 p = nextPositions[i];

                    destination.position = new Vector3(
                        p.x, p.y, p.z);
                }
            }
        }
    }

    private void EnsureBuffers()
    {
        int count = fish.Length;

        if (count <= 0)
            return;

        if (positions != null &&
            positions.Length == count &&
            nativePositions.IsCreated &&
            nativeVelocities.IsCreated &&
            nativeNextPositions.IsCreated &&
            nativeNextVelocities.IsCreated)
        {
            return;
        }

        ReleaseBuffers();

        positions = new float3[count];
        velocities = new float3[count];
        nextPositions = new float3[count];
        nextVelocities = new float3[count];

        nativePositions = new NativeArray<float3>(
            count, Allocator.Persistent);
        nativeVelocities = new NativeArray<float3>(
            count, Allocator.Persistent);
        nativeNextPositions = new NativeArray<float3>(
            count, Allocator.Persistent);
        nativeNextVelocities = new NativeArray<float3>(
            count, Allocator.Persistent);
    }

    private void OnDisable()
    {
        ReleaseBuffers();
    }

    private void ReleaseBuffers()
    {
        // Mẫu luôn Complete job trong cùng Update.
        // Nếu để job chạy qua frame, phải lưu và Complete handle
        // trước khi Dispose hoặc resize.
        if (nativePositions.IsCreated)
            nativePositions.Dispose();

        if (nativeVelocities.IsCreated)
            nativeVelocities.Dispose();

        if (nativeNextPositions.IsCreated)
            nativeNextPositions.Dispose();

        if (nativeNextVelocities.IsCreated)
            nativeNextVelocities.Dispose();

        positions = null;
        velocities = null;
        nextPositions = null;
        nextVelocities = null;
    }
}
~~~

### Đọc đúng những đánh đổi của mã

- **`Fish.Gather` giống nhau** ở cả hai nhánh: đọc vị trí của từng Transform trên main thread.
- A thực hiện `Fish.MainCompute` theo vòng lặp C# và không phải copy vào NativeArray.
- B thực hiện **hai lượt CopyIn** và **hai lượt CopyOut**, đồng thời schedule job và chờ ở `Complete`.
- **`Fish.Apply` giống nhau**: ghi vị trí mới vào Transform, cập nhật vận tốc cho frame sau.
- Các `NativeArray` dùng `Allocator.Persistent`, được tạo lại **khi kích thước thay đổi**, không tạo mới mỗi frame.
- `OnDisable` Dispose toàn bộ NativeArrays. Mẫu không có job pending vì luôn Complete ngay trong Update. Nếu sau này xử lý qua nhiều frames, phải giữ JobHandle và hoàn tất dependencies trước khi Dispose.
- `BindFish` là **ranh giới thay đổi dân số**: reallocate/khởi tạo lại vận tốc. Mẫu đo có chủ ý không gán các thay đổi này vào kết quả steady-state khi số cá đã ổn định.
- GameObject cá phải còn tồn tại khi đo. Code có guard null nhằm tránh exception nhưng không dùng để benchmark khối lượng cá có nhiều phần tử đã bị Destroy.

### Cần hiểu về `useJobs`

Chuyển checkbox giữa A/B khi đàn cá đang bơi có thể cho kết quả không hoàn toàn công bằng vì vị trí/vận tốc và trạng thái cache đã khác. **Benchmark chính thức phải reset dân số và kịch bản** trước từng mode, sau đó warm-up và thu cùng số frames.

### Ngân sách bộ nhớ

Ví dụ với 8.000 cá, riêng payload của bốn managed arrays và bốn NativeArrays xấp xỉ **768 KB**. Đây chưa tính Transform, GameObjects, Renderer, Mesh, Material, GC headers, native allocator và những tài nguyên hệ engine. Nếu thêm cả **Rigidbody/Animator mỗi cá**, hiệu năng và memory có thể thay đổi hoàn toàn.

## 9. Tăng số lượng cá theo từng đợt, không làm nhiễu số đo

Tạo spawner riêng, tăng **250 cá mỗi lần**, có tối đa 8.000. Dùng vị trí xác định từ index để mỗi lần reset rồi spawn lại cho cùng population ban đầu.

### FishBatchSpawner.cs

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class FishBatchSpawner : MonoBehaviour
{
    [SerializeField] private Transform fishPrefab;
    [SerializeField] private Transform spawnRoot;
    [SerializeField] private Transform center;
    [SerializeField] private FishSwimBenchmark benchmark;
    [SerializeField, Min(1)] private int fishPerBatch = 250;
    [SerializeField, Min(250)] private int maxFish = 8000;

    private readonly List<Transform> spawned =
        new List<Transform>();

    public int CurrentCount => spawned.Count;

    public void AddBatch()
    {
        if (fishPrefab == null || benchmark == null)
            return;

        int add = Mathf.Min(
            fishPerBatch, maxFish - spawned.Count);

        if (add <= 0)
            return;

        Vector3 origin = center != null
            ? center.position : transform.position;

        for (int j = 0; j < add; j++)
        {
            int index = spawned.Count;
            float angle = index * 2.39996323f;
            float radius = 4f + Mathf.Sqrt(index) * 0.4f;

            Vector3 local = new Vector3(
                Mathf.Cos(angle) * radius,
                Mathf.Sin(index * 0.43f) * 1.5f,
                Mathf.Sin(angle) * radius);

            Transform instance = Instantiate(
                fishPrefab, origin + local,
                Quaternion.identity, spawnRoot);

            spawned.Add(instance);
        }

        // Một lần Bind ở ranh giới wave, không Bind mỗi frame.
        benchmark.BindFish(spawned.ToArray());
    }

    public void ResetPopulation()
    {
        if (benchmark != null)
            benchmark.BindFish(Array.Empty<Transform>());

        foreach (Transform item in spawned)
        {
            if (item != null)
                Destroy(item.gameObject);
        }

        spawned.Clear();
    }

    private void OnDestroy()
    {
        ResetPopulation();
    }
}
~~~

### Dùng spawner đúng cách

1. Tạo một prefab `FishSimple` gồm MeshRenderer/MeshFilter, không thêm hệ AI tự Update vào từng cá trong bài thử ban đầu.
2. Gắn `FishBatchSpawner` ở scene test; gán prefab, benchmark, center, spawnRoot.
3. Tạo UI debug có nút `AddBatch` và `ResetPopulation`; đừng gọi AddBatch trong mỗi `Update`.
4. Nhấn AddBatch tới 250 → 500 → 750 → 1.000 …; **chỉ chụp bài đo chính** tại các mốc đã định.
5. Sau mỗi đợt, để vài chục/trăm frame warm-up, rồi mới lấy dữ liệu steady-state.
6. Khi reset để chuyển A↔B, đợi cuối frame nếu cần xác nhận objects đã Destroy; không chụp profiler giữa `Destroy` và quá trình dọn engine.
7. Nếu chạy nhiều lần trong cùng process, kiểm tra số cá, NativeArray allocation và object count quay về baseline sau ResetPopulation.

**Lưu ý về demo:** mỗi lần AddBatch gọi `ToArray()` và `BindFish`, tạo managed array và cấp phát lại NativeArrays cho dân số mới. Đó là **chi phí thay đổi quy mô** có chủ đích, cần đo riêng với spawn time. Nó không xảy ra mỗi frame khi N ổn định. Trong hệ production, có thể dùng capacity lớn hơn count, recycle buffers và quản lý fish IDs mà không reallocate mỗi wave.

## 10. Cách đọc marker trên CPU Timeline và Hierarchy

Các marker đã được tạo trong component:

| Marker | CPU đang được đo | Không nên kết luận |
| --- | --- | --- |
| `Fish.Step` | Đường cập nhật CPU của cả hệ | Không đo toàn bộ GPU vẽ cá |
| `Fish.Gather` | Đọc Transform vào managed positions | Chưa gồm chi phí copy native |
| `Fish.MainCompute` | Vòng lặp C# tính toán của A | Không chứa Gather và Apply |
| `Fish.CopyIn` | Copy input managed → NativeArray | Không tính trọn execution của job |
| `Fish.Schedule` | Lên lịch job | Không phải toàn bộ job CPU time |
| `Fish.CompleteWait` | Main thread chờ/hoàn tất dependency | Không bằng tổng CPU của worker |
| `Fish.CopyOut` | Copy kết quả native → managed | Không chứa Transform updates |
| `Fish.Apply` | Ghi positions và velocities | Không đo GPU animation/render sau đó |

### Đừng cộng trùng Total

`Fish.Step` chứa các marker con. Trong Hierarchy, **Total Time** của `Fish.Step` đã bao gồm thời gian con. Không cộng `Fish.Step Total` với `Fish.CopyIn Total` rồi kết luận frame tốn thêm gấp đôi.

**Cần ghi cả Calls.** Với hệ cập nhật một lần mỗi frame, các marker chính thường có Calls tương ứng một lần mỗi frame; nếu marker xuất hiện hai lần do hai benchmark components cùng tồn tại, dữ liệu đo đã bị nhiễu.

### Worker CPU khác main-thread wait

Khi job chạy trên worker, hãy mở **CPU Usage → Timeline** và xem worker threads/job samples theo Unity version. Một job có thể tốn 1 ms ở worker nhưng main thread chờ 0,2 ms nếu schedule đủ sớm; ngược lại có thể chờ gần như toàn bộ 1 ms khi Complete quá sớm.

**Không cộng các worker times nối tiếp như thể chúng chạy trên main thread.** Để đánh giá frame budget, quan sát **critical path, nơi chờ và frame time tổng**.

## 11. Điểm hòa vốn thay đổi khi tăng K

K trong `FishSwimMath.Step` xác định số phép tính toán cho mỗi cá, nhưng số bytes CopyIn/CopyOut không đổi theo K. Thử ba chế độ:

| K | Đặc điểm dự kiến | Câu hỏi cần trả lời |
| ---: | --- | --- |
| **1** | Tính toán nhẹ | Job overhead có lấn át Compute C# ở hầu hết N? |
| **8** | Vừa phải | Điểm hòa vốn bắt đầu ở mốc N nào? |
| **32** | Nặng hơn | Parallel/Burst có bù được copy và sync từ N nhỏ hơn? |

**Không có kết luận định sẵn.** Burst có thể tối ưu hàm math rất mạnh, nhưng memory bandwidth, worker availability, CPU thermal và build backend đều thay đổi kết quả.

### Một bảng minh họa chỉ để luyện đọc

| N | K | C# Fish.Step (ms) | Job Fish.Step (ms) | Chênh lệch |
| ---: | ---: | ---: | ---: | --- |
| 250 | 1 | 0,10 | 0,29 | Job chậm hơn 0,19 |
| 1.000 | 1 | 0,33 | 0,48 | Job chậm hơn 0,15 |
| 2.000 | 8 | 0,95 | 0,88 | Job nhanh hơn 0,07 |
| 4.000 | 8 | 1,95 | 1,44 | Job nhanh hơn 0,51 |
| 8.000 | 32 | 7,80 | 3,30 | Job nhanh hơn 4,50 |

**Các số đều là dữ liệu giả định, không đo từ Unity.** Chúng còn phụ thuộc cách tính `Fish.Step`, số renderers, FPS cap, thiết bị và phương pháp thu mẫu. **Không được suy rằng 2.000 cá là điểm hòa vốn của mọi dự án**.

### Định nghĩa điểm hòa vốn thực tế

Một điểm hòa vốn đáng tin là **mốc N mà chênh lệch Job tốt hơn C# có ý nghĩa, lặp lại qua nhiều lần đo, trong khi kết quả gameplay vẫn đúng**. Nếu chênh lệch 0,03 ms nhưng độ dao động giữa các lượt 0,1 ms, chưa thể kết luận B thắng.

Nên so **median/p50, p95 và khoảng dao động** thay vì chỉ chọn một frame đẹp nhất của Job mode.

## 12. Batch size, Complete quá sớm và overlap

`IJobParallelFor.Schedule(count, innerloopBatchCount)` chia các index thành các batch để worker xử lý. Khi N không lớn, batch quá nhỏ có thể tăng overhead; khi N rất lớn, batch quá lớn có thể khiến một số worker rảnh.

| Thay đổi | Kỳ vọng có thể xảy ra | Phép đo |
| --- | --- | --- |
| Batch 16 → 64 | Bớt số task fragments | Schedule, worker utilization, Complete |
| Batch 64 → 128 | Có thể giảm overhead | Nếu ít worker hoạt động, tail latency có thể tăng |
| Tăng N giữ batch | Nhiều việc và khả năng parallel hơn | Total Step, Calls, worker timeline |
| Tăng K giữ N | Compute lớn hơn với cùng bytes copy | Điểm hòa vốn có thể dịch sang N thấp hơn |

**Một batch size tối ưu phụ thuộc device/CPU và thuật toán**; không mặc định 64 là lựa chọn tốt nhất chỉ vì sample code dùng 64.

### Mẫu hiện tại cố ý Complete ngay

~~~text
Main thread: Gather → CopyIn → Schedule → Complete [CHỜ] → CopyOut → Apply
Worker:                              [Compute fish]
~~~

Đây là đường **synchronous bridge** dễ đo. Một kiến trúc tốt hơn có thể:

~~~text
Main thread: Gather → CopyIn → Schedule → Công việc độc lập → Complete → Apply
Worker:                              [       Compute fish       ]
~~~

Khi schedule sớm rồi làm UI/AI khác chưa cần output, có thể che giấu một phần worker compute. Tuy nhiên, **không đặt những công việc viết vào cùng NativeArray** xen giữa Schedule và Complete. Muốn đọc/ghi job output phải đáp ứng đúng `JobHandle` dependencies và safety.

### Kết quả chậm một frame

Nếu game chấp nhận dùng kết quả frame N ở frame N+1, có thể double-buffer input/output và chờ gần cuối frame sau. Đổi lại phải giải quyết:

- Cá bị Destroy/spawn trong lúc job đang chạy.
- Index được tái sử dụng cho cá khác.
- Target position đã đổi so với lúc schedule.
- Vị trí của cá/Collider không khớp giữa render và logic.
- NativeArrays không được resize/Dispose khi còn job pending.

**Không pipeline qua frame chỉ để giảm thời gian chờ nhưng làm cá teleport hoặc va chạm sai.** Bài mẫu giữ Complete trong cùng frame để so công bằng.

## 13. ECS/DOTS: khi không còn phải copy Transform mỗi frame

Nếu toàn bộ fish simulation state nằm trong ECS components/chunks, Jobs/System có thể đọc/ghi theo các chunk mà không cần dựng một bản sao positions từ hàng nghìn MonoBehaviours mỗi frame.

~~~mermaid
flowchart LR
    A[Entities: FishPosition + FishVelocity + FishSettings] --> B[ECS System / IJobEntity hoặc IJobChunk]
    B --> C[Burst và chunks]
    C --> D[FishPosition mới trong chunks]
    D --> E[Entities Graphics hoặc adapter hiển thị]
~~~

**Sự khác biệt cốt lõi** không phải chữ ECS, mà là **ai sở hữu dữ liệu lâu dài**:

- **GameObject + Job bridge:** state gốc vẫn ở Transforms, có Gather/CopyIn/CopyOut/Apply mỗi frame.
- **Native simulation state:** positions/velocities ở NativeArrays xuyên nhiều frames, giảm copies; cần đồng bộ views đúng mức.
- **ECS:** component data đã tổ chức theo archetype/chunks để systems/jobs xử lý; việc chuyển dữ liệu sang presentation chỉ xảy ra tại ranh giới cần thiết.

### Chi phí ECS vẫn có thật

- **Structural changes** khi tăng thêm 250 entities mỗi wave: tạo entity, thêm/bỏ components, thay archetype, chuyển chunks.
- **EntityCommandBuffer (ECB):** có thể trì hoãn structural changes rồi playback, nhưng không làm chúng miễn phí.
- **Systems scheduling và synchronization points:** vẫn có dependency overhead và wait.
- **Managed/Hybrid components:** nếu mỗi entity vẫn buộc cập nhật MonoBehaviour/Animator, bridge cost có thể quay lại.
- **Rendering:** 8.000 thực thể được GPU vẽ vẫn tốn draw/vertex/fragment/bandwidth, không biến mất vì có ECS.
- **Memory chunks:** capacity, fragmentation và overhead của archetypes cần đo.

API `IJobEntity`, `IJobChunk`, system scheduling, baking và Entities Graphics thay đổi theo **Entities package/Unity version**. Bài không đưa một đoạn ECS code cố định để tránh khiến người học nhầm rằng mọi version có cùng syntax. Khi triển khai nhánh C, dùng tài liệu/package đang được cài trong dự án và đo cùng chức năng, không chỉ so số entities.

### Hai phép thử ECS cần tách

1. **Steady-state:** 250–8.000 cá đã tồn tại, chạy simulation nhiều frames, không thêm/bớt entities trong lúc lấy mẫu.
2. **Burst spawn wave:** tạo thêm 250 entities, ECB playback, initialization/baking/graphics setup; đo spike riêng.

Nếu trộn cả hai, không biết ECS chậm do job math hay do structural change khi spawn.

## 14. Vấn đề khó nhất: so sánh công bằng giữa A/B/C

Một phép thử A/B là hợp lệ khi **cùng dữ liệu đầu vào, cùng số lượng công việc và kết quả tương đương**. Với ECS, cần thêm chính sách về hiển thị/rendering, vì `Transform` của GameObject và Entity local transform không cùng chi phí hoặc lifecycle.

| Khía cạnh | A: C# | B: Job bridge | C: ECS |
| --- | --- | --- | --- |
| Công thức bơi | Giống hệt | Giống hệt | Phải giữ tương đương |
| N và K | Giống | Giống | Giống |
| Vị trí/seed | Giống | Giống | Giống |
| Buffer/state | Managed + Transform | Managed + Native + Transform | ECS chunks/native |
| Rendering | Fish prefab Renderer | Fish prefab Renderer | Entities Graphics hoặc presentation tương đương |
| Spawn measurement | GameObject Instantiate | GameObject Instantiate | Entity creation/ECB |
| Các chỉ số | Step/frame/GC | Step/stages/worker/GC | Systems/chunks/jobs/structural |
| Mức phức tạp triển khai | Thấp hơn | Vừa | Cao hơn nếu dự án vốn MonoBehaviour |

**Không so “A có 8.000 MeshRenderer” với “C không vẽ gì” rồi kết luận ECS nhanh hơn.** Muốn đánh giá compute riêng, **tắt renderer cho cả ba**; muốn đánh giá end-to-end, **bật rendering tương đương** và đo GPU riêng.

### Tách hai mục tiêu kiểm thử

- **Compute-only:** so chi phí toán, data movement và scheduling trên cùng fish state, renderer bị loại khỏi biến so sánh.
- **Full gameplay:** bật render, UI, physics/interaction nếu game thật yêu cầu; đo frame tổng và kiểm tra chất lượng.

Cả hai cần có trong báo cáo nếu dự án dự kiến đổi kiến trúc sang ECS.

## 15. Profiling Tools và các mẫu dễ đọc sai

| Công cụ | Sử dụng | Bẫy |
| --- | --- | --- |
| **CPU Profiler – Timeline** | Main thread, worker threads, Job scheduling/Complete | Worker duration không cộng tuần tự vào main |
| **CPU Profiler – Hierarchy** | Sample Total/Self/Calls/GC | Không cộng Total của cha + con |
| **ProfilerMarker** | `Fish.Gather`, `Fish.CopyIn`, `Fish.Schedule`, v.v. | Marker chỉ đo scope nó bao quanh |
| **Jobs-related profiler samples** | `IJobParallelFor`/dependencies/worker idle | Sample names khác theo version |
| **Entities Profiler/System views** | ECS systems, entity/chunk counts, structural changes | Package tool có thể khác giữa versions |
| **Memory Profiler** | NativeArrays, managed mirror buffers, entity chunks | Reserved memory không tự là leak |
| **GPU Profiler/Frame Debugger** | Draw/fragment/vertex cost của 8.000 cá | FPS tổng có thể GPU-bound |
| **Device tools** | CPU utilization, thermal, memory pressure | Editor không thay thế thiết bị |

### Tránh Deep Profiling khi đo số cuối

Deep Profiling rất hữu ích tìm chi tiết call stack, nhưng overhead của nó có thể làm mẫu nhanh/thường chậm theo cách khác. Trong benchmark cuối:

1. Dùng custom markers có mục tiêu rõ.
2. Chạy Player build đúng backend/CPU.
3. Warm-up trước khi capture.
4. Thu đủ frames và lặp lại nhiều lần.
5. Ghi **median, p95, max và Calls**.
6. So thêm bản build có mức instrumentation thấp hơn nếu nghi profiler ảnh hưởng chi phí.

Một lần benchmark khi CPU đang nóng/throttling trên điện thoại không đại diện mọi ca; cần ghi nhiệt độ/thời lượng chạy hoặc thực hiện các lượt đảo thứ tự A-B-B-A để giảm thiên lệch.

## 16. Các lỗi thường gặp khi tăng đàn cá

| Triệu chứng | Khả năng cao | Hướng kiểm tra |
| --- | --- | --- |
| B chậm hơn A ở 250 cá | Copy/schedule lớn hơn compute | So `Fish.MainCompute` với `CopyIn+Schedule+Complete+CopyOut` |
| `Fish.Schedule` thấp mà frame cao | Job còn chạy hoặc Complete đang chờ | Worker Timeline, `Fish.CompleteWait` |
| 8.000 cá FPS thấp cả A/B | GPU/renderers hoặc Apply Transform chiếm chính | GPU Profiler, `Fish.Apply` |
| `Fish.Gather` tăng mạnh theo N | Đọc nhiều Transforms rải rác | Data ownership, Native/ECS state |
| Native memory tăng sau mỗi wave | Buffers reallocated nhưng quên Dispose ở code khác | ReleaseBuffers, Memory Profiler |
| Managed GC tăng ở thời điểm AddBatch | `ToArray`, Instantiate và setup | Tách spawn measurement khỏi steady-state |
| Cá bị nhảy sau đổi mode | Không reset positions/velocities | Reset seed và warm-up riêng |
| Cá rơi về gốc khi có null Transform | Benchmark dùng vector zero fallback | Loại fish đã Destroy khỏi population |
| Job access lỗi safety | NativeArray còn bị job chiếm hoặc dispose sớm | Hoàn tất JobHandle, đúng quyền read/write |
| Burst và C# ra kết quả khác nhỏ | Floating-point math/optimization | Tolerance, kiểm tra input |
| Job nhanh trên PC nhưng không trên mobile | CPU cores, thermal, Burst backend khác | Player build thiết bị đích |
| Jobs hoạt động nhưng cá đứng yên | Không CopyOut hoặc không Apply Transform | Quan sát marker và state write |
| ECS wave spawn gây spike | Structural change/ECB playback | Đo riêng batch instantiate/entities |
| Benchmark kết quả rất đẹp nhưng gameplay sai | Đã bỏ render/physics/animation hoặc giảm K | Kiểm thử end-to-end, giữ hợp đồng |
| Thêm renderer khiến job “không hiệu quả” | GPU-bound nên giảm CPU không tăng FPS | So CPU/GPU frame metrics |

**Trình tự debug:** tính đúng → số cá đầu vào → workload K → từng marker → worker overlap → memory/lifetime → CPU/GPU frame → hành vi đàn cá.

## 17. Bài thực hành: xác định mốc Job/Burst hòa vốn

**Bối cảnh:** game Unity có một cảnh đại dương, camera cố định và các cá nhỏ bơi theo mồi. Cần quyết định liệu nên duy trì MonoBehaviour/C#, chuyển sang Jobs + Burst, hay lên kế hoạch chuyển simulation state sang ECS. Không được kết luận chỉ từ FPS tổng.

### Dữ kiện

| Hạng mục | Điều kiện |
| --- | --- |
| Số cá | 250 → 500 → 1.000 → 2.000 → 4.000 → 8.000 |
| Mỗi wave | 250 cá |
| Work iterations | K = 1, 8, 32 |
| Job batch | 32, 64, 128 |
| Hai đường bắt buộc | Main C# và Job + Burst |
| Đường ECS | Tùy chọn khi dự án có Entities package |
| Camera/target | Cùng vị trí và scripted motion/seed |
| Đo steady-state | 300–600 frames mỗi ca sau warm-up |
| Đo spawn riêng | Tổng thời gian mỗi AddBatch, allocations/GC |
| Thiết bị | Development Player desktop và mobile nếu có |
| Ràng buộc | Cùng kết quả số học trong tolerance, không memory leak |

### Phần A — Chuẩn bị

1. Cài/cấu hình đúng các package Unity **Burst, Collections, Mathematics** và Job System theo phiên bản dự án.
2. Tạo prefab FishSimple (không có logic Update riêng), scene benchmark và FishSwimBenchmark.
3. Tạo FishBatchSpawner; đặt `fishPerBatch = 250` và `maxFish = 8000`.
4. Chọn mồi/target cố định để dễ tái lập; nếu target chuyển động, dùng cùng dãy vị trí ghi sẵn khi A/B.
5. Kiểm tra script có thể Spawn và ResetPopulation mà NativeArrays được Dispose.
6. Build **Development Player**, bật kết nối Profiler và xác nhận Jobs/Burst được biên dịch đúng.

### Phần B — Đo theo số lượng cá

7. Spawn 250 cá, warm-up, chạy A với K = 8, ghi CPU `Fish.Step`, `Fish.Gather`, `Fish.MainCompute`, `Fish.Apply`.
8. Reset, spawn lại đúng 250 cá cùng seed, chạy B với K = 8, ghi `CopyIn/Schedule/CompleteWait/CopyOut`.
9. Lặp cùng cách ở N = 500, 1.000, 2.000, 4.000, 8.000. **Không dùng số cá khi wave chưa hoàn tất** để làm mẫu steady-state.
10. Ở N = 1.000 và N = 4.000, giữ N rồi thử K = 1, 8, 32. Xác định việc tăng compute chuyển điểm hòa vốn như thế nào.
11. Ở N = 4.000, K = 8, thử batch 32/64/128 và ghi Worker Timeline.
12. Chụp Memory Profiler sau nhiều lần ResetPopulation → SpawnPopulation. NativeArrays/managed mirrors không được tăng vô hạn sau khi quay về baseline.
13. Tắt Fish Renderer trên cả A/B để kiểm tra compute-only; bật lại trên cả hai để xem GPU/Apply có giới hạn FPS tổng không.
14. Nếu thử ECS, tạo cùng số fish entities, cùng công thức bơi, tách structural spawn và steady-state, so systems/jobs/chunks với bridge.

### Phần C — Mẫu bảng báo cáo

| N | K | Mode | Gather p95 | CopyIn+Out p95 | Schedule+Wait p95 | Step p95 | Frame p95 | Sai số |
| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 250 | 8 | C# | … | — | — | … | … | Mốc |
| 250 | 8 | Job | … | … | … | … | … | … |
| 1.000 | 8 | C# | … | — | — | … | … | Mốc |
| 1.000 | 8 | Job | … | … | … | … | … | … |
| 2.000 | 8 | C# | … | — | — | … | … | Mốc |
| 2.000 | 8 | Job | … | … | … | … | … | … |
| 4.000 | 8 | C# | … | — | — | … | … | Mốc |
| 4.000 | 8 | Job | … | … | … | … | … | … |
| 8.000 | 8 | C# | … | — | — | … | … | Mốc |
| 8.000 | 8 | Job | … | … | … | … | … | … |

Các ô “…” là **dữ liệu người học phải đo**, không phải số benchmark sẵn. Khi cộng các marker theo stage, cần nhớ chúng có thể lồng nhau và những frame riêng có độ lệch; **không cộng các percentile của từng marker rồi coi đó là percentile của tổng**. Lấy percentile từ tập mẫu `Fish.Step` riêng.

### Tự đối chiếu nghiệm thu

- Ở mỗi N, A/B dùng cùng prefab, cùng seed, target, delta-time policy và thuật toán.
- Đã đo ít nhất sáu mốc N, mỗi lần không lẫn burst Instantiate vào steady-state.
- Có số liệu **CopyIn, Schedule, CompleteWait, CopyOut**, không chỉ CPU của `Execute`.
- Có ghi Worker Timeline và xác nhận job có chạy song song thực sự.
- Có thử ít nhất hai K và hai batch sizes để thấy điểm hòa vốn không cố định.
- Kết quả vị trí/vận tốc trong tolerance và đường di chuyển vẫn hợp lệ.
- NativeArray `Allocator.Persistent` được Dispose khi Reset/Disable, không memory leak.
- Có phân biệt compute-only với full-render scene để tránh kết luận sai khi GPU-bound.
- Nếu có ECS, báo cáo riêng chi phí entity spawn/structural change và steady-state.
- Kết luận có dạng **“Job có lợi ở N/K nào, với device/build nào, sau khi tính cả cầu nối dữ liệu”**.

## 18. Câu hỏi ôn tập

1. Vì sao Job + Burst tính mỗi con cá nhanh hơn không đồng nghĩa toàn frame nhanh hơn?
2. Những giai đoạn nào tạo chi phí trên đường Transform → NativeArray → Job → Transform?
3. Với mỗi cá có hai `float3` input và hai `float3` output, khoảng bao nhiêu bytes đi qua bridge mỗi frame?
4. Tại sao có thể cần hai bản managed/native của cùng dữ liệu khi dùng GameObject + Jobs?
5. `JobHandle.Complete()` đo chờ ở main thread khác thời gian Execute trên worker thế nào?
6. Vì sao gọi Complete ngay sau Schedule có thể làm mất cơ hội overlap?
7. Batch size nhỏ hơn có luôn tốt hơn khi tăng N? Vì sao?
8. Vì sao khi tăng K mà dữ liệu copy gần như không đổi, điểm hòa vốn có thể dịch chuyển?
9. Tại sao phải reset vị trí và vận tốc giữa A/B thay vì gạt toggle giữa trận?
10. Vì sao không tính một frame Instantiate 250 cá vào phép đo steady-state?
11. `Allocator.Persistent` cần được giải phóng trong tình huống nào?
12. Khi job chưa Complete, có được resize NativeArrays hoặc đọc output tùy ý không?
13. Tại sao kết quả float của Burst và C# nên so theo tolerance?
14. Dữ liệu thuộc ECS chunks thay đổi chỗ nào trong mô hình copy/schedule?
15. Vì sao ECS vẫn có thể tốn CPU khi thêm 250 entities theo wave?
16. Thế nào là hai phép thử **compute-only** và **full gameplay**, và vì sao phải tách?
17. Vì sao giảm CPU `Fish.Step` có thể không tăng FPS ở cảnh có 8.000 renderers?
18. Đọc p95 của từng marker rồi cộng lại có cho p95 của `Fish.Step` không?
19. Những điều kiện nào cần giữ nguyên để kết luận có điểm hòa vốn thật?
20. Khi nào nên giữ C# đơn giản thay vì chuyển sang Jobs/ECS?

**Kết luận:** Tăng số lượng cá theo từng đợt là cách trực quan để xác định **điểm hòa vốn của Jobs**, nhưng kết quả chỉ có ý nghĩa khi đo **toàn bộ đường đi của dữ liệu**. Với nguồn dữ liệu vẫn là Transform, lợi ích Burst/worker threads có thể bị `Gather`, `CopyIn`, `Schedule`, `Complete`, `CopyOut` và `Apply` lấn át, đặc biệt ở N nhỏ và K nhẹ. Khi mô phỏng được tổ chức lâu dài bằng native state hoặc ECS chunks, chi phí cầu nối có thể giảm, đổi lại là yêu cầu quản lý dependencies, ownership và structural changes. Hãy chốt quyết định bằng **benchmark có kiểm soát trên Player build thiết bị đích**, đồng thời xác minh tính đúng và chất lượng hình ảnh/gameplay.

