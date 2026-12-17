# Phối hợp GameObject với hệ thống dữ liệu theo nhu cầu dự án trong Unity

## 1. Vấn đề kiến trúc: không phải mọi thứ đều cần trở thành Entity

Trong game hành động **MiniRunner Arena**, nhân vật chính có Animator, camera follow, âm thanh, UI, nhiệm vụ và hệ tương tác. Cùng lúc, đấu trường có 500 viên đạn đơn giản và vài nghìn phần tử chuyển động lặp lại. Nếu mỗi viên đạn sở hữu một `MonoBehaviour.Update()` chỉ để cộng vị trí, main thread có thể tốn nhiều thời gian điều phối object và đọc/ghi dữ liệu phân tán. Nhưng nếu chuyển **toàn bộ** player, camera, cửa hàng, inventory và hộp thoại sang ECS, nhóm có thể phải viết rất nhiều cầu nối với API GameObject trong khi lợi ích hiệu năng không tương xứng.

Bài thuộc chương **Jobs và dữ liệu** của module **GAME_UNITY**, về phát triển và phát hành game bằng Unity với scene, GameObject, prefab, C#/MonoBehaviour, vật lý, đồ họa, âm thanh, asset và đo hiệu năng trên thiết bị đích. Chủ đề là **phối hợp có chủ đích** giữa workflow truyền thống và hệ xử lý dữ liệu, không phải thay thế GameObject bằng một công nghệ mới trong mọi trường hợp.

Sau bài học, bạn sẽ:

- Phân biệt **GameObject/MonoBehaviour**, **C# Job System + Burst + Native Collections** và **Entities/ECS**.
- Chọn hướng triển khai theo **khối lượng dữ liệu, mật độ cập nhật, yêu cầu API, năng lực team và kết quả profiler**.
- Thiết kế **ranh giới dữ liệu một chiều**, nguồn sự thật (source of truth) và thời điểm đồng bộ giữa hệ GameObject và data-oriented.
- Viết một ví dụ **GameObject + `IJobParallelFor`** với `NativeArray`, `JobHandle` và vòng đời cấp phát/giải phóng đúng.
- Hiểu **Baker/SubScene/`IComponentData`/`IJobEntity`** khi quyết định chuyển một nhóm đối tượng sang Entities.
- Đo cả **CPU job, chi phí copy/bridge, Transform upload, sync point và rendering**, không chỉ thời gian chạy hàm toán.
- Tránh đọc/ghi GameObject từ worker thread, race condition, làm mất prefab/asset reference hoặc nhân bản trạng thái giữa hai hệ.

**Phiên bản:** Ví dụ chính dùng **Unity 6** và C# Job System; phần Entities giả định đã cài các package `Entities`, `Entities Graphics` (khi cần vẽ ECS mesh), `Burst`, `Collections` và `Mathematics` với phiên bản tương thích trong project. API Entities thay đổi theo package: ví dụ minh họa workflow **Entities 1.4.x**, không dùng cú pháp `ConversionSystem`/`Translation` đã lỗi thời. Không cần Entities chỉ để chạy ví dụ Jobs đầu tiên.

## 2. Ba tầng công nghệ không được coi là một

| Lựa chọn | Dữ liệu sống ở đâu? | Code chạy ở đâu? | Khi phù hợp? |
| --- | --- | --- | --- |
| **GameObject + MonoBehaviour** | `Transform`, `Rigidbody`, component và managed fields | Chủ yếu trên main thread qua lifecycle Unity | Nhân vật độc đáo, camera, UI, quest, tương tác, số lượng vừa |
| **GameObject + Jobs/Burst** | `NativeArray<T>` hoặc native container chứa dữ liệu thuần; GameObject vẫn là view/consumer | Tính toán có thể chạy trong worker jobs; áp `Transform` trên main thread | Nhiều phép tính độc lập nhưng còn cần GameObject/Animator/AudioSource |
| **Entities/ECS + Jobs/Burst** | `IComponentData` trong ECS World/chunks; hệ thống query xử lý dữ liệu | ECS systems lên lịch job, Burst xử lý unmanaged component | Rất nhiều phần tử tương đồng, cập nhật lặp lại, phù hợp data-oriented |

**Job System không đồng nghĩa ECS.** Bạn có thể dùng `IJobParallelFor` để tính 1.000 vị trí rồi gán về 1.000 GameObject mà **không hề tạo Entity**. Ngược lại, một ECS System có thể chạy trên main thread; **chỉ dùng Entities không tự động đồng nghĩa tính toán đã chạy đa luồng**.

**Burst** là compiler có thể tối ưu code C# tương thích, đặc biệt với kiểu unmanaged, Unity Mathematics và jobs. Burst **không** cho phép tùy ý truy cập `GameObject`, `Transform`, `string` hoặc các object managed trong đoạn mã Burst. Jobs có hệ thống safety/dependency riêng, không phải giấy phép để truy cập mọi API Unity trên worker thread.

### 2.1. Kiểu dữ liệu và giới hạn thực tế

- `GameObject`, `Transform`, `Animator`, `AudioSource`, `MonoBehaviour` thuộc thế giới managed/UnityEngine Object. Các thao tác thông thường với chúng phải được thực hiện trên **main thread**, trừ API Unity được tài liệu cho phép đặc biệt.
- `NativeArray<float3>`, `NativeArray<int>`, `NativeList<T>` (với `T` phù hợp) dùng để chuyển dữ liệu **unmanaged** qua job an toàn hơn. Phải xác định **allocator, owner và lúc Dispose**.
- `IComponentData` dạng `struct` unmanaged phù hợp lưu trong ECS chunks và job/Burst. `class : IComponentData` là **managed component** với hạn chế: không tương đương dữ liệu thuần hiệu năng cao, có GC và không xử lý bằng Burst như unmanaged component.
- `Entity` là một định danh trong **World hiện tại**, không phải persistent ID để ghi thẳng vào save và sử dụng sau khi load game/bản build mới.

## 3. Chọn mô hình theo chi phí, không theo con số “thần kỳ”

Không có ngưỡng toàn cục kiểu “trên 100 GameObject bắt buộc dùng ECS”. Kết quả phụ thuộc loại component, lượng toán mỗi phần tử, tần suất cập nhật, thiết bị, culling, animation, physics và cách render.

