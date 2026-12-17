# Đánh giá mô hình hướng dữ liệu và trường hợp cần xử lý song song

Trong một game Unity, 20 kẻ địch có thể được cập nhật bằng các `MonoBehaviour.Update()` đơn giản. Nhưng khi scene có hàng nghìn đơn vị, projectile, vùng ảnh hưởng hoặc phép kiểm tra khoảng cách, việc mỗi GameObject tự tìm dữ liệu và gọi nhiều API engine có thể tạo áp lực CPU. **Thiết kế hướng dữ liệu** (*data-oriented design, DOD*) giúp đặt dữ liệu và thuật toán theo cách chúng được xử lý; **Unity Job System** cho phép chuyển một phần phép tính phù hợp sang worker threads. Đây là hai quyết định **liên quan nhưng không đồng nhất**: code hướng dữ liệu vẫn có thể chạy tuần tự, và đưa một thuật toán bố trí dữ liệu kém sang nhiều thread không chắc nhanh hơn.

Bài thuộc chương **Jobs và dữ liệu** của module GAME_UNITY: phát triển game bằng Unity, từ scene, GameObject/prefab và C#/`MonoBehaviour` đến physics, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **khi nào nên tổ chức dữ liệu lại, khi nào cần xử lý song song và khi nào không nên**. Ví dụ dùng Unity C# Job System, `NativeArray`, Burst và kiểu `float3`; API và package cần được kiểm tra theo phiên bản Unity đang dùng.

## 1. Tư duy hướng đối tượng và hướng dữ liệu giải quyết hai câu hỏi khác nhau

Một thiết kế quen thuộc trong Unity có thể như sau:

```text
Enemy GameObject #1 ─► EnemyController.Update()
                     ├─ Health / Transform / AI / Animator
                     └─ tìm target, tính khoảng cách
Enemy GameObject #2 ─► EnemyController.Update()
                     ├─ Health / Transform / AI / Animator
                     └─ tìm target, tính khoảng cách
...
Enemy GameObject #500 ─► EnemyController.Update()
```

Mô hình này có ưu điểm: hành vi gắn với đối tượng, chỉnh prefab thuận tiện, lập trình dễ đọc và phù hợp với rất nhiều game. Nhưng nếu **500 enemy thực hiện cùng một phép toán trên cùng loại dữ liệu**, CPU có thể phải truy cập các component/managed objects nằm rải rác trong bộ nhớ, lặp nhiều lời gọi callback và thực hiện công việc lẽ ra nên gộp.

Thiết kế hướng dữ liệu bắt đầu bằng câu hỏi:

> Trong một frame, hệ thống thật sự cần **những trường dữ liệu nào** và sẽ đọc/ghi chúng **theo thứ tự nào**?

Ví dụ phép cập nhật đạn chỉ cần `position`, `velocity` và `deltaTime`. Nó **không cần đọc** Animator, UI, AudioSource hoặc tên GameObject. Có thể tách dữ liệu tính toán:

```text
Positions : [p0, p1, p2, p3, ...]
Velocities: [v0, v1, v2, v3, ...]
                   │
                   ▼
      UpdatePositions(positions, velocities, dt)
                   │
                   ▼
       Kết quả vị trí sau tính toán
                   │
                   ▼
      Áp kết quả vào đối tượng/renderer
```

**DOD không có nghĩa phải bỏ toàn bộ GameObject hay MonoBehaviour.** Bạn vẫn có thể dùng prefab, Animator, UI và physics Unity ở lớp hiển thị/điều phối, đồng thời xử lý hàng loạt dữ liệu độc lập trong arrays hoặc Jobs. Thay đổi quan trọng là **tách dữ liệu thuần túy khỏi tương tác với engine** và đo xem có lợi hay không.

### 1.1. AoS và SoA: hai cách đặt dữ liệu

**Array of Structures (AoS):** một phần tử chứa tất cả thông tin liên quan.

```csharp
public struct AgentData
{
    public Unity.Mathematics.float3 Position;
    public Unity.Mathematics.float3 Velocity;
    public float Radius;
    public int Team;
}

// Ví dụ: AgentData[] agents;
```

**Structure of Arrays (SoA):** mỗi thuộc tính có một dãy riêng.

```csharp
// Minh họa cách biểu diễn; chọn NativeArray khi làm với Jobs.
float3[] positions;
float3[] velocities;
float[] radii;
int[] teams;
```

Nếu một phép tính chỉ cần `positions` và `velocities`, SoA có thể giúp truy cập các vùng dữ liệu **liên tiếp và ít trường không cần thiết** hơn. Nếu thuật toán luôn đọc toàn bộ trường của mỗi agent, AoS có thể đơn giản và phù hợp. Không có câu trả lời “SoA luôn nhanh hơn”: cache, kích thước struct, kiểu truy cập, vectorization, số lượng phần tử và cách bố trí cụ thể đều ảnh hưởng kết quả.

