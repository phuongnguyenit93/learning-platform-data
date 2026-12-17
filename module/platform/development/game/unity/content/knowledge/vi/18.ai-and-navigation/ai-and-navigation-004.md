# Tìm đường, chọn đích và xử lý đường đi không hợp lệ trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: xây scene, GameObject và prefab, lập trình C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi một NPC cần tuần tra, truy đuổi người chơi hoặc chạy tới một vị trí trong level, “đi thẳng về phía mục tiêu” thường không đủ: có tường chắn, vực, tầng lầu, cầu đóng, cửa mở và vùng không thể đi qua.

Bài thuộc chương **AI và điều hướng**, tập trung vào **tìm đường, chọn đích và xử lý đường đi không hợp lệ** với **Unity NavMesh**. Sau bài này, bạn có thể:

1. Phân biệt **lựa chọn mục tiêu**, **tính đường đi** và **thực thi chuyển động**.
2. Chuẩn bị NavMesh cho agent có kích thước và khả năng di chuyển phù hợp.
3. Chọn đích bằng cách kiểm tra **điểm thuộc NavMesh** và **đường tới đích có hoàn chỉnh hay không**.
4. Đọc đúng `NavMeshAgent.pathPending`, `pathStatus`, `hasPath` và `remainingDistance`; không nhầm yêu cầu được nhận với việc đã tìm được đường.
5. Thiết kế fallback khi đường **Partial**, **Invalid**, agent rời NavMesh hoặc mục tiêu chuyển động.
6. Dùng C# tạo bộ điều khiển mục tiêu và một AI tuần tra–truy đuổi có giới hạn tần suất tìm đường.
7. Kiểm thử đường bị chặn, đích ngoài NavMesh, thay đổi scene và chi phí tính đường trên thiết bị đích.

## 1. Ba trách nhiệm khác nhau: chọn đích, lập đường và di chuyển

Hãy xem một lính gác trong một level 3D: NPC đứng ở A, có ba chốt tuần tra B/C/D và có thể đuổi theo player P.

```mermaid
flowchart TD
    S["AI quyết định ý định: tuần tra / truy đuổi / trở về"] --> G["Chọn ứng viên đích"]
    G --> V["Kiểm tra NavMesh và khả năng tới đích"]
    V -->|"Đích hợp lệ"| R["NavMeshAgent.SetDestination"]
    V -->|"Không tới được"| F["Đổi ứng viên / chờ / báo lỗi"]
    R --> W["Đợi pathPending kết thúc"]
    W --> Q{"pathStatus?"}
    Q -->|"PathComplete"| M["Agent di chuyển, tránh vật thể"]
    Q -->|"PathPartial / PathInvalid"| F
    M --> A{"Đã tới vùng dừng?"}
    A -->|"Có"| S
    A -->|"Chưa, đích đổi / đường hỏng"| G
```

Ba lớp trách nhiệm nên được tách:

| Trách nhiệm | Câu hỏi | Thành phần thường xử lý |
| --- | --- | --- |
| **Quyết định (decision)** | “Nên đi đến player, chốt tuần tra hay điểm nấp?” | FSM, behavior tree, utility AI hoặc code gameplay |
| **Lập đường (planning)** | “Có tuyến hợp lệ từ vị trí hiện tại tới mục tiêu không?” | `NavMesh`, `NavMeshPath` và agent |
| **Di chuyển (locomotion)** | “Làm sao đi qua các góc, giảm tốc và tránh agent khác?” | `NavMeshAgent` kết hợp Animator/motor |

**NavMesh không tự tạo AI chiến đấu.** Nó mô tả vùng di chuyển và hỗ trợ lập đường, còn game phải xác định mục tiêu, khi nào chuyển state, điều kiện bỏ cuộc và cách phản ứng trước thất bại.

## 2. NavMesh mô tả vùng có thể đi được, không phải mọi mặt phẳng trong scene

NavMesh là một biểu diễn không gian có thể đi qua của một hoặc nhiều loại agent. Level có sàn, tường, bậc thang và khu vực cấm; NavMesh được tạo từ hình học nguồn và cấu hình xây dựng.

Các khái niệm:

- **Walkable surface:** phần level được coi là có thể đi qua theo cấu hình bake.
- **Agent Type:** tập thông số như **Radius**, **Height**, **Step Height**, **Max Slope** khi xây dữ liệu điều hướng. Agent lớn không nhất thiết đi qua nơi agent nhỏ lọt được.
- **Area:** nhãn vùng như Walkable, Not Walkable hoặc vùng tùy biến với cost. **Area Mask** của agent quy định những loại area được phép đi qua.
- **Link:** kết nối giữa các vùng/mesh không liền nhau theo thiết kế, ví dụ nhảy qua khoảng hở hoặc leo thang. Cần cơ chế traverse phù hợp.
- **NavMeshObstacle:** vật cản trong môi trường có thể tham gia tránh cục bộ hoặc **carving** để tạo vùng chặn đường trong NavMesh theo cấu hình.

### Chuẩn bị trong Unity Editor

1. Tạo scene `NavLab` có sàn, tường và một hành lang rẽ góc. Bảo đảm các đối tượng sử dụng Collider/geometry phù hợp.
2. Kiểm tra **AI Navigation package** trong Package Manager nếu phiên bản Unity/dự án cần nó. Quy trình thông dụng là thêm component **NavMeshSurface** lên một GameObject quản lý vùng bake rồi chọn nguồn geometry/layers và **Bake**.
3. Định nghĩa Agent Type có kích thước phù hợp NPC. Ví dụ một lính gác cao 1,8 unit, bán kính khoảng 0,35 unit; cần kiểm tra thông số bake và giá trị `NavMeshAgent.radius/height` nhất quán theo quy ước game.
4. Kiểm tra vùng walkable hiển thị trong Scene view. Một khoảng hẹp có thể không được bake nếu agent radius lớn; cầu giữa hai tầng có thể không kết nối nếu topology sai.
5. Gắn `NavMeshAgent` lên root của prefab `Guard`, đặt NPC ở **trên vùng NavMesh** đã tạo.
6. Đặt tốc độ, acceleration, angular speed, stopping distance và area mask thích hợp; kiểm tra agent thực tế đi được qua hành lang.

