# Viết IJobEntity cập nhật hướng bơi và kiểm tra chi phí thay đổi cấu trúc tập entity

Hãy hình dung một đàn **10.000 con cá** trong scene Unity. Mỗi con có hướng bơi cơ sở, một pha dao động riêng, tốc độ, vị trí và hướng hiện tại. Nếu mỗi GameObject có MonoBehaviour tự cập nhật Transform trong `Update()`, logic có thể hoạt động tốt ở quy mô nhỏ, nhưng khi số lượng tăng, chi phí duyệt object, tổ chức dữ liệu, cập nhật Transform và scheduling cần được đo cẩn thận. **Unity Entities + C# Job System + Burst** cung cấp một hướng tiếp cận dựa trên dữ liệu: đặt các thành phần cùng kiểu trong archetype chunks và cập nhật chúng bằng các job có thể chạy song song.

Tuy nhiên, một đàn cá có job chạy nhanh vẫn có thể **khựng trên Main Thread** nếu mỗi vài frame hệ gameplay thêm/xóa component để đánh dấu cá được chọn, cá tăng tốc hoặc cá đổi trạng thái. Đó là lý do bài này kết hợp **viết `IJobEntity` cập nhật hướng bơi** với **đo chi phí structural changes**. Mục tiêu không phải chứng minh ECS luôn nhanh hơn MonoBehaviour, mà là biết **chi phí xuất hiện ở đâu, khi nào và có đáng đổi kiến trúc hay không**.

Bài thuộc chương **Đo hiệu năng Jobs và ECS** của module **GAME_UNITY**: phát triển scene/GameObject/prefab, C# và MonoBehaviour để authoring, thực thi gameplay bằng Entities khi phù hợp, rồi đo trên Player của thiết bị đích. Các ví dụ nhắm tới **Unity Entities 1.x** cùng Unity Mathematics, Burst, Collections và Transform systems tương ứng. **API, package version và assembly definitions có thể khác giữa các bản Unity/Entities**; hãy xác nhận chính xác phiên bản dự án trước khi sao chép code vào production.

Sau bài học, bạn có thể:

- Giải thích `IComponentData`, archetype, chunk, `IJobEntity`, `ISystem`, `ScheduleParallel` và `state.Dependency`.
- Bake cấu hình cá từ một MonoBehaviour authoring sang entity có `LocalTransform` và dữ liệu bơi.
- Viết job tính hướng bơi theo sóng sin, chuẩn hóa vector an toàn và cập nhật rotation/position **không gọi UnityEngine API từ worker thread**.
- Phân biệt **thay đổi giá trị component** với **thay đổi cấu trúc entity**.
- Dùng `EntityCommandBuffer` ở điểm thích hợp, biết vì sao playback vẫn có thể gây **sync point/chunk migration**.
- So chi phí `AddComponent/RemoveComponent` với `IEnableableComponent` và cờ dữ liệu trong component.
- Lập phép đo CPU Timeline/Jobs/Burst, chunk counts, frame spikes, p95/p99 và memory theo kịch bản lặp lại.
- Nhận ra các giới hạn test: render/physics không đồng nghĩa với job bơi, scheduler overhead và thiết bị đích mới quyết định kết quả.

## 1. Vì sao cần đo Jobs và ECS theo đúng mô hình dữ liệu?

Trong GameObject truyền thống, mỗi cá có thể là một Prefab với Transform, MeshRenderer, Animator và script. Trong Entities, dữ liệu cá được biểu diễn bằng các component **unmanaged** phù hợp; những entity có cùng tập component tạo thành một **archetype** và được sắp theo **chunk**. Hệ thống có thể lặp qua các chunk chứa đúng thành phần nó cần.

```text
Authoring Prefab (GameObject trong Editor)
  └── FishSwimAuthoring
           |
        Baking
           v
Entity với LocalTransform + FishSwimData + metadata
           |
       IJobEntity
           v
Các chunk phù hợp → cập nhật hướng/rotation/position
           |
       Transform/Rendering systems (nếu cấu hình)
           v
Hình ảnh đàn cá trong Player
```

| Khái niệm | Vai trò | Điều dễ hiểu nhầm |
| --- | --- | --- |
| **Entity** | Định danh đối tượng trong thế giới ECS. | Không phải một MonoBehaviour hay GameObject. |
| **IComponentData** | Dữ liệu của entity, thường theo struct unmanaged trong ví dụ. | Không chứa tham chiếu tùy tiện đến scene GameObject. |
| **Archetype** | Tập **loại component** hiện có trên entity. | Không phụ thuộc giá trị `Speed` hay `Direction`. |
| **Chunk** | Khối lưu entity có cùng archetype. | Không phải mỗi entity một chunk riêng. |
| **IJobEntity** | Job lặp qua entity thỏa điều kiện dựa trên chữ ký `Execute` và bộ lọc. | Không có nghĩa mỗi entity sinh một OS thread. |
| **Burst** | Compiler tối ưu code phù hợp (đặc biệt toán và dữ liệu unmanaged). | Không biến mọi managed API thành code thread-safe. |
| **System Dependency** | Theo dõi job nào đọc/ghi dữ liệu để tổ chức thứ tự an toàn. | Không phải mọi công việc luôn được chạy song song. |
| **Structural change** | Thay loại/tập component hoặc lifecycle entity, có thể đổi archetype/chunk. | Khác với chỉ thay `speed` từ 2 thành 3. |

**Kết luận nền tảng:** khả năng chạy song song và truy cập dữ liệu liên tục có thể cải thiện throughput, nhưng **số entity, kích thước component, phân bố archetype, chi phí scheduling, render và structural changes** đều tác động hiệu năng. Hãy thiết kế benchmark trước khi tuyên bố ECS giải quyết mọi vấn đề.

## 2. Chuẩn bị Unity Entities 1.x và scene thử

Để chạy ví dụ, dự án cần các package tương thích với phiên bản Unity đang sử dụng:

- **Entities**: `IComponentData`, `IJobEntity`, `ISystem`, EntityManager và baking.
- **Burst**: biên dịch các job toán học phù hợp, hỗ trợ profiling/job optimization.
- **Mathematics**: `float3`, `quaternion`, `math`.
- **Collections**: kiểu allocator/command buffer cần trong benchmark.
- **Entities Graphics** *nếu muốn hiển thị hàng nghìn entity bằng pipeline tương ứng*: không phải điều kiện để chạy phép kiểm tra **logic Job** không render.
- **Unity Profiler / Entities Hierarchy, Systems, Journaling hoặc công cụ tương đương** theo phiên bản package để xem thời gian job và các cấu trúc ECS.

**SubScene/Baking:** đặt Fish Prefab có `FishSwimAuthoring` trong SubScene được baking theo workflow của Entities 1.x. `GetEntity(TransformUsageFlags.Dynamic)` trong Baker cho biết entity dùng transform động; hệ thống baking/transform sẽ cung cấp thành phần transform tương ứng. Nếu muốn cá **hiện hình**, prefab phải có renderer/asset/pipeline được chuyển đổi và Entities Graphics cấu hình đúng. **Job cập nhật dữ liệu vẫn có thể chạy dù không có mesh hiển thị.**

Tổ chức tệp ví dụ (chỉ là hướng dẫn, **không yêu cầu sửa file ngoài bài Markdown được giao**):

```text
Assets/
  Scripts/FishECS/
    FishSwimComponents.cs       // IComponentData + tag/enableable
    FishSwimAuthoring.cs        // MonoBehaviour + Baker, chỉ authoring
    FishSwimDirectionJob.cs     // IJobEntity dùng Burst
    FishSwimSystem.cs           // ISystem schedule job
    FishBenchmarkAuthoring.cs   // Tùy chọn stress test
    FishToggleBenchmarkSystem.cs
  Scenes/
    FishSchoolLab.unity         // Scene thử
    FishSchoolSubScene          // SubScene chứa fish authoring
```