**Đánh đổi khác:** nhiều dãy dữ liệu phải dùng cùng một **index mapping**. Khi xóa phần tử hoặc tái sắp xếp, phải cập nhật mọi dãy liên quan; không thể để `positions[10]` thuộc enemy A còn `velocities[10]` thuộc enemy B. Với hệ thống có entity ID, cần quản lý ánh xạ ID ↔ index và phiên bản/đời của ID để tránh giữ kết quả của đối tượng đã despawn.

## 2. Phân biệt DOD, Job System, Burst và ECS

Những khái niệm này thường xuất hiện cùng nhau nhưng giải quyết các vấn đề khác nhau.

| Thành phần | Trả lời câu hỏi | Có bắt buộc đi cùng nhau không? |
| --- | --- | --- |
| **Data-Oriented Design** | Dữ liệu nên bố trí thế nào để xử lý workload thực tế? | Không; có thể dùng trong C# thuần và MonoBehaviour |
| **Unity Job System** | Phép tính có thể được schedule thành job và xử lý trên worker threads an toàn không? | Không bắt buộc dùng ECS; dùng `IJob`/`IJobParallelFor` được |
| **Burst Compiler** | Đoạn mã job/tính toán tương thích có thể được biên dịch thành mã máy tối ưu hơn không? | Không bắt buộc nhưng thường đáng thử với numeric workloads |
| **NativeArray và native containers** | Dữ liệu được job truy cập thế nào, ai quản lý bộ nhớ và quyền đọc/ghi? | Cần với nhiều mẫu Jobs; chọn container theo khả năng API |
| **ECS / Entities package** | Quản lý nhiều entity, component dữ liệu và systems theo cấu trúc hướng dữ liệu ra sao? | Là lựa chọn kiến trúc riêng; **không phải điều kiện** để dùng Jobs/Burst |

**ECS không đồng nghĩa Job System.** Một hệ thống ECS có thể chạy tuần tự; một `MonoBehaviour` có thể schedule job; Burst có thể được dùng cho những đường tính toán được hỗ trợ ngoài một phần mẫu Jobs, tùy package/API. Không nên di chuyển toàn bộ project sang Entities chỉ vì một bảng AI có vài trăm mục tiêu.

Trong Entities, component dữ liệu và archetype/chunks thay đổi cách lưu trữ, quản lý lifecycle và truy vấn. Đó là một **thay đổi kiến trúc lớn** so với prefab/MonoBehaviour cổ điển. Chi phí học, chuyển đổi tác vụ tương tác Unity API và pipeline authoring phải được đưa vào quyết định kỹ thuật.

### 2.1. Những workload thường đáng xem xét

**Có triển vọng:**

- Tính vị trí dự đoán, chuyển động thuần số học cho **nhiều** đối tượng không dùng lực physics của engine.
- Tính điểm mục tiêu, vùng ảnh hưởng, khoảng cách, avoidance hoặc các chỉ số AI độc lập trên hàng nghìn phần tử.
- Xử lý lưới/cell, thao tác dữ liệu terrain, cập nhật số lượng lớn trạng thái số học.
- Biến đổi/dọn lọc dữ liệu chunk lớn mà mỗi phần tử có thể xử lý tương đối độc lập.
- Bài toán có thể vectorize và ít đồng bộ với main thread, đặc biệt khi Burst mang lại lợi ích thực đo.

**Ít triển vọng hoặc cần thay mô hình trước:**

- 5–20 phần tử, phép tính mỗi phần tử vài phép cộng.
- Logic thường xuyên gọi `Transform`, `Animator`, `AudioSource`, `GameObject`, `GetComponent` hoặc API UI.
- Một chuỗi logic phụ thuộc chặt chẽ vào kết quả của phần tử trước; không có chiến lược chia đoạn an toàn.
- Mọi phần tử phải thêm/xóa/đổi cấu trúc dữ liệu trong cùng vòng xử lý phức tạp.
- Một tác vụ vốn bị **GPU-bound**, I/O-bound hoặc chờ asset/network; song song hóa CPU không giải quyết điểm nghẽn đó.
- Công việc nhỏ phải gọi `Schedule()` rồi `Complete()` ngay, chi phí scheduling/synchronization có thể lớn hơn tính toán.

## 3. Điều kiện để một phép tính chạy song song an toàn

Một công việc phù hợp với `IJobParallelFor` thường có dạng:

```text
for index = 0 .. N-1:
    result[index] = F(inputs[index], readonlyConfig)
```

Mỗi lượt xử lý cần có **input rõ, output rõ và không phụ thuộc kết quả chưa hoàn tất của lượt khác**. Ví dụ tính khoảng cách bình phương cho mỗi agent là tốt:

