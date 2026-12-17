# Thiết kế AI tuần tra, truy đuổi và tương tác với môi trường

> **Chương:** Thực hành tổng hợp  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một game lén lút có lính gác đi tuần quanh nhà kho. Bình thường, lính gác di chuyển giữa các điểm kiểm tra. Khi nghe tiếng bước chân, nó đến điều tra. Nếu nhìn thấy người chơi trong tầm và không có vật cản che khuất, nó truy đuổi; khi mất dấu, nó đến vị trí cuối cùng rồi tìm kiếm một khoảng thời gian trước khi quay về tuần tra. Trên đường đi có một **cánh cửa**: lính gác phải chủ động dừng, mở cửa và đợi cửa có thể đi qua; nếu bị khóa, nó không được đi xuyên qua để tiếp tục nhiệm vụ.

Đây là một bài **thực hành tổng hợp Unity**: scene, prefab, C#, MonoBehaviour lifecycle, NavMeshAgent, Collider/Physics queries, animation và âm thanh, tài nguyên môi trường, kiểm thử và đo hiệu năng cùng nằm trong **một luồng gameplay có thể quan sát**. Trọng tâm không phải xây AI “thông minh” chỉ bằng một đoạn code, mà là thiết kế rõ **nhận thức → quyết định → điều hướng → tương tác → khôi phục trạng thái**, để người khác có thể kiểm chứng từng bước.

Trong ví dụ, ta dùng **Finite State Machine (FSM)** và **NavMeshAgent** trên mặt phẳng X–Z. Đây là mô hình học tập có một player và một guard, không phải gói stealth AI thương mại hoặc multiplayer authoritative AI. Tên menu NavMesh, AI Navigation package, input bindings và một số API Editor có thể thay đổi theo phiên bản Unity; cần kiểm tra đúng Unity/AI Navigation version của project. Mọi tọa độ, cự ly, thời gian, chỉ số QA trong bài đều là **giả định phục vụ bài tập**, không phải số đo từ project đã chạy.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Thiết kế các trạng thái **Patrol, Investigate, Chase, Search, OpenDoor, Blocked** và các điều kiện chuyển hợp lệ.
2. Phân tách **sensor**, **FSM controller**, **NavMeshAgent** và **object tương tác** thay vì một script xử lý tất cả.
3. Tạo NavMesh hợp lệ cho hành lang và chọn waypoint có thể tới được.
4. Thiết kế **tầm nhìn** bằng khoảng cách, góc nhìn và `Physics.Linecast` chặn bởi vật cản.
5. Phát/nhận **sự kiện âm thanh** có vị trí, bán kính và nguồn phát mà không tạo dependency hai chiều với player.
6. Điều khiển `NavMeshAgent.SetDestination` có nhịp cập nhật, kiểm `pathPending`, `remainingDistance` và đường đi không hợp lệ.
7. Dùng cửa tương tác có trạng thái **Locked → Opening → Passable**, không coi animation là bằng chứng collider đã được mở.
8. Giữ mục tiêu và trạng thái ưu tiên khi guard chuyển sang mở cửa rồi tiếp tục truy đuổi/điều tra.
9. Đặt hành vi xác định khi cửa khóa hoặc không có đường đi, tránh vòng lặp đứng đè vào cửa.
10. Tách **thời điểm nhìn thấy cuối** và **vị trí nhìn thấy cuối** để làm hành vi mất dấu.
11. Tạo ca kiểm thử cho patrol, FOV/LOS, tiếng động, phát hiện, mất dấu, cửa, pause, scene unload và trở lại.
12. Dùng Scene View/Gizmos, logs và Unity Profiler để kiểm cả đúng logic lẫn chi phí trên thiết bị đích.
13. Phát hiện các lỗi hay gặp: raycast nhầm layer, NavMesh bị carve bởi cửa, listener event không gỡ, waypoint sai, cập nhật đường đi mỗi frame.
14. Xác định điểm mở rộng sang animation, Behavior Tree, multiplayer và game nhiều NPC khi thiết kế thực tế cần.

## 2. Đề bài và tiêu chí nghiệm thu của scene

### 2.1. Scene `WarehouseStealthLab`

Dựng scene với một kho nhỏ có hai hành lang, một cửa chắn hành lang và một vùng player có thể ẩn sau tường.

| Đối tượng | Thiết lập minh họa | Vai trò |
| --- | --- | --- |
| `Floor` | Mặt phẳng walkable rộng khoảng 16×12 world units. | Nền để bake NavMesh. |
| `Walls` | Mesh/BoxColliders ở layer `WorldOccluder`. | Chắn đường và chắn tầm nhìn. |
| `Door_A` | Prefab cửa ở khoảng X=5,Z=0; collider ở layer `Door`. | Mở khi guard tới gần, có thể khóa. |
| `Guard_01` | NavMeshAgent + GuardVision + GuardBrain + Capsule/model. | AI chính. |
| `Patrol_0` | Điểm `(1,0,0)`. | Điểm tuần tra đầu. |
| `Patrol_1` | Điểm `(8,0,0)`, bên kia cửa. | Buộc guard gặp cửa. |
| `Patrol_2` | Điểm `(8,0,7)`. | Cung đường tuần tra thứ hai. |
| `Player` | CharacterController và script phát tiếng bước chân. | Tác nhân được phát hiện/truy đuổi. |
| `GameDirector` | Empty, có thể giữ tham chiếu scene/test. | Điều phối bài lab, không cần gameplay phức tạp. |
| `MainCamera` | Camera nhìn từ trên cao hoặc sau player. | Quan sát chuyển trạng thái. |

Giả định **1 Unity unit ≈ 1 mét**, trục Y thẳng đứng, mọi waypoint nằm gần NavMesh. Tọa độ là điểm khởi đầu để sắp scene; nếu tường, hướng cửa hoặc model làm đường đi không hợp lý, chỉnh vị trí và **ghi lại** trong cấu hình thử nghiệm. Không chép tọa độ từ bảng mà bỏ qua collider thực.

### 2.2. Tiêu chí nghiệm thu có thể đo

| Mã | Kịch bản | Kỳ vọng quan sát |
| --- | --- | --- |
| AC-01 | Không nghe/nhìn player | Guard đi qua Patrol_0 → Patrol_1 → Patrol_2, lặp lại. |
| AC-02 | Player sau tường dù nằm trong bán kính nhìn | Không chuyển Chase vì line-of-sight bị chặn. |
| AC-03 | Player trước mặt, trong tầm và không che | Chuyển Chase, cập nhật đích theo vị trí nhìn thấy. |
| AC-04 | Player đi khỏi tầm nhìn | Guard giữ vị trí nhìn thấy cuối, rồi chuyển Search sau thời gian mất dấu. |
| AC-05 | Search hết hạn không thấy player | Quay lại tuyến Patrol. |
| AC-06 | Player tạo tiếng động nhưng chưa bị nhìn thấy | Guard chuyển Investigate tại vị trí tiếng động. |
| AC-07 | Guard tới Door_A chưa khóa | Dừng, yêu cầu mở, đợi cửa đi qua được, tiếp tục mục tiêu trước đó. |
| AC-08 | Door_A khóa | Guard không đi xuyên cửa; ghi trạng thái Blocked rõ và chỉ tiếp tục khi có đường giải quyết. |
| AC-09 | Pause/disable guard/đổi scene | Không có sensor/event callback mồ côi; không phát thêm SetDestination sai. |
| AC-10 | Build cho thiết bị đích | Không bị giật đáng kể vì mỗi NPC gọi pathfinding/physics quá dày. |

Không coi “NPC đã đuổi theo player một lần” là hoàn thành bài: nó có thể đang nhìn xuyên tường, không thoát Chase hoặc đi xuyên cửa chưa mở. Cần kiểm **cả hành vi bình thường và failure path**.

## 3. Sơ đồ FSM và quy tắc ưu tiên

### 3.1. Sáu trạng thái của guard

```mermaid
stateDiagram-v2
    [*] --> Patrol
    Patrol --> Investigate: Nghe tiếng động hợp lệ
    Patrol --> Chase: Nhìn thấy player
    Investigate --> Chase: Nhìn thấy player
    Investigate --> Search: Tới nơi nghe tiếng động
    Chase --> Search: Mất dấu quá thời hạn
    Search --> Chase: Thấy player trở lại
    Search --> Investigate: Nghe tiếng động mới
    Search --> Patrol: Hết thời gian tìm kiếm
    Patrol --> OpenDoor: Cửa nằm trên hướng đi
    Investigate --> OpenDoor: Cửa nằm trên hướng đi
    Chase --> OpenDoor: Cửa nằm trên hướng đi
    Search --> OpenDoor: Cửa nằm trên hướng đi
    OpenDoor --> Patrol: Mở xong, đang đi tuần
    OpenDoor --> Investigate: Mở xong, đang điều tra
    OpenDoor --> Chase: Mở xong, đang truy đuổi
    OpenDoor --> Search: Mở xong, đang tìm kiếm
    OpenDoor --> Blocked: Cửa khóa
    Blocked --> OpenDoor: Cửa được mở khóa
```

| State | Hành vi chính | Điều kiện kết thúc | Tín hiệu quan trọng |
| --- | --- | --- | --- |
| **Patrol** | Đi waypoint hiện tại; tới nơi thì chuyển waypoint kế. | Nghe tiếng hoặc thấy player. | `NavMeshAgent.remainingDistance`. |
| **Investigate** | Đi đến **vị trí sự kiện âm thanh**, không biết chắc player ở đó. | Tới nơi → Search; thấy player → Chase. | `NoiseEvent.position`. |
| **Chase** | Đi tới **vị trí player gần nhất nhìn thấy**; cập nhật đường đi có nhịp. | Mất LOS quá thời gian nhớ → Search. | `lastSeenPosition`, `lastSeenTime`. |
| **Search** | Đến vị trí nghi vấn, đợi/quan sát trong một khoảng. | Thấy lại → Chase; hết hạn → Patrol. | `searchDwellTime`. |
| **OpenDoor** | Dừng agent, yêu cầu cửa mở, chờ `IsPassable`. | Mở xong → trạng thái trước; khóa → Blocked. | `WorldDoor.TryOpen` / `IsPassable`. |
| **Blocked** | Dừng và giữ lỗi tương tác rõ ràng, không cố đi xuyên. | Cửa mở khóa → thử lại; hoặc gameplay ra lệnh hủy nhiệm vụ. | `WorldDoor.IsLocked`. |

**Ưu tiên thiết kế:** thị giác nhận diện player có ưu tiên cao hơn tiếng động; khi đang mở cửa, guard hoàn thành giao dịch cửa trước khi tiếp tục Chase; khi cửa bị khóa, guard không tự “teleport” hoặc lặp yêu cầu mỗi frame. Một game phức tạp có thể cho guard tìm đường khác khi cửa khóa, nhưng đó là **nhánh path recovery mới**, không thể đạt bằng cách bỏ qua sự kiện khóa.

### 3.2. Điều gì nên nằm trong sensor, điều gì trong FSM?

**Sensor** chỉ trả bằng chứng: có nhìn thấy player không, phát hiện vị trí tiếng động không, cửa nào ở trên đường di chuyển. **FSM** quyết định trạng thái và mục tiêu; **NavMeshAgent** thi hành di chuyển; **WorldDoor** chịu trách nhiệm trạng thái cửa. Không để `GuardVision` gọi `SetDestination` hoặc `WorldDoor` tự chuyển guard sang Chase.

Dữ liệu lưu trong GuardBrain nên tách:

- `currentMode`: mục đích hiện tại.
- `lastSeenPosition` / `lastSeenTime`: dấu vết **thị giác**.
- `investigatePosition`: nơi phát tiếng động.
- `resumeAfterDoor`: hành vi đang theo trước khi dừng mở cửa.
- `patrolIndex`: waypoint chưa hoàn thành.
- `nextSenseAt` / `nextRepathAt`: nhịp cảm biến và pathfinding.

