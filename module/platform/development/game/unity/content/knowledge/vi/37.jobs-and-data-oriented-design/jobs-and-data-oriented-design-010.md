# Kiểm thử race condition, vòng đời bộ nhớ và lỗi an toàn dữ liệu

Unity Job System cho phép đưa phép tính C# phù hợp sang worker threads. Nhưng tốc độ chỉ có ý nghĩa nếu kết quả đúng: một job đọc mảng khi job khác đang ghi, hai worker ghi cùng ô, hoặc `NativeArray` bị `Dispose` giữa lúc job chạy đều có thể tạo lỗi khó tái hiện. Một số lỗi được **Jobs safety system** phát hiện ở cấu hình phát triển; lỗi khác chỉ lộ khi số phần tử lớn, chuyển scene nhanh hoặc chạy trên một thiết bị nhất định. Vì vậy, **không thấy exception không có nghĩa dữ liệu đã an toàn**.

Bài thuộc chương **Jobs và dữ liệu** của module GAME_UNITY. Người học sẽ kiểm tra **race condition**, quyền sở hữu và **vòng đời native memory**, tính đúng của kết quả khi `MonoBehaviour` bị disable/scene unload, cùng các lỗi dữ liệu cấp gameplay như dùng kết quả của entity đã despawn. Các ví dụ dùng `IJobParallelFor`, `JobHandle`, `NativeArray`, Burst và Unity Test Framework; chúng tách phép tính thuần dữ liệu khỏi `GameObject`, `Transform`, physics, UI và audio của Unity.

## 1. Hiểu các loại lỗi trước khi viết test

### 1.1. Data race và logical race

**Data race** xảy ra khi hai luồng/job truy cập cùng vùng dữ liệu mà có ít nhất một thao tác ghi, nhưng không có quan hệ đồng bộ đúng. Kết quả có thể phụ thuộc thứ tự thực thi, thay đổi giữa các lần chạy hoặc gây hỏng bộ nhớ khi tắt safety checks.

```text
Job A                       Job B
  read velocity[5]            read velocity[5]      -> thường có thể song song
  write nextPos[5]            read nextPos[5]       -> nguy hiểm nếu thiếu dependency
  write nextPos[5]            write nextPos[5]      -> nguy hiểm nếu cùng ghi
```

**Logical race** là lỗi về *thời điểm/trạng thái gameplay*, ngay cả khi không có hai luồng ghi cùng bộ nhớ. Ví dụ job tính vị trí của enemy số 17, nhưng trước khi áp kết quả, enemy ấy đã despawn và ô 17 được tái dùng cho một enemy khác. Job có thể hoàn thành hợp lệ theo quy tắc NativeArray, nhưng **áp kết quả lên sai đối tượng**.

| Nhóm lỗi | Ví dụ | Dấu hiệu | Cần kiểm tra |
| --- | --- | --- | --- |
| Read–write race | Job B đọc `positions` khi job A còn ghi | Giá trị ngẫu nhiên, safety exception hoặc sai kết quả | `JobHandle` dependency, quyền truy cập |
| Write–write race | Hai job cùng tăng `score[0]` | Mất cập nhật, số lần chạy khác nhau cho kết quả khác | Single-writer, reduction/atomic được hỗ trợ |
| Use-after-dispose | Scene unload gọi `Dispose` khi job còn chạy | Native container safety error hoặc crash | Owner, thời điểm `Complete`/`Dispose` |
| Stale data | Entity ID/index bị tái sử dụng trước lúc apply | Không có exception nhưng điều khiển sai enemy | Generation/ID, xác nhận phiên bản dữ liệu |
| Partial initialization | Một trong các arrays chưa cấp phát hoặc chiều dài lệch | Out-of-range, dữ liệu rỗng hoặc không tương ứng | Contract, khởi tạo nguyên bộ |
| Native memory leak | `Allocator.Persistent` không được giải phóng | Native memory tăng sau nhiều vòng scene | Dispose đúng lifetime và đo snapshot |
| Nondeterministic reduction | Các worker cộng số thực theo thứ tự khác | Kết quả chênh nhỏ, khó replay bit-for-bit | Thứ tự reduction, sai số chấp nhận |

**Không phải mọi khác biệt floating-point là data race.** Phép cộng số thực không có tính kết hợp tuyệt đối: `(a + b) + c` có thể khác `a + (b + c)` vì làm tròn. Với trò chơi mạng đòi kết quả tất định, phải có chính sách số học và thứ tự tích lũy rõ; không kỳ vọng Burst/Jobs tự bảo đảm bit-for-bit giống mọi CPU/GPU.

### 1.2. Vì sao lỗi chỉ xuất hiện khi load nặng?

