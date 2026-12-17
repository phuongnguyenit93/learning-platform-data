# Tạo cảnh đàn cá với cùng dữ liệu ban đầu để so sánh các cách cập nhật vị trí

> **Chương:** Đo hiệu năng Jobs và ECS  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một cảnh có 5.000 con cá bơi theo các quỹ đạo đơn giản. Bạn có thể cập nhật mỗi con trong `MonoBehaviour.Update()`, dùng một manager lặp qua tất cả Transform, tính vị trí bằng **C# Job System + Burst**, hoặc chuyển dữ liệu cá sang **Entities/ECS**. Cách nào nhanh hơn trên điện thoại mục tiêu?

Câu trả lời không thể lấy từ một cảnh mà mỗi cách dùng số cá, tốc độ bơi, mesh và camera khác nhau. Ta phải cố định **cùng tập dữ liệu ban đầu, cùng công thức, cùng khoảng thời gian mô phỏng**; sau đó tách **chi phí tính vị trí** khỏi **chi phí cập nhật đối tượng và render**. Nếu Jobs tính song song rất nhanh nhưng main thread vẫn phải gán 5.000 Transform, tổng frame có thể không cải thiện nhiều. ECS cũng không tự nhanh hơn trong mọi trường hợp nếu số lượng entity ít hoặc rendering mới là nút cổ chai.

Bài này tạo một bài kiểm thử có thể tái lập: **seed = 20261215**, số cá là tham số, mỗi cá có vị trí gốc, tốc độ, biên độ, tần số và pha lấy từ **cùng một hàm khởi tạo**. Chuyển động được tính trực tiếp theo thời gian, không dùng lực Rigidbody và không mô phỏng tránh va chạm giữa các cá. Nhờ vậy, ta đo đúng vấn đề **cập nhật vị trí của nhiều đối tượng**, không lẫn với một thuật toán boids phức tạp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chi phí của **nhiều MonoBehaviour.Update**, một vòng lặp manager, C# Jobs/Burst và một ECS System.
2. Tạo **dữ liệu đầu vào xác định** bằng seed/index, không phụ thuộc `UnityEngine.Random` hoặc thứ tự khởi tạo GameObject.
3. Dùng **cùng công thức vị trí theo thời gian** cho tất cả cách triển khai và so sánh sai số có dung sai.
4. Viết `IJobParallelFor` để xử lý `NativeArray` trên các worker threads; biết vì sao phải gọi `JobHandle.Complete()` trước khi đọc kết quả.
5. Quản lý `Allocator.Persistent` và `Dispose()` đúng vòng đời, không cấp phát NativeArray mỗi frame.
6. Hiểu giới hạn: job tính xong chưa có nghĩa **Transform của GameObject** được cập nhật trên worker thread.
7. Xây ECS Entities 1.x bằng **Baker**, `IComponentData`, `ISystem` và `IJobEntity.ScheduleParallel`, dùng `LocalTransform` thay cho `Transform`.
8. Phân biệt chi phí **spawn/baking/loading**, **update vị trí**, **render**, **GC** và **total frame time**.
9. Thu profile bằng **Development Build trên thiết bị đích**, xem CPU Main Thread, worker threads, Job scheduling/waiting và các mốc p50/p95.
10. Rút kết luận theo dữ liệu và tính đúng, không tuyên bố Jobs hoặc ECS luôn thắng vì một biểu đồ đơn lẻ.

## 2. Phạm vi và giả định của bài thực hành

### 2.1. Bốn phương án cần so sánh

| Mã | Phương án | Dữ liệu | Nơi tính vị trí | Nơi áp dụng vị trí |
| --- | --- | --- | --- | --- |
| **A** | Mỗi cá một `MonoBehaviour.Update` | Một `FishInitialState` trong từng component | Main thread qua nhiều callback | Mỗi `Transform.localPosition`. |
| **B** | Một manager và vòng `for` | Mảng managed của các trạng thái cá | Main thread, một callback | Vòng lặp Transform trên main thread. |
| **C** | `IJobParallelFor` + Burst | `NativeArray<FishInitialState>` | Worker threads khi có khả năng song song | **Main thread** ghi kết quả trở lại GameObject Transform. |
| **D** | Entities 1.x + `IJobEntity` | `IComponentData` trên entity | Job worker threads/Burst | Ghi `LocalTransform` trực tiếp qua ECS job. |

A–C dùng **cùng prefab GameObject** và cùng lượng Renderer trong bài thử có hình. D dùng prefab được **bake thành Entity**; khi bật Entities Graphics, pipeline render có thể khác GameObject, vì thế kết quả **total frame** của D không hoàn toàn cô lập riêng update vị trí.

### 2.2. Hai phép đo tách biệt

**Thử nghiệm 1 — Update-only:** dùng prefab cực nhẹ **không có MeshRenderer**, hoặc một cấu hình cố ý không render cá. Đo chi phí cập nhật vị trí/Transform/LocalTransform với cùng N, seed, biểu thức toán. Điều này giảm nhiễu GPU nhưng vẫn còn chênh lệch hạ tầng giữa GameObject và Entity.

**Thử nghiệm 2 — End-to-end:** dùng cùng mesh đơn giản, material, camera và bố cục (ECS cần Entities Graphics tương ứng). Đo **total frame, CPU/GPU, render thread, memory**. Đây là phép đo người chơi cảm nhận, nhưng không được dùng riêng nó để nói tính toán của ECS nhanh hay chậm.

Bắt đầu với **100 / 1.000 / 5.000 cá**. Nếu thiết bị còn dư ngân sách, thử thêm 10.000–20.000 để quan sát ngưỡng mà overhead scheduling không còn áp đảo lợi ích song song. Không mặc định giá trị nào là giới hạn bắt buộc cho Unity mobile.

### 2.3. Công thức chuyển động chung

Mỗi cá có dữ liệu:

```text
Origin    : float3 - vị trí gốc lúc t = 0
Speed     : float  - tốc độ tiến về +X
Amplitude : float  - biên độ dao động Y
Frequency : float  - tần số góc cho Y
Phase     : float  - pha ban đầu
```

Với \(t\) tính bằng **giây kể từ lúc bắt đầu lượt thử**:

\[
x(t)=\operatorname{wrap}(x_0+v\,t;\,-20,20)
\]

\[
y(t)=y_0+A\sin(\phi+\omega t),\qquad z(t)=z_0
\]

`wrap` đưa tọa độ X về nửa khoảng \([-20,20)\); mỗi con tự bơi qua biên và xuất hiện lại phía đối diện. Không có physics/collision/neighbor search. **Đây là cảnh cá chuyển động mô phỏng để benchmark**, chưa phải thuật toán đàn cá tự tổ chức (boids/flocking).

Vì lấy vị trí trực tiếp từ \(t\), kết quả **không tích lũy sai số do cộng velocity × deltaTime mỗi frame**, và hai phiên chạy có FPS khác nhau vẫn có thể kiểm tra cùng một mẫu thời gian, chẳng hạn `t = 5f`.

## 3. Chuẩn bị Unity và các package

### 3.1. Môi trường gợi ý

- Dùng phiên bản Unity có **C# Job System**, **Burst** và package **Collections/Mathematics** tương thích.
- Với phương án D, dùng bộ **Entities 1.x** phù hợp Editor và **Entities Graphics** nếu muốn render cá bằng ECS.
- Script A–C dùng `UnityEngine`, `Unity.Jobs`, `Unity.Collections`, `Unity.Burst`, `Unity.Mathematics`.
- Script D dùng thêm `Unity.Entities`, `Unity.Transforms` và workflow **SubScene/baking**.
- Nếu tách assembly bằng `.asmdef`, gán references đến các package/assembly cần dùng; không đưa `UnityEditor` vào assembly runtime.