| Tình huống | Hướng thử đầu tiên | Vì sao? | Khi nào xem xét phương án khác? |
| --- | --- | --- | --- |
| Player độc đáo, camera, quest, UI và hội thoại | GameObject/MonoBehaviour | Dễ kết nối Animation, input, audio, UI, tools | Khi profiler chỉ ra một phép tính số học lớn có thể tách thành job |
| 500 mục tiêu chỉ tính hướng/chuyển động nhưng vẫn cần prefab GameObject | GameObject + Jobs/Burst | Giữ workflow prefab, song song hóa phần tính độc lập | Khi main-thread ghi 500 Transform/render/update object trở thành nút thắt |
| 10.000 hạt gameplay/đơn vị đồng nhất cần di chuyển, culling và rendering quy mô lớn | Entities + Entities Graphics khi tính năng đáp ứng | Dữ liệu liên tục, giảm overhead object khi kiến trúc phù hợp | Nếu số thực hiển thị ít hoặc hệ UI/animation không tương thích |
| Tính path/grid/heatmap một lần khi tải level | `IJob`/`IJobParallelFor` bên cạnh GameObject | Tối ưu thuật toán nóng, không cần chuyển kiến trúc toàn game | Nếu dữ liệu hệ thống đã thuộc ECS, để system ECS làm |
| Boss 3D nhiều state và cơ chế Cinemachine/Animator phức tạp | GameObject | API sẵn có và debugging trực quan | Chỉ đưa phần tính phụ (ví dụ tìm mục tiêu) vào Jobs |
| Đạn dùng Physics 3D với Rigidbody/Collision callbacks | GameObject Physics hoặc Unity Physics theo dự án | Cần engine physics làm nguồn sự thật | Không tự chuyển `Transform` bằng job khi Rigidbody đang sở hữu pose |

### 3.1. Mô hình tính tổng chi phí

Một phần gameplay được “tối ưu bằng job” vẫn có thể tốn:

\[
T_{\text{hybrid}} =
T_{\text{gather}} +
T_{\text{schedule}} +
T_{\text{job-complete/wait}} +
T_{\text{copy-to-view}} +
T_{\text{phần còn lại}}.
\]

Nếu chỉ đo `T_job` rồi tuyên bố “nhanh gấp 8”, bạn đã bỏ qua **gather từ Transform**, scheduling và **ghi lại Transform từng GameObject trên main thread**. Một job tính nhanh hơn nhưng bridge quá đắt vẫn có thể chậm hơn code `MonoBehaviour` ban đầu.

Giả sử số liệu **minh họa**, cùng thiết bị và kịch bản:

| Phương án | Tính toán | Gather/bridge/schedule/wait | Tổng phần việc liên quan |
| --- | ---: | ---: | ---: |
| 500 GameObject tự cập nhật | 2,0 ms | 0 ms đã gộp trong script | 2,0 ms |
| Jobs + cập nhật GameObject | 0,7 ms | 1,8 ms | **2,5 ms** |
| ECS native update + ECS rendering | 0,45 ms | 0,2 ms | 0,65 ms (chỉ workload đã quy định) |

Các con số **không phải phép đo Unity**. Chúng chỉ minh họa: chuyển sang Jobs có thể **tệ hơn** nếu điều phối/bridge lớn; ECS có thể nhanh hơn ở workload đồng nhất nhưng phải tính thêm thời gian tích hợp, feature coverage và rendering thực. Đưa quyết định vào **Profiler trên target device**, không dựa trên slogan.

## 4. Thiết kế ranh giới: hệ nào là nguồn sự thật?

Một lỗi của kiến trúc hybrid là để **hai hệ cùng tin mình sở hữu vị trí, máu hoặc trạng thái sống** của cùng một actor.

```text
                          GameObject world
              ┌─────────────────────────────┐
              │ Player / Camera / UI / Audio│
              │ Quest / Input / Animation   │
              └──────────────┬──────────────┘
                             │ Command:
                             │ TargetMoved(targetId, point)
                             │ SpawnRequest(prefabKey, count)
                             ▼
                    Boundary / Gateway
                 validate + batch + schedule
                             │
                             ▼
                 Data-oriented simulation
               NativeArray jobs HOẶC ECS World
                  [position, velocity, state]
                             │
                             │ Snapshot/event:
                             │ aliveCount, nearestThreat,
                             │ selectedTargetState
                             ▼
                    Boundary / Gateway
                             │
                             ▼
                 GameObject HUD / VFX / Audio
```

**Hợp đồng tối thiểu cho mỗi loại dữ liệu:**

| Dữ liệu | Nguồn sự thật | Bên còn lại được làm gì? | Thời điểm đồng bộ |
| --- | --- | --- | --- |
| Player HP và inventory | Gameplay model/Player controller | ECS chỉ nhận command hoặc snapshot cần thiết | Khi gameplay phát event thay đổi |
| Vị trí 500 actor do Job điều khiển | NativeArray `positions` | Transform là **bản trình bày**; không tự chỉnh giữa frame | `LateUpdate` sau `JobHandle.Complete` |
| Vị trí 10.000 crowd entities | `LocalTransform` trong ECS | GO/HUD chỉ đọc **kết quả tổng hợp** hoặc vài actor chọn lọc | 4–10 lần/s hoặc theo event |
| Camera rig theo player | GameObject Camera Controller | ECS được cung cấp player target point/visibility bounds khi cần | Sau khi player controller cập nhật |
| Quest hoàn thành khi đủ 20 Enemy bị hạ | Gameplay/quest service | ECS gửi số đếm/sự kiện kill đã xác nhận | Sau simulation và xử lý sự kiện |
| VFX/Audios của hit | Presentation service | Simulation gửi **hit event**, không trực tiếp bật AudioSource trên job | Main thread sau khi đọc event |

### 4.1. Quy tắc “một writer”

- **Chỉ một hệ ghi trạng thái chính** cho mỗi actor/field trong một khoảng thời gian được định nghĩa.
- Nếu dùng NativeArray làm simulation source, đừng vừa để `Animator Root Motion` vừa để `CrowdJob` mỗi frame ghi cùng Transform mà không có thứ tự rõ.
- Nếu dùng ECS `LocalTransform` cho một entity, đừng xây MonoBehaviour khác mỗi frame “đồng bộ ngược” rồi lại để ECS system sửa sau đó: đây là *ping-pong synchronization*.
- Cập nhật camera/UI bằng **snapshot nhỏ** thay vì copy 10.000 vị trí sang 10.000 GameObject chỉ để biết “còn bao nhiêu kẻ địch”.
- Với ID, phân biệt **GameObject instance**, `Entity` và **stable gameplay ID** (`ActorId`/`SpawnId`). Dùng mapping có owner rõ, cập nhật khi despawn/scene unload.

### 4.2. Command và snapshot thay vì reference trực tiếp

Ví dụ:

```text
Input MonoBehaviour
    └── command: SetTargetPoint(float3 position)
            └── Validate on main thread
                    └── ECS system consumes at defined update boundary

ECS simulation
    └── summary: { aliveCount: 438, closestThreatDistance: 4.2 }
            └── HUD adapter receives summary
                    └── UI label updates only when value changes
```

Khi một command cần thao tác cấu trúc ECS (spawn/destroy entity, add/remove component), không tự dùng `EntityManager` từ worker job. Dùng **EntityCommandBuffer** để ghi lệnh và phát lại đúng chỗ sau khi job dependencies hoàn thành. Với gameplay critical, cần thêm sequencing/acknowledgement để tránh một command còn pending bị áp vào scene đã đóng.

## 5. Ba pattern phối hợp phổ biến

### 5.1. Pattern A — GameObject là source, Jobs xử lý dữ liệu dẫn xuất

Ví dụ 100 NPC có `Transform`/`Rigidbody` thật; mỗi 0,1 giây cần tính mối đe dọa hoặc điểm cover dựa trên vị trí. Main thread **đọc snapshot** vị trí vào `NativeArray`, job tính điểm song song, main thread **áp quyết định** (ra lệnh NavMeshAgent, cập nhật AI state).