Thread scheduling không cố định: giữa các frame, các worker có thể hoàn thành theo thứ tự khác. Độ lớn batch, số CPU cores, Burst AOT/JIT, nhiệt độ, frame hitch và các job khác làm thời điểm truy cập thay đổi. Lỗi có thể “không xuất hiện trong Editor” vì job hoàn thành kịp; trên Android nhiều tác vụ nền, nó mới trùng với lúc scene bị unload.

Mục tiêu test là xây dựng **bất biến** (*invariants*), thay vì trông đợi tạo ra một lỗi ngẫu nhiên đúng một lần:

- Mỗi phần tử output đã được job cuối hoàn tất ghi trước khi main thread đọc.
- Không có hai người sở hữu quyền ghi một slot trong cùng giai đoạn.
- Không container nào được giải phóng khi job còn truy cập.
- Mỗi kết quả chỉ áp dụng cho **entity/scene thế hệ** đã tạo ra yêu cầu tính.
- Các container sống đúng thời hạn và tổng số cấp phát/giải phóng cân bằng khi scene kết thúc.

## 2. JobHandle và quyền truy cập: hợp đồng an toàn dữ liệu

Unity Job System dùng `JobHandle` để biểu diễn công việc đang được schedule và mối quan hệ phụ thuộc. Khi Job B dùng kết quả của Job A, phải **truyền handle A cho `Schedule` của B**. `Complete()` ở nơi tiêu thụ kết quả bảo đảm chuỗi dependency hoàn tất trước khi main thread đọc hoặc dispose dữ liệu liên quan.

```text
Main thread
    │
    ├─ chuẩn bị positions / velocities
    │
    ├─ Schedule Job A: tính nextPositions[index]
    │                │ handleA
    │                ▼
    ├─ Schedule Job B: kiểm tra nextPositions[index], dependency=handleA
    │                │ handleB
    │                ▼
    ├─ làm công việc main-thread KHÔNG dùng các buffers đang bị job sở hữu
    │
    ├─ handleB.Complete()
    │
    └─ đọc kết quả, validate entity, áp vào Transform
```

Hai thao tác `Schedule` liên tiếp **không phải** một dependency tự động. Việc code viết job A ở dòng trên job B không chứng minh B sẽ đợi A. Nếu nhiều producer độc lập phải hoàn tất trước consumer, dùng cơ chế kết hợp dependency như `JobHandle.CombineDependencies` khi phù hợp, không đợi chỉ một handle rồi đọc tất cả buffers.

### 2.1. Đánh dấu quyền đọc/ghi và phân vùng output

| Dữ liệu job | Dạng quyền | Quy tắc |
| --- | --- | --- |
| `[ReadOnly] NativeArray<T> Input` | Chỉ đọc | Có thể cho nhiều reader phù hợp chạy đồng thời |
| `[WriteOnly] NativeArray<T> Output` | Chỉ ghi | Mỗi worker ghi slot được phép; không dùng giá trị cũ của output |
| `NativeArray<T> State` | Đọc và ghi | Phải bảo đảm không có job/CPU khác truy cập xung đột |
| Một output tổng hợp chung | Nhiều worker muốn ghi vào một vị trí | Dùng thiết kế reduction/atomic được hỗ trợ; không cùng viết tùy tiện |

Đối với `IJobParallelFor`, cách dễ kiểm chứng nhất là **`Execute(index)` chỉ ghi `output[index]`** và đọc các input bất biến. Hãy thận trọng với các cấu trúc chứa dữ liệu chung, pointer unsafe và thuộc tính bỏ qua parallel restriction: chúng không biến một race thành an toàn.

**Lỗi thiết kế cần tránh** (mã minh họa, không đưa vào bản build):

```csharp
// Nguy hiểm nếu mọi Execute cùng ghi vào Total[0]:
// Total[0] = Total[0] + damage[index];
// Phép cộng/ghi này không phải atomic và gây write race.
```

Thay bằng chiến lược hai giai đoạn:

```text
Job song song: damagePerIndex[i] = ComputeDamage(i)
                                │ Complete
                                ▼
Main thread hoặc job reduction hợp lệ:
    totalDamage = sum(damagePerIndex) theo thứ tự/quy tắc xác định
```

Không “sửa” bằng `Complete` bên trong từng `Execute`: một worker không có quyền điều phối `MonoBehaviour` hoặc gọi API engine tùy ý. Tách quyền sở hữu dữ liệu và dependency ngay từ thiết kế.

### 2.2. Safety checks là công cụ phát hiện, không phải bộ chứng minh

Trong Editor/Development configurations có Jobs debugger/safety checks phù hợp, Unity thường phát hiện các truy cập container xung đột, ghi ngoài phạm vi được phép, hoặc truy cập container đã bị dispose. Nhưng:

