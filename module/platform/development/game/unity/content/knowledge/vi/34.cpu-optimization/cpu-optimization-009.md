# Đánh giá chuyển việc sang Job System khi dữ liệu phù hợp

Giả sử một màn chơi Unity có 200 kẻ địch. Mỗi frame, hệ AI kiểm tra khoảng cách từ từng kẻ địch tới nhân vật để quyết định có cần quan tâm tới mục tiêu hay không. Một thành viên đề xuất: **“Đưa vòng lặp sang Job System là sẽ nhanh hơn vì dùng nhiều lõi CPU.”** Nhận định đó có thể đúng khi hệ có hàng chục nghìn phần tử và phép tính độc lập, nhưng cũng có thể **làm frame chậm hơn** khi công việc nhỏ, phải sao chép nhiều dữ liệu từ `Transform` hoặc gọi `JobHandle.Complete()` ngay sau `Schedule()`.

Bài thuộc chương **Tối ưu CPU** của **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ phân tích **khi nào dữ liệu và lịch thực thi phù hợp với C# Job System**, thiết kế ranh giới giữa main thread và worker, xây một ví dụ `IJobParallelFor` với `NativeArray` và Burst, rồi đo **chi phí đầu-cuối** trước khi quyết định có chuyển code hay không.

**Ý chính:** Job System là công cụ quản lý **công việc và phụ thuộc dữ liệu**, không phải nút “tự động tăng FPS”. Quyết định cần dựa trên **Profiler + độ lớn dữ liệu + tính độc lập + chi phí đưa dữ liệu vào/ra + thời điểm cần kết quả**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện một vòng lặp **có thể chia đều** thành các iteration độc lập và các thuật toán có phụ thuộc phải giữ tuần tự.
- Phân biệt `IJob`, `IJobParallelFor`, `IJobFor` và công việc đặc biệt liên quan `TransformAccessArray`.
- Giải thích tại sao các `GameObject`, `MonoBehaviour`, `Transform` và hầu hết API UnityEngine phải được xử lý ở luồng phù hợp thay vì truy cập tùy ý từ worker.
- Thiết kế đầu vào/đầu ra bằng **unmanaged data**, `NativeArray<T>`, `[ReadOnly]` và ghi riêng từng chỉ số.
- Chọn `Allocator.TempJob` hoặc `Allocator.Persistent`, theo dõi owner và gọi `Dispose()` sau khi job đã hoàn tất.
- Lập lịch bằng `Schedule`, quản lý phụ thuộc bằng `JobHandle` và phân biệt **lập lịch** với **thực sự chạy/hoàn tất**.
- Dùng `[BurstCompile]` với phép toán tương thích, không đo thời gian compile/warm-up như thời gian ổn định.
- Viết một bài lab tính khoảng cách với **CPU baseline và Job variant cùng kết quả**, có marker đo **Snapshot/Schedule/Complete/Apply**.
- Đọc dấu hiệu chờ job trong CPU Timeline, kiểm tính đúng, GC, frame p95 và critical path trên Player thiết bị đích.
- Đưa ra quyết định **giữ CPU loop / tối ưu cấu trúc dữ liệu / chuyển sang Job System / chấp nhận thêm một frame latency** có lý do.

## 2. Job System giải quyết vấn đề nào?

Trên main thread, một vòng lặp C# thông thường xử lý các phần tử lần lượt. Nếu mỗi phép tính có **đầu vào rõ ràng và không cần kết quả của phần tử khác**, Unity Job System có thể phân chia các iteration thành batches để nhiều worker cùng thực hiện.

```mermaid
flowchart LR
    G["GameObjects / gameplay<br/>main thread"]
    S["Snapshot dữ liệu thuần<br/>NativeArray"]
    J["Schedule IJobParallelFor<br/>các iteration độc lập"]
    W["Worker threads<br/>Burst nếu phù hợp"]
    C["Complete / dependencies<br/>đảm bảo dữ liệu sẵn sàng"]
    A["Áp dụng kết quả<br/>GameObject / AI trên main"]
    G --> S --> J --> W --> C --> A
```

**Job System không tự biến một danh sách MonoBehaviour thành dữ liệu song song.** Để đi từ script gameplay sang job, thường phải thay đổi cấu trúc dữ liệu và lịch dùng kết quả.

| Kiểu công việc | Ứng viên Job System? | Lý do |
| --- | --- | --- |
| Tính khoảng cách, vận tốc dự đoán cho rất nhiều phần tử từ dữ liệu `float3`. | **Có thể tốt.** | Iteration độc lập, số lượng lớn, dữ liệu liên tục. |
| Xử lý một menu Button khi người dùng click. | **Thường không.** | Khối lượng nhỏ, chủ yếu API UI và side effect main thread. |
| Tìm kiếm trên `List<MonoBehaviour>`, mỗi lần gọi `GetComponent` và đổi Animator. | **Không chuyển nguyên xi.** | Managed references/Unity Object; cần snapshot và apply riêng. |
| Tính điểm ứng viên cho hàng nghìn vị trí spawn đã có trong mảng native. | **Có thể phù hợp.** | Dữ liệu thuần, kết quả per-index. |
| Cập nhật quest có thứ tự, thưởng tiền, phát network authoritative event. | **Không nên chia iteration tùy tiện.** | Thay đổi trạng thái dùng chung, thứ tự và quyền sở hữu quan trọng. |
| Tính cùng một công thức 20 lần mỗi frame. | **Thường giữ CPU loop.** | Chi phí schedule/synchronization có thể vượt công việc. |
| Chuyển dữ liệu theo hàng triệu ô grid/voxel độc lập. | **Ứng viên mạnh.** | Khối lượng đủ lớn để amortize overhead, nếu bộ nhớ và cache phù hợp. |

**Tiêu chí đầu tiên không phải số lượng phần tử**, mà là **mỗi phần tử làm bao nhiêu việc, có độc lập không, đầu vào sẵn ở đâu và kết quả cần khi nào**. 5.000 phép cộng đơn giản không chắc đáng đưa lên worker; 5.000 phép tính toán học nặng, dữ liệu đã là `NativeArray`, có thể rất khác.

## 3. Quyết định theo chi phí đầu-cuối, không chỉ thời gian Execute

Nếu chỉ đo riêng `Execute(index)`, bạn bỏ qua phần quan trọng của lời gọi từ gameplay:

```text
CPU baseline:
  [Đọc input] -> [Tính tuần tự] -> [Áp dụng output]

Job variant:
  [Đọc/chuyển input] -> [Schedule] -> [Worker compute]
                                    |    (có thể chồng lấn)
  [main làm việc khác] --------------+
  [Complete nếu chưa xong] -> [Đọc/áp dụng output]
  [Dispose / giữ lại buffer đúng vòng đời]
```

**Các nguồn chi phí:**

1. **Snapshot/gather:** đọc `Transform.position`, `GetComponent` hoặc copy `List<Vector3>` sang `NativeArray<float3>`.
2. **Schedule:** tạo job struct, đẩy job và quản lý handle/dependency.
3. **Worker compute:** thuật toán thực sự, có thể tăng tốc nhờ nhiều lõi và Burst.
4. **Synchronization:** `Complete` có thể khiến main thread chờ; nếu gọi ngay thì hạn chế khả năng chạy chồng lấn.
5. **Apply/scatter:** đọc kết quả và thay `Renderer`, `Animator`, `Rigidbody`, AI state... trên main thread.
6. **Memory management:** tạo/hủy container, copy dữ liệu, cache miss và đòi hỏi đồng bộ ownership.

Việc đưa thuật toán sang worker **không loại bỏ chi phí gather/apply** nếu toàn bộ dữ liệu nguồn vẫn nằm trong GameObject rời rạc.

### 3.1. Ví dụ số học minh họa, không phải benchmark

