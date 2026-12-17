# Tạo vùng điều hướng và cấu hình NavMesh agent trong Unity

## 1. Mục tiêu và tình huống áp dụng

Trong game Unity 3D, yêu cầu “kẻ địch đuổi theo người chơi mà không lao xuyên tường” có ít nhất ba phần: **xác định mặt nào đi được**, **tìm đường đến mục tiêu** và **điều khiển nhân vật theo đường đó**. Nếu chỉ gọi `transform.position = Vector3.MoveTowards(...)`, địch sẽ đi theo đường thẳng; nó không tự tìm cửa, né hành lang cụt hay chọn lối vòng.

Chương **AI và điều hướng** của module **GAME_UNITY** sử dụng **NavMesh** (navigation mesh) để biểu diễn vùng di chuyển trên bề mặt thế giới. `NavMeshAgent` hỗ trợ tìm đường, di chuyển và tránh các agent/vật cản lân cận trong giới hạn hệ thống navigation. Bài này hướng dẫn tạo NavMesh, cấu hình agent và kiểm tra kết quả trước khi mở rộng sang AI chiến đấu.

Sau bài học, bạn có thể:

- Phân biệt `NavMeshSurface` (xây dữ liệu điều hướng), `NavMeshAgent` (sử dụng dữ liệu), `NavMeshObstacle` (vật cản động), `NavMeshModifier` và `NavMeshLink`.
- Tạo một vùng NavMesh từ sàn, tường và các Collider/Mesh trong scene; chọn **Agent Type**, nguồn hình học, layer và area.
- Cấu hình radius, height, speed, acceleration, angular speed, stopping distance và tránh vật cản theo kích thước NPC.
- Gọi `SetDestination`, kiểm tra `isOnNavMesh`, `pathPending`, `pathStatus`, `remainingDistance` và dùng `NavMesh.SamplePosition` đúng mục đích.
- Tìm nguyên nhân vì sao một agent không di chuyển hoặc không đi qua cửa; viết test scene và đánh giá chi phí trên thiết bị đích.

**Phạm vi:** Ví dụ tập trung vào **3D, mặt đất đi bộ** và package **AI Navigation**. Trên Unity 6, package thường là `com.unity.ai.navigation` 2.x; Unity cũ có workflow Navigation/`NavMeshSurface` khác. Tên menu hoặc thuộc tính Editor có thể đổi theo phiên bản; tham khảo tài liệu đúng phiên bản đang dùng trước khi triển khai cho dự án thực tế.

## 2. NavMesh hoạt động như thế nào?

NavMesh là một tập các đa giác đại diện cho **những vị trí mà một loại agent có thể đứng/đi**; nó không phải bản sao trực tiếp của sàn và cũng không phải Collider dùng để giải quyết va chạm vật lý.

```text
Scene: Floor + Walls + Doorway + Stairs
                    │  thu thập hình học / agent settings
                    ▼
              NavMeshSurface
                    │  Build / Bake
                    ▼
       NavMesh polygons (walkable areas)
                    │
        NavMeshAgent + destination
                    │  pathfinding / steering
                    ▼
          NPC di chuyển theo đường
```

| Thành phần | Trách nhiệm | Có thể thay thế cho gì? |
| --- | --- | --- |
| **NavMeshSurface** | Thu thập hình học được chọn và xây NavMesh cho một **Agent Type** | Không tự sinh NPC hoặc xử lý AI |
| **Agent Type** | Các giới hạn kích thước/khả năng khi bake, như radius, height, step height, max slope | Không đồng nghĩa tốc độ di chuyển |
| **NavMeshAgent** | Đặt đích, tính đường, steering, di chuyển theo đường và tránh vật cản cục bộ | Không phải motor vật lý có mọi quy tắc gameplay |
| **NavMeshModifier** | Thay đổi cách một GameObject tham gia bake, area hoặc quyền ảnh hưởng Agent Type | Không phải vật cản di động runtime |
| **NavMeshModifierVolume** | Gán area cho một vùng không gian | Không điều khiển agent trực tiếp |
| **NavMeshLink** | Kết nối các vùng NavMesh ngắt nhau: nhảy qua khe, đi cầu, leo bậc đặc biệt | Không tự tạo clip nhảy/animation |
| **NavMeshObstacle** | Vật cản runtime; tùy chọn **Carve** để tạo lỗ trong NavMesh | Không có nghĩa phải bake lại toàn bộ level khi đổi vị trí |

Một agent có thể có Collider và Animator để hiển thị/nhận đòn, nhưng **NavMesh không tự giải quyết va chạm Physics như Rigidbody**. Cần phân chia rõ hệ thống nào sở hữu chuyển động và thông số tránh va chạm. <https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/index.html>

## 3. Cài AI Navigation và dựng scene đầu tiên

### 3.1. Thiết lập package