- Tùy phiên bản Unity, Burst và cấu hình build, **mức kiểm tra khác nhau**; không giả định Release Player giữ nguyên checks.
- Native pointers/unsafe code hoặc custom containers có thể vượt qua một số cơ chế kiểm tra.
- Safety system không biết một index bây giờ là **enemy mới** hay ID cũ; đó là correctness của gameplay.
- Không nên cố nuốt exception của safety rồi tiếp tục sử dụng dữ liệu. Cần **sửa quan hệ phụ thuộc hoặc lifetime**.

Để điều tra, bật Jobs Debugger/Safety Checks và Burst safety mode theo **menu thực tế của phiên bản**, sau đó so lại trên Player đích. Không cần tắt safety để mã “hết lỗi”: làm vậy chỉ che sự cố.

## 3. Vòng đời NativeArray: ai cấp phát, ai giải phóng?

`NativeArray<T>`, `NativeList<T>` và các container native khác sử dụng vùng nhớ không tự được GC quản lý như `List<T>`. Chúng phải có **owner rõ ràng**, allocator hợp lệ và một chính sách `Dispose` đúng thời điểm.

| Allocator | Trường hợp phù hợp | Cạm bẫy kiểm thử |
| --- | --- | --- |
| `Allocator.Temp` | Dữ liệu rất ngắn trong phạm vi được API cho phép | Không giữ qua frame hoặc dùng như buffer job dài |
| `Allocator.TempJob` | Dữ liệu job sống ngắn (thường có cảnh báo nếu quá bốn frame, tùy phiên bản) | Quên dispose khi job xong; để sống quá vòng đời được phép |
| `Allocator.Persistent` | Buffer tái sử dụng nhiều frame hoặc qua một session | Giữ tới khi scene bị hủy mà quên `Dispose`; lỗi khởi tạo một phần |

**Một buffer, một chủ sở hữu:** nếu truyền `NativeArray` vào nhiều job, việc copy struct container **không tạo bản sao độc lập của bộ nhớ chứa phần tử**. Các job vẫn có thể dùng cùng allocation. Đừng gọi `Dispose` từ nhiều component vì mỗi nơi giữ một bản copy wrapper.

Một sơ đồ lifetime an toàn:

```text
OnEnable / Initialize
    └─ Allocate NativeArray(s) một lần
                 │
            Schedule jobs
                 │
           Complete dependency
                 │
         Consume results on main
                 │
OnDisable / OnDestroy
    └─ Complete ALL in-flight jobs
    └─ Dispose native buffers (chỉ một owner)
```

Nếu muốn dọn bộ nhớ **bất đồng bộ**, một số native containers hỗ trợ `Dispose(JobHandle dependency)` trả về handle cho công việc giải phóng. Khi chọn cách ấy, phải giữ và theo dõi **dispose handle** cho tới khi hoàn tất trước khi coi tài nguyên đã được dọn; không truy cập lại container sau khi schedule dispose. **Không phải container/API phiên bản nào cũng có cùng overload**.

### 3.1. Điều gì xảy ra khi OnDisable chen vào?

`OnDisable` có thể do chuyển scene, disable component, trả GameObject về pool hoặc kết thúc Play Mode. Job đã schedule **không tự được cancel chỉ vì MonoBehaviour tắt**. Nếu callback cleanup gọi `Dispose` ngay mà không đợi handle:

```text
Update:       Schedule movement job ─────────────────► running
OnDisable:    Dispose(positions)  ← lỗi: worker có thể còn dùng buffer
```

Cần một hàm teardown hoàn chỉnh: đợi `Complete` cho các job đang truy cập, sau đó mới `Dispose`. `Complete` có thể **block main thread** khi job còn dài; vì vậy hệ thống nên tránh schedule job quá lớn trước khi chuyển scene hoặc tổ chức một phase shutdown có kiểm soát. Không tự coi `JobHandle` là cancellation token: nó biểu diễn dependency/completion, không buộc job hủy giữa chừng.

### 3.2. Lỗi khởi tạo một phần và đường thoát sớm

Ví dụ tạo bốn NativeArrays liên tiếp: cấp phát hai mảng đầu thành công, mảng thứ ba thất bại hoặc phát hiện prefab thiếu reference; nếu code `return` mà không dọn, ta có leak. Thiết kế một hàm cleanup **idempotent** kiểm tra `IsCreated` từng container; gọi cả trong `OnDisable`/`OnDestroy` khi cần. Trong C# jobs, không thể dựa vào finalizer/GC để thu hồi vùng `Allocator.Persistent` đúng lúc.

Trường hợp project bật **Enter Play Mode Options – Disable Domain Reload**, static buffers hoặc singleton có thể giữ trạng thái giữa các lượt Play. Không dùng static NativeArray xuyên lượt test một cách tùy tiện; reset theo lifecycle rõ ràng, hoàn tất pending handles và dispose trước khi ghi đè chủ sở hữu.

## 4. Ví dụ C#: hai Jobs có dependency và teardown an toàn