**Assembly definitions:** nếu chia assemblies, bảo đảm code Baker, job và system tham chiếu đúng Entities/Mathematics/Transforms và các package liên quan. Không trộn `UnityEditor` vào runtime Job/System. Đọc Console và Burst compile logs nếu Editor báo thiếu generated code của `IJobEntity`.

### Chọn bài toán cá có thể kiểm chứng

Mỗi cá có:

- `BaseDirection`: hướng bơi cơ sở (local space).
- `CurrentDirection`: hướng bơi đang được lọc/smooth.
- `Speed`: quãng đường trên một giây thời gian game.
- `TurnResponsiveness`: tốc độ tiến gần hướng mục tiêu, không phải số độ quay tuyệt đối/giây.
- `MaxYawRadians`: biên độ lệch hướng quanh trục Y, tính bằng radian.
- `OscillationRadiansPerSecond` và `PhaseRadians`: nhịp và pha riêng của cá.

Để test dễ tái hiện, **không gọi Random mỗi frame**. Mỗi entity nhận pha cố định lúc bake hoặc khi khởi tạo; cả hai bản benchmark phải dùng **cùng dữ kiện và vị trí khởi đầu**.

## 3. Tính hướng bơi: tách luật toán khỏi chi phí render

Với hướng cơ sở đơn vị \(b\), biên độ \(a\), tần số góc \(\omega\), pha \(\phi\), thời gian game \(t\):

\[
\theta(t)=a\sin(\omega t+\phi),\qquad
d_{\text{target}}=\operatorname{normalize}(R_y(\theta)b).
\]

Cho hướng hiện tại \(d\), lấy hệ số tiến tới theo frame \(0\leq \alpha\leq1\):

\[
d_{\text{new}}=\operatorname{normalize}\big((1-\alpha)d+\alpha d_{\text{target}}\big).
\]

Sau đó cập nhật vị trí trong **local space**:

\[
p_{\text{new}}=p_{\text{old}}+v\,d_{\text{new}}\,\Delta t.
\]

Đây là một mô hình **bơi minh họa**, không phải mô phỏng thủy động lực học hay flocking/boids hoàn chỉnh. Cá chỉ dao động quanh hướng cơ sở; chưa tránh vật cản, chưa tìm đường, chưa tương tác lực vật lý. Với mesh quay theo trục **+Z local**, ta có thể tạo quaternion nhìn theo `d_new`.

### Những trường hợp suy biến phải xử lý

| Trường hợp | Nguy cơ | Cách phòng ngừa |
| --- | --- | --- |
| `BaseDirection = (0,0,0)` | Normalize trả hướng không có ý nghĩa/NaN nếu làm sai. | `math.normalizesafe` với fallback +Z. |
| Hướng gần song song up vector | LookRotation thiếu trục ngang ổn định. | Đổi up fallback khi hướng quá gần ±Y. |
| Tốc độ âm / độ phản hồi âm | Di chuyển/quay ngược ngoài ý đồ. | Clamp và validate ở authoring, job có giới hạn phòng thủ. |
| `DeltaTime` quá lớn | Quay/di chuyển nhảy mạnh khi hitch. | Clamp hoặc mô hình tích phân phù hợp gameplay; đo frame spikes. |
| Thời gian tích lũy float quá dài | Pha sin giảm độ chính xác khi thời gian lớn. | Dùng đồng hồ/phase wrap có kiểm soát cho phiên chơi rất dài. |
| Fish mesh forward là +X thay vì +Z | Mesh nhìn ngang dù hướng toán đúng. | Sửa pivot/model hoặc thêm rotation offset khi hiển thị. |

Với `LocalTransform`, hướng và vị trí ở **không gian tương đối parent** nếu entity có quan hệ cha–con. Không lấy công thức local này áp thẳng cho world-space obstacles hay NavMesh mà không biến đổi tọa độ phù hợp.

## 4. C# dữ liệu cá, tag và enableable component

Tạo file **`FishSwimComponents.cs`** trong runtime assembly:

```csharp
using Unity.Entities;
using Unity.Mathematics;

public struct FishSwimData : IComponentData
{
    public float3 BaseDirection;
    public float3 CurrentDirection;
    public float Speed;
    public float TurnResponsiveness;
    public float MaxYawRadians;
    public float OscillationRadiansPerSecond;
    public float PhaseRadians;
}

// Cách A: sự hiện diện của component biểu thị "được đánh dấu".
// Add/Remove component này là structural change.
public struct FishMarkedTag : IComponentData
{
}

// Cách B: có sẵn trên mọi fish; chỉ bật/tắt enabled bit.
// SetComponentEnabled không chuyển entity sang archetype khác.
public struct FishMarkedEnableable :
    IComponentData, IEnableableComponent
{
}

// Cách C: thay một byte dữ liệu, không đổi tập component.
public struct FishVisualState : IComponentData
{
    public byte Marked;
}
```

**Vì sao cần ba cách đánh dấu?** Phần sau sẽ benchmark **cùng hành vi logic “đang được đánh dấu”**, nhưng dùng ba mô hình lưu trạng thái khác nhau. Chúng không hoàn toàn giống nhau về **query semantics**:

- Có `FishMarkedTag` → query `WithAll<FishMarkedTag>` chọn entity có tag.
- Có `FishMarkedEnableable` nhưng **disabled** → query thường dùng enable state sẽ coi component ấy như không enabled khi lọc; bản thân archetype vẫn chứa loại component.
- `FishVisualState.Marked = 0/1` → query chỉ theo **loại component** không tự lọc byte; hệ cần kiểm tra giá trị hoặc xây query/filter khác.

Không nên chọn enableable/flag chỉ vì một benchmark cho số ms nhỏ hơn mà bỏ qua **ngữ nghĩa query** thật của gameplay.

## 5. MonoBehaviour Authoring và Baker tạo entity cá

Tạo file **`FishSwimAuthoring.cs`**. Authoring chỉ giúp designer chỉnh tham số trong Inspector; Baker chuyển chúng thành dữ liệu unmanaged của entity:

```csharp
using Unity.Entities;
using Unity.Mathematics;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class FishSwimAuthoring : MonoBehaviour
{
    public Vector3 baseDirection = Vector3.forward;
    [Min(0f)] public float speed = 2f;
    [Min(0f)] public float turnResponsiveness = 4f;
    [Range(0f, 80f)] public float maxYawDegrees = 20f;
    [Min(0f)] public float oscillationHertz = 0.6f;
    public float phaseRadians;
}

public sealed class FishSwimBaker : Baker<FishSwimAuthoring>
{
    public override void Bake(FishSwimAuthoring authoring)
    {
        Entity entity = GetEntity(TransformUsageFlags.Dynamic);

        float3 rawDirection = new float3(
            authoring.baseDirection.x,
            authoring.baseDirection.y,
            authoring.baseDirection.z);
        float3 baseDir = math.normalizesafe(
            rawDirection, new float3(0f, 0f, 1f));

        AddComponent(entity, new FishSwimData
        {
            BaseDirection = baseDir,
            CurrentDirection = baseDir,
            Speed = math.max(0f, authoring.speed),
            TurnResponsiveness =
                math.max(0f, authoring.turnResponsiveness),
            MaxYawRadians = math.radians(authoring.maxYawDegrees),
            OscillationRadiansPerSecond =
                2f * math.PI * math.max(0f, authoring.oscillationHertz),
            PhaseRadians = authoring.phaseRadians
        });

        // Chuẩn bị trước hai lựa chọn không structural.
        AddComponent<FishMarkedEnableable>(entity);
        SetComponentEnabled<FishMarkedEnableable>(entity, false);
        AddComponent(entity, new FishVisualState { Marked = 0 });

        // Không thêm FishMarkedTag ở đầu bài: mặc định chưa đánh dấu.
    }
}
```

