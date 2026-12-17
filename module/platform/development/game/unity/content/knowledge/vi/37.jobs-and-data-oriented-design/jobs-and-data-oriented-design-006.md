# Tránh truy cập Unity API không phù hợp từ worker thread trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject, prefab; viết C# với `MonoBehaviour`; kết hợp vật lý, đồ họa, âm thanh và quản lý tài nguyên; cuối cùng đo hiệu năng trên thiết bị đích. Khi scene có hàng nghìn NPC, phép tính AI hoặc dữ liệu hình học, ta có thể muốn dùng **worker threads** để giảm tải cho **main thread**. Nhưng không thể chuyển nguyên một hàm `Update` vào `Task.Run` hoặc `IJobParallelFor` rồi tiếp tục thao tác `Transform`, `GameObject` và các component Unity theo cách cũ.

Bài thuộc chương **Jobs và dữ liệu**. Chủ đề trực tiếp là **tránh truy cập Unity API không phù hợp từ worker thread** — hiểu ranh giới giữa đối tượng Unity sống trong scene và dữ liệu thuần để có thể xử lý song song mà không tạo race, exception hoặc crash.

Sau bài, bạn có thể:

1. Phân biệt main thread, worker thread, ThreadPool, Unity Job System và Burst.
2. Nhận diện Unity APIs không được tùy tiện dùng trên worker, đồng thời biết một số **API chuyên dụng cho jobs**.
3. Thiết kế pipeline **main-thread snapshot → job xử lý dữ liệu thuần → Complete → main-thread apply**.
4. Dùng `NativeArray<T>`, `[ReadOnly]`, `[WriteOnly]`, `JobHandle` và dependency để quản lý ownership.
5. Xây ví dụ Burst `IJobParallelFor` tính phạm vi NPC mà không đọc `Transform` trên worker.
6. Xử lý các rủi ro khi pool, đổi scene, disable component, dispose buffers và nhận kết quả cũ.
7. Phân biệt `async/await` với việc chạy thật trên worker.
8. Đo overhead scheduling, snapshot, synchronization và latency thay vì chỉ thời gian của `Execute`.
9. Kiểm thử những lỗi thread-safety phổ biến trên Editor lẫn player build mục tiêu.

## 1. Unity main thread khác worker thread như thế nào?

`MonoBehaviour.Awake`, `Start`, `Update`, `LateUpdate` và nhiều callback gameplay thường được gọi từ **main thread** của Unity. Phần lớn Unity object APIs gắn với thế giới đang chạy: scene, Transform hierarchy, renderer, UI, physics state và lifecycle GameObject.

Một **worker thread** có thể thực hiện công việc số học song song trong khi main thread tiếp tục xử lý tác vụ khác. Nó không mặc định được quyền truy cập vào trạng thái scene.

```text
 MAIN THREAD                                     WORKER THREAD(S)
 ───────────                                     ────────────────
 Transform player.position
 Transform enemy[i].position
         │
         ▼
 Copy vào NativeArray<float3>
         │
         ├── Schedule(Job) ────────────────────> Tính math.lengthsq
         │                                       Mỗi index ghi output riêng
 Main làm việc độc lập                             │
         │                                       ▼
         ├<── JobHandle / dependency ─────────── Hoàn tất
         ▼
 Complete()
 Đọc output từ NativeArray
 Kiểm tra object/scene/generation còn hợp lệ
 Cập nhật Animator, UI, GameObject trên main
 ───────────                                     ────────────────
```

**Tách dữ liệu khỏi Unity Object** không có nghĩa copy toàn bộ scene. Với một tác vụ tìm khoảng cách, job chỉ cần `float3` vị trí, bán kính và cờ dữ liệu hợp lệ; không cần prefab, Material hay Animator.

### Một nguyên tắc bảo thủ nhưng hữu ích

**Nếu tài liệu của API không nói rõ việc gọi nó từ worker được hỗ trợ, hãy giữ nó ở main thread hoặc dùng API job chuyên dụng.** Không kết luận an toàn chỉ vì một lần thử trong Editor chưa gây exception.

## 2. Những API nào cần thận trọng?

Không nên phát biểu rằng *mọi Unity API đều tuyệt đối không thread-safe*: Unity cung cấp các native containers, phép toán số học và một số API chuyên dụng cho jobs. Nhưng **nhiều UnityEngine.Object APIs thông thường** có yêu cầu main-thread.

| Nhóm | Ví dụ | Quy tắc mặc định |
| --- | --- | --- |
| Scene và lifecycle | `Instantiate`, `Destroy`, `SceneManager.LoadSceneAsync` | Main thread |
| GameObject/component | `GetComponent`, `SetActive`, `transform.position` | Main thread |
| Rendering | `Renderer.material`, `Material.SetFloat`, camera properties | Main thread |
| UI | `VisualElement`, `TMP_Text.text`, uGUI | Main thread |
| Animation | `Animator.SetTrigger`, `Animator.Play` | Main thread |
| Audio | `AudioSource.Play`, đổi clip/source settings | Main thread |
| Physics API thông thường | `Physics.Raycast`, `OverlapSphere` | Không tùy ý gọi trong worker/job |
| Job-specific physics commands | `RaycastCommand` và các command được phiên bản hỗ trợ | Sử dụng theo hợp đồng schedule/complete |
| Transform job access | `TransformAccessArray` + `IJobParallelForTransform` | Chỉ các thao tác cho phép của `TransformAccess` |
| Native container | `NativeArray`, native containers tương thích | Theo safety/dependencies/lifetime |
| Pure math | `Unity.Mathematics.float3`, `math.lengthsq` | Phù hợp với nhiều Burst jobs |

**Một thao tác chỉ đọc cũng có thể không an toàn.** Việc worker đọc `Transform.position` trong lúc scene unload hoặc đối tượng bị Destroy có thể vi phạm thread affinity hoặc lifetime. Unity object reference là một managed wrapper gắn với native state của engine, không phải struct dữ liệu độc lập.