**Không suy đoán từ màu sàn:** Renderer/Collider nhìn thấy được không có nghĩa khu vực đó được bake vào NavMesh. Kiểm tra kết quả bake, Agent Type và các area/layer được lấy làm nguồn.

Tùy phiên bản Unity, cách tạo NavMesh và tên menu/package khác nhau. Ví dụ C# sau dùng namespace `UnityEngine.AI` và API NavMesh cơ bản, nhưng hệ thống bake vẫn phải phù hợp phiên bản Editor của dự án.

## 3. Phân biệt vị trí mục tiêu với điểm có thể đi được

Giả sử player đứng tại `(8, 2, 3)`, còn NavMesh của tầng đang ở Y=0. Nếu NPC gọi `SetDestination(player.position)`, kết quả có thể không như mong đợi: điểm cần đến có thể **không nằm trên NavMesh**, ở tầng khác hoặc nằm bên kia vách ngăn.

Một bước thường dùng là **chiếu vị trí mong muốn tới điểm NavMesh gần đó**:

```csharp
using UnityEngine;
using UnityEngine.AI;

public sealed class NavMeshPointExample : MonoBehaviour
{
    [SerializeField] private Transform desiredTarget;
    [SerializeField, Min(0.05f)] private float searchRadius = 1f;
    [SerializeField] private NavMeshAgent agent;

    public bool TryGetNavMeshPoint(out Vector3 result)
    {
        result = Vector3.zero;

        if (desiredTarget == null || agent == null ||
            !agent.isActiveAndEnabled || !agent.isOnNavMesh)
            return false;

        if (!NavMesh.SamplePosition(
            desiredTarget.position,
            out NavMeshHit hit,
            searchRadius,
            agent.areaMask))
            return false;

        result = hit.position;
        return true;
    }
}
```

**Đọc đúng `NavMesh.SamplePosition`:**

- Nó tìm **một điểm gần vị trí truy vấn nằm trên NavMesh**, trong bán kính và area mask chỉ định.
- Nó **không** tự chứng minh rằng agent có một tuyến đi từ nơi đứng tới điểm đó.
- Nó **không** dùng raycast physics để chứng minh player nhìn thấy đích hay không có tường chắn.
- Với nhiều tầng xếp chồng, tìm trong bán kính quá lớn có thể chọn điểm ở **tầng sai**. Giới hạn bán kính và kiểm tra độ cao/ngữ cảnh tầng trước khi chấp nhận.
- Tăng bán kính không phải luôn là sửa lỗi; có thể đẩy đích tới vị trí không đúng ý định, đặc biệt bên kia vách/ngăn hoặc trên ban công khác.

Ví dụ player đứng trên bệ cao 4 unit nhưng lính chỉ đi được dưới đất: `SamplePosition` có thể tìm được một điểm hợp lệ ở dưới chân player. Điều đó có thể phù hợp cho AI “đi tới bên dưới”, nhưng **không** có nghĩa lính đã tiếp cận trực tiếp player hay có thể tấn công.

## 4. Thẩm định đường đi: Complete, Partial và Invalid

Sau khi chọn được điểm trên NavMesh, hãy **kiểm tra đường tới đó** trước khi nhận là đích tuần tra hợp lệ.

```csharp
NavMeshPath path = new NavMeshPath();

bool calculated = agent.CalculatePath(
    candidatePosition, path);

bool reachable =
    calculated &&
    path.status == NavMeshPathStatus.PathComplete;
```

`NavMeshAgent.CalculatePath` tính thử đường từ vị trí agent. Với tập ứng viên nhỏ và ít thay đổi, việc tính thử giúp loại các vị trí có NavMesh nhưng không nối tới agent. Tuy nhiên tính path là công việc có chi phí; không gọi trên hàng trăm đích **mỗi frame**.

| `NavMeshPathStatus` | Diễn giải | Chính sách gợi ý |
| --- | --- | --- |
| `PathComplete` | Đường tới đích được tính đầy đủ theo dữ liệu điều hướng hiện tại | Có thể gửi yêu cầu di chuyển và tiếp tục theo dõi |
| `PathPartial` | Chỉ có một đường **một phần**; không tới chính xác đích yêu cầu | Với tuần tra/truy đuổi nghiêm ngặt: không chấp nhận, chọn đích khác |
| `PathInvalid` | Không có đường hợp lệ theo điều kiện đang xét | Từ chối, chờ thay đổi NavMesh hoặc sửa cấu hình |

**Đừng coi Partial là Complete.** Ví dụ cây cầu bị đứt: agent có thể đi tới mép cầu nhưng không tới mục tiêu ở bên kia. Nếu code chỉ kiểm tra `hasPath == true`, AI có thể chạy tới mép rồi đứng nhìn player mà vẫn báo “đã tới”.

Trong một số game, **đường Partial có giá trị gameplay**: lính chạy đến vị trí gần nhất còn có thể đi, đứng canh hoặc bắn từ xa. Nếu chọn chính sách đó, phải **gắn trạng thái “không tới đích thật”** và không dùng phần cuối của đường Partial làm điều kiện hoàn thành nhiệm vụ.

### `SetDestination` không đồng nghĩa “đã lập đường thành công”

`agent.SetDestination(position)` gửi **yêu cầu tính/đổi đường đi**. Giá trị `bool` phản ánh việc gửi yêu cầu có thành công hay không; **không bảo đảm** kết quả cuối cùng là `PathComplete`. NavMeshAgent có thể tính đường bất đồng bộ qua các bước cập nhật.

Quy trình kiểm tra đúng:

```text
SetDestination trả true
         ↓
pathPending == true?  → đang chờ tính đường, chưa kết luận
         ↓ (khi false)
pathStatus == PathComplete?  → có đường hoàn chỉnh hiện tại
         ├── true  → theo dõi tiến độ
         └── false → Partial/Invalid: fallback
```

Ngay cả sau khi có đường hoàn chỉnh, môi trường vẫn có thể đổi: cửa đóng, NavMesh cập nhật, obstacle carving hoặc agent bị đẩy khỏi NavMesh. **Phải tiếp tục kiểm tra tình trạng di chuyển**, không chỉ kiểm tra một lần ở đầu.

## 5. Những thuộc tính NavMeshAgent thường bị hiểu sai