1. Mở **Window → Package Manager**, tìm **AI Navigation** trong Unity Registry; cài bản tương thích với Unity hiện tại.
2. Tạo scene `NavigationLab.unity`, có một `Plane` hoặc Cube lớn làm sàn (ví dụ từ X = -10 đến 10, Z = -6 đến 6), hai `Cube` làm tường và một chỗ hở làm cửa.
3. Đặt sàn/tường trên layer dành cho hình học navigation (ví dụ `Environment`). Đừng đưa các visual effect, đạn hay bản thân nhân vật vào tập geometry bake.
4. Tạo GameObject `NavigationRoot` và thêm `NavMeshSurface` (namespace `Unity.AI.Navigation`). Tùy phiên bản có menu tạo sẵn `GameObject → AI → NavMesh Surface`.
5. Chọn các thuộc tính `Agent Type`, `Collect Objects`, `Include Layers`, `Use Geometry` rồi nhấn **Bake/Build NavMesh** trên component.
6. Trong Scene view, bật hiển thị NavMesh/Navigation để thấy các vùng đi được. Vùng đi được thường được hiển thị bằng màu phủ; **không dựa chỉ vào màu để kết luận đường đi hợp lệ**.

Để điều khiển một NPC, tạo Capsule đặt chân trên bề mặt vừa bake và thêm `NavMeshAgent`. **Agent Type của NavMeshAgent phải tương ứng với Agent Type dùng để bake surface.** Nếu agent vừa spawn ngoài vùng NavMesh, việc gọi `SetDestination` có thể thất bại hoặc báo agent chưa nằm trên NavMesh.

### 3.2. Các thuộc tính quan trọng của NavMeshSurface

| Thuộc tính | Ý nghĩa | Lựa chọn thực hành |
| --- | --- | --- |
| **Agent Type** | NavMesh được bake cho loại agent có hình học đi lại riêng | Chọn Human/NPC và định nghĩa kích thước ở Navigation settings |
| **Collect Objects** | Chọn tập GameObject cung cấp geometry | `All Game Objects` cho lab; `Current Object Hierarchy` hoặc `Volume` để khoanh vùng level |
| **Include Layers** | Chỉ lấy hình học trên các layer được chọn | Chọn `Environment`, `Ground`; loại layer `Enemy`, `VFX` |
| **Use Geometry** | Sử dụng Render Meshes hoặc Physics Colliders | Chọn cái phản ánh hình học đi lại đáng tin cậy nhất |
| **Default Area** | Loại area mặc định cho phần geometry được bake | Thường `Walkable` |
| **Override Voxel Size** | Điều chỉnh mức chi tiết lấy mẫu hình học | Chỉ giảm khi cửa/hành lang nhỏ bị mất; đo chi phí bake và kích thước dữ liệu |
| **Override Tile Size** | Điều chỉnh kích cỡ phân vùng bake | Giữ mặc định khi chưa có nhu cầu đo đạc |
| **Build NavMesh** | Tạo dữ liệu NavMesh và lưu tham chiếu data | Bake lại sau thay đổi geometry/thiết lập làm ảnh hưởng kết quả |

Trong các phiên bản mới, lựa chọn `Collect Objects` có thể gồm **All Game Objects**, **Volume**, **Current Object Hierarchy** và **NavMeshModifier Component Only**. Khi dùng **Volume**, kiểm tra vị trí/tỷ lệ vùng bao; geometry ở ngoài thể tích có thể không được thu thập như mong muốn. Chọn **Current Object Hierarchy** nếu level đã có một hierarchy riêng cho phần sàn/tường.

**Render Meshes hay Physics Colliders?** Một MeshRenderer chi tiết có thể chứa nhiều mảng tam giác không cần thiết; một BoxCollider đơn giản có thể cho vùng bake dễ kiểm soát hơn. Ngược lại, nếu Collider cố ý xấp xỉ quá thô, NavMesh dựa trên Collider sẽ không phản ánh lối đi thật. Hãy thống nhất nguồn geometry và dùng visual overlay để đánh giá kết quả sau bake.

## 4. Agent Type: kích thước quyết định lối nào đi được

Khi build NavMesh, Unity cần biết agent có “thân” rộng/cao và có thể vượt bậc hoặc dốc tới mức nào. Trong **Window → AI → Navigation → Agents** (đường dẫn thay đổi theo Editor), cấu hình các thông số Agent Type.

| Thông số Agent Type khi bake | Ý nghĩa | Nếu cấu hình sai |
| --- | --- | --- |
| **Radius** | Bán kính thân lý tưởng trên mặt phẳng ngang; vùng gần vật cản phải được chừa khoảng | Radius quá lớn khiến hành lang nhỏ không còn đi được; quá nhỏ có thể dẫn NPC đi sát tường |
| **Height** | Chiều cao cần khoảng trống phía trên | Agent cao không có lối qua cửa thấp |
| **Step Height / Climb** | Chiều cao bậc tối đa có thể bước lên | Bậc thấp không liên thông nếu ngưỡng quá nhỏ |
| **Max Slope** | Độ dốc tối đa có thể đi | Dốc bị loại nếu góc lớn hơn ngưỡng |

Ví dụ, một cửa rộng **1,2 world units** và nhân vật có **radius 0,4** (đường kính khoảng **0,8**) về hình học có dư khoảng **0,4** đơn vị tổng cộng hai bên nếu đi giữa cửa. Tuy nhiên NavMesh còn bị ảnh hưởng bởi voxel resolution, vật thể lân cận, mesh/collider và cách bake; vì vậy **không cam kết** cửa luôn có polygon nối thông chỉ từ phép so sánh kích thước. Với radius 0,65 (đường kính 1,3), cửa rộng 1,2 không phù hợp cho agent đó.

### 4.1. Bake radius khác runtime avoidance radius

Phân biệt:

- **Agent Type Radius**: dùng lúc **bake/NavMesh construction** để chừa vùng đi được tương ứng hình học agent.
- **`NavMeshAgent.radius`**: bán kính agent trong tương tác tránh vật cản/agent **ở runtime**.

Nên giữ chúng **nhất quán với kích thước NPC**. Chỉ tăng `NavMeshAgent.radius` sau bake **không làm NavMesh tự thu hẹp lại** theo bán kính mới. Nếu có zombie lớn và robot nhỏ, tạo **hai Agent Type/Surface** khi thật sự cần các khả năng đi lại khác nhau.

### 4.2. Không dùng một NavMesh cho mọi loài khi kích cỡ khác biệt

Một nhân vật cao 1,8 và một quái vật cao 3,5 có thể không đi chung được qua cửa cao 2,2. Việc tạo Agent Type riêng cho quái lớn giúp bake đường đi phù hợp. Cùng một level có thể có nhiều NavMeshSurface cho những Agent Type khác nhau. Nhưng số surface và tần suất rebuild cũng làm tăng quản lý tài nguyên: dùng chúng khi gameplay cần khác biệt có ý nghĩa, không tự động tạo một surface cho mỗi NPC.

## 5. Cấu hình NavMeshAgent để chuyển động có chủ đích

Thêm `NavMeshAgent` trên root GameObject của NPC. Thông số gợi ý cho nhân vật người kích thước gần 1,8 world units trong một prototype:

| Nhóm | Thuộc tính | Giá trị khởi đầu minh họa | Ý nghĩa |
| --- | --- | --- | --- |
| Agent | **Agent Type** | Loại đã dùng để bake | Chọn NavMesh tương ứng |
| Agent | **Base Offset** | 0 hoặc theo pivot prefab | Chỉnh vị trí mô phỏng so với pivot model |
| Steering | **Speed** | 3,5 units/s | Vận tốc tối đa dọc đường |
| Steering | **Angular Speed** | 360°/s | Giới hạn tốc độ quay của hướng agent |
| Steering | **Acceleration** | 8 units/s² | Mức tăng/giảm vận tốc tối đa |
| Steering | **Stopping Distance** | 0,5 units | Khoảng cách chấp nhận được khi dừng gần đích |
| Steering | **Auto Braking** | On cho đuổi mục tiêu, cân nhắc Off cho patrol liên tục | Cách giảm tốc gần điểm đích |
| Avoidance | **Radius / Height** | Tương ứng kích thước NPC | Đặc tính tránh vật cản và độ cao mô phỏng |
| Avoidance | **Quality** | Medium ban đầu | Cân bằng tránh agent và CPU |
| Avoidance | **Priority** | 50 (ví dụ) | Số nhỏ hơn biểu thị mức ưu tiên tránh cao hơn |
| Path Finding | **Area Mask** | Các area được phép đi | Lọc area agent có thể sử dụng |

Giá trị trên là **điểm bắt đầu để thử**, không phải bộ thông số tiêu chuẩn. Nếu nhân vật thường rung/lắc khi đến đích, xem xét `stoppingDistance`, mục tiêu cập nhật quá thường xuyên, kích thước hành lang, animation và obstacle avoidance. Đừng chỉ tăng tốc độ lên cao để “sửa” agent mắc kẹt.

### 5.1. Speed, Acceleration và Stopping Distance không phải cùng một tham số

- `speed` là mức vận tốc tối đa khi agent chạy dọc path, **không** cam kết agent luôn chạy ở đúng vận tốc ấy.
- `acceleration` giới hạn tốc độ tăng vận tốc. Agent vẫn có thể tăng tốc chậm dù `speed` cao.
- `angularSpeed` điều chỉnh tốc độ quay hướng, giúp tránh quay giật khi đổi góc.
- `stoppingDistance` cho phép dừng trong một vùng gần đích, thay vì cố tiếp xúc đúng một tọa độ; hữu ích cho NPC phải dừng trước mặt người chơi để tấn công.
- `autoBraking` giúp giảm tốc gần waypoint. Với patrol liên tục, tắt auto braking ở một số hệ thống có thể giảm việc dừng ở từng waypoint.

**Tránh vật cản cục bộ không thay thế tìm đường:** local avoidance chủ yếu xử lý va chạm lân cận, còn pathfinding quyết định đi qua hành lang nào. Một đám đông agent có thể tắc trong khe hẹp dù từng agent đều tìm được đường; đó là bài toán crowd/level design khác với việc NavMesh có tồn tại.

## 6. Di chuyển tới điểm đích bằng C#

### 6.1. Một lệnh SetDestination không đảm bảo đã có đường

`NavMeshAgent.SetDestination(worldPosition)` yêu cầu agent tính hoặc cập nhật path tới vị trí world. Giá trị `true` trả về nghĩa là **yêu cầu đã được chấp nhận**, không phải “đã đến nơi” hay “tìm được đường hoàn chỉnh”. Việc tính đường có thể kéo dài qua vài frame: trong lúc đó `pathPending` có thể là `true`.

Ba trạng thái path thường cần phân biệt:

- `NavMeshPathStatus.PathComplete`: có đường hoàn chỉnh tới đích được chỉ định/đích hợp lệ đã được xử lý.
- `NavMeshPathStatus.PathPartial`: chỉ đi được một phần, không tới đúng đích yêu cầu.
- `NavMeshPathStatus.PathInvalid`: không có đường hợp lệ tại thời điểm kiểm tra.