### Điều kiện hỗ trợ phụ thuộc phiên bản

API Jobs, Burst, Collections, TransformAccess và physics commands có thể đổi chữ ký hoặc yêu cầu package theo Unity version. Trước khi áp dụng vào sản phẩm, xác minh **Unity version, scripting backend, build target và package versions** đang dùng. Bài học nêu các nguyên tắc chung và dùng API cơ bản làm ví dụ.

## 3. Lỗi kinh điển: đưa Transform vào Task.Run

Đây là **ví dụ sai, chỉ dùng để nhận diện lỗi**:

```csharp
using System.Threading.Tasks;
using UnityEngine;

public sealed class BadWorkerExample : MonoBehaviour
{
    private async void Start()
    {
        await Task.Run(() =>
        {
            // SAI: Task.Run chạy trong ThreadPool.
            // Unity Transform không được truy cập tùy ý.
            Vector3 p = transform.position;
            Debug.Log(p);
        });
    }
}
```

Điểm sai nằm ở `transform.position` trong delegate chạy bởi `Task.Run`. Một số runtime/editor có thể báo `UnityException` kiểu “can only be called from the main thread”; trên môi trường khác, hành vi còn có thể không ổn định.

### Sửa theo nguyên tắc snapshot

```csharp
// Đoạn này phải được gọi từ Unity main thread.
Vector3 copiedPosition = transform.position;

// Worker chỉ tính toán với giá trị đã copy.
Task<float> task = Task.Run(() =>
{
    float x = copiedPosition.x;
    float y = copiedPosition.y;
    float z = copiedPosition.z;
    return x * x + y * y + z * z;
});
```

Phép tính thuần trên ba số không còn gọi Unity Object API. Nhưng **không nên Task.Run cho một phép nhân nhỏ**: overhead của Task, ThreadPool và quản lý kết quả có thể cao hơn tự tính trên main.

Trong dự án thực, cả **đọc snapshot** và **apply kết quả vào GameObject** đều phải chạy ở nơi có quyền dùng Unity API; đoạn ở worker chỉ xử lý dữ liệu thuần.

## 4. Task.Run, Job System và Burst khác nhau

| Công cụ | Tác dụng chính | Lưu ý |
| --- | --- | --- |
| **C# `Task.Run`** | Đưa một delegate C# sang ThreadPool nếu platform hỗ trợ | Không tự có Unity Jobs safety, không được tự dùng GameObject |
| **`async/await`** | Tổ chức luồng bất đồng bộ/continuation | `await` không tự có nghĩa chuyển sang worker |
| **`IJob`** | Schedule một job với dữ liệu unmanaged phù hợp | Cần `JobHandle`, ownership và dispose |
| **`IJobParallelFor`** | Xử lý nhiều phần tử độc lập bằng các worker | Thứ tự `Execute(index)` không được bảo đảm |
| **Burst compiler** | Tối ưu code native tương thích | Không phải thread scheduler, không hỗ trợ tùy ý managed object |
| **ECS/Entities Jobs** | Xử lý component data trong hệ DOTS | Có dependency và quy tắc structural changes riêng |

### Job data phải đơn giản và có quyền sở hữu

Các trường trong job cơ bản thường là:

- Primitive/unmanaged structs: `int`, `float`, `float3`, v.v.
- Native containers phù hợp như `NativeArray<T>`.
- Configuration data được copy vào job, ví dụ `radiusSquared`.
- `JobHandle` được giữ ở controller/main thread để quản lý lịch và quyền đọc kết quả.

Không đưa trực tiếp `MonoBehaviour`, `Transform`, `GameObject`, `List<GameObject>`, `string`, managed delegate hoặc reference kiểu class vào job struct thông thường rồi mong Burst tự “chuyển” chúng sang worker an toàn.

Burst tối ưu cho **code và kiểu dữ liệu nó hỗ trợ**. Việc gắn `[BurstCompile]` không làm một lời gọi `Instantiate` hoặc `GetComponent` trở thành hợp lệ trong `Execute`.

## 5. Pipeline an toàn: Snapshot → Compute → Complete → Apply

Tách bốn bước rõ ràng:

```mermaid
flowchart TD
    A["Main: đọc Unity objects"] --> B["Copy dữ liệu thuần vào NativeArray"]
    B --> C["Schedule Jobs với [ReadOnly]/[WriteOnly]"]
    C --> D["Worker: phép toán thuần, output theo index"]
    D --> E["Main: kiểm tra JobHandle, gọi Complete"]
    E --> F{"Scene/object/generation còn phù hợp?"}
    F -->|"Có"| G["Main: áp kết quả vào gameplay/UI"]
    F -->|"Không"| H["Bỏ kết quả cũ"]
    G --> I["Schedule lần sau hoặc Dispose đúng vòng đời"]
    H --> I
```

**Snapshot** là dữ liệu tại một thời điểm. Player có thể di chuyển, NPC có thể despawn, scene có thể unload trước khi job kết thúc. Vì vậy, phép tính toán học đúng vẫn có thể tạo **kết quả gameplay sai** nếu áp lên object không còn tương ứng.

### Trường hợp cần tính ngay cùng frame

Nếu gameplay bắt buộc có kết quả ngay, `Complete` có thể khiến main thread chờ worker. Cách khắc phục không phải bỏ `Complete`, mà là cân nhắc:

- Tính trực tiếp trên main nếu phép tính nhỏ.
- Schedule job sớm hơn trong frame, để main làm việc khác trước khi Complete.
- Chia hệ thành dữ liệu dự đoán/quan sát chậm và hành vi critical xử lý tức thì.
- Chain jobs có dependency rồi chỉ Complete tại điểm cuối nơi cần dùng output.

Không tùy tiện hoãn hit detection hoặc xác nhận input để đổi lấy vài millisecond CPU.

## 6. NativeArray, allocator và quyền truy cập

`NativeArray<T>` quản lý bộ nhớ native không phải mảng do GC tự thu hồi theo cách `T[]`. Người sở hữu phải **Dispose** đúng lúc.