| API / thuộc tính | Dùng để làm gì? | Điều không được suy ra |
| --- | --- | --- |
| `isOnNavMesh` | Agent hiện được gắn với dữ liệu NavMesh | Không đảm bảo có đường tới target |
| `SetDestination(p)` | Yêu cầu agent lập/đổi đường tới p | Trả `true` **không chứng minh** PathComplete |
| `pathPending` | Yêu cầu đường đang được xử lý | Khi `true`, không kết luận đã tới/không tới |
| `pathStatus` | Complete, Partial hoặc Invalid cho đường hiện tại | Chỉ có ý nghĩa sau khi xử lý request phù hợp |
| `hasPath` | Agent hiện có đường để theo | Không đảm bảo đường tới đúng target, đặc biệt Partial |
| `remainingDistance` | Khoảng còn lại dọc đường được agent báo | Có thể là `Infinity` khi chưa biết; không phải khoảng cách đường chim bay |
| `stoppingDistance` | Khoảng agent có thể dừng trước đích | Không đảm bảo chính xác vị trí world đến từng phần nhỏ |
| `velocity` | Vận tốc agent đang chuyển động | Chậm/đứng yên không tự có nghĩa đã tới |
| `isStopped` | Tạm dừng/tiếp tục di chuyển theo đường hiện tại | Không có nghĩa NavMesh/path đã bị xóa |
| `ResetPath()` | Xóa đường hiện tại của agent | Có thể có tác dụng đặc biệt nếu đang ở Off-Mesh Link |
| `autoRepath` | Hỗ trợ tự tìm lại đường khi đường hiện tại không hợp lệ theo cơ chế agent | Không thay thế policy của AI khi target không bao giờ tới được |

**Phân biệt khoảng cách:**

- `Vector3.Distance(agent.position, target.position)` là khoảng cách thẳng trong không gian 3D.
- `agent.remainingDistance` là khoảng cách **theo đường điều hướng**, có thể lớn hơn đáng kể và có thể chưa xác định.
- `agent.path.corners` là các góc của đường được tính, hữu ích để debug hoặc ước lượng chiều dài tuyến, nhưng không phải toàn bộ mẫu vị trí của chuyển động avoidance.

Nếu agent đứng yên, có ít nhất bốn khả năng: **đã tới**, **đang tính đường**, **đường lỗi** hoặc **bị tạm dừng/vướng vật cản**. Không dùng duy nhất `agent.velocity.sqrMagnitude < epsilon` để phân biệt chúng.

## 6. Chọn đích cho tuần tra và truy đuổi

AI phải có **chính sách chọn mục tiêu**, không chỉ gọi `SetDestination` trên bất kỳ điểm nào.

### Tuần tra với nhiều waypoint

Giả sử có ba chốt:

| Chốt | Vị trí minh họa | Tình trạng |
| --- | --- | --- |
| A | `(2, 0, 3)` | Trên NavMesh, có đường |
| B | `(9, 0, 3)` | Trên một đảo NavMesh không nối với lính |
| C | `(3, 0, 9)` | Trên NavMesh, có đường |

Cách xử lý:

1. Ưu tiên A theo thứ tự tuần tra.
2. Khi tới vùng dừng của A, xét B.
3. `SamplePosition` có thể tìm được B, nhưng `CalculatePath` trả Partial/Invalid → **bỏ qua B**, ghi nhận lý do nếu cần.
4. Chọn C, không đứng tại chỗ gửi yêu cầu B liên tục mỗi frame.
5. Khi cảnh quan thay đổi (mở cầu tới B), AI có thể thử lại B theo một chu kỳ/điều kiện rõ ràng.

### Chọn “đích gần nhất” cần định nghĩa gần theo tiêu chí nào

Một chốt **gần theo Euclidean** có thể nằm ngay bên kia tường và phải đi vòng xa; một chốt xa hơn theo đường chim bay có thể có tuyến NavMesh ngắn hơn.

Đối với lựa chọn dựa vào **chi phí di chuyển**, bạn có thể tính chiều dài từ các `corners` của `NavMeshPath` (một ước lượng của đường điều hướng) hoặc mô hình cost theo NavMesh Area; không dùng `Vector3.Distance` một cách mù quáng. Những cách tính này vẫn là mô hình của NavMesh, không bao gồm mọi hành vi tránh agent/collision trong thời gian chạy.

### Truy đuổi mục tiêu di động

Khi player di chuyển, target position thay đổi. Các quyết định quan trọng:

- Có cần **tính lại đường định kỳ** (`0.3–1.0 s` là khoảng thử nghiệm khởi đầu, không phải chuẩn bắt buộc) hay chỉ khi mục tiêu đổi vị trí đủ xa?
- Nếu player ra khỏi tầm phát hiện, lính quay lại waypoint hay đi tới **vị trí player cuối cùng được nhìn thấy**?
- Nếu player chạy sang vùng NavMesh không thể tới, lính **đứng chờ, tìm vị trí gần nhất hợp lý hay bỏ truy đuổi**?
- Nếu khoảng cách phát hiện là 6 unit và khoảng cách bỏ truy đuổi cũng 6 unit, AI có thể lắc qua lại giữa hai trạng thái. Dùng **hysteresis**, ví dụ phát hiện trong 6 unit, bỏ truy đuổi ngoài 9 unit.

**Khoảng cách không tự thay cho tầm nhìn:** một player đứng ngay sau tường có thể ở trong bán kính 6 unit nhưng không thể nhìn thấy. Nếu game cần thị giác AI, bổ sung layer-aware raycast/field-of-view và trạng thái “đã thấy” như một hệ sensing riêng. NavMesh chỉ xử lý khả năng đi, không quyết định NPC đã nhận ra player.

## 7. Thiết kế fallback khi đường đi không hợp lệ

Thất bại lập đường là một tình huống **bình thường trong gameplay**, không nhất thiết là lỗi kỹ thuật cần crash.