**Ưu:** ít thay đổi gameplay, đụng vào vùng nóng cụ thể. **Nhược:** phải gather dữ liệu từ GO và áp kết quả; không được gọi `NavMeshAgent.SetDestination` trong job.

### 5.2. Pattern B — NativeArray là source, GameObject là view

Ví dụ 500 marker/đạn giả lập chuyển động không có Rigidbody. `NativeArray<float3>` giữ vị trí, `IJobParallelFor` tích phân; một controller trên main thread copy kết quả ra `Transform` trong `LateUpdate`.

**Ưu:** dễ đo ranh giới data/presentation, không cần Entities package. **Nhược:** mỗi GameObject vẫn có Transform/Renderer overhead; cập nhật hàng nghìn Transform trên main thread có thể chiếm nhiều thời gian.

### 5.3. Pattern C — ECS là source cho crowd; GO là lớp tương tác cao cấp

Hero, boss đặc biệt, camera, nhiệm vụ, hội thoại, inventory ở GameObject. Crowd thông thường ở ECS World, dữ liệu trong chunks, render qua **Entities Graphics** khi pipeline hỗ trợ; ECS gửi summary/hit/kill event qua adapter để gameplay trình bày bằng UI/Audio/VFX.

**Ưu:** hợp với dữ liệu đồng nhất và số lượng lớn. **Nhược:** phải kiểm soát baking/SubScene, nhiều hệ thống công nghệ, ID mapping, event bridge, scene lifecycle, debugging và package compatibility. Không tự coi tất cả tính năng của `SkinnedMeshRenderer`/`Animator`/uGUI/PhysX đều có bản thay thế tương thích 1:1 với Entities.

## 6. Ví dụ C# hoàn chỉnh: GameObject trình bày, Job tính vị trí

Bài thực hành đầu **không cần ECS**. Tạo scene `HybridJobLab` với **200–500 GameObject** làm marker/visual, có `Transform` nhưng không dùng Rigidbody/`NavMeshAgent` để di chuyển. Gắn script `HybridCrowdMoveController` vào GameObject `CrowdController` rồi kéo các Transform con vào mảng `_views`.

**Hợp đồng:** `NativeArray<float3> _positions` là nguồn sự thật. Khi khởi tạo, ta chụp vị trí và hướng của mỗi GameObject. Sau đó **Job** tính chuyển động theo velocity trong `Update`; `LateUpdate` đợi hoàn tất và cập nhật Transform. Không component khác được ghi Transform trong cùng lúc.

### 6.1. `HybridCrowdMoveController.cs`

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using Unity.Profiling;
using UnityEngine;

namespace MiniRunner.Hybrid
{
    [DefaultExecutionOrder(-200)]
    public sealed class HybridCrowdMoveController : MonoBehaviour
    {
        [SerializeField] private Transform[] _views;
        [SerializeField, Min(0f)] private float _speed = 2.5f;
        [SerializeField, Range(1, 256)] private int _batchSize = 64;

        private static readonly ProfilerMarker WriteViewsMarker =
            new ProfilerMarker("MiniRunner.Hybrid.WriteViews");

        private NativeArray<float3> _positions;
        private NativeArray<float3> _velocities;
        private JobHandle _pending;
        private bool _scheduled;

        [BurstCompile]
        private struct IntegratePositionJob : IJobParallelFor
        {
            public NativeArray<float3> Positions;
            [ReadOnly] public NativeArray<float3> Velocities;
            public float DeltaTime;

            public void Execute(int index)
            {
                // Một iteration chỉ ghi phần tử của chính nó.
                Positions[index] += Velocities[index] * DeltaTime;
            }
        }

        private void OnEnable()
        {
            if (_views == null || _views.Length == 0)
            {
                Debug.LogWarning("Gán Transform views trước.", this);
                enabled = false;
                return;
            }

            for (int i = 0; i < _views.Length; i++)
            {
                if (_views[i] != null) continue;
                Debug.LogError("View rỗng tại index " + i, this);
                enabled = false;
                return;
            }

            _positions = new NativeArray<float3>(
                _views.Length, Allocator.Persistent);
            _velocities = new NativeArray<float3>(
                _views.Length, Allocator.Persistent);

            for (int i = 0; i < _views.Length; i++)
            {
                Vector3 pos = _views[i].position;
                Vector3 dir = _views[i].forward * _speed;
                _positions[i] = new float3(pos.x, pos.y, pos.z);
                _velocities[i] = new float3(dir.x, dir.y, dir.z);
            }
        }

        private void Update()
        {
            if (!_positions.IsCreated || _scheduled) return;

            // _views và NativeArray có cùng độ dài, không đổi
            // danh sách actor lúc job đang sử dụng container.
            var job = new IntegratePositionJob
            {
                Positions = _positions,
                Velocities = _velocities,
                DeltaTime = Time.deltaTime
            };

            _pending = job.Schedule(_positions.Length, _batchSize);
            _scheduled = true;
        }

        private void LateUpdate()
        {
            if (!_scheduled) return;

            // Main thread chỉ được đọc _positions sau Complete.
            _pending.Complete();
            _scheduled = false;

            using (WriteViewsMarker.Auto())
            {
                for (int i = 0; i < _views.Length; i++)
                {
                    if (_views[i] == null) continue;
                    float3 p = _positions[i];
                    _views[i].position = new Vector3(p.x, p.y, p.z);
                }
            }
        }