| Khoản chi phí giả định | CPU loop | Job variant |
| --- | ---: | ---: |
| Snapshot dữ liệu từ Transform | 0,70 ms | 0,70 ms |
| Tính điểm cho các phần tử | 0,45 ms | 0,12 ms trên worker |
| Schedule + Complete/wait còn lại | 0 ms | 0,25 ms |
| Apply result | 0,30 ms | 0,30 ms |
| Tổng trên đường đo đơn giản, *nếu không overlap* | **1,45 ms** | **1,37 ms** |

Chênh lệch chỉ **0,08 ms** trong phép tính giả định này. Nếu snapshot hoặc wait tăng nhẹ, job có thể thua. Ngược lại, khi main thread làm việc độc lập trong lúc worker chạy, một phần chi phí có thể chồng lấn và không cộng thẳng được nữa.

**Không dùng bảng này làm ngưỡng thiết kế cho mọi máy.** Phải lấy số đo thật bằng Development Player/Profiler, giữ cùng Scene và cùng dữ liệu đầu vào.

### 3.2. Câu hỏi trước khi refactor

- CPU Profiler có chỉ ra vòng lặp đang nằm trên **critical path** của frame không?
- Input đã là `NativeArray` hoặc mảng unmanaged liên tục chưa? Nếu chưa, việc chuyển dạng tốn bao nhiêu?
- Mỗi iteration có **đọc dữ liệu bất biến** và ghi **một vùng output riêng** không?
- Có đủ phần tử và chi phí tính toán để bù schedule/wait không?
- Có thể **Schedule sớm – Complete muộn** hoặc dùng kết quả frame kế tiếp không?
- Có khả năng kiểm **kết quả giống CPU baseline** bằng test không?
- Chạy trên target CPU bao nhiêu lõi, Burst/backend/platform nào? Thiết bị yếu có ưu tiên worker khác không?

Nếu hầu hết câu trả lời là “chưa rõ”, **đo và cải thiện cấu trúc dữ liệu trước**, đừng di chuyển code chỉ vì muốn dùng công nghệ mới.

## 4. Hợp đồng dữ liệu: phần nào ở main thread, phần nào ở job?

Unity GameObjects và nhiều API UnityEngine có **quy tắc truy cập luồng riêng**; không được tùy tiện đọc/sửa `Transform`, `Animator`, `Rigidbody`, `SceneManager` hoặc `GameObject` bên trong `Execute` của một job.

| Được chuẩn bị trên main thread | Có thể đưa vào job phù hợp | Phải quay về main thread |
| --- | --- | --- |
| Đọc vị trí GameObject, trạng thái gameplay, dữ liệu ScriptableObject. | `float3`, `float`, `int`, struct unmanaged, `NativeArray<T>` an toàn. | Gọi API GameObject/Component, phát event gameplay, cập nhật UI. |
| Chuyển kết quả nguồn sang snapshot. | Toán học thuần bằng `Unity.Mathematics`, thao tác per-index. | Áp dụng damage/quest/network side effect có chủ sở hữu. |
| Tạo containers và định nghĩa dependencies. | Đọc array `[ReadOnly]`; ghi output riêng theo index. | Đọc kết quả sau `Complete` và kiểm logic cuối. |

Đừng đưa vào job:

- `Transform[]` hay `List<MonoBehaviour>` như một mảng managed và gọi method của Component.
- `string`, class object reference, closure, delegate hoặc tạo GC managed objects trong `Execute`.
- Mutable static data, global singleton, `UnityEngine.Random`, Debug.Log mỗi iteration hoặc gọi API Scene.
- Một `NativeArray` vừa bị job ghi vừa bị main thread đọc/ghi khi chưa `Complete`.

**Ngoại lệ có hợp đồng riêng:** `IJobParallelForTransform` cùng `TransformAccessArray` hỗ trợ một số thao tác Transform qua job-specialized API. Nó **không đồng nghĩa mọi API UnityEngine đều được phép gọi trên worker**; cần xét giới hạn phiên bản, sync/ownership và benchmark riêng.

### 4.1. AoS và SoA

Ví dụ dữ liệu NPC gồm position, speed, health và trạng thái animation:

- **AoS (Array of Structures):** `NativeArray<NpcData>` với các trường unmanaged; tiện khi một job dùng phần lớn trường.
- **SoA (Structure of Arrays):** `NativeArray<float3> positions`, `NativeArray<float> speeds`, `NativeArray<int> health`; tiện khi mỗi job chỉ cần một vài trường, giúp truy cập liên tục.

Chọn layout dựa trên **hướng đọc thực tế** và profiling cache, không áp một công thức chung cho mọi hệ. Khi chỉ cần tính khoảng cách, sao chép cả `NpcData` lớn có thể thừa; `positions` riêng thường dễ hiểu hơn.

## 5. Job types, batch size và phụ thuộc

| Kiểu | Đặc điểm | Phù hợp |
| --- | --- | --- |
| `IJob` | Một `Execute()`; chạy một job theo đơn vị công việc. | Bước tổng hợp/chuẩn bị cần thực hiện tuần tự, nhưng có thể overlap với job khác. |
| `IJobParallelFor` | `Execute(int index)` chạy trên các chỉ số, chia batches. | Cùng một phép tính độc lập trên mảng lớn. |
| `IJobFor` | Có thể `Run`, `Schedule` tuần tự hoặc `ScheduleParallel` theo API version. | Linh hoạt chuyển một vòng for sang job; kiểm version package/Editor. |
| `IJobParallelForTransform` | Làm việc với `TransformAccessArray` theo contract riêng. | Nhu cầu Transform chuyên biệt sau khi đánh giá sync/cost. |

**`IJobParallelFor` không bảo đảm từng index chạy đúng một thread cố định hoặc theo thứ tự tăng dần.** Mỗi `Execute(i)` phải độc lập về dữ liệu ghi và không dựa vào kết quả `Execute(i-1)` chưa được đồng bộ.

### 5.1. Batch size không phải số lượng worker

Khi gọi `job.Schedule(length, batchSize)`, Unity chia iterations thành nhiều nhóm. Một batch nhỏ cho phép cân bằng tải tốt khi từng iteration nặng hoặc độ dài công việc thay đổi, nhưng tăng overhead phân phối; batch lớn giảm overhead nhưng có thể khiến cores không cân bằng.

| Tình huống | Thử nghiệm khởi đầu | Điều phải đo |
| --- | --- | --- |
| Mỗi iteration rất rẻ, mảng dài. | 32 hoặc 64. | Schedule overhead, worker utilization, total frame. |
| Mỗi iteration rất nặng. | 1, 4 hoặc 8. | Worker load imbalance, stall, batch scheduling cost. |
| Số phần tử rất nhỏ. | CPU loop hoặc `IJob.Run` để so tính đúng. | Nếu job overhead chiếm đa số, giữ CPU loop. |
| Chỉ một worker rảnh. | Không mặc định chọn batch 1. | Scheduling/other jobs trên target. |

Đây chỉ là **điểm bắt đầu A/B**, không phải khuyến nghị cứng. Đừng cấu hình batch size bằng số CPU cores rồi coi đó là số thread chính xác: engine phân phối batches dựa trên scheduler và tài nguyên đang có.

### 5.2. Phụ thuộc dữ liệu

Giả sử Job A ghi `distances`, Job B phân loại kết quả theo `distances`. Phải **chuyển JobHandle của A thành dependency của B**, rồi `Complete` handle cuối khi cần đọc:

```csharp
JobHandle aHandle = distanceJob.Schedule(count, 64);
JobHandle bHandle = classifyJob.Schedule(count, 64, aHandle);

// Chỉ khi cần đọc kết quả trên main thread:
bHandle.Complete();
```