**Cách thiết lập:** tạo Prefab `Fish` từ một GameObject có `FishSwimAuthoring`. Đặt Prefab hoặc các bản sao vào SubScene. Cho cá quay theo **+Z local**, tốc độ ban đầu 2 units/s, biên độ 20°, tần số 0,6 Hz và pha khác nhau, ví dụ 0; 1,57; 3,14; 4,71 radian. Để đo, tạo các đàn cùng số lượng với vị trí/pha được xác định từ seed.

Lưu ý `GetEntity(TransformUsageFlags.Dynamic)` **không phải lệnh instantiate một bản sao runtime**: nó khai báo entity/usage khi baking dữ liệu authoring. Nếu muốn spawn 10.000 cá ở runtime bằng `EntityManager.Instantiate` hoặc `EntityCommandBuffer.Instantiate`, cần có prefab entity đã bake và lifecycle riêng. Đó cũng là nguồn structural changes, nên tách quá trình spawn khỏi benchmark **cập nhật hướng bơi ổn định**.

**Các bản build khác nhau:** Unity Entities không có cùng Baking API ở các phiên bản cũ trước 1.x. Ví dụ này không dành cho DOTS preview-era API; nếu compiler báo `Baker<>` hoặc `TransformUsageFlags` không tồn tại, xác minh package/version trước khi đổi code tùy ý.

## 6. Viết IJobEntity cập nhật hướng bơi và transform

Tạo file **`FishSwimDirectionJob.cs`**:

```csharp
using Unity.Burst;
using Unity.Entities;
using Unity.Mathematics;
using Unity.Transforms;

[BurstCompile]
public partial struct FishSwimDirectionJob : IJobEntity
{
    public float DeltaTime;
    public float ElapsedTime;

    private void Execute(
        ref LocalTransform transform,
        ref FishSwimData fish)
    {
        float3 fallbackForward = new float3(0f, 0f, 1f);
        float3 baseDir = math.normalizesafe(
            fish.BaseDirection, fallbackForward);

        float phase = ElapsedTime *
            fish.OscillationRadiansPerSecond + fish.PhaseRadians;
        float yaw = math.sin(phase) * fish.MaxYawRadians;

        // Hướng mục tiêu lệch quanh trục Y local.
        float3 desired = math.normalizesafe(
            math.rotate(quaternion.RotateY(yaw), baseDir),
            baseDir);

        // Tiến tới hướng mục tiêu bằng phép lọc theo deltaTime.
        float response = math.max(0f, fish.TurnResponsiveness);
        float blend = 1f - math.exp(
            -response * math.max(0f, DeltaTime));

        float3 direction = math.normalizesafe(
            math.lerp(fish.CurrentDirection, desired, blend),
            desired);
        fish.CurrentDirection = direction;

        // Tránh up song song direction khi LookRotation.
        float3 up = math.abs(
            math.dot(direction, new float3(0f, 1f, 0f))) > 0.98f
            ? new float3(0f, 0f, 1f)
            : new float3(0f, 1f, 0f);

        transform.Rotation =
            quaternion.LookRotationSafe(direction, up);
        transform.Position += direction *
            math.max(0f, fish.Speed) * DeltaTime;
    }
}
```

Đây là job **tính toán hướng + dịch chuyển đơn giản**, không gọi `transform.position` của GameObject, `Debug.Log`, `Physics.Raycast` hoặc bất kỳ UnityEngine object API nào trong `Execute`. Những dữ liệu cần thiết đều là value types; `IJobEntity` xác định query qua tham số `ref LocalTransform` và `ref FishSwimData`.

**Bộ lọc query ngầm:** chỉ entity có **cả hai component** được cập nhật; không phải mọi entity trong World. Với `ref`, job **ghi cả hai component**, nên Unity dependency scheduler phải ngăn những job không tương thích cùng ghi một phần dữ liệu. Không thêm `[ReadOnly]` cho dữ liệu mà job thật sự sửa.

### Các lựa chọn ảnh hưởng chi phí

- `math.sin`, `math.exp`, `math.normalize` và dựng quaternion có chi phí ALU; với 100 cá có thể không đáng kể, với 100.000 cá phải đo.
- `DeltaTime` là scaled simulation time do system truyền vào; khi game pause theo `Time.timeScale`, hành vi cần được kiểm tra theo policy dự án.
- Cùng hướng/pha cho tất cả cá giúp kiểm thử đơn giản, nhưng đàn cá nhìn đồng bộ nhân tạo. Tạo phase cố định từ seed ban đầu, **không random trong job mỗi frame** nếu muốn benchmark tái lập.
- Công thức đang cập nhật **LocalTransform**, không tương tác Rigidbody/Unity Physics. Muốn va chạm/avoidance, thêm hệ riêng và chi phí riêng; không coi render cá đã xoay là bằng chứng physics đúng.
- `ElapsedTime` bị ép về float ở system mẫu phía dưới; với phiên chơi rất dài, nên thiết kế đồng hồ pha tuần hoàn để tránh mất độ chính xác.
- `TurnResponsiveness` là hệ số tiến tới liên tục trong phép lọc `1 - exp(-k×dt)`, **không phải** góc quay cố định tính bằng độ/giây.

## 7. ISystem: ScheduleParallel và chuỗi phụ thuộc Jobs

Tạo file **`FishSwimSystem.cs`**. Đây là system trong Simulation group, chỉ chạy khi World có dữ liệu cá:

```csharp
using Unity.Burst;
using Unity.Entities;

[UpdateInGroup(typeof(SimulationSystemGroup))]
[BurstCompile]
public partial struct FishSwimSystem : ISystem
{
    [BurstCompile]
    public void OnCreate(ref SystemState state)
    {
        state.RequireForUpdate<FishSwimData>();
    }

    [BurstCompile]
    public void OnUpdate(ref SystemState state)
    {
        float deltaTime = SystemAPI.Time.DeltaTime;
        float elapsedTime = (float)SystemAPI.Time.ElapsedTime;

        var job = new FishSwimDirectionJob
        {
            DeltaTime = deltaTime,
            ElapsedTime = elapsedTime
        };

        state.Dependency = job.ScheduleParallel(state.Dependency);
    }
}
```

**Vì sao gán lại `state.Dependency`?** Scheduler cần biết handle của công việc mới để các system/job khác có thể tổ chức thứ tự và truy cập dữ liệu an toàn. Job có thể tiếp tục chạy sau khi `OnUpdate` trả về; gọi `ScheduleParallel` **không có nghĩa mọi dữ liệu đã cập nhật trước dòng C# tiếp theo**.

**Không gọi `job.Run()` để benchmark song song**: `Run()` là đường chạy trên main thread nhằm làm việc đồng bộ, có ích khi kiểm chứng logic hoặc khi kích thước bài toán nhỏ, nhưng khác mô hình scheduling. `Schedule()` và `ScheduleParallel()` cũng có overhead tổ chức jobs; với rất ít entity, một job parallel chưa chắc nhanh hơn đường main-thread.

### Sơ đồ phụ thuộc

```mermaid
flowchart LR
    A["World ECS: FishSwimData + LocalTransform"] --> S["FishSwimSystem"]
    S --> J["ScheduleParallel FishSwimDirectionJob"]
    J --> D["JobHandle / state.Dependency"]
    D --> C["Systems đọc/ghi transform phụ thuộc"]
    C --> R["Transform + render / query tương ứng"]
```