Trước khi gọi API di chuyển, nên xác nhận component `enabled`, GameObject đang hoạt động và `agent.isOnNavMesh`. Đừng coi một Transform gần màu xanh NavMesh ở Scene view là đủ chứng minh agent đã được gắn vào dữ liệu điều hướng.

### 6.2. NavMeshTargetFollower.cs — ví dụ NPC đuổi mục tiêu

Script dưới đây:

1. Chỉ yêu cầu đường mới theo chu kỳ (mặc định 0,35 giây), khi mục tiêu đã dịch đủ xa.
2. Dùng `NavMesh.SamplePosition` với **NavMeshQueryFilter** đúng `agentTypeID` và `areaMask` để chiếu vị trí mục tiêu gần mặt NavMesh.
3. Không gọi `SetDestination` khi agent chưa đứng trên NavMesh.
4. Phân biệt kết quả `SetDestination` và kết quả tính path; cho phép hệ thống khác đọc trạng thái tới nơi.

Tạo `NavMeshTargetFollower.cs`:

```csharp
using UnityEngine;
using UnityEngine.AI;

namespace MiniRunner.Navigation
{
    [RequireComponent(typeof(NavMeshAgent))]
    public sealed class NavMeshTargetFollower : MonoBehaviour
    {
        [SerializeField] private Transform _target;
        [SerializeField, Min(0.05f)]
        private float _repathInterval = 0.35f;
        [SerializeField, Min(0f)]
        private float _targetMoveThreshold = 0.4f;
        [SerializeField, Min(0.1f)]
        private float _targetSampleDistance = 1.0f;
        [SerializeField, Min(0f)]
        private float _arrivalTolerance = 0.15f;

        private NavMeshAgent _agent;
        private float _nextRepathTime;
        private Vector3 _lastTargetPosition;
        private bool _hasRequestedPath;

        public bool HasArrived
        {
            get
            {
                if (_agent == null || !_agent.isOnNavMesh ||
                    !_hasRequestedPath || _agent.pathPending ||
                    _agent.pathStatus != NavMeshPathStatus.PathComplete)
                {
                    return false;
                }

                float distance = _agent.remainingDistance;
                return !float.IsInfinity(distance) &&
                    distance <= _agent.stoppingDistance +
                                _arrivalTolerance &&
                    (!_agent.hasPath ||
                     _agent.velocity.sqrMagnitude <= 0.01f);
            }
        }

        private void Awake()
        {
            _agent = GetComponent<NavMeshAgent>();
        }

        private void OnEnable()
        {
            _nextRepathTime = 0f;
            _hasRequestedPath = false;
        }

        private void Update()
        {
            if (_target == null || _agent == null ||
                !_agent.enabled || !_agent.isOnNavMesh ||
                Time.time < _nextRepathTime)
            {
                return;
            }

            _nextRepathTime = Time.time + _repathInterval;

            Vector3 targetWorldPosition = _target.position;
            float thresholdSq =
                _targetMoveThreshold * _targetMoveThreshold;

            if (_hasRequestedPath &&
                (targetWorldPosition - _lastTargetPosition)
                    .sqrMagnitude < thresholdSq)
            {
                return;
            }

            var filter = new NavMeshQueryFilter
            {
                agentTypeID = _agent.agentTypeID,
                areaMask = _agent.areaMask
            };

            if (!NavMesh.SamplePosition(
                targetWorldPosition, out NavMeshHit navHit,
                _targetSampleDistance, filter))
            {
                // Mục tiêu không có điểm NavMesh phù hợp ở gần.
                // Chờ chu kỳ sau; không yêu cầu đường tới tọa độ mù.
                return;
            }

            if (_agent.SetDestination(navHit.position))
            {
                _lastTargetPosition = targetWorldPosition;
                _hasRequestedPath = true;
            }
        }

        public void SetTarget(Transform newTarget)
        {
            _target = newTarget;
            _hasRequestedPath = false;
            _nextRepathTime = 0f;
        }
    }
}
```

Gắn script lên một GameObject có `NavMeshAgent`, kéo Transform của Player vào `_target`. Khi Player chạy, agent sẽ cập nhật đích khi vị trí mục tiêu thay đổi đáng kể; nếu Player đứng yên, script không yêu cầu path lại mỗi frame. Để phản ứng với **cửa đóng hoặc NavMesh thay đổi mà mục tiêu đứng yên**, hệ thống thực tế cần bổ sung trigger repath khi đường trở nên stale/blocked hoặc có sự kiện thay đổi điều hướng; ví dụ trên cố ý đơn giản cho bài học đầu.

### 6.3. Lưu ý quan trọng khi dùng SamplePosition

`NavMesh.SamplePosition` tìm **điểm NavMesh gần vị trí yêu cầu**, không kiểm tra **đường có thể tới được** từ vị trí agent. Nếu mục tiêu ở tầng trên, điểm “gần nhất” theo không gian 3D đôi khi là mặt sàn khác với ý định gameplay. Dùng khoảng sample nhỏ, kiểm tra chênh cao và **xác minh path** nếu game có nhiều tầng.

Sau khi yêu cầu đích, phân biệt:

```csharp
if (agent.isOnNavMesh && !agent.pathPending)
{
    if (agent.pathStatus == NavMeshPathStatus.PathComplete)
    {
        // Có thể xét remainingDistance và vận tốc để quyết định đã tới nơi.
    }
    else if (agent.pathStatus == NavMeshPathStatus.PathPartial)
    {
        // Không tới đích; cần fallback như đổi vị trí mục tiêu.
    }
    else
    {
        // PathInvalid: kiểm tra NavMesh/Agent Type/AreaMask.
    }
}
```

