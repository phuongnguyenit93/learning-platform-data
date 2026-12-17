# Dùng Baker chuyển dữ liệu thiết lập đàn cá thành các component trong Entities

## 1. Bài toán: một đàn cá, một cấu hình tác giả nội dung, nhiều Entity

Trong game khám phá đại dương **MiniRunner Ocean**, level designer cần bố trí một đàn **1.200 con cá** trong vùng nước quanh rạn san hô. Người thiết kế muốn chỉnh số lượng, kích thước vùng bơi, khoảng tốc độ, seed sinh vị trí và prefab cá **ngay trong Inspector**, không phải gắn và cấu hình 1.200 MonoBehaviour giống nhau. Lập trình viên muốn hệ mô phỏng cập nhật vị trí bằng **Entities + Jobs + Burst**, còn camera, UI, âm thanh và nhiệm vụ tiếp tục chạy bằng GameObject bình thường.

Giải pháp của bài là chia trách nhiệm:

1. **Authoring GameObject:** nơi nhập thông số đàn cá trong Unity Editor.
2. **Baker:** chuyển các giá trị đó thành `IComponentData` unmanaged và một **tham chiếu Entity prefab** khi scene được bake.
3. **Runtime spawn system:** đọc các component đã bake, tạo đúng số cá bằng `EntityCommandBuffer`.
4. **Runtime swim system:** dùng `IJobEntity` cập nhật các cá đã sinh; không đọc MonoBehaviour trong job.
5. **Profiler và kiểm thử:** xác minh count, dữ liệu, prefab, quá trình incremental baking, thời gian spawn, movement và GPU rendering.

Bài thuộc chương **Đo hiệu năng Jobs và ECS** của module **GAME_UNITY**: phát triển trò chơi bằng Unity từ scene, GameObject, prefab, C#/MonoBehaviour đến vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Điểm học thuật quan trọng nhất ở đây là **Baker thiết lập dữ liệu một lần theo workflow baking**, **không** phải vòng lặp sinh cá trong mỗi frame của game.

### Kết quả cần đạt

- Biết viết `Baker<FishSchoolAuthoring>` để chuyển từng trường Inspector sang một hoặc nhiều component ECS.
- Biết dùng `GetEntity(TransformUsageFlags.Dynamic)` và `GetEntity(prefab, TransformUsageFlags.Dynamic)` đúng mục đích.
- Phân biệt **bake-time** và **runtime**; không gọi `Instantiate(GameObject)` trong Baker để sinh 1.200 cá.
- Dùng `IComponentData` không chứa reference managed; hiểu vai trò `Entity` prefab, `LocalTransform` và `Prefab` tag.
- Biết xử lý **structural changes** khi spawn bằng `EntityCommandBuffer`, và sử dụng `ScheduleParallel` với `state.Dependency`.
- Đo chi phí tổng thể, nhận diện lỗi ID, thiếu prefab, sai scale, scene unload và duplicate spawn.

**Phiên bản và phạm vi:** Ví dụ dùng **Unity 6**, **Entities 1.4.x**, Unity Mathematics, Burst và Entities Graphics tương thích. Packages phải được cài đúng phiên bản cho dự án. Phần chuyển động chỉ là **mô phỏng đàn cá cách điệu bật hướng tại biên**, không phải thuật toán boids có alignment/cohesion/separation hay Unity Physics. Camera/UI vẫn có thể là GameObject.

## 2. Baking khác gì Instantiate và MonoBehaviour?

### 2.1. Hai thế giới và ba thời điểm

```text
                         UNITY EDITOR
  GameObject "School_A" (trong SubScene)
    └─ FishSchoolAuthoring
       ├─ FishPrefab: PFB_Fish
       ├─ FishCount: 1200
       ├─ HalfExtents: (10, 3, 8)
       ├─ MinSpeed: 1
       ├─ MaxSpeed: 2.5
       └─ Seed: 202612
                │
                ▼  Baker (bake-time, không phải mỗi frame)
  Entity School_A
    ├─ LocalTransform
    └─ FishSchoolSettings
       ├─ Entity FishPrefab
       ├─ Count / Seed
       └─ HalfExtents / MinSpeed / MaxSpeed
                │
                ▼  Scene/SubScene được load
                           PLAYER RUNTIME
  FishSchoolSpawnSystem
    └─ Instantiate Entity prefab × 1200
       ├─ LocalTransform
       ├─ FishMotion
       └─ FishSchoolMember
                │
                ▼
  FishSwimSystem (IJobEntity + Burst)
    └─ cập nhật LocalTransform/FishMotion
                │
                ▼
  Entities Graphics → hình cá trên màn hình
```

**Baker** là logic chuyển dữ liệu authoring, tương tự một công đoạn chuẩn bị nội dung build. Unity chạy Baker khi baking SubScene, có thể **bake incremental nhiều lần trong Editor** khi dữ liệu hoặc dependency thay đổi. Trong một player build thông thường, Baker không phải một MonoBehaviour gameplay chạy mỗi frame. **SpawnSystem** mới là thành phần tạo 1.200 runtime fish entities.

| Thao tác | Chạy ở đâu? | Kết quả | Chú ý |
| --- | --- | --- | --- |
| Chỉnh `fishCount` trong Inspector | Editor/authoring | Thay dữ liệu nguồn | Có thể kích hoạt incremental bake |
| `Baker.Bake` | Baking World trong Editor/build pipeline | Gắn `FishSchoolSettings` vào entity của School | Không truy cập trực tiếp runtime EntityManager |
| `GetEntity(fishPrefab, ...)` | Trong Baker | Tham chiếu **Entity prefab** được bake | Không phải GameObject reference ở runtime |
| `ECB.Instantiate(prefabEntity)` | Trong hệ runtime | Tạo các fish entities | Chỉ làm khi muốn spawn |
| `IJobEntity.Execute` | Runtime Job System | Cập nhật component của từng cá | Không gọi UnityEngine GameObject API |

### 2.2. Tại sao không lưu GameObject trong IComponentData?

`FishSchoolAuthoring` là một **class MonoBehaviour** dùng để nhập `GameObject`, `Vector3`, `int` và `float` thân thiện với Inspector. `FishSchoolSettings` là một **struct unmanaged** với `Entity`, `float3`, `int`, `uint`, `float` để hệ thống ECS dùng hiệu quả trong chunks và Jobs.

Không làm thế này:

```csharp
// SAI: struct dữ liệu ECS hiệu năng cao không được chứa
// reference managed tới GameObject hoặc MonoBehaviour.
// public struct FishSchoolSettings : IComponentData
// {
//     public GameObject FishPrefab;
// }
```

Thay vào đó, Baker gọi `GetEntity(authoring.fishPrefab, TransformUsageFlags.Dynamic)` để đưa **Entity prefab reference** vào dữ liệu baked.

## 3. Thiết kế dữ liệu của đàn cá trước khi code