**Lưu ý phiên bản:** API `Baker`, `ISystem`, `IJobEntity` và `LocalTransform` của **Entities 1.x** khác khá nhiều các ví dụ `SystemBase`/`Entities.ForEach` của phiên bản cũ. Đừng trộn mã Entities 0.x với Entities 1.x mà không chuyển API. Mục 8 minh họa kiến trúc Entities 1.x; đối chiếu các package đang cài trước khi biên dịch.

### 3.2. Tạo prefab cá tối giản

Cho A–C, tạo prefab `FishGO`:

1. GameObject có mesh cá đơn giản hoặc **Cube** nhỏ, cùng material không đổi giữa các lượt.
2. Không có Rigidbody, Collider, Animator, AudioSource hoặc script chuyển động trên prefab.
3. Không bật realtime shadow nếu mục tiêu là cô lập chi phí cập nhật vị trí.
4. Scale cố định, ví dụ `(0.12, 0.06, 0.06)`.
5. Tạo root `FishSchoolRoot` ở `(0,0,0)`, Rotation identity, Scale `(1,1,1)`.

Cho D, tạo bản prefab tương đương về mesh/material, thêm component authoring để bake thành entity. Khi cần thử **update-only**, tạo biến thể prefab không có renderer ở **cả hai hệ**; đừng để một bên render 5.000 mesh còn bên kia không render gì.

### 3.3. Các scene và cách chạy

```text
Assets/
├── Scripts/
│   ├── FishSchoolMath.cs
│   ├── FishMonoUpdate.cs
│   ├── FishSchoolBenchmark.cs
│   ├── FishEcsAuthoring.cs
│   └── FishEcsSystems.cs
└── Scenes/
    ├── Fish_ClassicJobs.unity
    └── Fish_ECS.unity
```

Đây là **bố cục đề xuất**, không phải tên file tự sinh khi cài package. Trong `Fish_ClassicJobs`, chọn một mode A/B/C trong Inspector rồi **reload scene** giữa các lượt. Trong `Fish_ECS`, dùng SubScene/authoring cho spawner và entity prefab. Chỉ chạy **một mode tại một thời điểm**, tránh cộng dồn cá của hai hệ.

## 4. Dữ liệu ban đầu dùng chung: FishSchoolMath.cs

### 4.1. Không dùng UnityEngine.Random mỗi lần khởi chạy

Nếu A dùng `Random.Range` trong `Awake` của hàng nghìn GameObject còn D dùng một generator khác trong Baker, các cá **không có cùng origin/speed/phase**. Bạn sẽ đo các workload có thể khác nhau và không thể so ảnh tại cùng thời điểm.

Mã sau tạo dữ liệu từ **index + seed** bằng phép băm số nguyên, không dùng trạng thái random toàn cục. Mọi phương án đều gọi **chính hàm này** cho cá có index \(i\).

```csharp
using Unity.Mathematics;

public struct FishInitialState
{
    public float3 Origin;
    public float Speed;
    public float Amplitude;
    public float Frequency;
    public float Phase;
}

public static class FishSchoolMath
{
    public const float HalfWidth = 20f;
    public const float Width = 2f * HalfWidth;

    // Lấy phần 24 bit thấp làm số trong [0, 1).
    private static float Unit01(uint value)
    {
        return (value & 0x00FFFFFFu) / 16777216f;
    }

    public static FishInitialState Create(int index, int seed)
    {
        uint id = unchecked((uint)index);
        uint s = unchecked((uint)seed);

        // Cùng index + seed cho cùng các số giả ngẫu nhiên.
        uint a = math.hash(new uint2(id, s));
        uint b = math.hash(new uint2(a, 0x9E3779B9u));
        uint c = math.hash(new uint2(b, 0x85EBCA6Bu));
        uint d = math.hash(new uint2(c, 0xC2B2AE35u));
        uint e = math.hash(new uint2(d, 0x27D4EB2Fu));

        return new FishInitialState
        {
            Origin = new float3(
                -15f + 30f * Unit01(a),
                -4f + 8f * Unit01(b),
                -0.5f + Unit01(c)
            ),
            Speed = 0.7f + 1.3f * Unit01(d),
            Amplitude = 0.12f + 0.25f * Unit01(e),
            Frequency = 0.6f + 1.6f * Unit01(b),
            Phase = 6.2831853f * Unit01(c)
        };
    }

    public static float3 Evaluate(
        FishInitialState fish,
        float seconds)
    {
        // Wrap không để x tăng vô hạn sau nhiều phút.
        float xUnwrapped =
            fish.Origin.x + fish.Speed * seconds;

        float x = math.frac(
            (xUnwrapped + HalfWidth) / Width
        ) * Width - HalfWidth;

        float y = fish.Origin.y +
            fish.Amplitude * math.sin(
                fish.Phase + fish.Frequency * seconds
            );

        return new float3(x, y, fish.Origin.z);
    }
}
```

### 4.2. Những thuộc tính quan trọng

- `FishInitialState` chỉ chứa **các số unmanaged**, có thể đặt trong `NativeArray` và ECS `IComponentData`.
- `Create(17, 20261215)` luôn trả cùng dữ liệu trong cùng phiên bản thuật toán và `Unity.Mathematics`; không phụ thuộc thứ tự tạo GameObject hay số frame.
- `Evaluate(state, 0f)` là vị trí lúc bắt đầu **cả bốn mode**.
- `Evaluate(state, 5f)` là mốc kiểm tra đúng sai ở đúng **t = 5 giây mô phỏng**, không phải frame thứ 300.
- Vì Job/Burst và mã managed có thể tối ưu phép tính số thực khác nhau, đừng bắt buộc **bitwise-identical**. So vị trí với dung sai có ý nghĩa, ví dụ **0,001 world unit** ở các mốc không sát điểm wrap.

**Đảm bảo đúng phép so:** không đổi seed khi tăng N; index 0–999 ở lượt N = 1.000 sẽ có dữ liệu giống 0–999 ở lượt N = 5.000. Khi đổi seed, coi đó là **một kịch bản khác**, không trộn vào bảng A/B.

## 5. Phương án A — mỗi cá một MonoBehaviour.Update

### 5.1. File FishMonoUpdate.cs

```csharp
using UnityEngine;
using Unity.Mathematics;

public sealed class FishMonoUpdate : MonoBehaviour
{
    private FishInitialState initial;
    private double startSeconds;
    private bool ready;

    public void Initialize(
        FishInitialState state,
        double commonStartSeconds)
    {
        initial = state;
        startSeconds = commonStartSeconds;
        ready = true;

        SetPosition(FishSchoolMath.Evaluate(state, 0f));
    }

    private void Update()
    {
        if (!ready)
            return;

        float t = (float)(
            Time.timeAsDouble - startSeconds
        );

        float3 position =
            FishSchoolMath.Evaluate(initial, t);

        SetPosition(position);
    }

    private void SetPosition(float3 p)
    {
        transform.localPosition =
            new Vector3(p.x, p.y, p.z);
    }
}
```

Mỗi con cá nhận cùng `commonStartSeconds` từ spawner. Có **N callback Update**, N đối tượng MonoBehaviour đang active và N lệnh ghi Transform mỗi frame.

Chi phí mà Profiler có thể ghi nhận gồm:

- quản lý/callback MonoBehaviour;
- đọc trạng thái và thực hiện phép toán;
- ghi Transform và propagation tùy hierarchy;
- culling/rendering **nếu prefab có renderer**.

**Đừng đặt `Debug.Log` hoặc `ProfilerMarker` trong từng Update khi benchmark cơ bản**: 5.000 lần log/marker mỗi frame có thể bóp méo thứ bạn định đo. Quan sát nhóm `ScriptRunBehaviourUpdate` và tổng CPU frame trước, chỉ instrument vùng cụ thể khi cần.