**Lỗi điển hình:** chỉ có một biến `targetPosition` được tất cả hệ ghi đè, khiến âm thanh mới xóa mất dấu thị giác đang được Chase, hoặc đóng cửa làm mất tuyến tuần tra. Cần đặt tên biến theo **ý nghĩa** và quy tắc ưu tiên.

## 4. Thiết lập NavMesh và cấu trúc prefab

### 4.1. Bake vùng đi được

Với các Unity version dùng package **AI Navigation**, có thể thêm `NavMeshSurface` vào object quản lý scene, chọn geometry/layers phù hợp và **Bake** NavMesh. Một số phiên bản cũ có Navigation window/workflow khác, nên thao tác theo package đang cài.

Quy trình:

1. Floor có collider/mesh walkable, đúng scale.
2. Walls là chướng ngại, có colliders phục vụ raycast LOS và geometry để bake đường đi.
3. Guard có `NavMeshAgent`, đặt gần/đúng NavMesh; tránh spawn ngoài mesh.
4. Walkable area **đi xuyên vị trí cửa khi cửa mở**. Với demo này, **không bake hình cửa đóng thành tường cố định**.
5. Đặt Patrol_0/1/2 trên các vùng **kết nối được** với NavMeshAgent agentType.
6. Bake rồi quan sát vùng xanh đi được. Nếu có hành lang hẹp, chỉnh agent radius/voxel size và khoảng trống thực.
7. Dùng game scene tĩnh trước, chưa tải additive/Addressables regions.
8. Kiểm mọi waypoint `NavMesh.SamplePosition` có thể tìm được trong bán kính vừa phải.
9. Ghi lại Unity/AI Navigation version, agent radius/height/slope/step và NavMeshSurface settings.

**Quan trọng về cửa:** trong bản demo, NavMesh được bake **như thể cửa có thể mở**, còn một `Collider` thuộc layer Door chặn vật thể cho tới khi animation mở xong. Guard phải **chủ động dừng trước cửa** bằng sensor tương tác. Nếu cửa được đánh dấu `NavMeshObstacle carving` khi đóng, đường đi NavMesh có thể không đi qua cửa, guard sẽ **không bao giờ tiến sát để yêu cầu mở**. Hai thiết kế đều có giá trị, nhưng cần hệ pathfinding/interaction khác nhau; bài chọn **đường đi xuyên vị trí cửa + interaction gate** để dễ kiểm.

**NavMeshAgent không phải một Rigidbody động có phản ứng va chạm tự động với mọi Collider.** Chỉ để collider cửa mà không lập trình guard dừng có thể khiến agent chạy xuyên qua geometry của cửa. Vì vậy không được dùng collider như một thay thế cho trạng thái `OpenDoor`.

### 4.2. Component trên Guard_01

| Component | Thiết lập minh họa |
| --- | --- |
| `NavMeshAgent` | `speed = 2.8`, `angularSpeed = 540` độ/s, `acceleration = 12`, `stoppingDistance = 0.35`. |
| `CapsuleCollider` | Có thể dùng để nhận hit/trigger game logic; không cài Rigidbody dynamic vào guard nếu đang để NavMeshAgent quản vị trí. |
| `GuardVision` | `viewDistance = 10`, `fullViewAngle = 110°`, eye cao 1.6m, target aim cao 1m. |
| `GuardBrain` | Gắn Player, GuardVision, Patrol Points, door layer, timing. |
| `Animator` | Tùy chọn để hiển thị Idle/Walk/Run/OpenDoor; không điều khiển vị trí bằng root motion trong lab. |
| `AudioSource` | Tùy chọn báo phát hiện/tiếng cửa; mức phát không tự tương đương “AI hearing”. |

Gán các references **trong Inspector của prefab/scene**, không dùng `GameObject.Find("Player")` mỗi frame. Có thể dùng một `ScriptableObject GuardSettings` để chia cấu hình cho nhiều guard khi mở rộng; bản thực hành dùng `SerializeField` để thấy trực tiếp mọi tham số.

### 4.3. Layer và raycast contract

Tạo ít nhất:

- `WorldOccluder`: tường và vật che khuất tầm nhìn.
- `Door`: collider cánh cửa (có thể nằm trong occluder mask khi đóng).
- `Player`: actor người chơi.
- `Default/Walkable`: sàn và các props khác.

Trong `GuardVision.occluderMask` bật **WorldOccluder + Door**, **không** bật Player để tia không coi chính target là vật cản. Trong `GuardBrain.doorLayer` bật **Door**. Đừng dùng mọi layer rồi ngạc nhiên khi `Physics.Linecast` đụng chính Collider guard/player và báo “không nhìn thấy”.

Cửa có thể gồm root `WorldDoor`, visual child và blocking collider; **object chứa collider phải ở layer Door**. Một tag trên root chưa đủ để filter physics layer mask khi raycast vào child.

## 5. Sensor thị giác: tầm, góc và che khuất

### 5.1. Ba điều kiện đều phải đúng

Một player được nhìn thấy khi:

1. Nằm trong `viewDistance` từ mắt lính gác.
2. Có hướng nằm trong góc nhìn phía trước `fullViewAngle`.
3. Không có **occluder collider** chắn giữa mắt guard và điểm kiểm trên player.

Dùng góc 2D trên mặt phẳng X–Z để hành vi dễ kiểm khi player nhảy nhẹ; khoảng cách vẫn đo 3D. Một game 3D có nhiều tầng cần thêm vertical FOV/height sampling vì nhìn theo X–Z đơn thuần có thể cho kết quả không hợp lý.

### 5.2. Hàm toán học thuần để dễ kiểm thử

Tạo `GuardSenseMath.cs` (runtime, không cần MonoBehaviour):

```csharp
using UnityEngine;

public static class GuardSenseMath
{
    public static bool InsidePlanarCone(
        Vector3 eyePosition,
        Vector3 forward,
        Vector3 targetPoint,
        float maxDistance,
        float fullAngleDegrees)
    {
        if (maxDistance <= 0f ||
            fullAngleDegrees <= 0f)
            return false;

        Vector3 delta = targetPoint - eyePosition;

        if (delta.sqrMagnitude >
            maxDistance * maxDistance)
            return false;

        Vector3 flatDelta =
            Vector3.ProjectOnPlane(delta, Vector3.up);

        Vector3 flatForward =
            Vector3.ProjectOnPlane(forward, Vector3.up);

        if (flatDelta.sqrMagnitude < 0.000001f)
            return true; // Đứng gần trùng X/Z với mắt.

        if (flatForward.sqrMagnitude < 0.000001f)
            return false;

        float dot = Vector3.Dot(
            flatForward.normalized,
            flatDelta.normalized);

        float cosineThreshold = Mathf.Cos(
            Mathf.Clamp(fullAngleDegrees, 0f, 180f) *
            0.5f * Mathf.Deg2Rad);

        return dot >= cosineThreshold;
    }
}
```

Tại sao dùng `Vector3.Dot` thay `Vector3.Angle`? Cả hai có thể phù hợp; dot giúp so trực tiếp với cos(half-angle) và tránh một số phép tính góc lặp. Không vội tối ưu hàng nghìn NPC nếu số NPC ít: **độ đúng của LOS** và dễ kiểm thử thường quan trọng hơn vài phép toán ở demo.

### 5.3. Component GuardVision

Tạo `GuardVision.cs`:

```csharp
using UnityEngine;

public sealed class GuardVision : MonoBehaviour
{
    [SerializeField] private Transform eye;
    [SerializeField, Min(0.5f)]
    private float viewDistance = 10f;

    [SerializeField, Range(1f, 180f)]
    private float fullViewAngle = 110f;

    [SerializeField, Min(0f)]
    private float targetAimHeight = 1f;

    [SerializeField] private LayerMask occluderMask;

    public bool CanSee(Transform target)
    {
        if (eye == null || target == null ||
            !target.gameObject.activeInHierarchy)
            return false;

        Vector3 targetPoint =
            target.position + Vector3.up * targetAimHeight;

        if (!GuardSenseMath.InsidePlanarCone(
                eye.position,
                transform.forward,
                targetPoint,
                viewDistance,
                fullViewAngle))
            return false;

        // Chỉ che bởi WorldOccluder/Door; không
        // cho layer Player/Guard vào occluderMask.
        return !Physics.Linecast(
            eye.position,
            targetPoint,
            occluderMask,
            QueryTriggerInteraction.Ignore);
    }

    private void OnDrawGizmosSelected()
    {
        if (eye == null)
            return;

        Gizmos.color = Color.yellow;
        Gizmos.DrawWireSphere(
            eye.position, viewDistance);

        Vector3 left =
            Quaternion.Euler(0f, -fullViewAngle * 0.5f, 0f) *
            transform.forward;

        Vector3 right =
            Quaternion.Euler(0f, fullViewAngle * 0.5f, 0f) *
            transform.forward;

        Gizmos.DrawRay(
            eye.position, left * viewDistance);
        Gizmos.DrawRay(
            eye.position, right * viewDistance);
    }
}
```

### 5.4. Kiểm cảm biến trước khi dùng AI

- Di chuyển player từ phía trước ra sau guard: `CanSee` phải đổi true → false ở ngoài góc.
- Đặt tường layer WorldOccluder giữa hai object: phải trả false dù khoảng cách/góc vẫn đạt.
- Gỡ tường ra: trả true khi player ở trong tầm và LOS thông.
- Đặt một collider khác **không thuộc occluderMask**: nó không chặn thị giác theo hợp đồng sensor, kể cả nhìn như một bức tường; nếu cần nó che, cập nhật layer.
- Đặt guard và player cùng vị trí X/Z nhưng cách tầng Y lớn: phương pháp cone phẳng có thể cho true nếu khoảng cách tổng vẫn trong tầm; đây là giới hạn đã nêu.
- Chạy trong Physics update/lifecycle phù hợp, tránh di chuyển Collider bằng transform rồi gọi raycast ngay khi physics chưa sync (khi cần có thể dùng `Physics.SyncTransforms` hoặc bố trí theo FixedUpdate).

**Không dùng `Renderer.isVisible` để quyết định player bị nhìn thấy.** Đó là thông tin renderer được camera nhìn thấy, không phải đường nhìn của Guard trong gameplay.

## 6. Tiếng động: một sự kiện, nhiều lính gác có thể nghe

### 6.1. Tại sao không gọi thẳng `guard.Investigate` từ Player?

Nếu Player cần biết mọi Guard để thông báo tiếng bước chân, Player sẽ có dependency ngược với AI; mở rộng sang nhiều guard, cánh cửa, đá rơi, bẫy hay máy phát âm thanh sẽ khó bảo trì. Trong demo, nguồn phát gọi **NoiseBus.Publish** với **world position, radius, source**, còn mỗi GuardBrain tự kiểm tra có đủ gần và trạng thái của nó có nhận sự kiện này hay không.

NoiseEvent là **tín hiệu gameplay**: nó không tự phát file âm thanh ra loa. Một `AudioSource.PlayOneShot` không tự báo Guard nghe được; nếu game cần cùng nguồn dữ liệu cho âm thanh người chơi và AI hearing, hãy gọi cả audio lẫn `NoiseBus.Publish` theo thiết kế.

### 6.2. Script NoiseBus.cs

```csharp
using System;
using UnityEngine;

public readonly struct NoiseEvent
{
    public readonly Vector3 Position;
    public readonly float Radius;
    public readonly GameObject Source;

    public NoiseEvent(
        Vector3 position,
        float radius,
        GameObject source)
    {
        Position = position;
        Radius = radius;
        Source = source;
    }
}

public static class NoiseBus
{
    public static event Action<NoiseEvent> Emitted;

    // Dọn subscribers khi bắt đầu Play Session mới,
    // hữu ích cả khi tắt domain reload trong Editor.
    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetListeners()
    {
        Emitted = null;
    }

    public static void Publish(
        Vector3 position,
        float radius,
        GameObject source = null)
    {
        if (radius <= 0f ||
            float.IsNaN(radius) ||
            float.IsInfinity(radius))
            return;

        Emitted?.Invoke(new NoiseEvent(
            position, radius, source));
    }
}
```

