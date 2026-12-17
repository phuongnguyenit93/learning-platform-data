# Làm quen Entities, component dữ liệu và system trong ECS

## Mục tiêu học tập

Trong Unity, một đám đông gồm 2.000 NPC có thể được biểu diễn bằng 2.000 `GameObject`, mỗi object có nhiều `MonoBehaviour.Update()`. Cách viết này quen thuộc, dễ gắn Animator, Collider, AudioSource và prefab. Tuy nhiên, khi một lượng lớn object **cùng làm những phép tính giống nhau trên dữ liệu đơn giản**, các lần gọi method riêng lẻ, cấu trúc dữ liệu rải rác và việc truy cập component có thể trở thành một phần chi phí CPU.

**ECS (Entity Component System)** là một cách tổ chức khác: entity biểu diễn danh tính, component chứa trạng thái, còn system xử lý nhiều entity thỏa điều kiện. Trong Unity, gói **Entities** triển khai ECS và là một phần hệ công cụ DOTS. ECS không phải “MonoBehaviour phiên bản nhanh hơn” và cũng không thay thế GameObject trong mọi game.

Bài thuộc chương **Jobs và dữ liệu** của module **GAME_UNITY**: phát triển game bằng Unity với scene, GameObject/prefab, C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Hoàn thành bài học, bạn sẽ biết:

1. Giải thích đúng **Entity, Component, System, World, EntityManager, EntityQuery, Archetype và Chunk**.
2. Phân biệt **dữ liệu ECS dạng unmanaged** với `MonoBehaviour`/managed object và hiểu giới hạn của Burst/Jobs.
3. Tạo một component `IComponentData`, viết **Baker** chuyển dữ liệu từ GameObject authoring, và đặt object vào **SubScene**.
4. Viết `ISystem` dùng `SystemAPI.Query<RefRW<...>, RefRO<...>>` để cập nhật các entity.
5. Nhận biết **structural change**, dùng `EntityCommandBuffer` khi cần tạo/hủy entity, tránh sửa archetype ngay giữa truy vấn.
6. Hiểu cơ bản về `IJobEntity`/`ScheduleParallel`, dependency và giới hạn truy cập UnityEngine API.
7. Xem Entity Hierarchy, Systems/Archetypes và Profiler để kiểm hoạt động và so với bản GameObject cùng workload.

> **Thông điệp cốt lõi:** ECS giúp tổ chức dữ liệu để xử lý theo lô. Lợi ích đến từ **kiểu dữ liệu, cách truy cập, số lượng thực thể, thuật toán và luồng cập nhật**; không tự động xuất hiện chỉ vì đổi tên `MonoBehaviour` thành `IComponentData`.

---

## 1. ECS là gì? So với GameObject/MonoBehaviour

~~~mermaid
flowchart LR
    GO["GameObject + MonoBehaviour<br/>mỗi đối tượng có hành vi riêng"] -->|"Baking/thiết kế lại"| ECS["Entities (ID)"]
    ECS --> D["Components: dữ liệu"]
    ECS --> S["Systems: quy tắc cập nhật"]
    D --> Q["EntityQuery"]
    Q --> S
    S --> W["World / EntityManager"]
~~~

| Thuật ngữ | Vai trò trong Unity Entities | Không nên hiểu là |
| --- | --- | --- |
| **Entity** | Định danh một thực thể trong một `World`; thường được biểu diễn bởi `Entity` gồm index và version. | Một `GameObject` có `Transform` và `MonoBehaviour` mặc định. |
| **Component** | Một mảnh trạng thái; thường là `struct : IComponentData`. | Script `MonoBehaviour` được attach vào GameObject. |
| **System** | Mã xử lý các entity có loại component cần thiết, ví dụ toàn bộ entity có `LocalTransform` và `ForwardSpeed`. | Một script `Update()` gắn vào từng NPC. |
| **World** | Một tập entity, component và system cùng một ngữ cảnh. | Tên scene; một app có thể có nhiều World. |
| **EntityManager** | Quản lý entity/component của một World, gồm structural changes. | GameObject.Find hoặc SceneManager. |
| **EntityQuery** | Lọc entity theo tổ hợp loại component, điều kiện enableable/change filter tùy nhu cầu. | Tìm object theo tên như một chuỗi. |
| **Archetype** | Tập **loại component** mà các entity cùng sở hữu. | Một prefab hoặc một lớp C# kế thừa. |
| **Chunk** | Khối bộ nhớ lưu các entity thuộc cùng archetype, dữ liệu component nằm thành các mảng theo loại. | Mỗi entity chiếm một object heap riêng. |

### Cùng một yêu cầu, hai mô hình

**GameObject/MONO**: mỗi NPC có `Transform`, `Speed` và script `NpcMover.Update()`.

~~~csharp
using UnityEngine;

public sealed class NpcMover : MonoBehaviour
{
    [SerializeField] private float speed = 2f;

    private void Update()
    {
        transform.position +=
            Vector3.forward * (speed * Time.deltaTime);
    }
}
~~~

**ECS**: mỗi NPC mang dữ liệu `LocalTransform` và `ForwardSpeed`; **một system** đi qua toàn bộ entity khớp query và cập nhật vị trí.

Sự khác biệt không phải “ECS bỏ hết object”. Thay vào đó, ECS **gom việc tính giống nhau vào một vị trí rõ ràng**, cho phép engine bố trí dữ liệu và lập lịch xử lý tốt hơn khi workload phù hợp.

## 2. Data-oriented design: archetype, chunk và cache

Giả sử có ba loại thực thể:

| Entity | Components |
| --- | --- |
| `E1` | `LocalTransform`, `ForwardSpeed` |
| `E2` | `LocalTransform`, `ForwardSpeed` |
| `E3` | `LocalTransform`, `ForwardSpeed`, `Health` |

`E1`/`E2` có cùng archetype; `E3` thuộc archetype khác vì thêm `Health`. Unity Entities 1.4 lưu các entity thuộc một archetype thành các **chunk có kích thước 16 KiB**; trong chunk có mảng entity IDs và mảng cho các component types. Số entity/chunk phụ thuộc **kích thước dữ liệu và overhead**, không phải một hằng số cố định cho mọi archetype.

~~~text
Archetype A: LocalTransform + ForwardSpeed
Chunk A1 (16 KiB)
  Entity IDs:       E1       E2       ...
  LocalTransform:   LT1      LT2      ...
  ForwardSpeed:     2.0      3.5      ...

Archetype B: LocalTransform + ForwardSpeed + Health
Chunk B1 (16 KiB)
  Entity IDs:       E3       ...
  LocalTransform:   LT3      ...
  ForwardSpeed:     1.0      ...
  Health:           80       ...
~~~

Khi system chỉ đọc `ForwardSpeed` và ghi `LocalTransform`, nó có thể đi qua dữ liệu tập trung theo từng chunk. Đây là cơ sở cho **cache locality**, **vectorization** và **job scheduling**, nhưng hiệu quả thực tế còn phụ thuộc việc dữ liệu có đơn giản, số entity đủ lớn và code có tránh tạo sync points hay không.