Giả sử scene có một nhóm marker visual đại diện cho drone, **không dùng Rigidbody để mô phỏng physics**. Job A tính vị trí tiếp theo; Job B kiểm tra giá trị số học hữu hạn. Main thread chỉ áp kết quả sau khi Job B hoàn thành. Code ví dụ sử dụng package **Unity Collections, Jobs, Mathematics, Burst** và các phiên bản tương thích.

### 4.1. Hai job thuần dữ liệu

Tạo `SafePositionJobs.cs`:

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

[BurstCompile]
public struct AdvancePositionsJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> Positions;
    [ReadOnly] public NativeArray<float3> Velocities;
    [WriteOnly] public NativeArray<float3> NextPositions;
    public float DeltaTime;

    public void Execute(int index)
    {
        NextPositions[index] =
            Positions[index] + Velocities[index] * DeltaTime;
    }
}

[BurstCompile]
public struct ValidatePositionsJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> NextPositions;
    [WriteOnly] public NativeArray<byte> Validity;

    public void Execute(int index)
    {
        // Không truy cập UnityEngine API trong worker.
        Validity[index] =
            (byte)(math.all(math.isfinite(NextPositions[index]))
                ? 1 : 0);
    }
}
```

`AdvancePositionsJob` ghi **mỗi `NextPositions[index]` đúng một lần**; `ValidatePositionsJob` đọc output ấy, nên **phải phụ thuộc vào handle của job tính toán**. Việc có `[ReadOnly]` ở job B không làm việc đọc an toàn nếu job A vẫn đang ghi.

### 4.2. MonoBehaviour sở hữu NativeArrays và JobHandle

Tạo `SafePositionJobDriver.cs`:

```csharp
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;

public sealed class SafePositionJobDriver : MonoBehaviour
{
    [SerializeField] private Transform[] agents;
    [SerializeField] private Vector3 velocity =
        new Vector3(2f, 0f, 0f);
    [SerializeField, Min(1)] private int batchSize = 64;

    private NativeArray<float3> positions;
    private NativeArray<float3> velocities;
    private NativeArray<float3> nextPositions;
    private NativeArray<byte> validity;

    private JobHandle pendingHandle;
    private bool hasPendingJob;
    private bool ready;

    private void OnEnable()
    {
        ready = false;
        hasPendingJob = false;

        if (agents == null || agents.Length == 0)
        {
            Debug.LogError("Thiếu danh sách agents.", this);
            enabled = false;
            return;
        }

        for (int i = 0; i < agents.Length; i++)
        {
            if (agents[i] == null)
            {
                Debug.LogError(
                    "Thiếu Transform tại index " + i, this);
                enabled = false;
                return;
            }
        }

        int n = agents.Length;
        positions = new NativeArray<float3>(
            n, Allocator.Persistent);
        velocities = new NativeArray<float3>(
            n, Allocator.Persistent);
        nextPositions = new NativeArray<float3>(
            n, Allocator.Persistent);
        validity = new NativeArray<byte>(
            n, Allocator.Persistent);

        float3 v = new float3(
            velocity.x, velocity.y, velocity.z);

        for (int i = 0; i < n; i++)
        {
            Vector3 p = agents[i].position;
            positions[i] = new float3(p.x, p.y, p.z);
            velocities[i] = v;
        }

        ready = true;
    }

    private void Update()
    {
        if (!ready || hasPendingJob)
            return;

        var move = new AdvancePositionsJob
        {
            Positions = positions,
            Velocities = velocities,
            NextPositions = nextPositions,
            DeltaTime = Time.deltaTime
        };

        JobHandle moveHandle = move.Schedule(
            positions.Length, Mathf.Max(1, batchSize));

        // Lưu ngay handle đầu: nếu schedule job tiếp lỗi,
        // cleanup vẫn biết có job cần chờ.
        pendingHandle = moveHandle;
        hasPendingJob = true;

        var validate = new ValidatePositionsJob
        {
            NextPositions = nextPositions,
            Validity = validity
        };

        pendingHandle = validate.Schedule(
            positions.Length,
            Mathf.Max(1, batchSize),
            moveHandle); // Dependency bắt buộc.
    }

    private void LateUpdate()
    {
        if (!ready || !hasPendingJob)
            return;

        // Worker phải hoàn tất trước khi đọc nextPositions.
        pendingHandle.Complete();
        hasPendingJob = false;

        // Phát hiện dữ liệu sai hoặc roster thay đổi
        // trước khi đụng tới bất kỳ Transform nào.
        for (int i = 0; i < agents.Length; i++)
        {
            if (agents[i] == null || validity[i] != 1)
            {
                Debug.LogError(
                    "Invalid result/agent at index " + i +
                    ". Cần rebuild dữ liệu.", this);
                enabled = false;
                return;
            }
        }

        for (int i = 0; i < agents.Length; i++)
        {
            float3 p = nextPositions[i];
            positions[i] = p;

            // Chỉ main thread được áp dữ liệu vào Unity objects.
            agents[i].position = new Vector3(p.x, p.y, p.z);
        }
    }

