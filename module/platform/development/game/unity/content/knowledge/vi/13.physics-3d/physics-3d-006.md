# Sử dụng raycast, overlap và shape cast để truy vấn không gian trong Unity

## 1. Vấn đề và mục tiêu

Khi phát triển trò chơi **Unity 3D**, ta thường cần trả lời ba câu hỏi khác nhau: “Có vật cản trên đường ngắm?”, “Những kẻ địch nào đang nằm trong vùng nổ?” và “Một nhân vật có kích thước thật có thể đi thêm bao xa trước khi chạm tường?”. Unity cung cấp ba họ truy vấn vật lý phù hợp với các câu hỏi đó: **raycast**, **overlap** và **shape cast**.

Bài thuộc chương **Vật lý 3D** của module `GAME_UNITY`. Các truy vấn này làm việc trên **Collider** trong hệ thống Physics 3D; chúng thường được gọi từ `MonoBehaviour` để kết hợp hành vi C#, GameObject, prefab, gameplay, hiệu ứng và debug scene. Đây là **truy vấn**, không phải lệnh tự di chuyển hoặc tự tạo lực lên vật thể.

Sau bài học, bạn có thể:

- Phân biệt tia, kiểm tra chồng lấn tức thời và quét hình có thể tích.
- Sử dụng `Physics.Raycast`, `OverlapSphere`/`OverlapSphereNonAlloc`, `CheckSphere` và `SphereCast`/`CapsuleCast`/`BoxCast`.
- Hiểu `RaycastHit`, tham số `maxDistance`, `LayerMask`, `QueryTriggerInteraction` và thế nào là world space.
- Xử lý các tình huống dễ sai: tia bắt đầu bên trong collider, hình quét đã chồng lấn ngay từ đầu, nhiều collider cho một mục tiêu, cache kết quả bị đầy.
- Kiểm tra kết quả bằng Gizmos, console, scene thử nghiệm và Profiler; giới hạn chi phí khi dùng nhiều AI hoặc cảm biến.

## 2. Mô hình trực quan và cách chọn truy vấn

```text
Raycast:       O --------->       Một đoạn tia, không có bề dày

Overlap:        (  O  )           Kiểm tra vùng tại vị trí hiện tại

Shape Cast:    (O) =======> (O)   Quét một hình có thể tích dọc đường đi
```

| Câu hỏi cần trả lời | Họ truy vấn | API tiêu biểu | Kết quả |
| --- | --- | --- | --- |
| Đường ngắm theo tia có bị chặn không? | **Raycast** | `Physics.Raycast` | `bool` và có thể có `RaycastHit` |
| Collider nào đang ở trong bán kính 3 m? | **Overlap** | `Physics.OverlapSphere` | Danh sách `Collider` |
| Vùng kiểm tra đang có collider nào không? | **Check/Overlap** | `Physics.CheckSphere`, `CheckBox` | `bool` |
| Một quả cầu bán kính 0,4 m quét về trước đụng gì? | **Shape Cast** | `Physics.SphereCast` | `bool` và `RaycastHit` |
| Một capsule đứng đi về trước có đụng tường không? | **Shape Cast** | `Physics.CapsuleCast` | `bool` và `RaycastHit` |
| Một hộp có kích thước thật quét qua hành lang được không? | **Shape Cast** | `Physics.BoxCast` | `bool` và `RaycastHit` |

**Nguyên tắc:** Raycast kiểm tra theo đường thẳng vô cùng mảnh; overlap kiểm tra một **thể tích tại một thời điểm**; shape cast kiểm tra **thể tích được quét dọc một hướng**. Một phép kiểm tra này không thay thế hoàn toàn phép còn lại.

### 2.1. Các tham số chung

- `origin` / `center`: điểm bắt đầu hoặc tâm hình truy vấn, thường tính bằng **world position**.
- `direction`: vector hướng quét **trong world space**; nên dùng vector có độ dài 1 và bảo đảm không phải `Vector3.zero`.
- `maxDistance`: chiều dài tia hoặc quãng dịch chuyển **tâm hình quét**, tính theo đơn vị world của scene.
- `layerMask`: tập layer collider được phép xét; không phải số thứ tự của một layer đơn lẻ.
- `QueryTriggerInteraction`: chọn có xét Trigger Collider hay không, thay vì luôn lệ thuộc thiết lập toàn cục.
- `RaycastHit`: thông tin va chạm của phép cast, gồm collider, điểm chạm, khoảng cách và pháp tuyến liên quan.

`Physics.*` là API **3D**. Nếu scene dùng `Rigidbody2D`, `BoxCollider2D` hay `CircleCollider2D`, phải sử dụng họ `Physics2D.*` với tham số và kiểu kết quả khác; truy vấn Physics 3D không phát hiện Collider2D.

