# Kiểm thử đông tác nhân, kẹt đường và thay đổi môi trường

## 1. Vì sao AI đi được trong Scene nhỏ nhưng thất bại khi đông NPC?

Một NPC Unity có thể tìm đường rất tốt khi đi một mình từ A tới B. Nhưng trong màn chơi thật, nhiều kẻ địch cùng đuổi Player qua cửa hẹp, vật cản được đẩy tới vị trí mới, cầu bị đóng hoặc một Scene additive chứa lối đi bị dỡ. Khi đó NPC có thể đứng thành cụm, chen nhau liên tục, đi vòng không cần thiết hoặc chờ mãi vì đích không còn đường tới.

Để xử lý đúng, cần **tách ba tầng**:

1. **Dữ liệu điều hướng:** bề mặt nào được phép đi, vùng cấm, bán kính tác nhân và những kết nối giữa các khu vực.
2. **Tìm đường:** `NavMeshAgent` tìm một hành trình trên NavMesh tới đích được yêu cầu.
3. **Chuyển động và tránh va chạm cục bộ:** các agent điều chỉnh vận tốc khi gặp nhau hoặc gặp chướng ngại. Local avoidance **không bảo đảm** mọi đám đông sẽ tránh tắc nghẽn hay không bao giờ kẹt.

Chủ đề thuộc phần **AI và điều hướng** của module `GAME_UNITY`, kết hợp GameObject, Prefab, Scene, C# với `MonoBehaviour`, vật lý/collider, animation và công cụ đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

- Thiết kế các phép thử có số lượng NPC tăng dần, cửa hẹp và vật cản di động.
- Phân biệt NPC **đã tới đích, đang tính đường, đường không đầy đủ, bị chặn, cố ý đứng yên** và **thật sự tiến triển quá chậm**.
- Cấu hình NavMesh, `NavMeshAgent` và `NavMeshObstacle` cho môi trường thay đổi.
- Viết mã quan sát tình trạng kẹt và lập lịch yêu cầu tìm đường lại, tránh gọi `SetDestination` không kiểm soát mỗi frame.
- Đánh giá bằng tỷ lệ tới đích, thời gian di chuyển, số lần kẹt, frame time và chi phí CPU.

## 2. Những thành phần cần có trước khi kiểm thử

Ở dự án Unity sử dụng hệ NavMesh dựa trên GameObject, công cụ dựng bề mặt như **NavMeshSurface** thường nằm trong package **AI Navigation**. Tên menu, cách bake và API có thể khác giữa các phiên bản Unity/package; hãy kiểm tra cấu hình đang dùng. Cơ chế thông dụng là xây NavMesh từ hình học Scene và để `NavMeshAgent` điều hướng trên dữ liệu đó.

| Thành phần | Vai trò | Kiểm tra trước khi Play |
| --- | --- | --- |
| `NavMeshSurface` / dữ liệu NavMesh | Xác định vùng đi được và vùng bị loại trừ | Đã build/bake đúng bề mặt, agent type, layer và phạm vi hình học. |
| `NavMeshAgent` | Tìm đường và điều khiển chuyển động agent | `radius`, `height`, `speed`, `acceleration`, `angularSpeed`, `stoppingDistance` phù hợp. |
| `NavMeshObstacle` | Đại diện vật cản cho local avoidance; có thể **Carve** vào dữ liệu NavMesh | Kích thước/hướng phù hợp; xem chính sách cập nhật khi vật cản di chuyển. |
| `NavMeshLink` / kết nối điều hướng | Cho phép vượt qua những vùng NavMesh không nối trực tiếp | Điểm đầu/cuối và agent type đúng, logic traverse phù hợp nếu có chuyển động đặc biệt. |
| `Area Mask`, area costs | Hạn chế hoặc định giá khu vực mà agent được phép đi | Không vô tình cấm hành lang duy nhất của NPC. |
| `Animator`, motor, collider | Biểu diễn chuyển động, va chạm với gameplay | Không có hai hệ thống cùng ép vị trí GameObject trái ngược. |

**Chú ý:** `NavMeshAgent` thuộc mô hình điều hướng 3D/world-space thông thường của Unity. Game 2D top-down có thể dùng cách tiếp cận tương thích thích hợp, nhưng không mặc định NavMeshSurface 3D hoạt động đúng cho mọi mặt phẳng XY hoặc tự kết hợp với `Rigidbody2D`. Trong bài, ví dụ dùng môi trường 3D XZ với NPC có capsule/Animator.

### Agent type và kích thước phải giống nhau lúc bake lẫn lúc chạy

Một hành lang rộng 1,2 unit có thể cho NPC bán kính 0,3 unit đi qua nhưng không đủ cho agent lớn bán kính 0,8 unit. Nếu bake NavMesh cho kiểu agent nhỏ rồi cho agent lớn sử dụng tùy tiện, kết quả dễ thành đường hợp lệ về dữ liệu nhưng mô hình cơ thể bị va chạm hoặc chuyển động sai.