Một school (đàn cá) được mô tả bằng các trường sau:

| Trường Inspector | Giá trị ví dụ | Component runtime | Quy tắc |
| --- | --- | --- | --- |
| `fishPrefab` | `PFB_Fish_Blue` | `FishSchoolSettings.Prefab` kiểu `Entity` | Prefab asset hợp lệ, đã được bake |
| `fishCount` | 1.200 | `Count` kiểu `int` | 1..20.000 trong lab; giới hạn riêng theo thiết bị |
| `halfExtents` | (10, 3, 8) units | `HalfExtents` kiểu `float3` | Bán kích thước AABB, các trục dương |
| `minSpeed` | 1,0 unit/s | `MinSpeed` | Ít nhất 0,05 |
| `maxSpeed` | 2,5 unit/s | `MaxSpeed` | Không nhỏ hơn `MinSpeed` |
| `seed` | 202612 | `Seed` kiểu `uint` | Phải khác 0 cho `Unity.Mathematics.Random` |
| `fishScale` | 0,4 | `VisualScale` | Uniform scale dương, prefab root không có parent runtime |

**Vùng bơi** trong demo là một hộp axis-aligned quanh vị trí của School. GameObject chứa `FishSchoolAuthoring` cần là **root trong SubScene, không có parent xoay/scale**, để `LocalTransform.Position` của School được dùng làm **tọa độ world**. Khi muốn xoay cả đàn, phải chuyển vị trí/tốc độ và bounds đúng hệ tọa độ hoặc dùng transform matrix phù hợp; không giả định tọa độ local luôn bằng world.

**Nguồn sự thật:** các field authoring được chuyển thành `FishSchoolSettings` lúc bake. Sau khi scene được load, runtime system **chỉ đọc component đã bake**, không dùng `GetComponent<FishSchoolAuthoring>()`. Đối với số cá đã tạo, mỗi fish có `FishMotion` riêng; School không giữ mảng tham chiếu GameObject.

### 3.1. Lý do chia component

- `FishSchoolSettings` chứa **cấu hình chung** cho mỗi School: chỉ có một record cho cả đàn.
- `FishMotion` chứa **trạng thái riêng từng cá** (hướng, tốc độ, vùng bơi); job chạy trên mọi entity có component này.
- `FishSchoolMember` chứa **Entity School chủ quản**, dùng cho query/teardown có chủ đích.
- `FishSchoolSpawned` là **tag** đánh dấu school đã spawn, ngăn hệ tạo thêm cá mỗi frame.

Đây là ví dụ tách data theo nhu cầu xử lý, không phải quy tắc rằng càng nhiều component càng nhanh. Component layout ảnh hưởng archetype/chunks, nên thay đổi phải được profile.

## 4. Chuẩn bị project và scene

### 4.1. Packages và cấu trúc nội dung

Trong **Window → Package Manager**, kiểm tra các package tương thích với Unity Editor thực tế:

- **Entities** (ví dụ nhánh 1.4.x) và **Burst** để chạy ECS/jobs.
- **Mathematics** và **Collections** theo dependency của Entities/Burst.
- **Entities Graphics** để render mesh Entity trong URP/HDRP.
- **URP** nếu project dùng URP; material trên prefab cá phải tương thích với render pipeline.

Cấu trúc minh họa khi thực hành:

```text
Assets/
└── MiniRunnerOcean/
    ├── Scripts/
    │   ├── FishSchoolComponents.cs
    │   ├── FishSchoolAuthoring.cs
    │   ├── FishSchoolSpawnSystem.cs
    │   ├── FishSwimSystem.cs
    │   └── FishSchoolAudit.cs
    ├── Prefabs/
    │   └── PFB_Fish_Blue.prefab
    └── Scenes/
        ├── OceanMain.unity            (Camera, UI, Audio, SubScene reference)
        └── FishSchoolSubScene.unity   (School_A với authoring component)
```

**Không đặt các runtime systems vào thư mục `Editor`.** `Baker<T>` và `MonoBehaviour` authoring là workflow authoring nhưng code ví dụ vẫn nằm cùng file C# có reference tới Entities package; runtime `FishSchoolSettings`, spawn system và swim system phải được biên dịch vào player khi dùng ECS.

### 4.2. Tạo prefab cá

1. Tạo `PFB_Fish_Blue` từ GameObject có **MeshFilter/MeshRenderer** và material tương thích URP/Entities Graphics.
2. Trục nhìn của model trong demo là **+Z**. Đặt uniform root scale 1, áp kích cỡ qua `fishScale` trong authoring hoặc chỉnh mesh child khi authoring prefab.
3. **Không gắn `FishMotion` thủ công vào prefab**; `FishSchoolSpawnSystem` sẽ thêm component ấy vào instance sau `ECB.Instantiate`.
4. Lưu prefab trong Project. Prefab source là **asset**, không kéo một Fish GameObject đang tồn tại trong scene vào ô `fishPrefab`.
5. Tạo `OceanMain`, thêm camera và SubScene tham chiếu `FishSchoolSubScene` theo workflow Entities; đặt `School_A` **bên trong SubScene**, không chỉ bên cạnh SubScene ở main scene.

Nếu chỉ dùng các component ECS để đo CPU mà **không** cài Entities Graphics, entities có thể cập nhật đúng nhưng **không có mesh hiển thị**. Điều này phù hợp phép đo simulation-only, **không** phù hợp đo tổng CPU/GPU của đàn cá đang nhìn thấy.

## 5. Code 1 — Các component dữ liệu ECS

Tạo `FishSchoolComponents.cs`:

```csharp
using Unity.Entities;
using Unity.Mathematics;

namespace MiniRunner.OceanEcs
{
    // Một entity cho mỗi đàn cá được đặt trong SubScene.
    public struct FishSchoolSettings : IComponentData
    {
        public Entity Prefab;
        public int Count;
        public uint Seed;
        public float3 HalfExtents;
        public float MinSpeed;
        public float MaxSpeed;
        public float VisualScale;
    }

    // Chỉ dấu: một school đã được runtime spawn một lần.
    public struct FishSchoolSpawned : IComponentData
    {
    }

    // Trạng thái riêng của từng cá.
    public struct FishMotion : IComponentData
    {
        public float3 Direction;
        public float3 Center;
        public float3 HalfExtents;
        public float Speed;
    }

    // Cho biết cá được sinh từ school nào.
    public struct FishSchoolMember : IComponentData
    {
        public Entity School;
    }
}
```

**Không có managed reference:** `Entity` là handle tới entity **trong World hiện tại**. `float3` là giá trị unmanaged. Dữ liệu của `FishSchoolSettings` có thể được đọc bởi các hệ thống ECS, nhưng **không** lưu thẳng `Entity.Index`/`Entity.Version` vào save game rồi kỳ vọng nó còn giá trị sau restart.