| Sự cố | Cách nhận diện | Phản ứng có chủ đích |
| --- | --- | --- |
| Target ở ngoài NavMesh | `SamplePosition` không tìm được điểm trong bán kính cho phép | Giữ vị trí, chọn waypoint khác hoặc chờ |
| Có NavMesh nhưng không tới được | `CalculatePath` trả Partial/Invalid | Thử ứng viên tiếp theo; không báo đã tới |
| Agent không nằm trên NavMesh | `isOnNavMesh == false` | Ngừng gửi lệnh, kiểm tra spawn/warp và setup |
| Path đang tính | `pathPending == true` | Đợi; không kết luận thất bại sớm |
| Path từ Complete thành Partial/Invalid | `pathStatus` thay đổi sau khi đang chạy | Ngừng/đổi đích theo policy, cooldown |
| Destination thay đổi liên tục | Target di chuyển hoặc NavMesh thay đổi | Repath theo ngưỡng/thời gian, tránh spam |
| Agent gần đích nhưng chưa dừng | `remainingDistance` nhỏ, `velocity` vẫn đáng kể | Đợi vận tốc giảm, xét stopping distance |
| Agent không tiến triển dù path còn hợp lệ | Khoảng còn lại không giảm sau một timeout | Kiểm tra vật cản, avoidance, bản đồ; chọn kế hoạch khác |
| Mục tiêu ở tầng khác | Sample gần có thể nhận sai tầng | Thêm điều kiện tầng/độ cao hoặc vùng cho phép |
| Scene/navmesh mới được tải | Agent/reference cũ không hợp lệ | Chờ dữ liệu navmesh và gắn lại agent/target |

Không dùng chiến thuật **“cứ SetDestination mỗi Update cho đến khi hết lỗi”**. Khi 100 NPC cùng làm vậy ở 60 FPS, có thể phát sinh hàng nghìn yêu cầu mỗi giây. Lập đường và chọn đích nên có **cooldown**, cơ chế retry và các yếu tố kích hoạt rõ ràng.

### State machine gợi ý

```text
Idle
  ├─ (chọn được đích) → Planning
  ├─ (không có ứng viên) → Waiting
Planning
  ├─ pathPending → tiếp tục chờ
  ├─ PathComplete → Moving
  └─ Partial/Invalid → RetryCooldown
Moving
  ├─ đến vùng dừng, tốc độ thấp → Arrived
  ├─ đường bị hỏng → RetryCooldown
  └─ mục tiêu di chuyển đủ xa → Planning
Arrived → chọn waypoint/đích kế tiếp
RetryCooldown → chọn ứng viên khác / trở về Patrol
OffNavMesh → sửa spawn/placement hoặc chờ dữ liệu hợp lệ
```

Chính sách này giúp AI thể hiện rõ điều gì xảy ra khi một đường không thành công. Đối với trận đấu, bạn có thể cho lính bắn từ vị trí gần nhất; đối với NPC cần tới một cổng checkpoint, có thể yêu cầu **chỉ PathComplete** mới được coi là hợp lệ.

## 8. C# hoàn chỉnh: driver kiểm tra đích và trạng thái đường

Script sau tách **lệnh đi tới một mục tiêu** khỏi quyết định “tại sao phải tới đó”. Mỗi lần nhận đích, driver:

1. Xác nhận agent đang hoạt động trên NavMesh.
2. Chiếu đích vào NavMesh trong bán kính có giới hạn.
3. Tính thử đường và chỉ chấp nhận `PathComplete`.
4. Gửi `SetDestination`.
5. Theo dõi `pathPending` và trạng thái đường khi agent di chuyển.
6. Phân biệt **Arrived**, **Partial**, **Invalid** và **OffNavMesh**.