Hãy đặt file này vào **runtime assembly**, không nằm trong folder `Editor`. Sự kiện static đơn giản cho một scene lab; với nhiều additive scenes và nhiều game sessions, có thể cần **gameplay event service theo world/session**, network authority, event timestamps, faction filtering và hệ thống occlusion âm thanh riêng.

### 6.3. Script PlayerMovementAndNoise.cs

Để chạy demo mà không cần Animator events, ta phát tiếng bước chân định kỳ khi Player di chuyển. Mã dùng **legacy Input Manager**, phù hợp project để Active Input Handling = **Input Manager (Old)** hoặc **Both**. Nếu chọn **Input System Package (New)** only, thay đoạn đọc input bằng `InputAction` và giữ cùng vector di chuyển/điều kiện noise.

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public sealed class PlayerMovementAndNoise : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 4f;
    [SerializeField, Min(0.1f)]
    private float footstepEvery = 0.45f;

    [SerializeField, Min(0f)]
    private float footstepRadius = 6f;

    private CharacterController controller;
    private float nextFootstepTime;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
    }

    private void Update()
    {
        if (Time.timeScale <= 0f)
            return;

        Vector2 axis = new Vector2(
            Input.GetAxisRaw("Horizontal"),
            Input.GetAxisRaw("Vertical"));

        axis = Vector2.ClampMagnitude(axis, 1f);

        Vector3 velocity = new Vector3(
            axis.x, 0f, axis.y) * speed;

        // SimpleMove tự sử dụng deltaTime và gravity.
        // Không nhân velocity với Time.deltaTime ở đây.
        controller.SimpleMove(velocity);

        bool moving = axis.sqrMagnitude > 0.01f;

        if (moving && Time.time >= nextFootstepTime)
        {
            nextFootstepTime =
                Time.time + footstepEvery;

            NoiseBus.Publish(
                transform.position,
                footstepRadius,
                gameObject);
        }
    }
}
```

Với camera nhìn từ trên xuống, đây là điều khiển **world X/Z**, không phụ thuộc camera rotation. Nếu gameplay yêu cầu camera-relative WASD, hãy chuyển hướng sang basis camera một cách nhất quán. Khi dùng animation thực, phát footstep event ở frame chạm đất thường hợp lý hơn phát mỗi 0,45 s; không cần đổi `NoiseBus`.

### 6.4. Giới hạn và ưu tiên của tín hiệu âm thanh

- Một sự kiện ở ngoài bán kính hearing không tự làm Guard nghe.
- Đừng coi mọi tiếng động là player; `Source` và loại sự kiện giúp mở rộng tới địch/đồng minh/đồ vật.
- Trong ví dụ, **Chase, OpenDoor và Blocked** bỏ qua noise để không làm đổi mục tiêu chính giữa chừng.
- Patrol, Investigate và Search có thể chuyển sang Investigate khi nghe sự kiện mới.
- Âm thanh từ cửa sau khi mở có thể làm **những guard khác** chú ý, nhưng guard đang mở cửa không bị chính sự kiện đó chuyển trạng thái.
- Không gửi `Publish` mỗi frame khi Player đứng yên, không gọi physics overlap/raycast cho mọi guard ngay trong event nếu quy mô quá lớn.
- Nếu game cho âm thanh bị chắn bởi tường, cần thêm **sound occlusion/attenuation** riêng; vision LOS và hearing không phải một phép kiểm giống nhau.

## 7. Môi trường có trạng thái: cửa khóa, mở và có thể đi qua

### 7.1. Hợp đồng tương tác của WorldDoor

Một cửa có ít nhất ba điều kiện khác nhau:

1. **IsLocked**: guard có được phép mở không?
2. **Opening**: có animation mở đang diễn ra không?
3. **IsPassable**: hiện đã đi xuyên qua cửa an toàn chưa?

Nếu guard gọi `TryOpen` và nhận true, điều đó chỉ nghĩa **cửa đã chấp nhận yêu cầu** hoặc đang mở, **không** nghĩa collider đã mở ngay. Guard phải dừng `NavMeshAgent` cho tới khi `IsPassable = true`. Với cửa khóa, `TryOpen` trả false và Guard chuyển **Blocked**.

Trong demo, cửa dùng animation quay một `doorVisual` và vô hiệu hóa `blockingCollider` khi hoàn tất. `Door` collider cần nằm trên layer Door để GuardBrain nhìn thấy bằng overlap; đồng thời layer Door phải nằm trong `GuardVision.occluderMask` nếu muốn cửa đóng che tầm nhìn.

### 7.2. Script WorldDoor.cs

```csharp
using System.Collections;
using UnityEngine;

public sealed class WorldDoor : MonoBehaviour
{
    [SerializeField] private Transform doorVisual;
    [SerializeField] private Collider blockingCollider;

    [SerializeField] private bool locked;
    [SerializeField, Min(0.05f)]
    private float openDuration = 0.7f;

    [SerializeField] private float openAngle = 90f;
    [SerializeField] private float noiseRadius = 5f;

    private Quaternion closedRotation;
    private bool opening;

    public bool IsLocked => locked;
    public bool IsPassable { get; private set; }

    // Root của Door nên đặt gần tâm lối đi.
    public Vector3 ApproachPoint => transform.position;

    private void Awake()
    {
        if (doorVisual == null ||
            blockingCollider == null)
        {
            Debug.LogError(
                "WorldDoor thiếu Visual/Blocking Collider.",
                this);

            enabled = false;
            return;
        }

        closedRotation = doorVisual.localRotation;
        IsPassable = !blockingCollider.enabled;
    }

    public bool TryOpen(GameObject requester)
    {
        if (!enabled || locked)
            return false;

        if (IsPassable || opening)
            return true;

        StartCoroutine(OpenRoutine());
        return true;
    }

    // Có thể gọi từ puzzle/button/quest để mở khóa.
    public void SetLocked(bool value)
    {
        locked = value;
    }