        private void OnDisable()
        {
            // Không Dispose native memory khi job còn chạy.
            if (_scheduled)
            {
                _pending.Complete();
                _scheduled = false;
            }

            if (_positions.IsCreated) _positions.Dispose();
            if (_velocities.IsCreated) _velocities.Dispose();
        }
    }
}
```

### 6.2. Tại sao code này dùng cách tổ chức đó?

1. **Snapshot ban đầu:** `OnEnable` đọc Transform **trên main thread** và cấp phát hai `NativeArray` với `Allocator.Persistent`. Không tạo array mỗi frame, tránh allocation churn.
2. **Job không đụng UnityEngine.Object:** `Execute(index)` chỉ làm toán trên `float3` và array. `[ReadOnly]` cho `Velocities` giúp safety system hiểu không có job nào viết array vận tốc.
3. **Mỗi iteration độc lập:** mỗi index chỉ ghi `Positions[index]`, không viết sang phần tử khác. `IJobParallelFor` có thể chạy nhiều luồng, **không được giả định thứ tự index**.
4. **`Schedule` ở `Update`, `Complete` ở `LateUpdate`:** có cơ hội chồng lấp một phần job với các công việc main thread khác, nhưng nếu job chưa xong, `Complete` **vẫn có thể chặn main thread**.
5. **Transform chỉ được ghi ở main thread:** Unity `Transform.position` không được gọi tùy ý trong Burst `IJobParallelFor`.
6. **Cleanup an toàn:** `OnDisable` gọi `Complete` trước khi `Dispose`, tránh use-after-free của native memory. Cả hai array có owner duy nhất là controller.

**Đây là tích phân chuyển động đơn giản, không phải physics simulation**: không có collision, gravity, Rigidbody, navigation, rollback hoặc network reconciliation. Nếu actor dùng Rigidbody/CharacterController, **để hệ physics/controller sở hữu vị trí**; Jobs chỉ tính input/lệnh/điểm đích, sau đó áp qua API đúng vòng đời (`FixedUpdate`, `Rigidbody.MovePosition` khi phù hợp).

### 6.3. Hai giới hạn dễ bị bỏ qua

- `[DefaultExecutionOrder(-200)]` đưa controller chạy sớm hơn phần lớn script mặc định, nhưng **không tự bảo đảm Camera Follow chạy sau write trong `LateUpdate`**. Dự án cần cấu hình thứ tự rõ hoặc camera adapter riêng để tránh một frame trễ.
- `_views` là mảng được thiết lập **trước khi chạy**; không tự thay đổi thêm/xóa/reorder actor lúc native arrays đang có dữ liệu. Nếu cần spawn/despawn liên tục, dùng registry ổn định, slot mapping, resize buffers có kiểm soát **sau Complete**, hoặc chuyển phần đồng nhất sang ECS.

**Nếu mục tiêu chỉ là di chuyển 20 GameObject**, job scheduling và copy qua mảng có thể tốn hơn code trực tiếp. Chỉ giữ kiến trúc Jobs nếu profiler cho thấy lợi ích đủ rõ trên thiết bị.

## 7. Mở rộng pattern Jobs mà không biến nó thành “ECS giả”

### 7.1. Khi GameObject là nguồn sự thật

Với logic **đánh giá mục tiêu** của NPC, một job có thể tính **score** từ snapshot vị trí actor/target, xuất `NativeArray<float> scores`, và main thread chọn kết quả rồi gọi `NavMeshAgent.SetDestination`. Lúc này không nên giữ hai bản vị trí cùng đều tự cập nhật; job là **bộ tính toán dẫn xuất**. Dữ liệu đầu vào phải được chụp ở mốc nhất quán, không thay giữa khi job đang chạy.

```text
Transform + NPC data --snapshot(main)--> NativeArray<Position>
                                      |
                                    Job
                                      |
                           NativeArray<ThreatScore>
                                      |
                   Complete → AI action on main
```

### 7.2. Khi muốn ghi Transform trực tiếp trong job

Unity có `IJobParallelForTransform` và `TransformAccessArray` cho những tác vụ biến đổi Transform được API Job System hỗ trợ. Đây **không** phải giấy phép để truy cập tùy ý các component khác của GameObject từ worker thread. Nó còn có chi phí scheduling/Transform access và giới hạn về thứ tự/ownership; so với phương án native array + main-thread bridge trên target device trước khi chọn.

### 7.3. Khi job phụ thuộc job khác

Ví dụ một job tính hướng, job thứ hai dùng hướng để cập nhật vận tốc. Cần:

```csharp
// Hai job types đã được định nghĩa nơi khác.
JobHandle directionDone = directionJob.Schedule(count, 64);
JobHandle velocityDone =
    velocityJob.Schedule(count, 64, directionDone);

// Chỉ đọc kết quả và Dispose sau khi dependent jobs hoàn tất.
velocityDone.Complete();
```

Đoạn này minh họa **dependency**, không phải file compile độc lập. Không tự schedule hai job cùng ghi một `NativeArray` đồng thời; dùng `JobHandle` dependencies để tránh race. `IsCompleted` chỉ là trạng thái đã chạy xong, **không thay thế `Complete`** trong hợp đồng để main thread lấy lại ownership.

## 8. Khi nào thực sự dùng Entities?

Khi profiler cho thấy **per-GameObject overhead, Transform upload và số lượng component** là nút thắt trong một workload dữ liệu đồng nhất, bạn có thể thử một **vertical slice ECS**: crowd đơn giản trong đấu trường, không chuyển toàn bộ player/UI.

### 8.1. Entities World là thế giới dữ liệu riêng

```text
Authoring (Editor)
  GameObject + CrowdVelocityAuthoring
                 │
               Baker
                 │
         SubScene entity scene
                 │  runtime load
                 ▼
          ECS World / Chunks
    LocalTransform + CrowdVelocity
                 │
         CrowdMoveSystem
      IJobEntity + Burst
                 │
         Entities Graphics
      (nếu cài và pipeline hỗ trợ)

Main scene vẫn chứa:
  Player GameObject + Camera + UI + Audio + Quest
                 │
         Gateway/snapshot
                 ▼
           ECS summary
```

**Baking không phải chuyển GameObject thành Entity mỗi frame.** Với workflow SubScene, tác giả đặt GameObject và authoring MonoBehaviour trong Editor, hệ baking chuyển nội dung thành ECS data để dùng runtime. Một GameObject được **bake** trong SubScene không nên được giả định vẫn là **GameObject runtime** mà một script chính bên ngoài có thể `GetComponent` theo Hierarchy.

**Entities Graphics** là cầu nối để render nhiều Entity. Có ECS `LocalTransform` **không tự làm mesh hiện lên** nếu project chưa có component/rendering workflow tương ứng. Tương tự, animation, audio, UI, NavMesh/PhysX và Physics trong ECS cần lựa chọn/cấu hình riêng, không tự được biến đổi 1:1 từ MonoBehaviour tùy ý.

## 9. C# ví dụ ECS: Baker từ MonoBehaviour và system song song

Phần này **là lựa chọn nâng cao**, chỉ dùng khi đã cài package Entities 1.4.x, Burst và Mathematics; thêm Entities Graphics nếu cần render MeshRenderer sau baking. Khác với ví dụ Jobs ở mục 6, **Entity mới là owner của vị trí**, không copy kết quả tới Transform GameObject tương ứng mỗi frame.

### 9.1. `CrowdVelocityAuthoring.cs`: dữ liệu authoring và Baker

```csharp
using Unity.Entities;
using Unity.Mathematics;
using UnityEngine;

namespace MiniRunner.HybridEcs
{
    // Unmanaged ECS component: dữ liệu, không chứa MonoBehaviour.
    public struct CrowdVelocity : IComponentData
    {
        public float3 LocalUnitsPerSecond;
    }

    // Chỉ dùng để nhập cấu hình trong Editor/SubScene.
    public sealed class CrowdVelocityAuthoring : MonoBehaviour
    {
        public Vector3 localVelocity = Vector3.forward;

        public sealed class Baker : Baker<CrowdVelocityAuthoring>
        {
            public override void Bake(
                CrowdVelocityAuthoring authoring)
            {
                Entity entity =
                    GetEntity(TransformUsageFlags.Dynamic);

                Vector3 v = authoring.localVelocity;
                AddComponent(entity, new CrowdVelocity
                {
                    LocalUnitsPerSecond =
                        new float3(v.x, v.y, v.z)
                });
            }
        }
    }
}
```

### 9.2. `CrowdMoveSystem.cs`: cập nhật Entities bằng IJobEntity

```csharp
using Unity.Burst;
using Unity.Entities;
using Unity.Transforms;

namespace MiniRunner.HybridEcs
{
    [BurstCompile]
    public partial struct CrowdMoveJob : IJobEntity
    {
        public float DeltaTime;