## 6. Phương án B/C — manager và C# Job + Burst

Hai phương án này dùng **cùng số GameObject và cùng Transform**, chỉ thay cách tính mảng vị trí:

- B: tính bằng vòng lặp `for` trên main thread;
- C: tính qua `IJobParallelFor` trên NativeArrays, sau đó `Complete()` và ghi Transform trên main thread.

Điểm khác biệt chính của C **không phải** tự động chuyển mọi thao tác UnityEngine sang worker threads. `Transform`, `GameObject` và nhiều API Unity không thể được tùy tiện truy cập từ `IJobParallelFor`. Ta chỉ chuyển **phép tính float** vào job.

### 6.1. File FishSchoolBenchmark.cs

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using Unity.Profiling;
using UnityEngine;

public enum FishBenchmarkMode
{
    PerFishMonoBehaviour,
    ManagedManager,
    JobsBurst
}

[BurstCompile]
public struct FishComputeJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<FishInitialState> Input;
    [WriteOnly] public NativeArray<float3> Output;
    public float Seconds;

    public void Execute(int index)
    {
        Output[index] =
            FishSchoolMath.Evaluate(Input[index], Seconds);
    }
}

public sealed class FishSchoolBenchmark : MonoBehaviour
{
    private static readonly ProfilerMarker ComputeMarker =
        new ProfilerMarker("GAME_UNITY.Fish.Compute");

    private static readonly ProfilerMarker ApplyMarker =
        new ProfilerMarker("GAME_UNITY.Fish.ApplyTransforms");

    [SerializeField] private GameObject fishPrefab;

    [SerializeField] private FishBenchmarkMode mode =
        FishBenchmarkMode.PerFishMonoBehaviour;

    [SerializeField, Range(1, 20000)]
    private int fishCount = 5000;

    [SerializeField] private int seed = 20261215;

    private double commonStartSeconds;

    private Transform[] fishTransforms;
    private FishInitialState[] managedInput;
    private float3[] managedOutput;

    private NativeArray<FishInitialState> jobInput;
    private NativeArray<float3> jobOutput;

    private bool initialized;

    private void Start()
    {
        if (fishPrefab == null)
        {
            Debug.LogError("Chưa gán FishGO prefab.", this);
            enabled = false;
            return;
        }

        // Root Transform phải giữ position/rotation/scale mặc định.
        commonStartSeconds = Time.timeAsDouble;

        if (mode != FishBenchmarkMode.PerFishMonoBehaviour)
        {
            fishTransforms = new Transform[fishCount];

            if (mode == FishBenchmarkMode.ManagedManager)
            {
                managedInput = new FishInitialState[fishCount];
                managedOutput = new float3[fishCount];
            }
            else
            {
                jobInput = new NativeArray<FishInitialState>(
                    fishCount, Allocator.Persistent
                );

                jobOutput = new NativeArray<float3>(
                    fishCount, Allocator.Persistent
                );
            }
        }

        for (int i = 0; i < fishCount; i++)
        {
            FishInitialState initial =
                FishSchoolMath.Create(i, seed);

            float3 p = FishSchoolMath.Evaluate(initial, 0f);

            GameObject fish = Instantiate(fishPrefab, transform);

            fish.transform.localPosition =
                new Vector3(p.x, p.y, p.z);

            if (mode == FishBenchmarkMode.PerFishMonoBehaviour)
            {
                FishMonoUpdate mover =
                    fish.AddComponent<FishMonoUpdate>();

                mover.Initialize(initial, commonStartSeconds);
            }
            else
            {
                fishTransforms[i] = fish.transform;

                if (mode == FishBenchmarkMode.ManagedManager)
                    managedInput[i] = initial;
                else
                    jobInput[i] = initial;
            }
        }

        initialized = true;
        // Chỉ log một lần; không đưa log vào hot path.
        Debug.Log(
            "Fish mode=" + mode +
            " count=" + fishCount +
            " seed=" + seed,
            this
        );
    }

    private void Update()
    {
        if (!initialized ||
            mode == FishBenchmarkMode.PerFishMonoBehaviour)
        {
            return;
        }

        float t = (float)(
            Time.timeAsDouble - commonStartSeconds
        );

        if (mode == FishBenchmarkMode.ManagedManager)
        {
            using (ComputeMarker.Auto())
            {
                for (int i = 0; i < fishTransforms.Length; i++)
                {
                    managedOutput[i] =
                        FishSchoolMath.Evaluate(
                            managedInput[i], t
                        );
                }
            }
        }
        else
        {
            using (ComputeMarker.Auto())
            {
                FishComputeJob job = new FishComputeJob
                {
                    Input = jobInput,
                    Output = jobOutput,
                    Seconds = t
                };

                JobHandle handle =
                    job.Schedule(jobInput.Length, 64);

                // Bắt buộc complete trước khi đọc Output.
                // Đo cả thời gian chờ; đừng gọi đây
                // là "compute GPU".
                handle.Complete();
            }
        }

        using (ApplyMarker.Auto())
        {
            for (int i = 0; i < fishTransforms.Length; i++)
            {
                float3 p =
                    mode == FishBenchmarkMode.ManagedManager
                        ? managedOutput[i]
                        : jobOutput[i];

                fishTransforms[i].localPosition =
                    new Vector3(p.x, p.y, p.z);
            }
        }
    }

    private void OnDestroy()
    {
        // Job của ví dụ luôn Complete trong cùng Update.
        // Nếu sửa để job chạy qua nhiều frame,
        // phải Complete dependency trước Dispose.
        if (jobInput.IsCreated)
            jobInput.Dispose();

        if (jobOutput.IsCreated)
            jobOutput.Dispose();
    }
}
```

### 6.2. Chạy A, B, C theo cùng một cấu hình

1. Mở `Fish_ClassicJobs`, gắn `FishSchoolBenchmark` lên root có Transform identity.
2. Gán **cùng FishGO prefab** cho mọi mode.
3. Đặt `Fish Count = 5000` và `Seed = 20261215`.
4. Chọn **PerFishMonoBehaviour**, Play/Development Build rồi ghi baseline.
5. Chọn **ManagedManager**, **reload scene** để xóa đàn cá cũ, ghi lượt B.
6. Chọn **JobsBurst**, reload scene, ghi lượt C.
7. Đừng đổi prefab, material, camera, số cá hoặc frame cap giữa A/B/C.

Không đổi `mode` trên component khi game đang chạy mà không có code teardown/rebuild: script **không hỗ trợ hot-swap**. Thay mode trước khi chạy mỗi lần hoặc tạo **một build/scenario riêng**.

### 6.3. Phân tích chính xác chi phí của C

`FishComputeJob` dùng `NativeArray` nên có thể chạy trên worker threads và được Burst tối ưu. Nhưng:

```mermaid
flowchart LR
    A["Main thread: Schedule job"] --> B["Workers: Evaluate N fish"]
    B --> C["Main thread: Complete"]
    C --> D["Main thread: ghi N Transform"]
    D --> E["Render/culling"]