**Chi phí bộ nhớ lý thuyết:** `FishMotion` chứa ba `float3` (3 × 12 byte) và một `float` (4 byte), tổng **40 byte/cá** ở mức field payload. Với 1.200 cá: **48.000 byte ≈ 46,88 KiB**, *chưa kể* `LocalTransform`, `FishSchoolMember`, Entity metadata, chunk capacity, alignment, render data hoặc GPU buffers. Không suy RAM thực chỉ từ phép tính này.

## 6. Code 2 — Authoring MonoBehaviour và Baker

Tạo `FishSchoolAuthoring.cs`:

```csharp
using Unity.Entities;
using Unity.Mathematics;
using UnityEngine;

namespace MiniRunner.OceanEcs
{
    [DisallowMultipleComponent]
    public sealed class FishSchoolAuthoring : MonoBehaviour
    {
        [Header("Fish prefab asset")]
        public GameObject fishPrefab;

        [Header("School layout")]
        [Min(1)] public int fishCount = 1200;
        public Vector3 halfExtents = new Vector3(10f, 3f, 8f);
        [Min(1)] public int seed = 202612;

        [Header("Movement")]
        [Min(0.05f)] public float minSpeed = 1f;
        [Min(0.05f)] public float maxSpeed = 2.5f;
        [Min(0.01f)] public float fishScale = 0.4f;

        private void OnValidate()
        {
            fishCount = Mathf.Clamp(fishCount, 1, 20000);
            seed = Mathf.Max(1, seed);
            minSpeed = Mathf.Max(0.05f, minSpeed);
            maxSpeed = Mathf.Max(minSpeed, maxSpeed);
            fishScale = Mathf.Max(0.01f, fishScale);
            halfExtents = new Vector3(
                Mathf.Max(0.1f, halfExtents.x),
                Mathf.Max(0.1f, halfExtents.y),
                Mathf.Max(0.1f, halfExtents.z));
        }

        public sealed class Baker : Baker<FishSchoolAuthoring>
        {
            public override void Bake(FishSchoolAuthoring authoring)
            {
                // Theo dõi prefab reference, kể cả khi asset tạm mất.
                DependsOn(authoring.fishPrefab);

                if (authoring.fishPrefab == null)
                {
                    Debug.LogError(
                        "School thiếu fishPrefab asset.", authoring);
                    return;
                }

                // Primary entity của GameObject School_A.
                Entity school = GetEntity(
                    TransformUsageFlags.Dynamic);

                // Baker đăng ký prefab dependency và lấy Entity prefab.
                Entity prefab = GetEntity(
                    authoring.fishPrefab,
                    TransformUsageFlags.Dynamic);

                Vector3 ext = authoring.halfExtents;
                float speedMin = math.max(0.05f,
                    authoring.minSpeed);
                float speedMax = math.max(speedMin,
                    authoring.maxSpeed);

                AddComponent(school, new FishSchoolSettings
                {
                    Prefab = prefab,
                    Count = math.clamp(authoring.fishCount, 1, 20000),
                    Seed = (uint)math.max(1, authoring.seed),
                    HalfExtents = new float3(
                        math.max(0.1f, ext.x),
                        math.max(0.1f, ext.y),
                        math.max(0.1f, ext.z)),
                    MinSpeed = speedMin,
                    MaxSpeed = speedMax,
                    VisualScale = math.max(0.01f, authoring.fishScale)
                });
            }
        }
    }
}
```

### 6.1. Phân tích từng dòng quan trọng

| Câu lệnh | Vai trò | Không làm điều gì? |
| --- | --- | --- |
| `Baker<FishSchoolAuthoring>` | Khai báo cách chuyển **một** loại authoring MonoBehaviour | Không phải MonoBehaviour runtime |
| `GetEntity(TransformUsageFlags.Dynamic)` | Lấy primary Entity của `School_A` và yêu cầu transform động | Không tự tạo 1.200 fish entities |
| `GetEntity(authoring.fishPrefab, Dynamic)` | Lấy Entity prefab được bake từ prefab asset được tham chiếu | Không trả về `GameObject` runtime |
| `AddComponent(school, new FishSchoolSettings {...})` | Gắn dữ liệu unmanaged vào **school entity** | Không sửa trực tiếp một entity khác không thuộc Baker |
| `math.clamp/math.max` | Chuẩn hóa giá trị runtime-safe, kể cả dữ liệu Inspector cũ | Không thay test số lượng/hiệu năng |
| `OnValidate` | Giúp authoring fields có giá trị hợp lệ trong Editor | Không phải bước validation duy nhất của dữ liệu build |

Trong cùng authoring object, Unity theo dõi những field Baker đọc để hỗ trợ **incremental baking**. Khi cần đọc **dữ liệu của asset hoặc component khác** (ví dụ kích thước mesh của prefab hoặc một ScriptableObject chỉnh bên ngoài), phải dùng **Baker dependency API** phù hợp như `DependsOn`/`GetComponent` để hệ thống biết lúc nào cần bake lại; tránh dùng `UnityEngine.GameObject.GetComponent` tùy tiện trong Baker rồi mong dependency luôn được theo dõi.

**Baker không cần `Destroy`/`Dispose` như một pool runtime**: dữ liệu entity của School thuộc baking/runtime world. Khi thay authoring, Unity có cơ chế re-bake phần liên quan. Đừng cất static `List<Entity>` hay `EntityManager` từ lần Bake trước làm cache trong Baker.

### 6.2. Quy tắc về thứ tự Baker

Unity **không bảo đảm thứ tự giữa các Baker**. Một Baker được phép thêm component vào primary entity **của chính authoring GameObject** hoặc additional entity do Baker đó tạo; **không** đọc/sửa những component đã được Baker khác thêm vào lúc đang Bake. Nếu cần một bước hậu xử lý dữ liệu sau toàn bộ Bakers, nghiên cứu **Baking System**; nó khác runtime `ISystem` và có quy tắc dependency riêng.

**Không nhân 1.200 GameObject rồi để Baker tự biến mỗi GameObject thành fish** nếu mục tiêu của bài là **một config school + runtime spawn có thể điều chỉnh**. Đây là hai mô hình hợp lệ khác nhau: (a) bake sẵn từng fish thành entity nếu level cố định, (b) bake config/prefab rồi spawn ở runtime. Ta chủ động chọn (b) để làm rõ trách nhiệm.

## 7. Tạo School_A và kiểm tra dữ liệu baked

