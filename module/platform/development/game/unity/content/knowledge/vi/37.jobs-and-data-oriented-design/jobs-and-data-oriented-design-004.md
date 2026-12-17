# Lập lịch job, kết nối JobHandle và tránh chờ không cần thiết trong Unity

> **Chương:** Jobs và dữ liệu  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity với scene, GameObject và prefab, hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **`Schedule`, `JobHandle`, `IsCompleted` và `Complete`** trong Unity C# Job System.
2. Vẽ **đồ thị phụ thuộc (DAG)** của các công việc, nối handle bằng tham số dependency hoặc `JobHandle.CombineDependencies` để chạy song song những nhánh thật sự độc lập.
3. Tránh **đợi quá sớm trên Main Thread**, để CPU thực hiện gameplay/render preparation độc lập trong khi job được xử lý.
4. Dùng `IJob`, `IJobParallelFor` và `NativeArray` đúng ranh giới dữ liệu, biết khi nào `Allocator.Persistent`, `TempJob` hoặc `Temp` phù hợp.
5. Xây ví dụ nhiều job xử lý dữ liệu AI thuần: **tính khoảng cách → điểm tiếp cận**, chạy nhánh **độ nguy hiểm từ HP** độc lập, rồi **hợp nhất điểm**.
6. Thiết kế **producer ở frame N, consumer ở frame N+1 hoặc muộn hơn**; chỉ đọc kết quả sau `Complete`, quản lý hủy/scene unload và độ trễ dữ liệu.
7. Dùng CPU Profiler/Timeline/marker, so thời gian schedule/job/wait và đo A/B trên PC/Android; không suy hiệu quả chỉ từ số luồng.

## 1. Vì sao job không tự làm game nhanh hơn?

Hãy hình dung một game Unity có **8.000 NPC**; mỗi vòng chiến đấu cần đánh giá độ gần người chơi, HP và một điểm đe dọa để AI chọn mục tiêu. Một vòng `foreach` trên Main Thread có thể làm khung hình quá lâu khi số NPC tăng. C# Job System cho phép tổ chức **phép tính dữ liệu thuần** thành công việc được Unity điều phối trên worker threads; nếu phù hợp, Burst có thể tối ưu phần tính số học.

Nhưng việc tạo job, chuyển/cấp phát dữ liệu, phụ thuộc dữ liệu, đồng bộ, đọc kết quả và áp vào GameObject **đều có chi phí**. Viết:

```csharp
JobHandle handle = job.Schedule();
handle.Complete(); // đợi ngay
```

không có nghĩa “công việc chạy nền nên miễn phí”. Main Thread có thể **phải chờ** job hoàn tất ngay tại dòng `Complete`. Với một việc rất nhỏ, chi phí lập lịch còn có thể lớn hơn phép tính.

**Kết luận mục tiêu:** tăng **mức chồng lấn công việc hữu ích**, không tối đa hóa số job. Chỉ tách job khi workload, dữ liệu và điểm tiêu thụ kết quả cho phép.

```text
Ví dụ kém chồng lấn:

Main: [Schedule A][------ Complete A chờ ------][Apply]
Job :             [------------ A ------------]

Ví dụ có chồng lấn:

Main: [Schedule A][input/UI/animation độc lập][Complete nếu đã xong][Apply]
Job :             [------------ A ------------]

Thực tế: JobHandle và scheduler tạo thứ tự/hàng đợi.
Không phải mọi Schedule lập tức tạo một thread mới.
```

### 1.1. Công việc nào nên cân nhắc đưa vào job?

| Công việc | Khả năng phù hợp | Điều kiện |
| --- | --- | --- |
| Tính khoảng cách/điểm ưu tiên từ mảng vị trí | **Tốt** | Input được snapshot, phép tính độc lập mỗi phần tử. |
| Phân tích nhiều ô grid/terrain cost | **Tốt** | Dùng mảng giá trị và partition rõ. |
| Lọc/biến đổi dữ liệu tạo VFX hoặc mesh | **Có thể** | Chỉ job phần toán, tạo/áp mesh trên thread được hỗ trợ. |
| Batch raycasts | **Có thể** qua `RaycastCommand` theo API | Dùng đúng job/safety API, bảo đảm thời điểm tiêu thụ kết quả. |
| `transform.position` của 8.000 GameObject | **Không trực tiếp trong job tùy ý** | Snapshot trên Main Thread hoặc dùng API Transform job được Unity cung cấp có hợp đồng riêng. |
| `Instantiate` prefab, gọi `GameObject.SetActive` | **Không** trong job thông thường | Thuộc vòng đời Unity object/Main Thread. |
| UI layout, AudioSource, Animator state | **Không trực tiếp** | Có thể job phần tính điểm/giá trị, apply ở Main Thread. |
| Một phép toán chỉ vài chục phần tử | **Thường không đáng** | Overhead schedule/Complete và copy có thể lớn hơn lợi ích. |

**Coroutine khác Job System:** coroutine với `yield return null` chia công việc sang các frame **nhưng thân coroutine vẫn chạy trên Main Thread**. Job System có worker scheduling cho dữ liệu phù hợp, còn `Task.Run` là cơ chế .NET khác với các hạn chế runtime/platform riêng. Không trộn ba cơ chế như thể chúng có cùng thread-safety và lịch thực thi.

## 2. Hiểu bốn bước: Schedule, chạy, Complete và sử dụng

Một job thường được viết bằng struct triển khai `IJob` hoặc `IJobParallelFor`:

1. **Chuẩn bị:** chụp những dữ liệu cần thiết thành `NativeArray`, không chuyển trực tiếp GameObject/Transform vào `Execute` thông thường.
2. **Schedule:** đưa việc vào hệ lập lịch, nhận `JobHandle`. Có thể truyền handle công việc tiền nhiệm để khai báo phụ thuộc.
3. **Chờ/tận dụng thời gian:** Main Thread tiếp tục việc **không phụ thuộc kết quả**; worker xử lý khi scheduler thực thi job.
4. **Complete:** tại điểm dữ liệu phải được dùng/giải phóng, gọi `Complete` trên handle cuối để xác lập hoàn thành phụ thuộc và quyền truy cập an toàn.

| API | Chức năng | Sai lầm hay gặp |
| --- | --- | --- |
| `job.Schedule()` | Lập lịch `IJob`, trả `JobHandle`. | Nghĩ job hoàn tất ngay hoặc mỗi job có thread riêng. |
| `job.Schedule(length, batchSize, dependency)` | Chia `IJobParallelFor` thành các batch, khai báo dependency. | Batch size = 1 cho việc rất rẻ, overhead tăng. |
| `JobHandle.CombineDependencies(a,b)` | Tạo handle phụ thuộc vào **cả** a và b. | Chỉ đợi a dù job hợp nhất còn đọc dữ liệu của b. |
| `handle.IsCompleted` | Kiểm tra trạng thái hoàn tất mà không chờ. | Dùng nó thay `Complete` rồi đọc NativeArray. |
| `handle.Complete()` | Chờ nếu cần và hoàn tất việc đồng bộ/quyền truy cập theo safety rules. | Gọi ngay sau Schedule ở hot path mà không có việc độc lập. |
| `JobHandle.ScheduleBatchedJobs()` | Yêu cầu flush các batch job đã schedule. | Gọi sau mỗi job nhỏ gây chi phí thừa. |

**Lưu ý quan trọng:** `IsCompleted == true` **không thay thế `Complete`**. Khi job đã hoàn thành vật lý, code gọi `Complete` vẫn cần thiết để bảo đảm hợp đồng an toàn và giải phóng thông tin/ownership trong Job System trước khi Main Thread đọc dữ liệu hoặc dispose NativeContainers.

### 2.1. JobHandle mô tả completion, không chứa kết quả