**Không hoàn tất job bằng `state.Dependency.Complete()` mỗi frame chỉ để “chắc chắn”**. Việc đó có thể ép Main Thread chờ worker, đánh mất lợi ích overlap. Chỉ complete khi thực sự phải truy cập dữ liệu hoặc thực hiện structural change mà hệ thống không thể trì hoãn, và **đo chi phí chờ** trong Profiler.

## 8. Kiểm tra hướng bơi đúng trước khi tối ưu

Trước benchmark 10.000 cá, bắt đầu với **3 cá**, mỗi con có pha và hướng ban đầu rõ ràng.

| Ca | Dữ liệu đầu vào | Hành vi mong đợi |
| --- | --- | --- |
| **A** | `BaseDirection=(0,0,1)`, yaw amplitude 0 | Bơi thẳng theo +Z local, rotation phù hợp. |
| **B** | Base +Z, yaw amplitude 20°, frequency 0,6 Hz | Hướng dao động trái/phải nhưng giữ độ dài gần 1. |
| **C** | BaseDirection zero | Fallback +Z, không tạo NaN. |
| **D** | BaseDirection gần ±Y | Không tạo quaternion sai/NaN vì up trùng hướng. |
| **E** | Speed = 0 | Vẫn quay nếu có yaw, không tự dịch chuyển. |
| **F** | Phase 0 và π giữa hai cá | Dao động lệch pha có thể tái hiện. |
| **G** | Chạy 60 Hz vs các nhịp frame khác nhau | Hướng/đường đi gần nhau trong sai số thiết kế, không so float tuyệt đối. |

**Đối chiếu trên Editor:** dùng Entities Hierarchy/Inspector (theo phiên bản package) để xem component dữ liệu và LocalTransform trong SubScene; với hình hiển thị, kiểm tra mesh có thật sự quay theo +Z local. **Không so sánh “hai sprite nhìn giống nhau” để kết luận job đã update đúng dữ liệu.**

Ví dụ kiểm tra đại lượng:

```text
length(CurrentDirection) ≈ 1
all fields finite: not NaN / Infinity
Position sau 1 giây mô phỏng ≈ Position ban đầu + tích phân hướng * speed
Yaw không vượt biên độ target ngoài chính sách smoothing
```

**Sai khác nhỏ do float/trình biên dịch** có thể xuất hiện giữa CPU, Burst và nền tảng. Test nên dùng dung sai cho vị trí/quaternion, đồng thời kiểm tra ranh giới/safety chứ không yêu cầu bitwise equality với mọi GPU/CPU.

## 9. Structural changes trong ECS: điều gì thực sự đổi?

**Structural change** thay cấu trúc lưu entity: thêm/xóa một loại component, tạo/destroy entity, instantiate entity hoặc thao tác khác khiến entity chuyển archetype/chunk. Chi phí phụ thuộc vào **số entity bị tác động, lượng dữ liệu cần di chuyển, thay đổi chunks/archetype, hệ dependency và thời điểm đồng bộ**.

```text
Archetype A: LocalTransform + FishSwimData + VisualState + Enableable
  Chunk A1: [fish001][fish002][fish003]...
                 |
             AddComponent<FishMarkedTag>
                 v
Archetype B: LocalTransform + FishSwimData + VisualState
             + Enableable + FishMarkedTag
  Chunk B1: [...][fish002]...

RemoveComponent<FishMarkedTag> → về archetype A (có thể chunk/vị trí khác)
```

| Thao tác | Thay đổi archetype/chunk? | Nhận xét |
| --- | --- | --- |
| `fish.Speed = 3f` qua `RefRW`/job | **Không.** | Chỉ ghi dữ liệu, nhưng vẫn cần dependency đúng. |
| `AddComponent<FishMarkedTag>` | **Có thể có structural migration**. | Thêm loại component kể cả tag không có payload. |
| `RemoveComponent<FishMarkedTag>` | **Có thể có structural migration**. | Trở về archetype khác; chi phí có thể dồn trong một frame. |
| `EntityManager.Instantiate/DestroyEntity` | **Có.** | Thêm/xóa entities và cập nhật chunk/lifecycle. |
| Đổi shared component dẫn tới phân nhóm chunk khác | Có thể gây chuyển chunk. | Cần đo kiểu shared component và số giá trị khác nhau. |
| `SetComponentEnabled<T>` trên `IEnableableComponent` | **Không chuyển archetype chỉ vì đổi enabled bit.** | Vẫn có chi phí query/enabled masks và đồng bộ phù hợp. |
| Đổi `FishVisualState.Marked` | **Không.** | Query phải đọc/kiểm tra giá trị để phân biệt. |

**Điểm mấu chốt:** structural change không chỉ là “thay một bit” dù component là empty tag. Entity có thể phải được **chuyển giữa archetype chunks**, kéo theo thay đổi bộ nhớ và dữ liệu liên quan. Hình dung đúng giúp giải thích vì sao job bơi chỉ mất vài mili giây nhưng frame đổi trạng thái 600 cá lại tạo một Main Thread spike.

**Change version không phải structural change.** Việc job ghi component có thể cập nhật phiên bản thay đổi của **chunk** để những system dùng change filter kiểm tra lại. Change filter thường làm việc ở **mức chunk**, không xác nhận chính xác field của từng entity đã đổi và không biến thao tác ghi giá trị thành add/remove component.

## 10. EntityCommandBuffer: trì hoãn thao tác, không xóa chi phí

Bạn **không nên gọi `EntityManager.AddComponent` hoặc DestroyEntity trực tiếp trong `IJobEntity.Execute`** đang chạy song song. Cấu trúc chunk/query mà job đang duyệt có thể bị thay đổi giữa chừng. `EntityCommandBuffer` (ECB) cho phép **ghi lệnh** và phát lại ở thời điểm an toàn; với job song song, dùng `ParallelWriter`/ECB system phù hợp.

```mermaid
flowchart TD
    J["Jobs / Systems quyết định entity cần đổi"] --> E["ECB ghi lệnh Add/Remove"]
    E --> W["Job dependencies hoàn tất theo hệ thống"]
    W --> P["ECB Playback"]
    P --> M["Archetype/chunk có thể đổi"]
    M --> Q["Query mới thấy entity theo cấu trúc mới"]
```

**Không đồng nhất hai mốc:**

- **Record ECB:** thêm một lệnh vào command buffer, chưa thực hiện structural change trên entity thực.
- **Playback ECB:** thực thi lệnh. Tại đây có thể phải đồng bộ jobs, di chuyển dữ liệu và cập nhật cấu trúc. **Dời chi phí sang cuối frame không có nghĩa chi phí biến mất.**

Khi sử dụng `EndSimulationEntityCommandBufferSystem` hoặc singleton ECB trong Entities 1.x, cần giữ đúng phụ thuộc job và hệ playback theo phiên bản package. Nếu dùng `ParallelWriter` trong job, lệnh cần **sort key** phù hợp (ví dụ chunk index theo query), và lệnh Add/Remove cần tránh xung đột/đánh dấu trùng trên entity. Với bài benchmark nhỏ dưới đây, ECB được tạo và playback **đồng bộ trên main thread** để dễ quan sát chi phí; đây **không phải** mẫu tối ưu nhất cho mọi hệ game.

## 11. Mẫu benchmark: so Add/Remove, enableable và field

Để phép so có cùng mục tiêu, quy ước **“marked” chỉ là metadata chọn cá**, không thay đổi vận tốc/hướng bơi. Dữ liệu cá và scene phải giống nhau giữa các lượt; ta chỉ thay đổi **cách biểu diễn trạng thái marked**. Việc render outline dựa trên marked cần **tắt trong phép so** để không trộn chi phí render vào structural cost.

### Tạo singleton cấu hình benchmark

File **`FishBenchmarkAuthoring.cs`** (một GameObject riêng trong SubScene):