## 3. Raycast: phát hiện vật thể trên một tia

### 3.1. Cú pháp và cách hiểu kết quả

```csharp
bool found = Physics.Raycast(
    origin,
    direction,
    out RaycastHit hit,
    maxDistance,
    layerMask,
    QueryTriggerInteraction.Ignore);
```

Khi `found == true`, `hit.collider` chỉ collider được tia chạm, `hit.point` là vị trí tiếp xúc trong world, `hit.normal` là hướng pháp tuyến bề mặt và `hit.distance` là khoảng cách dọc tia từ origin tới va chạm. Với overload trả về một `RaycastHit`, kết quả được chọn là **va chạm gần nhất có thể phát hiện theo tiêu chí lọc**.

Trong game bắn súng, hãy phân biệt “tâm camera đang ngắm vào vật gì?” với “viên đạn thực sự bay theo quỹ đạo nào?”. Một tia không có độ dày, không tự giải quyết vận tốc đạn, trọng lực hoặc đạn xuyên vật.

### 3.2. Ví dụ kiểm tra tầm nhìn

Tạo tệp `ForwardRayProbe.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.PhysicsQueries
{
    public sealed class ForwardRayProbe : MonoBehaviour
    {
        [SerializeField] private Transform _rayOrigin;
        [SerializeField] private LayerMask _blockingLayers = ~0;
        [SerializeField, Min(0f)] private float _range = 15f;

        [ContextMenu("Test Forward Ray")]
        public void TestRay()
        {
            if (_rayOrigin == null || _range <= 0f)
            {
                Debug.LogWarning("Thiếu origin hoặc range không hợp lệ.", this);
                return;
            }

            Vector3 origin = _rayOrigin.position;
            Vector3 direction = _rayOrigin.forward;

            bool found = Physics.Raycast(
                origin, direction, out RaycastHit hit,
                _range, _blockingLayers, QueryTriggerInteraction.Ignore);

            if (found)
            {
                Debug.Log(
                    $"Hit {hit.collider.name}, distance={hit.distance:F2}, " +
                    $"point={hit.point}, normal={hit.normal}", this);
            }
            else
            {
                Debug.Log("Không có vật cản trên tia.", this);
            }
        }

        private void OnDrawGizmosSelected()
        {
            if (_rayOrigin == null)
            {
                return;
            }

            Gizmos.color = Color.yellow;
            Vector3 origin = _rayOrigin.position;
            Gizmos.DrawLine(origin, origin + _rayOrigin.forward * _range);
        }
    }
}
```

Trong Play Mode, chọn menu ngữ cảnh **Test Forward Ray** trên component. Trục **+Z local** của `_rayOrigin` (hướng `forward`) là hướng bắn tia, đã được biểu diễn ở world space. `OnDrawGizmosSelected` chỉ vẽ hình minh họa; hình vẽ không tạo collider.

**Hai giới hạn quan trọng:**

1. Tia bắt đầu **ở bên trong một collider** có thể **không phát hiện chính collider đó**. Nếu origin của súng nằm trong collider của nhân vật, đừng giả định raycast tự bỏ qua player một cách an toàn; hãy lọc layer, xác định vị trí origin hợp lý hoặc dùng query bổ sung.
2. Nếu raycast có nhiều vật cản, bản trả về một hit sẽ chỉ cho biết va chạm được chọn gần nhất. Muốn xử lý **tất cả** va chạm, dùng `Physics.RaycastAll` (có cấp phát mảng) hoặc overload ghi kết quả vào buffer như `Physics.RaycastNonAlloc`. **Kết quả nhiều hit không được bảo đảm đã sắp xếp theo khoảng cách**; hãy sắp xếp khi thứ tự thật sự quan trọng.

## 4. Overlap và Check: tìm đối tượng trong một vùng

### 4.1. Overlap trả về Collider, không phải RaycastHit

Ví dụ vùng nổ hình cầu tâm `explosionPosition` và bán kính 3:

```csharp
Collider[] nearby = Physics.OverlapSphere(
    explosionPosition, 3f, enemyLayers,
    QueryTriggerInteraction.Ignore);

foreach (Collider collider in nearby)
{
    // Xác định đối tượng gameplay và áp dụng tác động theo luật game.
}
```

`OverlapSphere` kiểm tra những collider tiếp xúc hoặc nằm trong thể tích truy vấn **tại vị trí hiện tại**. Nó không quét quỹ đạo, không trả điểm chạm theo hướng và không tự gọi `OnCollisionEnter`, `OnTriggerEnter` hoặc gây damage.

Nếu chỉ cần câu trả lời **có/không**, `Physics.CheckSphere` có thể phù hợp hơn:

```csharp
bool occupied = Physics.CheckSphere(
    spawnWorldPoint, spawnRadius,
    obstacleLayers, QueryTriggerInteraction.Ignore);

if (!occupied)
{
    // Có thể tiếp tục kiểm tra các điều kiện spawn khác.
}
```

Họ `CheckBox`/`CheckCapsule` cung cấp truy vấn tương tự cho các thể tích khác. Kết quả check **không** nói cụ thể collider nào; nếu cần danh sách, dùng overlap.

### 4.2. Tránh cấp phát mảng mới mỗi lần quét

`Physics.OverlapSphere` trả về mảng collider nên có thể tạo allocation khi được gọi liên tục. Với một cảm biến AI chạy thường xuyên, cân nhắc `Physics.OverlapSphereNonAlloc` và **buffer tái sử dụng**.

Tạo tệp `AreaOverlapProbe.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.PhysicsQueries
{
    public sealed class AreaOverlapProbe : MonoBehaviour
    {
        [SerializeField, Min(0.01f)] private float _radius = 3f;
        [SerializeField] private LayerMask _targetLayers;

        // Cấp phát một lần cho mỗi instance; không tạo array mỗi lần quét.
        private readonly Collider[] _results = new Collider[32];

        [ContextMenu("Scan Overlap")]
        public void Scan()
        {
            int count = Physics.OverlapSphereNonAlloc(
                transform.position, _radius, _results,
                _targetLayers, QueryTriggerInteraction.Ignore);

            for (int i = 0; i < count; i++)
            {
                Collider candidate = _results[i];
                if (candidate == null ||
                    candidate.transform.IsChildOf(transform))
                {
                    continue;
                }

                Debug.Log("Trong vùng: " + candidate.name, candidate);
            }

            if (count == _results.Length)
            {
                Debug.LogWarning(
                    "Buffer đã đầy; có thể chưa ghi hết collider.", this);
            }
        }

        private void OnDrawGizmosSelected()
        {
            Gizmos.color = Color.cyan;
            Gizmos.DrawWireSphere(transform.position, _radius);
        }
    }
}
```

**Đọc đúng kết quả:**

- `count` là số collider đã ghi vào buffer, **không vượt quá kích thước buffer**. Khi `count == _results.Length`, không thể biết chắc có còn collider bị bỏ sót hay không.
- Chỉ đọc `_results[0]` đến `_results[count - 1]`. Các vị trí ngoài khoảng này có thể vẫn giữ giá trị từ lần quét trước.
- Một nhân vật có **nhiều collider con** có thể xuất hiện nhiều lần. Nếu một phép nổ chỉ gây sát thương **một lần cho mỗi nhân vật**, hãy quy collider về một identity gameplay phù hợp (ví dụ component Health ở root) rồi loại trùng trước khi xử lý.
- Không dựa vào thứ tự của mảng để chọn “kẻ địch gần nhất”; cần tính khoảng cách, lọc điều kiện và chọn có chủ đích.
- Trong những trường hợp yêu cầu kiểm tra hình học chính xác, đặc biệt với mesh phức tạp, hãy kiểm tra thêm khoảng cách/hình học thực tế khi cần; kết quả overlap không nên bị hiểu là một bản đồ điểm tiếp xúc chi tiết.

## 5. Shape cast: quét thể tích dọc đường di chuyển

Raycast có thể bỏ sót vật cản sát bên đường thẳng trung tâm. Khi muốn kiểm tra **một hình có bề dày** trước khi di chuyển, dùng shape cast.

### 5.1. SphereCast — tia có bán kính

```csharp
bool blocked = Physics.SphereCast(
    originWorld, 0.4f, directionWorld,
    out RaycastHit hit, 5f,
    obstacleLayers, QueryTriggerInteraction.Ignore);
```

Ý nghĩa: quét một hình cầu **bán kính 0,4 đơn vị** từ tâm `originWorld` theo `directionWorld` tối đa **5 đơn vị quãng di chuyển tâm**. Dùng cho camera tránh đâm xuyên tường, sensor phía trước hoặc kiểm tra không gian cho vật có kích thước gần hình cầu.

**Điểm dễ bỏ sót:** `SphereCast` không phát hiện các collider **đã chồng lấn với hình cầu tại vị trí bắt đầu**. Nếu cần xác minh điểm xuất phát trống trước khi quét, kết hợp `CheckSphere` hoặc `OverlapSphere` **ở vị trí bắt đầu**. Đừng truyền bán kính 0 để giả làm Raycast: Unity không bảo đảm nó có kết quả tương đương.

Ngoài ra, `hit.normal` từ SphereCast không nhất thiết là **pháp tuyến bề mặt hình học thực** ở mọi tình huống; nếu thuật toán đặt decal, căn chỉnh theo mặt hoặc phản xạ cần pháp tuyến chuẩn xác, có thể phải dùng truy vấn bổ sung.