**Tới gần không đồng nghĩa tới đúng điểm:** với `stoppingDistance = 0.5`, NPC có thể dừng cách đích khoảng 0,5 đơn vị. `remainingDistance` đôi lúc ở trạng thái chưa biết (giá trị vô cực), và một path partial có thể kết thúc rất gần người chơi nhưng vẫn không giải quyết được hành động mong muốn. Gameplay cần chính sách rõ cho “tấn công được”, “không với tới được” và “đợi tính đường”.

## 7. Area và vùng đi lại đặc biệt

Không phải mọi polygon NavMesh có chi phí di chuyển giống nhau. Một bề mặt `Walkable` bình thường có thể được phép đi, nhưng `Mud` hoặc `Water` nên có chi phí lớn hơn, khiến AI ưu tiên đường vòng.

### 7.1. Ba khái niệm cần tách

- **Area Type**: nhãn gán cho vùng NavMesh, ví dụ `Walkable`, `Not Walkable`, `Mud`.
- **Area Cost**: trọng số tìm đường, thường tối thiểu 1; đường đi qua khu vực có cost cao được coi là tốn kém hơn.
- **Area Mask**: tập area mà một agent được phép dùng; area bị loại khỏi mask không được coi là điểm đi lại hợp lệ cho agent ấy.

Ví dụ một đoạn đường **10 đơn vị** qua bùn với cost **3** có chi phí đường xấp xỉ **30**; đoạn đường khô dài **20 đơn vị** với cost **1** có chi phí khoảng **20**, nên thuật toán có xu hướng chọn đường khô nếu có path phù hợp. Đây là ví dụ giản lược để hiểu trọng số, **không phải mô hình thời gian thực hoặc bảo đảm mọi kết quả A***.

### 7.2. NavMeshModifier và NavMeshModifierVolume

- Dùng `NavMeshModifier` trên GameObject (hoặc áp dụng cho các child) để quyết định nó đóng góp vào bake như thế nào, có override area hay không và ảnh hưởng Agent Type nào.
- Dùng `NavMeshModifierVolume` để đặt một **hộp thể tích** lên vùng cần gán area, ví dụ một vệt bùn ngang qua sàn.
- Sau khi thay đổi modifier làm ảnh hưởng dữ liệu NavMesh **đã bake**, cần build/update NavMesh lại theo workflow. Chỉ sửa component trong runtime không có nghĩa dữ liệu đã bake tự thay đổi tức thì.

Đặt thêm area `Mud` trong Navigation settings, gắn `NavMeshModifierVolume` cho vùng bùn và bake lại. Với agent đi trên bùn nhưng muốn né bùn, có thể tăng cost theo agent:

```csharp
using UnityEngine;
using UnityEngine.AI;

public sealed class MudAreaCost : MonoBehaviour
{
    [SerializeField] private NavMeshAgent _agent;
    [SerializeField, Min(1f)] private float _mudCost = 3f;

    private void Start()
    {
        if (_agent == null) return;

        int mudArea = NavMesh.GetAreaFromName("Mud");
        if (mudArea < 0)
        {
            Debug.LogWarning("Chưa tạo NavMesh Area tên Mud.", this);
            return;
        }

        _agent.SetAreaCost(mudArea, _mudCost);
    }
}
```

Nếu area bị loại khỏi `agent.areaMask` thì tăng cost không làm agent đi vào area đó. `NavMeshModifierVolume` thay đổi nhãn/chi phí đường, **không trực tiếp làm NPC chạy chậm đi khi chân chạm bùn**; nếu thiết kế yêu cầu giảm vận tốc thực tế, phải có logic gameplay riêng nhận biết area hoặc trigger phù hợp.

## 8. Kết nối vùng bị tách: NavMeshLink

NavMesh build từ mặt sàn thường không tự tạo đường qua **khe vực**, hai bờ cầu tách nhau, cửa dịch chuyển hoặc chỗ nhảy cần động tác đặc biệt. `NavMeshLink` có thể tạo cạnh kết nối giữa hai vùng NavMesh.

Các bước:

1. Tạo hai platform có NavMesh đi được nhưng **không liên thông**.
2. Thêm GameObject `GapLink`, gắn `NavMeshLink` từ package AI Navigation.
3. Đặt **Start Point** và **End Point** lên vị trí phù hợp của hai đầu, chọn **Agent Type** và area/chi phí nếu cần; bật **Bidirectional** nếu đường đi được hai chiều.
4. Kiểm tra hai đầu thực sự kết nối với NavMesh và link đang active. Dùng Scene view/gizmos để xác nhận.
5. Khi NPC đi qua, xác định animation/cơ chế di chuyển qua link. Nếu tắt tự traverse link của agent, code phải điều khiển bước vượt link và gọi `CompleteOffMeshLink()` sau khi hoàn tất theo API và logic đang dùng.

**Link cung cấp tính liên thông, không tự biết luật nhảy.** Với một khe rộng 3 đơn vị, không nên tạo link cho một NPC không có khả năng vượt qua. Có thể phân biệt link theo Agent Type và Area Mask để ngăn những loại NPC không có năng lực đi đường đó.