1. Bên trong `FishSchoolSubScene`, tạo **empty GameObject School_A** làm root, đặt position chẳng hạn `(0, 2, 0)`, rotation identity và scale `(1,1,1)`.
2. Gắn `FishSchoolAuthoring`, kéo **prefab asset** `PFB_Fish_Blue` vào ô `fishPrefab`.
3. Đặt `fishCount=1200`, `halfExtents=(10,3,8)`, `minSpeed=1`, `maxSpeed=2.5`, `seed=202612`, `fishScale=0.4`.
4. Lưu SubScene; để Unity bake và kiểm tra **Entities Hierarchy/Entities Inspector** tương ứng trong Editor.
5. Kiểm tra school entity có `FishSchoolSettings` và `LocalTransform`, tham chiếu `Prefab` không null. Trong Entities Inspector, prefab Entity chỉ được thấy khi chọn đúng ECS World và filter thích hợp.
6. Thử chỉnh `fishCount` thành `400` trong Editor rồi đợi incremental bake: field `Count` của component phải phản ánh thay đổi trong baking/live-baking context. Sau đó trả về **1200**.

**Cần phân biệt hai thứ đang nhìn thấy:** GameObject `School_A` là **authoring** để designer chỉnh. Entity tương ứng là **baked output**. Trong player, MonoBehaviour authoring bên trong SubScene **không được giả định vẫn tồn tại như GameObject runtime**. Đừng viết một script runtime ở main scene gọi `GameObject.Find("School_A").GetComponent<FishSchoolAuthoring>()` để lấy Count; hãy query ECS.

**Prefab dependency:** Khi đổi `PFB_Fish_Blue` sang prefab asset khác, Baker phải sinh `FishSchoolSettings.Prefab` tham chiếu tới Entity prefab mới. Không hardcode `Entity.Index` vào authoring hoặc tạo Entity trực tiếp trong Baker bằng runtime `EntityManager.CreateEntity`.

## 8. Code 3 — Spawn cá ở runtime bằng EntityCommandBuffer

Baking mới tạo **school config**, chưa tạo cá. Ta cần một hệ runtime đọc `FishSchoolSettings`, sinh mỗi cá **một lần**, và đánh dấu `FishSchoolSpawned`. Structural changes (instantiate/add component) được **ghi vào ECB**, rồi playback sau khi query kết thúc.

Tạo `FishSchoolSpawnSystem.cs`:

```csharp
using Unity.Collections;
using Unity.Entities;
using Unity.Mathematics;
using Unity.Profiling;
using Unity.Transforms;

namespace MiniRunner.OceanEcs
{
    [UpdateInGroup(typeof(InitializationSystemGroup))]
    public partial struct FishSchoolSpawnSystem : ISystem
    {
        private static readonly ProfilerMarker SpawnMarker =
            new ProfilerMarker("MiniRunner.Fish.SpawnSchool");

        public void OnCreate(ref SystemState state)
        {
            state.RequireForUpdate<FishSchoolSettings>();
        }

        public void OnUpdate(ref SystemState state)
        {
            // One-shot structural changes: main-thread ECB.
            var ecb = new EntityCommandBuffer(Allocator.Temp);

            using (SpawnMarker.Auto())
            {
                foreach (var (config, schoolTransform, school)
                    in SystemAPI.Query<
                        RefRO<FishSchoolSettings>,
                        RefRO<LocalTransform>>()
                        .WithNone<FishSchoolSpawned>()
                        .WithEntityAccess())
                {
                    FishSchoolSettings s = config.ValueRO;
                    float3 center = schoolTransform.ValueRO.Position;
                    var rng = new Unity.Mathematics.Random(
                        math.max(1u, s.Seed));

                    for (int i = 0; i < s.Count; i++)
                    {
                        float3 offset = rng.NextFloat3(
                            -s.HalfExtents, s.HalfExtents);
                        float3 direction = math.normalizesafe(
                            rng.NextFloat3(
                                new float3(-1f),
                                new float3(1f)),
                            new float3(0f, 0f, 1f));
                        float speed = rng.NextFloat(
                            s.MinSpeed, s.MaxSpeed);

                        // Entity prefab đã được tham chiếu bởi Baker.
                        Entity fish = ecb.Instantiate(s.Prefab);

                        ecb.SetComponent(fish,
                            LocalTransform.FromPositionRotationScale(
                                center + offset,
                                quaternion.LookRotationSafe(direction,
                                    new float3(0f, 1f, 0f)),
                                s.VisualScale));

                        // Prefab source KHÔNG có FishMotion/Member.
                        ecb.AddComponent(fish, new FishMotion
                        {
                            Direction = direction,
                            Speed = speed,
                            Center = center,
                            HalfExtents = s.HalfExtents
                        });

                        ecb.AddComponent(fish, new FishSchoolMember
                        {
                            School = school
                        });
                    }

                    // Đánh dấu để hệ thống không spawn lại mỗi frame.
                    ecb.AddComponent<FishSchoolSpawned>(school);
                }
            }

            ecb.Playback(state.EntityManager);
            ecb.Dispose();
        }
    }
}
```

### 8.1. Tại sao dùng ECB?

Khi đang `foreach` một `SystemAPI.Query`, không nên gọi `state.EntityManager.Instantiate` hoặc `AddComponent` để làm thay đổi archetype/query ngay giữa vòng lặp. ECB **ghi lại** các lệnh tạo entity/đổi component và phát lại sau khi vòng lặp kết thúc, giúp giữ cấu trúc truy vấn ổn định. Trong ví dụ:

- `ecb.Instantiate(s.Prefab)` tạo một **deferred entity**; ECB hiểu `SetComponent`/`AddComponent` kế tiếp áp cho instance đó khi playback.
- `FishSchoolSpawned` đánh dấu đúng **school entity**, không thêm vào từng cá. Lần cập nhật tiếp theo query `WithNone<FishSchoolSpawned>()` bỏ qua School này.
- `Allocator.Temp` phù hợp cho ECB ngắn, được tạo/dùng/dispose trong **cùng lần OnUpdate**, không dùng dài qua nhiều frame.
- `ProfilerMarker` ghi vùng tạo các lệnh ECB; **chi phí `Playback` nằm bên ngoài marker này**. Khi profiling, phải đo **cả phần playback và instantiate thật**, không chỉ con số marker ghi lệnh.

**Giới hạn trong demo:** Spawn tất cả 1.200 cá trong một lần playback trên main thread có thể gây spike. Nếu game cần sinh 50.000 cá mà vẫn giữ frame time ổn định, dùng batch qua nhiều frame hoặc pattern ECB/job phù hợp và profile chunk/component/graphics. Không tự kết luận ECB làm structural changes “không tốn CPU”.

### 8.2. Những trường hợp cần xử lý thêm