### 5.2. CapsuleCast — quét hình viên thuốc

`Physics.CapsuleCast` xác định một capsule bằng **hai tâm bán cầu** ở hai đầu, bán kính và hướng quét. Nó phù hợp với nhân vật dạng capsule hơn là ray đơn.

```csharp
// bottomCenter/topCenter: tâm hai bán cầu trong world space.
bool blocked = Physics.CapsuleCast(
    bottomCenter, topCenter, capsuleRadius,
    directionWorld, out RaycastHit hit,
    travelDistance, obstacleLayers,
    QueryTriggerInteraction.Ignore);
```

Hai điểm tham số là **tâm hai đầu capsule**, không phải hai điểm cực ngoài cùng của toàn hình. Để kiểm tra khoảng trống cho một nhân vật đứng, xác định kích thước capsule khớp collider hoặc quy ước controller đang dùng. Nếu shape bắt đầu đã giao nhau với vật cản, cần kiểm tra overlap/penetration riêng thay vì tin rằng cast phát hiện toàn bộ trường hợp.

### 5.3. BoxCast — quét hộp có orientation

`Physics.BoxCast` hữu ích khi vật thể có thể tích dạng hộp, như thùng hàng hoặc robot vuông:

```csharp
// centerWorld và directionWorld ở world space.
// halfExtents là NỬA kích thước mỗi trục của hộp quét.
bool blocked = Physics.BoxCast(
    centerWorld, new Vector3(0.4f, 0.8f, 0.4f),
    directionWorld, out RaycastHit hit,
    boxRotationWorld, travelDistance,
    obstacleLayers, QueryTriggerInteraction.Ignore);
```

`halfExtents = (0.4, 0.8, 0.4)` mô tả hộp kích thước **0,8 × 1,6 × 0,8** theo các trục đã xoay. `orientation` là `Quaternion` để định hướng hình hộp, không phải vector góc Euler. Không lấy tùy ý `Collider.bounds.extents` làm half extents cho một hộp **có rotation**: `bounds` là hộp giới hạn **theo trục thế giới (AABB)**, không tương đương kích thước hộp có hướng.

### 5.4. Ví dụ chung cho ba shape cast

Tạo `ShapeSweepProbe.cs`, đặt ba Transform trong scene: origin để quét sphere/box và hai điểm tâm bán cầu cho capsule.

```csharp
using UnityEngine;

namespace MiniRunner.PhysicsQueries
{
    public sealed class ShapeSweepProbe : MonoBehaviour
    {
        [SerializeField] private Transform _origin;
        [SerializeField] private Transform _capsuleBottom;
        [SerializeField] private Transform _capsuleTop;
        [SerializeField] private LayerMask _obstacleLayers = ~0;
        [SerializeField, Min(0.01f)] private float _radius = 0.4f;
        [SerializeField, Min(0f)] private float _distance = 5f;
        [SerializeField] private Vector3 _boxHalfExtents =
            new Vector3(0.4f, 0.8f, 0.4f);

        [ContextMenu("Test Shape Casts")]
        public void TestCasts()
        {
            if (_origin == null ||
                _capsuleBottom == null || _capsuleTop == null)
            {
                Debug.LogWarning("Chưa gán đủ các Transform.", this);
                return;
            }

            Vector3 start = _origin.position;
            Vector3 forward = _origin.forward;

            bool initialOverlap = Physics.CheckSphere(
                start, _radius, _obstacleLayers,
                QueryTriggerInteraction.Ignore);

            bool sphereHit = Physics.SphereCast(
                start, _radius, forward, out RaycastHit sphereInfo,
                _distance, _obstacleLayers, QueryTriggerInteraction.Ignore);

            bool capsuleHit = Physics.CapsuleCast(
                _capsuleBottom.position, _capsuleTop.position,
                _radius, forward, out RaycastHit capsuleInfo,
                _distance, _obstacleLayers, QueryTriggerInteraction.Ignore);

            bool boxHit = Physics.BoxCast(
                start, _boxHalfExtents, forward, out RaycastHit boxInfo,
                _origin.rotation, _distance, _obstacleLayers,
                QueryTriggerInteraction.Ignore);

            Debug.Log("Sphere starting overlap: " + initialOverlap, this);
            Debug.Log("Sphere cast: " +
                (sphereHit ? sphereInfo.distance.ToString("F2") : "none"), this);
            Debug.Log("Capsule cast: " +
                (capsuleHit ? capsuleInfo.distance.ToString("F2") : "none"), this);
            Debug.Log("Box cast: " +
                (boxHit ? boxInfo.distance.ToString("F2") : "none"), this);
        }

        private void OnDrawGizmosSelected()
        {
            if (_origin == null)
            {
                return;
            }

            Vector3 start = _origin.position;
            Vector3 end = start + _origin.forward * _distance;

            Gizmos.color = Color.green;
            Gizmos.DrawWireSphere(start, _radius);
            Gizmos.DrawWireSphere(end, _radius);
            Gizmos.DrawLine(start, end);
        }
    }
}
```