Ở các phiên bản AI Navigation mới, nên ưu tiên component `NavMeshLink` đi kèm package; các hướng dẫn `OffMeshLink` cũ có thể khác cách cấu hình và đang được thay thế trong nhiều workflow.

## 9. Vật cản di động: NavMeshObstacle và carving

Vật cản tĩnh như tường **nên đóng góp vào NavMesh bake**. Vật cản động như thùng hàng di chuyển hoặc cửa đóng/mở cần chính sách khác.

| Trường hợp | Cách triển khai gợi ý | Điểm cần chú ý |
| --- | --- | --- |
| Tường/cột không bao giờ đổi vị trí | Geometry trên NavMeshSurface rồi bake | Không cần NavMeshObstacle trên từng mảnh |
| Thùng hàng tạm thời chắn đường | `NavMeshObstacle` | Obstacle avoidance có thể hướng agent tránh cục bộ |
| Cửa đóng thời gian dài, cần tìm đường vòng | `NavMeshObstacle` với **Carve** nếu phù hợp | Tạo “lỗ” trong NavMesh theo trạng thái obstacle |
| Level đổi địa hình lớn | Cập nhật/rebuild dữ liệu `NavMeshSurface` theo quy trình | Có chi phí CPU/bộ nhớ; không rebake toàn scene mỗi frame |
| Một NPC di chuyển | `NavMeshAgent` cho NPC | Tránh gắn thêm NavMeshObstacle hoạt động đồng thời trên cùng root trong tình huống bình thường |

Khi bật `Carve`, NavMeshObstacle có thể tạo một vùng không đi được trong NavMesh. Các tùy chọn như **Move Threshold**, **Time To Stationary** và **Carve Only Stationary** điều chỉnh lúc nào lỗ được cập nhật. Vì cập nhật navigation có độ trễ, không giả định đóng cửa xong thì mọi agent ngay lập tức tìm ra đường mới **trong cùng một frame**.

Đối với cửa, hãy quyết định game cho phép mở cửa hay bắt buộc đi vòng. Nếu có animation cửa mở dần, collider, NavMeshObstacle và logic traversal phải chuyển trạng thái nhất quán để tránh agent “nghĩ là đi được” nhưng Physics lại chặn.

## 10. Kết hợp NavMeshAgent với Animator và Rigidbody

### 10.1. Ai sở hữu Transform của NPC?

Theo thiết lập thông thường, `NavMeshAgent` cập nhật vị trí/hướng của Transform. Nếu đồng thời `Rigidbody` dynamic, root motion trong Animator và một script tự đặt `transform.position` cũng ghi vào cùng Transform, chúng có thể **tranh quyền điều khiển**, gây rung, teleport nhỏ hoặc đi lệch path.

Cách đơn giản cho NPC nguyên mẫu:

- Để `NavMeshAgent.updatePosition = true`, `updateRotation = true`; agent điều khiển chuyển động.
- Dùng Animator **chỉ thể hiện vận tốc**, không để root motion điều khiển vị trí root cùng lúc.
- Nếu cần Rigidbody cho trigger/physics contact, ưu tiên cấu hình **kinematic** phù hợp; không mặc định agent đã thay thế mọi tính toán vật lý.