Kiểm tra `Agent Type` của NavMeshSurface, agent type ID của `NavMeshAgent`, các vùng bị khoét, cầu thang và độ dốc trước khi kết luận “AI tìm đường lỗi”.

## 3. Trạng thái đi đường: không phải đứng yên là kẹt

Những thuộc tính quan trọng của `NavMeshAgent`:

| Thuộc tính | Cho biết điều gì? | Hạn chế khi diễn giải |
| --- | --- | --- |
| `isOnNavMesh` | Agent hiện gắn với NavMesh hợp lệ hay không | Nếu false, không nên truy vấn/gửi lệnh điều hướng như thể agent đã sẵn sàng. |
| `pathPending` | Yêu cầu tìm đường đang được xử lý | Trong lúc này, `remainingDistance` có thể chưa đáng tin cậy. |
| `pathStatus` | `PathComplete`, `PathPartial` hoặc `PathInvalid` | Complete không đồng nghĩa agent đã tới nơi hoặc không bị agent khác chặn. |
| `hasPath` | Agent hiện có đường đi để theo | False có thể do chưa đặt đích, đã đến nơi hoặc lỗi; cần kết hợp trạng thái gameplay. |
| `remainingDistance` | Khoảng cách ước tính còn lại dọc hành trình | Có thể là **Infinity/không xác định** nếu chưa biết khoảng cách. |
| `stoppingDistance` | Khoảng cách mong muốn để dừng gần đích | Cần thêm ngưỡng sai số/kiểm tra tốc độ khi quyết định “đã đến”. |
| `velocity` | Vận tốc thực tế do agent báo cáo | Có thể thấp vì tránh nhau, vướng vật, hoặc vì gameplay yêu cầu dừng. |
| `desiredVelocity` | Vận tốc agent mong muốn sau quá trình steering liên quan | Không thay thế việc đo tiến triển thực tế tới đích. |
| `isStopped` | Yêu cầu tạm dừng di chuyển trên đường hiện tại | Đứng yên khi true là **có chủ đích**, không phải kẹt. |
| `isPathStale` | Đường hiện tại bị đánh dấu cần xem xét lại | Không nên mặc định rebuild toàn bộ NavMesh ngay khi thuộc tính này đổi. |

Ta nên phân loại hành vi trước khi cảnh báo:

```mermaid
flowchart TD
    A[Agent không tiến] --> B{isOnNavMesh?}
    B -->|Không| C[Lỗi đặt agent / dữ liệu NavMesh]
    B -->|Có| D{pathPending hoặc isStopped?}
    D -->|Có| E[Đang đợi hoặc tạm dừng có chủ đích]
    D -->|Không| F{Có đường hoàn chỉnh?}
    F -->|Không| G[Kiểm tra đích và khả năng tiếp cận]
    F -->|Có| H{Gần đích?}
    H -->|Có| I[Đã tới, có thể dừng]
    H -->|Không| J{Có tiến triển trong một khoảng thời gian?}
    J -->|Có| K[Đang di chuyển hoặc chen chúc tạm thời]
    J -->|Không| L[Nghi kẹt: ghi log và điều tra]
```

**Không dùng duy nhất** `velocity.magnitude == 0` để kết luận kẹt: agent có thể chờ tính đường, đang đứng trong trạng thái chiến đấu, vừa vào animation hoặc đã nằm trong vùng dừng. Ngược lại, agent có thể chạy vòng tại chỗ với vận tốc khác 0 nhưng **không tiến gần đích**; mức độ tiến bộ về đường đi cần đo riêng ở tình huống đó.

## 4. Dựng Scene thử nghiệm có thể lặp lại

Tạo Scene `CrowdNavigationLab` gồm:

1. **Hai sân rộng** nối qua một hành lang; một tuyến ngắn có cửa hẹp và một tuyến vòng dài hơn.
2. **Điểm xuất phát A** và **đích B** là các Empty GameObject trên bề mặt điều hướng.
3. Một **cửa đóng/mở** có collider và `NavMeshObstacle`; có thể đặt thêm thùng hàng di chuyển.
4. Prefab `EnemyAgent` chứa `NavMeshAgent` và script điều hướng; có thể có Sprite/mesh, Animator và collider nếu game cần tương tác vật lý.
5. Một `NavMeshSurface` đã bake đúng agent type, để nhìn thấy khu vực đi được trong Scene View.

Chạy theo bốn mật độ ví dụ: **1, 20, 80 và 200 agent**. Đây là số lượng để tạo tải thử, **không** phải khuyến nghị số NPC tối ưu. Spawn trong vùng đủ rộng và không đặt tất cả ở đúng một tọa độ; nếu các capsule chồng nhau khi xuất hiện, bài thử đang đo cả lỗi spawn.