    private void OnDisable()
    {
        Release();
    }

    private void OnDestroy()
    {
        // Release() idempotent: an toàn nếu OnDisable đã gọi.
        Release();
    }

    private void Release()
    {
        ready = false;

        if (hasPendingJob)
        {
            pendingHandle.Complete();
            hasPendingJob = false;
        }

        if (positions.IsCreated) positions.Dispose();
        if (velocities.IsCreated) velocities.Dispose();
        if (nextPositions.IsCreated) nextPositions.Dispose();
        if (validity.IsCreated) validity.Dispose();
    }
}
```

**Lắp thử:** tạo một GameObject điều phối, gắn `SafePositionJobDriver`, kéo một số `Transform` của marker/drone đã tạo vào mảng và chạy Play Mode. Mẫu dùng `Time.deltaTime` cho **visual motion**, không thay thế điều khiển `Rigidbody` hoặc bước physics. Với bộ dữ liệu rất nhỏ, việc schedule hai job và đọc/ghi arrays có thể chậm hơn một vòng `for` thuần: mục tiêu ở đây là **an toàn dữ liệu**, không phải hứa tăng FPS.

**Tính chất an toàn của ví dụ:**

- Job không giữ `Transform` hay `MonoBehaviour`; chúng chỉ thấy `NativeArray` và scalar.
- Job A ghi từng index riêng; Job B chỉ đọc kết quả **sau dependency** và ghi cờ ở index tương ứng.
- Main thread không đọc/ghi arrays job đang sử dụng cho tới `pendingHandle.Complete()`.
- `OnDisable` và `OnDestroy` hoàn tất pending job trước khi `Dispose`; `IsCreated` giúp cleanup không giải phóng hai lần.
- Nếu một agent bị hủy giữa `Update` và `LateUpdate`, bước apply kiểm tra Unity-null và **dừng/rebuild** thay vì truy cập wrapper đã hủy.

**Giới hạn phải biết:** ví dụ giả định **số agent và thứ tự mảng không đổi khi driver đang chạy**. Không thêm/xóa/sắp xếp `agents` từ script khác giữa hai frame; nếu cần, gọi một coordinator hoàn tất job trước khi thay roster, sau đó khởi tạo lại các buffers/ánh xạ. Cũng cần phân biệt **GameObject bị Destroy** với **object pooled vẫn còn sống**: `agents[i] != null` không phát hiện việc vị trí slot i đã được cấp cho một drone mới, nên hệ thống pool cần ID/generation riêng (mục 6).

Ngoài ra, mẫu dành cho luồng thành công và shutdown thông thường. Production code phải có **đường xử lý khi allocation/schedule ném exception**: không được tiếp tục apply dữ liệu chưa được tạo bởi cả hai job, phải complete mọi handle đã schedule trước khi dọn các buffers đã tạo và báo lỗi có ngữ cảnh. Không tự catch rồi coi kết quả là hợp lệ.

## 5. Viết automated test cho dependency và nội dung output

Dùng **Unity Test Framework** trong test assembly có references đúng tới Unity Jobs, Collections, Mathematics và assembly chứa hai structs job. Ví dụ một unit-style test chạy đồng bộ sau `Complete`, không phải phép thử đua thực tế ngoài môi trường:

```csharp
using NUnit.Framework;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