Ví dụ cập nhật tham số Blend Tree:

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class AgentLocomotionVisual : MonoBehaviour
{
    [SerializeField] private Animator _animator;
    private NavMeshAgent _agent;
    private static readonly int SpeedHash =
        Animator.StringToHash("Speed");

    private void Awake()
    {
        _agent = GetComponent<NavMeshAgent>();
    }

    private void Update()
    {
        if (_animator != null && _agent.isOnNavMesh)
        {
            _animator.SetFloat(
                SpeedHash, _agent.velocity.magnitude);
        }
    }
}
```

Trong Animator Controller tạo tham số `Speed` kiểu float và dùng Blend Tree/transition thích hợp. Nếu muốn animation root motion **làm nguồn dịch chuyển chính**, bạn cần thiết kế đồng bộ `agent.nextPosition`, root motion và delta vị trí một cách chủ động; **đừng chỉ tắt updatePosition mà vẫn mong agent tự đẩy Transform**.

### 10.2. Spawn, teleport và pause

Agent phải nằm trên NavMesh phù hợp trước khi đặt đích. Khi spawn, nên chọn vị trí NavMesh hợp lệ (có thể dùng `NavMesh.SamplePosition` với filter đúng Agent Type); với NPC đã hoạt động, khi cần dịch chuyển tức thời trong hệ navigation, cân nhắc `agent.Warp(position)` và kiểm tra giá trị trả về. Đừng tùy tiện đặt `transform.position` xuyên địa hình rồi chờ agent tự phục hồi.

Để tạm dừng agent đang di chuyển, có thể dùng `agent.isStopped = true`; đặt `false` để tiếp tục theo đường đã có nếu đường vẫn hợp lệ. Điều này khác với `ResetPath()`, vốn xóa đường hiện tại. Nếu toàn game pause bằng `Time.timeScale = 0`, còn phải kiểm tra animation, AI state và code tự chạy theo unscaled time theo chính sách pause.

## 11. Chẩn đoán: có màu NavMesh nhưng NPC không chạy

Khi gặp lỗi, kiểm tra theo **thứ tự từ dữ liệu đến hành vi**:

1. **NavMesh có được bake chưa?** Surface có NavMeshData, Scene view thấy vùng phù hợp không?
2. **Agent có đặt đúng mặt không?** Kiểm tra `agent.isOnNavMesh`, vị trí pivot và Base Offset.
3. **Agent Type khớp chưa?** Surface và Agent cùng loại hình học?
4. **Area Mask phù hợp chưa?** Đường đi có bị giới hạn bởi `Not Walkable`, vùng custom hoặc link không?
5. **Đích hợp lệ và reachable?** Kiểm tra `SamplePosition`, `pathPending`, `pathStatus`, `hasPath`, `remainingDistance`.
6. **Có vật cản động không?** Xem carving/door và thời điểm cập nhật navigation.
7. **Có script khác đang đổi Transform không?** Kiểm tra Rigidbody, Animator root motion, movement script, parent hierarchy và object pooling.
8. **Đồ họa có đúng không?** Agent có thể di chuyển hợp lệ nhưng mesh nhân vật lơ lửng do Base Offset, pivot hoặc clip không đúng.

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `SetDestination` không hoạt động | Agent chưa trên NavMesh hoặc bị disable | Xác minh `isOnNavMesh`, spawn đúng vùng, đúng Agent Type |
| NavMesh không phủ sàn | Sàn bị loại bởi Include Layers/Collect Objects hoặc Use Geometry không phù hợp | Kiểm tra surface, geometry collection rồi bake lại |
| NavMesh bị đứt ở cửa hẹp | Radius quá lớn, voxel/bake resolution hoặc collider cửa không đúng | Chỉnh hình học/Agent Type, kiểm tra resolution và rebake |
| NPC đứng lại ở chân cầu/dốc | Step height, max slope, khoảng nối polygon hoặc link thiếu | Điều chỉnh build settings và NavMeshLink |
| Agent báo path partial | Mục tiêu ở đảo NavMesh khác, area mask chặn hoặc cửa đóng | Kiểm tra liên thông và trạng thái vật cản |
| Agent lắc khi đến nơi | Stopping Distance nhỏ, đặt đích quá thường xuyên, hai script sở hữu chuyển động | Điều chỉnh khoảng dừng/repath, thống nhất movement owner |
| Agent đi xuyên vật thể đang di chuyển | Chưa có policy vật cản động, collider/navmesh không đồng bộ | NavMeshObstacle/local avoidance, kiểm tra Physics riêng |
| Agent vẫn tìm qua cửa đóng | Chưa carve hoặc dữ liệu/path chưa được cập nhật | Kiểm tra obstacle, trạng thái cửa, repath |
| Agent quá chậm dù speed cao | Acceleration thấp, avoidance chật hoặc animation gây ảo giác | Đọc `agent.velocity`, đường đi và thông số tránh vật cản |
| NPC kẹt giữa đám đông | Avoidance cục bộ và giới hạn không gian, không chỉ lỗi bake | Giảm số NPC trong khe, phân luồng/priority, đo avoidance |

Trong Play Mode, có thể chọn NPC và đọc `NavMeshAgent` ở Inspector; đặt log **theo thay đổi trạng thái**, không log mọi frame khi có hàng trăm agent.

## 12. Thực hành: lính gác tuần tra và đuổi mục tiêu

**Scene `GuardPatrolLab`:** tạo một sàn kích thước **20 × 12 world units**, một bức tường chia đôi phòng nhưng có một cửa rộng **1,2 đơn vị**, một góc bùn `Mud` dài **4 đơn vị**, một khe ngắt NavMesh có `NavMeshLink` và một thùng hàng di chuyển giữa phòng. NPC lính gác cao **1,8**, bán kính **0,4**, tốc độ tối đa **3,5 đơn vị/s**.

### 12.1. Yêu cầu thực hành

1. Cài AI Navigation, tạo `NavMeshSurface` thu thập đúng layer sàn/tường. Bake một Agent Type có **radius 0,4**, **height 1,8**, step height và max slope phù hợp scene. Kiểm tra cửa rộng 1,2 có đường liên thông hay không.
2. Tạo `PFB_Guard` có `NavMeshAgent` và `NavMeshTargetFollower`; cấu hình `speed = 3.5`, `acceleration = 8`, `stoppingDistance = 0.5`. Gán mục tiêu là Player đi bộ trong scene.
3. Dùng `NavMeshModifierVolume` gán area `Mud` cho vùng bùn; set cost 3 so với vùng Walkable cơ bản. Đánh giá đường đi có ưu tiên vòng qua bùn khi có đường hợp lệ hay không.
4. Đặt hai platform tách nhau; bổ sung `NavMeshLink`. So sánh path trước và sau khi có link.
5. Thùng di chuyển đóng/mở một lối phụ; thử `NavMeshObstacle` với Carve và tìm tình huống cần yêu cầu path lại.
6. Thay Agent Type radius từ **0,4** lên **0,65**, bake lại rồi quan sát cửa 1,2. Phân biệt thông số khi bake với thay `NavMeshAgent.radius` ở runtime.
7. Khi Player đi ra ngoài vùng NavMesh hoặc lên tầng khác, dùng `SamplePosition` với filter tương ứng và kiểm tra `pathStatus`; không coi vị trí gần nhất là đương nhiên reachable.
8. Thử đổi scene, teleport lính gác, bật/tắt object pool; bảo đảm agent vẫn ở trên NavMesh và không còn trạng thái path cũ.

### 12.2. Tự đối chiếu

- Với cửa rộng 1,2 và agent radius 0,4, đường kính là 0,8 nên **về hình học** còn tổng bề rộng dư 0,4; tuy nhiên NavMesh bake vẫn phải xác nhận thực tế.
- Radius 0,65 cho đường kính **1,3**, lớn hơn cửa **1,2**; NPC cỡ đó không nên được phép đi qua.
- Lệnh `SetDestination` được chấp nhận không có nghĩa đường đã hoàn chỉnh; cần chờ `pathPending` hết và kiểm tra `PathComplete`.
- `NavMesh.SamplePosition` chọn một điểm gần trên NavMesh, không tự chứng minh đường từ NPC đến mục tiêu có thể đi hết.
- Cost bùn 3 khiến đường 10 đơn vị qua bùn có chi phí tương đương khoảng 30 đơn vị của Walkable cost 1; đường khô 20 đơn vị thường được ưu tiên nếu mọi điều kiện khác tương đương.
- `NavMeshLink` kết nối vùng, nhưng nếu hành động thật là nhảy thì gameplay/animation phải xử lý việc vượt khe một cách có chủ đích.
- Thay đổi vật cản động có thể yêu cầu **carving và repath**; không cần rebake toàn scene mỗi frame cho một chiếc thùng.

## 13. Kiểm thử và tối ưu trên thiết bị đích

### 13.1. Ma trận kiểm tra

| Ca | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| A | NPC trên NavMesh, đích cùng phòng | `PathComplete`, di chuyển và dừng trong stopping distance |
| B | NPC spawn ngoài NavMesh | Không spam lỗi SetDestination; xử lý spawn/sample hợp lệ |
| C | Cửa hẹp dần | Surface/Agent Type quyết định khi nào hai vùng không còn liên thông |
| D | Đích nằm trên đảo NavMesh khác | `PathPartial` hoặc `PathInvalid` theo trường hợp; AI có fallback |
| E | Bật/tắt NavMeshLink | Đường đi thay đổi theo kết nối hiện có |
| F | Đóng cửa bằng NavMeshObstacle Carve | Đường mới tránh qua cửa sau khi hệ navigation cập nhật |
| G | Đổi area Mud cost | Path thay đổi nếu có lựa chọn với tổng chi phí khác |
| H | 20–100 agent trong lối hẹp | Quan sát tắc nghẽn, avoidance quality và CPU |
| I | Teleport/respawn agent | Agent trở lại vị trí hợp lệ, không trôi/hỏng path |
| J | Animation root motion và movement script cùng chạy | Phát hiện tranh quyền Transform, chuyển về một owner rõ ràng |

### 13.2. Những chi phí nên đo

- **Bake geometry/voxel size:** độ phân giải quá chi tiết tăng chi phí xây NavMesh và dữ liệu; quá thô có thể xóa lối đi nhỏ.
- **Đổi destination quá thường xuyên:** yêu cầu path liên tiếp cho nhiều agent gây tải pathfinding; cân nhắc cập nhật có chu kỳ hoặc theo mức thay đổi đích, đồng thời phản ứng event quan trọng.
- **Obstacle carving/rebuild runtime:** nhiều obstacle dịch chuyển liên tục làm tăng cập nhật; giới hạn phạm vi và dùng policy stationary phù hợp.
- **Local avoidance:** số agent ở vùng hẹp và quality cao có thể tăng chi phí CPU; profile các tình huống đông NPC.
- **Animation/Physics:** ngay cả pathfinding không nặng, Animator, Rigidbody, skinning và vật lý cũng có thể tạo bottleneck.

Đo bằng **Unity Profiler** trên build và thiết bị mục tiêu. So sánh ít nhất scene trống, cảnh NPC chạy trên đường mở, cảnh hành lang đông và cảnh nhiều obstacle đóng/mở. Ghi rõ số agent, thời gian khung hình, CPU navigation/AI, physics và GC Alloc, tránh kết luận chỉ bằng FPS trong Editor.

## 14. Ghi nhớ và tài liệu chính thức

Để NPC đi đúng trong Unity, cần làm theo đúng thứ tự: **xây NavMesh đúng hình học và Agent Type → gán NavMeshAgent phù hợp → yêu cầu đường → xác minh trạng thái path → điều khiển gameplay và animation nhất quán**. NavMesh là **bản đồ nơi đi được**, không phải toàn bộ AI, không tự thay thế Rigidbody hay logic chiến đấu. Với level động, phân biệt **geometry bake**, **NavMeshObstacle Carve** và **NavMeshLink** để thay đổi đường đi mà không tạo chi phí rebuild không cần thiết.

### Tài liệu Unity chính thức

- [AI Navigation — package manual](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/index.html)
- [NavMesh Surface component](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/NavMeshSurface.html)
- [NavMesh Agent component](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/NavMeshAgent.html)
- [NavMesh Modifier component](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/NavMeshModifier.html)
- [NavMesh Modifier Volume](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/NavMeshModifierVolume.html)
- [NavMesh Link component](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/NavMeshLink.html)
- [NavMesh Obstacle component](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/NavMeshObstacle.html)
- [Unity Scripting API — NavMeshAgent.SetDestination](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/ai/navmeshagent/setdestination)
- [Unity Scripting API — NavMesh.SamplePosition](https://docs.unity3d.com/ScriptReference/AI.NavMesh.SamplePosition.html)