### Chuẩn hóa mỗi lượt

- Cùng Scene, agent type, tốc độ, gia tốc, ưu tiên tránh nhau, fixed timestep và chất lượng đồ họa.
- Đặt cùng seed cho bộ phát vị trí ngẫu nhiên trong **bài kiểm thử**, bảo đảm cùng lộ trình và khoảng cách xuất phát giữa các lượt. Không chỉ ghi “spawn 80 NPC” mà bỏ qua vị trí chúng xuất hiện.
- Reset cửa về cùng trạng thái, xóa kết quả lượt trước; bảo đảm không còn agent của Scene vừa unload.
- Chạy một lần khởi động để phân biệt chi phí tạo GameObject/Animator với chi phí di chuyển ổn định; ghi riêng **spawn spike** và giai đoạn **steady state**.
- Nếu có Dynamic NavMesh, ghi thời điểm cập nhật dữ liệu điều hướng, không lẫn với thời điểm collider bắt đầu chuyển động.

## 5. Instrumentation: đo tiến triển mà không spam Console

Để điều tra, cần quan sát một vài agent được chọn trước khi bật log cho cả đàn. Script sau **chỉ chẩn đoán**: không sửa destination, không `Warp`, không reset path và không tạo lại NavMesh.

### `NavAgentStuckProbe.cs`

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class NavAgentStuckProbe : MonoBehaviour
{
    [SerializeField, Min(0.05f)] private float sampleInterval = 0.3f;
    [SerializeField, Min(0f)] private float minProgressSpeed = 0.06f;
    [SerializeField, Min(0.1f)] private float suspectAfter = 2f;
    [SerializeField, Min(0f)] private float arrivalTolerance = 0.15f;

    private NavMeshAgent agent;
    private Vector3 lastPosition;
    private float lastSampleTime;
    private float nextSampleTime;
    private float lowProgressSeconds;
    private bool warningSent;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
    }

    private void OnEnable()
    {
        lastPosition = transform.position;
        lastSampleTime = Time.time;
        nextSampleTime = Time.time + sampleInterval;
        ResetObservation();
    }

    private void Update()
    {
        if (Time.time < nextSampleTime) return;

        float now = Time.time;
        float dt = Mathf.Max(0f, now - lastSampleTime);
        float moved = Vector3.Distance(transform.position, lastPosition);
        lastPosition = transform.position;
        lastSampleTime = now;
        nextSampleTime = now + sampleInterval;

        if (agent == null || !agent.enabled || !agent.isOnNavMesh)
        {
            ResetObservation();
            return;
        }

        // Chỉ kiểm tra khi có lộ trình hoàn chỉnh đang được theo.
        if (agent.isStopped || agent.pathPending || !agent.hasPath ||
            agent.pathStatus != NavMeshPathStatus.PathComplete ||
            agent.isOnOffMeshLink || agent.speed <= 0f ||
            float.IsInfinity(agent.remainingDistance) ||
            agent.remainingDistance <=
                agent.stoppingDistance + arrivalTolerance)
        {
            ResetObservation();
            return;
        }

        if (dt <= 0f) return;
        bool progressed = moved >= minProgressSpeed * dt;

        if (progressed)
        {
            ResetObservation();
            return;
        }

        lowProgressSeconds += dt;
        if (warningSent || lowProgressSeconds < suspectAfter) return;

        warningSent = true;
        Debug.LogWarning(
            $"Nghi kẹt: {name}, remain={agent.remainingDistance:F2}, " +
            $"velocity={agent.velocity.magnitude:F2}, " +
            $"desired={agent.desiredVelocity.magnitude:F2}, " +
            $"path={agent.pathStatus}, pos={transform.position}",
            this);
    }

    private void ResetObservation()
    {
        lowProgressSeconds = 0f;
        warningSent = false;
    }
}
```

**Cách hiểu kết quả:**

- Script không gắn nhãn “kẹt” khi agent đang `pathPending`, bị `isStopped` hoặc đã trong vùng `stoppingDistance`.
- Nếu một agent phải di chuyển nhưng tiến dưới ngưỡng trong ít nhất 2 giây game, script báo **nghi kẹt đúng một lần trong đợt đó**. Nếu agent tiến lại, trạng thái cảnh báo được reset.
- Đây là **heuristic**, không phải bằng chứng không thể tới đích. Một NPC dừng đợi ở cửa, đứng xếp hàng hoặc bị animation root motion làm lệch vị trí vẫn có thể bị đánh dấu.
- Script đo **quãng di chuyển thực của Transform** giữa hai mẫu. Một tác nhân đi vòng tròn có thể thoát cảnh báo dù `remainingDistance` không giảm; bài test cần đo thêm tiến độ tới đích khi phân tích loại kẹt này.
- Nếu agent `PathPartial` hoặc `PathInvalid`, nên ghi nhận vào **loại lỗi khác** (đường không hoàn chỉnh), thay vì bỏ chung vào số lượng kẹt.

Chỉ bật probe cho một nhóm agent điều tra hoặc cấu hình lấy mẫu/thống kê tập trung. `Debug.LogWarning` hàng trăm lần vẫn có thể gây tốn CPU và làm sai kết quả đo hiệu năng.

## 6. Yêu cầu tìm đường lại có giới hạn

Khi Player chạy, đích thay đổi hoặc cửa được mở, một NPC cần cập nhật destination. Nhưng gọi `SetDestination(target.position)` liên tục trong mọi `Update` của hàng trăm NPC tạo thêm yêu cầu tính đường và khó quan sát thời điểm chúng trở nên không hợp lệ.

Một mẫu **repath định kỳ có điều kiện**, dùng cho agent đuổi mục tiêu:

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class PeriodicTargetPlanner : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0.1f)] private float repathInterval = 0.5f;
    [SerializeField, Min(0f)] private float targetMoveThreshold = 0.7f;

    private NavMeshAgent agent;
    private float nextRepathTime;
    private Vector3 previousDestination;
    private bool hasRequestedDestination;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
    }

    private void OnEnable()
    {
        hasRequestedDestination = false;
        nextRepathTime = Time.time;
    }

    private void Update()
    {
        if (target == null || agent == null ||
            !agent.enabled || !agent.isOnNavMesh ||
            agent.isStopped || Time.time < nextRepathTime)
            return;

        nextRepathTime = Time.time + repathInterval;
        Vector3 goal = target.position;

        bool targetMoved = !hasRequestedDestination ||
            (goal - previousDestination).sqrMagnitude >=
                targetMoveThreshold * targetMoveThreshold;

        bool routeNeedsRefresh = !agent.pathPending &&
            (!agent.hasPath || agent.isPathStale ||
             agent.pathStatus != NavMeshPathStatus.PathComplete);

        if (!targetMoved && !routeNeedsRefresh) return;

        // SetDestination yêu cầu tìm đường, không đảm bảo PathComplete.
        if (agent.SetDestination(goal))
        {
            previousDestination = goal;
            hasRequestedDestination = true;
        }
    }
}
```