`JobHandle` không phải `Task<SomeResult>`. Nó đại diện một công việc/chuỗi công việc để **kiểm tra hoặc chờ**. Kết quả nằm trong vùng nhớ như `NativeArray`/`NativeList` đã cấp phát với lifecycle phù hợp; đó cũng là lý do quyền **read/write** phải được tổ chức bằng dependency.

**Không đưa handle ra khỏi phạm vi owner mà không quản lý:** nếu MonoBehaviour bị hủy trong khi job còn dùng array, việc dispose array trước khi `Complete` có thể gây safety exception hoặc truy cập vùng nhớ không hợp lệ trong build có ít checks hơn.

### 2.2. Schedule không bảo đảm job bắt đầu ngay

Unity có thể **gom các job đã lên lịch** thành batch. `Complete` có thể làm flush và chờ; nếu muốn job tiến hành trong khi Main Thread làm việc độc lập qua frame, có thể gọi `JobHandle.ScheduleBatchedJobs()` **một lần sau khi schedule một nhóm đủ lớn**. API này có chi phí; không nên flush riêng sau từng job. Cơ chế tự flush cũng phụ thuộc điểm đồng bộ và Unity version.

Trong ví dụ producer/consumer phía sau, ta **schedule cả đồ thị**, sau đó flush **một lần**, rồi chờ tới frame kế tiếp để quan sát `IsCompleted`. Điều đó phù hợp với mục đích **không chờ ngay**.

## 3. Thiết kế đồ thị phụ thuộc (DAG) trước khi code

Hai job có thể chạy độc lập **chỉ khi không có quan hệ đọc/ghi xung đột** và không cần kết quả của nhau. Giả sử muốn tính:

- **A — Distances:** từ mảng Position tính khoảng cách bình phương tới player.
- **B — Proximity:** từ A tính điểm gần player (0..1).
- **C — Health urgency:** từ mảng HP normalized tính điểm ưu tiên khi thấp máu.
- **D — Final score:** kết hợp B và C.

```text
          Positions[]                 Health01[]
               |                          |
               v                          v
         A: Distances             C: HealthUrgency
               |                          |
               v                          |
         B: Proximity                     |
               |                          |
               +------------+-------------+
                            |
                 CombineDependencies(B,C)
                            |
                            v
                     D: FinalScore
                            |
                          Handle D
                            |
             Consumer Complete rồi đọc output
```

Đồ thị này **không có chu trình**, vì nếu A đợi B trong khi B đợi A sẽ không có thứ tự thực thi hợp lệ. Job System dùng các **handles phụ thuộc** để thiết lập thứ tự công việc; việc nối handle không tương đương copy dữ liệu.

### 3.1. Lịch đúng

```csharp
JobHandle a = new DistanceJob { /* ... */ }
    .Schedule(count, batchSize);

JobHandle b = new ProximityJob { /* ... */ }
    .Schedule(count, batchSize, a); // B phải chờ A

JobHandle c = new HealthUrgencyJob { /* ... */ }
    .Schedule(count, batchSize); // C độc lập A/B

JobHandle both = JobHandle.CombineDependencies(b, c);
JobHandle d = new FinalScoreJob { /* ... */ }
    .Schedule(count, batchSize, both);

// Consumer cần Complete(d), không chỉ Complete(b).
```

**Vì sao không đợi ngay mỗi nhánh?** Nếu sau `a.Schedule` gọi `a.Complete`, rồi `b.Schedule/Complete`, rồi `c.Schedule/Complete`, ta ép ba pha thành gần như tuần tự. Thay vào đó, `C` có thể chạy khi `B` chờ `A`, còn `D` tự đợi cả B và C theo dependency, không phải Main Thread chủ động chờ từng bước.

### 3.2. Đọc/ghi: điều kiện song song quan trọng hơn thứ tự code

| Job | Read | Write | Dependency |
| --- | --- | --- | --- |
| **A** | `positions` | `distSq` | Không |
| **B** | `distSq` | `proximity` | **A** |
| **C** | `health01` | `healthUrgency` | Không |
| **D** | `proximity`, `healthUrgency` | `finalScores` | **B và C** |

Nếu B đọc `distSq` trước khi A ghi xong, kết quả có thể sai và **Unity safety system** thường phát hiện xung đột trên NativeContainers ở những cấu hình có safety checks. Không chữa bằng cách tắt safety checks. Cần khai báo dependency đúng.

**Hai job cùng ghi vào một NativeArray** dù “chắc chắn mỗi job sửa nửa mảng” vẫn phải tôn trọng hợp đồng safety và ownership. Hãy dùng phân vùng/NativeSlice hoặc output riêng có thiết kế rõ, rồi ghép hợp lệ; không tự ý thêm `[NativeDisableParallelForRestriction]` để lách cảnh báo.

## 4. NativeArray: dữ liệu có chủ, thời gian sống có giới hạn

`NativeArray<T>` là vùng chứa dữ liệu kiểu giá trị, phù hợp chia sẻ với Job System theo các safety rules. Nó **không phải** array C# được GC quản lý như `float[]`. Khi dùng native memory, trách nhiệm cấp phát và giải phóng thuộc code của bạn.

| Allocator | Phạm vi thường dùng | Lưu ý |
| --- | --- | --- |
| `Allocator.Temp` | Thao tác cực ngắn, thường trong một frame trên thread phù hợp. | Không dùng như buffer lâu dài cho job bất đồng bộ qua frame. |
| `Allocator.TempJob` | Job ngắn hạn, được kỳ vọng giải phóng trong khoảng vài frame. | Theo cảnh báo/tài liệu Unity, phải dispose trong giới hạn vòng đời (thường 4 frame); không giữ chờ không xác định. |
| `Allocator.Persistent` | Vùng nhớ tái sử dụng qua nhiều frame/scene có owner rõ. | Cấp phát tốn hơn; phải `Dispose` khi không còn job sử dụng. |

**Chọn Allocator theo lifetime thực tế**, không theo tên “job nên luôn dùng TempJob”. Ví dụ controller giữ các buffer qua nhiều vòng tính và tiêu thụ kết quả muộn nên chọn **Persistent**, tạo một lần trong `OnEnable` và giải phóng sau `Complete` trong `OnDisable`.

### 4.1. Các quy tắc sở hữu dữ liệu

1. **Một owner** chịu trách nhiệm `Dispose` của mỗi NativeContainer.
2. Không dispose khi còn job dùng container. Trước khi dispose cần hoàn thành mọi handle có phụ thuộc tới vùng nhớ, hoặc dùng disposal scheduling API đúng hợp đồng.
3. Đánh dấu `[ReadOnly]` đối với input chỉ đọc để safety system hiểu quyền truy cập, cho phép lịch tối ưu hơn khi không xung đột.
4. Không sửa từ Main Thread một NativeArray đang bị job đọc/ghi chưa Complete, kể cả "chỉ sửa một phần tử".
5. Khi dùng nhiều producer/consumer, giữ **handle cuối** bao phủ toàn bộ dependency; không chỉ giữ handle của nhánh cuối được viết trong mã.
6. Tránh tạo/Dispose nhiều NativeArray tạm cho vài phần tử mỗi frame; đo overhead cấp phát.
7. Khi scene/level thay đổi, **đánh dấu kết quả cũ vô hiệu** theo generation/owner, không áp output của frame trước lên NPC đã bị despawn.

### 4.2. AoS và SoA: nền tảng của Data-Oriented Design

Hai cách lưu dữ liệu của cùng nhóm AI:

```text
Array of Structures (AoS):
Agent0 {Position, Health, Speed, Faction}
Agent1 {Position, Health, Speed, Faction}
...

Structure of Arrays (SoA):
Positions[] = [P0,P1,P2,...]
Health01[]  = [H0,H1,H2,...]
Speeds[]    = [S0,S1,S2,...]
Factions[]  = [F0,F1,F2,...]
```