```csharp
using Unity.Entities;
using Unity.Mathematics;
using UnityEngine;

public enum FishMarkMode : byte
{
    Off = 0,
    Structural = 1,
    Enableable = 2,
    DataField = 3
}

public struct FishBenchmarkSettings : IComponentData
{
    public FishMarkMode Mode;
    public int CountPerTick;
    public int PeriodFrames;
}

public sealed class FishBenchmarkAuthoring : MonoBehaviour
{
    public FishMarkMode mode = FishMarkMode.Off;
    [Min(1)] public int countPerTick = 600;
    [Min(1)] public int periodFrames = 10;
}

public sealed class FishBenchmarkBaker :
    Baker<FishBenchmarkAuthoring>
{
    public override void Bake(FishBenchmarkAuthoring authoring)
    {
        Entity entity = GetEntity(TransformUsageFlags.None);
        AddComponent(entity, new FishBenchmarkSettings
        {
            Mode = authoring.mode,
            CountPerTick = math.max(1, authoring.countPerTick),
            PeriodFrames = math.max(1, authoring.periodFrames)
        });
    }
}
```

Đặt **đúng một** FishBenchmarkAuthoring trong World dùng test để `SystemAPI.GetSingleton<FishBenchmarkSettings>()` không thất bại. Khi đổi `mode`, nên **reset/reload scenario** trước lượt đo để tất cả cá có trạng thái ban đầu giống nhau: chưa có `FishMarkedTag`, enableable disabled, data field = 0. Tránh chuyển Mode trong lúc benchmark rồi vô tình đo chi phí dọn trạng thái mode cũ.

### System benchmark: một lần tác động mỗi 10 frame

File **`FishToggleBenchmarkSystem.cs`**:

```csharp
using Unity.Collections;
using Unity.Entities;
using Unity.Mathematics;
using Unity.Profiling;

[UpdateInGroup(typeof(SimulationSystemGroup))]
[UpdateAfter(typeof(FishSwimSystem))]
public partial struct FishToggleBenchmarkSystem : ISystem
{
    private static readonly ProfilerMarker ToggleMarker =
        new ProfilerMarker("ECS.Fish.MarkToggleTotal");

    private int frameIndex;
    private bool turnOn;

    public void OnCreate(ref SystemState state)
    {
        state.RequireForUpdate<FishBenchmarkSettings>();
        frameIndex = 0;
        turnOn = false; // Mọi entity mặc định chưa được đánh dấu.
    }

    public void OnUpdate(ref SystemState state)
    {
        FishBenchmarkSettings settings =
            SystemAPI.GetSingleton<FishBenchmarkSettings>();
        if (settings.Mode == FishMarkMode.Off)
            return;

        frameIndex++;
        if (frameIndex % math.max(1, settings.PeriodFrames) != 0)
            return;

        turnOn = !turnOn;
        int maxCount = math.max(1, settings.CountPerTick);
        int changed = 0;

        using (ToggleMarker.Auto())
        {
            // Phần lớn frame không cần chờ; benchmark cố ý quan
            // sát lúc system phải đọc/đổi state sau job bơi.
            state.Dependency.Complete();

            if (settings.Mode == FishMarkMode.Structural)
            {
                var ecb = new EntityCommandBuffer(Allocator.Temp);

                if (turnOn)
                {
                    foreach (var (fish, entity) in
                        SystemAPI.Query<RefRO<FishSwimData>>()
                            .WithNone<FishMarkedTag>()
                            .WithEntityAccess())
                    {
                        ecb.AddComponent<FishMarkedTag>(entity);
                        if (++changed >= maxCount) break;
                    }
                }
                else
                {
                    foreach (var (fish, entity) in
                        SystemAPI.Query<RefRO<FishSwimData>>()
                            .WithAll<FishMarkedTag>()
                            .WithEntityAccess())
                    {
                        ecb.RemoveComponent<FishMarkedTag>(entity);
                        if (++changed >= maxCount) break;
                    }
                }

                ecb.Playback(state.EntityManager);
                ecb.Dispose();
            }
            else if (settings.Mode == FishMarkMode.Enableable)
            {
                foreach (var (fish, entity) in
                    SystemAPI.Query<RefRO<FishSwimData>>()
                        .WithEntityAccess())
                {
                    state.EntityManager
                        .SetComponentEnabled<FishMarkedEnableable>(
                            entity, turnOn);
                    if (++changed >= maxCount) break;
                }
            }
            else if (settings.Mode == FishMarkMode.DataField)
            {
                foreach (var visual in
                    SystemAPI.Query<RefRW<FishVisualState>>())
                {
                    visual.ValueRW.Marked = turnOn ? (byte)1 : (byte)0;
                    if (++changed >= maxCount) break;
                }
            }
        }
    }
}
```

**Đây là một harness để học và profile**, không phải cách cập nhật đàn cá production. Nó có chủ đích **một đợt thay trạng thái mỗi 10 frame**, tác động tối đa 600 cá, tạo mốc để quan sát chi phí. `SystemAPI.Query` trên main thread kết hợp với `EntityManager` được dùng vì dễ so ba cơ chế; một hệ lớn có thể tận dụng ECB `ParallelWriter`, `ComponentLookup` hoặc job riêng, nhưng cần xây lại benchmark cho đúng quyền sở hữu dữ liệu.

### Phải hiểu đúng phép đo trong code

- **Marker `ECS.Fish.MarkToggleTotal`** gồm cả việc hoàn tất dependency cần thiết, duyệt query, ghi lệnh và ECB playback (nếu Structural). Nó phản ánh **chi phí thao tác mà hệ thống phải trả trong frame**, không phải “đúng riêng số ms di chuyển chunk”.
- `state.Dependency.Complete()` ở đây giúp nêu bật điểm đồng bộ, nhưng các system khác cũng có thể áp đặt dependency riêng; **không thể chỉ dựa marker này để tách chi phí hoàn tất mọi job trên thế giới ECS**. Khi cần phân rã, thêm marker riêng quanh recording/playback và đọc Unity Profiler Timeline.
- `IEnableableComponent` có sẵn trên tất cả cá từ Baker. `SetComponentEnabled` chỉ đổi enabled bit; nó có thể yêu cầu đồng bộ theo quyền truy cập và ảnh hưởng query masking, **không phải chi phí bằng 0**.
- Cách **DataField** ghi `RefRW<FishVisualState>`, không đổi archetype. Nhưng các system muốn lọc những cá `Marked=1` phải duyệt/đọc trạng thái hoặc có dữ liệu bổ sung.
- Việc chọn “600 cá đầu tiên trong query” có thể thay đổi theo bố trí chunk/archetype. Với **benchmark nghiêm ngặt**, chuẩn bị danh sách entity mục tiêu cố định/ID ổn định trước thời gian đo, xác nhận đúng 600 entity mỗi lượt và tách chi phí chọn mục tiêu khỏi chi phí áp thay đổi.
- Khi benchmark structural, query `WithNone/WithAll<FishMarkedTag>` duyệt **những archetype khác nhau** ở hai pha. Chi phí query, ECB record và playback có thể khác nhau. Vì vậy một con số tổng không chứng minh playback là toàn bộ nguyên nhân.
- Nếu có nhiều system cùng ghi `FishVisualState` hoặc dùng tag đánh dấu, phải định nghĩa dependency/thứ tự rõ; mẫu này giả định benchmark là **chủ sở hữu duy nhất** các trạng thái marked.

**Phạm vi đồng bộ quan trọng:** đây là ví dụ Entities 1.x cho stress test **trên Main Thread**. Không bê toàn bộ vòng `SetComponentEnabled` bên trong `IJobEntity.Execute`. Nếu dùng job song song, hãy chọn `EnabledRefRW<T>`, `ComponentLookup<T>` hoặc command buffer phù hợp và kiểm tra query/enabled-state filtering theo phiên bản Entities. Structural changes được thực hiện ở **điểm an toàn**, không phải ngay khi worker đang duyệt chunk.