Trong ví dụ, một yêu cầu bị lỗi sẽ chỉ được thử lại tối đa theo nhịp `repathInterval`. Một đường partial có thể bị yêu cầu lại theo chu kỳ nếu tình trạng không đổi; **game thật nên tăng thời gian chờ (backoff)** khi liên tục thất bại, hoặc chuyển sang mục tiêu dự phòng thay vì tính lại cùng một đường vô ích.

Lưu ý lúc đông NPC: cùng `repathInterval = 0.5` chưa đủ để phân bố tải nếu tất cả agent được spawn cùng frame. Có thể **stagger** thời điểm kiểm tra bằng một offset có kiểm soát (ví dụ theo ID hoặc seed) để giảm spike yêu cầu tìm đường đồng thời. Thời gian chậm hơn khi replan phải được đánh đổi với khả năng phản hồi của AI.

### Tại sao không tự động dịch chuyển agent khi nghi kẹt?

`NavMeshAgent.Warp` có thể đưa một agent tới vị trí mới, nhưng dùng `Warp` mỗi khi đứng yên 2 giây sẽ che lỗi đường đi, gây NPC xuyên chướng ngại hoặc xuất hiện bất ngờ trước mặt người chơi. Một chính sách khôi phục hợp lý theo cấp độ:

1. Kiểm tra trạng thái gameplay có yêu cầu chờ hay không; nếu có, **không can thiệp**.
2. Nếu đường bị `Partial/Invalid`, kiểm tra mục tiêu trên NavMesh/Area Mask và chọn fallback.
3. Nếu đường hoàn chỉnh mà không tiến triển, thử replan có giới hạn, đổi điểm đích trung gian hoặc chờ khoảng thời gian hợp lý.
4. Nếu vẫn không thể đi, báo tình trạng cho logic AI (chuyển sang tuần tra, chọn hướng khác, hủy truy đuổi); chỉ dịch chuyển agent khi đó là **quyết định thiết kế có chủ đích** và điểm mới đã được xác thực.

## 7. Thay đổi môi trường: cửa, thùng hàng, cầu và Scene

### 7.1. NavMeshObstacle và Carving

`NavMeshObstacle` có thể cho các agent tránh một vật thể, nhưng **local avoidance** và **thay đổi khả năng tìm đường** là hai việc khác nhau. Khi bật **Carve**, chướng ngại có thể tạo vùng cắt khỏi NavMesh, khiến đường mới được tính lại quanh vật cản.