```

Trong ví dụ, `Schedule` được theo ngay bởi `Complete`. Điều này tạo **điểm đồng bộ**: main thread không làm việc độc lập đáng kể trong lúc job đang chạy. Nếu công việc tính quá nhỏ, chi phí schedule + wait có thể khiến C **chậm hơn B**.

Một thiết kế production có thể schedule job **sớm**, cho main thread làm việc độc lập, rồi `Complete` trước thời điểm dùng kết quả. Tuy nhiên phải bảo đảm dependency, tuổi thọ NativeArray và thứ tự áp dụng vị trí đúng; không “để job tự chạy” rồi đọc mảng chưa hoàn tất.

### 6.4. Vì sao không Update Transform trực tiếp trong job?

Trong `IJobParallelFor` thông thường, không được lưu `Transform[]` managed để worker gọi `transform.position = ...`. Đây là đối tượng UnityEngine do engine quản lý và không được tùy tiện đọc/ghi từ worker threads.

Một lựa chọn nâng cao là `IJobParallelForTransform` + `TransformAccessArray`, API đặc biệt hỗ trợ thao tác Transform trong job theo ràng buộc của Unity. Nhưng nó có overhead và giới hạn riêng; muốn so công bằng phải thêm thành **phương án E riêng**, không trộn vào C đang đo “math job + Transform writeback”.

**Điểm kiểm tra:** với N tăng lớn, `GAME_UNITY.Fish.Compute` có thể ngắn đi nhờ Burst, còn `GAME_UNITY.Fish.ApplyTransforms` không giảm tương ứng. Khi ấy **Transform writeback** có thể là nút cổ chai tiếp theo.

### 6.5. Burst, NativeArray và ownership

- `[BurstCompile]` chỉ có ích khi phiên bản/package/build thực sự dùng Burst; kiểm tra trong Unity Jobs/Burst settings và player build.
- `[ReadOnly]`/`[WriteOnly]` mô tả quyền truy cập NativeArray, giúp safety/scheduling.
- `Allocator.Persistent` dùng cho dữ liệu sống nhiều frame, không cấp lại mỗi Update.
- `Dispose()` khi đối tượng owner bị hủy, **sau khi mọi JobHandle liên quan hoàn tất**.
- Không thay đổi kích thước `NativeArray` giữa phép đo mà không cấp phát lại đúng quy tắc.
- Đừng đưa `GameObject`, `Transform`, delegate managed hoặc UnityEngine API không được phép vào code job.

**Một điểm đo dễ nhầm:** khi `Burst` phải biên dịch JIT lần đầu trong Editor, frame đầu có thể nặng; benchmark nên chạy **Development Build** và có giai đoạn warm-up trước capture ổn định. Nếu mục tiêu là đo **thời gian tạo đàn cá**, thu capture startup riêng, không bỏ nó khỏi báo cáo.

## 7. Phương án D — Entities/ECS cập nhật LocalTransform

Trong ECS, mỗi cá là một Entity có dữ liệu `FishInitialState` trong component và một `LocalTransform`. Một `ISystem` lên lịch job song song để ghi trực tiếp component transform. Không có **5.000 callback MonoBehaviour.Update**, và không cần vòng lặp manager đọc NativeArray rồi ghi `GameObject.Transform` ở cuối.

Điều này **không có nghĩa ECS không có chi phí**. ECS vẫn có scheduling, chunk iteration, sync points, transform systems, rendering, memory và các bước spawn/baking. Cần đo thay vì suy từ sơ đồ.

### 7.1. File FishEcsAuthoring.cs

Đặt trong project đã có **Entities 1.x**. Đây là ba component dữ liệu cùng hai authoring/Baker:

```csharp
using Unity.Entities;
using UnityEngine;

public struct FishEcsData : IComponentData
{
    public FishInitialState Initial;
}

public struct FishEcsSpawnRequest : IComponentData
{
    public Entity Prefab;
    public int Count;
    public int Seed;
}

public struct FishEcsClock : IComponentData
{
    public double StartSeconds;
}

public sealed class FishEcsPrefabAuthoring : MonoBehaviour
{
    public sealed class Baker : Baker<FishEcsPrefabAuthoring>
    {
        public override void Bake(FishEcsPrefabAuthoring authoring)
        {
            Entity entity =
                GetEntity(TransformUsageFlags.Dynamic);

            AddComponent(entity, new FishEcsData());
        }
    }
}

public sealed class FishEcsSpawnerAuthoring : MonoBehaviour
{
    public GameObject FishPrefab;
    public int Count = 5000;
    public int Seed = 20261215;

    public sealed class Baker : Baker<FishEcsSpawnerAuthoring>
    {
        public override void Bake(
            FishEcsSpawnerAuthoring authoring)
        {
            Entity entity =
                GetEntity(TransformUsageFlags.None);

            Entity prefab = GetEntity(
                authoring.FishPrefab,
                TransformUsageFlags.Dynamic
            );

            AddComponent(entity, new FishEcsSpawnRequest
            {
                Prefab = prefab,
                Count = authoring.Count,
                Seed = authoring.Seed
            });
        }
    }
}
```

**Thiết lập trong scene:**

1. Tạo prefab cá có **MeshFilter/MeshRenderer** nếu test rendering, thêm `FishEcsPrefabAuthoring`.
2. Trong scene `Fish_ECS`, tạo **SubScene** và đặt một GameObject spawner có `FishEcsSpawnerAuthoring` ở trong SubScene.
3. Kéo prefab cá vào field `FishPrefab`. Đặt **Count/Seed giống A–C**.
4. Đảm bảo SubScene được baking/streaming đúng cách trong Editor và player build; entities phải tồn tại trong **runtime ECS World**.
5. Nếu cần render bằng ECS, kiểm tra gói **Entities Graphics**, shader/material/mesh tương thích và Graphics/Quality settings.

Một GameObject có `FishEcsSpawnerAuthoring` nằm ở scene thường **không tự trở thành entity theo mọi workflow**. Việc baking cần SubScene/conversion workflow tương ứng của Entities version. Đừng kỳ vọng chỉ kéo script vào Hierarchy thường rồi hệ thống ECS tự tìm ra singleton.

### 7.2. File FishEcsSystems.cs

```csharp
using Unity.Burst;
using Unity.Entities;
using Unity.Transforms;

[UpdateInGroup(typeof(InitializationSystemGroup))]
public partial struct FishEcsSpawnSystem : ISystem
{
    public void OnCreate(ref SystemState state)
    {
        state.RequireForUpdate<FishEcsSpawnRequest>();
    }

    public void OnUpdate(ref SystemState state)
    {
        Entity requestEntity =
            SystemAPI.GetSingletonEntity<FishEcsSpawnRequest>();

        FishEcsSpawnRequest request =
            SystemAPI.GetSingleton<FishEcsSpawnRequest>();

        int count = Unity.Mathematics.math.max(
            0, request.Count
        );

        for (int i = 0; i < count; i++)
        {
            // Chỉ spawn một lần, không structural changes
            // trong job cập nhật mỗi frame.
            Entity fish = state.EntityManager.Instantiate(
                request.Prefab
            );

            FishInitialState initial =
                FishSchoolMath.Create(i, request.Seed);

            state.EntityManager.SetComponentData(
                fish,
                new FishEcsData { Initial = initial }
            );

            state.EntityManager.SetComponentData(
                fish,
                LocalTransform.FromPosition(
                    FishSchoolMath.Evaluate(initial, 0f)
                )
            );
        }

        // Mốc thời gian riêng của lượt ECS.
        Entity clock = state.EntityManager.CreateEntity(
            typeof(FishEcsClock)
        );

        state.EntityManager.SetComponentData(
            clock,
            new FishEcsClock
            {
                StartSeconds = SystemAPI.Time.ElapsedTime
            }
        );

        // Hủy request để hệ spawner không tạo cá lần nữa.
        state.EntityManager.DestroyEntity(requestEntity);
    }
}

[BurstCompile]
public partial struct FishEcsPositionJob : IJobEntity
{
    public float Seconds;

    public void Execute(
        ref LocalTransform transform,
        in FishEcsData fish)
    {
        transform.Position =
            FishSchoolMath.Evaluate(fish.Initial, Seconds);
    }
}