Tạo `NavMeshGoalDriver.cs`:

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class NavMeshGoalDriver : MonoBehaviour
{
    public enum TravelState
    {
        Idle, Planning, Moving, Arrived,
        Partial, Invalid, OffNavMesh
    }

    [SerializeField, Min(0.05f)]
    private float sampleRadius = 0.8f;

    [SerializeField, Min(0f)]
    private float arrivalMargin = 0.15f;

    [SerializeField, Min(0f)]
    private float settleSpeed = 0.1f;

    [SerializeField, Min(0.1f)]
    private float planningTimeout = 3f;

    private NavMeshAgent agent;
    private NavMeshPath probe;
    private bool hasRequest;
    private float requestedAt;

    public TravelState State { get; private set; } =
        TravelState.Idle;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
        probe = new NavMeshPath();
    }

    private bool Ready()
    {
        return agent != null &&
            agent.isActiveAndEnabled &&
            agent.isOnNavMesh;
    }

    public bool TryGoTo(Vector3 desiredWorldPosition)
    {
        if (!Ready())
        {
            hasRequest = false;
            State = TravelState.OffNavMesh;
            return false;
        }

        if (!NavMesh.SamplePosition(
            desiredWorldPosition,
            out NavMeshHit hit,
            sampleRadius, agent.areaMask))
        {
            Fail(TravelState.Invalid);
            return false;
        }

        // Đường thử được tính đồng bộ; dùng cho ít ứng viên.
        bool calculated = agent.CalculatePath(
            hit.position, probe);

        if (!calculated ||
            probe.status != NavMeshPathStatus.PathComplete)
        {
            Fail(probe.status == NavMeshPathStatus.PathPartial
                ? TravelState.Partial
                : TravelState.Invalid);

            return false;
        }

        if (!agent.SetDestination(hit.position))
        {
            Fail(TravelState.Invalid);
            return false;
        }

        requestedAt = Time.time;
        hasRequest = true;
        State = TravelState.Planning;
        return true;
    }

    private void Update()
    {
        if (!hasRequest) return;

        if (!Ready())
        {
            hasRequest = false;
            State = TravelState.OffNavMesh;
            return;
        }

        if (agent.pathPending)
        {
            State = TravelState.Planning;

            if (Time.time - requestedAt > planningTimeout)
                Fail(TravelState.Invalid);

            return;
        }

        if (agent.isOnOffMeshLink)
        {
            // Bản demo dùng auto-traverse cho link hợp lệ.
            State = TravelState.Moving;
            return;
        }

        if (agent.pathStatus != NavMeshPathStatus.PathComplete)
        {
            Fail(agent.pathStatus == NavMeshPathStatus.PathPartial
                ? TravelState.Partial
                : TravelState.Invalid);

            return;
        }

        float distance = agent.remainingDistance;

        if (float.IsInfinity(distance) || float.IsNaN(distance))
        {
            // Chưa có số đo chắc chắn: không báo Arrived.
            State = TravelState.Planning;
            return;
        }

        bool nearGoal =
            distance <= agent.stoppingDistance + arrivalMargin;

        bool almostStopped =
            agent.velocity.sqrMagnitude <=
            settleSpeed * settleSpeed;

        if (nearGoal && (almostStopped || !agent.hasPath))
        {
            hasRequest = false;
            State = TravelState.Arrived;
            return;
        }

        if (!agent.hasPath)
        {
            Fail(TravelState.Invalid);
            return;
        }

        State = TravelState.Moving;
    }

    public void Cancel()
    {
        hasRequest = false;
        ClearPathIfSafe();
        State = TravelState.Idle;
    }

    private void Fail(TravelState reason)
    {
        hasRequest = false;
        ClearPathIfSafe();
        State = reason;
    }

    private void ClearPathIfSafe()
    {
        if (Ready() && !agent.isOnOffMeshLink)
            agent.ResetPath();
    }

    private void OnDisable()
    {
        Cancel();
    }
}
```

### Đọc đúng giới hạn của driver

- `TryGoTo` trả true khi đã **xác minh đường thử và gửi yêu cầu**; trạng thái runtime vẫn có thể thay đổi thành Partial/Invalid sau đó.
- Khi `SamplePosition` tìm được điểm gần target nhưng thuộc một **tầng không mong muốn**, kết quả vẫn có thể PathComplete nếu có cầu thang nối tới đó. Thêm kiểm tra độ cao/tầng/target semantics khi game cần.
- `planningTimeout` là một ngưỡng minh họa tính theo `Time.time`. Trong game pause bằng `Time.timeScale=0`, timeout có thể ngừng cùng game; cần chính sách thời gian rõ ràng nếu AI vẫn phải xử lý trong pause.
- Với target đang di chuyển, **driver không tự replan**. Một hệ AI bên ngoài sẽ gọi `TryGoTo` định kỳ khi mục tiêu thay đổi.
- `Cancel()` tránh `ResetPath` khi agent đang ở Off-Mesh Link vì việc xóa path trên link có thể có tác động đặc biệt tới trạng thái traverse. Đây là bài thực hành không có link tùy biến; game thực tế phải quản lý bước link riêng.
- `remainingDistance` có thể chưa xác định và agent có thể đứng yên khi đang vướng avoidance. Nếu cần production-ready, hãy bổ sung **progress timeout**, kiểm tra quãng đường thực sự giảm và phương án xử lý stuck.
- Khi không có đường mới và agent đang gần vị trí cũ, code không dựa vào `velocity == 0` đơn lẻ để báo “đã tới”. Điều kiện arrival dùng cả remainingDistance và tốc độ/path.
- `[RequireComponent]` đảm bảo cấu trúc component trên GameObject khi gắn script, nhưng không bảo đảm đã bake NavMesh hoặc agent đã được đặt đúng chỗ.

### Cách gắn driver vào prefab

Trên prefab `Guard`:

1. Gắn `NavMeshAgent`, kiểm tra type, area mask, speed, angular speed, acceleration, stopping distance.
2. Gắn `NavMeshGoalDriver`, chỉnh `sampleRadius=0.8`, `arrivalMargin=0.15`, `settleSpeed=0.1`, `planningTimeout=3`.
3. Đặt Guard lên NavMesh trong scene `NavLab`.
4. Từ một input test/UI Button hoặc script AI bên ngoài, gọi `TryGoTo(worldPosition)`.
5. Theo dõi `State` trong debugger/Inspector runtime (property C# không tự hiện thành serialized field), hoặc thêm một label/log **chỉ khi trạng thái thay đổi**.

Nếu agent không nằm trên NavMesh, **không** cố sửa bằng cách lặp `SetDestination`; kiểm tra spawn placement và dữ liệu điều hướng trước.

## 9. Ví dụ AI chọn waypoint và chuyển sang truy đuổi

Driver xử lý “đích có đi được không?”. Một script khác quyết định **đích nào đáng chọn**. Ví dụ sau minh họa tuần tra có ba waypoint, phát hiện player theo bán kính, và chọn lại đường khi player di chuyển.

Tạo `GuardDecision.cs`:

```csharp
using UnityEngine;