| Trạng thái vật cản | Cách ứng xử nên thử | Rủi ro |
| --- | --- | --- |
| Thùng hàng **đang di chuyển** | Tránh cục bộ; cập nhật vùng cản theo cấu hình và khả năng hệ thống | Các agent có thể tránh tại chỗ nhưng chưa tính lại tuyến xa hơn. |
| Thùng hàng **đã đứng yên** | Carving cập nhật vùng không thể đi | Có độ trễ cập nhật; cần kiểm tra đường sau khi hệ thống xử lý thay đổi. |
| Cửa **đóng** | Không cho đường xuyên qua khung cửa | Nếu chỉ bật collider mà không cập nhật dữ liệu điều hướng, đường vẫn có thể đi xuyên qua trong kế hoạch. |
| Cửa **mở** | Bỏ vùng cắt/đồng bộ trạng thái điều hướng | Agent cần có cơ hội tìm lại đường hợp lệ, tránh spam `SetDestination`. |

Các thuộc tính như **Carve Only Stationary**, **Move Threshold** và **Time To Stationary** ảnh hưởng thời điểm carving được cập nhật khi vật cản di chuyển. Chuyển động của chướng ngại không có nghĩa NavMesh được tái dựng ngay tức thời trong cùng frame. Hãy xác minh bằng Scene View và trạng thái đường đi sau khi cửa mở/đóng.

**Không gắn `NavMeshAgent` và `NavMeshObstacle` hoạt động như hai hệ di chuyển/tránh nhau cạnh tranh trên cùng một nhân vật.** Nếu cần NPC có thể trở thành vật cản tĩnh sau khi chết, chuyển trạng thái có chủ đích: dừng/tắt agent và bật obstacle khi phù hợp, rồi kiểm tra carving và lifecycle.

### 7.2. Khi phải cập nhật cả NavMeshSurface

Carving thích hợp cho một số chướng ngại cục bộ; không phải công cụ biến cả kết cấu level mới thành bề mặt đi được. Nếu một **cây cầu được dựng thêm** hoặc địa hình thay đổi đáng kể, có thể cần cập nhật NavMeshData qua hệ thống NavMeshSurface của package đang dùng, hoặc chuyển đổi giữa dữ liệu NavMesh được chuẩn bị trước.

Các thao tác build/update NavMesh tại runtime có chi phí CPU và có thể tạo điểm đồng bộ/khởi tạo lại đường của nhiều agent. Nên lập lịch cập nhật theo sự kiện thực sự thay đổi geometry, tránh rebuild toàn bộ bề mặt mỗi frame. Với scene streaming, xác định NavMeshData thuộc Scene nào và khi nào dữ liệu được thêm/gỡ trước lúc agent đặt đường.

### 7.3. Liên kết qua khu vực không nối trực tiếp

Nếu một NPC cần vượt khe hở, leo qua cửa sổ hoặc nhảy từ mái này sang mái khác, hai vùng NavMesh riêng biệt có thể cần `NavMeshLink` hoặc cơ chế nối tương ứng. Bật đường nối không có nghĩa chuyển động vật lý/animation qua chỗ đó tự trở nên đẹp: cần quyết định có để agent tự traverse hay tắt auto traversal để animation/motor điều khiển. Khi kiểm thử, phân loại thời gian agent **đang đi qua link** riêng, không đánh dấu kẹt chỉ vì nó đứng lại chờ hoạt ảnh.

### 7.4. Unload Scene và mất đích

Nếu NPC và mục tiêu ở hai Scene additive, unload Scene chứa mục tiêu có thể khiến `target == null` theo ngữ nghĩa Unity. Script điều hướng nên dừng truy cập target, bỏ nhiệm vụ hiện tại và chọn trạng thái mới. Nếu Scene chứa dữ liệu NavMesh hoặc link bị unload, đường cũ có thể không còn hợp lệ; agent cần kiểm tra lại `isOnNavMesh` và route sau khi scene transition hoàn tất.

Một manager sống xuyên Scene không được giữ tham chiếu đến Transform của đối tượng đã bị Destroy như thể nó vẫn hợp lệ. Khi respawn mục tiêu, bind **instance mới**; đừng tái sử dụng tham chiếu từ Scene trước.

## 8. Đông tác nhân: tránh nhau không bằng điều phối đám đông

Khi có nhiều agent cùng qua một cánh cửa, thuật toán tránh va chạm cục bộ có thể phát sinh **kẹt kiểu đối xứng**, chen ngang hoặc hiện tượng nhiều agent cùng quyết định đổi hướng. Có thể thấy agent vẫn có `PathComplete` nhưng không còn tiến được do hàng đợi quá dày.

Các nhóm giải pháp nên xét từ đơn giản đến phức tạp:

| Vấn đề thực tế | Hướng giải pháp | Đánh đổi |
| --- | --- | --- |
| Quá nhiều agent cùng spawn một điểm | Phân bố spawn, dùng `NavMesh.SamplePosition` trong phạm vi nhỏ và kiểm tra chồng lấn | Cần vị trí xuất hiện hợp lệ và công bằng. |
| Tắc một hành lang quá hẹp | Nới geometry, tách luồng, bổ sung lối thay thế | Có thể ảnh hưởng thiết kế level. |
| Agent đổi hướng liên tục | Điều chỉnh avoidance quality, radius, priority và nhịp cập nhật mục tiêu | Tránh nhau tốt hơn có thể tốn CPU và không bảo đảm hết deadlock. |
| Tất cả yêu cầu đường trong cùng frame | Stagger repath theo nhóm/ID | Độ phản hồi có thể tăng trễ vài phần giây. |
| Tắc vì mục tiêu ở đúng một vị trí | Phân bố các điểm bao quanh mục tiêu, dùng slot/formation hoặc xếp hàng | AI cần quản lý vị trí mục tiêu phụ, tránh chồng chéo. |
| Đám đông đứng mãi dù còn đường | Phát hiện progress thấp, giới hạn thời gian chờ, đổi điểm tạm thời | Hệ điều phối phức tạp hơn. |
| CPU chạm ngưỡng khi nhiều NPC | Giảm tần suất suy luận AI, LOD simulation, hạn chế số agent hoạt động | Cần đảm bảo gameplay không thay đổi khó dự đoán. |

`avoidancePriority` giúp chỉ định tương quan ưu tiên khi tránh nhau nhưng **không** phải hệ thống “được quyền qua cửa trước” với thứ tự bảo đảm tuyệt đối. Nếu thiết kế cần một hàng đợi ổn định, hãy làm cơ chế queue/slot ở cấp gameplay, không mong local avoidance tự điều phối lịch.

**Đừng tối ưu bằng cách chỉ giảm tốc độ toàn bộ NPC** khi thấy đám đông kẹt. Việc giảm tốc có thể giúp ít va chạm hơn nhưng cũng có thể làm hết thời gian chờ và khiến AI phản hồi chậm. Đo nguyên nhân: đường, geometry, steering, target hay CPU.

## 9. Đo gì để biết một cấu hình tốt hơn?

Một phép thử đông tác nhân cần cả **đúng chức năng** lẫn **hiệu năng**.

| Chỉ số | Cách đo | Vì sao hữu ích |
| --- | --- | --- |
| **Tỷ lệ đến đích** | Số agent tới vùng `stoppingDistance + tolerance` / số agent có đích hợp lệ | Thể hiện khả năng hoàn tất hành trình. |
| **Thời gian tới đích** | Thời điểm yêu cầu route → thời điểm đạt điều kiện tới đích | Thấy hàng đợi và độ trễ khi mật độ tăng. |
| **Số lượt kẹt nghi vấn** | Probe ghi nhận progress thấp trong khoảng thời gian xác định | Phát hiện vùng nóng hoặc chu kỳ tắc đường. |
| **Tỷ lệ PathPartial/PathInvalid** | Phân loại kết quả tìm đường sau khi hết `pathPending` | Phân biệt cấu hình NavMesh/đích không thể tới với tắc cục bộ. |
| **Số lần repath** | Đếm các lệnh `SetDestination` gửi có chủ đích | Tìm việc tính lại đường quá thường xuyên. |
| **Tắc nghẽn theo vùng** | Quan sát số agent và thời gian chờ trong cửa/hành lang | Chỉ ra geometry hoặc chính sách queue gây vấn đề. |
| **Frame time P95/P99, GC Alloc** | Unity Profiler trên build | Nhận ra spike khi spawn, carving và replan đồng thời. |
| **CPU Navigation / Scripts / Physics** | Profiler Timeline, module liên quan của Unity/package | Xem chi phí của navigation so với AI logic, animation hoặc collision. |

Ví dụ nhóm phát triển **tự đặt** ngưỡng cho Scene thử: với 80 NPC và cửa mở, ít nhất 95% agent có đích hợp lệ phải đến trong 20 giây game; mỗi tác nhân chỉ bị cảnh báo kẹt tối đa theo chính sách đã thống nhất; P95 frame time nằm trong ngân sách của nền tảng. Những con số này là **tiêu chí thử nghiệm minh họa**, không phải đặc tính được Unity bảo đảm và không phải dữ liệu đã đo.

### Ma trận thử có thể tái lập