[BurstCompile]
[UpdateInGroup(typeof(SimulationSystemGroup))]
public partial struct FishEcsMotionSystem : ISystem
{
    public void OnCreate(ref SystemState state)
    {
        state.RequireForUpdate<FishEcsClock>();
    }

    [BurstCompile]
    public void OnUpdate(ref SystemState state)
    {
        FishEcsClock clock =
            SystemAPI.GetSingleton<FishEcsClock>();

        float elapsed = (float)(
            SystemAPI.Time.ElapsedTime - clock.StartSeconds
        );

        state.Dependency = new FishEcsPositionJob
        {
            Seconds = elapsed
        }.ScheduleParallel(state.Dependency);
    }
}
```

### 7.3. Đọc hệ ECS đúng thứ tự

- **Baker** chuyển authoring data/prefab reference thành entity data trong workflow baking.
- **Spawn system** chạy một lần khi có `FishEcsSpawnRequest`; mỗi entity nhận đúng dữ liệu `Create(i, Seed)` và vị trí `Evaluate(..., 0f)`.
- **Clock** dùng mốc world elapsed time ngay sau spawn; ECS không phụ thuộc việc MonoBehaviour manager chạy ở scene khác.
- **Motion system** gọi `ScheduleParallel` trên các chunk chứa `FishEcsData + LocalTransform`.
- Job có quyền ghi `LocalTransform` theo dependency; `state.Dependency` cho ECS biết lịch phụ thuộc. **Không gọi Complete trong OnUpdate** chỉ để đọc lại mọi entity mỗi frame.
- **Structural changes** chỉ xảy ra trong giai đoạn spawn, không tạo/xóa Entity ngay bên trong `IJobEntity.Execute`.

Nếu cần reset toàn bộ benchmark D nhiều lần, **reload ECS World/SubScene hoặc có teardown system được thiết kế riêng**. Ví dụ này không hỗ trợ spawn lặp vô hạn hay chuyển scene giữ clock cũ. Đừng bật/tắt SubScene liên tục mà không dọn entities/clock theo vòng đời của ứng dụng.

### 7.4. Tránh so sánh sai vì Entities Graphics

A–C có GameObject renderer và main-thread Transform hierarchy. D có ECS transform system và có thể dùng **Entities Graphics** để vẽ instanced entities. Vì vậy:

- Nếu **CPU update-only** là câu hỏi chính, dùng thử nghiệm **không render** ở cả bốn mode, đo thời gian cập nhật và worker threads.
- Nếu **toàn game** là câu hỏi chính, bật hình ảnh ở cả bốn mode rồi ghi rõ **chi phí render/submission khác nhau**.
- Không so `GAME_UNITY.Fish.Compute` của C với **total frame** của D rồi kết luận ECS nhanh hơn X lần.
- Khi A–C bị GPU-bound, chuyển sang ECS có thể không tăng FPS nếu GPU vẫn phải tô cùng số pixel/mesh.
- Nếu D dùng renderer khác material/shader/LOD, phải công bố sự khác biệt hoặc điều chỉnh để scene tương đương.

**ECS là kiến trúc dữ liệu/vòng đời khác GameObject**, không chỉ thay một dòng `Update()` bằng `ScheduleParallel()`.

## 8. Kiểm chứng cùng dữ liệu và cùng kết quả

### 8.1. Kiểm tra trước khi đo tốc độ

Đặt **Count = 1.000**, **Seed = 20261215** cho từng mode. Ghi một vài index mẫu như 0, 17, 999; ở mỗi mode, chúng phải nhận cùng:

- `Origin`;
- `Speed`, `Amplitude`, `Frequency`, `Phase`;
- vị trí tại `t = 0`;
- vị trí dự đoán tại `t = 3f` và `t = 5f`.

Vì A/B/C/D dùng chung `FishSchoolMath.Create` và `Evaluate`, nguyên tắc đúng là **cùng index + seed + t → cùng vị trí** (sai số float nhỏ được cho phép). Nếu ECS chỉ spawn 999 entity hoặc gán index bắt đầu từ 1, phép so không hợp lệ.

**Không so hai ảnh chụp đúng “frame 300”.** Ở 30 FPS và 60 FPS, frame 300 thuộc hai thời điểm khác nhau. Hãy dùng giá trị **t cố định** để kiểm tra toán, và dùng cùng đường camera/đoạn gameplay cho bài test hiệu năng.

### 8.2. NUnit Edit Mode test cho hàm tạo và đánh giá

Đặt test vào **Edit Mode test assembly** có tham chiếu assembly chứa `FishSchoolMath`:

```csharp
using NUnit.Framework;
using Unity.Mathematics;

public sealed class FishSchoolMathTests
{
    [Test]
    public void SameSeedAndIndex_ProduceSameInitialState()
    {
        FishInitialState a =
            FishSchoolMath.Create(17, 20261215);

        FishInitialState b =
            FishSchoolMath.Create(17, 20261215);

        Assert.That(a.Origin.x, Is.EqualTo(b.Origin.x));
        Assert.That(a.Origin.y, Is.EqualTo(b.Origin.y));
        Assert.That(a.Origin.z, Is.EqualTo(b.Origin.z));
        Assert.That(a.Speed, Is.EqualTo(b.Speed));
        Assert.That(a.Phase, Is.EqualTo(b.Phase));
    }

    [TestCase(0f)]
    [TestCase(3f)]
    [TestCase(5f)]
    public void SamplePosition_StaysInsideWrapRange(float time)
    {
        FishInitialState data =
            FishSchoolMath.Create(999, 20261215);

        float3 p = FishSchoolMath.Evaluate(data, time);

        Assert.That(p.x,
            Is.GreaterThanOrEqualTo(-FishSchoolMath.HalfWidth));

        Assert.That(p.x,
            Is.LessThan(FishSchoolMath.HalfWidth));
    }

    [Test]
    public void SamplingAtSameTime_IsRepeatable()
    {
        FishInitialState data =
            FishSchoolMath.Create(0, 20261215);

        float3 a = FishSchoolMath.Evaluate(data, 5f);
        float3 b = FishSchoolMath.Evaluate(data, 5f);

        Assert.That(math.distance(a, b), Is.LessThan(0.001f));
    }
}
```

Test này kiểm tra **hợp đồng dữ liệu đầu vào**; nó **chưa thay thế** test tích hợp chứng minh bốn renderer/architecture có cùng số lượng và cùng vị trí thực khi chạy. Với production, bổ sung một chế độ **Pause at t = 5f** hoặc test harness đọc snapshot theo index của cả bốn hệ và so dung sai.

### 8.3. Các trường hợp khiến hình ảnh khác dù math giống

- A–C gán `Transform.localPosition` trong khi D gán `LocalTransform.Position`; nếu root/world transform khác identity, tọa độ world sẽ khác.
- Sprite/mesh scale, pivot, material, camera hoặc color space khác.
- Script khác tiếp tục sửa Transform sau Fish Update.
- ECS entity có component transform bổ sung như parenting, post-transform matrix.
- Burst có khác biệt nhỏ của phép tính `math.sin` hoặc cách làm tròn float.
- Capture lấy ở hai thời điểm `t` khác nhau sau startup.

Để tách lỗi, kiểm tra **raw data và raw float3 trước render**. Đừng chữa bằng cách tăng/decrease camera FOV cho hai cảnh trông giống nhau.

## 9. Benchmark công bằng: tách chi phí ở từng giai đoạn

### 9.1. Sơ đồ chi phí

```mermaid
flowchart TD
    A["Một lần trước gameplay"] --> B["Create dữ liệu + Instantiate / Bake / Spawn"]
    B --> C["Mỗi frame: tính N vị trí"]
    C --> D["Áp dụng Transform hoặc LocalTransform"]
    D --> E["Transform systems / Culling / Rendering"]
    E --> F["CPU/GPU frame time"]
    B --> G["Startup cost + Peak memory"]