Gizmos trong mẫu chỉ minh họa **đường quét của SphereCast**, không trực quan hóa toàn bộ box/capsule. Muốn hiển thị box/capsule, cần dựng wire shape đúng vị trí, kích thước và orientation hoặc sử dụng công cụ debug phù hợp. Đặt các collider cần thử trên layer `Obstacle` và chọn đúng mask; tránh để collider của chính object query nằm trong mask.

## 6. So sánh bằng số: tia và quả cầu chạm ở những thời điểm khác nhau

Xét scene lý tưởng, bỏ qua sai số tính toán:

- Tâm camera/sensor ở world `(0, 1, 0)`, hướng tia `Vector3.forward = (0, 0, 1)`.
- Một `BoxCollider` không xoay, kích thước `(2, 2, 2)`, tâm world `(0, 1, 5)`.
- Mặt trước của hộp nằm tại `z = 4`; `maxDistance = 10`.

| Phép truy vấn | Kết quả dự kiến | Vì sao |
| --- | --- | --- |
| `Raycast` từ `(0,1,0)` theo +Z | Hit ở khoảng **4** đơn vị | Đường thẳng chạm mặt `z=4` |
| `SphereCast` bán kính **0,5**, từ cùng tâm | Hit ở khoảng **3,5** đơn vị dịch chuyển tâm | Hình cầu chạm mặt trước khi tâm tới `z=4` |
| `OverlapSphere` tâm `(0,1,5)`, bán kính 0,5 | Có collider hộp | Hình cầu đang ở **trong** hộp |
| `CheckSphere` tâm `(0,1,0)`, bán kính 0,5 | Không overlap hộp | Tại vị trí bắt đầu còn cách xa hộp |

Khi dịch collider lệch trục X đủ để **Raycast đi trượt**, SphereCast vẫn có thể chạm nếu phần thể tích hình cầu quét lướt qua vật cản. Đây là điểm cốt lõi khi dùng shape cast để kiểm tra chỗ trống cho nhân vật hoặc camera.

`hit.distance` của shape cast phản ánh **quãng dịch chuyển của hình quét** trước khi chạm, không phải độ dài từ origin tới `hit.point`. `hit.point` nằm trên bề mặt được chạm, còn tâm hình ở vị trí khác khi tiếp xúc.

## 7. Lọc đúng collider: LayerMask, Trigger và chính bản thân

### 7.1. LayerMask là tập bit

Trong Inspector, bạn có thể đặt `_obstacleLayers` chỉ gồm `WorldGeometry` và `Door` để không xét hitbox kẻ địch. Nếu tạo mask bằng code:

```csharp
int mask = LayerMask.GetMask("WorldGeometry", "Door");
```

Đặt tên layer đúng trong **Project Settings → Tags and Layers** trước khi sử dụng. Nếu lấy chỉ số một layer:

```csharp
int layerIndex = LayerMask.NameToLayer("WorldGeometry");
if (layerIndex >= 0)
{
    int mask = 1 << layerIndex;
}
```

Đừng truyền thẳng `layerIndex` vào tham số `layerMask`: chỉ số layer `8` không có nghĩa tương đương bitmask `1 << 8`. Giá trị `~0` chọn tất cả bit layer (kể cả layer thường bị loại khỏi mask mặc định); nên giới hạn theo nhu cầu để tránh chạm các collider không mong muốn.

### 7.2. Trigger có được phát hiện?

`QueryTriggerInteraction` có ba lựa chọn:

| Giá trị | Ý nghĩa |
| --- | --- |
| `Ignore` | Không xét các collider đánh dấu `Is Trigger` |
| `Collide` | Có xét Trigger Collider |
| `UseGlobal` | Theo thiết lập chung `Physics.queriesHitTriggers` |

Vùng tương tác cửa/loot thường là Trigger; nếu ray nhắm bắn phải xuyên qua nó thì chọn `Ignore`. Ngược lại, nếu muốn phát hiện vùng tương tác, chọn `Collide` khi phù hợp. **Đặt rõ tham số** cho các truy vấn quan trọng để chúng không phụ thuộc vô tình vào cấu hình Physics toàn project.

### 7.3. Lọc self và nhiều collider một nhân vật

Một nhân vật có thể có collider thân, tay, hitbox vũ khí và trigger phát hiện. Hãy xác định:

- Có loại bỏ layer `Player` khỏi ray/cast của chính người chơi không?
- Một kẻ địch có nhiều collider có được gây damage nhiều lần trong một lần scan không?
- Vật cản gần nhất có phải là chính collider của người bắn không?
- Raycast đặt ngay trong collider ở origin có thể không phát hiện collider đó; không coi đây là cách lọc self đáng tin.

Với query trả nhiều hit, lọc theo **identity gameplay** (ví dụ component Health gắn ở root) và loại trùng. Với ray nhiều va chạm, lọc những collider không hợp lệ rồi **chọn hit hợp lệ có khoảng cách nhỏ nhất**, thay vì lấy phần tử đầu tiên của mảng chưa sắp xếp.

## 8. Thời điểm truy vấn, bộ nhớ và hiệu năng

### 8.1. Update hay FixedUpdate?

Không có quy tắc “mọi raycast phải ở FixedUpdate”:

- **Camera aim, điểm dưới tâm ngắm, tương tác khi bấm nút:** thường hợp lý trong `Update` hoặc tại thời điểm nhận input.
- **Quyết định điều khiển vật lý dựa trên Rigidbody:** thường đặt trong `FixedUpdate` để đồng bộ với chu kỳ mô phỏng đang dùng.
- **Tác vụ cảm biến AI không cần mỗi frame:** có thể dùng lịch quét thưa hơn, chia đối tượng thành nhiều nhóm để giảm tải.

**Lưu ý đồng bộ Transform:** Sau khi thay `Transform.position`/`rotation` trực tiếp, physics scene có thể chưa cập nhật collider ngay trước phép query kế tiếp, tùy cấu hình và thời điểm. Ưu tiên cập nhật qua API Rigidbody đúng lịch; khi thật sự cần truy vấn tức thì với Transform mới ở cùng frame, tìm hiểu `Physics.SyncTransforms()` và chi phí của nó. Không gọi `SyncTransforms` bừa bãi ở mỗi query.

### 8.2. Cách hạn chế chi phí

| Biện pháp | Khi hữu ích | Điều cần nhớ |
| --- | --- | --- |
| Giới hạn `maxDistance` và `LayerMask` | Raycast/sweep trong game đông collider | Thu hẹp vùng và đối tượng phải xét |
| Dùng `CheckSphere` khi chỉ cần bool | Chỉ kiểm tra vùng spawn có bị chiếm | Không có danh sách collider |
| Dùng buffer có sẵn (`OverlapSphereNonAlloc`, `RaycastNonAlloc`) | Quét lặp nhiều lần gây GC | Theo dõi buffer đầy, chỉ đọc đúng `count` |
| Tránh log/Gizmos nặng mỗi frame | AI với nhiều sensor | Chỉ bật debug khi cần |
| Giảm tần suất cảm biến | Kẻ địch ở xa hoặc logic ít nhạy | Kiểm tra gameplay không bỏ lỡ sự kiện quan trọng |
| Dùng Profiler/Memory Profiler | Quy mô lớn, thiết bị yếu | Đo CPU Physics và `GC Alloc` trên build/thiết bị đích |

**Không phải NonAlloc luôn tốt nhất:** Với vài truy vấn khi bấm nút, `OverlapSphere` có thể rõ ràng và đủ nhanh. Nếu buffer cố định chỉ chứa 32 collider nhưng khu vực có 80 collider, kết quả bị cắt cụt mới là lỗi gameplay nghiêm trọng. Chọn dung lượng theo dữ liệu thực tế, ghi nhận tình huống đầy và tăng buffer/thay chiến lược nếu cần.

### 8.3. Nhiều physics scene trong chế độ Additive

Thông thường `Physics.Raycast` truy vấn physics scene mặc định. Với workflow có **local physics scene** riêng cho một scene được tải additive, bạn có thể cần dùng `PhysicsScene` của scene tương ứng (ví dụ lấy bằng `scene.GetPhysicsScene()`) để query đúng thế giới vật lý mong muốn. Không mặc định collider nằm ở scene additive riêng sẽ xuất hiện trong mọi truy vấn từ physics scene mặc định.

## 9. Thực hành trong Unity Editor

### 9.1. Chuẩn bị một scene quan sát