1. **Null prefab:** Baker chỉ thêm `FishSchoolSettings` khi prefab đã gán; với prefab reference bị lỗi sau bake, test phải phát hiện trước khi spawn. Với build production cần validation build pipeline và fallback theo policy.
2. **Prefab có sẵn `FishMotion` hoặc `FishSchoolMember`:** lệnh `AddComponent` trong ví dụ giả định chúng **chưa tồn tại**. Nếu bạn chuyển sang prefab đã bake motion, dùng `SetComponent` hoặc thay thiết kế, tránh Add hai lần.
3. **Các school cùng seed:** bố cục ngẫu nhiên có thể trùng **tương đối**, đặc biệt nếu hai School cùng tâm. Đổi seed hoặc tâm nếu muốn đàn khác nhau.
4. **Tăng Count lúc Play Mode:** `FishSchoolSpawned` đã tồn tại; hệ không tự thêm phần chênh lệch. Phải xây **reconcile/rebuild policy** rõ ràng thay vì mong incremental baking tự chạy lại spawn như một transaction.
5. **Unload SubScene:** cá được spawn **runtime** có thể không tự biến mất chỉ vì entity School baked bị unload. Hệ thực tế phải quản lý owner/teardown theo `FishSchoolMember.School`, destroy fish khi school/level kết thúc, hoặc gắn lifetime vào scene theo cơ chế thích hợp. Không mặc định Entity prefab instances tự gắn vào scene section của School.

**Không coi `Entity` là save ID.** Nếu cần lưu vị trí từng cá xuyên phiên chơi, phải thiết kế gameplay ID ổn định, seed và các state cần tái tạo; không serialize trực tiếp số `Entity.Index/Version`.

## 9. Code 4 — Cho cá bơi bằng IJobEntity và Burst

Tạo `FishSwimSystem.cs`. Hệ sử dụng `IJobEntity` xử lý đồng thời các entity có `LocalTransform` và `FishMotion`. Mỗi cá di chuyển theo hướng đã sinh; khi chạm ranh giới axis-aligned, cá đảo hướng thành phần trục tương ứng và quay đầu. Đây là logic **đơn giản có thể profile được**, chưa có tránh chướng ngại vật hay tương tác đàn thật.

```csharp
using Unity.Burst;
using Unity.Entities;
using Unity.Mathematics;
using Unity.Transforms;

namespace MiniRunner.OceanEcs
{
    [BurstCompile]
    public partial struct FishSwimJob : IJobEntity
    {
        public float DeltaTime;

        public void Execute(
            ref LocalTransform transform,
            ref FishMotion motion)
        {
            float3 low = motion.Center - motion.HalfExtents;
            float3 high = motion.Center + motion.HalfExtents;

            float3 next = transform.Position +
                motion.Direction * motion.Speed * DeltaTime;

            if (next.x < low.x || next.x > high.x)
                motion.Direction.x = -motion.Direction.x;
            if (next.y < low.y || next.y > high.y)
                motion.Direction.y = -motion.Direction.y;
            if (next.z < low.z || next.z > high.z)
                motion.Direction.z = -motion.Direction.z;

            transform.Position = math.clamp(next, low, high);
            transform.Rotation = quaternion.LookRotationSafe(
                motion.Direction, new float3(0f, 1f, 0f));
        }
    }

    [BurstCompile]
    public partial struct FishSwimSystem : ISystem
    {
        [BurstCompile]
        public void OnUpdate(ref SystemState state)
        {
            var job = new FishSwimJob
            {
                DeltaTime = SystemAPI.Time.DeltaTime
            };

            // Không Complete ngay; giữ dependency cho ECS.
            state.Dependency = job.ScheduleParallel(
                state.Dependency);
        }
    }
}
```

### 9.1. Trách nhiệm trong runtime

| Hệ | Làm gì? | Không làm gì? |
| --- | --- | --- |
| `FishSchoolAuthoring/Baker` | Chuẩn hóa và chuyển thông số vào baked entities | Không tính đường bơi mỗi frame |
| `FishSchoolSpawnSystem` | Đọc config, tạo fish entities **một lần** | Không làm boids/AI hằng frame |
| `FishSwimJob` | Đọc/ghi `LocalTransform` và `FishMotion` theo từng entity | Không đụng `Transform` GameObject/`MeshRenderer` |
| `Entities Graphics` | Render fish entity nếu prefab được bake đúng | Không tự tạo School config hay di chuyển cá |

`ScheduleParallel(state.Dependency)` giúp các job của ECS tuân theo dependency với hệ trước/sau. **Không gọi `Complete` ngay sau ScheduleParallel** nếu không cần đọc kết quả ngay trên main thread, vì như vậy có thể biến code song song thành điểm chờ. Phải đo thực tế: với số lượng cá ít, chi phí scheduling đôi khi lớn hơn phép tính.

**Lưu ý đơn giản hóa:** Khi một frame quá dài, một cá có thể vượt biên rồi bị clamp và quay hướng ở frame sau; nếu cần chuyển động mượt, vật lý chính xác hoặc mô phỏng boids, bổ sung thuật toán phản xạ/steering và bước cập nhật phù hợp. Đừng dùng code này làm nguồn sự thật collision với môi trường nếu chưa thiết kế physics.

## 10. Kiểm chứng prefab, SubScene và đồ họa

### 10.1. Một entity đã bake không đồng nghĩa được vẽ

Để cá xuất hiện:

- Prefab asset có MeshFilter/MeshRenderer và material được pipeline hỗ trợ.
- Có **Entities Graphics** nếu cần chuyển render component từ GameObject authoring sang ECS.
- Prefab được tham chiếu từ Baker qua `GetEntity(prefab, Dynamic)`.
- SubScene đã được load và entity World đang cập nhật.
- Camera có culling mask/layers/render setup phù hợp.
- `LocalTransform` của fish nằm trong camera frustum, scale khác 0 và material/shader không lỗi.

**Test hai tầng:** trước hết kiểm tra **count cá trong Entities Hierarchy**; sau đó xác nhận **hình cá hiện trên màn hình**. Nếu count = 1.200 nhưng không thấy mesh, có thể lỗi Entities Graphics/prefab/material/camera, không nhất thiết lỗi Baker.

### 10.2. Authoring không cần 1.200 GameObject riêng

Trong Hierarchy của SubScene trước khi runtime, thường chỉ có **School_A** và các đối tượng bố trí level khác. Fish prefab nằm trong Project. Khi Play và ECS runtime đã spawn, **Entities Hierarchy** có thể có 1.200 fish entities dù **GameObject Hierarchy** không hiển thị 1.200 Fish GameObjects. Đây là kết quả mong đợi khi dùng mô hình entity prefab.

Nếu bạn cần tiếng bơi, nhiệm vụ tìm cá đặc biệt hoặc tương tác với GameObject Player, cân nhắc:

- Dùng một **audio emitter cấp đàn**, không nhất thiết một AudioSource cho mỗi Fish entity.
- Xuất event/summary từ ECS sang GameObject HUD/Audio/VFX, chỉ bridge dữ liệu cần.
- Với cá tương tác riêng, dùng gameplay stable ID và proxy/tương tác được kiểm soát.
- Không tạo một MonoBehaviour “mirror” cho **mọi** Entity chỉ để hiển thị; điều đó có thể triệt tiêu lợi ích của ECS.