Mã này minh họa **cách Schedule job dependency**, không phải snippet chạy độc lập: `distanceJob`, `classifyJob` và `count` cần được khởi tạo đúng. Hai job không nên sửa cùng buffer trái luật mà không khai báo dependency. Có thể dùng `JobHandle.CombineDependencies` để chờ nhiều nhánh độc lập trước job tổng hợp.

**`IsCompleted == true` không thay `Complete()`.** Sau khi hoàn tất, `Complete` trả lại quyền truy cập các NativeContainer cho main thread và cập nhật bookkeeping của safety system.

## 6. NativeArray, allocator và quy tắc ownership

`NativeArray<T>` chứa phần tử unmanaged trong vùng nhớ native, dùng được giữa main thread và jobs **qua safety system**. Nó **không được garbage collector tự giải phóng theo vòng đời MonoBehaviour**: phải quản lý explicit.

| Allocator | Vòng đời dự kiến | Cách dùng hợp lý |
| --- | --- | --- |
| `Allocator.Temp` | Rất ngắn, thông thường trong một callback/frame. | Scratch trên main thread; **không truyền Temp container vào scheduled jobs** theo hướng dẫn allocator. |
| `Allocator.TempJob` | Dữ liệu tạm dùng cho jobs, **giải phóng trong vòng tối đa 4 frame**. | Một batch/tác vụ ngắn, kết quả sớm. |
| `Allocator.Persistent` | Không có giới hạn 4 frame; phải tự dispose khi không cần. | Buffer dùng lại trong nhiều frame, streaming lâu dài. |

**Không dùng `Allocator.TempJob` cho field giữ cả trăm frame**: Unity có thể cảnh báo leak hoặc vượt vòng đời hợp lệ. Bài lab dùng `Persistent` và tái sử dụng hai buffer, tránh allocate/dispose mỗi frame.

### 6.1. Quy tắc 3 bước không được vi phạm

1. Main thread **ghi toàn bộ input** trước khi `Schedule`.
2. Trong khi job còn chạy, main thread **không đụng input/output** mà job đang sở hữu; các jobs khác chỉ được truy cập theo dependency/annotation cho phép.
3. **`Complete()` trước khi đọc output hoặc `Dispose()`**; khi disable/destroy owner, hoàn tất job đang pending rồi mới giải phóng.

Một số job có thể lên lịch giải phóng dữ liệu qua `Dispose(jobHandle)` và dependency chain, nhưng đó là workflow khác. Đừng dùng disposal bất đồng bộ khi chưa biết **ai chịu trách nhiệm theo dõi handle cuối**.

### 6.2. Race condition và annotation

```csharp
using Unity.Collections;
using Unity.Jobs;

public struct SafeFlagsJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float> Input;
    [WriteOnly] public NativeArray<byte> Flags;

    public void Execute(int index)
    {
        Flags[index] = (byte)(Input[index] > 0f ? 1 : 0);
    }
}
```

Mỗi iteration ghi đúng `Flags[index]` và chỉ đọc input, nên các index không tranh chấp cùng phần tử. Nếu tất cả iterations cùng làm `counter[0]++`, đó là **race condition**, không phải phép đếm an toàn.

Đừng vội thêm `[NativeDisableParallelForRestriction]` hoặc tắt safety checks để “sửa lỗi” truy cập. Cần thiết kế lại bằng **output per-index + reduction có dependency**, hoặc cấu trúc native/concurrency đã được Unity hỗ trợ với hợp đồng phù hợp.

## 7. Burst giúp gì và không giúp gì?

**Burst Compiler** biên dịch các job/hàm phù hợp thành mã native tối ưu, có thể tận dụng vectorization/SIMD. Nó thường hữu ích khi code là **toán học thuần trên unmanaged data**, ví dụ `math.lengthsq`, `math.dot`, biểu thức số và vòng lặp không cấp phát managed memory.

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