| Ca | Số NPC | Điều kiện | Kỳ vọng chức năng |
| --- | ---: | --- | --- |
| A | 1 | Cửa mở, route trực tiếp | Có `PathComplete`, tới đích, không có cảnh báo kẹt kéo dài. |
| B | 20 | Cửa mở, luồng hai chiều | Agent tránh nhau và hoàn thành trong ngưỡng dự án. |
| C | 80 | Cửa mở, lối hẹp | Ghi thời gian chờ và nơi ùn tắc; không xuất hiện lỗi API/Scene. |
| D | 200 | Hai lối thay thế, agent đồng thời truy đuổi | Đo chi phí replan/avoidance và frame pacing. |
| E | 20 | Cửa đóng trước khi phát lệnh | Đường vòng hoặc Partial/Invalid theo cấu hình, không cố đi xuyên cửa. |
| F | 20 | Cửa đóng khi agent đang đi, mở lại sau 3 s | Đường đổi đúng sau cập nhật, không spam yêu cầu mỗi frame. |
| G | 80 | Thùng hàng chuyển động rồi đứng yên | Local avoidance khi đang di chuyển, carving khi đủ điều kiện. |
| H | 20 | Di chuyển mục tiêu liên tục | Repath theo nhịp giới hạn, không chạy đến vị trí cũ mãi. |
| I | 20 | Đích ngoài NavMesh hoặc area bị cấm | Có phân loại không thể tới, xử lý fallback; không tính là “kẹt do đám đông”. |
| J | 20 | Unload Scene chứa link/mục tiêu | Không còn reference hỏng, không gọi SetDestination vào agent mất NavMesh. |
| K | 80 | Pause/resume hoặc ngắt lệnh AI | Agent cố ý đứng yên không bị báo lỗi kẹt; khôi phục nhiệm vụ có chủ đích. |
| L | 80 | Build trên thiết bị đích 30/60 FPS yêu cầu | So kết quả hành trình và hiệu năng bằng FPS **thực**, không chỉ giá trị giới hạn đặt ra. |

**Thực hiện ít nhất ba lần mỗi ca** với vị trí spawn được tái lập. Đối với bài toán ngẫu nhiên, có thể đo thêm các seed khác để tránh tối ưu chỉ cho một bố trí tình cờ. Không gộp các ca độc lập thành một lượt dài mà không reset Scene; còn sót prefab hoặc dữ liệu NavMesh sẽ làm kết quả không so sánh được.

## 10. Chẩn đoán lỗi theo lớp, không sửa mò

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra trước tiên |
| --- | --- | --- |
| `SetDestination` thất bại hoặc agent không hoạt động | Agent chưa ở trên NavMesh, component disabled, surface chưa sẵn sàng | `isOnNavMesh`, vị trí spawn, NavMeshData và agent type. |
| Đích gần nhưng `PathPartial` | Không có lối nối, area mask bị cấm, cửa đang carve | Visualize NavMesh/link, kiểm tra vị trí target và mask. |
| NPC đứng ở cửa nhưng `PathComplete` | Local avoidance bế tắc, mục tiêu tập trung, cửa bị vật lý chặn | So path, collider, vận tốc, mật độ trong hành lang. |
| NPC quay vòng và không đến | Steering/avoidance oscillation hoặc điểm đích quá gần nhau | Theo dõi `remainingDistance` theo thời gian và vị trí mục tiêu. |
| Đường vẫn xuyên qua cửa đóng | Chỉ thay collider mà không cập nhật NavMesh/carving | Kiểm tra NavMeshObstacle, carve và thời gian cập nhật. |
| Sau khi mở cửa NPC không tính đường lại | Route cũ invalid/partial, thiếu cơ chế repath hoặc chưa cập nhật NavMesh | Kiểm tra `pathPending`, `pathStatus`, `isPathStale` và nhịp SetDestination. |
| Agent bị đẩy lệch khỏi NavMesh | Spawn/teleport sai vị trí, physics và agent cùng làm chủ Transform | Kiểm tra `isOnNavMesh`, tránh ép transform trực tiếp khi agent đang điều khiển. |
| NPC trượt chân dù đi đúng đường | Animator root motion và NavMeshAgent cùng dịch chuyển hoặc tốc độ clip không khớp | Quy định một chủ sở hữu vị trí, đồng bộ animation/motor. |
| Mỗi lần spawn mới FPS giảm mạnh | `Instantiate`, Awake/Animator, NavMesh queries, GC | Dùng Profiler phân biệt spike tạo object với steady state. |
| Nhiều agent tụt FPS nhưng không kẹt | Chi phí avoidance, path requests, animation, physics | So nhóm CPU Navigation/Scripts/Physics, giảm độ dày phép đo. |
| Sau unload không còn đường | Dữ liệu NavMesh/link thuộc Scene đã bị dỡ | Quản lý vòng đời NavMeshData và bind lại mục tiêu instance mới. |

**Đặc biệt với vật lý:** `NavMeshAgent` thường điều khiển vị trí đối tượng theo hệ navigation. Nếu cùng Rigidbody động, script motor và root motion đều cố ghi Transform, agent có thể bị kéo giữa các vị trí và detector báo “kẹt” sai. Cần có chính sách tích hợp rõ (ví dụ một hệ thống quyết định world position và hệ còn lại chỉ cấp ý định), đồng thời kiểm tra collider, root motion và `NavMeshAgent.updatePosition`/`updateRotation` theo mô hình đó.