```text
distSq[i] = lengthSq(position[i] - playerPosition)
```

Một ví dụ nguy hiểm là mọi worker cùng ghi `totalDamage += amount` vào một biến chung mà không có cơ chế reduction/atomic phù hợp: đó là **data race**. Job System có các giới hạn safety cho container và quyền ghi; không vô hiệu hóa safety chỉ để compiler chấp nhận thiết kế đang có race.

### 3.1. Phân chia công việc và chi phí điều phối

Để schedule, Unity phải tạo job metadata, ghi dependency, phân phối workload cho worker threads và đồng bộ khi cần đọc kết quả. Với `IJobParallelFor`, tham số batch size quyết định mức chia việc; kích thước phù hợp phụ thuộc số phần tử và thời gian mỗi phần tử.

- **Batch quá nhỏ:** nhiều overhead chia việc/schedule, mỗi batch ít phép tính.
- **Batch quá lớn:** ít work-stealing/cân bằng, worker có thể chờ nhau khi độ nặng giữa phần tử khác nhau.
- **Số lượng job quá nhiều:** nhiều job bé có thể kém một job lớn xử lý cùng dữ liệu.
- **Complete ngay sau Schedule:** main thread có thể chờ; vẫn có song song, nhưng không tận dụng được việc main thread xử lý công việc **độc lập** trong thời gian job chạy.

Hãy đo batch size qua Unity Profiler và Player build; không chọn `64` hoặc `128` làm “giá trị tốt nhất” chung cho mọi ứng dụng.

### 3.2. Dependency chain và quyền truy cập

```text
Job A: Cập nhật vị trí ──► Job B: Tính khoảng cách ──► Main thread: áp kết quả
               handle A              handle B             Complete(B)
```

Nếu Job B **đọc dữ liệu** vừa được Job A ghi, phải khai báo dependency của B từ `JobHandle` của A. `Complete` handle cuối để bảo đảm các job phụ thuộc đã xong trước khi đọc/ghi dữ liệu ấy trên main thread.

Với hai job **thực sự độc lập**, không cần ép chúng nối tiếp. Với job cùng ghi một container hoặc các vị trí chồng lấn, phải thiết kế lịch và quyền sở hữu đúng; không dựa vào “hầu như chạy lần lượt trong Editor”.

## 4. Quy tắc an toàn: main thread và native memory

### 4.1. UnityEngine API và managed objects

Trong một job dành cho worker, **không gọi tùy tiện**:

- `transform.position`, `GetComponent`, `GameObject.SetActive`, `Instantiate`, `Destroy`.
- `Animator.SetFloat`, `AudioSource.Play` hoặc chỉnh `TMP_Text`/UI Toolkit.
- `SceneManager.LoadScene`, `AssetDatabase` và các API không được tài liệu cho phép trong Job/Burst.
- Managed `List<T>`, `Dictionary<,>` hoặc callback/lambda chứa managed reference tùy tiện trong `IJobParallelFor` Burst.

Thay vì thế: **gather** dữ liệu thuần trên main thread khi cần → schedule phép tính bằng native containers → Complete ở thời điểm cần → **apply** kết quả về Transform/UI/physics theo API đúng thread.

Có API jobs chuyên dụng cho một số loại dữ liệu hoặc Transform (ví dụ `IJobParallelForTransform` và `TransformAccessArray` ở những phiên bản hỗ trợ), nhưng không được suy rộng rằng **mọi** Unity API đều trở nên thread-safe. Nếu dùng physics engine, cần kiểm tra API/bộ điều phối vật lý được thiết kế riêng; **không tự cập nhật Transform của Rigidbody động thay cho lực/tích phân physics**.

### 4.2. Cấp phát NativeArray và vòng đời

| Allocator | Tình huống thường dùng | Lưu ý |
| --- | --- | --- |
| `Allocator.Temp` | Dữ liệu cực ngắn ở phạm vi phù hợp | Không được mặc định dùng cho job chạy qua frame; kiểm tra giới hạn API/version |
| `Allocator.TempJob` | Dữ liệu sống ngắn qua job trong vài frame | Phải dispose đúng hạn theo quy tắc Unity (thường giới hạn bốn frame ở nhiều phiên bản) |
| `Allocator.Persistent` | Buffer cần tái sử dụng qua nhiều frame | Tốn chi phí cấp phát nhưng dùng lâu dài; phải Dispose đúng lifetime |

`NativeArray<T>` giữ dữ liệu trong vùng native và có cơ chế safety khi dùng với jobs. Nó **không phải managed array tự được GC giải phóng**; nếu quên `Dispose` có thể gây rò native memory. Trong project thực, phải quy định **một chủ sở hữu** cho buffer và thời điểm hủy, kể cả khi scene unload, component disable hoặc game dừng.