[BurstCompile]
public struct RadiusCheckJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> Positions;
    [WriteOnly] public NativeArray<byte> Inside;
    public float3 Center;
    public float RadiusSquared;

    public void Execute(int index)
    {
        float3 delta = Positions[index] - Center;
        Inside[index] = (byte)(
            math.lengthsq(delta) <= RadiusSquared ? 1 : 0);
    }
}
```

**Trong `Execute` không gọi `Transform.position` hoặc `GameObject.GetComponent`**. Job chỉ nhận struct và NativeArrays đã được chuẩn bị từ main thread.

**Đây là đoạn minh họa cùng kiểu `RadiusCheckJob` được đưa vào script đầy đủ ở mục 9.** Nếu làm bài lab, chỉ dùng bản định nghĩa tại mục 9; không tạo hai struct trùng tên trong cùng assembly.

Kiểm **Package Manager** có Burst và Mathematics package tương thích với Unity Editor/project; tùy template/version, chúng có thể đã được cài hoặc được mang tới qua dependency. Nếu chưa có, phải thêm package theo đúng cấu hình dự án trước khi biên dịch ví dụ `[BurstCompile]`.

**Đo đúng:** Burst trong Editor có thể có chi phí compilation/warm-up lần đầu và tùy chọn **Enable Compilation**, **Safety Checks**, đồng bộ compile. Kết quả ổn định cần loại giai đoạn warm-up, đo Player target, đối chiếu **Burst bật/tắt** nếu muốn biết riêng lợi ích của Burst. Đừng lấy thời gian compile khi mở Editor làm thời gian thực thi job.

**Burst không bảo đảm cải thiện** nếu workload chủ yếu là copy Transform, chờ GameObject API trên main, memory bandwidth/cache misses hoặc job chỉ chạy vài iteration.

## 8. Bài thực hành: kiểm tra bán kính quan sát của NPC

**Yêu cầu chức năng:** với mỗi `Transform` trong một danh sách NPC/điểm mục tiêu, kiểm khoảng cách bình phương tới một điểm `Center` có nhỏ hơn hoặc bằng `radius²`. Kết quả là `Inside[i]` bằng **1** nếu trong bán kính và **0** nếu ngoài.

Ta triển khai hai đường với **cùng dữ liệu đầu vào và kết quả logic**:

- **CPU mode:** main thread quét `NativeArray<float3>` sau khi đã snapshot.
- **Job mode:** main thread snapshot tương tự, sau đó `IJobParallelFor + Burst` tính `Inside[i]` trên workers; main thread đọc sau `Complete`.

Điểm cần học là **chi phí tổng**, không phải viết một AI combat system hoàn chỉnh. Trong game thật, kết quả này có thể đưa vào **perception/target selection** hoặc xác định NPC nào cần cập nhật AI xa/gần; việc áp dụng cho Animator, audio, network, gameplay vẫn thuộc hệ xử lý có chủ sở hữu trên main thread.

### 8.1. Chuẩn bị Scene

1. Tạo Scene `CpuJobsDecisionLab` có `Main Camera`, một Empty `JobsLab` và một Empty `Observer`.
2. Tạo 200–1.000 Sphere/Capsule hoặc Empty GameObject đại diện các mục tiêu và kéo Transform của chúng vào mảng **Targets** trên `JobsLab`. Để hạn chế ảnh hưởng Rendering/Physics, **ưu tiên Empty** có Transform trong bài đo CPU này.
3. Đặt `Observer` ở khoảng giữa bản đồ, radius ví dụ **12 world units**.
4. Gắn script `RadiusJobEvaluation.cs` (phần 9) vào `JobsLab`; gán `Observer` và mảng Targets.
5. Chọn **Batch Size = 64**, bật `Use Job` trước, rồi chuyển sang CPU mode để so.
6. Chạy trong Editor **để kiểm logic trước**; muốn đánh giá hiệu năng, tạo **Development Build** và kết nối Profiler tới Player.

**Không tạo/hủy 1.000 GameObject mới mỗi Update** để kiểm phép tính: như vậy bạn đang đo Instantiate/Destroy và GC, không đo lựa chọn Job System.

## 9. Code đầy đủ — `RadiusJobEvaluation.cs`

Đây là một MonoBehaviour giữ **hai NativeArray Persistent** và một `IJobParallelFor`. Mỗi frame, `Update` snapshot vị trí trên main thread; `LateUpdate` hoàn tất job và tổng hợp kết quả. Nhờ vậy bạn có thể nhìn riêng các bước **Snapshot / CPU Loop / Schedule / Complete / Apply** bằng `ProfilerMarker`.

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using Unity.Profiling;
using UnityEngine;

[BurstCompile]
public struct RadiusCheckJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> Positions;
    [WriteOnly] public NativeArray<byte> Inside;
    public float3 Center;
    public float RadiusSquared;

    public void Execute(int index)
    {
        float3 delta = Positions[index] - Center;
        Inside[index] = (byte)(
            math.lengthsq(delta) <= RadiusSquared ? 1 : 0);
    }
}

public sealed class RadiusJobEvaluation : MonoBehaviour
{
    [Header("Scene inputs (main thread only)")]
    [SerializeField] private Transform[] targets;
    [SerializeField] private Transform observer;
    [SerializeField, Min(0.01f)] private float radius = 12f;

    [Header("A/B modes")]
    [SerializeField] private bool useJob = true;
    [SerializeField, Range(1, 256)] private int batchSize = 64;

    private static readonly ProfilerMarker SnapshotMarker =
        new ProfilerMarker("JobLab.Snapshot");
    private static readonly ProfilerMarker LoopMarker =
        new ProfilerMarker("JobLab.CpuLoop");
    private static readonly ProfilerMarker ScheduleMarker =
        new ProfilerMarker("JobLab.Schedule");
    private static readonly ProfilerMarker CompleteMarker =
        new ProfilerMarker("JobLab.Complete");
    private static readonly ProfilerMarker ApplyMarker =
        new ProfilerMarker("JobLab.Apply");

    private NativeArray<float3> positions;
    private NativeArray<byte> inside;
    private JobHandle pendingHandle;
    private bool hasPendingJob;

    // Chỉ dùng để theo dõi; không Debug.Log mỗi frame.
    public int LastInsideCount { get; private set; }

    private void OnEnable()
    {
        // Bài lab giả định mảng Targets KHÔNG đổi độ dài
        // trong Play Mode. Nếu đổi phải Complete + Dispose
        // + tạo lại buffers với độ dài mới.
        int count = targets == null ? 0 : targets.Length;
        if (count <= 0)
            return;

        positions = new NativeArray<float3>(
            count, Allocator.Persistent);
        inside = new NativeArray<byte>(
            count, Allocator.Persistent);
    }

    private void Update()
    {
        if (!positions.IsCreated || hasPendingJob)
            return;

        float3 center;
        float radiusSquared = radius * radius;

        using (SnapshotMarker.Auto())
        {
            Vector3 world = observer != null
                ? observer.position : transform.position;

            center = new float3(world.x, world.y, world.z);

            for (int i = 0; i < positions.Length; i++)
            {
                Transform t = targets[i];
                if (t != null)
                {
                    Vector3 p = t.position;
                    positions[i] = new float3(p.x, p.y, p.z);
                }
                else
                {
                    // Null targets được xem là ngoài bán kính.
                    positions[i] = new float3(1e20f);
                }
            }
        }

        if (useJob)
        {
            var job = new RadiusCheckJob
            {
                Positions = positions,
                Inside = inside,
                Center = center,
                RadiusSquared = radiusSquared
            };

            using (ScheduleMarker.Auto())
            {
                pendingHandle = job.Schedule(
                    positions.Length, batchSize);
                hasPendingJob = true;
            }
        }
        else
        {
            using (LoopMarker.Auto())
            {
                // Cùng công thức, cùng input với Job variant.
                for (int i = 0; i < positions.Length; i++)
                {
                    float3 delta = positions[i] - center;
                    inside[i] = (byte)(
                        math.lengthsq(delta) <= radiusSquared
                            ? 1 : 0);
                }
            }
        }
    }

    private void LateUpdate()
    {
        if (!inside.IsCreated)
            return;

        if (hasPendingJob)
        {
            using (CompleteMarker.Auto())
            {
                // Quyền đọc NativeArray trở lại main thread.
                pendingHandle.Complete();
            }

            hasPendingJob = false;
        }

        using (ApplyMarker.Auto())
        {
            int count = 0;
            for (int i = 0; i < inside.Length; i++)
                count += inside[i];

            LastInsideCount = count;
        }
    }

    private void OnDisable()
    {
        // Không được Dispose khi job vẫn có quyền truy cập.
        if (hasPendingJob)
        {
            pendingHandle.Complete();
            hasPendingJob = false;
        }

        if (positions.IsCreated)
            positions.Dispose();
        if (inside.IsCreated)
            inside.Dispose();

        LastInsideCount = 0;
    }
}
```

### 9.1. Đọc code theo luồng dữ liệu

| Giai đoạn | Thực thi ở đâu? | Vì sao? |
| --- | --- | --- |
| `OnEnable` | Main thread. | Tạo NativeArrays một lần và giữ owner. |
| `Snapshot` trong `Update` | Main thread. | Đọc `Transform.position` đúng nơi được phép. |
| `CpuLoop` | Main thread. | Baseline so cùng input/formula. |
| `Schedule` | Main thread. | Phát lệnh Job System và nhận handle. |
| `RadiusCheckJob.Execute(i)` | Job worker hoặc thread do scheduler chọn. | Chỉ đọc vị trí và ghi `Inside[i]`; không đụng Unity Object. |
| `Complete` | Main thread. | Chờ nếu cần, trả quyền truy cập NativeArray trước khi đọc. |
| `Apply` trong `LateUpdate` | Main thread. | Tính count kết quả, có thể thay bằng cập nhật AI thật trong bản game. |
| `OnDisable` | Main thread. | Hoàn tất job pending rồi Dispose native buffers. |

**Vì sao không gọi `Complete` ngay trong `Update`?** Tách tới `LateUpdate` cho phép có khoảng thời gian **các hệ khác trong frame** làm việc. Tuy nhiên, **không bảo đảm worker đã thực sự chạy chồng lấn**: Unity có cơ chế batch/flush và các callback có thứ tự riêng. Hãy đọc Profiler Timeline. Với workload nhỏ, `Complete` có thể vẫn chờ gần toàn bộ thời gian job hoặc job được thực thi ở main thread tùy scheduling.

### 9.2. Lưu ý batch flushing

`Schedule` có thể chỉ đưa công việc vào hàng đợi nội bộ; `JobHandle.ScheduleBatchedJobs()` giúp đẩy batch tới worker sớm khi cần tận dụng khoảng main-thread work độc lập. Nhưng **flush có overhead**; không gọi nó bên trong mỗi iteration hoặc mỗi job nhỏ mà không benchmark. Với một nhóm nhiều jobs, thường schedule nhóm trước rồi flush khi phù hợp. `Complete` cũng bảo đảm job được chạy/hoàn tất trước khi tiếp tục.

Ví dụ gọi **một lần sau khi lập lịch cả nhóm**, nếu đo chứng minh cần:

```csharp
JobHandle handleA = jobA.Schedule(count, 64);
JobHandle handleB = jobB.Schedule(count, 64);

// Chỉ khi thật sự muốn job bắt đầu trước công việc main khác.
JobHandle.ScheduleBatchedJobs();

// ... main thread làm công việc độc lập ...
JobHandle.CombineDependencies(handleA, handleB).Complete();
```