Nếu job A chỉ cần positions và job C chỉ cần health, **SoA** có thể giảm data không cần đọc và giúp vectorization/cache locality. Nhưng SoA không phải thuốc chữa mọi vấn đề: cần giữ **index-to-entity mapping** ổn định, xử lý spawn/despawn/compaction và không truy cập dữ liệu đã thay thế khi job đang chạy.

**Không bắt buộc chuyển toàn game sang ECS/DOTS** để tận dụng C# Job System. Dự án MonoBehaviour có thể snapshot dữ liệu liên quan thành NativeArrays, tính job, rồi áp kết quả trên Main Thread. ECS/DOTS là kiến trúc sâu hơn với những hợp đồng component, entity lifecycle và scheduling riêng.

## 5. C# phần 1: bốn job chỉ xử lý dữ liệu

**Bối cảnh code:** Game có N agent, mỗi agent có Position và HP chuẩn hóa 0..1. Bài toán tạo **điểm ưu tiên** theo khoảng cách tới một mục tiêu và HP còn lại. Toàn bộ phép tính là dữ liệu giả định của gameplay; điểm cuối được tính:

\[
\text{Score}_i =
\operatorname{saturate}\left(
 0{,}7\,\text{Proximity}_i +
 0{,}3\,\text{HealthUrgency}_i
\right)
\]

trong đó:

\[
\text{Proximity}_i = \max\!\left(0,\min\!\left(1,1-\frac{d_i}{R}\right)\right),
\qquad
\text{HealthUrgency}_i = 1-\text{Health01}_i.
\]

Ví dụ `R=20 m`: agent cách mục tiêu `5 m` và còn `HP=0,5` nhận proximity `1−5/20=0,75`, health urgency `0,5`, cuối cùng `Score=0,7×0,75+0,3×0,5=0,675`.

**Yêu cầu gói:** ví dụ dùng namespace `Unity.Jobs`, `Unity.Collections`, `Unity.Mathematics` và **`Unity.Burst`**. Với Unity/Packages Manager chưa cài/không hỗ trợ Burst, phải cài package Burst tương thích hoặc bỏ `[BurstCompile]`/`using Unity.Burst` để chạy job thông thường. Các API cần đối chiếu theo Unity/package version của dự án.

Tạo file **`ThreatScoringJobs.cs`**:

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

// A: tính bình phương khoảng cách. Mỗi index ghi riêng.
[BurstCompile]
public struct DistanceJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> Positions;
    public float3 TargetPosition;
    [WriteOnly] public NativeArray<float> DistSq;

    public void Execute(int index)
    {
        float3 delta = Positions[index] - TargetPosition;
        DistSq[index] = math.lengthsq(delta);
    }
}

// B: phải chờ A vì đọc DistSq do A tạo.
[BurstCompile]
public struct ProximityJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> DistSq;
    public float Range;
    [WriteOnly] public NativeArray<float> Proximity;

    public void Execute(int index)
    {
        float radius = math.max(0.001f, Range);
        float distance = math.sqrt(DistSq[index]);
        Proximity[index] =
            math.saturate(1f - distance / radius);
    }
}

// C: độc lập A/B, chỉ đọc Health01.
[BurstCompile]
public struct HealthUrgencyJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> Health01;
    [WriteOnly] public NativeArray<float> HealthUrgency;

    public void Execute(int index)
    {
        HealthUrgency[index] =
            1f - math.saturate(Health01[index]);
    }
}

// D: đọc output của B và C; dependency phải chứa cả hai.
[BurstCompile]
public struct FinalScoreJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> Proximity;
    [ReadOnly] public NativeArray<float> HealthUrgency;
    [WriteOnly] public NativeArray<float> FinalScores;

    public void Execute(int index)
    {
        FinalScores[index] = math.saturate(
            0.7f * Proximity[index]
            + 0.3f * HealthUrgency[index]);
    }
}
```

### 5.1. Vì sao có `[ReadOnly]` và `[WriteOnly]`?

- `[ReadOnly]` khai báo job không sửa input; giúp hệ an toàn kiểm soát các truy cập đồng thời.
- `[WriteOnly]` cho biết output chỉ được ghi trong job; tránh vô tình dựa vào giá trị chưa khởi tạo.
- Mỗi `Execute(index)` ghi **đúng một phần tử** output tương ứng; những iteration độc lập có thể phân bổ thành batch.
- Tính `math.lengthsq` tránh căn bậc hai ở bước A; bước B chỉ lấy căn khi thật sự cần khoảng cách để chuẩn hóa.

**Job không chứa `Transform`, `MonoBehaviour`, `Animator` hay `UnityEngine.Object`**, không gọi `GameObject.Find` hoặc `Physics.Raycast` trong `Execute`. Các job này xử lý dữ liệu thuần, thuận lợi cho parallelism và Burst.

### 5.2. Việc nhiều job có thật sự nhanh hơn một job?

**Không luôn.** Nếu A, B và D đều chỉ làm vài phép toán mỗi phần tử, một `IJobParallelFor` hợp nhất tính khoảng cách + proximity + final score có thể giảm overhead scheduling và giảm các mảng trung gian, thậm chí nhanh hơn cả DAG bốn job.

Ví dụ bốn job được cố ý chia nhỏ để **dạy phụ thuộc và khả năng chạy độc lập của C**. Trong sản phẩm, hãy benchmark ba lựa chọn:

1. Một vòng C# đơn giản trên Main Thread.
2. Một job fusion áp toàn bộ công thức.
3. Đồ thị A→B, C độc lập và D hợp nhất như trên.

Chọn phương án đạt **frame time, latency, memory và chi phí scheduling** tốt nhất trên target, không mặc định nhiều job hay nhiều thread luôn là tối ưu.

## 6. C# phần 2: lên lịch ở frame N, đọc ở frame sau

Tạo file **`ThreatScoreJobController.cs`** rồi gắn lên một GameObject `AIScoringManager`. Cung cấp danh sách Transform `agents` cố định cho ví dụ, `target`, và mảng `health01` có thứ tự tương ứng. Nếu độ dài HP không khớp, ví dụ sử dụng HP đầy `1` để tránh đọc ngoài mảng; dự án thật nên validate dữ liệu từ hệ thống quản lý agent.

**Điều kiện scope:** roster/index của agents không được đổi thứ tự khi một job đang chạy; với pooling/spawn/despawn động phải dùng ID/generation và double-buffer snapshot. Mã ví dụ dùng một owner, một job graph in-flight, và không đọc/ghi native buffer khi graph chưa Complete.

```csharp
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using Unity.Profiling;
using UnityEngine;

public sealed class ThreatScoreJobController : MonoBehaviour
{
    private static readonly ProfilerMarker CaptureMarker =
        new ProfilerMarker("AI.ThreatScores.Capture");
    private static readonly ProfilerMarker ScheduleMarker =
        new ProfilerMarker("AI.ThreatScores.Schedule");
    private static readonly ProfilerMarker ConsumeMarker =
        new ProfilerMarker("AI.ThreatScores.Consume");

    [SerializeField] private Transform[] agents;
    [SerializeField] private Transform target;
    [SerializeField] private float[] health01;
    [SerializeField, Min(0.1f)] private float range = 20f;
    [SerializeField, Min(1)] private int batchSize = 64;

    private NativeArray<float3> positions;
    private NativeArray<float> health;
    private NativeArray<float> distSq;
    private NativeArray<float> proximity;
    private NativeArray<float> urgency;
    private NativeArray<float> finalScores;

    private float[] publishedScores;
    private JobHandle pendingHandle;
    private Transform sampledTarget;
    private Transform publishedTarget;
    private bool hasPending;
    private bool hasPublishedScores;
    private int sampledFrame;
    private int publishedSnapshotFrame;