public sealed class JobDependencyTests
{
    [Test]
    public void DependentJobs_ProduceExpectedFinitePositions()
    {
        const int n = 8;

        var from = new NativeArray<float3>(
            n, Allocator.TempJob);
        var speeds = new NativeArray<float3>(
            n, Allocator.TempJob);
        var next = new NativeArray<float3>(
            n, Allocator.TempJob);
        var valid = new NativeArray<byte>(
            n, Allocator.TempJob);

        JobHandle pending = default;
        bool inFlight = false;

        try
        {
            for (int i = 0; i < n; i++)
            {
                from[i] = new float3(i, 0f, 0f);
                speeds[i] = new float3(2f, 0f, 0f);
            }

            pending = new AdvancePositionsJob
            {
                Positions = from,
                Velocities = speeds,
                NextPositions = next,
                DeltaTime = 0.5f
            }.Schedule(n, 4);
            inFlight = true;

            pending = new ValidatePositionsJob
            {
                NextPositions = next,
                Validity = valid
            }.Schedule(n, 4, pending);

            pending.Complete();
            inFlight = false;

            for (int i = 0; i < n; i++)
            {
                Assert.AreEqual(1, valid[i]);
                Assert.That(
                    next[i].x,
                    Is.EqualTo(i + 1f).Within(0.00001f));
                Assert.That(
                    next[i].y,
                    Is.EqualTo(0f).Within(0.00001f));
            }
        }
        finally
        {
            // Nếu assertion/scheduling thất bại, vẫn chờ job
            // đã thực sự schedule trước khi giải phóng.
            if (inFlight) pending.Complete();

            if (from.IsCreated) from.Dispose();
            if (speeds.IsCreated) speeds.Dispose();
            if (next.IsCreated) next.Dispose();
            if (valid.IsCreated) valid.Dispose();
        }
    }
}
```

Test kiểm chứng **hai điều**: kết quả số học ở từng index và cờ validity sau chuỗi dependency. Nó **không chứng minh** rằng mọi thread scheduling trên mọi thiết bị đều đã an toàn, và không thử scene unload. Để kiểm tra lifecycle thực tế, bổ sung **Play Mode tests** tạo GameObject, schedule job, disable/destroy driver trước `LateUpdate` và xác nhận cleanup không còn NativeArray đang được sử dụng. Thử cả trường hợp bật lại component và lặp nhiều vòng scene.

**Đừng viết test “thành công” bằng cách cố tình tạo data race rồi kiểm tra có crash.** Race có thể không xuất hiện trong một lần chạy hoặc chỉ nổ khi safety bị tắt. Hãy dùng test safety checks để **phát hiện** hazard có chủ đích trong fixture cô lập, và dùng test invariant để **chứng minh hành vi cần thiết** khi có dependency đúng.

## 6. Dữ liệu hết hạn: kiểm thử despawn, pool và chuyển scene

`NativeArray` có thể vẫn hợp lệ nhưng **kết quả của nó đã lỗi thời** với gameplay. Đây là nguyên nhân nhiều game bị “điều khiển nhầm enemy” sau respawn.

### 6.1. Cặp entity ID và generation

Nếu hệ thống tái sử dụng index 17:

```text
Frame 100: slot 17 = enemy A, generation 5
    └─ Schedule tính nextPos[17] cho A
Frame 101: enemy A despawn
    └─ slot 17 tái dùng cho enemy B, generation 6
Job hoàn tất
    └─ Không được áp nextPos[17] (generation 5) cho B