Đây là **minh họa mô hình scheduling**, không phải code hoàn chỉnh: `jobA` và `jobB` phải dùng các buffer độc lập hoặc dependency hợp lệ. Đừng lạm dụng flush khi engine/DOTS đã xử lý batching thích hợp.

### 9.3. Một giới hạn cố ý của bài lab

Mảng `targets` có độ dài cố định sau `OnEnable`. Nếu gameplay thêm/bớt NPC động hoặc đổi `targets` trong Play Mode, **không tiếp tục dùng buffer cũ theo index mới**; cần Complete job pending, Dispose buffer cũ, tạo buffer mới hoặc dùng data manager có capacity và activeCount được quản lý.

Null Transform được map thành một vị trí rất xa để không được đếm trong bán kính thông thường; nếu ứng dụng dùng tọa độ thiên văn/thế giới vô hạn, hãy thêm **bit active/valid** riêng thay vì dùng sentinel. Bài lab cũng không chuyển logic damage/quest/Renderer sang job; nó chỉ chuyển **phép tính thuần**.

## 10. Hai dạng cải tiến sau khi bài lab chạy đúng

### 10.1. Đưa dữ liệu đầu vào vào native memory từ nguồn gốc

Trong bài lab, chi phí `Snapshot` luôn đọc một mảng Transform mỗi frame. Nếu hệ AI/boids/projectiles đã lưu `positions` trong NativeArrays và những hệ đó là nguồn dữ liệu gốc, job có thể **dùng trực tiếp** thay vì copy qua lại:

```text
Source-of-truth vị trí trong NativeArray
            │
            ├── Job chuyển động (ghi Positions)
            │         │ JobHandle dependency
            └────────► Job kiểm bán kính (đọc Positions)
                          │
                          └─► Apply gameplay khi cần
```

Đây mới là **lợi ích từ thiết kế dữ liệu**: không phải tìm cách gọi `Transform.position` song song, mà tránh buộc mọi phép tính phải quay về managed GameObject từng iteration. Nhưng với game dùng Physics Rigidbody/CharacterController làm nguồn sự thật vị trí, phải đồng bộ giữa nguồn native và Physics theo hợp đồng rõ ràng; không tạo **hai bản vị trí cùng có quyền quyết định**.

### 10.2. Chuyển phép tổng hợp (reduction) sang job riêng khi xứng đáng

Hiện tại `LateUpdate` quét tất cả `inside` để đếm. Khi dữ liệu rất lớn, có thể tạo **một `IJob` tổng hợp** phụ thuộc vào `RadiusCheckJob`:

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;

[BurstCompile]
public struct CountInsideJob : IJob
{
    [ReadOnly] public NativeArray<byte> Inside;
    public NativeArray<int> Result; // độ dài ít nhất 1

    public void Execute()
    {
        int sum = 0;
        for (int i = 0; i < Inside.Length; i++)
            sum += Inside[i];

        Result[0] = sum;
    }
}
```

Lên lịch kiểu **phụ thuộc A → B**:

```csharp
// Giả sử positions/inside/result đã có và đủ capacity.
JobHandle radiusHandle =
    radiusJob.Schedule(positions.Length, 64);

JobHandle countHandle = new CountInsideJob
{
    Inside = inside,
    Result = result
}.Schedule(radiusHandle);

// Khi main thread thực sự cần LastInsideCount:
countHandle.Complete();
int insideCount = result[0];
```

**Đây là snippet mở rộng**, không dán thêm nguyên khối vào class bài lab mà không tích hợp ownership của `result`, `radiusJob` và thứ tự lifecycle. Job B đọc `Inside` **sau khi Job A đã ghi xong** nhờ dependency; main chỉ đọc `Result[0]` sau `Complete`. Một `IJob` reduction đơn luồng cũng có thể trở thành bottleneck; với dữ liệu rất lớn, có thể phân nhóm partial sums rồi reduction thứ hai. **Không cho mọi `IJobParallelFor.Execute` ghi `Result[0]++`** vì sẽ race.

### 10.3. Chấp nhận một frame latency khi gameplay cho phép

Nếu hệ perception không cần phản ứng ngay frame hiện tại, có thể **Schedule frame N → Apply frame N+1**. Cách này mở rộng khoảng overlap nhưng bắt buộc:

- Dùng **hai hoặc nhiều buffers** cho input/output theo vòng, không ghi đè buffer mà job N đang đọc.
- Giữ `JobHandle` cùng **phiên bản snapshot/tick ID**; không áp kết quả cũ cho NPC đã despawn hoặc mục tiêu mới.
- Giải quyết thứ tự **spawn/despawn**, thay đổi array length và Scene unload khi job còn pending.
- Định nghĩa mức trễ gameplay cho phép (ví dụ AI nhìn thấy người chơi muộn một frame) và kiểm trên FPS thấp.

**Không dùng pipeline trễ một frame** cho logic yêu cầu quyết định chính xác tức thì, chẳng hạn xác thực hit authoritative hoặc điều kiện vật lý không được phép bỏ qua.

## 11. Đo A/B có kiểm soát trong Profiler

### 11.1. Các chế độ cần so

| Biến thể | Phần tính toán | Input/Output | Mục tiêu kiểm |
| --- | --- | --- | --- |
| **A — CPU baseline** | `for` với `math.lengthsq` trên main. | Cùng `NativeArray` snapshot và output. | Chi phí tuần tự, kết quả chuẩn. |
| **B — Job + Burst** | `IJobParallelFor` `[BurstCompile]`. | Cùng snapshot/output. | Hiệu quả sau schedule/wait. |
| **C — Job với batching khác** | Batch 1 / 8 / 32 / 64 / 128. | Cùng input/logic. | Thử balance vs overhead. |
| **D — giảm snapshot** | Dữ liệu đã ở native buffer (nếu dự án có). | Không còn đọc Transform từng frame. | Đo lợi ích tái cấu trúc dữ liệu. |
| **E — latency frame N+1** | Worker chạy chồng lấn, không Complete sớm. | Double-buffer. | Đổi latency để giảm main-thread stall. |

**Bài lab đầy đủ cho A/B/C**. D và E là hướng kiến trúc để nghiên cứu nếu sản phẩm có nhu cầu và dữ liệu tương thích, không phải lựa chọn tự động tốt hơn.

### 11.2. Bộ marker cần quan sát

- **`JobLab.Snapshot`**: chi phí đọc Transform và chuyển sang unmanaged.
- **`JobLab.CpuLoop`**: baseline của thuật toán thuần.
- **`JobLab.Schedule`**: chi phí lập lịch/dispatch.
- **`JobLab.Complete`**: thời gian main thread ở điểm chờ/đồng bộ; **không đồng nhất** với tổng CPU worker đã dùng.
- **`JobLab.Apply`**: quét kết quả trên main.
- Các marker trong **Job Worker thread** do hệ thống/Profiler cung cấp: xem job thực sự chạy, dependency và mức sử dụng worker.

Nếu marker `JobLab.Complete` chiếm nhiều thời gian, đừng suy job code tự nó đắt: có thể là **job chưa bắt đầu chạy, đang đợi dependency, worker bận** hoặc điểm chờ đặt quá sớm. Chuyển sang Timeline để xem các lane theo **cùng trục thời gian**.

### 11.3. Quy trình benchmark từng bước

1. **Test tính đúng** ở tập 5–10 vị trí biết trước; kết quả CPU và Job phải cùng vector flags/count.
2. Tạo **Development Player** của cùng Scene/target, cố định quality, resolution, active target count, job batch, VSync/target FPS và camera.
3. Chạy qua **warm-up của Burst**, khởi tạo các Transform/buffers xong; không lấy frame đầu để báo kết quả steady-state.
4. Ghi một capture **200–500 frame** cho CPU, rồi cùng capture length cho Job.
5. Xem **CPU Usage Timeline** Main/Worker lanes; tìm `JobLab.Schedule`, `JobLab.Complete` và các jobs.
6. Xem **Hierarchy** với `Total / Self / Calls / GC Alloc`; kiểm setup không cấp phát NativeArray mỗi frame.
7. Ghi **median/p95 frame time**, main active time, complete wait và số liệu memory của cả hai.
8. Tăng target count theo các mức phù hợp (**20, 200, 2.000, 20.000** nếu thiết bị chịu được) và thử 2–3 batch sizes. Dùng cùng đầu vào cho hai biến thể.
9. Kiểm **kết quả gameplay** không khác, ví dụ số target trong bán kính và thời điểm AI nhận thông tin.
10. Kết luận dựa trên **cả frame time + độ đúng + độ phức tạp bảo trì**, không chỉ “Job Worker đã bận”.

**Đừng bật Deep Profile rồi dùng số đo đó làm baseline.** Deep Profile thay đổi overhead đáng kể; chỉ dùng khi cần truy nguyên call path, sau đó đo lại với profiler bình thường.

### 11.4. Mẫu bảng ghi chép

| Biến thể | Target count | Batch | Median frame ms | p95 frame ms | Snapshot ms | Complete wait ms | GC/frame | Kết quả đúng? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| CPU | 200 | — | … | … | … | — | … | … |
| Job + Burst | 200 | 64 | … | … | … | … | … | … |
| CPU | 20.000 | — | … | … | … | — | … | … |
| Job + Burst | 20.000 | 64 | … | … | … | … | … | … |
| Job + Burst | 20.000 | 16 | … | … | … | … | … | … |

Các dấu **…** là **ô chờ số liệu thật**. Không được điền kết quả giả định và gắn nhãn benchmark Unity. Nếu mục tiêu thiết bị là mobile, kiểm throttling nhiệt/battery và so các run tương đương.

## 12. Phân tích kết quả theo critical path

```mermaid
flowchart TD
    A["Profiler cho thấy CPU cost đáng kể?"]
    B{"Dữ liệu độc lập,<br/>unmanaged/batch được?"}
    C["Tối ưu CPU loop/algorithm<br/>và giảm calls trước"]
    D{"Snapshot + schedule + wait<br/>có nhỏ hơn phần tiết kiệm?"}
    E["Giữ CPU loop hoặc đổi<br/>nguồn dữ liệu/giảm copy"]
    F{"Job đúng logic và<br/>p95/frame tốt hơn trên target?"}
    G["Giữ Job System + Burst<br/>với lifecycle rõ"]
    H["Rollback/điều chỉnh<br/>batch, timing hoặc thuật toán"]
    A -->|"Không"| C
    A -->|"Có"| B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có thể"| F
    F -->|"Có"| G
    F -->|"Không"| H