1. Tạo scene `PhysicsQueryLab`, thêm Plane/Ground và ba Cube có `BoxCollider`. Tạo layer `Obstacle` rồi gán cho các Cube.
2. Tạo GameObject `Sensor` ở world `(0, 1, 0)`, giữ rotation mặc định để `forward` là world +Z.
3. Đặt Cube A tại `(0, 1, 5)`, scale `(2, 2, 2)` (BoxCollider mặc định size 1 nên kích thước world tương ứng 2×2×2 khi không có parent/rotation).
4. Gắn `ForwardRayProbe` lên Sensor, kéo Sensor vào `_rayOrigin`, đặt range = 10 và mask = `Obstacle`.
5. Gắn `AreaOverlapProbe` lên một object tại `(0, 1, 5)`, đặt radius = 1,5, mask = `Obstacle`.
6. Tạo `ShapeSweepProbe`; gán Sensor làm origin, thêm hai Transform marker của capsule ở khoảng `(0, 0.6, 0)` và `(0, 1.4, 0)`; chọn radius = 0,5, distance = 10 và mask = `Obstacle`.
7. Chạy Play Mode. Chọn từng component, mở menu ngữ cảnh và gọi `Test Forward Ray`, `Scan Overlap`, `Test Shape Casts`. Bật **Gizmos** để xem hướng tia và vùng quét.

**Kết quả tham khảo:** Với Cube A như cấu hình trên, ray trúng ở khoảng 4 đơn vị. SphereCast bán kính 0,5 trúng sớm hơn, khoảng 3,5 đơn vị quét; OverlapSphere tại tâm Cube A tìm thấy collider của nó. Nếu Cube khác nằm trước A trên cùng đường quét và cùng mask, kết quả cast gần nhất có thể thay đổi.

### 9.2. Ma trận thí nghiệm

| Ca | Thay đổi | Điều cần quan sát |
| --- | --- | --- |
| 1 | Sensor nhìn thẳng Cube A | Raycast và ShapeCast cùng báo hit, nhưng khoảng cách có thể khác |
| 2 | Dịch Cube A lệch nhẹ khỏi trục tia | Raycast có thể miss; SphereCast vẫn hit nếu thể tích quét chạm |
| 3 | Đặt SphereCast origin **bên trong** Cube A | `CheckSphere` báo overlap; `SphereCast` không bảo đảm phát hiện collider đang chồng lấn từ đầu |
| 4 | Gán Cube A sang layer không nằm trong mask | Truy vấn dùng mask sẽ bỏ qua nó |
| 5 | Bật `Is Trigger` cho Cube A với `Ignore` | Query bỏ qua trigger; thử `Collide` để so sánh |
| 6 | Tạo 40 Cube trong vùng overlap với buffer 32 | `count` có thể chạm 32, cần xử lý nguy cơ thiếu kết quả |
| 7 | Một Enemy có hai collider cùng trong vùng | Một mục tiêu gameplay có thể tạo hai kết quả Collider |
| 8 | Di chuyển Cube bằng Transform rồi query ngay | Quan sát vấn đề đồng bộ physics; kiểm tra lịch fixed step/`SyncTransforms` khi cần |

## 10. Bài tập vận dụng và tự đối chiếu

**Tình huống:** Game `MiniRunner 3D` có một robot cao 1,8 đơn vị, rộng 0,8 đơn vị, đi qua hành lang và bắn súng. Khi nhặt vật phẩm, hệ thống cần tìm kẻ địch trong bán kính 3 đơn vị để áp hiệu ứng. Một bức tường ở world `z = 6` tính theo mặt gần nhất; robot ở `z = 0` và hướng +Z.

**Yêu cầu:**

1. Chọn query cho đường ngắm của súng, cho vùng ảnh hưởng bán kính 3 và cho việc kiểm tra robot có thể di chuyển theo hành lang; nêu vì sao.
2. Viết `Physics.Raycast` từ nòng súng, dài 20 đơn vị, chỉ xét layer `Enemy` và `Wall`, bỏ qua Trigger.
3. Viết truy vấn kiểm tra điểm spawn hình cầu bán kính 0,4 không nằm trong tường; chỉ cần kết quả bool.
4. Với robot 0,8 × 1,8 × 0,8, đề xuất `BoxCast` có half extents nào nếu dùng hộp xấp xỉ kích thước robot? Trình bày hướng quét và orientation.
5. Giả sử raycast chạm tường sau 6 đơn vị (theo hình học đã nêu tại tâm cùng cao độ), còn sphere cast bán kính 0,4 đi cùng hướng. Nếu hai hình chưa chồng lấn ban đầu, sphere cast dự kiến chạm sau khoảng bao nhiêu đơn vị dịch chuyển tâm?
6. Tạo trường hợp Enemy có hai collider và bị quét bởi `OverlapSphereNonAlloc`. Làm sao bảo đảm chỉ áp hiệu ứng một lần cho mỗi Enemy?
7. Chạy query theo lịch phù hợp, thử 30/60 FPS và quan sát CPU/`GC Alloc`. Trình bày lúc nào tăng kích thước buffer thay vì dùng mảng trả về mới.

**Tự đối chiếu:**