## 12. Vì sao structural change tạo spike dù IJobEntity nhanh?

Một đợt `AddComponent<FishMarkedTag>` có thể:

1. Làm **sai khác archetype** giữa cá có tag và chưa có tag.
2. Buộc EntityManager tìm/cấp chunk cho archetype đích.
3. Di chuyển dữ liệu component của một số entity và cập nhật mapping Entity ↔ chunk.
4. Làm thay đổi thứ tự/density của chunk; các query sau phải xét cấu trúc mới.
5. Đồng bộ với jobs đang đọc/ghi chunk liên quan trước khi đổi cấu trúc.
6. Tạo áp lực allocator/cache và biến động CPU trong frame playback.

Điều đó khác với **chỉ sửa `FishVisualState.Marked`**, vốn không thay tập component, nhưng vẫn phát sinh memory write và chi phí đọc/chọn entity. Với **enableable bit**, entity giữ nguyên archetype; query có bộ lọc enabled có thể bỏ qua phần disabled mà không cần di chuyển chunk, đổi lại hệ phải quản lý mask và dependency.

### Ba phương án phù hợp với ba mục đích

| Nhu cầu gameplay | Ưu tiên thử | Lưu ý |
| --- | --- | --- |
| Cá thay trạng thái rất hiếm, mỗi lần đổi làm thay hành vi/query rõ rệt. | Add/Remove tag component. | Tối ưu đơn giản về logic, **đo spike nếu đổi hàng trăm entity cùng frame**. |
| Cá bật/tắt thường xuyên cùng một tính năng và query nên lọc chúng. | `IEnableableComponent` chuẩn bị sẵn. | Không structural; kiểm tra enabled mask và query semantics. |
| Trạng thái chỉ là giá trị số/flag để code đọc khi xử lý. | Field trong `IComponentData`. | Không tự làm query lọc theo giá trị, có thể thêm branch/scan. |

**Không kết luận “cấm AddComponent trong ECS”.** Structural change là tính năng bình thường, cần thiết cho spawn/despawn, chuyển archetype và phân nhóm trạng thái. Vấn đề là **số lượng, tần suất và thời điểm**. Chuyển toàn bộ 5.000 cá sang trạng thái khác đúng lúc combat căng thẳng có thể khác nhiều với chuyển 5 cá lúc người chơi mở menu.

### Structural change còn ảnh hưởng memory

Archetype/chunk thay đổi có thể tạo **chunk mới**, giảm mức lấp đầy chunk cũ hoặc giữ bộ nhớ dự trữ; giá trị memory đo ở snapshot **không nhất thiết giảm ngay** khi tag bị xóa. Vì vậy ngoài CPU spike hãy xem **chunk count, archetype count, memory footprint và mức fragmentation** theo công cụ Entities phù hợp phiên bản.

## 13. Quy trình profile IJobEntity và structural changes

**Đo hai câu hỏi riêng biệt:**

- **A — Fish update cost:** Job bơi cần bao nhiêu CPU work/worker time khi không có structural changes?
- **B — Structural change cost:** Thêm/xóa component của một tập entity có làm tăng Main Thread time, sync wait, số chunks và frame p95/p99 không?

Không dùng một con số FPS để trả lời cả hai.

### Bước 1 — thiết lập scene và biến cố định

| Biến | Quy tắc |
| --- | --- |
| **Unity/Entities/Burst versions** | Ghi chính xác vào phiếu đo, không đổi giữa các lượt. |
| **Build và thiết bị** | Cùng Player, scripting backend, build flags và CPU/GPU target. |
| **Số entity** | Thử 2.000, 10.000, 50.000; không đổi trong một lượt so mode. |
| **Dữ liệu cá** | Cùng seed, pha, tốc độ, base direction, hierarchy/parent và spawn positions. |
| **Rendering** | Tắt hoặc giữ giống nhau giữa mode, không đổi quality/shaders. |
| **Job configuration** | Burst enabled, Safety Checks/profiler flags được ghi và giữ đồng nhất. |
| **Mark operation** | 600 entity mỗi 10 frame; cùng danh sách mục tiêu/cadence khi có thể. |
| **Đo** | Warm-up riêng, ít nhất 3.600 frame/lượt, nhiều lượt A/B/A hoặc đổi thứ tự. |
| **Nhiệt/OS** | Ghi nhiệt, tải nền, chế độ năng lượng và cách gắn Profiler. |

**Đo job bơi trong warm steady state**: spawn/bake và khởi tạo đầy đủ **trước** cửa sổ đo. Muốn đo chi phí structural của instantiate/despawn, thiết kế **một scenario khác**, không trộn spawn mới với add/remove tag cùng lúc rồi quy nguyên nhân sai.

### Bước 2 — nhìn đúng Timeline

1. Mở **Unity Profiler → CPU Usage → Timeline**, attach vào **Player** của thiết bị đích.
2. Xác định `FishSwimSystem.OnUpdate` chỉ làm việc **schedule**, và tìm marker job `FishSwimDirectionJob` trên worker threads.
3. Xác định `WaitForJobGroupID` hoặc marker chờ tương đương nếu Main Thread buộc chờ job, nhưng **đừng coi toàn bộ wait là thời gian thực thi logic cá**.
4. Khi mark mode Structural, tìm `ECS.Fish.MarkToggleTotal` và vùng **ECB Playback/EntityManager structural changes** theo các marker đang có.
5. So số **jobs scheduled**, worker utilization, Main Thread frame time, các lần Complete, chunk/archetype counts.
6. Mở **Memory Profiler/Entities views** nếu cần đánh giá tăng chunk count hoặc retained memory sau nhiều lần toggle.

**Chú ý profiling overhead:** Deep Profile, Jobs Debugger/Safety Checks, Burst compilation status và logging có thể thay số đo. Khi cần hiểu call stack, bật chế độ sâu cho một lượt chẩn đoán riêng; khi so baseline/candidate, dùng cấu hình profiling **nhất quán** và gần Player phát hành.

### Bước 3 — định nghĩa thống kê và ngân sách

Với một mục tiêu 60 FPS, budget lý thuyết là:

\[
\text{frame budget}=\frac{1000}{60}\approx16{,}67\text{ ms}.
\]

Chỉ tiêu nên ghi:

| Chỉ số | Dùng để trả lời |
| --- | --- |
| **Job execution p50/p95** | Chi phí tính hướng bơi biến đổi thế nào theo số cá? |
| **Schedule + sync wait** | Parallelism có giảm Main Thread work hay tạo chờ không? |
| **ECB playback p50/p95/max** | Structural migration có tạo frame spike không? |
| **Main Thread frame p50/p95/p99/max** | Trải nghiệm frame pacing xấu đi ở nhịp nào? |
| **GPU frame time** | Rendering của đàn cá có đang là nút nghẽn riêng không? |
| **Chunk/archetype counts** | Entity có bị phân mảnh hoặc chuyển archetype như kỳ vọng không? |
| **GC Alloc/frame** | Benchmark harness có tự cấp phát/log quá nhiều không? |
| **Total/peak memory** | ECS chunks và rendering memory có vượt thiết bị đích không? |

**Một frame CPU 20 ms không bằng một job mất 20 ms.** Job có thể thực thi song song trên nhiều worker; tổng CPU worker time cũng không được cộng thẳng thành elapsed frame time. Sử dụng Timeline để biết **critical path** và điểm chờ, cùng phân vị qua nhiều frame.

## 14. Ví dụ đánh giá hồi quy bằng số liệu minh họa