| Allocator | Ý định sử dụng | Lưu ý |
| --- | --- | --- |
| `Allocator.Temp` | Rất ngắn hạn, thường trong phạm vi frame/hàm | Không tự dùng cho scheduled job sống qua frame |
| `Allocator.TempJob` | Buffer dùng cho job ngắn | Thực hành phổ biến yêu cầu dispose trong khoảng 4 frame; tránh giữ lâu |
| `Allocator.Persistent` | Buffer giữ qua nhiều frame | Cấp phát tốn hơn, bắt buộc dispose theo lifecycle |

### Hợp đồng của hai arrays

```text
BEFORE SCHEDULE
  Main: GHI positions[]; chuẩn bị valid[].

WHILE JOB RUNS
  Job:  ĐỌC positions[]/valid[], GHI results[].
  Main: KHÔNG đọc/ghi arrays job đang sử dụng.

AFTER COMPLETE
  Main: ĐỌC results[], được quyền ghi input mới.
  Controller: có thể schedule lần khác hoặc dispose.
```

`[ReadOnly]` và `[WriteOnly]` thể hiện hướng truy cập, giúp Job System safety/parallel scheduling. Chúng **không tự bảo vệ mọi race** nếu bạn chia sẻ native memory qua alias, dùng low-level pointers hoặc tắt các cơ chế kiểm tra.

### `IsCompleted` khác `Complete()`

`handle.IsCompleted` giúp kiểm tra **job đã hoàn tất hay chưa** mà không chờ. Theo hợp đồng Job System, **vẫn phải gọi `handle.Complete()` trước khi main truy cập các container mà job đã sử dụng**, để đồng bộ và trả quyền sở hữu/safety về caller.

Không làm:

```csharp
JobHandle handle = job.Schedule(length, 64);

// SAI: job có thể chưa chạy xong.
byte first = results[0];

// SAI: dispose khi job còn có thể đọc/ghi buffer.
results.Dispose();
```

Làm:

```csharp
JobHandle handle = job.Schedule(length, 64);

// ... main làm công việc độc lập khác ...

handle.Complete();   // Đồng bộ khi thực sự cần kết quả.
byte first = results[0];

// Dispose sau khi không còn job dùng buffer.
results.Dispose();
```

## 7. C# thực hành: Job kiểm tra phạm vi NPC, không đọc Unity Object trên worker

Giả sử có một scene với player và 1.000 NPC. Cần đếm bao nhiêu NPC đang cách player không quá **12 mét**. Trong ví dụ sau:

- **Main thread:** đọc các `Transform.position`, đưa vào mảng `float3` và ghi cờ hợp lệ.
- **Burst job:** so `math.lengthsq` với bán kính bình phương.
- **Main thread:** sau `Complete`, đếm kết quả, cập nhật số liệu hiển thị khi cần.
- **OnDisable:** hoàn tất công việc đang chạy rồi giải phóng native arrays.

Ví dụ cần các API/namespace tương ứng từ Unity Jobs, Collections, Mathematics và Burst. Kiểm tra package, assembly definition và nền tảng của project trước khi biên dịch.

Tạo file `NpcRangeJobController.cs`:

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;

[BurstCompile]
public struct NpcRangeJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> positions;
    [ReadOnly] public NativeArray<byte> valid;

    [WriteOnly] public NativeArray<byte> isInRange;

    public float3 playerPosition;
    public float radiusSquared;

    public void Execute(int index)
    {
        if (valid[index] == 0)
        {
            isInRange[index] = 0;
            return;
        }

        float3 delta =
            positions[index] - playerPosition;

        isInRange[index] =
            math.lengthsq(delta) <= radiusSquared
                ? (byte)1 : (byte)0;
    }
}

public sealed class NpcRangeJobController : MonoBehaviour
{
    [Header("Main-thread scene references")]
    [SerializeField] private Transform player;
    [SerializeField] private Transform[] enemies;

    [Header("Job sampling")]
    [SerializeField, Min(0.05f)]
    private float scanIntervalSeconds = 0.25f;

    [SerializeField, Min(0f)]
    private float detectionRadius = 12f;

    private NativeArray<float3> positions;
    private NativeArray<byte> valid;
    private NativeArray<byte> results;

    private JobHandle activeHandle;
    private bool jobPending;
    private float nextScanTime;

    public int LastNearCount { get; private set; }

    private void OnEnable()
    {
        if (enemies == null || enemies.Length == 0)
        {
            Debug.LogWarning(
                "Assign a non-empty stable enemy list.", this);
            enabled = false;
            return;
        }

        int count = enemies.Length;

        positions = new NativeArray<float3>(
            count, Allocator.Persistent);

        valid = new NativeArray<byte>(
            count, Allocator.Persistent);

        results = new NativeArray<byte>(
            count, Allocator.Persistent);

        jobPending = false;
        LastNearCount = 0;
        nextScanTime = Time.time;
    }

    private void Update()
    {
        if (!positions.IsCreated)
            return;

        if (jobPending)
        {
            // Không chặn main khi job còn đang chạy.
            if (!activeHandle.IsCompleted)
                return;

            // IsCompleted không thay thế Complete.
            activeHandle.Complete();
            jobPending = false;

            int count = 0;

            for (int i = 0; i < results.Length; i++)
            {
                if (valid[i] != 0 && results[i] != 0)
                    count++;
            }

            LastNearCount = count;
        }

        if (Time.time < nextScanTime || player == null)
            return;

        // Lab contract: kích thước và thứ tự enemies
        // giữ ổn định khi component đang enabled.
        if (enemies == null ||
            enemies.Length != positions.Length)
        {
            Debug.LogError(
                "Enemy count changed; rebuild job buffers.",
                this);
            enabled = false;
            return;
        }

        // MAIN THREAD: đọc đúng dữ liệu cần thiết.
        for (int i = 0; i < enemies.Length; i++)
        {
            Transform enemy = enemies[i];
            bool exists = enemy != null;

            valid[i] = exists ? (byte)1 : (byte)0;

            if (exists)
            {
                Vector3 p = enemy.position;
                positions[i] = new float3(p.x, p.y, p.z);
            }
            else
            {
                positions[i] = new float3(0f, 0f, 0f);
            }
        }

        Vector3 target = player.position;

        NpcRangeJob job = new NpcRangeJob
        {
            positions = positions,
            valid = valid,
            isInRange = results,
            playerPosition = new float3(
                target.x, target.y, target.z),
            radiusSquared =
                detectionRadius * detectionRadius
        };

        // 64 là batch size để thử nghiệm, không phải
        // số thread; cần đo theo workload và target.
        activeHandle = job.Schedule(enemies.Length, 64);
        jobPending = true;
        nextScanTime = Time.time + scanIntervalSeconds;

        // Không được đọc results trước khi Complete.
    }