- Súng dùng **Raycast**; vùng ảnh hưởng dùng **OverlapSphere**/NonAlloc; đường đi của robot có kích thước dùng **BoxCast** hoặc **CapsuleCast** nếu collider thực tế dạng capsule.
- `LayerMask.GetMask("Enemy", "Wall")` tạo mask hai layer, và `QueryTriggerInteraction.Ignore` loại Trigger.
- `Physics.CheckSphere(spawn, 0.4f, wallMask, QueryTriggerInteraction.Ignore)` kiểm tra chồng lấn tại vị trí spawn.
- Hộp xấp xỉ robot dùng `halfExtents = (0.4, 0.9, 0.4)`, orientation khớp hướng robot; nếu collider/transform có scale/rotation phức tạp, phải chuyển kích thước và hình học cho đúng.
- Với tường mặt gần nhất cách tâm bắt đầu **6 đơn vị dọc +Z**, quả cầu bán kính 0,4 chạm sau xấp xỉ **5,6 đơn vị** quãng dịch chuyển tâm (giả định tường phẳng vuông góc, đủ rộng và không có collider khác).
- Quy các Collider về **một chủ thể gameplay** rồi loại trùng trước khi tác động; buffer đầy thì không giả định kết quả đã đủ.

## 11. Lỗi phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Raycast không hit dù thấy collider trước mặt | Origin nằm trong collider, layer mask sai hoặc cast lệch hướng | Vẽ `Debug.DrawRay`/Gizmos, xem world origin, layer, hướng, khoảng cách |
| Raycast hit trigger UI/vùng cảm biến thay vì tường | Dùng `UseGlobal` hoặc `Collide` khi không muốn trigger | Chọn `QueryTriggerInteraction.Ignore` |
| ShapeCast không phát hiện vật cản đang chồng lên hình đầu | Sweep không thay thế overlap ban đầu | `CheckSphere`/`OverlapSphere` trước khi cast |
| Overlap gây sát thương hai lần cho một enemy | Enemy có nhiều collider | Gom collider về một ID/component gameplay, xử lý unique |
| Mảng NonAlloc trả kết quả cũ | Duyệt hết array thay vì `count` | Chỉ duyệt `[0,count)`, xử lý khi buffer đầy |
| Query thấy vật cản “ở vị trí cũ” | Collider chưa được đồng bộ sau sửa Transform | Query đúng thời điểm mô phỏng, dùng Rigidbody phù hợp, cân nhắc `Physics.SyncTransforms` |
| BoxCast kích thước sai | Nhầm size với half extents, nhầm AABB với hộp có hướng | Kiểm tra `halfExtents`, world orientation và scale |
| RaycastAll chọn sai mục tiêu gần nhất | Giả định mảng hit đã sắp xếp | Lọc và sắp xếp theo `RaycastHit.distance` |
| Sensor chậm khi có hàng trăm AI | Quét mọi frame, không giới hạn layer/distance, cấp phát và log nhiều | Giảm tần suất, giới hạn query, buffer tái sử dụng, đo bằng Profiler |
| Truy vấn Physics không phát hiện collider 2D | Dùng nhầm engine vật lý | Dùng `Physics2D` cho `Collider2D` |

## 12. Ghi nhớ và tài liệu tham khảo

Chọn phép truy vấn theo **câu hỏi hình học**:

- **Raycast**: đường thẳng vô bề dày; thường để ngắm, nhìn và kiểm tra vật cản trên tia.
- **Overlap/Check**: thể tích tại vị trí hiện tại; dùng cho vùng ảnh hưởng, kiểm tra spawn và vùng cảm biến.
- **Shape Cast**: thể tích được quét theo một hướng; dùng để dự đoán không gian có đủ cho vật thể di chuyển, với shape gần hình học gameplay.

Mọi truy vấn quan trọng nên có **đúng world-space origin/direction, mask, trigger policy và giới hạn khoảng cách**, đồng thời kiểm tra tình huống hình bắt đầu đã overlap. Với hệ thống chạy thường xuyên, đo Profiler và cân nhắc overload sử dụng buffer để hạn chế cấp phát.

### Tài liệu Unity chính thức

- [Physics.Raycast — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.Raycast.html)
- [Physics.RaycastAll — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.RaycastAll.html)
- [Physics.OverlapSphere — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.OverlapSphere.html)
- [Physics.OverlapSphereNonAlloc — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.OverlapSphereNonAlloc.html)
- [Physics.CheckSphere — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.CheckSphere.html)
- [Physics.SphereCast — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.SphereCast.html)
- [Physics.CapsuleCast — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.CapsuleCast.html)
- [Physics.BoxCast — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.BoxCast.html)
- [QueryTriggerInteraction — Scripting API](https://docs.unity3d.com/ScriptReference/QueryTriggerInteraction.html)
- [Physics.SyncTransforms — Scripting API](https://docs.unity3d.com/ScriptReference/Physics.SyncTransforms.html)