Giả sử benchmark trên **một Player/reference device**, 10.000 cá, **600 trạng thái mark đổi mỗi 10 frame**, 3.600 frame sau warm-up. Giữ nguyên data bơi, rendering và thiết lập Job. Ba phép thử **chạy từ trạng thái ban đầu tương đương**, không bật cả ba cách mark cùng lúc.

**Số liệu dưới đây là giả định để luyện đọc Profiler, không phải kết quả đã chạy trong Unity:**

| Chỉ số | A — Chỉ chạy job bơi | B — Add/Remove tag | C — Enableable toggle | D — Data field |
| --- | ---: | ---: | ---: | ---: |
| CPU Main Thread p50 | 7,5 ms | 7,6 ms | 7,6 ms | 7,6 ms |
| CPU Main Thread p95 | 8,4 ms | 13,3 ms | 9,0 ms | 8,9 ms |
| CPU Main Thread p99 | 9,4 ms | 19,2 ms | 10,5 ms | 10,1 ms |
| CPU frame max | 13,0 ms | 27,5 ms | 15,1 ms | 14,8 ms |
| Job bơi p95 (worker elapsed, cách đo cố định) | 2,1 ms | 2,2 ms | 2,1 ms | 2,1 ms |
| Toggle operation p95 trong **những frame có toggle** | Không áp dụng | 3,8 ms | 0,7 ms | 0,6 ms |
| GPU frame p95 | 7,0 ms | 7,0 ms | 7,1 ms | 7,0 ms |

**Cách đọc đúng:**

- Job bơi p95 gần như giữ nguyên. Hồi quy chính của B xuất hiện ở **Main Thread/structural activity** vào những frame toggle.
- p95 và p99 của B cùng tăng; **p99 = 19,2 ms** vượt ngân sách 60 FPS 16,67 ms, trong khi p50 chỉ thay 0,1 ms. Vì toggle diễn ra **10% số frame**, những frame chậm có thể ảnh hưởng đến p95.
- C và D giảm spike trong ví dụ, nhưng nếu hệ gameplay cần **lọc chính xác tập cá có mark** bằng query, cách flag D có thể phải scan và gây chi phí ở system khác. Phải đo **toàn hệ gameplay**, không chỉ system toggle.
- “Toggle operation p95” là **phân vị chỉ trên các frame có toggle**, không phải p95 của toàn bộ 3.600 frame. Không trộn hai mẫu thống kê khi tính kết luận.
- GPU p95 gần tương đương: đây là bằng chứng giả định rằng thay đổi chủ yếu ảnh hưởng phía CPU, **chưa chứng minh** mọi thiết bị đều giống vậy.

### Một regression gate ví dụ

Nhóm đặt chính sách riêng cho FishSchool trên thiết bị tham chiếu:

- Main Thread **p95 ≤ 11,0 ms**.
- Main Thread **p99 ≤ 16,67 ms**.
- Không có hitch > **33,33 ms** trong ca stress khác nếu sản phẩm đặt ngưỡng đó.
- Memory/chunk count không tăng mất kiểm soát sau nhiều chu kỳ.

Theo bảng minh họa, **B không đạt p95 và p99**, còn C và D tạm đạt hai ngưỡng time. Điều đó **không tự cho phép chuyển production sang C**: còn phải kiểm tra đúng behavior, query enabled-state, mức tiêu thụ RAM của component mới và các subsystem khác dùng tag.

## 15. Bài thực hành FishSchool và ma trận chẩn đoán

**Bối cảnh:** game dưới nước có đàn cá bơi theo đường mượt. Mỗi cá có prefab authoring và được bake thành entity trong một SubScene. Người chơi dùng kỹ năng sonar để **đánh dấu 600 cá** theo từng đợt; đội muốn biết nên giữ tag structural hay dùng enableable/data field.

**Dữ kiện bài học:** 10.000 cá, `Speed = 2 units/s`, `TurnResponsiveness = 4`, yaw amplitude 20°, frequency 0,6 Hz; pha được chọn từ seed cố định. Mỗi 10 frame đổi trạng thái 600 cá; thu 3.600 frame/lượt trên một Player, thử thêm 2.000 và 50.000 cá ở các lượt riêng. **Không cộng dồn dữ liệu từ các lượt khác nhau.**

### Phần A — xác minh thuật toán

1. Tạo `FishSwimComponents.cs`, `FishSwimAuthoring.cs`, `FishSwimDirectionJob.cs` và `FishSwimSystem.cs` theo các mục trước. Kiểm tra package Entities/Burst/Mathematics/Transforms.
2. Dùng ba cá trong SubScene, xác nhận transform thay đổi theo `CurrentDirection`; kiểm tra hướng có độ dài xấp xỉ 1, không NaN khi base direction zero.
3. Thử cá có phase khác nhau, đồng thời kiểm tra hướng forward của mesh là +Z local hoặc có rotation offset đúng.
4. Chạy 10.000 cá **không render** để kiểm tra CPU job thuần, rồi bật render với cùng scene để phân biệt Entities Graphics/GPU overhead. Không gộp kết quả hai chế độ.

### Phần B — structural stress

5. Tạo `FishBenchmarkAuthoring` với `countPerTick = 600`, `periodFrames = 10`. Lần đầu để `Mode = Off`, đo baseline A.
6. Reload World/scene từ cùng dữ kiện. Dùng `Mode = Structural`, thu Main Thread, ECB playback và chunk count. Kiểm tra tag được thêm ở đợt On, xóa ở đợt Off, không tạo trùng tag.
7. Reload như bước 6, thử `Mode = Enableable` với marker component đã bake sẵn nhưng disabled, quan sát query enabled masks và CPU time.
8. Reload như bước 6, thử `Mode = DataField`. Kiểm tra Marked byte đúng, không có archetype migration; ghi chi phí đọc field nếu hệ hiển thị cần lọc.
9. Chạy thứ tự A → B → A hoặc đổi thứ tự các mode nhiều lượt để kiểm tra thermal drift và nhiễu máy.
10. Dùng cùng số frame và hàm percentile; báo **p95/p99 CPU frame**, thời gian Job trên worker, toggle-only p95, max spike, chunk/archetype counts và memory.

### Phần C — biến đổi có kiểm soát

11. Thử `countPerTick` = 50, 600, 2.000 trong **các ca độc lập**, không so thời gian absolute nếu số entity/điều kiện khác. Tìm điểm bắt đầu có structural spike đáng kể.
12. Thử `periodFrames` = 5, 10, 60 và giải thích vì sao giảm tần suất thay đổi có thể giảm tail latency của toàn ứng dụng.
13. Thử Burst enabled/disabled ở một phép đối chứng riêng **giữ nguyên workload**, ghi sự khác biệt Job execution nhưng không dùng nó để quy kết chi phí ECB playback.
14. Kiểm thử trên Player của thiết bị đích, bao gồm CPU yếu và rendering load thực. Nếu mục tiêu là 60 FPS, so với budget 16,67 ms và headroom nội bộ phù hợp.

### Bảng dữ liệu phải điền sau khi chạy

| Run | Fish count | Mark mode | Count / period | Job p95 | Main p95/p99 | Toggle-only p95 | Chunks / memory | Kết luận |
| --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| A | 10.000 | Off | — | Tự đo | Tự đo | — | Tự đo | Baseline |
| B | 10.000 | Structural | 600 / 10 frames | Tự đo | Tự đo | Tự đo | Tự đo | Đo migration/sync |
| C | 10.000 | Enableable | 600 / 10 frames | Tự đo | Tự đo | Tự đo | Tự đo | Đo enabled masks |
| D | 10.000 | DataField | 600 / 10 frames | Tự đo | Tự đo | Tự đo | Tự đo | Đo value writes |