```

**Không đánh đồng các phép đo:**

| Phép đo | Cái gì đang được đo | Ví dụ sai cần tránh |
| --- | --- | --- |
| **Initialization time** | Tạo N GameObject hoặc entity/baking/streaming. | Đưa chi phí instantiate của A vào mỗi frame dù chỉ chạy một lần. |
| **Compute time** | Toán tính N vị trí. | So Compute C với tổng frame A. |
| **Transform writeback** | Ghi N GameObject Transform hoặc ECS component. | Nói Job C chạy hoàn toàn trên worker, bỏ qua ApplyTransforms. |
| **Frame CPU** | Main + worker/render thread, lịch job/đợi dependency. | Chỉ đọc một marker nhỏ trong Main Thread. |
| **GPU/render** | Số mesh, shader, batches, culling, overdraw. | So cảnh ECS không render với cảnh Mono có 5.000 mesh. |
| **Memory** | GO components, arrays, native arrays, entity chunks/graphics resources. | Bỏ quên memory peak lúc spawn và lúc chuyển scene. |

### 9.2. Bật/tắt đồ họa để kiểm soát nhiễu

Hai pass đo riêng:

**Pass L — logic / transform:** cá không render, cùng dữ liệu, cùng thuật toán, vẫn ghi Transform/LocalTransform. Dùng để so overhead hạ tầng update. Lưu ý vẫn có overhead duy trì 5.000 GameObject ở A–C, còn D dùng entity.

**Pass R — render đầy đủ:** cá dùng cùng mesh/material, bật camera theo cùng đường nhìn, tắt shadows nếu không thuộc câu hỏi benchmark. Dùng để đánh giá toàn bộ frame. Khi D sử dụng Entities Graphics, ghi rõ rendering backend khác và so cả **draw calls/SetPass**, không quy mọi cải thiện về job math.

### 9.3. Không chỉ thử một kích thước N

| N | Kỳ vọng nghiên cứu | Điều phải ghi |
| ---: | --- | --- |
| **100** | Scheduling/jobs có thể chưa đáng giá. | Chi phí cố định mỗi system/callback. |
| **1.000** | Bắt đầu thấy chênh lệch callback/manager. | CPU Main và các worker. |
| **5.000** | Công việc đủ để quan sát bottleneck compute/writeback. | Job.Schedule/Complete/ApplyTransforms. |
| **10.000+** | Kiểm tra scaling, memory và renderer. | GC, memory, CPU/GPU, frame p95. |

Đây là **điểm thử**, không phải kết quả. Một máy có CPU ít core có thể khác hoàn toàn máy nhiều core; Burst, thermal throttling và GPU cũng làm ngưỡng đổi.

### 9.4. Startup vs steady-state

A cần tạo N GameObject và N component `FishMonoUpdate`. B/C tạo N GameObject nhưng không tạo N mover components. D phải bake/load prefab entity, instantiate N entity và (nếu render) chuẩn bị Entities Graphics.

**Đo hai giai đoạn riêng:**

1. **Spawn/setup:** elapsed time và peak memory ở đầu scene, có profile marker nếu cần.
2. **Steady-state update:** sau 10–20 giây warm-up, thu 30–60 giây chuyển động ổn định.

Không kết luận “C nhanh hơn A” về startup nếu chỉ có mẫu Compute sau warm-up. Ngược lại, game có level ngắn và liên tục spawn/despawn đàn cá có thể chịu chi phí khởi tạo nhiều hơn chi phí Update; bạn phải đặt trọng số đúng trải nghiệm.

## 10. Thu Unity Profiler trên thiết bị đích

### 10.1. Các bước thực hiện

1. Cài Build Support cần thiết cho target Android/iOS/desktop.
2. Tạo **Development Build**, bật **Autoconnect Profiler** nếu Unity version/platform hỗ trợ; không bật Deep Profiling mặc định.
3. Chạy player trên **thiết bị đích thật**, mở `Window → Analysis → Profiler`, chọn **player** chứ không phải Editor.
4. Cố định `FishCount`, `Seed`, camera, resolution, quality, backend, frame cap và render pass L/R.
5. Warm-up để loại lần khởi tạo, Burst/Entities/graphics cache không đại diện khỏi đoạn steady-state.
6. Ghi **CPU Usage Timeline/Hierarchy**, Job worker threads, `GAME_UNITY.Fish.Compute` và `GAME_UNITY.Fish.ApplyTransforms` cho B/C.
7. Với D, tìm samples của **FishEcsMotionSystem/FishEcsPositionJob** và job dependencies trên CPU Timeline; UI của Entities/Systems Profiler phụ thuộc package version.
8. Thu **GC.Alloc**, frame time và **Memory**; nếu Pass R, thêm Rendering/GPU Usage khi thiết bị hỗ trợ.
9. Lặp ít nhất **ba lượt**, lưu profile data và metadata của mỗi mode/N.
10. Chạy một **release build** cùng cấu hình sau tối ưu để xác minh frame pacing thực tế ngoài Dev/Profiler overhead.

**Nếu GPU Usage không được thiết bị hỗ trợ:** đừng điền số ước đoán; ghi **“không có dữ liệu GPU”** và dùng platform profiler phù hợp.

### 10.2. Đọc thời gian job cho đúng

Trong B, `GAME_UNITY.Fish.Compute` đo vòng managed main-thread.

Trong C, marker cùng tên đo **schedule + Complete/wait của main thread**, không đồng nhất với thời gian CPU thực dùng bởi tất cả worker threads. Muốn biết job đã thực thi ra sao, mở Timeline và tìm samples trên các **Job Worker**; khi cần hãy cộng/đọc theo cách phù hợp với mục tiêu, không cộng một cách mù quáng vì các worker chạy **song song**.

Trong D, motion job ghi `LocalTransform` thông qua ECS scheduling; phần transform propagation/rendering có thể xuất hiện trong các systems/pass **khác**. Một system OnUpdate có main-thread time rất thấp **không có nghĩa toàn bộ cập nhật đã miễn phí**.

### 10.3. Kiểm tra job chờ nhau

Các dấu hiệu đáng chú ý:

- Main thread bị chặn ở `JobHandle.Complete()` → data dependency chưa xong, có thể schedule sớm hơn hoặc giảm work.
- Worker threads có nhiều đoạn idle → workload quá nhỏ, batch size không hợp lý hoặc schedule overhead.
- Jobs nhanh nhưng `ApplyTransforms` lớn → bottleneck ghi Transform của GameObject.
- Nhiều GC.Alloc mỗi frame → xem arrays/list/string được cấp lại; script mẫu chỉ cấp arrays lúc Start.
- Thời gian GPU cao bất kể A–D → render mesh/pixel là vấn đề, không phải phép tính vị trí.
- ECS spawn chậm nhưng update nhanh → cân nhắc lifetime và cách prewarm/chunk instantiation, không bỏ qua chi phí lifecycle.

Khi thử `batchSize` của `IJobParallelFor` (ví dụ 32, 64, 128), coi đó là một biến độc lập, giữ N và các điều kiện khác cố định. Không có batch size tối ưu cho mọi CPU.

## 11. Mẫu bảng kết quả và cách giải thích

### 11.1. Bảng ghi số liệu thật

| Mode | N | CPU Main p50 (ms) | Job workers / wait | Frame p95 (ms) | GC/frame | Peak memory | Render pass |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| A — Mono per fish | 1.000 | Đo | — | Đo | Đo | Đo | L/R |
| B — Manager loop | 1.000 | Đo | — | Đo | Đo | Đo | L/R |
| C — Jobs + Burst | 1.000 | Đo | Đo | Đo | Đo | Đo | L/R |
| D — ECS | 1.000 | Đo | Đo | Đo | Đo | Đo | L/R |
| A — Mono per fish | 5.000 | Đo | — | Đo | Đo | Đo | L/R |
| B — Manager loop | 5.000 | Đo | — | Đo | Đo | Đo | L/R |
| C — Jobs + Burst | 5.000 | Đo | Đo | Đo | Đo | Đo | L/R |
| D — ECS | 5.000 | Đo | Đo | Đo | Đo | Đo | L/R |

Thêm cột **device/OS, Unity/Entities/Burst version, quality, scene/build ID, sample window và seed** trong báo cáo thực tế. `Job workers/wait` là một nhóm nhận xét/counter từ Profiler chứ không nên được trình bày như một con số có thể cộng trực tiếp với Main p50.

### 11.2. Số liệu giả định để luyện suy luận

**Toàn bộ các số sau là minh họa giả định, không phải profile thật đã đo từ Unity:**

| Mode, N = 5.000, Pass L | CPU Main p50 (ms) | Frame p95 (ms) | Ý nghĩa ban đầu |
| --- | ---: | ---: | --- |
| A — Per-fish Update | 7,4 | 17,8 | N callback + Transform workload có thể đáng kể. |
| B — Manager | 4,0 | 13,1 | Gom Update giảm overhead, math vẫn trên main. |
| C — Jobs + Burst | 3,6 | 12,7 | Compute song song tốt hơn nhưng ApplyTransforms vẫn hiện hữu. |
| D — ECS | 2,1 | 10,8 | LocalTransform/job có thể giảm main work; cần xem workers/total frame. |

Không từ bảng này kết luận ECS luôn nhanh hơn Jobs **3,6 / 2,1 lần**: đó là tỷ số **main-thread median** của hai pipeline có dependency/render transform khác nhau, không phải tổng lượng công việc hay end-to-end speedup.

Nếu bật render và GPU lên đến 20 ms/frame cho cả bốn mode, thay kiến trúc cập nhật vị trí có thể **không đạt 60 FPS**, dù CPU main giảm. Khi đó tiếp tục đo GPU, số cá nhìn thấy, mesh/material/instancing và culling.

### 11.3. Quy tắc để giữ một thay đổi

Một phương án đáng giữ khi:

- Kết quả **đúng** với cùng initial dataset/cùng phép toán;
- Có cải thiện ổn định qua nhiều lượt, không chỉ một sample may mắn;
- Không gây **spike startup**, allocation hay peak memory vượt budget;
- Không làm chậm hệ thống khác qua job sync points;
- Trải nghiệm tổng frame trên thiết bị đích tốt lên hoặc đạt mục tiêu;
- Chi phí phát triển/duy trì (đặc biệt khi chuyển sang Entities) phù hợp lợi ích thực.

Nếu chỉ có 50 cá, `MonoBehaviour.Update` có thể hoàn toàn đủ. Không nên áp một kiến trúc dữ liệu lớn chỉ để tiết kiệm một phần mili-giây không đo thấy.

## 12. Các lỗi thường gặp khi triển khai

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Kết quả A và C khác nhau | Khác seed, t, local/world coordinates hoặc Burst float math. | Cố định index/seed/time, so raw float3 với tolerance. |
| Frame 300 của A khác frame 300 của D | Hai run có FPS khác, t không bằng nhau. | Kiểm chứng cùng `t = 5f`, không so frame index. |
| Jobs chậm hơn manager với N = 100 | Schedule/Complete overhead lớn hơn compute. | Tăng N hoặc gộp job, không ép Jobs cho mọi bài toán. |
| Job đã tính xong nhưng cá không chuyển động | Quên áp `jobOutput` về GameObject Transform. | Ghi `Transform.localPosition` sau `Complete()`. |
| Unity báo job safety error | Đọc NativeArray trước Complete hoặc hai job có dependency xung đột. | Lưu/truyền JobHandle đúng, hoàn tất trước đọc/dispose. |
| NativeArray memory tăng sau mỗi lần Play | Không `Dispose()` hoặc cấp lại mảng mỗi frame. | Persistent allocations chỉ một lần, cleanup OnDestroy. |
| Burst không hoạt động | Chưa cài/bật Burst hoặc backend/assembly không tương thích. | Kiểm tra package, Burst settings và Development Build. |
| ECS không tạo cá | Spawner không được bake/stream từ SubScene, prefab reference sai. | Kiểm tra Entities Hierarchy, baking, entity prefab và scene loading. |
| ECS job không chạy | Thiếu singleton clock/component, system chưa update hoặc query rỗng. | Kiểm tra world, clock và các component trên fish entities. |
| ECS fish hiện nhưng không đúng vị trí | LocalTransform/parent/post-transform khác GameObject root. | Đặt root identity, so initial float3 trước render. |
| ECS scene nhiều cá hơn yêu cầu | Spawn request lặp, SubScene load nhiều lượt, clock/entity cũ chưa cleanup. | Chỉ một request mỗi run, reset World/SubScene rõ ràng. |
| Editor mượt nhưng player chậm | Dev hardware, Burst/IL2CPP, GPU và thermal khác. | Profile player trên thiết bị đích. |
| GPU-bound nên không thấy FPS tăng | Math/update không phải bottleneck tổng frame. | Tách Pass L/R, xem Rendering/GPU. |
| GC.Alloc lớn trong Update | Tạo List/array/string mới hoặc log mỗi frame. | Tạo mảng lúc setup và tái sử dụng; không spam log. |
| Scene bị chậm ở lúc tạo cá | 5.000 Instantiate/Entities structural changes đầu run. | Đo startup riêng và xem pooling/pre-bake/streaming. |
| Cá “teleport” ở rìa X | `wrap` là quy tắc chuyển động đã chọn, không phải bug speed. | Giữ cùng wrap cho mọi mode, không để camera nhìn vùng nối nếu cần hình đẹp. |
| Tưởng đây là benchmark boids | Hàm sin và chuyển động độc lập không có neighbor interactions. | Gọi đúng là position-update benchmark; xây boids/spatial partition test riêng. |

## 13. Các mở rộng cần hiểu trước khi áp dụng vào game thật

### 13.1. Có nên chuyển sang boids ngay?

Một đàn cá boids thật thường có **separation, alignment, cohesion** và phải đọc vị trí các cá lân cận. Nếu duyệt tất cả cặp, thuật toán có thể có chi phí gần \(O(N^2)\) trong cách làm ngây thơ. Đây là **bài toán thuật toán khác** so với cập nhật vị trí độc lập \(O(N)\) trong bài này.

Trước khi so Mono vs ECS cho boids, cần:

1. Chọn cùng thuật toán neighbor query;
2. cùng cell size/spatial hash hoặc cùng thuật toán brute force;
3. cùng seed, timestep và luật ranh giới;
4. cùng tiêu chí sai số và ổn định;
5. profile thời gian xây spatial index **và** thời gian cập nhật cá.

Nếu A dùng brute-force và D dùng spatial hash, kết quả không chứng minh ECS nhanh hơn: **thuật toán đã khác nhau**.

### 13.2. Nên thay `IJobParallelFor` bằng `IJobParallelForTransform`?

Khi marker ApplyTransforms chiếm phần lớn CPU, có thể thử dùng `TransformAccessArray` và `IJobParallelForTransform` để cho job ghi Transform theo API hỗ trợ chính thức. Nhưng:

- việc tạo/quản lý TransformAccessArray có chi phí/vòng đời;
- job vẫn phải đồng bộ đúng lúc trước khi Transform được hệ khác sử dụng;
- kết quả phụ thuộc hierarchy, transform changes và worker scheduling;
- không phải tất cả API Transform/Component đều được phép truy cập trong job.

Hãy thêm nó như **một mode benchmark mới**, không tráo đổi lén giữa baseline và candidate.

### 13.3. ECS có luôn tốt cho rendering?

Entities Graphics có thể cho lợi ích về culling, batching và CPU render submission trong nhiều tình huống đông entity, nhưng hiệu năng phụ thuộc **mesh/material, LOD, shader, transform systems, chunk layout và GPU**. Thử với mesh/material giống nhau và kiểm tra **GPU time**; đừng coi việc đổi hệ dữ liệu là tự động tối ưu fill rate/overdraw.

### 13.4. Chú ý sync point do structural changes

Spawn/Destroy entity hay Add/Remove Component liên tục trong gameplay có thể tạo sync point hoặc làm job khó song song. Ví dụ D chỉ spawn một lần, vì thế đo steady-state **không có structural changes**.

Trong game thật, khi cá chết/sinh liên tục, cần khảo sát:

- EntityCommandBuffer và thời điểm playback;
- batch spawn/cleanup;
- enableable components/pooling policy phù hợp;
- job dependencies và memory;
- consistency với GameObject systems khác.

Không dùng steady-state result của benchmark làm bằng chứng cho workload có spawn/despawn liên tục.

## 14. Bài tập tự luyện

### Bài 1 — Dữ liệu ban đầu có giống nhau chưa?

A tạo 1.000 cá bằng `Random.Range` trong mỗi `MonoBehaviour.Awake`; C tạo 1.000 cá bằng `math.hash(index, seed)`. Hai cảnh trông giống nhau. Có thể nói đó là benchmark cùng dữ liệu ban đầu không? Bạn sẽ sửa cách khởi tạo ra sao?

### Bài 2 — Jobs không giảm total frame

Với 5.000 cá, sau khi dùng Job + Burst, thời gian `Fish.Compute` giảm mạnh nhưng `Fish.ApplyTransforms` vẫn chiếm khoảng 3 ms/frame; tổng frame gần như không thay đổi. Đây có phải lỗi Job System không? Nêu hai hướng kiểm tra tiếp.

### Bài 3 — Thời điểm và sai số

Cùng index và seed, A lấy snapshot ở `t = 4,9 s` và D ở `t = 5,0 s`. Chúng lệch nhau 0,2 world unit. Bạn có thể khẳng định ECS sai không? Cần kiểm tra cách nào trước khi sửa công thức?

### Bài 4 — Scaling và scheduling

N = 100, manager loop 0,03 ms trong khi job 0,10 ms (giả định). Với N = 10.000, manager loop 3,4 ms, job compute + wait 1,2 ms, ApplyTransforms 4 ms (giả định). Khi nào job có ý nghĩa? Vì sao `1,2 ms` không phải toàn bộ chi phí cập nhật cá?

### Bài 5 — Fairness và ECS graphics

A dùng 5.000 GameObject FishGO có mesh, material, shadows; D dùng 5.000 entities không render. D nhanh gấp bốn lần về total frame. Bạn có thể kết luận ECS update nhanh gấp bốn không? Thiết kế hai lượt benchmark để trả lời có căn cứ.

### Gợi ý tự đối chiếu

**Bài 1:** Chưa. Hình giống nhau không chứng minh origin/velocity/phase của **từng index** giống. Dùng cùng `FishSchoolMath.Create(index, seed)` cho A/C/D, ghi seed và so ít nhất một tập index mẫu trước khi đo.

**Bài 2:** Không phải lỗi Job System; phép tính đã nhanh nhưng **ghi N GameObject Transform vẫn trên main thread**. Kiểm tra Timeline/worker vs main, thử `IJobParallelForTransform` như mode mới hoặc thiết kế ECS ghi LocalTransform và đo lại total frame/GPU.

**Bài 3:** Chưa đủ để khẳng định. Hai snapshot ở **t khác nhau**, nên cá đi thêm một đoạn theo Speed. Trước tiên kiểm tra cùng `t` và local/world coordinates, sau đó so raw float3 với dung sai có ý nghĩa.

**Bài 4:** Với N = 100, overhead job lớn hơn tính toán. N = 10.000, compute+wait của job thấp hơn loop, nhưng tổng C còn **1,2 + 4 = 5,2 ms** cho phần đã đo (chưa kể phần khác), có thể tệ hơn một loop + apply nếu không so đủ. Lợi ích phụ thuộc scheduling và tổng work, không chỉ marker Compute.

**Bài 5:** Không. D đang **không render**, trong khi A render có shadows. Chạy Pass L không render ở cả hai để so update hạ tầng, rồi Pass R có mesh/material/shadows và camera giống nhau để so total frame; ghi rõ Entities Graphics/GameObject renderer khác backend.

## 15. Checklist trước khi công bố kết quả

- [ ] Cả bốn mode dùng đúng **Count**, **Seed** và **FishSchoolMath.Create/Evaluate**; không random khác nguồn.
- [ ] Đã xác minh index 0/17/999 có initial data giống nhau và Sample(t) trùng trong dung sai.
- [ ] Clock bắt đầu từ lúc tạo xong đàn; không so frame index thay cho cùng thời điểm `t`.
- [ ] Root Transform của GameObject là identity; ECS LocalTransform không bị parent/offset khác.
- [ ] Không có Rigidbody, Collider, Animator hay script khác can thiệp vị trí cá trong benchmark cơ bản.
- [ ] A–C dùng cùng prefab; D dùng entity prefab có mesh/material tương đương khi bật render.
- [ ] Đã chạy **Pass L** (không render) và **Pass R** (end-to-end có render) tách biệt.
- [ ] Không giữ các mode chạy chồng trên cùng scene/World, và reset đúng số cá trước mỗi lượt.
- [ ] `NativeArray` được cấp một lần, `Complete` trước khi đọc, `Dispose` sau khi job xong.
- [ ] C đã được bật Burst thật trong player; không diễn giải số liệu từ Editor JIT như steady-state.
- [ ] D có Baker/SubScene/Entities 1.x đúng version, component query và clock tồn tại.
- [ ] Đã profile Main Thread và worker threads, nhận diện Job scheduling/Complete/ApplyTransforms.
- [ ] Có CPU frame, p50/p95, GC/frame, memory và GPU/Rendering khi Pass R.
- [ ] Đã đo startup/spawn và steady-state riêng, không giấu chi phí bake/load/instantiate.
- [ ] Có ít nhất vài lượt cho N = 100/1.000/5.000 trên **cùng thiết bị đích**.
- [ ] Đã ghi Unity/Burst/Entities version, scripting backend, quality, camera, resolution và build flags.
- [ ] Không báo kết quả “ECS nhanh hơn X lần” chỉ dựa trên một marker main-thread nhỏ.
- [ ] Đã kiểm chứng release build ngoài Development Build trước khi chuyển quyết định sang sản phẩm thật.

**Kết luận:** tạo cảnh đàn cá với **cùng dữ liệu khởi tạo và cùng công thức cập nhật** giúp phân biệt lợi ích của việc giảm MonoBehaviour callbacks, gom vòng lặp, tính song song bằng C# Jobs/Burst và lưu dữ liệu trong ECS. Quan trọng nhất là **so cùng việc**: cùng N, seed, thời gian mô phỏng, prefab/camera hợp lý và tiêu chí đúng sai. Khi tách **compute, Transform writeback, ECS systems, rendering và startup** rồi profile trên thiết bị đích, bạn mới có cơ sở chọn kiến trúc phù hợp thay vì đổi công nghệ chỉ vì một biểu đồ nhanh hơn.