```

### 12.1. Khi Job nhanh trong marker nhưng FPS không tăng

Ví dụ giả định: CPU loop từ **2,0 ms** xuống worker compute **0,4 ms**, nhưng `Snapshot` vẫn **1,6 ms**, `Apply` **1,5 ms** và main thread còn đợi render/GPU. Frame time có thể gần như không đổi. Đây không phải bug của Job System; bạn đã tối ưu **một phần không chi phối critical path**.

### 12.2. Khi Job khiến frame chậm hơn

Các khả năng điển hình:

- N quá nhỏ; chi phí schedule/Complete nhiều hơn vòng for.
- Ghi `NativeArray` từ managed data lặp lại mỗi frame trong khi CPU baseline trước đó đọc trực tiếp.
- `Complete` ngay sau `Schedule`, main không làm việc khác.
- Batch quá nhỏ, nhiều job ít việc.
- Job có dependencies nối chuỗi, không có phần thực sự chạy song song.
- Worker đang bận bởi Animation/Physics/Jobs khác; phân phối việc làm tăng contention.
- Memory layout/cache kém hoặc kết quả phải copy/scatter quá tốn.
- Burst chưa được bật/đúng package, đang đo warm-up hoặc safety checks/Editor overhead khác.

**Đừng khắc phục bằng cách tắt mọi safety checks trước khi chứng minh dữ liệu đúng.** Cần sửa ownership, phụ thuộc và đo lại. Safety checks cũng phục vụ phát hiện lỗi race/access ngoài phạm vi.

## 13. Ranh giới với Physics, Transform, gameplay và các hệ khác

### 13.1. Physics queries và raycast

Không được gọi tùy ý `Physics.Raycast`/`Physics2D.Raycast` trong `Execute` như một phương thức UnityEngine thread-safe mặc định. Unity cung cấp những **batch query APIs** như `RaycastCommand.ScheduleBatch` cho trường hợp được hỗ trợ, nhưng chúng có **hợp đồng riêng, dữ liệu input/output riêng** và cost riêng; phải kiểm đúng bản Unity/Physics API.

Ví dụ tình huống:

- 10 tia ray cho gameplay mỗi frame: `Physics.Raycast` trực tiếp có thể đơn giản và rẻ hơn.
- 10.000 ray độc lập: xem `RaycastCommand`, batching/scheduling và collider world synchronization thay vì tự gọi Physics API trong `IJobParallelFor`.

**Không gộp** phép kiểm khoảng cách thuần với physics collision có liên quan Scene/Collider. Khoảng cách từ điểm tới điểm không chứng minh không có tường chắn giữa hai điểm.

### 13.2. Đổi Transform/Rigidbody sau job

Output có thể dùng để ra quyết định AI, nhưng chuyển động thực cần đúng owner:

- `Rigidbody` / `Rigidbody2D` được điều khiển trong **chu kỳ Physics** phù hợp với controller, không trực tiếp thay `transform.position` từ job.
- `NavMeshAgent`, `Animator`, `AudioSource`, UI và network side effects thường được áp dụng ở main thread theo API contract.
- Nếu dùng `IJobParallelForTransform`, chỉ dùng những operations được hỗ trợ qua `TransformAccess` và kiểm hiệu quả của việc đồng bộ/ghi Transform.
- Gameplay authoritative cần xác nhận lại điều kiện khi áp dụng **kết quả đã tính từ snapshot cũ**, nhất là nếu cho phép latency một frame.

### 13.3. Job System khác DOTS/ECS

**Không bắt buộc phải chuyển cả game sang ECS** để dùng `Unity.Jobs` và Burst. MonoBehaviour có thể snapshot dữ liệu, schedule job rồi dùng kết quả. Tuy nhiên, khi số lượng đối tượng tăng rất lớn, **kiến trúc dữ liệu gốc** mới quyết định bạn được lợi bao nhiêu từ CPU cache và song song hóa. ECS/DOTS cung cấp workflow dữ liệu/job khác, kèm chi phí học và migration; chỉ đánh giá nếu phạm vi dự án thật sự cần.

## 14. Kiểm thử tính đúng, vòng đời và lỗi cạnh tranh

### 14.1. Ma trận kiểm thử

| Kịch bản | Kỳ vọng | Rủi ro kiểm tra |
| --- | --- | --- |
| Mảng Targets rỗng. | Không Schedule/Dispose sai, `LastInsideCount = 0`. | NativeArray độ dài 0, uninitialized handle. |
| Một target đúng tại Center. | Bên trong bán kính. | So sánh `<=` và delta. |
| Target đúng trên biên `radius`. | Được đếm vì dùng `<= radius²`. | Sai số float; với ca kiểm tuyệt đối chọn tọa độ biểu diễn được. |
| Target ngoài radius. | Flag = 0. | Mọi iteration ghi output. |
| Target bị Destroy/để null. | Không được đếm, không NullReferenceException. | Snapshot trước job, sentinel/valid bits. |
| CPU vs Job cùng dữ liệu. | Từng flag và `LastInsideCount` khớp. | Khác input vì Transform di chuyển giữa hai captures. |
| Tắt component sau Schedule, trước LateUpdate. | `OnDisable` Complete rồi Dispose an toàn. | Native memory leak, unsafe access. |
| Đổi `useJob` lúc Play Mode. | Frame mới chạy đường đã chọn; output hợp lệ. | Job pending ở frame trước phải được Complete. |
| Thay độ dài Targets khi đang chạy. | Demo **không hỗ trợ**; cần reallocate có kiểm soát. | Buffer length mismatch/ngoài bounds. |
| Hai jobs cùng ghi một output index. | Không được phép nếu thiếu chiến lược synchronization. | Data race, nondeterminism. |
| Tăng 200 → 20.000 mục tiêu. | CPU và Job giữ đúng kết quả; hiệu năng phải đo. | Overhead và memory thay đổi. |
| Burst bật/tắt trong môi trường thử. | Kết quả trong tolerance phù hợp. | Float precision/order khác trong phép tính phức tạp. |
| Pause/Unload Scene khi job pending. | Owner Complete/Dispose; không apply kết quả vào object đã hủy. | Lifecycle mismatch. |

### 14.2. Kiểm kết quả với dữ liệu có thể tính bằng tay

Đặt `Center = (0,0,0)` và `radius = 5`:

| Target position | Distance squared | Flag mong đợi |
| --- | ---: | ---: |
| `(0,0,0)` | 0 | 1 |
| `(3,0,4)` | 25 | 1 |
| `(5,0,1)` | 26 | 0 |
| `(-2,0,1)` | 5 | 1 |
| `(0,6,0)` | 36 | 0 |

Kết quả count là **3**, bất kể chạy `for` trên main hay `IJobParallelFor`. Nên tạo một **unit/Play Mode test** cấp dữ liệu cố định và kiểm từng phần tử, thay vì dùng vị trí Transform thay đổi khiến test không tái hiện.

Nếu bật chế độ tối ưu số thực Burst có thể thay thứ tự phép toán, hãy dùng **tolerance rõ ràng** cho thuật toán float phức tạp; tránh so chính xác từng bit trong tính toán không được bảo đảm đồng nhất giữa các target CPU.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Unity.Burst` / `Unity.Mathematics` không nhận ra namespace. | Package chưa có hoặc asmdef chưa tham chiếu. | Kiểm Package Manager, asmdef và phiên bản tương thích. |
| Job compile lỗi do `Transform`/`List<T>`. | Managed/Unity Object trong job struct. | Snapshot sang unmanaged structs/NativeArray trước Schedule. |
| Main thread báo đang truy cập NativeArray đang dùng bởi job. | Đọc/ghi trước `Complete` hoặc thiếu dependency. | Hoàn tất handle hoặc lên lịch dependency đúng. |
| `NativeArray has been deallocated`. | Dispose khi worker còn dùng buffer. | `Complete` trước khi Dispose; theo dõi owner. |
| Warning TempJob lifetime. | Giữ Allocator.TempJob quá số frame cho phép. | Dispose trong 4 frame hoặc dùng Persistent đúng lifecycle. |
| Job output ngẫu nhiên sau nhiều run. | Shared writes/race hoặc đọc input đang bị sửa. | Ghi per-index, dùng ReadOnly và dependency; không tắt safety checks để che lỗi. |
| Job không làm nhanh hơn CPU loop. | Workload nhỏ, snapshot/wait/apply lấn át. | Đo end-to-end, giảm data copy, cân nhắc giữ CPU. |
| `Complete` dài. | Job chưa chạy, worker bận, dependency dài, Complete quá sớm. | Đọc Timeline worker lanes, Schedule sớm, giảm critical path. |
| Job không chạy chồng lấn. | Scheduler batching/flush, không có main work độc lập. | Kiểm `ScheduleBatchedJobs` có đáng dùng hoặc chuyển Apply sang frame sau. |
| GC Alloc không giảm. | Cấp phát managed vẫn xảy ra trong snapshot/apply. | Sort GC Alloc, xác định caller; NativeArray không tự xóa managed allocations khác. |
| Burst marker không cải thiện. | Chưa warm-up, ít tính toán, memory bandwidth hoặc safety mode khác. | A/B Burst on/off trong Player và giữ cấu hình tương đương. |
| Native memory tăng sau nhiều Scene. | Persistent buffers không được Dispose/owner sống lâu. | Kiểm OnDisable/OnDestroy và memory snapshots. |
| NPC bị phát hiện trễ sau refactor. | Kết quả snapshot từ frame trước. | Đánh giá latency, xác nhận tick ID trước apply. |
| Số NPC được đếm sai khi despawn. | Targets đổi độ dài/identity trong lúc job pending. | Stable index/ID, reallocate có Complete, active mask. |
| Ứng dụng giật khi nhiều job. | Batch quá nhỏ, worker contention, job dependencies tạo stall. | Profile Main+Worker, thử giảm jobs/đổi thời điểm. |
| Build target lỗi dù Editor chạy. | Burst/platform/package/API hoặc assembly config khác. | Build trên target sớm, kiểm compile và Burst support. |