## 11. Baking dependencies, incremental baking và quản lý phiên bản nội dung

### 11.1. Thay field nào sẽ thay dữ liệu gì?

| Thay trong Editor | Kỳ vọng ở baked output | Cần kiểm tra |
| --- | --- | --- |
| `fishCount: 1200 → 800` | `FishSchoolSettings.Count=800` | Baked component đổi; runtime rebuild theo policy |
| `seed: 202612 → 99` | `Seed=99` | Vị trí spawn mới thay đổi khi tạo lại trường thử |
| `minSpeed: 1 → 1.5` | `MinSpeed=1.5` | Tốc độ spawn tiếp theo nằm trong khoảng mới |
| `halfExtents: (10,3,8) → (5,2,5)` | `HalfExtents` tương ứng | Bố cục/điểm biên chính xác |
| `fishPrefab` đổi asset | `Prefab` trỏ Entity prefab mới | Material/mesh và dependency được bake |
| Thay mesh/material bên trong prefab | Prefab/baked renderer data được cập nhật theo dependency | Entities Graphics và build content hợp lệ |

**Không phụ thuộc thứ tự Bakers.** `Baker` của School chỉ thêm `FishSchoolSettings` lên primary entity của chính nó. Các component render do package khác bake phải được xử lý theo workflow baking; code School không gọi `EntityManager.GetComponentData` lên prefab entity giữa quá trình Bake để đọc kết quả của Baker khác.

### 11.2. Thay đổi thông số lúc Play Mode không đồng nghĩa “spawn lại an toàn”

Live baking có thể tạo hoặc cập nhật baked entities khi bạn sửa authoring trong Editor. Nhưng runtime entities đã spawn trước đó là **đối tượng sống** riêng, có `FishSchoolMember`. Tag `FishSchoolSpawned` có thể cần logic reconcile khi School config thay đổi; nếu School entity bị thay thế/reloaded, cá cũ có thể trở thành **orphan**.

Một hệ production phải chọn chính sách:

1. **Restart scenario:** dừng Play hoặc reload SubScene/world, hủy fish runtime, bake cấu hình mới rồi spawn lại. Đây là cách đơn giản cho lab.
2. **Reconcile:** so Count cũ/mới, tạo thêm/hủy bớt cá và cập nhật bounds/speed của cá đang sống; cần identity/owner registry rõ.
3. **Versioned generation:** gắn generation ID cho School và Fish; khi config đổi, hủy toàn bộ generation cũ rồi tạo mới một lần, không tạo trùng.

Trong bài thực hành, dùng **restart scenario**. Không mở rộng hệ spawn giả định `WithNone<FishSchoolSpawned>` là giải pháp đầy đủ cho live re-bake.

## 12. Đo hiệu năng đúng: baking, spawn, simulation và rendering

### 12.1. Bốn chi phí khác nhau

| Giai đoạn | Xảy ra ở đâu? | Chỉ số/quan sát |
| --- | --- | --- |
| **Baking** | Editor/build pipeline | Thời gian full/incremental bake, dependencies, chi phí authoring |
| **Spawn/ECB playback** | Runtime khi school xuất hiện | Main-thread spike, structural changes, số entity, allocations |
| **Move jobs** | Runtime mỗi frame | Job scheduling, Burst compile, wait/sync, CPU timeline |
| **Render fish entities** | Runtime GPU/CPU rendering | Culling, draw calls, GPU frame time, triangles, overdraw |

**Không lấy “Baker chạy nhanh” để kết luận FPS tốt.** Baking không nằm trong vòng gameplay thông thường của player. Tương tự, 1.200 cá đã spawn xong không còn chịu chi phí Instantiate mỗi frame; phép đo `FishSwimJob` khác với phép đo spike lần đầu tạo cá.

### 12.2. Baseline và profile đo

Tạo ba kịch bản với **cùng prefab, camera, vùng bơi, mức LOD và thông số shader**:

| Profile | Workload | Dùng để trả lời |
| --- | --- | --- |
| **A: GO demo** | 1.200 GameObject có MonoBehaviour movement tương đương | Chi phí MonoBehaviour/Transform/Renderer trong kịch bản tương đương |
| **B: ECS simulation-only** | 1.200 FishMotion + LocalTransform, tắt rendering **ở cả hai phương án compute-only** | Job/Burst và ECS chunk iteration có lợi ích ra sao? |
| **C: ECS + Entities Graphics** | 1.200 fish có mesh/material thực | CPU và GPU tổng cộng có đáp ứng gameplay không? |

**Không so FPS của A có mesh với B không render rồi kết luận ECS tốt hơn**: workload không tương đương. Nếu muốn so end-to-end, phải giữ hình ảnh/culling/render pipeline càng tương đồng càng tốt. Đo **Development Build** với Profiler để phân tích, xác nhận FPS/frame pacing bằng **Release player trên thiết bị mục tiêu**.

### 12.3. Đo structural changes đầy đủ

Code `FishSchoolSpawnSystem` đặt marker quanh vòng **record ECB** và vòng tạo dữ liệu, **không bao gồm `ecb.Playback`**. Muốn thấy tổng chi phí:

- Mở **Window → Analysis → Profiler**, chọn **Player** trên thiết bị, kiểm tra **CPU Timeline/Entities modules** theo phiên bản package.
- Xem `MiniRunner.Fish.SpawnSchool` để biết phần chuẩn bị; xem **ECB playback/structural change markers** trong Timeline để tính phần instantiate thật.
- Ghi mốc “SubScene loaded / all fish spawned / frame stable” để không đo nhầm chi phí load asset, mesh upload hoặc shader warm-up thành chi phí riêng của Baker.
- Sau warm-up, đo **30 giây** move/render ổn định, ghi frame P50/P95/P99 và GPU time nếu hỗ trợ.
- Lặp ít nhất ba lượt cùng seed; nếu GPU timing không khả dụng thì ghi **Unavailable**, không điền 0 ms.

### 12.4. Số liệu giả định để luyện đọc

| Kịch bản 1.200 cá | CPU simulation P95 | CPU spawn peak | GPU frame P95 | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| A — GO full visual | 4,8 ms | 22 ms | 12,1 ms | Mỗi con có GO/MonoBehaviour |
| B — ECS simulation-only | 0,9 ms | 7 ms | Không so GPU | Tắt rendering; chỉ là phép đo compute |
| C — ECS + Graphics | 0,9 ms | 11 ms | 11,8 ms | Có mesh/material tương đương |

Tất cả **chỉ là số minh họa**, không phải benchmark Unity thực. **CPU simulation** giảm từ 4,8 xuống 0,9 ms là khoảng **81,25%** phần *simulation*, **không** có nghĩa FPS tăng 81,25%: gameplay có nhiều hệ khác, và GPU có thể trở thành bottleneck. Spike spawn 11 ms cũng là một khoản riêng ngoài steady-state simulation.