        // Mỗi entity có LocalTransform và CrowdVelocity.
        public void Execute(
            ref LocalTransform transform,
            in CrowdVelocity velocity)
        {
            transform.Position +=
                velocity.LocalUnitsPerSecond * DeltaTime;
        }
    }

    [BurstCompile]
    public partial struct CrowdMoveSystem : ISystem
    {
        [BurstCompile]
        public void OnUpdate(ref SystemState state)
        {
            var job = new CrowdMoveJob
            {
                DeltaTime = SystemAPI.Time.DeltaTime
            };

            // Nối dependency của world/system.
            state.Dependency = job.ScheduleParallel(state.Dependency);
        }
    }
}
```

### 9.3. Cách dựng ví dụ

1. Tạo scene chính có **Player/Camera/HUD là GameObject**, sau đó thêm một **SubScene** riêng `CrowdSubScene` theo workflow Entities của phiên bản package.
2. Bên trong SubScene, tạo một hoặc nhiều GameObject/prefab có MeshRenderer và `CrowdVelocityAuthoring`, rồi nhân thành nhiều instance **chỉ để so workload**.
3. Baker tạo `CrowdVelocity` và yêu cầu `TransformUsageFlags.Dynamic`; Unity baking tạo dữ liệu Entity trong entity scene, system tự query entity có cả `LocalTransform` và `CrowdVelocity`.
4. Nếu muốn thấy mesh khi chạy, dùng **Entities Graphics** tương thích URP/HDRP và kiểm tra Entities Hierarchy/Profiler rằng renderer đã được bake đúng.
5. Trong Play Mode hoặc player, quan sát Entities chuyển động. Không cho một MonoBehaviour trên GameObject authoring trong SubScene tiếp tục làm movement runtime như thể GameObject vẫn còn.
6. Thử tăng số lượng từ 200 lên 2.000 rồi 10.000; **ghi profile và giới hạn culling/graphics/CPU thật**, không tuyên bố ECS nhanh hơn chỉ dựa trên số entities.

**Chú ý hệ tọa độ:** Trường được gọi `LocalUnitsPerSecond` vì `LocalTransform.Position` là tọa độ local theo ECS transform hierarchy khi entity có parent. Với entity root không có parent, local tương ứng world cho ví dụ đơn giản. Nếu muốn vận tốc world-space của entity có parent quay/scale, phải chuyển đổi hệ tọa độ đúng.

**Chú ý job schedule:** `IJobEntity` là job được source generator của Entities hỗ trợ. `[BurstCompile]` và `ScheduleParallel` ở đây xử lý **unmanaged data**, không gọi `Transform.position` hoặc `Animator`. `state.Dependency` làm các system tiếp theo có thể thấy dependency khi chúng đọc/ghi cùng component; không gọi `Complete` vô điều kiện ngay sau `ScheduleParallel`.

**Đây không phải ví dụ quản lý spawn/despawn ECS hoàn chỉnh.** Với entity cần tạo/hủy thường xuyên, dùng entity prefab và **EntityCommandBuffer**/EntityManager theo đúng main-thread và structural-change workflow. Không Instantiate GameObject prefab rồi giả định nó tự tạo ECS entity trong player.

## 10. Cầu nối nhỏ: HUD GameObject đọc số đếm ECS không copy mọi Transform

Một pattern an toàn là GameObject/UI **chỉ đọc dữ liệu tổng hợp** từ ECS ở tần suất vừa đủ, thay vì tạo **một MonoBehaviour proxy cho mỗi Entity**. Sau đây là adapter tối giản đọc số Entity có `CrowdVelocity` từ default World và cập nhật **một Label UI Toolkit** mỗi 0,25 giây.

### 10.1. `CrowdCountHudAdapter.cs` (có Entities + UI Toolkit)

```csharp
using Unity.Entities;
using UnityEngine;
using UnityEngine.UIElements;

namespace MiniRunner.HybridEcs
{
    public sealed class CrowdCountHudAdapter : MonoBehaviour
    {
        [SerializeField] private UIDocument _document;
        [SerializeField, Min(0.1f)]
        private float _refreshSeconds = 0.25f;

        private World _world;
        private EntityQuery _query;
        private bool _hasQuery;
        private Label _label;
        private float _nextRead;

        private void OnEnable()
        {
            _label = _document != null
                ? _document.rootVisualElement.Q<Label>("crowd-count")
                : null;
            _nextRead = 0f;
        }

        private void Update()
        {
            World current = World.DefaultGameObjectInjectionWorld;
            if (!object.ReferenceEquals(_world, current))
            {
                ReleaseQuery();
                if (current != null && current.IsCreated)
                {
                    _world = current;
                    _query = current.EntityManager.CreateEntityQuery(
                        ComponentType.ReadOnly<CrowdVelocity>());
                    _hasQuery = true;
                }
            }

            if (!_hasQuery || _world == null || !_world.IsCreated ||
                _label == null || Time.unscaledTime < _nextRead)
                return;

            _nextRead = Time.unscaledTime + _refreshSeconds;
            int count = _query.CalculateEntityCount();
            _label.text = "Crowd ECS: " + count;
        }

        private void OnDisable()
        {
            ReleaseQuery();
            _label = null;
        }