**Trình tự debug:** **đúng dữ liệu và thuật toán chưa? → snapshot/array length → native ownership → job dependency → worker timeline/Complete wait → Burst/batch settings → frame p95 và gameplay outcome**. Khi có lỗi an toàn bộ nhớ, sửa **ownership/synchronization trước**, không tối ưu tiếp trên dữ liệu có thể sai.

## 16. Bài tập tự kiểm tra

Các tình huống **độc lập**. Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Có nên dùng job?

Một menu có 25 Button, mỗi frame chỉ kiểm một bool để bật/tắt trạng thái. Có nên chuyển sang `IJobParallelFor`? Nêu ít nhất hai yếu tố cần so.

### Bài 2 — Tính toán và việc chuẩn bị dữ liệu

CPU loop tốn 0,6 ms; Job worker compute chỉ còn 0,2 ms nhưng snapshot Transform 0,5 ms và Schedule/Complete 0,3 ms **đều là chi phí mới của Job variant**, còn CPU baseline không cần snapshot. Trong trường hợp không overlap và Apply như nhau, phương án nào có tổng chi phí phần đang so thấp hơn?

### Bài 3 — Truy cập UnityEngine

Một job cố giữ `Transform[] targets` và gọi `targets[index].position` trong `Execute`. Vì sao thiết kế này sai? Hãy nêu cách chuyển đổi.

### Bài 4 — Race condition

100 iterations cùng thực hiện `counter[0]++` trong `IJobParallelFor`. Kết quả có chắc 100 không? Hãy đề xuất một cách đếm an toàn không dùng managed lock trong job.

### Bài 5 — Ownership

Một `NativeArray<float3>` được tạo bằng `Allocator.TempJob` ở frame 1 và giữ đến frame 20. Vi phạm quy tắc gì? Nếu muốn buffer dùng lại nhiều frame, nên chọn allocator/lifecycle nào?

### Bài 6 — JobHandle

Job A ghi mảng positions, Job B đọc positions để tính distances. Nếu Schedule B mà không truyền handle của A, có đảm bảo kết quả mới nhất không? Cần làm gì trước khi main đọc distances?

### Bài 7 — Batch

Bạn chọn batch 1 cho 100.000 phép cộng rất đơn giản. Có chắc nhanh nhất không? Vì sao batch 32/64 là ứng viên thử?

### Bài 8 — Complete wait

`JobLab.Complete` dài trong Profiler, nhưng worker bắt đầu chạy muộn. Hai cách cải thiện lịch thực thi có thể thử là gì? Điều kiện quan trọng của cách tăng overlap?

### Bài 9 — Kiểm số học