**Chú ý memory:** `FishMotion` 40 byte/cá chỉ là payload. Actual world chunks còn metadata, `LocalTransform`, `FishSchoolMember` và renderer components; các actor GO cũng chứa native/managed object. Dùng **Memory Profiler/Entities tooling** trên target player trước khi kết luận tiết kiệm bao nhiêu RAM.

## 13. Thực hành MiniRunner Ocean

**Đề bài:** Xây một bể cá trong Unity 6 URP gồm hai đàn:

| Thông số | School_A | School_B |
| --- | ---: | ---: |
| Fish prefab | `PFB_Fish_Blue` | `PFB_Fish_Yellow` |
| Count | 1.200 | 300 |
| HalfExtents | (10, 3, 8) | (5, 2, 4) |
| MinSpeed / MaxSpeed | 1 / 2,5 unit/s | 0,5 / 1,5 unit/s |
| Seed | 202612 | 99 |
| FishScale | 0,4 | 0,6 |
| School position | (0, 2, 0) | (25, 3, 0) |

Đặt **hai school là root** riêng trong cùng SubScene, rotation identity, scale 1. Không sửa các field ngoài bảng khi chạy một lượt đo. Camera/GameObject HUD ở main scene; visual prefab dùng material và LOD phù hợp.

### 13.1. Quy trình 10 bước

1. Cài Entities, Mathematics, Burst và Entities Graphics tương thích; kiểm tra Unity Console trước khi bắt đầu.
2. Tạo hai prefab mesh cá có material hỗ trợ Entities Graphics; trục cá là +Z.
3. Tạo `FishSchoolComponents.cs` và `FishSchoolAuthoring.cs`, gắn authoring vào `School_A/B` bên trong `FishSchoolSubScene`.
4. Nhập đúng dữ kiện bảng, lưu SubScene và kiểm tra mỗi school bake thành **một entity config**, không phải 1.500 authoring GameObject.
5. Thêm `FishSchoolSpawnSystem`, Play và kiểm tra tổng **1.500 fish runtime entities**: 1.200 thuộc A, 300 thuộc B.
6. Thêm `FishSwimSystem`, kiểm tra hướng quay ở biên và vị trí luôn nằm trong bounds của từng School sau một thời gian chạy.
7. Mở Entities Hierarchy/Inspector để xem FishMotion, SchoolMember và LocalTransform; kiểm tra Entity prefab được liên kết.
8. Chạy profile **spawn** rồi **steady-state** tách riêng, trên Development Player và Release Player phù hợp. Ghi build ID, GPU/CPU/frame time.
9. Đổi Count của School_B từ **300 thành 400** trong Editor, **restart/reload scenario** theo chính sách bài này và xác minh tổng **1.600 fish**, không có 1.500 cũ còn tồn tại.
10. Quay lại số liệu ban đầu, thử **bỏ prefab**, **seed=0**, **sửa prefab source**, unload/reload SubScene để kiểm tra validation và ownership; không coi nội dung cũ tự cleanup nếu chưa cài chính sách.

### 13.2. Ma trận 16 ca kiểm thử

| Ca | Thử nghiệm | Kết quả cần thấy |
| --- | --- | --- |
| A | FishSchoolAuthoring trong SubScene, count 1.200 | School entity có `FishSchoolSettings.Count=1200` |
| B | School thiếu `fishPrefab` | Baker báo lỗi/cảnh báo, không spawn School thiếu config |
| C | `fishPrefab` là prefab asset có mesh | `Prefab` Entity reference hợp lệ, mesh được bake khi Graphics hỗ trợ |
| D | Sửa seed trong Inspector | `Seed` baked đổi; restart scenario sinh layout khác |
| E | `minSpeed` lớn hơn `maxSpeed` | Authoring/Baker đảm bảo MaxSpeed ≥ MinSpeed |
| F | `fishCount=0` hoặc `seed=0` qua dữ liệu cũ | Clamp thành ít nhất 1, seed không bằng 0 |
| G | Play có School_A count 1.200 | Spawn đúng 1.200 cá, mỗi fish có FishMotion/SchoolMember |
| H | Không đổi scene, chạy thêm 100 frame | Tag `FishSchoolSpawned` ngăn spawn lặp |
| I | Spawn school B cùng prefab khác seed | Không trộn thông số giữa hai school |
| J | Tắt Entities Graphics | Simulation còn chạy nhưng không có visual; không coi là render test |
| K | Cá ở biên vùng bơi | Chuyển hướng/clamp trong bounds; không có Rigidbody collision |
| L | Đổi Count khi đang Play với live baking | Không mặc định tự reconcile; cần restart/generation policy |
| M | Unload SubScene sau khi spawn | Kiểm tra fish runtime không thành orphan; bổ sung teardown |
| N | So A GO với B ECS compute-only | Phải giữ workload tương đương nếu muốn so hiệu năng |
| O | Spawn peak vs steady-state CPU | Không cộng/trộn vào một P95 thiếu định nghĩa |
| P | Build Release trên thiết bị đích | Kiểm tra mesh, CPU/GPU time, RAM và không phát sinh safety error |

### 13.3. Bài tập tính toán

1. Với School_A **1.200 cá** và School_B **300 cá**, tổng fish runtime là bao nhiêu? Có bao nhiêu authoring School GameObjects và School config entities?
2. `FishMotion` có 3 `float3` (mỗi cái 12 byte) và 1 `float` (4 byte). Tính payload byte của **1.200 cá** và **1.500 cá**, đổi sang KiB. Con số có bao gồm `LocalTransform` và renderer không?
3. `halfExtents=(10,3,8)`, center của A ở `(0,2,0)`. Cho biết các khoảng `x/y/z` hợp lệ của cá trong A.
4. Từ một seed cố định, khi mọi thứ giữ nguyên, bố cục spawn có lặp lại không? Có bảo đảm hình ảnh GPU và physics giống hệt trên mọi thiết bị không?
5. `Count=1200`, mỗi frame spawn **150 cá** trong một phiên bản batching mở rộng. Cần bao nhiêu batch/frame để hoàn tất, giả sử mỗi batch được xử lý một frame?
6. Trong ví dụ đo giả định `GO CPU simulation P95=4,8 ms` và `ECS CPU simulation P95=0,9 ms`. Giảm bao nhiêu ms, bao nhiêu phần trăm? Vì sao không được nói FPS tăng theo đúng tỷ lệ đó?
7. Nếu tăng School_B từ 300 lên 400 và **restart scenario đúng cách**, tổng cá mới là bao nhiêu? Tại sao chỉ chỉnh baked `Count` có thể không làm các fish runtime đã spawn cập nhật?
8. Một dự án có player GameObject, một school ECS và một quest “chụp ảnh cá vàng”. Nên bridge toàn bộ 1.500 Transform về GameObject mỗi frame hay chỉ gửi event/ID của cá vàng được tương tác? Nêu trade-off.