    private IEnumerator OpenRoutine()
    {
        opening = true;

        Quaternion openedRotation =
            closedRotation *
            Quaternion.Euler(0f, openAngle, 0f);

        float elapsed = 0f;

        while (elapsed < openDuration)
        {
            elapsed += Time.deltaTime;

            float progress =
                Mathf.Clamp01(elapsed / openDuration);

            doorVisual.localRotation =
                Quaternion.Slerp(
                    closedRotation,
                    openedRotation,
                    progress);

            yield return null;
        }

        doorVisual.localRotation = openedRotation;

        // Collider không còn chặn lối đi.
        blockingCollider.enabled = false;
        IsPassable = true;
        opening = false;

        // Guard khác có thể nghe tiếng cửa mở.
        NoiseBus.Publish(
            transform.position,
            noiseRadius,
            gameObject);
    }
}
```

**Điều kiện bố trí prefab:** `doorVisual` phải quay quanh **hinge/pivot đúng**; nếu pivot nằm giữa cánh cửa, mô hình sẽ quay như cánh quạt, không giống cửa bản lề. `blockingCollider` gắn với visual hoặc một child tương ứng với vật cản của cửa, được đặt trên layer Door và **không bị bake thành vách đi bộ cố định** trong cấu hình demo. Root `WorldDoor` nằm gần **trung tâm lối đi** để `ApproachPoint` đủ gần hướng `NavMeshAgent.steeringTarget`.

Nếu đóng cửa sau khi mở, cần bổ sung state Close: chỉ đóng khi không có agent/player trong lối, cập nhật collider và trạng thái NavMesh thích hợp, và xử lý coroutine đang chạy. Ví dụ cố ý **chỉ mở một lần** để giữ hợp đồng dễ kiểm. Gọi `SetLocked(true)` **sau khi IsPassable đã true** không tự đóng cửa; locking ở đây chỉ chặn **yêu cầu mở mới**.

### 7.3. Cửa khóa không phải pathfinding obstacle trong demo

Khi cửa khóa:

- Guard dừng trước cửa, chuyển `Blocked` và có debug message.
- Nó **không** tự băng xuyên collider.
- Nó không biết có tuyến thay thế nếu bạn chưa triển khai **route replanning/navigation topology**.
- Khi game khác mở khóa cửa, nó có thể thử lại và tiếp tục nhiệm vụ đã lưu.
- Nếu cửa bị phá hủy/unloaded, FSM phải xử lý reference mất, không để update truy cập component đã hủy.

Đối với game thật có nhiều cánh cửa và đường vòng, cần mô hình **interaction-aware navigation**: NavMeshLink/OffMeshLink cho cửa, graph edges mang chi phí/khóa, reservation khi nhiều NPC cùng dùng cửa, NavMeshObstacle carving được cập nhật đúng lúc và tránh path thrashing. Không thêm carving vào demo rồi ngạc nhiên khi Agent không có path đi đến cửa để mở.

## 8. GuardBrain: FSM gắn sensor với NavMeshAgent

### 8.1. Trách nhiệm của controller

`GuardBrain`:

- giữ waypoint hiện tại;
- nhận `CanSee(player)` định kỳ;
- nhận `NoiseBus.Emitted` qua `OnEnable/OnDisable`;
- chọn trạng thái với ưu tiên đã định;
- gọi `NavMeshAgent.SetDestination` khi có mục tiêu hoặc khi đã qua thời hạn repath;
- dùng Physics overlap gần đường đi để tìm cửa cần mở;
- dừng Agent trong OpenDoor/Blocked, không để animation logic điều khiển vị trí;
- ghi thông tin thay đổi state **khi chuyển** thay vì spam mỗi frame.

**Các tham số và hành vi đều là ví dụ cho một guard nhỏ**. Mã không giả định NPC phải dùng Rigidbody kinematic để đi: ở đây `NavMeshAgent` là hệ thống di chuyển authoritative; Animator có thể dùng `agent.velocity` cho blend tree.

### 8.2. Script GuardBrain.cs — phần controller hoàn chỉnh

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class GuardBrain : MonoBehaviour
{
    private enum Mode
    {
        Patrol,
        Investigate,
        Chase,
        Search,
        OpenDoor,
        Blocked
    }

    [Header("References")]
    [SerializeField] private Transform player;
    [SerializeField] private GuardVision vision;
    [SerializeField] private Transform[] patrolPoints;

    [Header("Sensors")]
    [SerializeField, Min(0.02f)]
    private float senseEvery = 0.12f;

    [SerializeField, Min(0.1f)]
    private float maxHearingRadius = 8f;

    [SerializeField] private LayerMask doorLayer;

    [SerializeField, Min(0.1f)]
    private float doorSenseRange = 1.8f;

    [SerializeField, Min(0.1f)]
    private float doorLateralTolerance = 0.9f;

    [Header("Navigation")]
    [SerializeField, Min(0.05f)]
    private float arrivalRadius = 0.45f;

    [SerializeField, Min(0.05f)]
    private float repathEvery = 0.30f;

    [Header("Memory")]
    [SerializeField, Min(0.1f)]
    private float loseSightAfter = 1.2f;

    [SerializeField, Min(0.1f)]
    private float searchDwell = 2.5f;

    [SerializeField, Min(0.1f)]
    private float maxDoorWait = 3f;

    [SerializeField] private bool logTransitions = true;

    private readonly Collider[] nearbyDoors =
        new Collider[16];

    private NavMeshAgent agent;

    private Mode state;
    private Mode resumeAfterDoor;

    private int patrolIndex;
    private Vector3 investigatePosition;
    private Vector3 lastSeenPosition;
    private WorldDoor activeDoor;

    private float lastSeenTime = -1000f;
    private float nextSenseAt;
    private float nextDoorSenseAt;
    private float nextRepathAt;
    private float searchArrivedAt = -1f;
    private float doorStartAt;

    private bool ready;
    private bool stateInitialized;

    public string CurrentState => state.ToString();

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
    }

    private void OnEnable()
    {
        NoiseBus.Emitted += OnNoise;

        // MonoBehaviour bị disable sẽ tạm dừng AI.
        // Khi bật lại, khôi phục chuyển động nếu an toàn.
        if (ready && agent != null &&
            agent.enabled && agent.isOnNavMesh &&
            state != Mode.OpenDoor &&
            state != Mode.Blocked)
        {
            agent.isStopped = false;
        }
    }

    private void OnDisable()
    {
        NoiseBus.Emitted -= OnNoise;

        if (agent != null && agent.enabled &&
            agent.isOnNavMesh)
        {
            agent.isStopped = true;
        }
    }

    private void Start()
    {
        if (player == null || vision == null ||
            agent == null || !agent.isOnNavMesh)
        {
            Debug.LogError(
                "GuardBrain thiếu Player/Vision hoặc " +
                "Guard chưa nằm trên NavMesh.",
                this);

            enabled = false;
            return;
        }

        ready = true;
        Enter(Mode.Patrol);
    }

    private void Update()
    {
        if (!ready || !agent.isOnNavMesh ||
            Time.timeScale <= 0f)
            return;

        if (Time.time >= nextSenseAt)
        {
            nextSenseAt = Time.time + senseEvery;

            if (vision.CanSee(player))
            {
                lastSeenPosition = player.position;
                lastSeenTime = Time.time;

                if (state == Mode.OpenDoor)
                {
                    // Hoàn thành mở cửa trước,
                    // rồi theo mục tiêu Chase.
                    resumeAfterDoor = Mode.Chase;
                }
                else if (state != Mode.Blocked &&
                         state != Mode.Chase)
                {
                    Enter(Mode.Chase);
                }
            }
        }

        switch (state)
        {
            case Mode.Patrol:
                TickPatrol();
                break;
            case Mode.Investigate:
                TickInvestigate();
                break;
            case Mode.Chase:
                TickChase();
                break;
            case Mode.Search:
                TickSearch();
                break;
            case Mode.OpenDoor:
                TickDoor();
                break;
            case Mode.Blocked:
                TickBlocked();
                break;
        }

        // Không tìm cửa khi đang chờ cửa hoặc bị chặn.
        if (state != Mode.OpenDoor &&
            state != Mode.Blocked &&
            !agent.isStopped &&
            agent.hasPath &&
            !agent.pathPending &&
            Time.time >= nextDoorSenseAt)
        {
            nextDoorSenseAt = Time.time + 0.10f;
            TryStartDoorInteraction();
        }
    }

    private void OnNoise(NoiseEvent sound)
    {
        if (!ready || !isActiveAndEnabled ||
            sound.Source == gameObject ||
            Time.timeScale <= 0f)
            return;

        // Chase có ưu tiên cao hơn tiếng động.
        if (state == Mode.Chase ||
            state == Mode.OpenDoor ||
            state == Mode.Blocked)
            return;

        float radius = Mathf.Min(
            sound.Radius, maxHearingRadius);

        if ((sound.Position - transform.position)
            .sqrMagnitude > radius * radius)
            return;

        investigatePosition = sound.Position;

        if (state == Mode.Investigate)
        {
            TrySetDestination(investigatePosition);
        }
        else
        {
            Enter(Mode.Investigate);
        }
    }

    private void TickPatrol()
    {
        if (patrolPoints == null ||
            patrolPoints.Length == 0)
            return;

        if (ReachedDestination())
        {
            patrolIndex =
                (patrolIndex + 1) % patrolPoints.Length;

            SetPatrolDestination();
        }
    }

    private void TickInvestigate()
    {
        if (ReachedDestination())
        {
            lastSeenPosition = investigatePosition;
            Enter(Mode.Search);
        }
    }

    private void TickChase()
    {
        if (Time.time - lastSeenTime >
            loseSightAfter)
        {
            Enter(Mode.Search);
            return;
        }

        if (Time.time >= nextRepathAt)
        {
            nextRepathAt =
                Time.time + repathEvery;

            // Chỉ di chuyển tới vị trí cuối
            // thật sự thấy, không theo player xuyên tường.
            if (!TrySetDestination(lastSeenPosition))
            {
                Enter(Mode.Search);
            }
        }
    }

    private void TickSearch()
    {
        if (searchArrivedAt < 0f)
        {
            if (!ReachedDestination())
                return;

            searchArrivedAt = Time.time;
            agent.isStopped = true;
        }

        if (Time.time - searchArrivedAt >=
            searchDwell)
        {
            Enter(Mode.Patrol);
        }
    }

    private void TickDoor()
    {
        if (activeDoor == null)
        {
            ResumeAfterDoor();
            return;
        }

        if (activeDoor.IsPassable)
        {
            ResumeAfterDoor();
            return;
        }

        if (activeDoor.IsLocked ||
            Time.time - doorStartAt > maxDoorWait)
        {
            Enter(Mode.Blocked);
        }
    }

    private void TickBlocked()
    {
        if (activeDoor == null)
        {
            Enter(Mode.Patrol);
            return;
        }

        // Blocked chỉ được phục hồi khi cửa
        // thực sự được mở khóa/giải quyết.
        if (activeDoor.IsPassable ||
            !activeDoor.IsLocked)
        {
            if (activeDoor.TryOpen(gameObject))
            {
                doorStartAt = Time.time;
                Enter(Mode.OpenDoor);
            }
        }
    }

    private void TryStartDoorInteraction()
    {
        Vector3 heading =
            agent.steeringTarget - transform.position;

        heading.y = 0f;

        if (heading.sqrMagnitude < 0.01f)
            return;

        heading.Normalize();

        int count = Physics.OverlapSphereNonAlloc(
            transform.position,
            doorSenseRange,
            nearbyDoors,
            doorLayer,
            QueryTriggerInteraction.Ignore);

        WorldDoor candidate = null;
        float closestAhead = float.MaxValue;

        for (int i = 0; i < count; i++)
        {
            Collider collider = nearbyDoors[i];

            if (collider == null)
                continue;

            WorldDoor door =
                collider.GetComponentInParent<WorldDoor>();

            if (door == null || door.IsPassable)
                continue;

            Vector3 offset =
                door.ApproachPoint - transform.position;

            offset.y = 0f;

            float ahead =
                Vector3.Dot(offset, heading);

            Vector3 lateral =
                offset - heading * ahead;

            if (ahead <= 0f ||
                ahead > doorSenseRange ||
                lateral.magnitude >
                    doorLateralTolerance ||
                ahead >= closestAhead)
                continue;

            candidate = door;
            closestAhead = ahead;
        }

        if (candidate == null)
            return;

        activeDoor = candidate;
        resumeAfterDoor = state;
        doorStartAt = Time.time;

        Enter(Mode.OpenDoor);

        if (!activeDoor.TryOpen(gameObject))
        {
            Enter(Mode.Blocked);
        }
    }

    private void ResumeAfterDoor()
    {
        activeDoor = null;
        Enter(resumeAfterDoor);
    }

    private void Enter(Mode next)
    {
        if (stateInitialized && state == next)
            return;

        Mode before = state;
        state = next;
        stateInitialized = true;

        if (logTransitions)
        {
            Debug.Log(
                "[Guard] " + name +
                ": " + before + " -> " + next,
                this);
        }

        if (next == Mode.OpenDoor ||
            next == Mode.Blocked)
        {
            agent.isStopped = true;

            if (next == Mode.Blocked)
                Debug.LogWarning(
                    "Guard bị chặn bởi cửa/timeout. " +
                    "Cần mở khóa hoặc chọn route khác.",
                    this);

            return;
        }

        agent.isStopped = false;

        switch (next)
        {
            case Mode.Patrol:
                SetPatrolDestination();
                break;

            case Mode.Investigate:
                TrySetDestination(investigatePosition);
                break;

            case Mode.Chase:
                nextRepathAt = 0f;
                break;

            case Mode.Search:
                searchArrivedAt = -1f;

                if (!TrySetDestination(lastSeenPosition))
                {
                    // Không có NavMesh mục tiêu:
                    // kết thúc Search sau khoảng chờ,
                    // không spam SetDestination mỗi frame.
                    searchArrivedAt = Time.time;
                    agent.ResetPath();
                }
                break;
        }
    }

    private void SetPatrolDestination()
    {
        if (patrolPoints == null ||
            patrolPoints.Length == 0)
        {
            agent.ResetPath();
            return;
        }

        // Bỏ qua các waypoint null/ngoài NavMesh.
        for (int attempts = 0;
             attempts < patrolPoints.Length;
             attempts++)
        {
            Transform point = patrolPoints[patrolIndex];

            if (point != null &&
                TrySetDestination(point.position))
                return;

            patrolIndex =
                (patrolIndex + 1) % patrolPoints.Length;
        }

        Debug.LogWarning(
            "Không có waypoint tuần tra nào hợp lệ.",
            this);

        agent.ResetPath();
    }

    private bool TrySetDestination(Vector3 desired)
    {
        if (!agent.enabled || !agent.isOnNavMesh)
            return false;

        if (!NavMesh.SamplePosition(
            desired,
            out NavMeshHit hit,
            1.25f,
            agent.areaMask))
        {
            return false;
        }

        return agent.SetDestination(hit.position);
    }

    private bool ReachedDestination()
    {
        if (agent.pathPending ||
            agent.pathStatus !=
                NavMeshPathStatus.PathComplete)
            return false;

        if (float.IsInfinity(agent.remainingDistance))
            return false;

        return agent.remainingDistance <=
            Mathf.Max(
                arrivalRadius,
                agent.stoppingDistance);
    }
}
```

### 8.3. Điểm quan trọng khi đọc script

**Một nơi chuyển mode:** `Enter(next)` thiết lập `agent.isStopped` và đích mới cho mỗi state. Không viết `SetDestination` độc lập ở 6 script rồi phải đoán script nào thắng.

**Không đuổi xuyên tường:** Guard chỉ cập nhật `lastSeenPosition` khi `GuardVision.CanSee` trả true. Sau khi mất LOS, nó có thể tiếp tục đi tới vị trí cuối, nhưng không được lấy `player.position` mới xuyên tường như một vị trí “nhìn thấy”.

**Không tính lại path mỗi Update:** `TickChase` chỉ gọi `TrySetDestination` sau `repathEvery`. Đây là cách giảm số yêu cầu pathfinding; tần suất tối ưu thực tế tùy số NPC và tốc độ player.

**OpenDoor là trạng thái ngắt tạm:** trước khi mở, lưu `resumeAfterDoor`. Nếu trong lúc mở camera guard vẫn thấy player, chuyển mục tiêu sau cửa sang Chase. Khi `WorldDoor.IsPassable` thành true, `ResumeAfterDoor` trở về mode cần thiết và gọi lại routing tương ứng.

**Blocked là failure path có chủ đích:** guard dừng khi cửa khóa hoặc animation quá thời hạn. Khi cửa được mở khóa, `TickBlocked` thử lại; nếu có nhiều tuyến thay thế, sản phẩm cần logic route planning riêng thay vì chỉ chờ.

**Phát tiếng động qua event:** subscription ở `OnEnable`, unsubscribe ở `OnDisable`. Guard không giữ tham chiếu mạnh đến toàn bộ nguồn ồn trong scene. Nhưng **event static vẫn cần quản lý lifecycle** khi nhiều sessions/scenes; demo có reset trong NoiseBus.

**Stop khi disable:** NavMeshAgent có thể tiếp tục tự đi nếu bạn chỉ disable `GuardBrain` mà không stop nó. Demo đặt `isStopped = true` trong `OnDisable` rồi resume có điều kiện trong `OnEnable`.

### 8.4. Những giới hạn phải biết của GuardBrain demo

Mã hướng tới **đường tuần tra và phòng thử đơn giản**, không giả định đã xử lý mọi trường hợp:

- `NavMesh.SamplePosition` tìm điểm gần NavMesh nhưng **không bảo đảm full path**; `SetDestination` thành công cũng chưa bảo đảm `pathStatus = PathComplete`. Nếu path là `Partial/Invalid`, cần watchdog/fallback/route replanning. Bản lab yêu cầu các waypoint và goal **cùng vùng NavMesh đi tới được**.
- `TryStartDoorInteraction` chọn cửa có collider gần theo `steeringTarget` và lệch ngang nhỏ. Trong hành lang nhiều cửa, cửa lệch khỏi điểm root, hoặc góc NavMesh lớn, thuật toán chọn cửa cần mở rộng bằng **portal/OffMeshLink/interaction nodes**.
- Buffer 16 colliders của `OverlapSphereNonAlloc` có thể thiếu candidates nếu vùng quá đông; khi đó cần tăng buffer/pooling và kiểm `count == buffer.Length`.
- `GuardVision.CanSee` gọi theo timer, nhưng thuật toán quyết định còn chạy trong `Update`. Nếu game thật cần deterministic server AI, nên dùng **fixed simulation tick** hoặc hệ scheduler, không sao chép nguyên logic Time.time.
- Khi đổi scene/Unload guard, reference `player` hoặc `activeDoor` có thể bị hủy; code xử lý activeDoor null trong door states, nhưng **nếu player bị destroy cần rebind** theo hệ session/spawn.
- Guard không tấn công player khi tới gần; đó là **nhiệm vụ gameplay khác** với điều hướng truy đuổi. Có thể thêm `Attack` state, cooldown, range, damage authority và animation events sau.
- `NavMeshAgent` và animator chưa được nối bằng animation parameters; sample di chuyển theo Agent, không dùng root motion.
- `TryOpen(GameObject requester)` ở demo chưa kiểm faction/access key. Với cửa có quyền truy cập thật, chuyển sang một policy **CanOpen(requester)** và thêm tests.

### 8.5. Hai tình huống có thể khiến state chưa tiến triển

**Path partial/invalid:** `ReachedDestination` chỉ trả true khi `PathComplete`. Nếu waypoint nằm ở vùng NavMesh tách biệt, guard có thể đứng chờ mãi trong Patrol/Investigate. Đây là dấu hiệu cần kiểm pathStatus và fail-safe timeout — **không tăng chase repath frequency để che lỗi NavMesh**.

**Search đang chờ nhưng có tiếng động mới:** `OnNoise` chuyển sang Investigate và đặt đích mới. Trong demo, `Search` không quay đầu quét môi trường bằng animation; chỉ đứng/quan sát trong thời hạn. Muốn diễn hoạt scanning, thêm animation/rotation riêng, nhưng giữ logic nhận diện và timer một cách nhất quán.

## 9. Tích hợp scene theo một đường kiểm thử tăng dần

### 9.1. Giai đoạn A — cho guard tuần tra khi chưa có player

Thực hiện theo thứ tự:

1. Đặt `Floor` và `Walls`, tạo/bake NavMesh cho đúng agent type.
2. Đặt `Guard_01` ngay trên NavMesh, thêm `NavMeshAgent`.
3. Tạo `Patrol_0/1/2`, gán theo đúng thứ tự vào `GuardBrain.patrolPoints`.
4. Tạo player tạm đứng yên nhưng nằm ngoài viewDistance; gán reference để tránh GuardBrain báo thiếu.
5. Gán `GuardVision` và eye transform cho GuardBrain.
6. Để `Door_A` chưa tham gia tuyến đi hoặc đặt nó ở trạng thái đã mở, kiểm Patrol trước.
7. Chạy Play; xem AI đi đủ ba waypoint và lặp.
8. Nếu đứng yên, xem `NavMeshAgent.isOnNavMesh`, `hasPath`, `pathPending`, `pathStatus`, `remainingDistance`; không vội thêm code “teleport đến điểm”.

Chỉ khi AC-01 PASS mới đưa thêm tiếng động, Chase và cửa. Việc kết hợp nhiều hệ chưa kiểm độc lập sẽ khiến debug khó hơn.

### 9.2. Giai đoạn B — tầm nhìn và truy đuổi

1. Player có `CharacterController` và `PlayerMovementAndNoise`; nếu không cần kiểm tiếng động ngay, tạm đặt footstep radius = 0.
2. Gán Player transform cho `GuardBrain.player`.
3. Đặt một child `Eye` ở độ cao khoảng 1,6m phía trên Guard.
4. Gán `Eye` cho `GuardVision.eye`, chọn `occluderMask = WorldOccluder + Door`.
5. Đặt player trước Guard, không có tường: quan sát chuyển `Patrol → Chase`.
6. Đưa player sau tường: sau `loseSightAfter≈1,2s`, Guard chuyển `Chase → Search`.
7. Để Guard tới vị trí nhìn thấy cuối; sau khoảng `searchDwell≈2,5s`, nó quay lại Patrol.
8. Cho player xuất hiện lại khi Guard đang Search: ưu tiên Chase phải thắng.
9. Đặt player **sau lưng Guard**: cảm biến góc nhìn phải chặn phát hiện dù rất gần, trừ khi game có cảm biến nghe khác.

Nếu guard quay theo hướng chuyển động do NavMeshAgent, `transform.forward` thay đổi theo thời gian, và nón nhìn trong Scene View cũng đổi. Khi Animator hoặc game script quay model khác với root NavMeshAgent, xác định rõ **hướng sensor dùng root hay eye/model rotation**. Đừng mặc định model nhìn sang trái nghĩa là `transform.forward` của guard cũng đã xoay.

### 9.3. Giai đoạn C — điều tra tiếng động

1. Bật footstep radius = 6m trên `PlayerMovementAndNoise`.
2. Cho player đi ở sau tường nhưng đủ gần guard; line-of-sight vẫn false.
3. Quan sát `Patrol → Investigate`, guard chạy tới vị trí tiếng động.
4. Nếu player tiếp tục bước và phát nhiều noises, mục tiêu Investigate có thể được cập nhật; thử cho player **đứng yên** để guard đến nơi.
5. Khi tới vị trí noise, Guard chuyển Search, tìm kiếm xong quay Patrol.
6. Nếu trong lúc Investigate player bước ra trước mặt Guard, chuyển sang Chase ngay.
7. Kiểm tiếng động cửa khi một Guard mở cửa có thể kích hoạt Guard thứ hai ở gần, nhưng không khiến guard đang OpenDoor đổi nhiệm vụ.

**Đây chưa phải hệ nghe âm thanh xuyên tường vật lý chính xác.** Demo chỉ xét khoảng cách/radius. Trong game thật, độ lớn âm thanh, vật liệu tường, trạng thái cửa, tầng lầu và độ ưu tiên các noise sources cần dữ liệu/thuật toán riêng.

### 9.4. Giai đoạn D — cửa tương tác

Tạo prefab `Door_A`:

- Root đặt tại **giữa hành lang**; có `WorldDoor`.
- Child `DoorPivot` có trục quay ở bản lề và MeshRenderer.
- `BlockingCollider` làm vật cản khi đóng, thuộc layer Door; bảo đảm raycast nhận biết.
- Collider không bị bake thành vật cản tĩnh trong đường NavMesh xuyên hành lang.
- `DoorPivot` được gán vào `WorldDoor.doorVisual`, collider được gán vào `blockingCollider`.
- GuardBrain `doorLayer` bật Door, `doorSenseRange≈1,8m`, `doorLateralTolerance≈0,9m`.
- Chọn waypoint Patrol_1 nằm ở **phía bên kia cửa** để guard có lý do tiếp cận.

Chạy lần lượt:

1. Cửa **unlocked**: guard tới gần, chuyển OpenDoor, `isStopped=true`; visual mở trong ~0,7s; collider bị disable; guard đi tiếp.
2. Cửa **locked**: guard chuyển Blocked, dừng; không đi xuyên cửa.
3. Giữa khi Blocked, dùng một script trigger/Inspector test để gọi `SetLocked(false)`: guard thử mở và resume sau khi `IsPassable`.
4. Khi chase qua cửa, player có thể mất LOS do cửa đang đóng. Sau khi mở xong, guard tiếp tục hành vi Chase hoặc chuyển Search theo lastSeenTime; không “đoán vị trí player xuyên tường”.
5. Vô hiệu hóa GuardBrain giữa lúc di chuyển: Agent dừng và không tiếp tục hoạt động nhờ các callback cũ.
6. Hủy Door hoặc đổi scene khi guard đang OpenDoor: code cần xử lý null reference; tùy game có thể quay Patrol hoặc chuyển state recovery.

**Đừng dùng tường door collider làm NavMeshObstacle carved trong giai đoạn D** nếu chưa có logic link/portal. Nếu bake/carve một đường chặn hoàn toàn, guard có thể không còn steeringTarget đi qua cửa và bộ dò cửa không kích hoạt. Đó là **vấn đề thiết kế topology**, không phải lỗi quay cửa.

### 9.5. Trình tự trao đổi giữa các hệ

```mermaid
sequenceDiagram
    participant P as Player
    participant N as NoiseBus
    participant V as GuardVision
    participant B as GuardBrain
    participant A as NavMeshAgent
    participant D as WorldDoor

    P->>N: Publish(footstep pos, radius)
    N-->>B: OnNoise(noise event)
    B->>A: SetDestination(investigate pos)
    B->>V: CanSee(player) định kỳ
    V-->>B: true / false
    B->>A: SetDestination(lastSeen pos) nếu Chase
    B->>B: Tìm cửa trên hướng steeringTarget
    B->>A: isStopped = true
    B->>D: TryOpen(requester)
    D-->>B: accepted / locked
    D->>D: Animate, disable blocker
    B->>D: IsPassable?
    D-->>B: true
    B->>A: Resume + SetDestination theo state
```

Dữ liệu chỉ đi theo hợp đồng cần thiết: **Player không điều khiển Guard**, `WorldDoor` không biết mình đang nằm trên một tuyến tuần tra cụ thể, `GuardVision` không tự ra lệnh đi. Khi gameplay designer yêu cầu thay độ nhạy tiếng động hoặc thời gian mất dấu, có thể chỉnh thông số mà không đổi cấu trúc scene.

## 10. Bộ kiểm thử đúng logic trước khi tối ưu

### 10.1. Kiểm thử Edit Mode cho phép toán cảm biến