**Điểm dễ nhầm:**

- Archetype phụ thuộc **loại component hiện diện**, không phụ thuộc `Speed=2` hay `Speed=5`.
- Thêm `Health` cho một entity đang chạy là **structural change**: entity có thể được chuyển qua chunk của archetype khác.
- Chỉ sửa **giá trị** `Health.Value` khi component đã tồn tại thường **không đổi archetype**.
- Không dựa vào thứ tự entity trong chunk để làm thứ tự lượt chơi ổn định: Unity có thể thay vị trí entity khi tạo/xóa/di chuyển archetype.
- `Entity.Index`/`Version` giúp phân biệt một số handle cũ được tái sử dụng trong World; chúng **không phải save ID bền qua lần chạy, scene, network hoặc nhiều World**.

Nguồn: [Archetypes concepts — Entities 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/concepts-archetypes.html).

## 3. Chuẩn bị môi trường Unity ECS

Các ví dụ dùng **Unity 6 + Entities 1.4.x** theo hướng API `Baker`, `ISystem`, `SystemAPI.Query`. Trước khi copy vào project, kiểm **Window > Package Manager**, phiên bản Unity Editor, API Compatibility và các package đang được pin. Entities 0.5/0.51 và các bài viết `ConvertToEntity`/`Entities.ForEach` đời cũ **không có cùng workflow**.

### Các package

| Package | Vai trò |
| --- | --- |
| **Entities** (`com.unity.entities`) | ECS data, World, Baker, System, queries, ECB, Entities Editor tooling. |
| **Burst** (`com.unity.burst`) | Biên dịch code tương thích thành native code tối ưu; dùng khi mã phù hợp. |
| **Collections** (`com.unity.collections`) | Native containers cho Jobs/ECS và cấu trúc dữ liệu unmanaged. |
| **Entities Graphics** (`com.unity.entities.graphics`) | Để **entity được render** từ MeshRenderer/MeshFilter đã bake; phụ thuộc render pipeline và platform tương thích. |
| **Unity Physics** (tùy chọn) | ECS-based collision/physics; **không phải** `UnityEngine.Physics` tự xử lý toàn bộ ECS entity. |

**Nếu chỉ muốn hiểu data + system**, Entities là trọng tâm. **Muốn thấy khối hộp di chuyển trên màn hình**, cần thiết lập Entities Graphics/renderer và camera đúng cách; một entity chứa `LocalTransform` **không tự có mesh**.

### Workflow authoring và runtime

1. Tạo scene chính `SCN_EcsIntro` có Camera, Light.
2. Tạo một **SubScene**, ví dụ `SS_EntitiesIntro`, bằng Hierarchy/SubScene workflow của phiên bản Entities đang cài.
3. Bên trong SubScene, tạo GameObject có Transform và MeshRenderer/MeshFilter (ví dụ Cube) cùng script authoring.
4. **Baker** đọc dữ liệu của authoring GameObject để sinh `IComponentData` lên entity.
5. Trong Play Mode, runtime system cập nhật **entity** và các component ECS; nó không cần `MonoBehaviour.Update` cho từng entity.
6. Dùng **Entities Hierarchy**, **Entities Inspector** và **Systems** window phù hợp phiên bản để xem world, entity và system; đừng chỉ nhìn Hierarchy GameObject của scene chính.

Với SubScene, Editor có **live baking** giúp xem thay đổi authoring trong một số chế độ; build phải có entity scene/baked content tương ứng. Đặt một authoring GameObject **ngoài SubScene mà không dùng workflow baking hợp lệ** có thể khiến system không thấy entity nào.