**Tiêu chí đạt:** IJobEntity hoạt động đúng, không truy cập managed Unity APIs trong worker; dependency được giữ an toàn; structural changes được thực hiện ở điểm có kiểm soát; có ít nhất một trace Main Thread thể hiện sự khác biệt giữa các mode; báo cáo không nhầm thời gian worker với frame time và có đánh giá chi phí RAM/chunks. **Không điền số liệu giả định ở mục 14 vào bảng này rồi gọi là kết quả Player thực.**

### Ma trận lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Job không xử lý entity nào | Không có FishSwimData/LocalTransform, baking hoặc World/RequireForUpdate chưa đúng. | Entities Hierarchy, SubScene trạng thái bake, archetype/query. |
| Compiler báo lỗi `IJobEntity` | Package Entities/version, source generator hoặc chữ ký Execute sai. | Xác nhận package và assembly references, code sample đúng Entities 1.x. |
| Cá không hiển thị dù data thay đổi | Entities Graphics/renderer conversion, camera/LOD/culling chưa đúng. | Tách test CPU data khỏi test visual/render. |
| Cá quay sai hướng | Model forward không phải +Z, local-vs-world hoặc up suy biến. | Kiểm tra pivot/axis và quaternion từ dữ liệu. |
| Cá đứng yên khi Pause | DeltaTime dùng scaled time và timeScale = 0. | Kiểm tra policy time của gameplay/system. |
| Job chậm khi entity rất ít | Scheduling/parallel overhead lớn hơn công việc. | So Run/Schedule/ScheduleParallel trong test riêng. |
| Main Thread có `WaitForJobGroupID` | Hệ khác yêu cầu data ngay, dependency bị complete. | Đọc Timeline và thứ tự systems, giảm điểm sync không cần. |
| Spike khi thêm empty tag | Structural change có thể di chuyển entity giữa archetype/chunk. | Xem playback, chunk count và CPU Timeline. |
| ECB record nhanh nhưng frame vẫn chậm | Playback vẫn thực hiện structural changes/sync. | Đo tách record và playback. |
| Enableable mode không lọc đúng cá | Query có enabled-state semantics khác giả định. | Kiểm tra loại component truy vấn và disabled masks. |
| Data flag không tăng query match count | Query chỉ lọc theo **component types**, không tự xét `Marked`. | Đọc flag trong job hoặc thiết kế filter phù hợp. |
| Mark mode run sau run trước bị sai số | Tag/enable state/data field chưa được reset. | Reload World/SubScene và cùng seed trước mỗi lượt. |
| P95 ổn nhưng đôi lúc khựng | Structural spike ít hơn 5% số frame, p99/max mới thấy. | Ghi p99, max, hitch count và time series. |
| Burst mode số đo khác mạnh | Burst/safety checks/dev build flags không giống nhau. | Ghi cờ build, so trên cùng platform/test case. |
| Số chunk tăng sau toggling | Fragmentation, shared components, archetype splits hoặc allocator reserve. | Theo dõi archetype/chunk và retained memory. |
| FPS không đổi dù job nhanh hơn | GPU-bound/VSync/frame cap hoặc hệ khác đang nghẽn. | So GPU time, CPU critical path, frame pacing. |

## 16. Tự kiểm tra kiến thức

1. `IJobEntity` khác MonoBehaviour `Update` ở cách chọn và xử lý đối tượng như thế nào?
2. Vì sao `ScheduleParallel` không có nghĩa một entity dùng một thread riêng?
3. `state.Dependency` giữ vai trò gì sau khi job được schedule?
4. Khi `BaseDirection=(0,0,0)`, vì sao nên dùng `math.normalizesafe`?
5. Biểu thức \(\sin(\omega t+\phi)\) ảnh hưởng hướng bơi ra sao và pha riêng có lợi gì?
6. Nếu mesh cá hướng theo +X nhưng job tạo rotation nhìn +Z, kết quả hiển thị nào dễ xảy ra?
7. `FishSwimData.Speed` đổi từ 2 sang 3 có phải structural change không?
8. Vì sao thêm một **empty tag** vẫn có thể gây chunk migration?
9. ECB `AddComponent` record có thực hiện structural change ngay không? Chi phí nằm ở đâu?
10. `IEnableableComponent` khác Add/Remove tag về archetype và query semantics thế nào?
11. Vì sao `FishVisualState.Marked` có thể nhanh hơn Add/Remove nhưng lại khiến system lọc cá tốn công hơn?
12. Tại sao không nên gọi `state.Dependency.Complete()` mỗi frame khi không cần?
13. Để tách hiệu năng job bơi khỏi structural changes, cần giữ cố định những biến nào?
14. Nếu Main Thread p99 vượt 16,67 ms nhưng Job bơi p95 giữ gần như cũ, nên điều tra những vùng nào?
15. Khi benchmark chỉ đổi 600 cá mỗi 10 frame, vì sao p95 đôi khi thấy spike còn khi đổi 600 cá mỗi 100 frame thì p95 có thể bỏ lỡ?
16. Vì sao cần xem CPU Timeline, chunk/archetype counts và memory thay vì chỉ FPS?

**Gợi ý tự đối chiếu:**

1. `IJobEntity` dùng query theo component data/chunks, không dựa callback riêng trên mỗi GameObject.
2. Scheduler chia công việc qua job/chunks/worker threads, không tạo một thread riêng cho từng entity.
3. Ghi handle/phụ thuộc để những system truy cập cùng data có thứ tự an toàn, không phải ép job xong ngay.
4. Vector zero có thể gây normalize suy biến; fallback hướng +Z giúp không tạo NaN.
5. Sin tạo lệch yaw tuần hoàn, phase làm cá lệch nhịp và benchmark tái hiện được khi seed cố định.
6. Cá có thể “bơi ngang” so với hướng dịch chuyển; cần sửa forward axis hoặc rotation offset.
7. **Không.** Đó là thay dữ liệu trong cùng loại component.
8. Tag vẫn đổi **tập loại component** và có thể chuyển entity sang archetype/chunk khác.
9. **Không.** ECB ghi lệnh trước, structural changes thực hiện khi playback ở điểm an toàn.
10. Enableable giữ loại component trong archetype, đổi enabled bit và cách query xét enabled state; tag Add/Remove thay archetype.
11. Field không đổi cấu trúc, nhưng entity query không tự chọn theo giá trị byte nếu không có logic/filter riêng.
12. Complete sớm có thể buộc Main Thread chờ, giảm overlap và tạo spike.
13. World, fish count, data/seed, rendering, Burst flags, cadence/đối tượng mark, thiết bị và warm-up.
14. Main Thread sync waits, ECB Playback/EntityManager structural changes, query iteration, chunk migration và các system khác.
15. 600/10 nghĩa khoảng 10% frame có sự kiện; 600/100 chỉ khoảng 1%, phân vị p95 có thể không phản ánh phần đuôi rất hiếm.
16. FPS có thể bị VSync/GPU-bound che CPU regression; chunk/memory và Timeline mới giúp xác định cơ chế.

**Kết luận:** hiệu năng Jobs/ECS chỉ có ý nghĩa khi phân tách **chi phí tính toán dữ liệu** khỏi **chi phí thay đổi cấu trúc và đồng bộ**. Hãy viết `IJobEntity` với dữ liệu unmanaged, Burst và `state.Dependency` đúng cách; tránh thay archetype hàng loạt ở thời điểm nhạy cảm nếu có lựa chọn enableable hoặc field phù hợp. Cần dùng ECB để dời structural changes tới điểm an toàn, nhưng không nhầm playback với miễn phí. Chỉ lựa chọn mô hình sau khi đã xác minh hành vi cá, đo **job time, Main Thread p95/p99, sync waits, chunks và memory** trên Player của thiết bị đích.