[RequireComponent(typeof(NavMeshGoalDriver))]
public sealed class GuardDecision : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private Transform[] patrolPoints;

    [SerializeField, Min(0.1f)]
    private float detectRadius = 6f;

    [SerializeField, Min(0.1f)]
    private float loseRadius = 9f;

    [SerializeField, Min(0.1f)]
    private float chaseRepathSeconds = 0.5f;

    [SerializeField, Min(0.1f)]
    private float retrySeconds = 1.5f;

    private NavMeshGoalDriver driver;
    private bool chasing;
    private int nextPatrolIndex;
    private float nextDecisionAt;

    private void Awake()
    {
        driver = GetComponent<NavMeshGoalDriver>();
    }

    private void Update()
    {
        if (driver == null) return;

        // Phát hiện bằng khoảng cách ngang XZ: không phải
        // hệ tầm nhìn có raycast và field-of-view.
        bool playerExists = player != null;
        float distanceSquared = float.PositiveInfinity;

        if (playerExists)
        {
            Vector3 delta = player.position - transform.position;
            delta.y = 0f;
            distanceSquared = delta.sqrMagnitude;
        }

        bool shouldChase = chasing
            ? playerExists &&
              distanceSquared <= loseRadius * loseRadius
            : playerExists &&
              distanceSquared <= detectRadius * detectRadius;

        if (shouldChase != chasing)
        {
            chasing = shouldChase;
            driver.Cancel();
            nextDecisionAt = 0f;
        }

        if (Time.time < nextDecisionAt)
            return;

        if (chasing)
        {
            if (driver.State ==
                NavMeshGoalDriver.TravelState.Planning)
                return;

            bool accepted = driver.TryGoTo(player.position);
            nextDecisionAt = Time.time +
                (accepted ? chaseRepathSeconds : retrySeconds);
            return;
        }

        if (driver.State ==
                NavMeshGoalDriver.TravelState.Planning ||
            driver.State ==
                NavMeshGoalDriver.TravelState.Moving)
            return;

        if (patrolPoints == null || patrolPoints.Length == 0)
        {
            nextDecisionAt = Time.time + retrySeconds;
            return;
        }

        // Thử tối đa một vòng waypoints, tránh vòng lặp vô hạn.
        for (int tried = 0; tried < patrolPoints.Length; tried++)
        {
            int index = nextPatrolIndex % patrolPoints.Length;
            nextPatrolIndex++;

            Transform point = patrolPoints[index];
            if (point != null && driver.TryGoTo(point.position))
                return;
        }

        // Không có đích tới được: chờ trước khi xét lại.
        nextDecisionAt = Time.time + retrySeconds;
    }

    private void OnDisable()
    {
        if (driver != null)
            driver.Cancel();
    }

    private void OnValidate()
    {
        if (loseRadius < detectRadius)
            loseRadius = detectRadius;
    }
}
```

**Luồng thực tế:**

- Khi không thấy player trong bán kính, AI đi qua các chốt theo thứ tự.
- Nếu một waypoint không hợp lệ, driver từ chối; script xét chốt kế tiếp trong **cùng một lượt quyết định**, tối đa `patrolPoints.Length` lần.
- Nếu không có chốt nào hợp lệ, agent không thử lại mỗi frame mà chờ `retrySeconds`.
- Khi player ở gần, state chuyển sang truy đuổi và agent được gửi đích mới theo `chaseRepathSeconds`.
- Khi player đi ra ngoài `loseRadius`, AI hủy đích truy đuổi rồi quay lại tuần tra.
- `loseRadius > detectRadius` tạo hysteresis để tránh chuyển qua lại khi người chơi nằm sát mép bán kính.

**Giới hạn ví dụ:** việc tính đường thử ở `TryGoTo` là đồng bộ. Một AI có nhiều waypoint có thể thử lần lượt vài điểm **cùng frame**; chấp nhận được ở scene nhỏ, nhưng với hàng trăm NPC và hàng chục ứng viên cần giới hạn tổng ngân sách, phân bố việc thử qua nhiều frame hoặc dùng hệ chọn đích ưu tiên. Lính gác ở đây cũng không kiểm tra tầm nhìn, không dùng hành vi cover/attack, không theo dõi “vị trí cuối cùng nhìn thấy”, và chưa có timeout phát hiện agent bị mắc kẹt dù pathStatus Complete.

## 10. Khi nào cần dùng NavMeshLink, NavMeshObstacle và cập nhật NavMesh?

Một đường Partial/Invalid có thể đến từ **thiết kế navigation**, không phải do code C#:

### Vùng không nối nhau

Nếu hai đảo NavMesh thật sự không liên thông nhưng có cầu thang, thang leo hoặc bước nhảy hợp lệ về gameplay, cân nhắc **NavMeshLink** (tên component/package và cách cấu hình tùy phiên bản Unity).

- Liên kết chỉ hợp lệ khi thiết kế gameplay cho phép đi qua.
- Agent cần có khả năng di chuyển/traverse qua link; với link có animation nhảy/leo, có thể phải tự điều khiển thời điểm chuyển động.
- Không dùng link để “chữa” mọi khoảng hở vì một liên kết sai có thể cho AI đi xuyên vực/đi qua vị trí không thực sự an toàn.

### Vật cản di động

Một cánh cửa có thể chặn lối đi trong khi đang đóng:

- `NavMeshObstacle` và **carving** có thể khiến việc lập đường phản ánh khu vực bị chặn sau khi cập nhật theo cơ chế của Unity.
- Avoidance cục bộ của các agent đang đi không đồng nghĩa mọi đường sẽ tự được lập lại ngay khi cửa đóng.
- Khi cửa mở/đóng, hãy xem `agent.pathStatus`, `autoRepath` và **cơ chế kích hoạt replan** trong AI.
- Nếu thay đổi level geometry lớn, có thể cần **cập nhật/bake lại dữ liệu NavMesh** theo quy trình runtime phù hợp; carving vật cản nhỏ không thay thế hệ cập nhật bản đồ cho toàn bộ level.

### Area và chi phí tuyến đường

Area Mask quyết định agent **được phép** đi qua vùng nào. Chi phí area quyết định **ưu tiên** giữa các tuyến có thể đi. Ví dụ vùng bùn đắt hơn đường lát để AI thích đi vòng nếu tổng cost nhỏ hơn. Điều chỉnh cost không tạo đường qua một bức tường đang chặn topology; chỉ có thể thay tuyến khi các vùng vẫn nối nhau.

## 11. Không nên tự điều khiển Transform và NavMeshAgent cùng lúc

`NavMeshAgent` thường tự cập nhật vị trí/rotation của GameObject theo path. Nếu đồng thời chạy:

```csharp
transform.position +=
    transform.forward * moveSpeed * Time.deltaTime;