**Không Dispose khi job còn sử dụng dữ liệu.** Hoàn thành handle hoặc schedule việc dispose với dependency đúng cách; ví dụ đơn giản trong mục 5 gọi `Complete()` ngay trong `Update` nên `OnDisable` có thể dispose khi không còn job pending.

`[ReadOnly]` đánh dấu dữ liệu chỉ đọc trong job, giúp safety system hiểu việc truy cập. Với `IJobParallelFor`, mỗi `Execute(index)` nên ghi **ô kết quả của index đó**; viết sang index tùy ý có thể bị safety từ chối hoặc tạo data race. Không tắt safety restrictions để bỏ qua lỗi thiết kế.

## 5. Ví dụ: tính hàng loạt vị trí bằng IJobParallelFor

Ví dụ sau dùng prefab/`Transform[]` trong scene để người học thấy ranh giới **data compute** và **visual apply**. Nó không mô phỏng va chạm; chỉ minh họa chuyển động hình ảnh theo vận tốc hằng. Để chạy, project cần các package/tập assembly tương thích: **Unity Collections, Jobs, Mathematics và Burst** (cách cài/phiên bản tùy bản Unity).

### 5.1. Job thuần dữ liệu: AdvancePositionsJob.cs

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

[BurstCompile]
public struct AdvancePositionsJob : IJobParallelFor
{
    public NativeArray<float3> Positions;

    [ReadOnly]
    public NativeArray<float3> Velocities;

    public float DeltaTime;

    public void Execute(int index)
    {
        float3 position = Positions[index];
        float3 velocity = Velocities[index];

        // Mỗi index chỉ ghi vào đúng slot của nó.
        Positions[index] = position + velocity * DeltaTime;
    }
}
```

`Positions` được đọc và ghi, còn `Velocities` chỉ đọc. Mỗi index hoạt động độc lập, không gọi `Transform` hoặc `GameObject`, không tạo mảng tạm. Burst có cơ hội tối ưu phép toán trên `float3` nếu package, nền tảng và chế độ biên dịch tương thích.

### 5.2. Bridge MonoBehaviour: BatchPositionDemo.cs

```csharp
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;

public sealed class BatchPositionDemo : MonoBehaviour
{
    [SerializeField] private Transform[] agents;
    [SerializeField] private Vector3 constantVelocity =
        new Vector3(0f, 0f, 2f);

    // Tùy chọn để so cùng phép tính trong test.
    [SerializeField] private bool useParallelJob = true;
    [SerializeField, Min(1)] private int batchSize = 64;

    private NativeArray<float3> positions;
    private NativeArray<float3> velocities;
    private bool initialized;

    private void OnEnable()
    {
        if (agents == null || agents.Length == 0)
        {
            Debug.LogError("Chưa gán danh sách agents.", this);
            enabled = false;
            return;
        }

        positions = new NativeArray<float3>(
            agents.Length, Allocator.Persistent);
        velocities = new NativeArray<float3>(
            agents.Length, Allocator.Persistent);

        float3 velocity = new float3(
            constantVelocity.x,
            constantVelocity.y,
            constantVelocity.z);

        for (int i = 0; i < agents.Length; i++)
        {
            if (agents[i] == null)
            {
                Debug.LogError("Agent Transform bị thiếu.", this);
                enabled = false; // OnDisable sẽ Dispose.
                return;
            }

            Vector3 p = agents[i].position;
            positions[i] = new float3(p.x, p.y, p.z);
            velocities[i] = velocity;
        }

        initialized = true;
    }

    private void Update()
    {
        if (!initialized) return;

        float dt = Time.deltaTime;

        if (useParallelJob)
        {
            var job = new AdvancePositionsJob
            {
                Positions = positions,
                Velocities = velocities,
                DeltaTime = dt
            };

            JobHandle handle = job.Schedule(
                positions.Length, Mathf.Max(1, batchSize));
            handle.Complete();
        }
        else
        {
            // Đường đối chứng: cùng dữ liệu, cùng phép cộng.
            for (int i = 0; i < positions.Length; i++)
            {
                positions[i] =
                    positions[i] + velocities[i] * dt;
            }
        }

        // Tương tác UnityEngine phải ở main thread.
        for (int i = 0; i < agents.Length; i++)
        {
            if (agents[i] == null)
                continue;

            float3 p = positions[i];
            agents[i].position = new Vector3(p.x, p.y, p.z);
        }
    }