    private void OnEnable()
    {
        int count = agents == null ? 0 : agents.Length;
        if (count == 0)
        {
            Debug.LogWarning(
                "Cần gán ít nhất một agent.", this);
            return;
        }

        // Persistent: cùng mảng được sử dụng qua nhiều frame.
        positions = new NativeArray<float3>(
            count, Allocator.Persistent);
        health = new NativeArray<float>(
            count, Allocator.Persistent);
        distSq = new NativeArray<float>(
            count, Allocator.Persistent);
        proximity = new NativeArray<float>(
            count, Allocator.Persistent);
        urgency = new NativeArray<float>(
            count, Allocator.Persistent);
        finalScores = new NativeArray<float>(
            count, Allocator.Persistent);

        publishedScores = new float[count];
        hasPublishedScores = false;
        publishedTarget = null;
        hasPending = false;
    }

    private void LateUpdate()
    {
        if (!positions.IsCreated)
            return;

        if (hasPending)
        {
            // KHÔNG gọi Complete nếu chưa xong:
            // dùng kết quả của frame trước trong lúc chờ.
            if (!pendingHandle.IsCompleted)
                return;

            using (ConsumeMarker.Auto())
            {
                // Vẫn BẮT BUỘC Complete trước khi đọc mảng.
                pendingHandle.Complete();
                hasPending = false;

                // Kết quả đã cũ nếu mục tiêu bị hủy/đổi.
                if (target == null || target != sampledTarget)
                {
                    hasPublishedScores = false;
                    publishedTarget = null;
                    return;
                }

                for (int i = 0; i < publishedScores.Length; i++)
                    publishedScores[i] = finalScores[i];

                hasPublishedScores = true;
                publishedTarget = sampledTarget;
                publishedSnapshotFrame = sampledFrame;
            }

            // Để dễ đọc Timeline, frame này chỉ consume.
            return;
        }

        if (target == null)
        {
            hasPublishedScores = false;
            publishedTarget = null;
            return;
        }

        int countAgents = positions.Length;
        float3 targetPoint;

        using (CaptureMarker.Auto())
        {
            Vector3 p = target.position;
            targetPoint = new float3(p.x, p.y, p.z);

            for (int i = 0; i < countAgents; i++)
            {
                Transform agent = agents[i];

                // Vị trí hợp lệ chụp trên Main Thread.
                if (agent != null)
                {
                    Vector3 a = agent.position;
                    positions[i] = new float3(a.x, a.y, a.z);
                }
                else
                {
                    // Agent null nhận proximity gần 0,
                    // consumer production phải kiểm roster.
                    positions[i] = new float3(
                        100000f, 100000f, 100000f);
                }

                float hp = health01 != null
                           && i < health01.Length
                    ? health01[i] : 1f;
                if (float.IsNaN(hp) || float.IsInfinity(hp))
                    hp = 1f;
                health[i] = Mathf.Clamp01(hp);
            }

            sampledTarget = target;
            sampledFrame = Time.frameCount;
        }

        using (ScheduleMarker.Auto())
        {
            int batch = Mathf.Max(1, batchSize);

            JobHandle a = new DistanceJob
            {
                Positions = positions,
                TargetPosition = targetPoint,
                DistSq = distSq
            }.Schedule(countAgents, batch);

            JobHandle b = new ProximityJob
            {
                DistSq = distSq,
                Range = range,
                Proximity = proximity
            }.Schedule(countAgents, batch, a);

            JobHandle c = new HealthUrgencyJob
            {
                Health01 = health,
                HealthUrgency = urgency
            }.Schedule(countAgents, batch);

            JobHandle both =
                JobHandle.CombineDependencies(b, c);

            pendingHandle = new FinalScoreJob
            {
                Proximity = proximity,
                HealthUrgency = urgency,
                FinalScores = finalScores
            }.Schedule(countAgents, batch, both);

            hasPending = true;
            // Flush một lần cho nhóm khi muốn tiến hành
            // qua frame mà không gọi Complete ngay.
            JobHandle.ScheduleBatchedJobs();
        }
    }

    // AI tiêu thụ kết quả cũ đã publish hợp lệ.
    // Không đọc NativeArray đang được job sử dụng.
    public bool TryGetScore(
        int agentIndex,
        out float score,
        out int ageFrames)
    {
        score = 0f;
        ageFrames = int.MaxValue;

        if (!hasPublishedScores
            || target == null
            || target != publishedTarget
            || agentIndex < 0
            || agentIndex >= publishedScores.Length)
            return false;

        score = publishedScores[agentIndex];
        ageFrames = Time.frameCount - publishedSnapshotFrame;
        return true;
    }

    private void OnDisable()
    {
        // Ở teardown phải hoàn tất mọi job còn dùng mảng
        // trước khi Dispose; có thể block nên không dùng
        // như cách chờ mỗi frame bình thường.
        if (hasPending)
        {
            pendingHandle.Complete();
            hasPending = false;
        }

        if (positions.IsCreated) positions.Dispose();
        if (health.IsCreated) health.Dispose();
        if (distSq.IsCreated) distSq.Dispose();
        if (proximity.IsCreated) proximity.Dispose();
        if (urgency.IsCreated) urgency.Dispose();
        if (finalScores.IsCreated) finalScores.Dispose();

        hasPublishedScores = false;
        publishedTarget = null;
        publishedScores = null;
    }
}
```

### 6.1. Diễn giải từng frame

| Mốc | Main Thread | Worker/job graph | Điểm an toàn |
| --- | --- | --- | --- |
| **Frame N, LateUpdate** | Snapshot Transform/HP và Schedule A, B, C, D. | A và C có thể chạy độc lập; B theo A; D theo B+C. | Main Thread không đọc `finalScores`. |
| **Giữa N và N+1** | Render/gameplay không cần điểm mới tiếp tục. | Jobs tiến hành theo dependency. | Buffer native vẫn thuộc graph. |
| **Frame N+1** | Kiểm `IsCompleted`; nếu false thì return, giữ điểm công bố trước. | Có thể đang xử lý; không ép chờ. | Không chạm input/output native khi pending. |
| **Frame N+1 hoặc muộn hơn** | Khi `IsCompleted` true, gọi `Complete`, copy sang `publishedScores`. | Toàn bộ DAG đã hoàn tất. | Main Thread được đọc output, và có thể reuse buffers. |
| **Frame sau đó** | Chụp snapshot mới, schedule graph mới. | Chạy đợt tiếp theo. | Chỉ có một đợt đang chạy với những NativeArrays này. |

`publishedScores` là **mảng managed do Main Thread sở hữu**, đã copy sau `Complete`, nên AI có thể đọc khi graph mới đang chạy mà không truy cập output NativeArray đang bị khóa. Tuy vậy, điểm này phản ánh **snapshot của frame cũ**; `ageFrames` giúp AI quyết định có chấp nhận được không.

### 6.2. Vì sao dùng LateUpdate?

Ví dụ chụp positions ở `LateUpdate` để nhiều script vận động trong `Update` có cơ hội chạy trước. Nhưng **không bảo đảm** mọi hệ animation, physics, transform write đều đã ở trạng thái bạn mong muốn: thứ tự execution và đồng bộ physics phụ thuộc architecture. Trong dự án thật, đặt điểm snapshot ở một pha được **load coordinator/gameplay owner** thống nhất, không dựa hoàn toàn vào tên callback.

### 6.3. Những điểm cố ý chưa giải quyết trong mẫu

- `agents` là mảng **cố định**. Nếu NPC spawn/despawn, thay slot hoặc reorder, dùng **stable ID/generation** và policy rebuild buffers sau khi hoàn tất job; chỉ dựa vào index sẽ có thể gán score cho NPC sai.
- `health01` là dữ liệu ví dụ trong Inspector; sản phẩm cần snapshot từ một hệ thống health có ownership đúng và tính đến nguồn cập nhật.
- Mẫu chỉ đánh giá distance và HP. **Không chạy Unity Physics queries** bên trong `Execute`; nếu cần line-of-sight quy mô lớn, cân nhắc batch physics query APIs đúng phiên bản hoặc main-thread queue.
- `TryGetScore` trả cùng điểm đã publish cho đến lúc lô mới hoàn tất; AI cần tự kiểm `ageFrames`/latency, không dùng điểm cũ làm nguồn chân lý cho hit validation.
- Mẫu không tính sự kiện urgent; boss attacks, collisions và input-critical checks vẫn phải chạy đường **đúng thời điểm**, không chờ graph background.
- `OnDisable` có thể block ở lúc scene teardown. Để tránh hitch khi unload, coordinator có thể lên lịch hủy/hoàn tất sớm và chuyển scene sau khi đã an toàn.
- `ScheduleBatchedJobs` được gọi **một lần mỗi graph**, minh họa yêu cầu chạy việc qua frame; nếu nhiều hệ thống cùng schedule hàng nghìn graphs, nên tổng hợp điểm flush và profile overhead.

### 6.4. Những việc tuyệt đối không làm ở giữa pending

```csharp
// Sai: pendingHandle chưa Complete, job còn đọc health.
// health[0] = 0.2f;