Phần toán học `GuardSenseMath` không cần NavMesh hoặc scene để kiểm vài trường hợp điển hình. Tạo `Assets/Tests/EditMode/GuardSenseMathTests.cs` trong test assembly có **NUnit** và tham chiếu runtime assembly tương ứng:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class GuardSenseMathTests
{
    [Test]
    public void TargetInFrontWithinRange_IsInside()
    {
        bool visibleCone = GuardSenseMath.InsidePlanarCone(
            Vector3.zero,
            Vector3.forward,
            new Vector3(0f, 0f, 5f),
            10f,
            90f);

        Assert.IsTrue(visibleCone);
    }

    [Test]
    public void TargetBehind_IsOutside()
    {
        bool visibleCone = GuardSenseMath.InsidePlanarCone(
            Vector3.zero,
            Vector3.forward,
            new Vector3(0f, 0f, -3f),
            10f,
            110f);

        Assert.IsFalse(visibleCone);
    }

    [Test]
    public void TargetOutsideDistance_IsOutside()
    {
        bool visibleCone = GuardSenseMath.InsidePlanarCone(
            Vector3.zero,
            Vector3.forward,
            new Vector3(0f, 0f, 12f),
            10f,
            110f);

        Assert.IsFalse(visibleCone);
    }

    [Test]
    public void SideTargetOutsideNarrowCone_IsOutside()
    {
        bool visibleCone = GuardSenseMath.InsidePlanarCone(
            Vector3.zero,
            Vector3.forward,
            new Vector3(5f, 0f, 1f),
            10f,
            60f);

        Assert.IsFalse(visibleCone);
    }
}
```

**Cần phân biệt:** bộ test này kiểm **hình học FOV**, chưa kiểm occluder layer, `Physics.Linecast`, NPC movement hay transitions. Chúng cần Play Mode/integration test có scene, NavMesh và colliders thật.

### 10.2. Ma trận Play Mode và thử thủ công

| ID | Chuẩn bị | Kỳ vọng | Nhóm lỗi nếu FAIL |
| --- | --- | --- | --- |
| P01 | Không có player trong tầm; 3 waypoint. | Patrol chạy vòng, không đứng chờ. | NavMesh/waypoint/arrival. |
| P02 | Player trước guard trong 8m, không tường. | Chase xuất hiện sau sensor tick. | References/FOV/layer. |
| P03 | Player sau tường layer WorldOccluder. | Không bắt đầu Chase qua tường. | Linecast/mask. |
| P04 | Player sau lưng trong 2m. | Vision false theo angle. | Forward/cone. |
| P05 | Player cách >10m. | Vision false theo distance. | Range/units. |
| P06 | Player nhìn thấy rồi khuất sau tường. | Đuổi tới lastSeenPos, mất dấu → Search. | Memory/repath. |
| P07 | Search hết 2,5s, không thấy/nghe gì. | Quay Patrol. | Timer/state reset. |
| P08 | Noise trong 6m nhưng khuất tầm nhìn. | Patrol → Investigate. | Event/hearing radius. |
| P09 | Noise ngoài hearing radius. | Không đổi state. | Distance/threshold. |
| P10 | Noise mới khi Chase. | Không ghi đè lastSeenPos bằng noise. | Priority. |
| P11 | Đang Investigate, player hiện ra trước mặt. | Chuyển ngay Chase. | State precedence. |
| P12 | Door unlocked ở waypoint. | OpenDoor, stop, chờ IsPassable rồi đi tiếp. | Door detection/timing. |
| P13 | Door locked. | Blocked, không đi xuyên. | Collider/interaction gate. |
| P14 | Mở khóa sau khi Blocked. | Thử mở, resume route. | IsLocked/transition. |
| P15 | Vô hiệu hóa GuardBrain khi đang đi. | Agent dừng, event unsubscribed. | Lifecycle. |
| P16 | Bật lại GuardBrain. | Agent có thể tiếp tục mode phù hợp. | isStopped/OnEnable. |
| P17 | Unload scene/destroy door đang dùng. | Không NullReferenceException liên tục. | World object lifecycle. |
| P18 | Waypoint ra khỏi NavMesh. | Không SetDestination bừa; có cảnh báo/stop. | SamplePosition/path validation. |
| P19 | Player dùng new Input System only. | Input adapter hợp lệ, không gọi old API không hỗ trợ. | Input configuration. |
| P20 | 20 guards cùng scene. | Không spam pathfinding/Physics/log mỗi frame. | CPU/perception budget. |

Các ca P18/P20 **còn cần watchdog và công cụ profiling** trong sản phẩm thật; sample code không tự giải quyết mọi path partial. Đừng đánh dấu “P18 PASS” nếu guard chỉ đứng vô hạn không có thông báo. Đó là kịch bản cần mở rộng fail-safe.

### 10.3. Dữ liệu debug nên hiển thị

Khi QA, gắn một bảng debug nhỏ trên Guard hoặc dùng gizmos/logs để xem:

| Trường | Ví dụ lúc chạy | Ý nghĩa |
| --- | --- | --- |
| `CurrentState` | Chase | State đang thi hành. |
| `lastSeenPosition` | (7.0,0.0,3.0) | Vị trí player cuối được nhìn thấy. |
| `Time.time-lastSeenTime` | 0,28s | Còn dưới/đã vượt memory timeout? |
| `agent.isOnNavMesh` | true | Guard có surface hợp lệ? |
| `agent.pathPending` | false | Đã tính path xong chưa? |
| `agent.pathStatus` | PathComplete | Có đường hợp lệ không? |
| `agent.remainingDistance` | 4,2 | Còn bao xa đến đích hiện tại? |
| `agent.isStopped` | true | Có đang mở cửa/chờ? |
| `activeDoor.IsLocked` | false | Guard được phép mở? |
| `activeDoor.IsPassable` | false | Collider đã hết chặn chưa? |

Các dòng là **minh họa**. Không truy cập fields private từ các hệ khác bằng reflection mỗi frame; nếu cần debug view, thêm getters chỉ đọc hoặc một công cụ Editor/dev-only. Khi đo hiệu năng, tắt logging dày và overlays tốn CPU/GC.

### 10.4. Acceptance Criteria khác test implementation

Ví dụ AC-02 “không nhìn xuyên tường” không được nghiệm thu chỉ vì method `Physics.Linecast` xuất hiện trong code. Cần **đặt đúng occluder collider, đúng layer, chạy Play Mode và xem trạng thái không chuyển Chase**. Tương tự, `WorldDoor` có bool `IsPassable` chưa đủ: phải kiểm **mô hình cửa, collider và NavMeshAgent** đồng bộ ở đúng thời điểm.

Dữ liệu test cần ghi scene revision, Unity/AI Navigation version, guard/player prefab settings, build ID (nếu player test), camera/video khi hữu ích và PASS/FAIL/NOT_RUN. Đừng tự đánh dấu PASS cho các ca chưa chạy.

## 11. Đồng bộ animation, âm thanh và tương tác thực tế

### 11.1. NavMeshAgent là nguồn vận tốc của animation

Ở demo, `NavMeshAgent` cập nhật vị trí NPC. Animator có thể dùng blend parameters:

- `Speed = agent.velocity.magnitude`, đưa vào Blend Tree Idle/Walk/Run.
- `Alert = 1` khi Chase, `0` trong Patrol (hoặc phân mức khác).
- `Interact` trigger khi chuyển OpenDoor.
- `Search` trigger khi tới nơi rồi quét môi trường.

Tránh bật **root motion điều khiển vị trí** song song với NavMeshAgent mà không có một chiến lược đồng bộ được thiết kế. Nếu model animation di chuyển root một hướng, NavMeshAgent di chuyển transform một hướng khác, NPC có thể trượt chân, lệch khỏi cửa hoặc bị snap.

Một adapter hiển thị đơn giản (chỉ cần khi có Animator đã set đúng parameters):

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class GuardAnimationAdapter : MonoBehaviour
{
    [SerializeField] private Animator animator;

    private NavMeshAgent agent;

    private static readonly int SpeedHash =
        Animator.StringToHash("Speed");

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
    }

    private void Update()
    {
        if (animator == null)
            return;

        animator.SetFloat(
            SpeedHash,
            agent.velocity.magnitude,
            0.10f,
            Time.deltaTime);
    }
}
```

Đây chỉ là **adapter vận tốc**, chưa gửi `Alert/OpenDoor/Search` vì chúng cần state transition events. Trong production, nên xuất sự kiện chuyển trạng thái hoặc state snapshot có kiểm soát từ `GuardBrain` thay vì Animator phải suy state từ khoảng cách/đường đi.

### 11.2. Âm thanh người chơi và âm thanh AI không giống nhau

Một `AudioSource` phát tiếng bước chân cho người chơi nghe; `NoiseBus` truyền sự kiện logic để guard có thể điều tra. Hai kênh nên có **chung định nghĩa gameplay** về “footstep loudness/radius”, nhưng khác mục tiêu:

- Audio mixing/occlusion/reverb phục vụ tai người chơi.
- Hearing sensor phục vụ gameplay/simulation, có thể dùng radius, tags, awareness score và AI perception occlusion.
- Không lấy `AudioSource.volume` trong scene bất kỳ làm bán kính nghe gameplay nếu không có hệ chuyển đổi rõ ràng.
- Tránh để hai tiếng động phát cùng lúc nhân đôi awareness không chủ ý.

Với VFX (bụi chân, ánh đèn báo động), đăng ký phản hồi từ state transition để tránh spawn particle mỗi Update khi guard còn Chase. Nếu dùng pooling cho VFX/audio, giải phóng đúng khi guard unload hoặc scene chuyển.

### 11.3. Các tương tác môi trường cần owner rõ ràng

| Tương tác | Ai sở hữu state? | Guard được phép làm gì? |
| --- | --- | --- |
| **Cửa** | `WorldDoor` hoặc DoorService. | RequestOpen, chờ IsPassable, xử lý locked. |
| **Đòn bẩy** | Interactable/PuzzleSystem. | Thử kích hoạt nếu có quyền, chờ animation. |
| **Chuông báo động** | AlarmSystem. | Gửi sự kiện alert, không trực tiếp sửa state của mọi guard. |
| **Đồ vật đổ gây tiếng động** | Physics prop/NoiseBus. | Phát NoiseEvent dựa trên collision threshold. |
| **Nơi ẩn nấp** | Cover/VisibilitySystem. | Giảm LOS/visibility score theo vật che. |
| **Đèn bật/tắt** | Lighting/PerceptionSystem. | Thay ngưỡng sight khi gameplay quy định. |

Một interface `IWorldInteractable` có thể phù hợp khi có nhiều loại object, nhưng **không nên ép tất cả tương tác thành một hàm `Interact()` không có kết quả**. Với cửa, kết quả cần biết **accepted, locked, in-progress, passable**; với máy báo động có thể cần cooldown/permissions. Chọn hợp đồng đủ cụ thể để FSM không phải đoán kết quả.

## 12. Đo hiệu năng khi tăng số guard

### 12.1. Các nguồn chi phí

Với một guard, raycast định kỳ và SetDestination vài lần mỗi giây thường dễ quản lý. Với vài chục/hàng trăm NPC, chi phí có thể nằm ở:

- `NavMeshAgent.SetDestination` và pathfinding jobs khi nhiều NPC repath cùng frame.
- `Physics.Linecast` cho vision, đặc biệt nhiều LOS points/occluders.
- `Physics.OverlapSphereNonAlloc` để tìm doors khi agents dày đặc.
- `Animator` và skinning trên các NPC ngoài camera.
- Per-frame state checks, string logging và debug gizmos.
- `NavMeshObstacle` carving/terrain streaming khi thế giới thay đổi.
- Audio/VFX events và Instantiate/Destroy khi truy đuổi.
- Scene load/unload, NavMeshData availability và path invalidation.

**Không dùng số NPC là đại diện duy nhất cho workload**. Mười NPC chung một cửa và liên tục đổi path có thể nặng hơn nhiều so với ba mươi NPC tuần tra đều, thưa và ít tương tác.

### 12.2. A/B sensor interval và repath interval

Một ma trận gợi ý:

| Biến thể | Vision tick | Chase repath | Số NPC | Điều quan sát |
| --- | --- | --- | ---: | --- |
| A — thường xuyên | 0,02 s | 0,05 s | 20 | Phản ứng nhanh nhưng nhiều queries/jobs. |
| B — cân bằng | 0,12 s | 0,30 s | 20 | Đánh đổi latency và chi phí. |
| C — thưa | 0,30 s | 0,75 s | 20 | Dễ nhìn thấy độ trễ nhận biết/corner-cut. |

Chạy trên **cùng thiết bị đích**, cùng player path, scene/camera, build settings, số vật cản và số lượt. Ghi:

- CPU p50/p95/p99 frame time và AI/nav CPU markers;
- số `SetDestination`/sec, `Linecast`/sec, `OverlapSphereNonAlloc`/sec;
- độ trễ từ lúc player vào FOV đến lúc Guard chuyển Chase;
- tỷ lệ Guard đi được waypoint, xử lý Door thành công;
- số animation/physics hitches và peak memory;
- `GC.Alloc` / log overhead trong build Development.

**Số liệu giả định, không phải đo Unity:**

| Biến thể | CPU AI budget p95 | Nhận ra player p95 | Tỷ lệ tương tác cửa thành công |
| --- | ---: | ---: | ---: |
| A | 2,9 ms | 0,06 s | 100% |
| B | 1,3 ms | 0,24 s | 100% |
| C | 0,8 ms | 0,60 s | 95% |

Bảng chỉ minh họa **sự đánh đổi**, không chứng minh B tối ưu cho mọi game. Nếu FPS target 60, tổng frame budget khoảng **16,67 ms**, nhưng CPU AI chỉ là một phần, còn render/physics/animation/GC. Không cộng các metric p95 khác phân bố thành một frame p95 duy nhất.

### 12.3. Tối ưu sau khi thấy bottleneck