### 13.4. Tự đối chiếu

- **1:** Tổng **1.500 fish**; có **hai School authoring GameObjects** và **hai school config entities** theo cấu trúc lab. Cá runtime được spawn thêm, không cần 1.500 GameObject trong Hierarchy.
- **2:** `40×1200=48.000 byte≈46,88 KiB`; `40×1500=60.000 byte≈58,59 KiB`. Đây chỉ là payload `FishMotion`, **chưa** tính transform, owner reference, chunk metadata và đồ họa.
- **3:** Từ center và extents: `x ∈ [-10,10]`, `y ∈ [-1,5]`, `z ∈ [-8,8]` (world units), vì School là root không xoay/scale.
- **4:** Bố cục `Unity.Mathematics.Random` có tính tái lập khi seed, thuật toán và thứ tự gọi giống nhau; **không** bảo đảm Physics, GPU hay async operations hoàn toàn deterministic giữa máy/phiên bản.
- **5:** `1200/150=8` batch. Với mỗi batch một frame, tạo đủ trong 8 lần xử lý; tổng số frame thực còn phụ thuộc thời điểm lịch chạy/ECB playback.
- **6:** Giảm `4,8−0,9=3,9 ms`, tỷ lệ `3,9/4,8×100=81,25%` **trên workload simulation giả định**; rendering, physics, UI, waiting và frame pacing vẫn chi phối tổng FPS.
- **7:** `1200+400=1600` cá. Tag `FishSchoolSpawned` khiến spawn một lần; runtime fish đang sống không tự thay đổi chỉ vì baked config đổi. Cần restart/reconcile/generation policy.
- **8:** Chỉ bridge **event/ID/hit/snapshot cần thiết** cho gameplay GameObject; copy 1.500 Transform mỗi frame thường thêm chi phí và hai nguồn sự thật. Với cá tương tác, giữ stable gameplay ID ngoài `Entity` runtime.

## 14. Lỗi thường gặp khi Baker tạo dữ liệu đàn cá

| Dấu hiệu | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Không thấy `FishSchoolSettings` trong Entities Inspector | School_A nằm ngoài SubScene, baking chưa chạy, compile error | Đặt School vào SubScene, kiểm tra Entities World/baking status |
| Entity count = 0 nhưng GameObject authoring vẫn có | Nhìn nhầm GO Hierarchy hoặc runtime SubScene chưa load | Kiểm tra Entities Hierarchy và streaming/World |
| School không spawn | Thiếu prefab, config chưa bake, system không cập nhật | Kiểm tra Baker log, query và `Prefab` Entity |
| Cá có entity nhưng không nhìn thấy | Thiếu Entities Graphics/material/shader, camera culling | Kiểm tra baked render components và GPU |
| Spawn liên tục mỗi frame | Không gắn `FishSchoolSpawned` hoặc tag bị xóa | ECB AddComponent tag và query `WithNone` |
| Cá xuất hiện quá bé/khổng lồ | Root prefab scale/VisualScale/LocalTransform sai | Đặt root prefab scale 1, kiểm tra size và mesh child |
| Cá spawn sai vị trí khi school có parent xoay | Dùng `LocalTransform.Position` như world space | Giữ School root theo lab hoặc áp transform world đúng |
| Cá vượt biên/jitter ở biên | Time step dài, logic đảo hướng đơn giản | FixedStep/delta/steering/bounce đúng yêu cầu |
| Thay Inspector Count mà fish không đổi | Bake config nhưng runtime đã spawn và giữ tag | Restart hoặc reconcile với generation/version |
| Thay prefab asset mà Baker không phản ứng | Dependency chưa được khai báo đúng hoặc content cũ | Dùng `GetEntity`/`DependsOn` phù hợp, kiểm tra live bake |
| Báo duplicate component trên fish prefab | Prefab đã có `FishMotion/Member`, code lại `AddComponent` | Tách config prefab hoặc dùng SetComponent theo contract |
| Có cá orphan sau unload SubScene | Runtime instances không tự bị dọn theo School owner | Thiết kế teardown bằng `FishSchoolMember` và scene lifetime |
| Burst báo dùng managed type | Cho `GameObject/MonoBehaviour/string` vào job/component | Chỉ truyền unmanaged ECS data |
| Structural change lỗi trong `SystemAPI.Query` | Instantiate/Add trực tiếp giữa foreach | Ghi ECB và playback sau query |
| Job chạy nhưng main thread vẫn chậm | Spawn/ECB/GPU/camera sync bị nghẽn | Profile các pha và CPU/GPU riêng |
| Save load sai cá | Lưu `Entity.Index/Version` qua World reload | Thiết kế persistent gameplay ID/seed + state phù hợp |

## 15. Tổng kết và nguồn Unity chính thức

**Baker là ranh giới giữa công cụ thiết kế nội dung bằng GameObject và mô phỏng dữ liệu bằng ECS.** Với đàn cá:

1. **Một School authoring** chứa thông số Inspector và prefab asset.
2. **Baker** tạo `FishSchoolSettings`, tham chiếu **Entity prefab**, đăng ký dependency trong quá trình baking.
3. **Runtime spawn system** đọc config baked, dùng **EntityCommandBuffer** để tạo cá và tag `FishSchoolSpawned` chống spawn lặp.
4. **IJobEntity/Burst** di chuyển cá qua `LocalTransform` và `FishMotion`; không đụng GameObject từ worker job.
5. **Entities Graphics** mới đảm bảo rendering entity mesh khi prefab/pipeline được thiết lập đúng.
6. **Profiler và test** phải đo baking, spawn, movement và rendering **tách biệt**; kiểm tra incremental bake, scene lifecycle và chi phí trên thiết bị đích.

### Tài liệu Unity chính thức

- [Entities 1.4 — Baking overview](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/baking-overview.html)
- [Entities 1.4 — Baker overview](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/baking-baker-overview.html)
- [Entities 1.4 — Baking phases](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/baking-phases.html)
- [Entities 1.4 — Prefabs in baking](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/baking-prefabs.html)
- [Entities 1.4 — Baker.DependsOn API](https://docs.unity.cn/Packages/com.unity.entities@1.4/api/Unity.Entities.IBaker.DependsOn.html)
- [Entities 1.4 — Job scheduling](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/systems-scheduling-jobs.html)
- [Entities 1.4 — IJobEntity](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/iterating-data-ijobentity.html)
- [Entities 1.4 — EntityCommandBuffer](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/systems-entity-command-buffers.html)
- [Entities 1.4 — Subscenes overview](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/conversion-subscenes.html)
- [Entities Graphics 1.4 — Overview](https://docs.unity.cn/Packages/com.unity.entities.graphics@1.4/manual/overview.html)
- [Unity 6 — Profiling on target devices](https://docs.unity3d.com/6000.0/Documentation/Manual/profiling-target-device.html)