// Sai: muốn đọc output ngay sau Schedule.
// float value = finalScores[0];

// Sai: kiểm IsCompleted rồi bỏ qua Complete.
// if (pendingHandle.IsCompleted) Debug.Log(finalScores[0]);

// Đúng: khi đã kết thúc, Complete rồi mới đọc/ghi lại.
if (pendingHandle.IsCompleted)
{
    pendingHandle.Complete();
    float value = finalScores[0];
}
```

Đoạn cuối là **mã minh họa điểm đồng bộ** trong cùng owner, không chèn nguyên xi vào `LateUpdate` đã có (nếu làm vậy sẽ tạo hai nơi cùng quản lý handle). Một graph chỉ có **một quy trình completion/disposal chính thức**.

## 7. Tránh đợi không cần thiết: đưa Complete đúng điểm tiêu thụ

**Nguyên tắc:** chỉ `Complete` tại **điểm sớm nhất mà dữ liệu thực sự cần cho một hành động có deadline**, không chỉ vì một hàm đã Schedule xong. Có hai dạng thiết kế:

| Thiết kế | Cách xử lý | Khi nào hợp |
| --- | --- | --- |
| **Synchronous result** | Schedule → Main làm việc độc lập → Complete trước khi dùng cùng frame. | Kết quả bắt buộc trong frame hiện tại, workload đủ lớn để worker overlap. |
| **Deferred result** | Schedule ở frame N → consumer thử `IsCompleted` ở N+1 → Complete khi xong. | AI scoring, world metadata, LOD ranking chịu được trễ một hoặc vài frame. |

### 7.1. Phản mẫu: đợi từng job ngay

```csharp
// Không có cơ hội chồng lấn nhánh A/B với nhánh C.
JobHandle a = jobA.Schedule();
a.Complete();

JobHandle b = jobB.Schedule();
b.Complete();

JobHandle c = jobC.Schedule();
c.Complete();
```

Nếu B phụ thuộc A và C độc lập, cách tốt hơn là khai báo:

```csharp
JobHandle a = jobA.Schedule();
JobHandle b = jobB.Schedule(a);
JobHandle c = jobC.Schedule();
JobHandle both = JobHandle.CombineDependencies(b, c);

// Làm việc main-thread không cần output của jobs.
DoUnrelatedMainThreadWork();

// Chỉ chờ tại điểm thật sự cần cả B và C.
both.Complete();
```

Đây là **pseudocode cấu trúc**, không phải file Unity có sẵn biến `jobA`/`DoUnrelatedMainThreadWork`. Điểm quan trọng là **chuyển chỗ đợi**, không chỉ đổi tên API.

### 7.2. Không dùng IsCompleted để “bận chờ”

```csharp
// Sai: vòng đợi chiếm Main Thread.
while (!handle.IsCompleted)
{
    // Không có việc hữu ích hoặc yield cho Unity.
}

// Không hiệu quả nếu gọi ngay và không làm gì độc lập:
handle.Complete();
```

Nếu cần kết quả ngay, gọi `Complete` đúng điểm và đo **wait time**. Nếu không cần ngay, dùng trạng thái pending để **tiếp tục frame** và thử lại vào frame sau. Với gameplay có deadline, **không skip vô thời hạn**: cần giới hạn dữ liệu cũ và phương án giảm workload hoặc xử lý khẩn cấp.

### 7.3. Main Thread chờ ít không có nghĩa CPU tổng giảm

Worker threads chia CPU cores với render thread, audio, OS và công việc nền. Nếu schedule quá nhiều job nặng liên tục, **CPU load toàn tiến trình** và frame pacing vẫn có thể xấu dù Main Thread marker nhỏ hơn. Đo worker occupancy, CPU toàn tiến trình và p95/p99, không chỉ thời gian Schedule.

Nếu kết quả phải có trong cùng frame, hãy Schedule **sớm**, làm các phần input/animation không phụ thuộc, rồi Complete **muộn gần điểm áp dụng**. Nếu vẫn chờ nhiều ms, giảm lượng dữ liệu/tính toán hoặc thay contract deadline; chỉ thêm threads không bảo đảm hết giật.

## 8. Chọn batch size, số job và đường găng

### 8.1. IJob hay IJobParallelFor?

- `IJob` chạy một `Execute()`, hữu ích cho một tác vụ đơn hoặc bước hợp nhất nhỏ.
- `IJobParallelFor` chạy `Execute(index)` theo các batch; các phần tử nên độc lập, không có ghi chéo.
- Một số Unity version có thêm `IJobFor`, `IJobParallelForTransform` và DOTS job APIs; không dùng lẫn nếu chưa xác minh package/contract.

**Ví dụ:** 8.192 phần tử và batch size:

| Batch size | Số batch danh nghĩa `ceil(8192/batchSize)` | Đổi lại |
| --- | ---: | --- |
| 16 | 512 | Nhiều khối nhỏ, overhead quản lý có thể cao hơn. |
| 64 | 128 | Điểm khởi đầu thí nghiệm cho workload vừa. |
| 256 | 32 | Ít khối hơn, mỗi khối dài hơn. |
| 1.024 | 8 | Rất ít khối, có thể không phân tán đều khi phần tử chênh chi phí. |

**Không có batch size tối ưu chung.** Số batch chỉ là phép chia danh nghĩa, không phải số worker threads hoặc thời gian dự báo. Unity có chiến lược scheduler/batch khác nhau theo job type và phiên bản. Test những giá trị này với workload thật và đo **schedule, run, wait, GC và memory**.

### 8.2. Tính đường găng (critical path) của DAG

Giả sử các job trên **cùng một target device** có thời gian lý tưởng:

| Job | Thời gian giả định |
| --- | ---: |
| A — Distances | 2,4 ms |
| B — Proximity | 1,1 ms |
| C — Health urgency | 2,0 ms |
| D — Final score | 1,3 ms |

Nếu làm tuần tự, tổng `2,4+1,1+2,0+1,3=6,8 ms`. Khi A→B, C độc lập và D chờ B+C:

\[
T_{\text{critical}}
=\max(T_A+T_B,T_C)+T_D
=\max(2{,}4+1{,}1,2{,}0)+1{,}3
=4{,}8\ \mathrm{ms}.
\]

**Lợi ích chồng lấn lý tưởng** là `6,8−4,8=2,0 ms`. Thực tế còn schedule/flush overhead, Burst warm-up, worker contention, memory bandwidth, cache và barrier; **4,8 ms không phải benchmark đã đo**. Các pha Capture/Copy trên Main Thread vẫn phát sinh, có thể chạy ở các frame khác và không được cộng vào một frame một cách máy móc.

### 8.3. Capture dữ liệu có thể đắt hơn phép tính

Nếu 8.000 NPC là 8.000 GameObject, lấy `Transform.position` trên Main Thread mỗi lần cập nhật có chi phí. Hãy:

- Snapshot theo nhịp AI cần thiết, không phải mọi render frame nếu dữ liệu chịu được độ trễ.
- Giữ data cache khi gameplay owner đã có dữ liệu liên tục, tránh truy cập GameObject rải rác.
- Cân nhắc `TransformAccessArray` và job API tương ứng nếu đúng phiên bản và có lifecycle phù hợp.
- Cân nhắc ECS/DOTS khi kiến trúc/dữ liệu thật sự lớn, không chuyển toàn game chỉ vì một vòng lặp.

**Một job thực thi nhanh trong Profiler không đủ** nếu Capture + Schedule + Complete/Wait + Copy + Apply tổng cộng còn đắt hơn giải pháp C# Main Thread thuần.

## 9. Vòng đời, memory safety và dữ liệu đến muộn

### 9.1. Scene unload khi có graph pending

```text
OnDisable / Scene unload
           |
      Còn job pending?
        /        \
      Không       Có
        |          |
        |     Complete(handle cuối)
        |          |
        +----------+
              |
         Dispose NativeArrays
              |
       Đánh dấu output invalid