- **Stagger ticks:** các guard có offset sense time thay vì đồng loạt raycast trong cùng frame.
- **Cache references:** gán Transform/Collider/Animator, không `Find` trong Update.
- **NonAlloc queries:** demo dùng buffer Collider[] để hạn chế allocations, nhưng cần phát hiện khi buffer đầy; query vẫn tốn CPU.
- **Path throttling:** chỉ repath theo khoảng thời gian/đổi mục tiêu đáng kể, không `SetDestination(player.position)` vô điều kiện mỗi frame.
- **Distance-based LOD AI:** NPC xa giảm tần suất perception/animation nếu gameplay cho phép, nhưng không làm mất detection của guard quan trọng.
- **Object pooling:** với guard spawned thường xuyên; reset mode, subscriptions và NavMesh position đúng.
- **Spatial index:** chia khu vực cho tiếng động và sensor nếu nhiều NPC, tránh phát global event rồi buộc mọi guard xử lý mọi noise.
- **Profiler trước tối ưu:** kiểm Unity Profiler CPU Timeline, Physics, AI/Navigation nếu có và player GPU/Memory trên target.

Đừng thay đổi tần suất sensor trong bài test hành vi rồi so tỷ lệ phát hiện với một bản chạy tần suất khác mà không ghi điều đó; sensor rate là một phần của **gameplay semantics**, không chỉ performance config.

## 13. Các trường hợp vòng đời và kiến trúc mở rộng

### 13.1. Pause, tiếp tục và thay scene

Với game có pause menu và chuyển scene:

- `Time.timeScale = 0` khiến `Time.time` và animation/coroutines dùng scaled time ngừng tiến; code GuardBrain bỏ xử lý `Update` khi timeScale ≤ 0, door animation cũng chờ.
- Nếu dự án dùng animation/update **unscaled time**, cửa có thể vẫn mở khi AI đã pause. Cần chọn chính sách pause **cho cả gameplay, NavMesh, animation và âm thanh**.
- `OnDisable` GuardBrain gỡ `NoiseBus.Emitted`; sau khi guard prefab bị unload, event bus không được giữ callback tới object đã hủy.
- Nếu GameObject của player/door ở scene khác bị hủy trước Guard, cần cơ chế **rebind/notification**; check `UnityEngine.Object == null` khi truy cập Unity objects, không lưu một reference giả là còn sống.
- Khi unload additive scene chứa NavMeshData, những NPC còn sống có thể mất đường đi; phải chọn vùng unload theo **lifetime của cả agent/navmesh/interaction objects**.
- Khi reload một level, không tái sử dụng `lastSeenPosition` của phiên trước trừ khi game thực sự cần nhớ.
- Nếu một guard được pooling thay vì Destroy, reset event subscriptions, target, path, state, timers và door reservations; không mang `Blocked` từ lần spawn trước vào bản mới.

**Đừng reset bằng cách gọi `transform.position = spawn` mỗi frame** trong khi NavMeshAgent vẫn điều khiển vị trí. Nếu cần teleport qua scene hoặc respawn, dùng `agent.Warp(validNavMeshPosition)` trong điều kiện agent đang ở NavMesh phù hợp và kiểm return value; sau đó reset path/state theo thiết kế.

### 13.2. Đường đi không đầy đủ và các mục tiêu không với tới

`NavMeshAgent.SetDestination` trả true có thể chỉ cho biết **yêu cầu được chấp nhận**, không chứng minh path đã đầy đủ. Sau khi `pathPending=false`, đọc:

- `pathStatus == PathComplete`: đường tới target đủ theo hệ NavMesh hiện tại.
- `PathPartial`: chỉ tới được một đoạn, thường do đảo NavMesh, barrier, area mask.
- `PathInvalid`: không có path hợp lệ/đích không hợp lệ.

Trong game thật, nên đặt **watchdog timeout** cho Patrol/Investigate/Chase khi route không hoàn thành và có state recovery rõ: thử waypoint khác, quay về điểm an toàn, gửi yêu cầu tương tác link, hoặc báo mission blocked. Không để guard đứng vĩnh viễn vì `ReachedDestination` chỉ nhận PathComplete.

**Đặc biệt với cửa:** bản demo giả định NavMesh đi xuyên được khi cửa mở, nên guard vẫn có steeringTarget hướng vào cửa. Nếu bạn dùng `NavMeshObstacle.carving` cho cửa đóng, **đích có thể trở thành PathPartial** trước khi guard đến đủ gần. Cần hệ **door portal/OffMeshLink** hoặc bộ lập kế hoạch xác định “lối này mở được” thay vì chỉ tăng `doorSenseRange`.

### 13.3. Race condition khi nhiều guard mở cùng một cửa

Mã WorldDoor có `opening` và `IsPassable`, nên lời gọi `TryOpen` thứ hai khi đang mở trả true, không chạy animation hai lần. Tuy nhiên game thực tế còn cần:

- số NPC cùng đứng chờ và vùng tránh ùn tắc;
- vị trí **approach/exit** hai bên cửa;
- animation cửa mở theo hướng phù hợp;
- đóng cửa khi không có người ở lối;
- xử lý một NPC bị chết/destroy khi đang chờ;
- phân quyền/faction, khóa/mở khóa theo puzzle;
- timeout và retry khi door animation/collider không hoàn tất;
- đồng bộ trạng thái cửa khi loading/unloading scenes;
- persistence của trạng thái cửa trong save game.

Nếu guard A đang Chase còn guard B đang Patrol, hai NPC cùng mở cửa không nên “sở hữu” trạng thái passable riêng. `WorldDoor` hoặc DoorService là **nguồn sự thật duy nhất**; mỗi guard chỉ giữ nhu cầu tương tác của mình.

### 13.4. Kẻ địch tấn công và quyền điều khiển gameplay

Thiết kế truy đuổi không tự giải quyết combat. Để thêm `Attack`:

1. Xác định `attackRange` và kiểm LOS/range theo đúng logic game.
2. Đặt cooldown, animation windup, active frames và recover.
3. Chỉ áp damage khi có **authority** hợp lệ (single-player server/local authoritative, hoặc server trong multiplayer).
4. Tránh callback animation phát hit nhiều lần khi blend/interrupt.
5. Quy định khi player đi khỏi range/mất LOS thì quay lại Chase hay Search.
6. Không đặt `agent.SetDestination` và root motion tấn công cùng nắm quyền transform.

Trong multiplayer, **server-authoritative AI** thường là điểm bắt đầu phù hợp để bảo đảm player không gian lận detection/path/damage; client chỉ nhận trạng thái/animation/position theo cơ chế netcode của game. `NoiseBus` static trong process của một client **không phải** hệ network replication.

### 13.5. Tổ chức prefab, dữ liệu và kiểm soát phiên bản

Một bố cục project dễ bàn giao:

```text
Assets/
  Game/
    Scenes/
      WarehouseStealthLab.unity
    AI/
      GuardSenseMath.cs
      GuardVision.cs
      GuardBrain.cs
      GuardAnimationAdapter.cs
      NoiseBus.cs
    Interactables/
      WorldDoor.cs
    Player/
      PlayerMovementAndNoise.cs
    Prefabs/
      Guards/
        Guard_01.prefab
      Doors/
        Door_A.prefab
    NavMesh/
      (NavMesh data / surface settings của project)
    Tests/
      EditMode/
        GuardSenseMathTests.cs
```

Đây là **cấu trúc minh họa**, không phải yêu cầu cố định theo package. Khi chia assemblies, tham chiếu hợp lệ nên đi theo chiều **Core/AI contracts → Gameplay systems**, còn Editor/test assemblies mới tham chiếu runtime; tránh phụ thuộc UnityEditor ở player.

Source control nên lưu scene, prefab, scripts, NavMesh asset/config nếu workflow tạo ra và `.meta` để giữ GUID references. Với multi-scene navigation, ghi rõ NavMeshData nào thuộc scene nào. Khi đổi input package hoặc AI Navigation version, test lại controls/path thay vì dựa vào kết quả cũ.

## 14. Troubleshooting theo triệu chứng

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm và khắc phục |
| --- | --- | --- |
| Guard đứng yên từ đầu | Chưa bake NavMesh, spawn ngoài mesh, reference thiếu. | Kiểm `isOnNavMesh`, Inspector refs và NavMeshSurface. |
| Điểm tuần tra không tới được | Waypoint ngoài/khác NavMesh island hoặc agent area mask sai. | `NavMesh.SamplePosition` và kiểm PathComplete/Partial. |
| Guard đi qua tường | NavMesh bake không có tường, Collider/radius không khớp. | Bake geometry/layers đúng, kiểm agent radius. |
| Guard nhìn xuyên tường | Tường không ở occluderMask hoặc thiếu collider. | Kiểm layer `WorldOccluder` và Physics.Linecast. |
| Không phát hiện player trước mặt | Eye null, mask gồm Player/Guard, góc/height sai. | Xem Gizmos/targetAimHeight, thử trong FOV với LOS trống. |
| Player ở sau vẫn bị Chase | Noise trigger Investigate hoặc forward trục sai, trước đó guard đã nhìn thấy. | Phân biệt state Chase với Investigate, xem lastSeenTime và cone. |
| Guard liên tục đổi Chase/Search | Tầm nhìn chập chờn ở mép FOV, loseSightAfter quá thấp. | Đặt hysteresis/memory hợp lý, tránh LOS mask không ổn định. |
| Guard biết chính xác player sau tường | `SetDestination(player.position)` chạy khi không có LOS. | Chỉ cập nhật `lastSeenPosition` khi sensor thấy thật. |
| Guard đuổi nhưng đi giật | SetDestination mỗi frame, CPU path queue quá dày. | Throttle repath, profile AI/Navigation và steering. |
| Nghe âm thanh xuyên quá xa | Noise radius/nguồn sự kiện sai hoặc không lọc theo khoảng cách. | So `maxHearingRadius`, event position/source và squared distance. |
| Một tiếng bước chân kích hoạt nhiều lần | Player Publish mỗi frame hoặc event handlers đăng ký trùng. | Footstep cadence; OnEnable/OnDisable event lifecycle. |
| AI không nghe sau scene reload | NoiseBus listeners bị reset hoặc guard chưa OnEnable. | Kiểm subscription/lifetime, khởi tạo theo session. |
| Guard đi xuyên cửa đóng | NavMeshAgent không được interaction gate stop; layer Door thiếu. | Kiểm OverlapSphereNonAlloc/steeringTarget, Door blocker. |
| Guard không tới gần cửa | Door bị bake/carve thành barrier, path Partial. | Thiết kế NavMesh có portal có thể mở hoặc interaction link. |
| Cửa xoay sai | Visual pivot đặt sai, mesh và collider không cùng hierarchy. | Sửa hinge/prefab, kiểm collider trong Scene View. |
| Cửa mở nhưng Guard vẫn dừng | `IsPassable` chưa true, collider sai hoặc state không resume. | Log Door/Guard, xác nhận khóa và open coroutine hoàn tất. |
| Guard đi khi cửa vẫn đang mở | Code resume ngay khi TryOpen true, không chờ passable. | Chỉ resume khi `IsPassable`; mẫu đã tách hai trạng thái. |
| Door locked làm guard kẹt vĩnh viễn | Không có path recovery/unlock event. | Dự kiến Blocked hoặc triển khai route khác, không đi xuyên. |
| Guard treo khi tới tiếng động | Search target không có PathComplete. | Watchdog `pathStatus` và fallback khi không có đường. |
| Pause nhưng AI/door vẫn chạy | Hệ dùng unscaled time hoặc NavMesh không bị stop theo policy. | Thống nhất time source, state pause và animation/coroutine. |
| Disable guard nhưng nó còn di chuyển | Chỉ tắt MonoBehaviour, NavMeshAgent vẫn nhận path. | Stop agent trong OnDisable và resume có điều kiện. |
| Hủy Door/Player gây NullReference | Reference của scene unloaded còn được dùng. | Kiểm null, rebind theo scene/session, cleanup reservations. |
| Cửa mở gây alert cả scene | Global NoiseBus mà không lọc radius/world/faction. | Thêm world/session IDs, spatial partition và hearing filters. |
| Animator trượt chân | Root motion và NavMeshAgent cùng cập nhật transform. | Chọn một hệ authority cho movement và đồng bộ animation. |
| FPS tụt với 30 guard | Đồng loạt raycasts/path requests/logging/animators. | Stagger sensors, giảm repath và profile build thật. |