## 11. Bài tập: đoàn bảo vệ đi qua cửa động

**Bối cảnh:** Scene Unity 3D có khu A và khu B, nối bằng một cửa hẹp và một lối đi vòng. Có 60 guard dùng cùng một Prefab `GuardAgent`, chạy `NavMeshAgent` với `speed=3.5 unit/giây`, `radius=0.35 unit`, `stoppingDistance=0.5 unit`. Mục tiêu `Player` đứng trong khu B. Cửa đóng tại giây thứ 5, mở lại ở giây thứ 9. Một Scene additive chứa lối vòng có thể bị unload tại giây thứ 12.

### Yêu cầu

1. Mô tả việc bake NavMesh/agent type, cấu hình cửa bằng NavMeshObstacle và điều kiện để carving ảnh hưởng đường đi.
2. Thiết kế state machine cho guard: đuổi mục tiêu, chờ route, nhận Partial/Invalid, nghi kẹt, đổi tuyến hoặc chọn vị trí chờ.
3. Chỉ ra cách dùng `NavAgentStuckProbe` để ghi cảnh báo mà **không** coi các guard tạm dừng theo lệnh là bị kẹt.
4. Đề xuất nhịp repath và cách phân bố yêu cầu theo thời gian khi 60 guard cùng thấy Player đổi vị trí.
5. Lập bảng thử cho cửa mở/đóng, đám đông qua cửa, mở lại, unload Scene và Player bị Destroy/respawn.
6. Xác định ít nhất bốn chỉ số cần đo để kết luận cấu hình mới tốt hơn cấu hình cũ.

### Tự đối chiếu

- Dữ liệu NavMesh phải phù hợp với kích thước guard; cửa đóng cần một cơ chế cập nhật đường đúng với geometry (carving hoặc thay đổi NavMeshData), không chỉ có collider cho Player.
- Nếu có lối vòng, các agent có thể tìm route khác sau khi dữ liệu điều hướng và đường đi được cập nhật; nếu lối vòng bị unload và cửa đóng, `PathPartial/Invalid` là **tình trạng không thể tới**, không phải lỗi “kẹt tại chỗ”.
- Với 60 NPC, không gửi toàn bộ yêu cầu `SetDestination` cùng một frame nếu không cần; dùng repath có cooldown, phân bố nhịp và backoff khi tuyến liên tục thất bại.
- Đứng trong hàng chờ có thể là chính sách AI hợp lệ; detector chỉ cung cấp tín hiệu **nghi vấn**. Một hệ quản lý hàng đợi có thể cố tình tạm dừng một số agent.
- Cần so tỷ lệ đến đích, thời gian tới đích, tỷ lệ route partial/invalid, số lần nghi kẹt, số lượt repath, frame time P95/P99 và CPU/GC trên cùng Scene.

## 12. Checklist trước khi chuyển từ demo sang màn chơi thật

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| NPC và NavMeshSurface có cùng agent type không? | Bề mặt đi được phù hợp radius, height và geometry. |
| Có phân biệt không có đường với kẹt cục bộ không? | Log `pathPending`, `pathStatus`, `remainingDistance` và tiến triển theo thời gian. |
| Cửa/thùng di động có cập nhật điều hướng không? | Carving/rebuild đúng sự kiện, có thời điểm kiểm tra sau khi đổi trạng thái. |
| Có cơ chế repath có giới hạn không? | Không `SetDestination` vô điều kiện mỗi frame cho cả đàn. |
| Đám đông có lối đi và mục tiêu hợp lý không? | Không dồn mọi agent vào đúng một điểm không đủ chỗ. |
| Đối tượng bị Destroy/Scene unload được xử lý không? | Agent, target, link và NavMeshData có chủ sở hữu vòng đời rõ. |
| Animation và physics có xung đột với agent không? | Không nhiều hệ đồng thời điều khiển Transform tùy tiện. |
| Kết quả đã được đo trên build chưa? | Có tỷ lệ tới đích, thời gian, kẹt, CPU/frame time/GC cho thiết bị đích. |

**Ghi nhớ:** hệ điều hướng tốt không chỉ là tìm được một `PathComplete` khi Scene tĩnh. Với nhiều tác nhân và môi trường thay đổi, phải kiểm thử riêng **khả năng đi được, trạng thái tìm đường, tốc độ tiến triển, tránh nhau, cập nhật NavMesh và vòng đời Scene/Prefab**. Khi dùng trạng thái có ý nghĩa, chẩn đoán bằng dữ liệu, giới hạn repath và đo Profiler trên thiết bị đích, bạn mới có cơ sở điều chỉnh AI đúng vấn đề thay vì sửa ngẫu nhiên tốc độ hoặc bán kính NPC.