    private void OnDisable()
    {
        if (jobPending)
        {
            // Job không được tiếp tục sử dụng
            // vùng nhớ đã Dispose.
            activeHandle.Complete();
            jobPending = false;
        }

        if (positions.IsCreated)
            positions.Dispose();

        if (valid.IsCreated)
            valid.Dispose();

        if (results.IsCreated)
            results.Dispose();
    }

    private void OnValidate()
    {
        scanIntervalSeconds =
            Mathf.Max(0.05f, scanIntervalSeconds);

        detectionRadius =
            Mathf.Max(0f, detectionRadius);
    }
}
```

### Thiết lập trong Editor

1. Tạo scene `JobThreadSafetyLab`, thêm player và các GameObject NPC có Transform.
2. Gắn `NpcRangeJobController` lên một GameObject điều phối.
3. Gán Player và mảng Enemies trong Inspector; **không thêm/xóa phần tử mảng giữa phiên chạy** của lab.
4. Thử với 100, 1.000 rồi nhiều NPC hơn. Đặt bán kính 12 và chu kỳ 0,25 giây.
5. Di chuyển player, kiểm tra `LastNearCount` bằng Inspector hoặc debug UI. Đối chiếu với phép đếm trên main từ cùng snapshot.
6. Disable/re-enable controller khi đang có job; kiểm tra NativeArrays không bị leak.
7. Dùng CPU Profiler so thời gian **snapshot**, **scheduling**, **worker computation**, **Complete** và **apply**.
8. Chạy Development Build trên thiết bị đích và kiểm tra giới hạn Burst/jobs của platform.

### Những ràng buộc cần hiểu

- `NpcRangeJob.Execute` không gọi `GetComponent`, không đọc `Transform` và không đụng `Animator`.
- Job chỉ đọc `positions`/`valid` và ghi `results` theo index; không có biến đếm chung để các worker tranh ghi.
- Main đọc kết quả chỉ sau khi `activeHandle.Complete()`.
- Không schedule lần sau khi job hiện tại còn sở hữu buffers.
- Buffers được cấp một lần khi enable và giải phóng khi disable.

**Giới hạn của ví dụ:** đây là lab **đếm số NPC gần player**, không phải một AI production có spawn/despawn liên tục. Với game thật, cần bổ sung entity ID/generation, registry không đổi khi job đang chạy, xử lý player respawn và xác định cách bỏ kết quả đã cũ. `valid[i]` chỉ cho biết NPC tồn tại **lúc snapshot**, không khẳng định NPC đó còn hợp lệ khi Apply.

Đọc Transform cho từng NPC và copy mảng vẫn xảy ra **trên main**. Nếu chỉ thực hiện một phép trừ vector rẻ, Jobs có thể **tốn hơn** phép tính trực tiếp. Lợi ích thực tế đến từ workload đủ lớn và pipeline được đo đúng.

## 8. Job dependencies và data race

Một **data race** xảy ra khi có truy cập đồng thời tới cùng dữ liệu mà ít nhất một luồng ghi, không có đồng bộ phù hợp. Dữ liệu có thể nhìn “đúng” trong Editor nhưng sai bất định ở Release.

| Tình huống | Vấn đề | Cách giải quyết |
| --- | --- | --- |
| Main sửa `positions` trong khi job đọc | Read/write race | Hoàn tất job trước khi ghi lại |
| Hai jobs ghi cùng `results[i]` | Write/write race | Phân vùng output hoặc khai báo dependency |
| Job B đọc output Job A khi A chưa xong | Dữ liệu chưa hoàn thiện | Schedule B phụ thuộc handle A |
| Main đọc `results[0]` ngay sau Schedule | Truy cập trước khi hoàn tất | `handle.Complete()` trước khi đọc |
| Dispose khi job pending | Use-after-free | Complete hoặc dependency-aware dispose |
| Nhiều worker cùng `count++` | Counter race | Per-index flags và reduction phù hợp |
| Dùng static mutable state trong job | State chung không có ownership | Job-local/NativeContainer với hợp đồng rõ |

### Chuỗi hai job

```csharp
// Đoạn minh họa khi jobB đọc output của jobA.
JobHandle handleA = jobA.Schedule();
JobHandle handleB = jobB.Schedule(handleA);