Với Center `(0,0,0)` và radius = 5, xét các mục tiêu `(0,0,0)`, `(3,0,4)`, `(5,0,1)`, `(-2,0,1)`, `(0,6,0)`. Có bao nhiêu mục tiêu nằm trong vùng nếu điều kiện là `distance² <= radius²`?

### Bài 10 — Kết luận đo

Trên target, CPU baseline median frame 15,8 ms, p95 21,0 ms; Job variant median 15,5 ms, p95 25,0 ms, cùng dữ liệu và cấu hình. Có nên kết luận Job nhanh hơn vì median giảm 0,3 ms không? Cần làm gì tiếp?

### Tự đối chiếu

1. **Bài 1:** Thường không. Tính toán quá ít; còn phải gọi API UI trên main thread. Chi phí snapshot/schedule/wait có thể lớn hơn CPU loop.
2. **Bài 2:** CPU **0,6 ms**; Job **0,5 + 0,2 + 0,3 = 1,0 ms** khi không overlap. Job chậm hơn **0,4 ms** cho phạm vi được nêu.
3. **Bài 3:** Job không được tùy tiện truy cập managed Unity Objects/Transform; đọc vị trí ở main thread vào `NativeArray<float3>`, Job chỉ thao tác dữ liệu thuần, áp dụng kết quả sau `Complete`.
4. **Bài 4:** Không. Ghi chung là data race. Ghi flags theo từng index rồi reduction bằng job phụ thuộc hoặc tổng hợp trên main sau Complete.
5. **Bài 5:** TempJob được thiết kế cho lifetime tối đa khoảng **4 frame**; dùng `Allocator.Persistent` cho buffer lâu dài và `Dispose` khi owner hết vòng đời, sau khi Complete pending job.
6. **Bài 6:** Không. Job B phải phụ thuộc A: `b.Schedule(..., aHandle)`; trước khi main đọc output, `bHandle.Complete()`.
7. **Bài 7:** Không. Batch 1 tăng overhead điều phối cho phép cộng rất rẻ; thử 32/64 hoặc batch khác và đo worker utilization/frame time trên target.
8. **Bài 8:** Schedule sớm và Complete muộn; cân nhắc flush batch một lần có kiểm soát hoặc pipeline kết quả sang frame sau. Phần main chạy xen giữa phải **không phụ thuộc vào output hoặc ghi buffer job đang sở hữu**.
9. **Bài 9:** **3 mục tiêu**: tâm, (3,0,4), (-2,0,1); hai điểm còn lại có distance² lần lượt 26 và 36 nên ngoài.
10. **Bài 10:** Chưa. Median tốt hơn nhẹ nhưng p95 tệ hơn, có thể xuất hiện stalls. Kiểm Complete wait/worker contention, đo lặp, thống kê spike, so gameplay đúng và thử scheduling/batch khác hoặc giữ CPU baseline.

## 17. Checklist và tài liệu tham khảo

- [ ] CPU Profiler chứng minh phần tính toán có ý nghĩa trên **critical path**, không tối ưu chỉ vì vòng lặp dài.
- [ ] Có CPU baseline cùng dữ liệu và **cùng kết quả logic** để so Job variant.
- [ ] Đã đánh giá **snapshot/schedule/worker/wait/apply/memory** thay vì chỉ đo thời gian Execute.
- [ ] Thuật toán chia iterations độc lập; không có shared writes/race hoặc dependency chưa khai báo.
- [ ] Dữ liệu job là unmanaged NativeContainer/struct phù hợp; không gọi UnityEngine Object APIs tùy tiện trên worker.
- [ ] `[ReadOnly]` và `[WriteOnly]` khai báo đúng; mỗi iteration chỉ ghi chỉ số/vùng được phép.
- [ ] `NativeArray` có owner, allocator và vòng đời rõ; TempJob giải phóng đúng giới hạn, Persistent Dispose khi không dùng.
- [ ] Mọi job ghi output được `Complete` trước khi main đọc hoặc Dispose; không dùng `IsCompleted` thay thế ownership.
- [ ] JobHandle dependencies nối đúng các bước A → B hoặc nhiều nhánh CombineDependencies.
- [ ] Batch size được đo trên target; không coi batch 1/64 là tối ưu chung.
- [ ] Burst package/safety settings được kiểm và warm-up không trộn vào steady-state benchmark.
- [ ] Schedule/Complete đặt ở nơi có cơ hội overlap; nếu dùng kết quả frame sau đã đánh giá latency và double-buffer.
- [ ] Transform/Physics/Animator/UI/gameplay side effects áp dụng qua owner/API phù hợp trên main thread.
- [ ] Profiler có marker riêng cho Snapshot, CPU Loop, Schedule, Complete và Apply, so Main/Worker lanes.
- [ ] A/B đo trên Player target với cùng Scene, số phần tử, quality, resolution và VSync/target FPS.
- [ ] Báo cả median/p95, GC/native memory, Complete wait và độ đúng của gameplay.
- [ ] Test trường hợp 0 target/null/despawn/reallocation/disable giữa job và Scene unload, không leak native containers.
- [ ] Quyết định cuối cùng có thể **giữ CPU loop** nếu dữ liệu hoặc lợi ích chưa tương xứng độ phức tạp Job System.

### Tài liệu Unity chính thức để đối chiếu phiên bản

- [Unity Manual — Create and run a job](https://docs.unity3d.com/2022.3/Documentation/Manual/JobSystemCreatingJobs.html): `IJob`, `Schedule`, `Complete` và chính sách truy cập dữ liệu.
- [Unity Scripting API — IJobParallelFor](https://docs.unity3d.com/ScriptReference/Unity.Jobs.IJobParallelFor.html): iteration độc lập và `Schedule(length, batchSize)`.
- [Unity Scripting API — IJobFor](https://docs.unity3d.com/ScriptReference/Unity.Jobs.IJobFor.html): `Run`, `Schedule` và `ScheduleParallel`.
- [Unity Manual — Thread-safe types and NativeContainer](https://docs.unity3d.com/2022.3/Documentation/Manual/JobSystemNativeContainer.html): `NativeArray`, allocator và safety.
- [Unity Manual — Job dependencies](https://docs.unity3d.com/2023.1/Documentation/Manual/JobSystemJobDependencies.html): xử lý JobHandle phụ thuộc.
- [Unity Scripting API — JobHandle.ScheduleBatchedJobs](https://docs.unity3d.com/ScriptReference/Unity.Jobs.JobHandle.ScheduleBatchedJobs.html): flush batches và overhead.
- [Unity Burst package — BurstCompileAttribute](https://docs.unity3d.com/Packages/com.unity.burst@1.8/api/Unity.Burst.BurstCompileAttribute.html): cú pháp và giới hạn compiler options.
- [Unity Manual — C# Job System tips and troubleshooting](https://docs.unity3d.com/2018.4/Documentation/Manual/JobSystemTroubleshooting.html): tránh truy cập static, xử lý ownership và wait markers.

**Ghi nhớ:** **Job System phát huy hiệu quả khi đầu vào là dữ liệu thuần, các phần tử xử lý độc lập, số lượng đủ lớn và lịch Schedule/Complete cho phép chạy chồng lấn**. Nếu data vẫn phải lấy từng `Transform` rồi đổi từng GameObject trên main thread, chi phí gather/apply có thể ăn hết lợi ích của worker.

Trong **GAME_UNITY**, thứ tự ra quyết định nên là **đo bằng Profiler → xác định thuật toán thật sự nặng → chuẩn hóa dữ liệu → viết CPU baseline → thử Job + Burst → kiểm correctness/ownership → so frame median/p95 trên thiết bị đích**. Khi lợi ích không rõ hoặc logic có side effect/phụ thuộc lớn, **giữ vòng lặp C# đơn giản cũng là một quyết định tối ưu đúng**.