    private void OnDisable()
    {
        initialized = false;

        // Job đã Complete trong Update; không còn handle pending.
        if (positions.IsCreated) positions.Dispose();
        if (velocities.IsCreated) velocities.Dispose();
    }
}
```

**Lắp trong Editor:** tạo GameObject điều phối, gắn `BatchPositionDemo`, gán một mảng các `Transform` của object không sử dụng `Rigidbody` động; đặt velocity và chọn `useParallelJob`. Tạo các kịch bản với 20, 200, 2.000 và 10.000 đối tượng (tùy thiết bị chịu được) để đo. **Đừng tự tạo 10.000 GameObject trong đúng frame đang benchmark**; nếu cần spawn dữ liệu test, chuẩn bị trước rồi warm-up.

**Giới hạn của ví dụ:**

1. Công việc trong `Execute` chỉ có vài phép cộng/nhân, nên **job có thể chậm hơn** vòng `for` ở số lượng nhỏ vì schedule/Complete overhead.
2. Việc ghi `Transform.position` cho tất cả agents vẫn thực hiện trên **main thread** và có thể là nút thắt chính. Cắt chi phí tính toán không làm biến mất chi phí áp vị trí.
3. `Complete()` ngay sau `Schedule()` khiến main thread chờ kết quả; nếu có công việc độc lập, có thể schedule sớm rồi Complete muộn hơn, miễn là không truy cập buffer xung đột trong khoảng đó.
4. Dữ liệu `positions` là nguồn trạng thái duy nhất của ví dụ sau khi khởi tạo. Nếu teleport một object ở scene từ hệ thống khác, phải đồng bộ trạng thái đúng cách; không để các nguồn ghi cạnh tranh.
5. Thay đổi số phần tử trong `agents` khi chạy đòi **tái tạo/cập nhật buffers và ánh xạ index** có kiểm soát. Không kéo dài mảng Inspector mà mặc định NativeArray đổi kích thước.
6. Dùng `Update/Time.deltaTime` cho chuyển động hiển thị, không phải phép tích phân vật lý quyết định collision/deterministic simulation. Với `Rigidbody`, hãy giữ quyền sở hữu bước mô phỏng cho hệ thống vật lý.
7. So sánh Burst job với vòng C# chạy trên main thread là **so hai đường biên dịch và hai cách điều phối**. Nếu muốn tách lợi ích Burst khỏi song song, đo thêm các biến thể có thể cấu hình phù hợp (`IJob`/đường Burst tuần tự khi được hỗ trợ), và ghi rõ điều kiện.

Một cách cải thiện ở dự án lớn là để dữ liệu position/velocity phục vụ logic simulation liên tục trong native arrays, **giảm số lần gather/apply** thay vì kéo toàn bộ Transform qua lại mỗi frame. Renderer hoặc ECS có thể tiêu thụ dữ liệu theo pipeline khác, nhưng đó là quyết định kiến trúc riêng, không phải một lệnh Job tự động tối ưu.

## 6. Cách đọc Job System trên Unity Profiler

Dùng **Profiler → CPU Usage → Timeline** để xem main thread và worker threads, các vùng schedule, thực thi job, Complete/waits, cùng marker của phần gameplay. Có thể kết hợp Rendering, Physics và Memory để xem nút thắt có chuyển chỗ hay không. Trong phiên bản Unity có công cụ/visualization Jobs hoặc Burst phù hợp, xem dependency và thời gian worker nếu có trong phiên bản đang dùng; không kết luận Job “không chạy” chỉ vì marker không hiển thị ở nơi đang nhìn.

Một phép đo hợp lệ cần xác định:

- **Workload thực:** N phần tử, phép toán mỗi phần tử, tần suất gọi và độ biến thiên giữa agents.
- **Thời gian tuần tự:** tổng thời gian compute, gather data và apply Transform.
- **Thời gian Jobs:** schedule + thời gian chờ `Complete` + compute job, phân biệt chúng với phần main-thread gather/apply.
- **Tài nguyên:** lượng NativeArray memory, allocator, lifecycle, managed GC Alloc và native memory.
- **Chất lượng gameplay:** vị trí, AI/hit detection sau update, tính nhất quán qua scene load/respawn.
- **Hiệu năng tổng:** p50/p95 frame time, CPU và GPU, trên **Player build cùng thiết bị**.

**Không cộng máy móc thời gian của mọi worker** để gọi đó là wall time. Nếu hai worker chạy mỗi người 2 ms song song, tổng CPU work có thể 4 ms nhưng thời gian chờ thực có thể gần 2 ms cộng overhead/đồng bộ. Dữ liệu Timeline phải được đọc theo luồng và dependency.

### 6.1. Chi phí gather và apply có thể nuốt lợi ích

```text
Frame A: Main-thread gather → Schedule → Complete → Main-thread apply
              1,5 ms         0,2 ms + 0,9 ms       2,0 ms

Frame B: Main-thread gather → For-loop compute → Main-thread apply
              1,5 ms             2,6 ms                 2,0 ms