// Complete cuối sẽ đồng bộ cả dependency trước đó.
handleB.Complete();
```

Không gọi `handleA.Complete()` ngay sau Schedule nếu B có thể được schedule phụ thuộc và main còn việc độc lập; chờ sớm khiến worker khó overlap với main.

**Không tắt Jobs safety checks hoặc thêm `[NativeDisableParallelForRestriction]` để che lỗi race.** Những công cụ nâng cao chỉ thích hợp khi đã chứng minh chính xác vùng truy cập và biết phần safety nào bị bỏ.

### Thứ tự `Execute` không được bảo đảm

`IJobParallelFor` xử lý các phần tử theo batches, nhưng không được dựa trên:

- `Execute(0)` chắc chắn chạy trước `Execute(1)`.
- Batch size 64 có nghĩa 64 threads.
- Job luôn hoàn tất trong cùng frame.
- Tất cả phần tử của một job sẽ chạy trên cùng worker.
- Mỗi lần chạy có cùng thứ tự hoặc kết quả thứ tự side effects.

Thiết kế **mỗi index độc lập** là đường an toàn cơ bản.

## 9. Có những ngoại lệ chuyên dụng: TransformAccess và RaycastCommand

Một số công việc liên quan Transform hoặc physics có **API job-specific**.

### `IJobParallelForTransform`

Unity cung cấp `TransformAccessArray` và `IJobParallelForTransform` trên những version/workflow tương ứng. Job nhận `TransformAccess` qua interface chuyên dụng, với các operation được hỗ trợ.

Điều này **không cho phép** bạn lấy `Transform` hay `GameObject` bất kỳ trong `Execute` rồi thao tác mọi component. Hãy:

1. Dùng API đúng mẫu dành cho TransformAccess.
2. Quản lý registry/array theo đúng thời điểm object được thêm/xóa.
3. Complete các jobs liên quan trước khi dispose hoặc thay đổi dữ liệu truy cập.
4. Đo xem lợi ích so với snapshot `float3` có thật không.

### Physics queries có thể schedule

Những API như `RaycastCommand` hoặc physics query command được Unity công bố hỗ trợ (tùy phiên bản) cho phép lập lịch một lô truy vấn. Đây là con đường phù hợp hơn so với gọi trực tiếp `Physics.Raycast` thông thường từ arbitrary `IJobParallelFor.Execute`.

Khi triển khai, cần kiểm tra:

- Chữ ký `ScheduleBatch` đúng phiên bản và các buffers của command/result.
- Số hit, kết quả không hợp lệ, mask và khả năng overflow.
- Dữ liệu collider/physics scene của **tick** đang đọc.
- Job dependencies với các tác vụ cập nhật physics/gameplay khác.
- Buffer lifetime và quy trình `Complete`.

**Không nhầm dùng API schedule với quyền chạy mọi Unity API trên worker.** Khi áp kết quả raycast vào AI state/Animation/Renderer, vẫn cần main-thread hoặc hệ ECS phù hợp.

### ECS/Entities

DOTS/Entities có các job pattern để xử lý component data. Tuy nhiên, chúng có quy tắc riêng về component access, structural changes, dependencies và managed components. Các thao tác thay cấu trúc entity có thể cần cơ chế command buffer. ECS cũng **không tự làm `MonoBehaviour` hoặc `GameObject` thread-safe**.

## 10. async/await và UnitySynchronizationContext

`async` không mặc định đồng nghĩa song song. Nó giúp tổ chức đoạn code chờ một thao tác chưa hoàn tất mà không khóa toàn bộ luồng theo kiểu đồng bộ.

Ví dụ khái niệm:

```text
async method gọi từ Unity main thread
      │
      ├── await operation
      │
      └── continuation có thể trở lại Unity main context,
          nếu context được capture và môi trường hỗ trợ.

Task.Run(delegate)
      │
      └── delegate chạy trong ThreadPool,
          không tự được quyền đọc GameObject.
```

Với Unity, continuation sau `await` thường có thể được điều phối qua `UnitySynchronizationContext` khi được gọi từ main và capture context, nhưng **không bảo đảm cho mọi đoạn code**:

- Có thể dùng `ConfigureAwait(false)`.
- Thao tác bắt đầu từ worker/custom scheduler.
- Một SDK có callback riêng trên background thread.
- Platform có giới hạn hỗ trợ threads/ThreadPool; một số target WebGL cần xử lý khác.
- GameObject có thể bị Destroy sau `await` ngay cả khi continuation trở lại main.

### Ví dụ phép tính nền thuần C#

```csharp
using System.Threading.Tasks;

public static class PureDistanceTasks
{
    // xyz chứa x,y,z liên tiếp cho mỗi NPC.
    // Caller không được sửa xyz khi Task còn đang đọc.
    public static Task<float[]> ComputeSquaredAsync(
        float[] xyz, float px, float py, float pz)
    {
        return Task.Run(() =>
        {
            int count = xyz.Length / 3;
            float[] result = new float[count];

            for (int i = 0; i < count; i++)
            {
                int k = i * 3;
                float dx = xyz[k] - px;
                float dy = xyz[k + 1] - py;
                float dz = xyz[k + 2] - pz;

                result[i] =
                    dx * dx + dy * dy + dz * dz;
            }

            return result;
        });
    }
}
```

Đoạn trong `Task.Run` chỉ dùng float arrays và phép toán thuần. Caller cần copy vị trí từ Transform **trên main**, bảo đảm snapshot không bị sửa trong lúc Task đọc, rồi dùng kết quả trên **main context được xác minh** hoặc qua main-thread dispatcher có hợp đồng rõ.

**Đừng chặn main bằng `task.Wait()` hay `task.Result` khi công việc chưa xong.** Điều đó có thể tạo frame spike. Đồng thời, `Task.Run` không phải luôn khả dụng/hiệu quả giống nhau trên mọi target Unity.

### Cancellation không tự hủy kết quả đang chạy

Khi scene đổi, cancellation token chỉ hỗ trợ **hủy hợp tác** của Task nếu code kiểm tra token. Với Unity Jobs, `JobHandle` và NativeArray vẫn phải hoàn tất/dispose theo đúng hợp đồng; không có phép “hủy luôn mọi job” chỉ vì GameObject bị Destroy.

## 11. Stale results: job đúng toán nhưng gameplay vẫn sai

Xét chuỗi sự kiện:

```text
Frame 100:
  Snapshot enemy A tại slot 5; player ở P0.
  Schedule job kiểm tra bán kính.

Frame 101:
  A bị Destroy/trả pool.
  Enemy B được sinh và dùng slot 5.
  Player dịch chuyển sang P1.

Frame 102:
  Job hoàn tất với kết quả từ Frame 100.
  Code áp result[5] lên enemy hiện ở slot 5.