```

**`StopCoroutine` không hủy job đã Schedule.** Đặt `hasPending=false` cũng không ngăn worker truy cập dữ liệu cũ. Hoàn tất handle cuối **trước khi dispose**, hoặc dùng cơ chế job-scheduled disposal được hỗ trợ với dependency/lifetime rõ. Để tránh hitch ở scene unload, tạo workload có khối nhỏ, giảm job pending trước transition và cho controller time budget.

### 9.2. Không dispose sớm

```csharp
// Sai nếu job vẫn còn dùng buffer.
JobHandle h = someJob.Schedule();
buffer.Dispose();

// Đúng: hoàn thành tất cả người dùng buffer trước.
h.Complete();
buffer.Dispose();
```

Đây là pseudocode giải thích ownership. Nếu dùng `NativeArray.Dispose(JobHandle)` ở Collections version hỗ trợ, disposal cũng trở thành một job dependency; phải giữ handle cần thiết, không đọc hoặc dispose hai lần. Không giải quyết bằng cách tắt safety system.

### 9.3. Kết quả đúng nhưng đã thuộc NPC cũ

Ở frame N, slot 12 là `Guard_A`. Khi job đang chạy, Guard_A despawn, index 12 được tái dùng cho `Guard_B`. Sau Complete ở N+2, `finalScores[12]` từ snapshot cũ thuộc **Guard_A**, không được áp lên Guard_B.

Giải pháp production:

1. Snapshot **stable ID và generation** cùng Position/HP.
2. Khi Complete, so với roster hiện tại trước khi apply.
3. Bỏ output nếu target hoặc generation thay đổi, hoặc tuổi dữ liệu vượt deadline.
4. Chỉ resize/reallocate NativeArrays khi **không còn graph truy cập**.

Tương tự, target di chuyển trong thời gian job chạy; điểm scoring có thể cũ 1–2 frame. Các tương tác **hit/collision/authoritative gameplay** phải validate riêng đúng thời điểm.

### 9.4. Đừng sửa input đang bị job đọc

Khi `NativeArray` là input của graph pending, Main Thread không được sửa nó dù chỉ một phần tử. Nếu cần snapshot mới trong lúc graph cũ đang chạy, cân nhắc **front/back buffers** nhưng phải bảo đảm mỗi buffer có owner, dependency và generation riêng. Chỉ swap khi người dùng cũ đã hoàn tất; giải pháp buffer đôi tăng memory và phức tạp, không luôn đáng cho workload nhỏ.

## 10. Dùng Unity Profiler để chứng minh tránh chờ có lợi

Không thể kết luận job giúp tăng FPS nếu chỉ thấy `Schedule` tốn 0,1 ms. CPU Profiler cần tách:

| Vùng/tín hiệu | Cần nhìn | Diễn giải |
| --- | --- | --- |
| `AI.ThreatScores.Capture` | Main Thread ms để lấy Transform/HP. | Công việc vẫn đồng bộ, không biến mất nhờ Job System. |
| `AI.ThreatScores.Schedule` | Main Thread ms để Schedule/flush graph. | Chỉ là **chi phí lập lịch**, không phải toàn bộ thời gian job. |
| Các jobs trên **Worker Threads** | Job thực tế chạy lúc nào, bao lâu, có chồng nhau không. | Chứng minh A/B/C overlap và sự chờ của D. |
| `AI.ThreatScores.Consume` | `Complete` (nếu có wait), copy và publish. | Trong ví dụ IsCompleted true nên thường ít chờ; vẫn có chi phí copy. |
| `WaitForJobGroupID`/job wait markers theo phiên bản | Main Thread chờ những job/dependencies nào. | Có thể là Complete quá sớm hoặc hệ khác chờ job. |
| Frame p50/p95/p99 | Mượt hơn hay chỉ dịch thời gian sang thread khác? | Mục tiêu trải nghiệm cuối cùng. |
| CPU toàn tiến trình và worker occupancy | Có cạnh tranh CPU cores với Render/Audio không? | Nhiều job hơn không luôn nhanh hơn. |
| GC.Alloc/native memory | Có allocate/Dispose tạm lặp lại hoặc tăng footprint? | Chuyển sang job không tự chữa memory pressure. |

### 10.1. Đặt tên marker sao cho không gây hiểu nhầm

Marker `AI.ThreatScores.Schedule` chỉ bao **phần Schedule và flush chạy trên Main Thread**. Nó không đại diện toàn bộ thời gian A+B+C+D trên workers. Để thấy thời gian job thực thi, mở **CPU Usage > Timeline**, xem các worker thread samples và job names theo profiler hỗ trợ.

Tương tự, `AI.ThreatScores.Consume` có thể bao cả `Complete` lẫn copy mảng. Muốn tách rõ, thêm marker riêng quanh `Complete` và vòng copy (trong bản benchmark), sau đó tắt bớt instrumentation nếu overhead quá lớn. **Đừng dùng `Debug.Log` mỗi phần tử**: log có thể tự làm tăng GC, CPU và I/O.

### 10.2. Ba phiên bản nên đo

| Phiên bản | Thiết kế | Mục đích |
| --- | --- | --- |
| **V0 — Main Thread** | Một vòng C# tính toàn bộ điểm. | Baseline đơn giản, không có schedule/copy native. |
| **V1 — Job Fusion** | Một `IJobParallelFor` xử lý toàn công thức. | Đo khi overhead giữa nhiều job/mảng trung gian bị loại. |
| **V2 — Job DAG** | A→B và C độc lập, D join, consume ở frame sau. | Đo lợi ích overlap với đường phụ thuộc thực tế. |

**Giữ cùng kết quả và cùng input:** cùng 8.000 positions/health, target, range, cùng số lần đánh giá mỗi giây. V2 chậm phản ứng hơn nếu consumer chờ frame kế tiếp; V0 chạy ngay. Báo rõ **độ trễ kết quả** ngoài CPU time để không so hai hệ không tương đương về gameplay.

### 10.3. Một lượt đo có kiểm soát

1. Dùng player build trên PC/Android mục tiêu, ghim Unity/package version, graphics API, FPS cap, chất lượng đồ họa và scene.
2. Warm up Burst/job code; nếu có yêu cầu load lần đầu, đo **cold run** riêng vì compile/load spike khác workload ổn định.
3. Tạo input có số lượng cố định (ví dụ 500, 2.000, 8.000, 16.000 agents). Đừng chỉ profile 8.000 rồi suy tuyến tính khi tăng gấp đôi.
4. Ghi CPU Timeline của Main + workers, p95/p99 frame time, Main wait time, total CPU, memory, GC, thời gian snapshot/apply.
5. Test batch size `16`, `64`, `256` và đo số lượng job được chạy thực.
6. So V0/V1/V2 trong cùng trình tự, chạy nhiều lượt và kiểm kết quả score sai số float trong ngưỡng cho phép.
7. Nếu V2 giảm Main Thread nhưng tăng frame p99 hoặc gây kết quả stale vượt giới hạn, đánh giá lại batch/graph/latency, không chỉ giữ vì “đã dùng Job System”.

**Burst/Jobs trong Editor có thể khác player build.** Development Build/Deep Profiling thêm overhead. Công bố cả cấu hình đo và độ tin cậy CPU/GPU counters, không đưa những con số giả định trong bài thành số liệu hiệu năng của thiết bị thật.

## 11. Lỗi thường gặp khi lập lịch JobHandle

| Hiện tượng | Nguyên nhân khả dĩ | Cách xác minh/sửa |
| --- | --- | --- |
| Job Schedule xong Main Thread vẫn giật | Gọi `Complete` ngay, hoặc Capture/Apply nặng. | CPU Timeline; dời điểm Complete và đo các pha. |
| `IsCompleted` false rất lâu | Batch chưa flush, job phụ thuộc dài, worker đang bận hoặc bị lỗi. | Kiểm DAG, flush hợp lý và worker Timeline; không busy-wait. |
| `IsCompleted` true nhưng đọc NativeArray báo safety | Chưa `Complete` handle. | Gọi Complete trước khi đọc/dispose. |
| Job B đọc giá trị cũ từ A | Thiếu dependency A→B. | Truy đồ thị read/write và Schedule(..., a). |
| Job D đọc kết quả sai | D chỉ đợi B nhưng chưa đợi C. | `CombineDependencies(b,c)` rồi Schedule D. |
| Nhiều job đua ghi cùng mảng | Không có ownership/partition hợp lệ. | Tách buffers, lập lịch theo dependency, không disable safety. |
| Teardown gây native memory lỗi | Dispose trước khi Complete hoặc owner biến mất. | Complete graph cuối trước khi Dispose; quản lý OnDisable. |
| TempJob warning sau nhiều frame | Buffer `Allocator.TempJob` sống quá lâu. | Complete/Dispose đúng hạn hoặc dùng Persistent có owner. |
| FPS không tăng dù Main marker nhỏ | CPU worker tranh core với Render Thread hoặc game GPU-bound. | Đo total CPU, workers, GPU, frame time. |
| Workload nhỏ chạy chậm hơn bản thường | Schedule/flush/copy overhead lớn hơn phép toán. | Benchmark một job fusion và vòng C# đơn giản. |
| Có nhiều job nhưng ít parallelism | D nối sau toàn bộ chuỗi, batch quá lớn hoặc ít work. | Xem DAG, số batch và Timeline, tránh phụ thuộc giả. |
| Burst không chạy như kỳ vọng | Package/target/compile settings không phù hợp, code không Burst-compatible. | Kiểm package, Burst Inspector và player build theo phiên bản. |
| Worker ném UnityException | Job gọi UnityEngine Object/Physics API ngoài hợp đồng. | Snapshot trên Main Thread, tính trên NativeArray, apply Main Thread. |
| Agent nhận score của NPC khác | Index được tái sử dụng trong lúc job chạy. | Stable IDs + generation + validate khi consume. |
| Cùng NativeArray bị ghi khi pending | Main gameplay cập nhật input buffer quá sớm. | Chỉ overwrite sau Complete hoặc double buffer. |
| GameObject disable khiến frame khựng | `OnDisable` buộc Complete job dài trước dispose. | Cho job kết thúc sớm, chia workload và chuyển scene có kế hoạch. |
| Job hoàn thành nhưng gameplay phản ứng trễ | Lịch tiêu thụ N+2, stale target hoặc deadline không phù hợp. | Đo snapshot age; critical path xử lý tức thời. |
| Job mới tạo heap/native allocation mỗi frame | `NativeArray`/List/temporary data được tạo thường xuyên. | Reuse Persistent buffers, audit allocations và Dispose đúng. |

### 11.1. Khi không nên chọn Job System

Một job chỉ chạy 30 phép cộng mà cần `NativeArray` allocation, Schedule, flush, Complete và copy output có thể chậm hơn loop C#; nếu output phải dùng **ngay** và không có việc song song độc lập, lợi ích còn thấp hơn. Job System phù hợp nhất khi **khối dữ liệu đủ lớn, phép tính lặp độc lập và có cơ hội overlap**.

### 11.2. Khi nào cần cấu trúc phụ thuộc phức tạp hơn?

Một DAG lớn có 10–20 bước chỉ hữu ích nếu thực sự có các nhánh độc lập và phân vùng dữ liệu. Nếu hầu hết bước đều đợi bước trước, thêm nhiều job có thể **tăng synchronization overhead**. Tối ưu bằng cách fusion các bước liên tiếp trên cùng data và dùng `CombineDependencies` chỉ ở điểm dữ liệu cần được đồng bộ thực sự.

## 12. Bài thực hành: lịch chấm điểm AI của ForestFrontier

**Bối cảnh giả định:** Game Unity `ForestFrontier` có 8.192 NPC được biểu diễn bằng MonoBehaviour và một hệ AI chấm điểm mỗi lần cập nhật. Team muốn chuyển phần tính score thuần sang Job System, giữ việc cập nhật Transform/Animator ở Main Thread. Target là **PC 60 FPS** và **Android 30 FPS**. Dữ liệu dưới đây **là giả định cho luyện tập**, không phải benchmark của Unity hay cấu hình phần cứng cụ thể.

### 12.1. Dữ kiện

| Tham số | Giá trị |
| --- | ---: |
| Số NPC đang chấm điểm | **8.192** |
| Job A — Distance | **2,4 ms** |
| Job B — Proximity (phụ thuộc A) | **1,1 ms** |
| Job C — Health urgency (độc lập A/B) | **2,0 ms** |
| Job D — Final score (phụ thuộc B và C) | **1,3 ms** |
| Capture Transform/HP trên Main Thread | **1,6 ms** |
| Schedule + flush toàn graph trên Main Thread | **0,25 ms** |
| Copy kết quả từ NativeArray sang mảng managed | **0,5 ms** |
| Batch size thử | **16, 64, 256, 1024** |
| Tuổi dữ liệu tối đa cho AI scoring thông thường | **≤ 100 ms** |
| Quy tắc khẩn cấp | Damage/hit và state critical **không chờ job score** |

Giả định thời gian A/B/C/D **chỉ biểu diễn thời gian thực thi từng job riêng**, không bao gồm queueing, resource contention, sync overhead hoặc Burst warm-up. Thời gian Main Capture/Schedule/Copy được đo riêng theo pha; chúng có thể thuộc **các frame khác nhau** trong cách tổ chức delayed consumption.

### 12.2. Câu hỏi

1. Vẽ DAG A→B, C độc lập, D chờ cả B và C. Viết ba câu lệnh khai báo dependency quan trọng bằng `Schedule(..., a)`, `CombineDependencies` và `Schedule(..., both)`.
2. Tính tổng thời gian thực thi tuần tự bốn job. Tính **đường găng lý tưởng** nếu A→B và C có thể chạy đồng thời; lý tưởng giảm được bao nhiêu ms?
3. Nếu batch size là **16/64/256/1024**, mỗi giá trị tạo khoảng bao nhiêu batch danh nghĩa với 8.192 phần tử? Vì sao không suy số batch bằng số worker threads?
4. Nếu gọi `Complete(a)` ngay sau Schedule A, rồi `Complete(b)`, `Complete(c)` và cuối cùng `Complete(d)`, những cơ hội overlap nào có thể bị bỏ lỡ? Cách tổ chức tốt hơn là gì?
5. Main Thread `Capture=1,6 ms`, `Schedule+flush=0,25 ms` và `Copy=0,5 ms`. Có được lấy `1,6+0,25+0,5+4,8` làm **frame time chính xác** của mỗi frame không? Giải thích vai trò pipelining, frame N/N+1 và wait.
6. Job đã hoàn thành và `IsCompleted=true`. Có thể đọc `NativeArray` ngay mà không gọi `Complete` không? Vì sao?
7. Nếu snapshot được lấy ở frame N và kết quả dùng ở **N+2**, tuổi dữ liệu xấp xỉ bao nhiêu ms tại **60 FPS** và **30 FPS** trong điều kiện ổn định? Có đáp ứng deadline **100 ms** không? Còn độ trễ từ lúc gameplay event phát sinh đến lúc AI thực thi có thể lớn hơn vì sao?
8. Nếu một NPC ở index 25 despawn rồi NPC mới được gán vào đúng slot ấy trước khi job hoàn tất, cần dữ liệu nào để tránh apply điểm sai?
9. Nếu scene unload khi A và C còn đang chạy, quy trình `Complete`/`Dispose` đúng ra sao? Tại sao chỉ đặt `hasPending=false` là nguy hiểm?
10. Hãy xây benchmark trên PC và Android so **V0 Main Thread, V1 job fusion và V2 Job DAG**, ghi p95/p99 frame, Main wait, worker busy, Burst status, allocations, memory và worst score age. Đề xuất điều kiện chấp nhận hoặc rollback.

### 12.3. Gợi ý tự đối chiếu

- DAG: **A→B**, **C độc lập**, **D chờ B và C**. `JobHandle both = JobHandle.CombineDependencies(b, c)` bảo đảm D không đọc HealthUrgency chưa xong.
- Tuần tự `2,4+1,1+2,0+1,3=6,8 ms`. Đường găng lý tưởng `max(2,4+1,1;2,0)+1,3=4,8 ms`, lợi ích chồng lấn giả định **2,0 ms**. Không tự khẳng định đây là speedup đo được.
- Batch danh nghĩa: `8192/16=512`, `8192/64=128`, `8192/256=32`, `8192/1024=8`. Số workers/chiến lược chia batch phụ thuộc scheduler.
- Một graph deferred có thể ghi **Capture + Schedule** ở frame N, Worker xử lý trong khoảng N→N+1 và **Copy** ở N+1 hoặc muộn hơn. Không cộng tất cả vào một frame khi các giai đoạn chồng lấn và nằm ở frame khác; vẫn cần đo tổng công việc/độ trễ.
- `IsCompleted` chỉ báo xong, **Complete vẫn bắt buộc** để đọc dữ liệu và giải phóng ownership theo hợp đồng.
- N→N+2 tại 60 FPS xấp xỉ `2×16,67=33,3 ms`, tại 30 FPS xấp xỉ `2×33,33=66,7 ms`; đều dưới 100 ms trong giả định ổn định **về tuổi snapshot**, nhưng actual latency còn phụ thuộc hàng đợi và các hệ AI downstream. Khi FPS tụt còn 15, hai frame ≈133 ms, vượt deadline.
- Với slot tái sử dụng: cần **stable NPC ID và generation**, kiểm ở lúc consume; không tin index một mình.
- Teardown: hoàn thành handle cuối bao phủ toàn graph **trước khi Dispose**; nếu đợi quá lâu cần cải tiến thiết kế job chứ không được dispose sớm.

## 13. Checklist trước khi dùng JobHandle trong game

- [ ] Đã xác định workload **đủ lớn và dữ liệu độc lập**; có baseline C# Main Thread đơn giản.
- [ ] Phân biệt `Schedule`, `ScheduleBatchedJobs`, `IsCompleted` và `Complete`.
- [ ] Có DAG mô tả rõ **đọc/ghi** từng NativeArray và thứ tự A→B, C song song, D join.
- [ ] Job phụ thuộc được truyền đúng `JobHandle`; dùng `CombineDependencies` khi cần đợi nhiều nhánh.
- [ ] Không dùng busy-wait hay Complete ngay sau Schedule khi chưa có lý do gameplay.
- [ ] Có thời điểm tiêu thụ kết quả và **deadline độ tươi** rõ; không trì hoãn logic hit/physics critical.
- [ ] Chỉ đọc output NativeArray khi đã **Complete**; `IsCompleted` không thay thế điểm đồng bộ.
- [ ] Không sửa buffer đầu vào khi job còn sử dụng; có ownership và một graph in-flight hoặc buffer đôi hợp lệ.
- [ ] NativeContainers được cấp phát với allocator đúng lifetime; chỉ Dispose khi đã Complete dependency cuối.
- [ ] Không gọi tùy ý UnityEngine scene/Transform/Physics APIs từ `Execute`; snapshot main, compute worker, apply main.
- [ ] Có cơ chế ID/generation khi NPC spawn/despawn hoặc roster/index thay đổi.
- [ ] Có chiến lược scene unload, disable và error paths không gây leak hoặc use-after-free.
- [ ] Đã benchmark batch size và phương án fusion so với DAG; không nghĩ nhiều job luôn tốt.
- [ ] Đã đo Capture/Schedule/Workers/Complete/Copy, CPU total, p95/p99, GC/memory và latency score.
- [ ] Đã xác minh Burst/package version và so Editor với player build trên target.
- [ ] Đã test thiết bị PC/Android, FPS drop, job chưa hoàn tất, target respawn và teardown khi job đang chạy.

**Ghi nhớ:** `JobHandle` giải quyết **thứ tự và đồng bộ**, không tự biến mọi phép tính thành nhanh hơn. Lợi ích đến từ **dữ liệu được tổ chức hợp lý, các nhánh độc lập có thể chạy song song và Main Thread không chờ trước khi cần kết quả**. Hãy nối dependency rõ, chỉ Complete khi thực sự tiêu thụ, giữ NativeArray sống đủ lâu và kiểm độ trễ gameplay song song với cải thiện frame time.

## Tài liệu tham khảo chính thức

- [Unity Manual — C# Job System](https://docs.unity3d.com/Manual/JobSystem.html): khái niệm scheduling, dependencies và worker threads.
- [Unity Manual — Schedule and execute jobs](https://docs.unity3d.com/Manual/JobSystemCreatingJobs.html): định nghĩa, Schedule, Complete và điểm đồng bộ.
- [Unity Manual — Job dependencies](https://docs.unity3d.com/Manual/JobSystemJobDependencies.html): phụ thuộc giữa các công việc.
- [Unity Scripting API — JobHandle](https://docs.unity3d.com/ScriptReference/Unity.Jobs.JobHandle.html): `IsCompleted`, `Complete`, `ScheduleBatchedJobs` và `CombineDependencies`.
- [Unity Scripting API — IJob](https://docs.unity3d.com/ScriptReference/Unity.Jobs.IJob.html): job một tác vụ.
- [Unity Scripting API — IJobParallelFor](https://docs.unity3d.com/ScriptReference/Unity.Jobs.IJobParallelFor.html): job cho phần tử độc lập và batch size.
- [Unity Collections package documentation](https://docs.unity3d.com/Packages/com.unity.collections@2.5/manual/index.html): NativeContainers, allocators và memory safety.
- [Unity Mathematics package documentation](https://docs.unity3d.com/Packages/com.unity.mathematics@1.3/manual/index.html): `float3` và các phép toán `math`.
- [Unity Burst package documentation](https://docs.unity3d.com/Packages/com.unity.burst@1.8/manual/index.html): Burst compiler, giới hạn code và profiling.
- [Unity Scripting API — ProfilerMarker](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerMarker.html): gắn marker ở bước Capture/Schedule/Consume.
- [Unity Manual — CPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerCPU.html): Main/Worker thread Timeline và job wait.
- [Unity Scripting API — RaycastCommand](https://docs.unity3d.com/ScriptReference/RaycastCommand.html): batch physics queries có hợp đồng Job System khi cần.

> **Lưu ý phiên bản:** tên API job, quyền truy cập NativeContainer, allocator rules, Burst support và cách Profile workers có thể thay đổi theo **Unity Editor, Collections/Burst/Mathematics packages, scripting backend và target device**. Trước khi đưa code vào game thật, kiểm tài liệu đúng phiên bản, chạy safety checks trong Editor và xác nhận bằng PC/Android player build trên thiết bị đích.