```

Theo phép đo giả định này, `A = 1,5 + 0,2 + 0,9 + 2,0 = 4,6 ms`; `B = 1,5 + 2,6 + 2,0 = 6,1 ms`. Job tiết kiệm **1,5 ms** trong tác vụ ấy, nhưng gather+apply vẫn **3,5 ms**. Không được suy từ tiết kiệm 1,5 ms của hệ thống này rằng frame tổng chắc chắn giảm đúng 1,5 ms: có thể đang GPU-bound, bị frame cap hoặc có công việc khác chồng lấp.

Nếu tác vụ chỉ 100 phần tử và compute tuần tự 0,04 ms nhưng schedule+Complete 0,18 ms, cách tuần tự có thể tốt hơn. **Ngưỡng hòa vốn là số liệu của từng workload và thiết bị**, không có một con số N cố định áp dụng cho tất cả.

### 6.2. Kiểm tra Burst có thực sự hoạt động

Bài test nên ghi rõ:

1. Package Burst có được cài và enabled trong cấu hình đang đo không?
2. Phần `Execute` có dùng kiểu/đoạn mã tương thích Burst, không chứa managed object hoặc UnityEngine API?
3. Development/Release và Editor/Player có cùng mức tối ưu thích hợp không? Burst AOT có thể khác Editor JIT trong cách build.
4. Thông tin về Burst/job execution trong công cụ phiên bản đó có xác nhận đường biên dịch mong muốn không?
5. Nếu tắt/bật Burst cho phép thử riêng, **có giữ cùng workload** và so CPU/frame time trên cùng platform không?

Không nói rằng gắn `[BurstCompile]` tự động tăng tốc mọi đoạn C#. Burst đặc biệt có lợi cho những phép toán phù hợp; hiệu quả phải được đo và xem cả overhead/bottleneck ngoài job.

## 7. Khi nào không nên song song hóa?

Dùng bảng đánh giá trước khi triển khai:

| Câu hỏi | Nếu câu trả lời là… | Quyết định phù hợp |
| --- | --- | --- |
| Có hàng nghìn phần tử với phép toán giống nhau? | Không, chỉ một vài menu/NPC | Giữ C# tuần tự và logic rõ ràng |
| Một phần tử có thể xử lý mà không ghi chung dữ liệu với phần tử khác? | Có | Thử `IJobParallelFor` |
| Phần lớn thời gian là `Transform`, `Animator` hoặc UI? | Có | Tối ưu gather/apply hoặc thiết kế engine interaction trước |
| Dữ liệu có thể giữ ở dạng compact/native nhiều frame? | Có | DOD/Jobs có thêm cơ hội mang lại lợi ích |
| Cần kết quả ngay ở từng dòng logic gameplay? | Có, phụ thuộc liên tục | Xem thuật toán tuần tự, chia phase hoặc thiết kế dependency rõ |
| Phải tạo/despawn hàng loạt trong quá trình tính? | Có | Tách phase thay đổi cấu trúc và phase tính toán; không tự ghi chung collections |
| CPU đang là nút thắt từ Profiler? | Không; GPU hoặc I/O đang giới hạn | Không ưu tiên Jobs chỉ vì “nhiều object” |
| Đội có đủ khả năng kiểm tra race/lifetime và quản trị package? | Chưa | Bắt đầu với tối ưu loop/data đơn giản trước, test nhỏ |

**Ví dụ quyết định:** một game platformer 2D có 12 enemy và vài projectile thường không cần ECS. Tối ưu lại những truy vấn `GetComponent` lặp, tránh `Instantiate/Destroy` quá nhiều hoặc sửa collision matrix có thể đủ. Trong game RTS với 20.000 unit và hàng nghìn phép cập nhật số học độc lập, DOD + Jobs/Burst đáng thử nghiệm nhiều hơn.

### 7.1. Đúng dữ liệu quan trọng hơn nhiều thread

DOD có thể đem lại lợi ích ngay cả khi tính tuần tự:

- **Giảm traversal:** thay vì mỗi agent đọc nhiều managed component rời rạc, một system duyệt một array compact.
- **Giảm dữ liệu không cần thiết:** một phép tính chỉ đọc các field thực sự dùng.
- **Giảm allocation tạm:** tái sử dụng `NativeArray` hoặc buffer managed phù hợp.
- **Tách thời điểm tính toán:** AI target scan không nhất thiết chạy 60 lần/giây nếu gameplay chấp nhận cadence thấp hơn.
- **Dễ benchmark:** cùng dữ liệu và loop nên có thể so serial với Jobs mà không đổi quy tắc gameplay.

Nhưng cách lưu trữ cũng phát sinh **chi phí ánh xạ và cập nhật**: khi entity bị xóa, dữ liệu phải compact/đánh dấu và những reference từ UI/physics/animation phải được đồng bộ. Không nên tái thiết kế cả game chỉ để tăng cache locality trên một danh sách 30 phần tử.

## 8. Những lỗi thường gặp khi dùng Jobs

| Hiện tượng | Nguyên nhân có thể có | Hướng xử lý |
| --- | --- | --- |
| Job báo lỗi safety khi cùng truy cập một NativeArray | Main thread hoặc job khác đang đọc/ghi trước khi dependency hoàn thành | Đặt đúng `JobHandle`/`Complete` và single-writer |
| Kết quả lúc đúng lúc sai | Data race, index mapping sai, output chưa hoàn tất | Tách read-only/write-only, test từng index và lifecycle |
| Burst báo không hỗ trợ managed type | Job có `string`/managed object/`List<T>` hoặc callback | Chuyển dữ liệu sang kiểu blittable/unmanaged và native containers |
| Frame chậm hơn dù có nhiều worker | Job quá nhỏ, batch không hợp lý, Complete quá sớm | Profile schedule/Complete; so đường tuần tự |
| Leak native memory | `NativeArray` Persistent không được Dispose hoặc job lỗi nửa chừng | Một chủ sở hữu rõ, Dispose ở lifecycle an toàn |
| App lỗi sau scene unload | Job còn pending nhưng container/GameObject đã hủy | Hoàn thành/hủy theo chính sách trước khi giải phóng; không dùng scene refs trong job |
| Tính xong nhưng FPS không tăng | Bottleneck ở Transform apply, GPU, VSync, GC nơi khác | Đo frame timeline và những module liên quan |
| Sai chuyển động của Rigidbody | Viết trực tiếp vị trí visual thay cho physics | Đưa kết quả về hệ thống physics qua API/thời điểm được hỗ trợ |
| Hai agent nhận nhầm velocity | Xóa/reorder array mà quên ánh xạ index | Dùng ID/generation và cập nhật mọi buffer đồng bộ |
| Kết quả khác giữa thiết bị | Floating-point/order, Burst/architecture hoặc code race | Kiểm tra độ chính xác, test đa thiết bị, đừng dựa thứ tự thực thi |
| Test chỉ chạy trong Editor | Khác backend, thread count, Burst AOT và thiết bị | Profile Development Player cùng Release khi cần |

**Tính tất định:** xử lý song song không bảo đảm thứ tự thực thi giữa các index, nhưng kết quả số học độc lập theo index có thể ổn định về mặt logic. Khi tổng hợp số floating-point theo thứ tự khác nhau, sai khác làm tròn có thể xuất hiện; nếu game mạng yêu cầu deterministic simulation, phải có **quy tắc toán học và kiến trúc riêng**, không tự giả định Jobs/Burst bảo đảm kết quả bit-for-bit giống mọi nền tảng.

## 9. Bài thực hành: chọn tuần tự hay song song?

### 9.1. Dữ kiện

Bạn làm game Unity 3D `Colony`. Mỗi frame cần cập nhật vị trí dự đoán thuần số học cho nhiều drone, sau đó cập nhật `Transform` để hiển thị. **Không có Rigidbody/collision trong phép tính này**. Thiết bị đích là một Android tầm trung. Bảng sau là **số liệu giả định** từ Development Player, đã warm-up, chưa kể GPU:

| Số drone | Compute tuần tự | Compute job + schedule/Complete | Áp Transform trên main thread |
| --- | ---: | ---: | ---: |
| 100 | 0,06 ms | 0,22 ms | 0,04 ms |
| 2.000 | 1,10 ms | 0,78 ms | 0,80 ms |
| 10.000 | 5,00 ms | 1,90 ms | 3,50 ms |

Các cột compute đo cùng phép toán với dữ liệu đã chuẩn bị trong native buffers; không tính chi phí tạo object hoặc bố trí data ban đầu. Trong dự án thật phải đo thêm gather, allocation và các hệ thống khác. Mục tiêu sản phẩm là **60 FPS**, tức khoảng **16,67 ms/frame**.

**Yêu cầu:**

1. Giải thích điểm khác giữa **tổ chức dữ liệu hướng dữ liệu** và **chạy nhiều thread**. Liệu 100 drone có buộc phải dùng Jobs không?
2. Tính tổng chi phí compute + apply Transform của đường tuần tự và Jobs ở từng N; phương án nào nhanh hơn theo bảng?
3. Với 10.000 drone, tính số ms tiết kiệm và phần trăm giảm của riêng hai bước trên. Có thể khẳng định toàn game đạt 60 FPS chưa?
4. Vì sao `Schedule()` rồi `Complete()` ngay sau đó có thể giảm lợi ích? Nêu một cách bố trí công việc khác nếu main thread có tác vụ độc lập.
5. Nếu dữ liệu `NativeArray` được giữ qua scene load, ai phải `Dispose` và khi nào? Điều gì xảy ra nếu job vẫn ghi vào buffer lúc Dispose?
6. Một dev cho job gọi `transform.position = ...` và `Animator.SetFloat(...)`. Hãy giải thích vấn đề và đề xuất luồng gather/compute/apply.
7. Thiết kế ít nhất bốn phép thử regression, gồm index mapping sau despawn, batch size, Burst và build thiết bị đích.

### 9.2. Tự đối chiếu

**Câu 1.** DOD tổ chức dữ liệu theo cách truy cập và workload; song song hóa phân công phép tính cho nhiều worker. 100 drone có compute tuần tự rất nhỏ nên dùng Jobs **không bắt buộc**, thậm chí có thể chậm hơn vì overhead.

**Câu 2.** N = 100: tuần tự `0,06 + 0,04 = 0,10 ms`, Jobs `0,22 + 0,04 = 0,26 ms` → tuần tự tốt hơn. N = 2.000: tuần tự `1,10 + 0,80 = 1,90 ms`, Jobs `0,78 + 0,80 = 1,58 ms` → Jobs nhanh hơn `0,32 ms`. N = 10.000: tuần tự `5,00 + 3,50 = 8,50 ms`, Jobs `1,90 + 3,50 = 5,40 ms` → Jobs nhanh hơn `3,10 ms`.

**Câu 3.** Ở N = 10.000, giảm `8,50 - 5,40 = 3,10 ms`, tức `3,10 / 8,50 ≈ 36,5%` của **riêng hệ thống được đo**. Không thể tuyên bố toàn game đạt 60 FPS, vì còn renderer, AI, physics, UI, audio, GPU và frame pacing.

**Câu 4.** `Complete` ngay có thể khiến main thread chờ, không tận dụng thời gian worker chạy. Có thể `Schedule` sớm, cho main thread xử lý UI/input/logic **không đọc/ghi cùng buffer** rồi `Complete` ngay trước khi cần áp kết quả. Nếu không thể tách dependency, phép đo mới cho biết có đáng làm không.

**Câu 5.** Component/system sở hữu `NativeArray` phải bảo đảm mọi job sử dụng nó đã hoàn tất trước khi `Dispose` (hoặc có đường dispose có dependency đúng); có thể cleanup ở `OnDisable/OnDestroy` tùy thiết kế. Dispose khi job còn truy cập gây lỗi safety/invalid memory và có thể làm ứng dụng hỏng trong môi trường ít kiểm tra.

**Câu 6.** `Transform` và `Animator` là UnityEngine API, không được tự ý truy cập trong `IJobParallelFor` trên worker. Main thread chuẩn bị dữ liệu cần thiết → job xử lý `NativeArray` → Complete → main thread dùng kết quả để điều khiển Transform/Animator đúng lifetime. Không dùng điều này để thay API physics của Rigidbody động.

**Câu 7.** Ví dụ: (a) so kết quả 100/2.000/10.000 drone với vòng lặp chuẩn; (b) despawn/reorder bảo đảm vị trí và velocity cùng ID; (c) chạy nhiều batch sizes để xem schedule overhead và correctness; (d) so Burst enabled/disabled trên Player; (e) scene unload khi job pending không để native memory leak; (f) kiểm tra p50/p95/CPU Timeline trên Android đích và các backend hỗ trợ.

### 9.3. Tiêu chí hoàn thành

- Phân biệt được DOD, Unity Job System, Burst và ECS/Entities theo trách nhiệm thật.
- Nhận diện workload có tính **độc lập theo phần tử**, đủ lớn và ít truy cập UnityEngine API để thử song song.
- Biết lựa chọn AoS/SoA và quản lý **index mapping** khi spawn/despawn.
- Viết được job cơ bản sử dụng `NativeArray` và `IJobParallelFor`, hiểu `Schedule`, `JobHandle`, `Complete` và `Dispose`.
- Đọc Profiler Timeline/CPU/GC, so cùng phép tính giữa đường tuần tự và Jobs trên Player build.
- Không để tối ưu CPU phá vỡ gameplay, physics, frame pacing hoặc tăng native memory vô kiểm soát.

**Kết quả cần đạt:** người học biết đánh giá mô hình hướng dữ liệu trong Unity, lựa chọn cấu trúc dữ liệu và phạm vi tác vụ thích hợp, xác định khi nào nên dùng Jobs/Burst để xử lý song song, và kiểm chứng bằng thí nghiệm có số liệu, lifecycle an toàn cùng điều kiện phần cứng đích thay vì giả định xử lý đa luồng luôn nhanh hơn.