```

thì bạn có thể tạo hai nguồn movement cạnh tranh: agent dẫn tới một điểm còn script lại đẩy đối tượng đi nơi khác. Hậu quả thường là jitter, agent lệch khỏi NavMesh hoặc không tới waypoint.

Quy tắc:

- **Chọn một owner cho pose**: NavMeshAgent, motor tùy biến hoặc animation root motion.
- Nếu NPC có Animator, dùng tốc độ/`agent.velocity` để cập nhật parameter `Speed`/`MoveX`/`MoveY` cho pose; **không** tự cho clip chạy kéo root trùng quãng đường agent đã đi.
- Nếu muốn motor/root motion điều khiển transform, cần thiết kế lại cơ chế kết hợp `agent.updatePosition`, `agent.updateRotation`, `agent.nextPosition` và việc đồng bộ body/collider. Đây là vấn đề tích hợp chuyên sâu, không bật/tắt các cờ mà không kiểm thử.
- Nếu NPC dùng Rigidbody dynamic, không mặc định NavMeshAgent là một bộ điều khiển vật lý dynamic; cần giải quyết rõ trách nhiệm collision/locomotion, tránh các component cùng ghi Transform.

Animation Clip, AudioClip và camera trong **GAME_UNITY** phản ánh kết quả di chuyển; chúng không tự quyết định tính hợp lệ của đường đi. Một animation chạy chân đẹp không chứng minh agent đã tới được đích.

## 12. Kiểm thử và gỡ lỗi trạng thái đường đi

Tạo scene `NavLab` với một hành lang rẽ góc, một phòng khóa cửa, một vùng NavMesh biệt lập và ba chốt tuần tra. Đặt Guard trên NavMesh; chạy thử cả tình huống hợp lệ và cố ý sai.

| Mã | Kịch bản | Quan sát/kết quả đúng |
| --- | --- | --- |
| NAV-01 | Guard và waypoint A trên cùng vùng có lối nối | Driver chấp nhận; `PathComplete`; agent đi theo đường |
| NAV-02 | Điểm đích nằm ngoài NavMesh xa hơn searchRadius | `SamplePosition` thất bại, trạng thái Invalid |
| NAV-03 | Waypoint B trên đảo NavMesh không nối | PathPartial/Invalid, không báo Arrived |
| NAV-04 | Waypoint A bị vô hiệu tham chiếu | AI bỏ qua và thử ứng viên hợp lệ tiếp theo |
| NAV-05 | Gọi `SetDestination` rồi kiểm tra ngay cùng frame | Không kết luận chỉ từ bool; đợi `pathPending` |
| NAV-06 | `remainingDistance == Infinity` | Không coi agent đã tới |
| NAV-07 | Đích cách dưới `stoppingDistance`, agent đã dừng | Có thể đạt Arrived theo chính sách |
| NAV-08 | Player chạy quanh tường | AI replan có giới hạn, không mỗi frame |
| NAV-09 | Player qua vùng bị chặn | AI chuyển fallback/retry, không đi xuyên tường |
| NAV-10 | Guard spawn ngoài NavMesh | `isOnNavMesh == false`; không gửi path vô hạn |
| NAV-11 | Chuyển scene, NavMesh mới chưa sẵn sàng | Không giữ reference agent/waypoint cũ trái vòng đời |
| NAV-12 | Bán kính phát hiện 6, mất dấu 9 | Không chuyển chase/patrol liên tục ở mép vùng |
| NAV-13 | Target nằm trên tầng khác có điểm NavMesh gần | Không chọn nhầm tầng; thêm ràng buộc về độ cao |
| NAV-14 | Cửa đóng/mở thay đổi topology | Path có thể hỏng/có lại; replan theo dữ liệu mới |
| NAV-15 | Nhiều NPC cùng chọn đích | Profile số path queries và CPU, giới hạn ngân sách |
| NAV-16 | Build trên thiết bị đích | Có dữ liệu NavMesh, asset/prefab và hành vi tương đương |

### Trình tự chẩn đoán

1. **Có NavMesh đã bake chưa?** Scene view có hiển thị đúng vùng agent được phép đi?
2. **Agent đúng Agent Type và nằm trên NavMesh không?** Kiểm tra `isOnNavMesh` và transform root.
3. **Đích đã được chiếu đúng tầng/vùng chưa?** Ghi `desiredWorldPosition` và `NavMeshHit.position`.
4. **Đường thử có status gì?** Kiểm tra `PathComplete/Partial/Invalid`, số lượng corners và area mask.
5. **Đường runtime đã tính xong chưa?** Kiểm tra `pathPending` trước `pathStatus`.
6. **Agent có bị dừng không?** Xem `isStopped`, speed, acceleration, avoidance và stoppingDistance.
7. **Script/Animator/physics có giành quyền di chuyển không?** Chỉ một hệ được quyết định pose.
8. **Kết quả có thay đổi khi build không?** Kiểm tra asset NavMesh, scene load order và cấu hình nền tảng.

Để trực quan hóa đường trong **Scene view**, có thể dùng `Debug.DrawLine` giữa các `agent.path.corners` khi cần debug. Chỉ vẽ khi đã có path và dùng mã debug tắt được; đừng đưa log path mỗi frame của hàng trăm NPC vào bản phát hành.

## 13. Hiệu năng: nhiều agent không đồng nghĩa gửi nhiều yêu cầu mỗi frame

Một hệ navigation có thể tiêu tốn CPU vì **lập đường**, **tránh vật cản**, **cập nhật NavMesh động** và **cập nhật Animator/motor**. Các lưu ý thực tế:

- **Giảm số lần tìm đường:** target còn đứng yên không nhất thiết cần replan; chỉ replan theo thời gian và khi target đổi đủ xa.
- **Giới hạn ứng viên:** chọn vài waypoint ưu tiên và tính thử, thay vì `CalculatePath` tới mọi vị trí trong cả level mỗi frame.
- **Dàn trải công việc:** không để 200 NPC đồng loạt tính lại đường đúng một frame khi bắt đầu wave; phân bổ thời điểm quyết định.
- **Tận dụng cache nếu hợp lệ:** ví dụ nhiều lính cùng chạy tới một khu vực có thể chia sẻ mục tiêu chiến thuật, nhưng đường riêng còn phụ thuộc vị trí, agent type, area mask và NavMesh hiện tại.
- **Không tăng avoidance quality cho toàn bộ NPC vô điều kiện:** profile trước và tinh chỉnh theo mật độ.
- **Cẩn trọng với dynamic obstacles:** carving hàng loạt có thể tốn chi phí cập nhật; chỉ dùng với đối tượng cần thay đổi topology.
- **Không log per-frame mọi trạng thái:** debug một lần khi state đổi, dùng Profiler để tìm CPU spike.
- **Pool NPC cẩn thận:** khi lấy lại agent từ pool, kiểm tra `isOnNavMesh`, reset mục tiêu/cooldown, đặt lại vị trí hợp lệ. Với teleport hãy dùng API phù hợp như `agent.Warp` sau khi xác nhận điểm đích thuộc NavMesh; không mặc định sửa Transform là đủ.

Unity Profiler và các công cụ Navigation giúp đo hành vi trong Editor, nhưng **player build trên thiết bị đích** mới phản ánh chính xác áp lực CPU, memory và frame time của trận có nhiều NPC.

## 14. Bài tập tổng hợp: lính gác tuần tra trong level có đường bị chặn

**Bối cảnh:** tạo scene `NavLab` chứa một lính Guard, ba waypoint A/B/C và một player có thể chạy qua cánh cửa. Dữ liệu giả định:

| Nội dung | Giá trị |
| --- | --- |
| Tốc độ NavMeshAgent | 3,5 world unit/giây |
| Stopping Distance | 0,4 world unit |
| Sample Radius | 0,8 world unit |
| Arrival Margin | 0,15 world unit |
| Phát hiện player | Trong bán kính 6 unit trên XZ |
| Mất dấu player | Ngoài bán kính 9 unit trên XZ |
| Repath khi chase | Không thường xuyên hơn 0,5 giây trong demo |
| Retry khi không có đường | 1,5 giây |
| Waypoint A | Nằm trên NavMesh, có đường tới |
| Waypoint B | Nằm trên đảo NavMesh không nối |
| Waypoint C | Nằm trên NavMesh, có đường tới |

### Yêu cầu

1. Xây hình học sàn, tường và vùng B biệt lập; bake NavMesh đúng Agent Type cho Guard.
2. Gắn `NavMeshAgent`, `NavMeshGoalDriver`, `GuardDecision` lên prefab Guard; gán các waypoint và player.
3. Quan sát Guard tới A, bỏ qua B khi không có đường hoàn chỉnh rồi chọn C; nêu vì sao `SamplePosition` không đủ để chấp nhận B.
4. Đưa player vào bán kính 6 unit. Guard chuyển sang truy đuổi; kiểm tra tần suất gọi `SetDestination`.
5. Cho player ra ngoài 9 unit. Guard trở lại tuần tra mà không liên tục đổi state ở mép tầm phát hiện.
6. Đặt player ở vị trí ngoài NavMesh; xác nhận AI retry theo chính sách, không spam yêu cầu mỗi frame.
7. Đóng/mở cửa làm thay đổi lối đi, kiểm tra thời điểm route còn Complete hoặc chuyển Partial/Invalid.
8. Tạo một phiên bản có 30 Guard. Dùng Profiler so sánh khi replan mỗi frame và khi có cooldown, nhưng **không** biến code thành việc gửi hàng nghìn request liên tục trong build phát hành.
9. Chạy player build nếu có thiết bị đích; ghi nhận CPU, memory, chuyển động, Animator và dữ liệu NavMesh được nạp đúng.

### Câu hỏi tự đối chiếu

**1. `SamplePosition` tìm được waypoint B, vì sao chưa đủ?**

Vì nó chỉ tìm **một điểm nằm trên NavMesh** gần B, không chứng minh có tuyến từ Guard tới điểm đó. Phải xem `CalculatePath` và `PathComplete`.

**2. `SetDestination` trả true, Guard chắc chắn tới được mục tiêu chưa?**

Chưa. Nó đã chấp nhận yêu cầu tính đường. Cần đợi `pathPending=false` rồi kiểm tra `pathStatus` và theo dõi tình trạng di chuyển trong runtime.

**3. Nếu `remainingDistance=Infinity` nhưng `velocity=0`, có nên báo Arrived?**

Không. Khoảng cách còn lại chưa xác định; agent có thể đang lập đường hoặc không có đường hợp lệ. Không kết luận chỉ từ vận tốc bằng zero.

**4. Nếu `PathPartial` kết thúc sát mép cầu gần player, có được coi như đã hoàn thành nhiệm vụ “tới player” không?**

Không, trừ khi gameplay định nghĩa chính sách khác. Partial chỉ đi được một phần; hệ nhiệm vụ cần xác nhận đã đạt đích thực sự.

**5. Vì sao dùng bán kính phát hiện 6 và mất dấu 9?**

Để tạo **hysteresis**: AI không lập tức rời Chase rồi trở lại Chase khi khoảng cách dao động nhẹ quanh một ngưỡng duy nhất.

**6. Vì sao không gọi `CalculatePath` tới 100 waypoint mỗi frame?**

Vì tính path có chi phí CPU. Nên chọn danh sách ứng viên nhỏ, có ưu tiên, làm khi cần và giới hạn ngân sách cho nhiều agent.

**7. Guard đứng yên trong khi `pathStatus=PathComplete` có phải đã tới không?**

Không nhất thiết. Agent có thể `isStopped`, bị avoidance chặn, thiếu tốc độ hoặc còn đường nhưng không tiến triển. Kiểm tra `remainingDistance`, velocity, pathPending và progress timeout.

**8. Đổi NavMeshObstacle carving hoặc mở cầu có khiến AI phải làm gì?**

Dữ liệu điều hướng/đường hiện tại có thể thay đổi. Cần đánh giá lại path và replan theo chính sách; không giả định một yêu cầu đã được chấp nhận trước đó luôn còn đúng.

## 15. Ghi nhớ

Một hệ tìm đường Unity đáng tin cậy không chỉ biết **đi tới đâu**, mà còn phải biết **khi nào không thể đi tới đó**:

- **AI chọn đích** dựa trên mục tiêu gameplay; NavMesh chỉ hỗ trợ khả năng di chuyển.
- **`SamplePosition`** tìm điểm NavMesh gần đích, nhưng **không bảo đảm reachable**.
- **`CalculatePath` + `PathComplete`** giúp lọc đường tới được trước khi giao lệnh.
- **`SetDestination`** gửi yêu cầu; phải đợi `pathPending` và theo dõi `pathStatus` runtime.
- **`remainingDistance`** cần được xét với `stoppingDistance`, tính hữu hạn và vận tốc/path để nhận biết arrival.
- **Partial/Invalid/OffNavMesh** cần chính sách fallback, retry có cooldown và ghi nhận nguyên nhân.
- **Agent là chủ sở hữu movement**, không để Transform/Animator/physics cùng dịch chuyển mà thiếu giao ước.
- **Kiểm thử trên scene và thiết bị đích** bao gồm sai tầng, đích ngoài NavMesh, cầu đóng, target chuyển động, số NPC lớn và thay đổi asset/runtime NavMesh.

Câu hỏi quan trọng nhất trước mỗi lệnh điều hướng là: **“Đích này có thuộc nơi agent được phép đi, có một tuyến hoàn chỉnh từ vị trí hiện tại, và nếu tuyến mất hiệu lực thì AI sẽ làm gì?”** Trả lời được ba ý đó giúp hệ AI và điều hướng của **GAME_UNITY** ổn định, dễ mở rộng và có thể kiểm thử.