### 14.1. Thứ tự debug nhanh

1. **Scene/refs:** prefab, Transform, Inspector masks, Player, Door và waypoint hợp lệ?
2. **Navigation:** guard ở trên NavMesh, path status và steeringTarget ra sao?
3. **Sensing:** `GuardVision.CanSee`, raycast layers, noise radius, thời điểm listener?
4. **State:** current mode, lastSeenTime, investigatePosition, resumeAfterDoor?
5. **Interaction:** door layer/collider, IsLocked, IsPassable, animation/coroutine?
6. **Lifecycle:** pause, disable/re-enable, scene transitions, pooling?
7. **Performance:** số agents, tần suất queries/pathfinding, Profiler trên target?

Không sửa bằng cách “cho guard thấy player mọi lúc” hoặc “xóa Collider cửa” để cho demo trông chạy được. Hai cách này chỉ **che lỗi tương tác** và phá Acceptance Criteria.

## 15. Bài tập thực hành và tự đối chiếu

### Bài 1 — Thiết kế chuỗi trạng thái

Một guard đang Patrol. Player đi sau tường cách guard 4m, phát tiếng bước chân. Guard đến nơi tiếng động; player sau đó bước ra ngay phía trước mặt guard và chạy vào góc khuất. Hãy nêu các trạng thái theo thứ tự và dữ kiện cần lưu khi mất dấu.

### Bài 2 — Phân biệt FOV và line-of-sight

Guard nhìn về +Z, `fullViewAngle=90°`, `viewDistance=10m`. Player đứng ở (0,0,8) tương đối so với guard; một bức tường ở layer WorldOccluder cắt đoạn từ Eye đến Player. `InsidePlanarCone` và `GuardVision.CanSee` nên trả gì? Nếu bỏ bức tường ra sao?

### Bài 3 — Tính nhịp perception

Có **30 guards**, mỗi guard kiểm FOV/LOS mỗi `0,12s` (giả sử liên tục có player ở trong cone để mỗi tick thực sự Linecast). Trung bình tối đa có bao nhiêu `Linecast` mỗi giây từ nhóm này? Nếu đổi sang `0,02s` thì sao? Vì sao không nên kích hoạt cả 30 sensor cùng một frame?

### Bài 4 — Mất dấu khi truy đuổi

Guard nhìn thấy Player cuối ở thời điểm `t=5,0s` tại vị trí (8,0,6), với `loseSightAfter=1,2s`. Lần cập nhật logic ở `t=6,3s` vẫn không nhìn thấy player. Guard nên theo đích nào và chuyển sang trạng thái gì? Tại sao không dùng `player.position` lúc t=6,3?

### Bài 5 — Cửa khóa và NavMeshObstacle

Guard cần đi qua cửa đang khóa để tới waypoint. Vì sao chỉ thêm `NavMeshObstacle.carving=true` vào cửa có thể khiến cơ chế dò cửa theo `agent.steeringTarget` không hoạt động? Hãy đề xuất hai phương án thiết kế hợp lệ.

### Bài 6 — Sự kiện tiếng động và vòng đời

Trong `OnEnable`, Guard đăng ký `NoiseBus.Emitted += OnNoise` nhưng không gỡ ở `OnDisable`. Khi scene unload rồi load lại nhiều lần, có thể phát sinh vấn đề gì? Sửa ở đâu và cần cân nhắc thêm gì khi tắt Domain Reload?

### Bài 7 — Thiết kế kiểm thử

Một tester chỉ quan sát guard tới gần Player, rồi đánh dấu “AI hoàn thành”. Hãy nêu tối thiểu tám ca bổ sung bắt buộc để nghiệm thu **tuần tra, truy đuổi và môi trường**, trong đó có ít nhất một ca pause/scene và một ca performance.

### Bài 8 — Quy tắc ưu tiên

Guard đang Chase nhưng nghe một NoiseEvent từ cửa mở ở phía ngược lại. Trong ví dụ này nên xử lý thế nào? Nếu một NPC khác đang Patrol nghe cùng sự kiện và đủ gần, nó xử lý ra sao? Tại sao?

### Bài 9 — Tách nguồn movement

Một guard có `NavMeshAgent` đi tới waypoint và Animator dùng root motion đi ngược lại. Kết quả có thể là gì? Đề xuất cách đồng bộ đơn giản và nêu một dữ liệu Animator nên nhận từ Agent.

### Gợi ý tự đối chiếu

**Bài 1:** `Patrol → Investigate → Search` khi tới nơi noise, hoặc `Investigate → Chase` ngay khi thấy player trước lúc điều tra xong; sau khi player khuất, `Chase → Search → Patrol` nếu không thấy lại. Lưu `lastSeenPosition/time` đúng thời điểm **thấy**, `investigatePosition` riêng với noise và không dùng player.position xuyên tường.

**Bài 2:** Vị trí (0,0,8) nằm trong tầm/góc, nên `InsidePlanarCone=true`. Khi tường thuộc occluderMask chặn Linecast, `CanSee=false`. Bỏ tường (và không có collider occluder khác), `CanSee=true`, giả sử eye/player references đúng.

**Bài 3:** \(30/0{,}12=250\) Linecasts/s trung bình tối đa theo giả định mỗi tick đều linecast. Khi đổi `0,02s`: \(30/0{,}02=1500\) Linecasts/s, **gấp 6 lần**. Stagger sensor ticks để phân tán spike, nhưng phải đo latency và CPU thực, không chỉ phép tính trung bình.

**Bài 4:** 6,3 − 5,0 = **1,3 s**, vượt 1,2 s; guard chuyển `Chase → Search` và dùng `lastSeenPosition = (8,0,6)`. Đọc player.position khi không còn LOS chính là cho guard thông tin toàn tri ngoài thiết kế.

**Bài 5:** Khi carved obstacle làm NavMesh không có đường qua cửa, `agent.steeringTarget` có thể đi vòng/đứng trước đoạn unreachable và sensor gần cửa không được kích hoạt. Cách A: bake path xuyên vị trí cửa khi mở, sensor/interact stop như lab. Cách B: mô hình cửa thành **NavMeshLink/portal có state/chi phí**, cho guard chủ động tiến tới interaction point, mở rồi cập nhật navigation topology.

**Bài 6:** Static event giữ delegate tham chiếu đến subscriber đã disable/destroy, có thể gây call thừa, giữ object không cần thiết hoặc side effect theo phiên. Gỡ `NoiseBus.Emitted -= OnNoise` trong OnDisable, reset bus theo session bằng `RuntimeInitializeOnLoadMethod(SubsystemRegistration)` khi cần và kiểm thứ tự subscribe/scene lifecycle.

**Bài 7:** Ví dụ các ca: patrol đủ waypoint; player sau tường không bị nhìn; player trước mặt chuyển Chase; mất LOS → Search; noise sau tường → Investigate; door unlocked → chờ/passable; door locked → Blocked; mở khóa → resume; pause/unload scene → cleanup; waypoint unreachable/PathPartial → recovery; 20 guards trên player target → profile CPU/GC. Mỗi ca có PASS/FAIL với build ID/log.

**Bài 8:** Guard Chase **bỏ qua noise** (thông tin thị giác có ưu tiên cao) và giữ nhiệm vụ. Guard Patrol đủ gần có thể chuyển Investigate theo noise position. Cửa không trực tiếp set state của mọi NPC; nó chỉ phát tín hiệu và từng guard tự quyết định.

**Bài 9:** Root motion và NavMeshAgent cùng nắm quyền transform gây trượt chân/snap/đi ngược và lệch tương tác cửa. Demo chọn Agent sở hữu vị trí, tắt root motion điều khiển di chuyển, Animator dùng `agent.velocity.magnitude` làm `Speed` cho Idle/Walk/Run; các event animation khác phải theo FSM.

## 16. Checklist nghiệm thu bài thực hành tổng hợp

### Scene, NavMesh và prefab

- [ ] Scene có Floor, Walls, Player, Guard, Door và waypoint riêng.
- [ ] NavMesh đã bake đúng agent type; các waypoint có đường đi đầy đủ.
- [ ] Guard có NavMeshAgent và không có Rigidbody dynamic/Animator root motion tranh quyền di chuyển.
- [ ] WorldOccluder/Door/Player layers và vision/door masks được cấu hình rõ.
- [ ] GuardVision Eye reference và player target aim có vị trí hợp lý.
- [ ] Door prefab có visual pivot, blocking collider và trạng thái IsLocked/IsPassable nhất quán.
- [ ] Cửa không bị bake/carve thành barrier vĩnh viễn trong chiến lược demo.
- [ ] Scene/prefab/scripts/Navigation data và các tệp .meta cần thiết được lưu cùng source revision.

### Logic perception, FSM và tương tác

- [ ] Guard có Patrol, Investigate, Chase, Search, OpenDoor, Blocked đúng điều kiện.
- [ ] Sensor nhìn dùng **distance + FOV + Physics LOS**, không dùng Renderer.isVisible.
- [ ] Audio gameplay dùng NoiseEvent có position/radius/source; không spam mỗi frame.
- [ ] Listener subscribe/unsubscribe theo MonoBehaviour lifecycle, không leak qua scene.
- [ ] Guard ghi lastSeenPosition/time **chỉ khi thấy thật**, không đọc player xuyên tường.
- [ ] Chase repath theo timer, không SetDestination liên tục mỗi Update.
- [ ] Arrival kiểm pathPending/remainingDistance/pathStatus và có kế hoạch xử lý PathPartial.
- [ ] Search có timeout và resume Patrol; tiếng động mới không thắng Chase.
- [ ] Door được dò trên hướng đi, guard dừng trước khi mở và chỉ tiếp tục sau IsPassable.
- [ ] Cửa khóa chuyển Blocked hoặc route recovery, không đi xuyên/lặp mở vô hạn.
- [ ] Khi mở xong, guard tiếp tục state thích hợp; không làm mất patrol waypoint/last seen.
- [ ] Pause/disable/re-enable/scene unload được kiểm, không còn callbacks hoặc path mồ côi.

### Kiểm thử, hiệu năng, bàn giao

- [ ] Các hàm toán học FOV đã có Edit Mode tests.
- [ ] Các case LOS, noise, memory, door, locked, reset đã thử trong Play Mode.
- [ ] Có màn hình/debug log cho state, lastSeenTime, pathStatus và Door state khi cần.
- [ ] Đã test đường đi/door collider đúng trên **player build**, không chỉ Editor scene.
- [ ] Sensor/repath frequency và số NPC được đo khi profiling.
- [ ] Có số liệu CPU frame p50/p95, GC, AI/Physics và hitch trên thiết bị mục tiêu nếu chuẩn bị phát hành.
- [ ] Mọi bảng số liệu minh họa không được dùng làm kết quả thực tế chưa đo.
- [ ] Các giới hạn chưa làm (path recovery đầy đủ, multi-door reservations, attack, save/load, multiplayer authority) được nêu rõ.
- [ ] Code và scene có owner/reviewer, checklist AC được tick bằng bằng chứng PASS/FAIL/NOT_RUN.

**Kết luận:** AI gameplay đáng tin không phải một `NavMeshAgent` luôn đuổi theo `player.position`. Nó là một chuỗi có hợp đồng: **nhìn/nghe đúng dữ liệu**, **chuyển trạng thái với ưu tiên rõ**, **đi theo NavMesh khả dụng**, **dừng và xác nhận tương tác môi trường**, rồi **quay lại nhiệm vụ hoặc xử lý thất bại**. Với GAME_UNITY, việc kiểm từng state trong scene, quản lý vòng đời MonoBehaviour và đo CPU/Physics trên thiết bị đích giúp biến bài thử tuần tra–truy đuổi–cửa thành nền tảng có thể mở rộng cho một game hoàn chỉnh.