```

Nếu không có identity/generation, AI của B có thể nhận kết quả thuộc A. Việc job không gọi Unity API cũng **không cứu được sai logic thời gian**.

### Bảo vệ kết quả

Dữ liệu request nên mang những trường cần thiết:

```text
requestId / sampleGeneration
sceneId hoặc scene generation
playerId + playerGeneration
enemyId[i] + enemyGeneration[i]
snapshotTime hoặc tickNumber
position[i]
```

Khi Apply:

1. Kiểm tra request chưa bị thay bởi request mới hơn.
2. Kiểm tra scene/entity/generation còn hợp lệ.
3. Nếu thế giới đã thay đổi theo cách không cho phép dùng dữ liệu cũ, **discard result**.
4. Với dữ liệu vẫn hợp lệ, cập nhật AI/UI/Animator trên main.
5. Không dùng riêng index mảng hoặc `GetInstanceID` làm định danh gameplay bền vững giữa các phiên/qua pool.

### Độ trễ phải là một quyết định gameplay

Một hệ AI quan sát xa có thể chấp nhận cập nhật mỗi 0,25 giây; damage/hit detection hoặc input phản hồi tức thời có thể không. Tách:

- **Critical state:** tính/áp ngay theo luật.
- **Advisory state:** sensing, scoring, path preference, dữ liệu phụ trợ có thể chậm.
- **Visual state:** UI/animation có thể dùng snapshot hoặc event phù hợp.

Không chuyển gameplay quan trọng sang worker mà không xác định worst-case latency.

## 12. Bộ nhớ native và lifecycle

Một Job không dùng GameObject trong Execute vẫn phụ thuộc controller đang sở hữu buffers. Khi controller bị disable, scene unload hoặc ứng dụng reset:

- Hoàn tất job đang sử dụng buffers.
- Không đọc output cho scene đã mất quyền sở hữu.
- Dispose các `NativeArray` đúng một lần.
- Nếu dùng `TransformAccessArray`, nhả sau khi jobs liên quan hoàn tất.
- Khi spawn/despawn làm thay đổi số entity, **Complete trước khi resize/rebuild registry** hoặc dùng double-buffering với ownership rõ.
- Không để nhiều controllers cùng ghi một output container mà không có dependencies.
- Nếu persistent service sống qua scene, xóa references/keys của scene cũ khi cần.

### Đừng coi OnDisable là “hủy ngay lập tức”

`OnDisable` của ví dụ gọi `activeHandle.Complete()` khi job pending. Điều này bảo đảm memory safety, nhưng **có thể gây main-thread stall** nếu job nặng. Với hệ production, lên kế hoạch dừng/swap owner sớm hơn, schedule jobs nhỏ hơn hoặc chuyển quyền ownership sang service dài hạn. Không hy sinh safety bằng cách dispose không chờ.

### Pause khác scene unload

`Time.timeScale=0` thường làm deadline dựa `Time.time` không tiến thêm. Tuy nhiên job đã schedule vẫn là công việc cần quản lý; không thể bỏ `Complete` chỉ vì gameplay đang pause.

Khi OS suspend rồi resume, snapshot có thể đã quá cũ. Nên resample/invalidates results theo policy thay vì chạy bù hàng nghìn lượt không cần thiết.

## 13. Tính toán hiệu năng: jobs có thật sự giúp không?

Giả sử có **12.000 NPC** và mỗi lần scan thu:

- `float3 position`: **12 byte**.
- `byte valid`: **1 byte**.
- `byte isInRange`: **1 byte**.

Dung lượng dữ liệu logic:

\[
12\,000\times(12+1+1)=168\,000\text{ byte}
\]

\[
168\,000/1024\approx164{,}06\text{ KiB}
\]

Con số này chưa có allocator alignment, metadata, ID/generation và các buffers khác.

Với batch size **64**:

\[
\left\lceil 12\,000/64\right\rceil=188
\]

Đây là khoảng **188 nhóm phần tử logic**, **không phải 188 worker threads**.

### Chi phí của pipeline

\[
T_{\text{work}}
=
T_{\text{snapshot}}
+T_{\text{schedule}}
+T_{\text{compute}}
+T_{\text{sync}}
+T_{\text{apply}}
\]

Đây là danh sách **những hạng mục cần đo**, không phải khẳng định tất cả thời gian cộng trực tiếp vào frame: có những phần overlap trên nhiều core, hoặc xảy ra ở các frame khác nhau.

Nếu main đọc 12.000 Transform và áp 12.000 trạng thái Animator cho mỗi lần scan, **snapshot/apply có thể chiếm phần lớn thời gian**. Lợi ích của việc song song hóa vài phép trừ vector có thể không đủ để bù chi phí Schedule/Complete.

### Khi nào chưa cần Job?

- Số object ít hoặc phép tính rất rẻ.
- Có thể giảm cadence: ví dụ kiểm tra 5 lần/giây thay vì 60 lần/giây.
- Có event/trigger thay thế polling.
- Bottleneck chính là GPU/render thread/audio/I/O.
- Overhead copy/scheduling và quản lý lifetime quá phức tạp cho lợi ích nhỏ.

Chọn **giải pháp đơn giản nhất đạt mục tiêu CPU/frame và latency được đo**.

## 14. Profiling và kiểm chứng Burst

Một benchmark tốt phải so **cùng dữ liệu, cùng tần suất và cùng hành vi**. Dùng Unity Profiler CPU Timeline/Hierarchy để xem main thread, các worker jobs và khoảng chờ ở `Complete`. Khi thích hợp, sử dụng Burst Inspector và Memory Profiler để kiểm tra code generated và native allocations.

| Chỉ số | Main loop | Task.Run | IJobParallelFor + Burst |
| --- | --- | --- | --- |
| Số NPC và cadence | Cùng | Cùng | Cùng |
| Main snapshot ms | Đo | Đo | Đo |
| Schedule/Task overhead | N/A | Đo | Đo |
| Worker compute ms | N/A | Đo | Đo |
| Main wait/Complete ms | N/A | Đo | Đo |
| Apply results ms | Đo | Đo | Đo |
| CPU frame p50/p95 | Đo | Đo | Đo |
| GC.Alloc bytes/frame | Đo | Đo | Đo |
| Native memory sau scene unload | Đo | Đo | Đo |
| Kết quả gameplay đúng | Kiểm | Kiểm | Kiểm |
| Worst-case result latency | Đo | Đo | Đo |

### Tránh các kết luận sai

- **Job `Execute` nhanh hơn** không chứng minh toàn bộ pipeline nhanh hơn.
- **FPS không tăng** không có nghĩa Job không giảm CPU: game có thể GPU-bound hoặc bị VSync cap.
- **Burst enabled** không bảo đảm một tỷ lệ tăng tốc cố định.
- **Bản Development Build** có safety/profiler overhead khác Release.
- **Job worker tăng tổng CPU utilization** có thể ảnh hưởng pin và nhiệt mobile, dù main thread nhẹ hơn.
- **Editor không thay thiết bị đích**: Android IL2CPP, desktop và một số target WebGL có khả năng threading/đặc tính khác nhau.

Chạy lặp đủ lâu để kiểm tra thermal throttling, đa dạng tình huống spawn/pool/scene changes và native memory growth.

## 15. Chẩn đoán lỗi thread-safety nhanh

| Hiện tượng | Khả năng | Hướng xử lý |
| --- | --- | --- |
| `UnityException: ... main thread` | Gọi Unity Object API trên worker | Snapshot trên main, job chỉ dùng dữ liệu thuần |
| Burst không biên dịch vì managed reference | Job có class/string/delegate/GameObject | Đổi sang unmanaged fields/native containers |
| Safety system báo NativeArray đang được job sử dụng | Main đọc/ghi trước Complete | Thêm dependency hoặc Complete đúng điểm |
| Kết quả chạy lần đúng lần sai | Data race hoặc output bị áp sai generation | Audit read/write và entity lifetime |
| Native memory tăng qua mỗi scene | Quên Dispose containers/handles | Gắn cleanup vào đúng owner |
| Crash khi disable | Dispose trước khi job hoàn tất | Complete rồi Dispose |
| Frame spike ở Complete | Job chưa xong khi main bắt buộc lấy kết quả | Schedule sớm, tách workload hoặc đổi latency |
| Job không nhanh hơn main | Copy/scheduling lớn hơn compute | Đo end-to-end, thử giảm cadence |
| NPC mới dùng kết quả của NPC cũ | Pool đổi slot/index | Entity ID/generation và kiểm tra khi Apply |
| Kết quả lệch sau player teleport | Snapshot stale | Resample/invalidate theo policy |
| Task.Run gây treo main | Caller dùng Wait/Result đồng bộ | Await hoặc callback về main |
| Job chạy đúng Editor nhưng lỗi target | Safety/timing/backend/platform khác | Player build QA, kiểm tra threading support |
| NativeArray.TempJob bị cảnh báo | Giữ quá lifetime khuyến nghị | Dispose sớm, dùng Persistent đúng lý do |
| Gọi Physics.Raycast trong Execute | Dùng API không có hợp đồng job | Dùng RaycastCommand phù hợp |
| Coroutine bị hiểu là background | Coroutine `yield` vẫn chạy logic trên main | Phân biệt time slicing và multithreading |
| Bật/tắt safety checks để “sửa lỗi” | Che race/ownership thật | Sửa phụ thuộc, access và lifetime |

**Không tắt kiểm tra hoặc bắt exception rồi bỏ qua như một cách sửa concurrency.** Loại lỗi này thường khó tái hiện và có thể chỉ bộc lộ trên thiết bị đích.

## 16. Ma trận kiểm thử Job System và Unity API

Tạo `JobThreadSafetyLab` với player, một tập NPC, controller và một cơ chế spawn/despawn/pool trong bản QA.

| Mã | Bài kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| **JOB-01** | Phân tích `Task.Run` truy cập Transform | Nhận diện lời gọi không an toàn |
| **JOB-02** | Tính từ `Vector3`/float snapshot thuần | Worker không truy cập Unity Objects |
| **JOB-03** | Schedule Job với 100 NPC | Kết quả khoảng cách đúng |
| **JOB-04** | Tăng lên 1.000–12.000 NPC | Chạy được, không leak, benchmark có số đo |
| **JOB-05** | Đọc result chỉ sau `Complete` | Không có lỗi safety/đọc dữ liệu dở |
| **JOB-06** | Hai job có dependency A → B | Output B dùng dữ liệu A đã hoàn thành |
| **JOB-07** | Disable component khi pending | Complete rồi Dispose an toàn |
| **JOB-08** | Enable/disable 100 lần | Native allocations không tăng tích lũy |
| **JOB-09** | Pool enemy rồi tái dùng slot | Không áp output generation cũ |
| **JOB-10** | Đổi scene lúc job pending | Không áp output lên scene mới |
| **JOB-11** | Player teleport sau snapshot | Stale result được loại/đánh giá theo policy |
| **JOB-12** | Pause `Time.timeScale=0` | Scheduling/lifecycle theo policy |
| **JOB-13** | So Complete ngay với Complete frame sau | Nhìn thấy điểm chờ trên main |
| **JOB-14** | So Main loop 0,25 s với Job 0,25 s | Benchmark công bằng cùng cadence |
| **JOB-15** | Bật Burst và safety checks trong QA | Kết quả đúng, overhead được ghi nhận |
| **JOB-16** | 12.000 phần tử, batch 64 | Khoảng 188 nhóm logic, không phải 188 threads |
| **JOB-17** | Theo dõi GC và Native Memory | Không allocation/leak bất thường |
| **JOB-18** | Kiểm tra `RaycastCommand`/TransformAccess khi cần | Chỉ dùng đường API được hỗ trợ |
| **JOB-19** | Chạy các build/platform đã hỗ trợ | Không suy từ Editor sang mọi backend |
| **JOB-20** | Player trên thiết bị đích | Gameplay, frame time và thread-safety đạt yêu cầu |

Các phép thử cố tình tạo race hoặc truy cập sai API chỉ nên **phân tích lý thuyết hoặc thực hiện trong lab QA cô lập có kiểm soát**, không dùng trên người chơi thật. Những trường hợp chưa có thiết bị/build/profile không được tự ghi PASS.

## 17. Bài tập tổng hợp và đáp án tự đối chiếu

**Bối cảnh:** game arena của **GAME_UNITY** có **12.000 NPC**. Một hệ sensing đánh giá bán kính **12 m** mỗi **0,25 giây**. Mỗi NPC có một `float3 position` (12 byte), `byte valid` và `byte output` (mỗi loại 1 byte). Bộ kiểm tra `IJobParallelFor` dùng batch size **64**. Player có thể teleport, NPC có thể despawn/respawn trong khi job đang chạy.

### Nhiệm vụ

1. Xác định công đoạn đọc Transform, phép tính distance, Apply AI state và Dispose thuộc thread/bước nào.
2. Tính tổng bộ nhớ logic cho ba NativeArrays ở 12.000 NPC.
3. Tính số nhóm phần tử với batch size 64; giải thích vì sao không phải số worker threads.
4. Dùng `NpcRangeJobController` trong Editor, tạo 100 rồi 1.000 NPC; đối chiếu kết quả với main loop dùng cùng snapshot.
5. Giải thích điều gì xảy ra nếu main đọc `results` ngay sau `Schedule` mà không `Complete`.
6. Mô tả quy trình xử lý khi `OnDisable` xảy ra trước khi job hoàn tất.
7. Thêm entity ID/generation và kiểm tra tại Apply để không áp output của NPC cũ lên NPC vừa respawn.
8. Với player teleport, quyết định khi nào discard snapshot cũ và resample.
9. So Main loop 0,25 giây với Job 0,25 giây; ghi đủ thời gian Snapshot, Schedule, Execute, Complete và Apply.
10. Giải thích vì sao `Task.Run` không tự cho phép dùng `Animator.SetTrigger` trong delegate.
11. Thiết kế raycast sensing bằng API physics job command được hỗ trợ, không gọi `Physics.Raycast` tùy ý trong job.
12. Thực hiện các ca JOB-01–JOB-20 phù hợp, bổ sung bằng chứng từ Player build và Memory/CPU Profiler.

### Đáp án tự đối chiếu

**A. Ranh giới đúng của pipeline**

- **Main:** đọc player/enemy Transform, tạo snapshot, Schedule, Complete, áp kết quả tới GameObject/Animator, dọn buffers.
- **Worker:** dùng `NativeArray` và `Unity.Mathematics` để xử lý số học và ghi output mỗi index.

**B. Dung lượng dữ liệu tối thiểu**

\[
12\,000\times(12+1+1)=168\,000\text{ byte}
\]

\[
168\,000/1024\approx164{,}06\text{ KiB}
\]

Chưa có allocation overhead, identity/generation và metadata của job.

**C. Số batches**

\[
\left\lceil 12\,000/64 \right\rceil=188
\]

Đó là số nhóm phần tử theo phép chia đơn giản, không phải 188 CPU threads.

**D. Vì sao phải Complete?**

`IsCompleted` chỉ báo công việc đã hoàn tất; `Complete` thực hiện điểm đồng bộ và trả quyền truy cập container theo Job System. Không đọc output trước khi Complete.

**E. Một phép tính đúng vẫn có thể sai gameplay vì sao?**

Snapshot có thể cũ: player đã dịch chuyển, NPC đã bị pool hoặc scene đã đổi. Phải kiểm tra request/scene/entity generation trước Apply và có chính sách latency rõ.

**F. Vì sao không mặc định Job nhanh hơn?**

Đọc Transform/copy, scheduling, synchronization và Apply vẫn tiêu tốn CPU. Khi phép tính quá nhẹ hoặc tần suất có thể giảm, main loop ít lần có thể rẻ hơn Jobs.

**G. Làm sao chứng minh bản tối ưu có ích?**

Đo **end-to-end** trên cùng workload/cadence, CPU main và worker, p95 frame time, GC, native allocations, worst-case latency và kết quả gameplay trên thiết bị đích.

## 18. Ghi nhớ

- **Phần lớn UnityEngine.Object APIs thông thường không dành cho arbitrary worker.** Tránh gọi Transform/GameObject/Animator/UI/SceneManager/Physics tùy ý trên background thread.
- **Không tuyệt đối hóa lệnh cấm:** dùng các API Job-specific như TransformAccess, RaycastCommand hoặc native containers theo tài liệu của phiên bản.
- **Task.Run, Unity Jobs và Burst** khác nhau: Task.Run dùng ThreadPool, Jobs có scheduling/safety/dependencies, Burst biên dịch tối ưu code thích hợp.
- **Snapshot → Job → Complete → Apply** tách Unity scene objects khỏi dữ liệu song song một cách rõ ràng.
- **NativeArray có ownership:** không sửa khi job đang dùng và không dispose trước khi hoàn tất.
- **IsCompleted không thay Complete**; dependencies giải quyết chuỗi công việc, không nên block main sớm.
- **Không giả định job Execute có thứ tự**, không ghi cùng output phần tử từ nhiều jobs thiếu đồng bộ.
- **Kết quả cũ cần kiểm tra identity/generation** trước khi áp lên entity đã pool hoặc scene mới.
- **Đo toàn pipeline và gameplay latency**, vì giảm compute time chưa chắc giảm frame time.
- **Kiểm thử trên player build** để phát hiện lỗi lifetime, Burst, backend và platform không thấy trong Editor.

Câu hỏi cần đặt trước khi chuyển một đoạn `Update` sang worker là: **“Đoạn này có thật sự chỉ cần dữ liệu thuần, ai sở hữu buffer trong thời gian job chạy và kết quả được phép thay đổi Unity world vào thời điểm nào?”** Trả lời đúng ba điều đó giúp **GAME_UNITY** khai thác Jobs và thiết kế hướng dữ liệu để giảm tải CPU mà vẫn giữ an toàn thread, tính đúng gameplay và độ ổn định trên thiết bị đích.