Nguồn: [Entities 1.4 overview](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/index.html), [Baking phases](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/baking-phases.html), [Entities Graphics](https://docs.unity.cn/Packages/com.unity.entities.graphics%401.4/manual/overview.html).

## 4. Viết component dữ liệu bằng IComponentData

Tạo `ForwardSpeed.cs`:

~~~csharp
using Unity.Entities;

// Dữ liệu runtime thuần unmanaged, không có MonoBehaviour.
public struct ForwardSpeed : IComponentData
{
    public float MetersPerSecond;
}

// Tham số kiểm tra thời điểm entity cần biến mất.
public struct DespawnAtZ : IComponentData
{
    public float LimitZ;
}
~~~

Hai component này **chỉ chứa dữ liệu**, không có `Update()`, không gọi `transform.position` và không giữ reference đến GameObject.

### Chọn dữ liệu nào cho component?

| Nhu cầu | Hướng thiết kế |
| --- | --- |
| Mỗi NPC có tốc độ riêng | `struct ForwardSpeed : IComponentData` với một `float`. |
| Hành vi “đang ngủ”/“có thể bắn” | Tag component hoặc `IEnableableComponent` cho phép bật/tắt logic mà không thêm/bớt loại component mỗi frame. |
| Một entity có nhiều inventory slots | `IBufferElementData` kết hợp `DynamicBuffer<T>`, quản lý capacity và lifetime. |
| Dữ liệu cấu hình bất biến chia sẻ lớn | Cân nhắc **BlobAssetReference** hoặc dữ liệu chia sẻ đúng mục đích; không copy một chuỗi/array managed vào mọi entity. |
| Phân nhóm các entity có dữ liệu chung | `ISharedComponentData` theo nhu cầu; giá trị thay đổi nhiều có thể gây **chunk fragmentation/structural changes**. |
| Tên hoặc nội dung văn bản | `FixedString`/ID/BlobAsset theo design; `string` managed trực tiếp không phù hợp với unmanaged component/Burst. |
| Trạng thái renderer, animator, audio phức tạp | Dùng package hỗ trợ/hybrid bridge; không nhét GameObject reference vào unmanaged component. |

**Unmanaged component** là dạng dễ tối ưu nhất cho Jobs/Burst. Entities cũng hỗ trợ **managed components** trong một số trường hợp, nhưng chúng có giới hạn truy cập và không có lợi thế tương đương khi xử lý Burst song song. `IComponentData` không tự đồng nghĩa mọi dữ liệu đều Burst-compatible.

### Component nhỏ có tốt hơn luôn không?

Một entity mang quá nhiều loại component kích thước lớn có thể làm **ít entity/chunk hơn**, tăng số chunks và chi phí truy vấn. Ngược lại, tách quá nhỏ và thêm/bớt chúng liên tục lại sinh nhiều archetypes/structural changes. Hãy thiết kế theo **trường nào được đọc cùng nhau, thay đổi cùng nhau và query nào thực sự chạy**.

## 5. Baker: biến thông số Inspector thành dữ liệu ECS

Baking nối workflow dễ dùng của GameObject/Prefab với runtime ECS. Nó **không chạy như một MonoBehaviour movement script**: Baker dùng để xây dữ liệu entity khi baking/liverebaking.

Tạo `ForwardMoverAuthoring.cs`:

~~~csharp
using Unity.Entities;
using UnityEngine;

public sealed class ForwardMoverAuthoring : MonoBehaviour
{
    [Min(0f)] public float metersPerSecond = 2f;
    public float despawnAtWorldZ = 20f;

    public sealed class Baker : Baker<ForwardMoverAuthoring>
    {
        public override void Bake(ForwardMoverAuthoring authoring)
        {
            // Động: entity cần dữ liệu transform để system sửa.
            Entity entity = GetEntity(TransformUsageFlags.Dynamic);

            AddComponent(entity, new ForwardSpeed
            {
                MetersPerSecond =
                    Mathf.Max(0f, authoring.metersPerSecond)
            });

            AddComponent(entity, new DespawnAtZ
            {
                LimitZ = authoring.despawnAtWorldZ
            });
        }
    }
}
~~~

**Cách dùng:** gắn script lên Cube trong SubScene và đặt `metersPerSecond=2`, `despawnAtWorldZ=20`. Baking sinh hai component ECS; transform của GameObject authoring được xử lý theo **TransformUsageFlags.Dynamic** để entity có dữ liệu transform cần thiết.

**Vì sao không tự gọi `GetComponent<Transform>()` lung tung trong Baker?** Unity theo dõi dependency của baker để **incremental baking** chính xác. Khi đọc dữ liệu từ GameObject/prefab/asset khác, dùng các hàm truy cập dependency-aware của Baker và khai báo dependency theo API tương ứng. Một baker **không được giả định thứ tự với các baker khác** hay đọc/sửa tùy ý component entity do baker khác tạo.

**Baking không bằng runtime spawning.** Thay đổi field của authoring trong Editor có thể kích hoạt re-bake; khi game chạy, nếu muốn đổi `ForwardSpeed` theo level progression, game phải **sửa component data của runtime entity** bằng system/EntityManager theo quy trình thích hợp.

Nguồn: [Baker overview & phases](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/baking-phases.html), [Unity Baker samples](https://github.com/Unity-Technologies/EntityComponentSystemSamples/blob/master/EntitiesSamples/Docs/baking.md).

## 6. ISystem: cập nhật nhiều entity bằng SystemAPI.Query

Tạo `ForwardMovementSystem.cs`:

~~~csharp
using Unity.Burst;
using Unity.Entities;
using Unity.Mathematics;
using Unity.Transforms;

[UpdateInGroup(typeof(SimulationSystemGroup))]
public partial struct ForwardMovementSystem : ISystem
{
    [BurstCompile]
    public void OnUpdate(ref SystemState state)
    {
        float dt = SystemAPI.Time.DeltaTime;

        // Query tự lọc entity có cả LocalTransform và
        // ForwardSpeed; RefRW được ghi, RefRO chỉ đọc.
        foreach (var (localTransform, speed) in
                 SystemAPI.Query<
                     RefRW<LocalTransform>,
                     RefRO<ForwardSpeed>>())
        {
            LocalTransform next = localTransform.ValueRO;

            next.Position += new float3(
                0f, 0f,
                speed.ValueRO.MetersPerSecond * dt);

            localTransform.ValueRW = next;
        }
    }
}
~~~

### Đọc từng dòng

- `public partial struct ... : ISystem` định nghĩa **unmanaged system**; `partial` cần cho source generation của Entities.
- `[UpdateInGroup(typeof(SimulationSystemGroup))]` đặt system trong nhóm simulation; **không hứa** thứ tự so với mọi system khác nếu chưa có ordering.
- `[BurstCompile]` yêu cầu code và dependency Burst hợp lệ; không đồng nghĩa hệ thống tự chạy đa luồng.
- `SystemAPI.Time.DeltaTime` cung cấp delta time của world/system hiện tại, không nhất thiết mọi group dùng cùng cách tính thời gian như `Time.deltaTime` của MonoBehaviour.
- `SystemAPI.Query<RefRW<LocalTransform>, RefRO<ForwardSpeed>>()` chỉ lấy entity có **cả hai component**, trong phạm vi world hiện tại và các điều kiện query mặc định.
- `RefRO<T>` biểu thị read-only; `RefRW<T>` biểu thị read-write, để runtime/job safety hiểu quyền truy cập.
- `LocalTransform` lưu vị trí/quaternion rotation/uniform scale cục bộ; khác với `Transform.position` của GameObject.
- `next.Position += ...` thay **giá trị** component chứ không thêm/bớt loại component: **không phải structural change**.

### Một đoạn tính tay

Với `MetersPerSecond=2` và giả sử một tick có `dt=0,02 s`:

\[
\Delta z=2\times0{,}02=0{,}04\ \mathrm{world\ units}.
\]

Sau **250 ticks** cố định 0,02 s, nếu không bị culling/physics can thiệp và tốc độ không đổi:

\[
z_{\mathrm{sau}}=z_{\mathrm{đầu}}+250\times0{,}04
=z_{\mathrm{đầu}}+10.
\]

Đây là **mô hình phép tính**, không phải giá trị đã quan sát trong Unity. `SimulationSystemGroup` có thể được update theo frame delta thực tế; ví dụ 250 ticks × 0,02 s không khẳng định đây là 250 khung hình thực của game.

### Các điều kiện để thấy cube di chuyển

1. System đã được **auto-discover/create** trong World phù hợp.
2. Entity đã được bake và loaded từ SubScene.
3. Entity thật sự có `ForwardSpeed` **và** `LocalTransform`.
4. Không có system/Physics khác ghi đè cùng transform sau đó.
5. Mesh có Entities Graphics renderer/compatible SRP nếu cần nhìn trực tiếp.
6. Tốc độ lớn hơn 0 và object chưa bị hệ despawn xóa.

Nếu không thấy chuyển động, hãy nhìn **Entities Hierarchy/Inspector và Systems window** trước khi tăng speed lên 1000.

Nguồn: [SystemAPI.Query — Entities 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-systemapi-query.html), [Jobs/systems overview](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-scheduling-jobs.html).

## 7. Tìm hiểu EntityQuery, RefRO, RefRW và quyền dữ liệu

`SystemAPI.Query` là lựa chọn rõ ràng khi xử lý từng entity trên **main thread**. Source generator của Entities tạo/cached query và type handles liên quan; bạn **không cần gọi `GetComponent` bằng tên string** cho mỗi NPC.

| Cách query | Ý nghĩa |
| --- | --- |
| `SystemAPI.Query<RefRO<ForwardSpeed>>()` | Đọc các entity có `ForwardSpeed`. |
| `SystemAPI.Query<RefRW<LocalTransform>, RefRO<ForwardSpeed>>()` | Có cả hai component; ghi transform, chỉ đọc speed. |
| `SystemAPI.Query<RefRO<Health>>().WithAll<PlayerTag>()` | Chỉ những entity có Health và PlayerTag. |
| `...WithNone<StunnedTag>()` | Lọc những entity không mang tag đó, theo semantics enableable/query. |
| `...WithEntityAccess()` | Thêm `Entity` ở **vị trí cuối tuple** trả về để xử lý định danh. |

**Những lưu ý quan trọng:**

- `Entity` không phải một type parameter bình thường trong `SystemAPI.Query<T>`; để lấy ID, dùng `WithEntityAccess()`.
- `RefRO/RefRW` thể hiện quyền đọc/ghi giúp job safety/dependencies; **không thay thế** việc thiết kế quyền sở hữu rõ ràng giữa systems.
- Khi hai systems **cùng ghi** một component, cần xác định ordering/dependencies, không tin rằng chữ “Update” trong tên class quyết định thứ tự.
- Một số API query đọc/ghi dynamic buffer có semantics riêng; không suy rằng `DynamicBuffer<T>` trong `SystemAPI.Query` mặc định read-only.
- Không lưu `RefRW<T>` hay `DynamicBuffer<T>` qua structural change rồi tiếp tục dùng: tham chiếu component có thể **bị vô hiệu khi chunk đổi**.
- `SystemAPI.Query` trong `foreach` không đồng nghĩa `ScheduleParallel()`; muốn đa luồng dùng `IJobEntity`/`IJobChunk` hoặc API scheduling phù hợp.

### Enableable component để tránh thêm/bớt tag liên tục

Đối với trạng thái **đang tạm dừng AI**, thay vì mỗi frame `AddComponent<StunnedTag>` rồi `RemoveComponent<StunnedTag>`, bạn có thể thiết kế một component implement `IEnableableComponent` và **toggle trạng thái enabled**. Điều này có thể tránh structural change, nhưng phải kiểm semantics của query: component **disabled** thường được xử lý như không hiện diện trong truy vấn thông thường, trừ khi API/filter chỉ định cách khác.

~~~csharp
using Unity.Entities;

public struct CanMove : IComponentData, IEnableableComponent
{
}
~~~

**Để dùng**, Baker hoặc spawn code phải **add CanMove trước**, sau đó chuyển enabled state bằng API ECS phù hợp, và movement query cần lọc `WithAll<CanMove>()`. Đoạn `ForwardMovementSystem` trước đó **chưa lọc CanMove**, nên chỉ copy component này vào project **không tự khiến movement dừng**.

Nguồn: [EntityQuery and SystemAPI.Query](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-systemapi-query.html), [Structural changes](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/optimize-structural-changes.html).

## 8. Structural changes: vì sao không DestroyEntity ngay giữa foreach?

Một số hành động thay **cấu trúc** entity:

| Hành động | Structural change? |
| --- | --- |
| Thay `ForwardSpeed.MetersPerSecond` | **Không** (sửa giá trị đã tồn tại). |
| Sửa `LocalTransform.Position` | **Không** (sửa giá trị đã tồn tại). |
| Tạo entity hoặc instantiate entity prefab | **Có**. |
| Destroy entity | **Có**. |
| Add/Remove loại `IComponentData` | **Có**. |
| Thay giá trị của shared component | **Có thể đổi nhóm/chunk**, phải xem như chi phí structural. |
| Enable/Disable `IEnableableComponent` | **Không** đổi archetype khi chỉ toggle enabled state. |

Structural change có thể chuyển entity giữa chunks, invalidates cached component references và **gây sync point**, làm main thread chờ jobs truy cập dữ liệu liên quan. Vì thế không gọi `EntityManager.DestroyEntity(e)` trực tiếp **trong vòng foreach đang duyệt query**, vì nó có thể làm invalid iterator/query state.

### Ví dụ: xóa entity khi đi quá trục Z

Tạo `DespawnAtZSystem.cs`:

~~~csharp
using Unity.Collections;
using Unity.Entities;
using Unity.Transforms;

// Bảo đảm logic kiểm giới hạn chạy sau movement.
[UpdateInGroup(typeof(SimulationSystemGroup))]
[UpdateAfter(typeof(ForwardMovementSystem))]
public partial struct DespawnAtZSystem : ISystem
{
    public void OnUpdate(ref SystemState state)
    {
        // Demo main-thread: thu lệnh, rồi Playback sau foreach.
        using (var ecb = new EntityCommandBuffer(Allocator.Temp))
        {
            foreach (var (transform, rule, entity) in
                     SystemAPI.Query<
                         RefRO<LocalTransform>,
                         RefRO<DespawnAtZ>>()
                     .WithEntityAccess())
            {
                if (transform.ValueRO.Position.z >=
                    rule.ValueRO.LimitZ)
                {
                    ecb.DestroyEntity(entity);
                }
            }

            // EntityManager chỉ bị thay đổi sau khi
            // query enumeration đã kết thúc.
            ecb.Playback(state.EntityManager);
        }
    }
}
~~~

**Cách hoạt động:**

1. Duyệt các entity có `LocalTransform` và `DespawnAtZ`.
2. Khi `Position.z >= LimitZ`, **ghi lệnh** `DestroyEntity` vào buffer.
3. Sau khi vòng foreach hoàn tất, `Playback` tạo structural changes thực trên main thread.
4. `using` giải phóng ECB đã tự tạo. Không có job đang ghi vào buffer này.

**Hạn chế:** `Playback` thủ công mỗi tick chỉ là mẫu học tập. Nếu nhiều systems cùng ghi structural changes, dùng `EndSimulationEntityCommandBufferSystem` hoặc ECB system thích hợp để gom lệnh và **giảm sync points**; khi ECB do system đó tạo, **không tự Playback/Dispose**. Nếu job viết ECB, dùng `ParallelWriter`, quản lý dependencies và playback sau khi job hoàn tất.

Nguồn: [Entity command buffer overview — Entities 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-entity-command-buffers.html), [Optimize structural changes](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/optimize-structural-changes.html).

## 9. Tạo nhiều entity từ prefab: một mẫu spawn một lần

Tạo một Cube Prefab `PF_EntityCube` có `ForwardMoverAuthoring`, MeshFilter/MeshRenderer và transform phù hợp. Tạo trong SubScene một GameObject `SpawnerConfig` riêng để chứa `SpawnGridAuthoring`.

Tạo `SpawnGridAuthoring.cs`:

~~~csharp
using Unity.Entities;
using UnityEngine;

public struct SpawnGridRequest : IComponentData
{
    public Entity Prefab;
    public int Count;
    public int Columns;
    public float Spacing;
}

public sealed class SpawnGridAuthoring : MonoBehaviour
{
    public GameObject prefab;

    [Min(1)] public int count = 1000;
    [Min(1)] public int columns = 40;
    [Min(0.1f)] public float spacing = 1.2f;

    public sealed class Baker : Baker<SpawnGridAuthoring>
    {
        public override void Bake(SpawnGridAuthoring authoring)
        {
            if (authoring.prefab == null)
                return;

            Entity owner = GetEntity(TransformUsageFlags.None);
            Entity prefabEntity = GetEntity(
                authoring.prefab,
                TransformUsageFlags.Dynamic);

            AddComponent(owner, new SpawnGridRequest
            {
                Prefab = prefabEntity,
                Count = Mathf.Clamp(authoring.count, 1, 5000),
                Columns = Mathf.Max(1, authoring.columns),
                Spacing = Mathf.Max(0.1f, authoring.spacing)
            });
        }
    }
}
~~~

Tạo `SpawnGridOnceSystem.cs`:

~~~csharp
using Unity.Collections;
using Unity.Entities;
using Unity.Mathematics;
using Unity.Transforms;

[UpdateInGroup(typeof(InitializationSystemGroup))]
public partial struct SpawnGridOnceSystem : ISystem
{
    public void OnCreate(ref SystemState state)
    {
        // Sau khi request được gỡ, system không tick vô ích.
        state.RequireForUpdate<SpawnGridRequest>();
    }

    public void OnUpdate(ref SystemState state)
    {
        using (var ecb = new EntityCommandBuffer(Allocator.Temp))
        {
            foreach (var (request, owner) in
                     SystemAPI.Query<RefRO<SpawnGridRequest>>()
                     .WithEntityAccess())
            {
                var data = request.ValueRO;

                int columns = math.max(1, data.Columns);
                int count = math.clamp(data.Count, 1, 5000);
                float spacing = math.max(0.1f, data.Spacing);

                for (int i = 0; i < count; i++)
                {
                    Entity created = ecb.Instantiate(data.Prefab);

                    // Mỗi entity có LocalTransform do
                    // prefab bake với Dynamic transform usage.
                    float3 position = new float3(
                        (i % columns) * spacing,
                        (i / columns) * spacing,
                        0f);

                    ecb.SetComponent(
                        created, LocalTransform.FromPosition(position));
                }

                // Một lần spawn trên mỗi request entity.
                ecb.RemoveComponent<SpawnGridRequest>(owner);
            }

            ecb.Playback(state.EntityManager);
        }
    }
}
~~~

**Giải thích:** request entity chứa prefab **ECS reference**, count, columns, spacing. ECB instantiate 1.000 entity từ prefab đã bake; `RemoveComponent<SpawnGridRequest>` đánh dấu request đã tiêu thụ. Entity được tạo bằng ECB là **placeholder** cho đến playback, nhưng có thể dùng ngay trong **những lệnh tiếp theo của cùng ECB** để `SetComponent`.

### Cảnh báo khi chạy thử

- `LocalTransform.FromPosition` đặt vị trí và dùng default rotation/scale theo helper; nếu prefab có scale/rotation cần giữ, phải tính transform dựa trên dữ liệu prefab thay vì thay toàn bộ.
- `GetEntity(authoring.prefab, TransformUsageFlags.Dynamic)` phải thực hiện khi prefab được tham chiếu hợp lệ và baking xử lý dependency.
- `SpawnerConfig` phải được bake/load; đừng gắn thêm cùng SpawnGridAuthoring ở nhiều nơi rồi thắc mắc vì sao số entity nhân đôi.
- **Khi đo số entity**, bỏ Cube authoring thử riêng ở mục 6 (hoặc đếm riêng nó), và quan sát ngay sau lần spawn trước khi movement/despawn làm tổng số giảm. Mẫu tạo **1.000 instance từ một request**, không bảo đảm toàn World chỉ có 1.000 entity vì còn config entity và các hệ thống liên quan.
- Nếu `DespawnAtZSystem` đang chạy, entity chuyển từ `z=0` với `2 units/s` sẽ dần bị xóa ở `z=20`. 1.000 entity có thể bị xóa cùng lúc, tạo structural burst; phải ghi nhận trong Profiler.
- 1.000 MeshRenderers, dù dùng Entities Graphics, vẫn có thể **GPU-bound** trên thiết bị yếu. Không quy mọi thay đổi FPS cho ECS movement CPU.
- `SpawnGridOnceSystem` là system runtime; nếu cần **spawn lặp** theo wave, phải thiết kế request lifecycle mới, không sửa `Count` trực tiếp trên authoring prefab rồi chờ runtime tự spawn lại.

## 10. ECS có tự chạy đa luồng không? Job System và Burst

**Không.** `ISystem` + `SystemAPI.Query` trong ví dụ movement duyệt **trên main thread**. `[BurstCompile]` có thể tối ưu mã tương thích nhưng **không tự chia workload ra nhiều worker threads**.

Với khối lượng đủ lớn, có thể chuyển phần xử lý thuần dữ liệu sang `IJobEntity` và `ScheduleParallel()`:

~~~csharp
using Unity.Burst;
using Unity.Entities;
using Unity.Mathematics;
using Unity.Transforms;

// Job xử lý unmanaged components, không dùng GameObject API.
[BurstCompile]
public partial struct ForwardMovementJob : IJobEntity
{
    public float DeltaSeconds;

    public void Execute(
        ref LocalTransform localTransform,
        in ForwardSpeed speed)
    {
        localTransform.Position += new float3(
            0f, 0f,
            speed.MetersPerSecond * DeltaSeconds);
    }
}

// Chỉ là phương án thay thế: KHÔNG chạy đồng thời
// với ForwardMovementSystem vì sẽ di chuyển hai lần.
[DisableAutoCreation]
[UpdateInGroup(typeof(SimulationSystemGroup))]
public partial struct ForwardMovementJobSystem : ISystem
{
    [BurstCompile]
    public void OnUpdate(ref SystemState state)
    {
        new ForwardMovementJob
        {
            DeltaSeconds = SystemAPI.Time.DeltaTime
        }.ScheduleParallel();
    }
}
~~~

**Chính sách bài lab:** Giữ `ForwardMovementSystem` chạy tự động trong phần thực hành cơ bản. Nếu thử Jobs, **thay thế có kiểm soát** system cũ bằng `ForwardMovementJobSystem` trong world thích hợp, không tạo cả hai system cùng cập nhật `LocalTransform`. `DisableAutoCreation` giúp tránh kích hoạt hệ job demo chỉ bằng việc copy source vào project; muốn thử phải chủ động tạo/đăng ký system phù hợp.

### Dùng Jobs/Burst cần chú ý gì?

- Các component cho job phải tuân thủ **unmanaged/Burst restrictions**; không gọi `GameObject.Instantiate`, `Transform.position` hay đa số `UnityEngine.Object` APIs tùy tiện trên worker thread.
- Job scheduler theo dõi dữ liệu **read/write dependencies**; dùng `state.Dependency`/API scheduling của Entities theo đúng phiên bản thay vì gọi `Complete()` ngay lập tức ở mọi chỗ.
- Với số entity rất nhỏ, chi phí schedule/dispatch, đồng bộ và chuyển đổi dữ liệu có thể cao hơn lợi ích.
- `IJobEntity` thường sinh entity queries theo types trong `Execute`; cách truyền `in`/`ref` ảnh hưởng quyền đọc/ghi và khả năng lập lịch song song.
- Burst không biên dịch mọi C# code/managed object; xác nhận **Burst enabled** trên đúng platform/build.
- Chỉ tối ưu khi Profiler chứng minh bottleneck nằm ở phần tính toán; nhiều NPC bị nghẽn **NavMesh, physics, animation, rendering hoặc main-thread bridge**, không phải mỗi phép cộng float3.

Nguồn: [Job system in Entities — 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-scheduling-jobs.html), [Unity Entities upgrade 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/upgrade-guide.html).

## 11. System Groups, thứ tự và tính đúng của mô phỏng

Các nhóm thường gặp:

| Nhóm | Mục đích chung | Lưu ý |
| --- | --- | --- |
| `InitializationSystemGroup` | Khởi tạo/chuẩn bị, một số thao tác spawn/load. | System spawn demo chạy ở đây. |
| `SimulationSystemGroup` | Cập nhật logic gameplay; có các nhóm con tùy package. | Movement và despawn demo; ordering rõ ràng khi cùng sửa dữ liệu. |
| `FixedStepSimulationSystemGroup` | Logic simulation ở nhịp cố định theo cấu hình. | Nếu xử lý physics/deterministic tick, cần xem bước thời gian phù hợp. |
| `PresentationSystemGroup` | Kết nối dữ liệu simulation với trình bày/rendering. | Không dùng presentation để giải quyết mọi combat authoritative. |

- `[UpdateAfter(typeof(ForwardMovementSystem))]` quy định quan hệ để **despawn sau movement** khi hai system trong nhóm thích hợp.
- Nếu một system khác cũng viết `LocalTransform` (ví dụ Physics/animation), phải xác định **owner** và thứ tự cập nhật, không dựa vào tên file hay trật tự xuất hiện trong project.
- Một system có thể dùng `OnCreate`, `OnUpdate`, `OnDestroy` để khởi tạo/cập nhật/dọn state; không tự coi chúng là tương đương `Awake/Start/OnDestroy` từng GameObject.
- Một game có thể có **Client World, Server World, Baking World** hoặc world phụ; entity và query thuộc **một World cụ thể**. Không giữ Entity handle ở World này rồi đưa cho EntityManager của World khác.
- Nếu cần save/load, không serialize `Entity.Index/Version` để coi là ổn định; thiết kế **StableGameplayId** và map lại khi load.

### Hệ thống ECS và MonoBehaviour có thể cùng tồn tại

Bạn không cần đổi toàn bộ menu, camera, audio và animation sang ECS chỉ để quản lý 2.000 projectile. Một giải pháp **hybrid** có thể giữ UI/Camera ở GameObject, còn swarm logic xử lý bằng entity. Phần **bridge** giữa hai mô hình phải quy định rõ:

1. **Ai là nguồn dữ liệu đúng** cho HP, position, inventory?
2. **Khi nào copy dữ liệu** Entity → UI hoặc MonoBehaviour → ECS?
3. **Ai giữ lifetime** khi scene unload, entity despawn, pool release?
4. **Độ trễ chấp nhận được** giữa simulation và hiển thị?
5. **Có đang copy hàng nghìn Transform** qua cầu nối mỗi frame, làm mất lợi ích bố trí dữ liệu không?

## 12. Debug trong Unity Editor: tìm entity và system đúng World

### Mỗi khi không thấy entity chuyển động

| Triệu chứng | Khả năng | Kiểm tra |
| --- | --- | --- |
| System không thấy entities | Prefab/authoring ngoài SubScene, baking không chạy, world chưa load. | Entities Hierarchy, Entities Inspector, SubScene state. |
| Entity có `ForwardSpeed` nhưng không có `LocalTransform` | Transform usage/baking workflow sai. | Inspect components trên entity baked. |
| Entity đã bake nhưng không có mesh | Chưa có Entities Graphics hoặc authoring MeshRenderer không bake đúng. | Package, URP/HDRP compatibility, render components. |
| Entity đứng yên | Speed=0, system disabled, update group không chạy. | Systems window và component values. |
| Entity di chuyển rồi biến mất | `DespawnAtZSystem` xóa tại ngưỡng Z. | Tạm tắt despawn system khi kiểm movement. |
| Spawn ra nhiều entity hơn mong đợi | Có hai SpawnGridRequest hoặc hai world/scene load. | Query count, xem owner request entities. |
| Chuyển động gấp đôi | Cả main-thread movement và job movement cùng bật. | Systems window, loại một system, so transform mỗi tick. |
| Có một frame giật khi spawn | ECB playback tạo 1.000 entities cùng frame. | Structural Changes profiler, batching/spread theo ngân sách. |
| Entity bị sai vị trí sau khi spawn | `SetComponent(LocalTransform.FromPosition)` ghi đè prefab transform. | Kiểm position/scale/rotation cần giữ. |
| Compile lỗi `Entities.ForEach`/`ConvertToEntity` | Copy tutorial Entities 0.5 vào Entities 1.4. | Kiểm version và dùng Baker/ISystem/SystemAPI mới. |
| Job báo safety error | Trùng quyền ghi component, dependency/ECB sai. | Kiểm `ref`/`in`, `ScheduleParallel` và lifecycle. |
| Memory tăng sau scene reload | SubScene/world/ECB/NativeContainer/Graphics refs còn owner. | Entity Hierarchy, Memory Profiler, dispose/release. |

**Profiler không chỉ đo FPS.** Đọc các nhóm marker **Entities systems**, **Structural Changes**, CPU main/worker, GC Alloc, Memory và rendering nếu liên quan. Một entity query nhanh không có nghĩa tổng game nhanh khi việc bridge/rendering tốn lớn.

### Cách tách lỗi logic khỏi lỗi trình bày

Nếu `LocalTransform.Position.z` đã thay đổi nhưng Cube **không chuyển trong Game view**, kiểm Entities Graphics/baking/visible camera trước. Nếu Cube chuyển nhưng collision trong `UnityEngine.Physics` không phản ứng, đừng mặc định entity có collider GameObject: phải dùng **physics package/hybrid integration** đúng thiết kế. Nếu entity biến mất đúng sau 10 giây, đó có thể là `DespawnAtZ` đã hoạt động, không phải leak render.

## 13. Đo hiệu năng và chọn khi nào dùng ECS

### Một ví dụ workload (giả định)

Một game có:

- **1.000** Cube entities;
- mỗi entity có một `ForwardSpeed` và `LocalTransform`;
- movement system chỉ cộng delta Z;
- đợt spawn tạo 1.000 instance **một lần**;
- hệ despawn xóa entity khi Z đạt 20 world units;
- thiết bị mục tiêu chạy **60 FPS**, budget lý thuyết **16,67 ms/frame**.

Có thể lập ba cấu hình:

| Cấu hình | Mô tả | Cần đo |
| --- | --- | --- |
| **A – GameObject** | 1.000 MonoBehaviour NpcMover, cùng movement, hình ảnh và lifetime. | Main-thread script time, rendering, memory, frame p95/p99. |
| **B – ECS query** | 1.000 Entities + một ISystem `SystemAPI.Query`, Burst nếu hợp lệ. | System update, structural changes, graphics bridge, memory/chunks. |
| **C – ECS Jobs/Burst** | Cùng dữ liệu nhưng `IJobEntity.ScheduleParallel` thay movement system B. | Schedule cost, worker utilization, dependency, total frame time. |

**Không so A là 1.000 SpriteRenderers còn B là 1.000 cubes tĩnh rồi kết luận ECS nhanh hơn.** Cần giữ cùng hình ảnh/visibility, AI, physics, scene và platform. Với 1.000 phép cộng vector, **C có thể chậm hơn B** vì job scheduling. Với 100.000 entity tính toán nặng và data layout hợp lý, C có thể có lợi hơn; vẫn phải đo.

### Phân tích bộ nhớ sơ bộ

Một component `ForwardSpeed` có một `float` 4 byte ở mức dữ liệu C#; `LocalTransform` chứa position, rotation và uniform scale. Không lấy `1.000×4=4 KiB` rồi tuyên bố “ECS chỉ tốn 4 KiB RAM”: còn **LocalTransform, entity IDs, chunk header/alignment, graphics/physics data, buffers và world overhead**.

**Archetype fragmentation** cũng quan trọng: nếu có rất nhiều tổ hợp component hiếm, số chunks có thể tăng và tỷ lệ lấp đầy thấp. Xem **Archetypes window** để biết nhóm nào có nhiều chunks và memory không sử dụng.

### KPI đề xuất

| KPI | Cách đọc |
| --- | --- |
| `ForwardMovementSystem` CPU ms p50/p95 | Chi phí cập nhật, nhưng phải xét số entity thực tế. |
| `SpawnGridOnceSystem`/ECB playback ms | Spike structural khi tạo 1.000 entities. |
| `DespawnAtZSystem`/ECB playback ms | Spike khi 1.000 entity cùng bị xóa. |
| Main/worker thread busy & wait | Xác định job có thật sự dùng worker hiệu quả không. |
| Chunks/archetypes count & occupancy | Bố trí bộ nhớ có phân mảnh lớn không. |
| GC Alloc / Native memory | Kiểm allocations và ownership, không chỉ managed heap. |
| Frame p50/p95/p99 & GPU time | Độ mượt toàn game, không chỉ logic system. |
| Correctness | Mỗi entity đến đúng vị trí, bị xóa đúng ngưỡng, không spawn trùng. |

## 14. Ma trận kiểm thử ECS cơ bản

| ID | Thử nghiệm | Tiêu chí PASS |
| --- | --- | --- |
| **E01** | Cài Entities đúng phiên bản, project compile. | Không có API cũ không tương thích. |
| **E02** | GameObject có ForwardMoverAuthoring đặt trong SubScene. | Baked entity có `ForwardSpeed` và `DespawnAtZ`. |
| **E03** | Baker yêu cầu Dynamic transform. | Entity có `LocalTransform`; query movement match. |
| **E04** | Tốc độ 2 units/s, bước thời gian giả định 0,02 s. | Dịch 0,04 units/tick trước các tác động khác. |
| **E05** | 1 entity speed=0. | Vị trí không đổi do movement system. |
| **E06** | 1 entity thiếu ForwardSpeed. | Không được movement query xử lý. |
| **E07** | Entity đi đến LimitZ=20. | Despawn sau movement, không sửa cấu trúc trong foreach. |
| **E08** | SpawnGrid count=1.000, columns=40. | Có đúng 1.000 entity instances từ request duy nhất. |
| **E09** | Spawner tick lần kế tiếp. | Request đã Remove, không spawn thêm. |
| **E10** | Spawn prefab thiếu/không có LocalTransform. | Setup được phát hiện và sửa trước khi playback; không gọi mẫu là an toàn với prefab tùy ý. |
| **E11** | Xóa 1.000 entity cùng frame. | Đo spike structural; không crash/query invalidation. |
| **E12** | Bật cả hai movement systems để thử sai. | Test phát hiện di chuyển gấp đôi; tắt một system. |
| **E13** | Thử `ScheduleParallel` chỉ với dữ liệu unmanaged. | Không safety exception/illegal UnityEngine API. |
| **E14** | Chuyển SubScene hoặc reload scene. | Không giữ stale entity handle qua World/scene lifetime. |
| **E15** | Cấu hình thiếu Entities Graphics. | Có thể đo data systems, nhưng **không** tuyên bố cube phải render. |
| **E16** | So 1.000 GameObject với 1.000 ECS entities. | Cùng workload, platform/quality và profiling settings. |
| **E17** | So 1.000 với 10.000 entities. | Ghi throughput, memory/chunk occupancy, CPU p95. |
| **E18** | Build release-like và Development Build. | Thống kê tách debug overhead, không dùng Deep Profile chốt FPS. |

**Không tự gắn PASS khi chưa mở Unity Editor/Player.** Phần mã trong tài liệu là mẫu để người học thực hành; việc compile, chạy Player, số benchmark phải do môi trường dự án xác nhận.

## 15. Bài thực hành: 1.000 entity di chuyển và biến mất

### Dữ kiện

Bạn đang làm scene `SCN_EcsIntro`:

- Unity 6, package **Entities 1.4.x**, Burst/Collections phù hợp; nếu muốn render bằng Cube, cài Entities Graphics và thiết lập SRP được hỗ trợ.
- Một SubScene `SS_EntitiesIntro` chứa `SpawnerConfig` gắn `SpawnGridAuthoring`.
- Prefab `PF_EntityCube` có `ForwardMoverAuthoring` với `metersPerSecond=2`, `despawnAtWorldZ=20`.
- Spawner có `count=1000`, `columns=40`, `spacing=1,2` world units, tạo lưới **40 cột × 25 hàng** tại `z=0`.
- `ForwardMovementSystem` cộng delta Z, `DespawnAtZSystem` xóa khi `z >= 20`.
- Phương án Jobs có `ForwardMovementJobSystem` **DisableAutoCreation**, chỉ kích hoạt khi so phương án C và đã tắt movement B.
- Target 60 FPS, ngân sách lý thuyết **16,67 ms/frame**; chưa có dữ liệu hiệu năng thực tế.

### Nhiệm vụ

1. Cài package cần thiết, kiểm version; tạo main scene, SubScene và prefab authoring.
2. Ghi rõ ba vai trò **Entity, Component, System** trên sơ đồ scene của bạn.
3. Biên dịch `ForwardSpeed`/`DespawnAtZ`, `ForwardMoverAuthoring`, `ForwardMovementSystem` và `DespawnAtZSystem`.
4. Tạo một Cube authoring trong SubScene, cho Play, xem entity data trong Entities Hierarchy/Inspector.
5. Quan sát `LocalTransform.Position.z` tăng; nếu không thấy Cube, kiểm Entities Graphics/Camera trước khi sửa movement.
6. Thêm `SpawnGridAuthoring` và `SpawnGridOnceSystem`, tạo 1.000 instances; xác minh **không spawn lặp** frame sau.
7. Chạy đến lúc z đạt 20; kiểm số entity giảm và thời gian ECB playback có hitch không.
8. Tạm tắt despawn system để đo movement ở trạng thái 1.000 entity ổn định, tránh sai lệch do entity count đang giảm.
9. Đặt một entity speed=0, một entity speed=5, so bước dịch; có thể tạo prefab/config riêng, không sửa struct code chỉ để thử từng entity.
10. Chạy benchmark A/B/C với cùng số lượng và graphics settings; **không bật B và C đồng thời**.
11. Dùng Unity Profiler/Entities tools ghi CPU main/worker time, structural change spike, memory/chunks, p50/p95/p99 và GPU time.
12. Tăng workload lên 10.000 entities trên thiết bị phù hợp; ghi lại **khi nào job scheduling bù được overhead**, không kết luận từ một frame.
13. Làm một bảng E01–E18 với PASS/FAIL/BLOCKED; ghi rõ case không thử được vì thiếu device/package.
14. Giải thích khi nào game của bạn nên **giữ GameObjects**, khi nào chỉ chuyển swarm/projectiles hoặc simulation có dữ liệu đơn giản sang ECS.

### Tự đối chiếu

- `Entity` là ID **trong World**, không phải một GameObject instance hoặc save ID bền.
- `ForwardSpeed` chỉ chứa **dữ liệu**, còn movement thuộc `ISystem`; Baker chuyển Inspector authoring thành component.
- `SystemAPI.Query<RefRW<LocalTransform>, RefRO<ForwardSpeed>>` lấy entity có **cả hai** loại component và chạy **main thread** trong ví dụ.
- `[BurstCompile]` không tự biến foreach thành parallel job.
- `DestroyEntity` là structural change; mẫu ECB thực hiện Playback **sau** khi foreach kết thúc.
- Động tác `Add/RemoveComponent` thường đổi archetype và có chi phí; đổi **giá trị** component thường không.
- `SpawnGridOnceSystem` có request được gỡ bằng ECB sau lần spawn; không spawn trùng ở frame kế tiếp.
- Với 2 units/s và giả định 5 giây simulated time, entity đi **10 units** dọc Z; ở z=20 nó được xóa theo điều kiện.
- Một entity có `LocalTransform` không tự render, cần render data/Entities Graphics đúng platform.
- Mọi kết luận về tốc độ ECS/Jobs chỉ dựa trên **Profiler trong Player build tương đương**, không dựa vào lời hứa “ECS luôn nhanh”.

## 16. Checklist khi bắt đầu dùng ECS trong dự án thật

- [ ] Nêu được workload và lý do cần ECS, không chuyển code chỉ vì trào lưu.
- [ ] Ghi chính xác Unity/Entities/Burst/Collections/Entities Graphics package versions.
- [ ] Phân biệt GameObject authoring, Baker, SubScene và runtime entity.
- [ ] Component dữ liệu có kiểu và quyền truy cập rõ ràng; tránh managed reference trong hot path.
- [ ] System query đúng loại component/enable state, không lặp update ở hai systems.
- [ ] Không serialize Entity index/version làm ID ổn định cho save/network.
- [ ] Không thay archetype liên tục nếu chỉ cần sửa giá trị hoặc bật/tắt enableable state.
- [ ] ECB được Playback/Dispose đúng owner và sau query/jobs; không playback buffer hệ thống cung cấp bằng tay.
- [ ] World/scene lifetime và hệ thống spawn/despawn có chủ sở hữu rõ.
- [ ] Không gọi UnityEngine.Object API tùy ý trong Burst/job worker.
- [ ] Jobs có dependency và tài nguyên NativeContainer được quản lý/Dispose khi dùng.
- [ ] Rendering, Physics, UI, Audio hybrid có nguồn dữ liệu đúng và bridge cập nhật có ngân sách.
- [ ] Có test query rỗng, prefab thiếu, 1.000 spawn, despawn, reload SubScene và multiple worlds.
- [ ] Profiler đo **tổng gameplay/frame**, không chỉ thời gian một system.
- [ ] Có A/B cùng số entity, hình ảnh, thiết bị và release-like confirmation.

## 17. Kết luận và tài liệu tham khảo

**Unity ECS tách danh tính, dữ liệu và hành vi**: Entity là handle trong World, `IComponentData` chứa trạng thái, `ISystem`/`SystemAPI.Query` thực hiện cùng quy tắc cho nhiều entity. Các entities có cùng archetype được bố trí trong chunks để xử lý theo lô. Baker đưa dữ liệu từ authoring GameObjects/SubScenes sang runtime, còn `EntityCommandBuffer` giúp hoãn structural changes tới thời điểm an toàn. Burst và Job System là các công cụ **bổ sung**, không tự được kích hoạt chỉ vì có entity.

**Tài liệu Unity chính thức và ví dụ:**

1. [Entities 1.4 — package overview](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/index.html) — ECS/DOTS concepts, packages và workflows.
2. [Archetypes concepts — 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/concepts-archetypes.html) — archetype, chunk 16 KiB và data layout.
3. [Baking phases — 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/baking-phases.html) — Baker, authoring, incremental baking, baking systems.
4. [SystemAPI.Query — 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-systemapi-query.html) — RefRO/RefRW, WithEntityAccess và source generation.
5. [Entity command buffers — 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-entity-command-buffers.html) — ghi thay đổi và Playback.
6. [Optimize structural changes — 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/optimize-structural-changes.html) — sync points, archetype changes và enableable alternatives.
7. [Job System in Entities — 1.4](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/systems-scheduling-jobs.html) — IJobEntity, IJobChunk, dependencies và parallel scheduling.
8. [Entities 1.4 upgrade guide](https://docs.unity.cn/Packages/com.unity.entities%401.4/manual/upgrade-guide.html) — khác biệt với tutorials/Aspects/Entities.ForEach cũ.
9. [Entities Graphics overview](https://docs.unity.cn/Packages/com.unity.entities.graphics%401.4/manual/overview.html) — baking/rendering entities.
10. [Unity ECS samples — baking](https://github.com/Unity-Technologies/EntityComponentSystemSamples/blob/master/EntitiesSamples/Docs/baking.md) và [ECB samples](https://github.com/Unity-Technologies/EntityComponentSystemSamples/blob/master/EntitiesSamples/Docs/entity-command-buffers.md) — workflow thực hành của Unity Technologies.
11. [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html) — CPU/Memory và performance evidence trên thiết bị đích.

> **Phạm vi:** mã C# nhằm minh họa **Unity Entities 1.4.x**; package versions và syntax có thể khác trong project dùng Entities 1.0/1.3/phiên bản mới hơn. Ví dụ chưa được biên dịch hoặc chạy Unity Player trong bước tạo nội dung. Các phép tính chuyển động là giả định đơn giản, không phải benchmark; vòng Content QA học thuật chuyên sâu thuộc STEP 6.