```

Mỗi yêu cầu tính có thể giữ snapshot `(entityId, generation)`. Khi kết quả về main thread, chỉ áp nếu **ID và generation vẫn trùng với roster hiện tại**. Nếu một scene/world được unload, thêm `scene/session generation` để loại kết quả từ thế giới cũ. Cách khác: thiết kế **pha thay roster** chỉ xảy ra sau `Complete` và rebuild buffers đồng bộ, để job luôn xử lý một snapshot cố định.

**Không đủ** khi chỉ kiểm tra `target != null`: object pooled có thể được disable–enable mà vẫn là cùng một `Transform`; reference không bị Destroy nhưng nhiệm vụ mới đã khác. Cũng không nên dùng một index thường làm định danh lâu dài nếu list có thể reorder.

### 6.2. Test những thời điểm nguy hiểm

| Kịch bản | Thao tác test | Bất biến |
| --- | --- | --- |
| Disable khi job đang chạy | Schedule xong rồi disable owner trước khi apply | Mọi job xong trước Dispose; không apply khi disabled |
| Scene unload nhanh | Chuyển Scene A → B ngay sau schedule | Không callback nào đọc buffer/Transform của scene A |
| Respawn cùng slot | A despawn, B dùng lại index | Kết quả A không áp lên B nhờ generation/version |
| Reorder array | Đổi thứ tự agents sau khi hoàn tất job | positions/velocities/IDs đồng bộ trước job tiếp theo |
| Pool reuse | Trả drone về pool rồi mượn lại | Velocity, state, generation và subscriptions được reset |
| Partial init | Input có Transform null hoặc allocation lỗi | Dọn mọi buffer đã tạo; không schedule từ state chưa Ready |
| Disable–enable nhiều lần | Lặp 50 vòng trong test scene | Không leak NativeArray, không double Dispose |
| Domain Reload off | Play–Stop–Play khi static state tồn tại | Owner/reset rõ ràng, không giữ container hoặc handle cũ |

Nếu component sở hữu native memory tồn tại qua scene với `DontDestroyOnLoad`, **OnDisable của scene cũ không nhất thiết chạy** cho owner ấy. Khi đó cần sự kiện/phase “world unloading” của coordinator để complete job, hủy liên kết scene cũ và tái bind. Không suy vòng đời buffer chỉ từ việc scene đã thay tên.

## 7. Stress test và kiểm tra dữ liệu trên thiết bị đích

Một bộ test đáng tin cậy có **ba lớp**:

1. **Test logic có kết quả dự kiến:** tính toán input nhỏ có thể kiểm bằng tay; test giới hạn index, NaN/Infinity, mảng rỗng, độ dài mismatched, output mỗi slot, floating-point tolerance.
2. **Test lifecycle và safety trong Editor/Development Player:** bật safety checks phù hợp; giả lập disable/unload khi job pending, cố ý kiểm tra điều kiện cleanup, schedule nhiều jobs có dependency; đo warnings/leaks và số lần subscribe/unsubscribe.
3. **Test stress trên Player thực:** hàng nghìn phần tử, nhiều batch sizes, spawn/despawn, nhiều scene/load cycles, Burst enabled phù hợp và backend/CPU architecture đích. So với **đường tuần tự chuẩn** trên cùng dữ liệu và sai số quy định.

### 7.1. Đo cái gì trong Profiler?

| Công cụ/module | Quan sát | Không được kết luận |
| --- | --- | --- |
| CPU Usage Timeline | Job scheduling, worker threads, `Complete` waits, frame time | Tổng CPU time mọi thread bằng thời gian tường của frame |
| Memory/Memory Profiler | Native memory/các container tồn tại qua scene | Reserved lớn hơn Used tự động là leak |
| Jobs safety/debugger (nếu có) | Container access violations, dispose khi job pending | Không báo lỗi nghĩa là không còn race logic |
| Burst status/inspector (nếu có) | Đường code có được Burst biên dịch không | Gắn `[BurstCompile]` là chắc chắn tăng FPS |
| Development Player logs | Exception, safety diagnostics, shutdown behavior | Editor sạch đồng nghĩa mọi Release Player an toàn |
| Bài test đối chứng tuần tự | So output với kết quả tin cậy | Kết quả giống nhau một lần đảm bảo tính tất định mọi lần |

**Stress có kiểm soát:** dùng seed cố định để cùng một input được xử lý bởi 1, 20, 2.000 và 20.000 phần tử; thử batch sizes 1, 16, 64, 256 nhưng đo cả CPU schedule/Complete overhead lẫn frame time. Sau đó lặp test với các thay đổi seed và thời điểm unload khác nhau. Không chạy stress bằng cách tạo/hủy 20.000 `GameObject` ngay trong khoảng đang đo thời gian của **job compute**: chi phí tạo scene sẽ che số liệu cần phân tích.

### 7.2. Checklist khi phát hiện dữ liệu sai

- Kiểm tra **lỗi đầu tiên** từ safety/Console, không chỉ exception cuối cùng khi nhiều hệ thống tiếp tục chạy sai.
- Xác định container nào, job nào, index nào và ai là **owner** chịu trách nhiệm giải phóng.
- Vẽ graph producer → consumer: job đọc dữ liệu có dependency từ mọi job trước đó ghi dữ liệu không?
- Kiểm tra main thread có đọc/ghi buffer trong lúc job pending hay không.
- Kiểm tra `Dispose`/reallocate có chờ mọi handle tham chiếu allocation cũ không.
- Xác nhận roster/index/generation và scene version ở lúc schedule **và lúc apply**.
- Nếu safety checks không bắt lỗi, dùng test deterministic nhỏ, instrumentation và so dữ liệu trên Player; không tự chuyển sang unsafe pointer để “né lỗi”.

## 8. Bài thực hành: sửa hệ thống drone bị lỗi ngẫu nhiên

### 8.1. Dữ kiện

Game Unity 3D `Colony` có 2.000 drone trong scene `Factory`. Mỗi frame, Job A cập nhật vị trí, Job B kiểm tra drone vượt vùng an toàn và main thread áp vị trí vào Transform. Drone có thể despawn và slot index được tái dùng bởi pool. Hệ thống giữ ba `NativeArray` bằng `Allocator.Persistent`; owner nằm trong scene. Team quan sát:

- Job B được `Schedule` **không truyền dependency từ A**.
- Trong lúc Job A đang chạy, `OnDisable` gọi `Dispose(positions)` ngay.
- Drone A ở index 42 despawn, drone B nhận lại index 42 nhưng job cũ vẫn trả vị trí của A.
- Ở một trận test, hai worker cùng tăng `totalHits[0]` để đếm trúng đòn.
- Trên PC Editor, chạy 30 giây thường không lỗi; Android Development Build đôi khi cho kết quả sai sau nhiều lần đổi scene.

Một test bổ sung giả định job A tốn **1,8 ms**, job B tốn **0,7 ms** nếu chạy tuần tự; main thread apply mất **0,6 ms**. Bài tập chỉ dùng các con số ấy cho **tổng thời gian công việc theo thứ tự giả định**, không xem đó là frame time hay mô hình tốc độ song song hoàn chỉnh.

**Yêu cầu:**

1. Phân loại bốn lỗi đầu tiên thành **dependency/data race**, **lifetime**, **stale data** hay **shared-write race**. Nêu hậu quả có thể có.
2. Vẽ lại thứ tự `Schedule(A)` → `Schedule(B, handleA)` → `Complete(handleB)` → apply. Main thread được đọc `nextPositions` ở đâu?
3. Thiết kế `OnDisable` an toàn khi còn job pending; giải thích vì sao không thể chỉ `Dispose` hoặc dựa vào việc GameObject bị hủy.
4. Giải thích vì sao `Transform != null` không đủ để nhận biết slot 42 đã đổi owner. Đề xuất ID/generation hoặc phase rebuild phù hợp.
5. Sửa cách đếm `totalHits` để tránh hai worker cùng ghi vào một ô. Tại sao gọi `totalHits[0]++` không phải atomic?
6. Với dữ kiện tuần tự, tính tổng A + B + apply. Có đủ dữ liệu để kết luận dùng job song song giúp đạt 60 FPS không?
7. Đề xuất tối thiểu sáu ca test từ unit tới Play Mode và Development Player, gồm đổi scene, pool reuse, safety, số phần tử, Burst/batch size và leak detection.

### 8.2. Tự đối chiếu

**Câu 1.** B không phụ thuộc A → **read–write race**: có thể đọc giá trị trước khi tính xong. Dispose trong `OnDisable` khi A pending → **use-after-dispose**. Slot 42 tái dùng → **logical race/stale data** dù NativeArray còn hợp lệ. Nhiều worker viết `totalHits[0]` → **write–write race**, có thể mất lượt đếm.

**Câu 2.** Gọi `JobHandle handleA = jobA.Schedule(...)`; `handleB = jobB.Schedule(..., handleA)`; main thread có thể xử lý phần **độc lập với buffers đang được job sở hữu**; trước khi đọc `nextPositions` hoặc cờ output, gọi `handleB.Complete()`. Không cần ép hoàn tất A sớm nếu B đã phụ thuộc A.

**Câu 3.** Owner giữ handle cuối cùng, khi disable/unload gọi `Complete` cho mọi pending work rồi mới dispose những NativeArrays do mình sở hữu. Cleanup kiểm tra `IsCreated`, chịu được gọi nhiều lần, và không schedule thêm sau khi shutdown. `Destroy` một GameObject không hủy tự động job đã schedule.

**Câu 4.** Pool có thể giữ Transform còn sống và tái sử dụng index. Lưu generation/ID khi schedule; chỉ apply nếu khi Complete **vẫn trùng**. Hoặc không cho thay roster trong lúc job pending, Complete rồi rebuild mapping và buffers.

**Câu 5.** Mỗi worker ghi `hitPerIndex[i]` hoặc một cấu trúc reduction/atomic **được API hỗ trợ**. Sau khi hoàn tất, job reduction hoặc main thread cộng về `totalHits`. `++` gồm đọc–tăng–ghi, nhiều worker có thể ghi đè cập nhật của nhau.

**Câu 6.** `1,8 + 0,7 + 0,6 = 3,1 ms` cho chuỗi thao tác giả định. Không đủ số liệu để suy hiệu quả Jobs/song song hay 60 FPS, vì còn overhead schedule/Complete, số workers, thời gian frame tổng, CPU/GPU/physics/UI và frame pacing. Ngay cả Jobs giúp giảm compute, main apply vẫn tốn 0,6 ms.

**Câu 7.** Ví dụ: (a) unit test output index và so phép tính tuần tự; (b) test hazard/dependency với safety checks bật; (c) disable owner ngay sau Schedule không leak/crash; (d) scene unload–reload nhiều vòng, NativeArray được dispose; (e) pool reuse slot 42 không nhận output thế hệ cũ; (f) stress N = 1, 100, 2.000, 20.000 cùng nhiều batch sizes; (g) Burst-enabled Development Player Android, so kết quả/timing; (h) kiểm tra NaN/Infinity, index mapping và memory sau vài vòng scene.

### 8.3. Tiêu chí hoàn thành

- Phân biệt được **data race**, **logical race/stale result**, **use-after-dispose** và lỗi floating-point không tất định.
- Tạo đúng graph dependency của `JobHandle`, hiểu khi nào `Complete` cần chạy trước khi đọc dữ liệu.
- Sử dụng `[ReadOnly]`/`[WriteOnly]`, phân vùng output theo index và tránh shared-write không đồng bộ.
- Quản lý `NativeArray` theo owner và allocator; cleanup an toàn khi disable, destroy hoặc unload scene.
- Viết test cho tính đúng của job, lifetime của container và phiên bản entity/scene; không dùng một lần chạy không crash làm bằng chứng an toàn.
- Kiểm tra Development Player trên thiết bị đích, so với đường tuần tự và phân tích data safety cùng performance.

**Kết quả cần đạt:** người học kiểm thử được race condition, vòng đời native memory và tính an toàn dữ liệu trong Unity Jobs/Burst; biết sửa dependency, bảo vệ buffer khỏi use-after-dispose, ngăn áp kết quả lỗi thời sau despawn/scene unload, kiểm tra bằng test tự động và stress test, đồng thời đánh giá chi phí thực trên Player build thay vì đánh đổi tính đúng để lấy tốc độ.