        private void ReleaseQuery()
        {
            if (_hasQuery && _world != null && _world.IsCreated)
                _query.Dispose();

            _hasQuery = false;
            _world = null;
        }
    }
}
```

**Lắp UI:** UIDocument có Label `name="crowd-count"` trong UXML; GameObject chứa adapter nằm ở **scene chính**, không nằm trong SubScene được bake. Kéo UIDocument vào Inspector. Chạy player/Editor với ECS World được tạo, quan sát số entity ở HUD. Khi scene/World bị đóng, adapter không được cố dùng EntityQuery cũ; code kiểm tra World và phát hiện World reference đổi.

**Giới hạn bắt buộc hiểu:** `CalculateEntityCount` là số Entity **khớp query** (mặc định không tính các nhóm bị filter như prefab/disabled theo cơ chế Entities), **không phải** số Enemy còn sống, đang được nhìn thấy hoặc còn HP. Với game thật, dùng `AliveTag`/`Health` và query phù hợp. Đọc query trên main thread cũng có chi phí và có thể kéo theo đồng bộ tùy hệ thống; vì thế adapter **không đọc mỗi Entity mỗi frame**, giới hạn 4 lần/s. Nếu World bị dispose/tạo lại giữa vòng đời, binding phải được tái tạo theo lifecycle ứng dụng; ví dụ chỉ minh họa default World, không phải multi-world bootstrap tùy biến.

**Không dùng code adapter để sửa `LocalTransform` trong `Update`.** Nguồn sự thật của ECS movement vẫn là `CrowdMoveSystem`. Nếu UI muốn ra lệnh đổi mục tiêu, thiết kế command buffer/inbox và hệ thống ECS nhận lệnh ở boundary thay vì tự sửa tất cả entities từ GameObject.

## 11. Ownership, lifecycle và những trường hợp dễ race

### 11.1. Native Collections + JobHandle

| Tình huống | Điều cần đảm bảo |
| --- | --- |
| `OnDisable`/scene unload khi job đang chạy | `Complete` job đang sở hữu native data **trước khi Dispose** |
| Hai job cùng ghi một `NativeArray` | Thêm dependency hoặc tách vùng ghi có bảo đảm safety |
| Main thread đọc `Positions` ngay sau `Schedule` | **Không**; đợi `Complete` để lấy quyền truy cập hợp lệ |
| Thêm/xóa actor khi job chưa xong | Trì hoãn resize/mapping tới sau `Complete` hoặc dùng hệ quản lý slot riêng |
| `Allocator.TempJob` giữ dài hơn vòng đời cho phép | Chọn allocator đúng; `TempJob` thường chỉ dùng ngắn hạn, quản lý Dispose đúng |
| Chạy Burst + native data | Không đưa class managed/string/Transform vào job; kiểm tra Burst Inspector và safety errors |
| Lỗi chỉ có trong Release | Đo và tái hiện bằng build IL2CPP/stripping/target device đúng cấu hình |

**Đừng chỉ gọi `_handle.IsCompleted` rồi đọc buffer.** `Complete` là bước lấy lại quyền sở hữu và dọn state của scheduler theo tài liệu Unity.

### 11.2. Entities World và scene

Khi SubScene được unload, các Entity và dữ liệu liên quan có thể bị hủy theo cơ chế ECS streaming. GameObject bên ngoài **không nên giữ một `Entity` cũ** rồi truy cập mãi: World có thể đã bị dispose hoặc entity được destroy/reused. Bảo vệ bằng mapping **stable gameplay ID → entity hiện tại** theo mỗi scene/session và xác minh `EntityManager.Exists(entity)` trước thao tác khi dùng API trên main thread.

**ID trong save:** một `Entity` nội bộ không thay thế `ItemId`, `NpcPersistentId` hoặc `SpawnId`. Khi load game, tạo entity/instance theo dữ liệu save rồi xây lại mapping; không serialize thẳng index/version World để mong nó còn hợp lệ sau restart.

### 11.3. Unity Physics vs GameObject Physics

Nếu GO Player có Rigidbody PhysX và ECS Crowd dùng Unity Physics (tùy package), **đó là hai thế giới vật lý khác nhau**. Đừng mặc định Collider của GO sẽ tự va chạm với ECS Physics Body. Cần:

- Chọn hệ physics là nguồn sự thật cho từng nhóm.
- Xây API chuyển **raycast/contact/event** giữa hai hệ nếu gameplay yêu cầu tương tác.
- Ghi rõ một đối tượng lai được đại diện bằng proxy nào, ai tạo/hủy proxy, cập nhật ở FixedStep nào.
- Kiểm tra độ trễ và độ đúng trên thiết bị đích; nếu chỉ cần player đối đầu với 20 Enemy đặc biệt, đôi khi giữ GameObject Physics đơn giản hơn.

## 12. Benchmark: đo riêng toán học, bridge và tổng frame

### 12.1. Thiết lập scene so sánh

Tạo ba profile có **logic chuyển động tương đương**, cùng khoảng thời gian, vị trí ban đầu và hành vi camera:

| Profile | Implementation | Điều phải đo |
| --- | --- | --- |
| **A — GO baseline** | `MonoBehaviour` hoặc central manager tích phân 500 Transform trên main thread | CPU scripting, Transform changes, culling/rendering |
| **B — GO + Jobs** | `HybridCrowdMoveController`, 500 NativeArray entries + 500 GO views | Job schedule/Complete, `WriteViews`, CPU main thread, total frame |
| **C — Entities vertical slice** | 500 Entity có `CrowdVelocity`, render bằng Entities Graphics nếu so visual | ECS scheduling, Burst, rendering, memory, system overhead |

**Cần cùng phần nhìn:** Nếu A/B là 500 MeshRenderer có shadows mà C chỉ có Entity trống **không render**, so FPS giữa A và C là không công bằng. Ngược lại, nếu muốn so **simulation CPU thuần**, tắt rendering ở **cả ba** và ghi phép đo này khác với end-to-end.

### 12.2. Các chỉ số

| Chỉ số | Đo ở đâu? | Vì sao? |
| --- | --- | --- |
| `IntegratePositionJob` và `CrowdMoveJob` | Unity Profiler Timeline/Jobs/Burst markers | Phần tính toán nóng có thực sự rẻ hơn? |
| `MiniRunner.Hybrid.WriteViews` | CPU Profiler custom marker | Chi phí bridge Transform trên main thread |
| `JobHandle.Complete` / WaitForJobGroup | CPU Timeline | Main thread có phải đợi job chưa xong? |
| Frame Mean/P50/P95/P99 | Player frame-time capture | Lợi ích có tới người chơi hay không? |
| Transform/Renderer/GPU frame time | CPU + GPU Profiler (khi hỗ trợ) | Render có trở thành bottleneck mới? |
| GC alloc / Native memory / World chunks | Memory Profiler, Entities tooling | Chi phí cấu trúc/lifetime và bộ nhớ |
| Build time, compatibility, debugging | Build/QA checklist | Chi phí kỹ thuật khi duy trì hai hệ |

Chạy **Development Build** để dùng Profiler, nhưng kiểm tra kết quả FPS và lỗi với **Release build trên thiết bị đích**, vì profiling và Burst compilation có thể làm thay đổi timing. Warm-up lần đầu trước khi lấy số liệu steady-state; Burst Editor JIT có thể biên dịch bất đồng bộ khi mới chạy.

### 12.3. Phép đo mẫu có chủ đích, không phải kết quả thực

| Workload 500 marker | Thời gian CPU liên quan | Ghi chú |
| --- | ---: | --- |
| A: GO main-thread | 6,8 ms | Tham chiếu giả định |
| B: Job math | 1,2 ms | **Chưa** có bridge |
| B: gather/transform write + schedule/wait | 3,5 ms | Bridge + đồng bộ |
| B: **Tổng liên quan** | **4,7 ms** | Giảm 2,1 ms so A ≈ 30,9% |

**Không cộng `1,2 + 3,5` một cách mù quáng với profiler của một job đang chạy song song khi các khoảng có chồng lấp**; bảng chỉ giả định những phần chi phí đã được phân rã không chồng lấp cho bài tập. Trong phép đo thật, dùng CPU Timeline và tổng frame time để không tính trùng. B cũng vẫn có thể CPU-bound bởi upload Transform hoặc rendering, bất kể job math nhanh.

Nếu đổi workload còn **20 marker**, GO baseline có thể chỉ tốn 0,08 ms, trong khi setup/scheduling và bridge của Jobs lớn hơn lợi ích tính toán. Lúc đó **không dùng Job** là một quyết định hiệu năng hợp lý.

## 13. Thực hành MiniRunner: hybrid ở đúng chỗ

**Tình huống:** Game Arena có Player và Boss đặc biệt, 500 mục tiêu chuyển động đơn giản, 2.000 hạt trang trí đang hoạt động trong giai đoạn cao trào, HUD hiển thị số mục tiêu còn lại. Team phải chọn kiến trúc đủ nhanh **mà không làm lại toàn bộ camera, Animator, UI, prefab và asset management**.

### 13.1. Quy trình 10 bước

1. **Lập inventory hệ thống:** Player/Boss/Camera/Quests/HUD giữ GameObject; marker/đạn đơn giản là ứng viên Jobs; crowd thuần dữ liệu số lượng lớn là ứng viên Entities.
2. **Chụp baseline:** build có 500 GO marker, target resolution/quality cố định, đo CPU Update, physics, rendering, memory và P95 frame time trong 30 giây.
3. **Cài Burst, Collections, Mathematics** nếu project chưa có. Dựng `HybridJobLab` và gán 500 Transform không dùng Rigidbody.
4. **Chạy `HybridCrowdMoveController`**. Kiểm tra tất cả marker di chuyển ổn định và không có Jobs safety/NativeArray Dispose exception.
5. **Đo `WriteViews` và `JobHandle.Complete`**. Nếu Math Job nhanh nhưng main thread bridge quá lớn, thử giảm số GO views thực sự cần hiện hoặc đổi kiến trúc.
6. **Nếu có nhu cầu quy mô lớn,** cài Entities/Entities Graphics tương thích và tạo SubScene với `CrowdVelocityAuthoring`. Chạy `CrowdMoveSystem` cho 500, 2.000 rồi 10.000 entities, kiểm tra visual equivalence trước khi so FPS.
7. Tạo HUD GameObject/UIDocument ở main scene và gắn `CrowdCountHudAdapter` với `Label name="crowd-count"`; quan sát HUD chỉ cập nhật **4 lần/s** theo mặc định thay vì copy mọi Transform.
8. **Kiểm tra lifecycle:** tắt `HybridCrowdMoveController` khi job đang được schedule, unload SubScene và reload, đóng HUD rồi mở lại; không còn handle/query/buffer đã dispose bị truy cập.
9. **Kiểm tra gameplay:** player/boss và input vẫn do GameObject quản lý; nếu ECS crowd cần collision với player PhysX, xác định một bridge rõ, không giả định hai physics worlds tự tương tác.
10. **Chọn kiến trúc theo số liệu**, ghi quyết định và giới hạn: GO cho hệ phức tạp, Jobs cho computation thực sự nóng, ECS chỉ cho nhóm có lợi ích hơn chi phí tích hợp.

### 13.2. Ma trận kiểm thử

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| A | GameObject baseline 20 actor | Không áp Jobs chỉ vì “hiện đại” khi chưa có bottleneck |
| B | GameObject + Jobs 500 actor | NativeArray dài 500, mỗi index update đúng view tương ứng |
| C | Disable controller khi job còn scheduled | Job Complete trước Dispose; không truy cập native memory đã free |
| D | Một Transform trong `_views` null khi OnEnable | Từ chối khởi tạo, không schedule job vào mảng không hợp lệ |
| E | Thay thứ tự view trong Inspector lúc đang chạy | Được coi là vi phạm contract; cần mapping/resize có kiểm soát |
| F | Hai job cùng ghi một array không dependency | Safety error/không chấp nhận; thêm JobHandle dependency |
| G | Camera Follow trước/sau LateUpdate | Kiểm tra trễ một frame; cố định execution ordering |
| H | Job tính vị trí nhưng Rigidbody vẫn điều khiển | Tránh hai writers, chọn physics/controller owner |
| I | SubScene bake CrowdVelocity | Entity có LocalTransform và component cần thiết |
| J | Entities Graphics chưa được cấu hình | Movement ECS có thể chạy nhưng mesh không hiện; sửa pipeline |
| K | HUD đọc số Entity mỗi 0,25 s | UI vẫn là GO; không cần 500 MonoBehaviour proxy |
| L | Unload/Reload SubScene | Không dùng Entity/World Query cũ hoặc ID đã mất hiệu lực |
| M | Spawn/destroy entity từ worker job | Dùng ECB và playback đúng, tránh structural change trực tiếp |
| N | GO PhysX và ECS Unity Physics va chạm | Không tự tương tác; có bridge hoặc chọn một hệ physics |
| O | A/B tắt rendering ở C nhưng không ở A | Từ chối kết luận so sánh end-to-end |
| P | Build Release trên mobile | So frame P95/P99, memory, GC và gameplay, không chỉ Editor |

### 13.3. Đề bài tính toán

1. Một trận có **500 marker**, mỗi marker lưu `float3 position` = **12 byte** và `float3 velocity` = **12 byte** (bỏ qua alignment/overhead). Hai array cần bao nhiêu byte? Nếu chỉ truyền vị trí một chiều đến view mỗi frame ở 60 FPS thì khối lượng dữ liệu tọa độ lý thuyết mỗi giây là bao nhiêu?
2. Game mục tiêu **60 FPS**. Tính frame budget. Một workload GO dùng **6,8 ms**, phương án Jobs có tính toán **1,2 ms** và chi phí bridge/schedule/wait **3,5 ms** không chồng lấp. Tổng của B và phần trăm tiết kiệm so A là bao nhiêu?
3. Nếu mỗi frame copy **10.000 float3 positions** từ native state sang phía GameObject, số byte vị trí mỗi frame là bao nhiêu? Ở 60 FPS bao nhiêu byte/giây? Vì sao đây **không** phải CPU time thực?
4. Có 5.000 ECS Crowd entities nhưng HUD chỉ cần một số **aliveCount**. So cách copy 5.000 `float3`/frame với cập nhật một số nguyên **4 lần/giây** về lượng dữ liệu tối thiểu. Những chi phí nào vẫn phải đo?
5. Với 500 entities, lúc sau một job ECS cần **destroy 200 entities**. Vì sao không gọi `EntityManager.DestroyEntity` trực tiếp trong mỗi `IJobEntity.Execute`? Dùng cơ chế nào?
6. Một scene dùng 30 Enemy GameObject có Animator và 8.000 đốm sáng trang trí. Bạn sẽ giữ hệ nào ở GO, cân nhắc hệ nào ở ECS/Jobs, và cần đo gì để quyết định thay vì chuyển tất cả?
7. `NativeArray<float3>` vẫn `IsCreated` khi controller bị unload giữa job. Thứ tự cleanup đúng là gì? Tại sao `IsCompleted` không đủ thay thế `Complete`?
8. Một save game lưu `Entity.Index` và `Entity.Version` của một NPC. Sau khi load lại World, bạn có thể tin ID này trỏ đúng NPC không? Thiết kế thay thế là gì?

### 13.4. Tự đối chiếu

- **Bài 1:** 500 × (12+12) = **12.000 byte ≈ 11,72 KiB** dữ liệu vị trí/vận tốc thuần; vị trí một chiều `500×12=6.000 byte/frame`, ở 60 FPS **360.000 byte/s ≈ 351,56 KiB/s**. Đây là số byte dữ liệu toán học, không phải toàn bộ chi phí Transform API.
- **Bài 2:** frame budget `1000/60 ≈ 16,67 ms`. B tổng `1,2+3,5=4,7 ms`; tiết kiệm `6,8−4,7=2,1 ms`, khoảng `2,1/6,8×100≈30,88%` trên workload giả định, **chưa chắc FPS tăng tương ứng**.
- **Bài 3:** `10.000×12=120.000 byte/frame`; `×60=7.200.000 byte/s≈6,87 MiB/s`. Thời gian thực còn bị chi phối bởi mapping, cache locality, NativeArray/Transform access, rendering, driver và main-thread synchronization.
- **Bài 4:** Copy 5.000 positions mỗi frame → `5.000×12×60=3.600.000 byte/s` dữ liệu tọa độ; một `int` 4 byte × 4 lần/s → **16 byte/s** cho payload summary tối thiểu. Vẫn phải tính chi phí **tổng hợp count/query, chuyển world, cập nhật UI và scheduling**.
- **Bài 5:** structural changes của ECS phải được xử lý theo quy tắc ECS trên main thread / playback point, không trực tiếp từ job song song; dùng **EntityCommandBuffer** rồi playback sau khi dependencies hoàn tất.
- **Bài 6:** 30 Enemy có Animator/AI tùy biến thường nên bắt đầu bằng **GameObject**; 8.000 phần tử đồng nhất có thể thử **Jobs/ECS + Entities Graphics hoặc VFX Graph** tùy bản chất. Đo CPU, GPU fragments, memory và cầu nối; nếu chúng chỉ là particle render, chuyển sang ECS gameplay chưa chắc là lựa chọn tốt.
- **Bài 7:** ngừng thêm job → `JobHandle.Complete` → dọn consumer/mapping → `NativeArray.Dispose`; `IsCompleted` không thực hiện bước hoàn tất quyền truy cập và cleanup scheduler như `Complete`.
- **Bài 8:** **Không**. Entity ID chỉ có nghĩa trong World/lifetime hiện tại. Lưu **persistent gameplay ID** của NPC, tạo Entity khi load và xây lại mapping từ gameplay ID tới Entity hiện thời.

## 14. Các lỗi kiến trúc hybrid thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Job nhanh nhưng tổng frame chậm hơn | Gather/Apply Transform và scheduling nhiều | Đo bridge/Complete, giảm số GO views hoặc giữ GO thuần |
| Job safety exception khi đọc NativeArray | Main thread truy cập trước `Complete` | Hoàn tất dependency trước khi đọc |
| Crash khi tắt scene hoặc Domain Reload | `Dispose` khi job còn chạy / cleanup thiếu | Complete trước Dispose, rõ owner |
| Vị trí marker bị giật/nhảy | Job và Animator/Physics cùng ghi Transform | Quy định một nguồn sự thật và đúng update phase |
| Player camera trễ một frame | Camera follow chạy trước bridge LateUpdate | Đặt execution order hoặc sự kiện after-sync |
| Burst không compile | Dùng managed class/string/UnityEngine.Object trong job | Dữ liệu unmanaged/NativeArray, tách API main thread |
| Native memory tăng dần | Mỗi frame new NativeArray, không Dispose | Buffer Persistent theo scope, reuse/Dispose |
| ECS World mất nhưng HUD vẫn đọc EntityQuery | Query/World reference stale | Theo dõi world lifecycle, dispose/rebind query |
| Bake xong không thấy entity render | Thiếu Entities Graphics, mesh/rendering setup hoặc SubScene | Kiểm tra baking/Entities Hierarchy và pipeline |
| Đưa Animator đặc biệt sang ECS mà animation mất | Cho rằng chuyển GameObject sang Entity bảo toàn mọi API | Xác định feature compatibility, giữ actor đặc biệt ở GO |
| Spawn nhiều ECS entities gây sync spike | Structural changes từng entity/frame | Dùng ECB, batch và nhóm sync point |
| ECS và GO physics không va chạm | Hai physics worlds/pipelines khác nhau | Chọn owner physics, xây proxy/bridge nếu cần |
| Save load sai actor | Lưu Unity `Entity`/`GetInstanceID` | Dùng persistent gameplay ID và mapping khi restore |
| HUD tạo một GameObject proxy/Entity | Thiết kế bridge quá chi tiết | Chỉ gửi summary/event cần thiết |
| Benchmark C không render nhưng A/B render | Workload khác, FPS không so được | Tách compute-only vs end-to-end |
| Chuyển tất cả sang ECS rồi khó bảo trì | Thiếu yêu cầu hiệu năng/đội ngũ chưa sẵn sàng | Di chuyển một vertical slice có profiler và tiêu chí rollback |

## 15. Tổng kết và tài liệu Unity chính thức

**Kiến trúc đúng là kiến trúc ít phức tạp nhất vẫn đạt yêu cầu gameplay và hiệu năng.** Phối hợp GameObject với hệ thống dữ liệu hiệu quả thường bắt đầu theo thứ tự:

1. **Profile gameplay thật** trên thiết bị đích: xác định CPU scripting, physics, rendering, GC hay asset loading là nút thắt.
2. Giữ **GameObject** nơi MonoBehaviour/Animator/Audio/UI/camera và quy trình authoring đang mang lại giá trị.
3. Tách **một phép tính độc lập** ra Jobs/Burst nếu có đủ workload để bù chi phí gather/schedule/Complete/bridge.
4. Chỉ chọn **Entities** cho nhóm dữ liệu đồng nhất quy mô lớn khi lợi ích đo được lớn hơn chi phí baking, debugging và tích hợp.
5. Quy định **một writer, một nguồn sự thật**, cầu nối bằng command/snapshot ở thời điểm rõ ràng.
6. Quản lý vòng đời **NativeContainer, JobHandle, Entity World và scene**; không dùng ID runtime thay persistent ID.
7. So **end-to-end frame time, CPU/GPU, memory và khả năng chơi**, không chỉ thời gian của riêng Job.

### Tài liệu Unity chính thức

- [Unity 6 — Create and run a job](https://docs.unity.com/en-us/engine/6000.6/manual/scripting/programming-distribute-work-threads/job-system/creating-jobs)
- [Unity 6 — IJobParallelFor](https://docs.unity.com/en-us/engine/6000.0/script-reference/unity/jobs/ijobparallelfor)
- [Unity 6 — Job dependencies](https://docs.unity.cn/6000.0/Documentation/Manual/job-system-job-dependencies.html)
- [Unity 6 — Thread-safe native containers](https://docs.unity.cn/Documentation/Manual/job-system-native-container.html)
- [Unity Burst — C# type support](https://docs.unity.cn/Packages/com.unity.burst@1.8/manual/csharp-type-support.html)
- [Unity Entities 1.4 — Package overview](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/index.html)
- [Unity Entities 1.4 — Convert data with baking](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/conversion-intro.html)
- [Unity Entities 1.4 — IJobEntity](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/iterating-data-ijobentity.html)
- [Unity Entities 1.4 — Job scheduling](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/systems-scheduling-jobs.html)
- [Unity Entities 1.4 — Managed components](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/components-managed.html)
- [Unity Entities 1.4 — EntityCommandBuffer](https://docs.unity.cn/Packages/com.unity.entities@1.4/manual/systems-entity-command-buffers.html)
- [Unity Entities Graphics 1.4 — Overview](https://docs.unity.cn/Packages/com.unity.entities.graphics@1.4/manual/overview.html)
