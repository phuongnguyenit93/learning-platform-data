# Phân tách nhận biết, quyết định và thực thi hành động

Trong trò chơi Unity, một lính gác có thể **nhìn thấy người chơi**, **quyết định đuổi theo** rồi **di chuyển qua NavMesh** để tới gần. Ba việc tưởng như một hành vi duy nhất này thực chất có trách nhiệm khác nhau: cảm biến thu thập thông tin, bộ quyết định lựa chọn mục tiêu, bộ thực thi điều khiển GameObject và hệ điều hướng. Nếu dồn tất cả vào một `Update()` lớn, việc đổi tầm nhìn có thể vô tình sửa tốc độ di chuyển; khi thêm trạng thái tìm kiếm, mã bắt đầu chứa nhiều điều kiện chồng chéo và khó kiểm thử.

Bài thuộc chương **AI và điều hướng** của **GAME_UNITY** — phát triển, phát hành trò chơi Unity với Scene, GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ xây dựng một AI canh gác 3D theo nguyên tắc **Perception → Decision → Action**, sử dụng `Physics.Raycast` để kiểm tra tầm nhìn, chính sách trạng thái đơn giản để quyết định, và `NavMeshAgent` để di chuyển. Bài thực hành tập trung vào **ranh giới giữa các thành phần**, không nhằm tạo một hệ AI chiến đấu hoàn chỉnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **nhận biết** (*perception*), **ra quyết định** (*decision*) và **thực thi** (*action/actuation*) của một NPC.
- Thiết kế dữ liệu quan sát dạng **snapshot** để bộ quyết định không tự đọc Transform, Raycast hoặc NavMesh.
- Sử dụng khoảng cách, góc nhìn và vật cản để xác định mục tiêu có thể được nhìn thấy hay không; hiểu sự khác nhau giữa **thấy**, **nhớ vị trí cuối** và **biết vị trí hiện tại**.
- Chọn hành động bằng một **chính sách thuần** có thể kiểm thử độc lập với Unity Scene.
- Dùng `NavMeshAgent.SetDestination`, `isStopped` và `ResetPath` để thực thi ý định, đồng thời xử lý yêu cầu tính lại đường đi hợp lý.
- Tách **tần suất cảm biến/quyết định** khỏi nhịp render và hiểu khi nào cần cập nhật Physics, Animator và Audio.
- Dựng demo gồm trạng thái **Idle, Chase, Hold, Investigate, Search**, kiểm chứng các chuyển trạng thái khi có tường che khuất.
- Chẩn đoán tình huống AI có quyết định đúng nhưng không di chuyển, hoặc có đường đi nhưng cảm biến không nhìn thấy mục tiêu.

## 2. Vì sao phải chia ba lớp?

Xét yêu cầu: “Nếu nhìn thấy người chơi thì tới gần; nếu mất dấu thì đi đến vị trí nhìn thấy cuối cùng; tìm một lúc rồi thôi”.

| Lớp | Câu hỏi cần trả lời | Đầu vào | Đầu ra | Không nên làm |
| --- | --- | --- | --- | --- |
| **Nhận biết** | “NPC đang biết điều gì?” | Tín hiệu từ Transform, Physics, âm thanh, trigger, bộ nhớ quan sát. | `Observation`: có nhìn thấy, vị trí quan sát được, vị trí cuối cùng từng thấy. | Tự quyết định phải Chase hay Attack; tự gọi `SetDestination`. |
| **Quyết định** | “Với thông tin này, NPC nên làm gì?” | Snapshot, trạng thái gameplay, quy tắc ưu tiên. | `Command`: di chuyển tới X, dừng, điều tra. | Raycast trực tiếp, truy cập Camera/NavMesh, phát âm thanh. |
| **Thực thi** | “Biến ý định thành thay đổi nào trong Scene?” | Command được chọn. | Di chuyển NavMeshAgent, thay Animator parameter, phát SFX/VFX khi hợp lệ. | Tự suy luận mục tiêu có thật sự được nhìn thấy; tự thay luật quyết định. |

```mermaid
flowchart LR
    W["World<br/>Player, tường, collider"]
    P["Perception<br/>khoảng cách + FOV + LOS"]
    O["Observation<br/>snapshot"]
    D["Decision<br/>chính sách / FSM"]
    C["Command<br/>MoveTo / Stop"]
    A["Actuator<br/>NavMeshAgent"]
    W --> P --> O --> D --> C --> A
    A -->|"Đổi vị trí NPC"| W
```

Điểm quan trọng là **mũi tên dữ liệu chỉ đi theo một chiều trong mỗi lượt cập nhật**. Môi trường được thay đổi bởi hành động trước đó sẽ được cảm biến đọc ở lượt kế tiếp. Không có vòng gọi đồng bộ kiểu “Actuator hỏi Sensor, Sensor đổi state, state gọi Actuator” khiến mã khó theo dõi.

### 2.1. Một ví dụ mã ghép mọi thứ vào một chỗ

```csharp
// Ví dụ KHÔNG khuyến nghị cho AI mở rộng.
private void Update()
{
    if (Vector3.Distance(transform.position, player.position) < 10f)
    {
        if (!Physics.Raycast(transform.position, player.position -
            transform.position, 10f, wallMask))
        {
            agent.SetDestination(player.position);
            animator.SetBool("Running", true);
        }
    }
}
```

Mẫu này có nhiều vấn đề: gọi `SetDestination` mỗi frame, không dừng khi mất dấu, kiểm tra Raycast chưa chuẩn hóa độ dài tới mục tiêu, không phân biệt thấy/nghe/nhớ, và ràng buộc trực tiếp cảm biến vào NavMesh và Animator. Với một NPC đơn giản có thể sửa từng lỗi, nhưng khi tăng số NPC, kiến trúc ba lớp giúp kiểm soát thay đổi dễ hơn.

## 3. Perception: nhận biết không đồng nghĩa biết toàn bộ thế giới

Một NPC có thể được cấp sẵn `Transform target` để demo, nhưng điều đó **không có nghĩa NPC luôn được phép biết vị trí target**. Cảm biến phải xác định thông tin nào thực sự được quan sát, sau đó chỉ đưa **thông tin hợp lệ** cho bộ quyết định.

### 3.1. Ba bước kiểm tra tầm nhìn

1. **Khoảng cách:** mục tiêu có trong bán kính phát hiện không? Với NPC đi trên mặt phẳng XZ, có thể so khoảng cách theo phương ngang.
2. **Góc nhìn (Field of View/FOV):** hướng tới mục tiêu có nằm trong nửa góc nhìn quanh `transform.forward` không?
3. **Đường nhìn (Line of Sight/LOS):** có tường hoặc vật cản nằm giữa điểm mắt NPC và điểm ngắm của mục tiêu không? Dùng `Physics.Raycast` với `LayerMask` chỉ gồm vật cản thích hợp.

```text
          NPC hướng nhìn →
              \     TARGET (nhìn thấy)
               \     *
                \   /
                 \ /
                  N ---- [WALL] ---- TARGET (bị che)

Khoảng cách + FOV đạt chưa đủ: đường nhìn còn có thể bị chặn.
```

Nếu chỉ gọi `Vector3.Distance`, NPC có thể “nhìn xuyên tường”. Nếu chỉ gọi Raycast mà không kiểm tra FOV, NPC có thể phát hiện mục tiêu ngay phía sau lưng. Đối với AI nghe tiếng động, đây là **một cảm biến khác**; không nên ép mọi tín hiệu vào điều kiện nhìn thấy.

### 3.2. Observation snapshot và bộ nhớ cuối cùng

Một snapshot có thể chứa:

| Trường | Ý nghĩa |
| --- | --- |
| `Visible` | Mục tiêu đang vượt qua kiểm tra khoảng cách, FOV và LOS ở lượt quan sát này. |
| `VisibleTargetPosition` | Vị trí mục tiêu **chỉ hợp lệ khi `Visible`**. |
| `VisibleDistance` | Khoảng cách tới mục tiêu **khi nhìn thấy**; không phát lộ khoảng cách mục tiêu bị khuất. |
| `HasMemory` | NPC còn nhớ vị trí đã quan sát được trong khoảng thời gian lưu trí nhớ. |
| `LastSeenPosition` | Vị trí mục tiêu **ở lần nhìn thấy gần nhất**, không phải vị trí thật hiện tại khi bị che. |

**Phân biệt quan trọng:** một NPC chạy tới `LastSeenPosition` khi mất dấu là hành vi điều tra hợp lý. Nếu bộ quyết định vẫn đọc trực tiếp `target.position` khi target ẩn sau tường, NPC sẽ đuổi theo người chơi một cách “biết tuốt”, dù cảm biến báo không nhìn thấy.

### 3.3. Những giới hạn của cảm biến đơn giản

- `Physics.Raycast` dùng hệ **Physics 3D**; game 2D cần `Physics2D` và Collider2D.
- Raycast tới **một điểm** có thể bị chặn dù một phần cơ thể mục tiêu vẫn lộ ra; game thực có thể dùng nhiều điểm quan sát.
- Raycast không tự phân biệt đồng đội, cửa kính, bụi mù hay vật cản có thể nhìn xuyên. Cần quy tắc layer/material riêng.
- Nếu điểm mắt nằm **bên trong Collider của tường**, một số truy vấn raycast có thể không phát hiện tường đó theo cách mong đợi.
- Âm thanh, khoảng cách nghe, dấu chân và nghi ngờ (*suspicion*) có thể tạo thêm snapshot, nhưng không nên tự nối chúng vào code điều hướng.

## 4. Decision: chuyển thông tin thành ý định

Với demo lính gác, chọn năm trạng thái:

| State | Điều kiện vào | Lệnh đầu ra |
| --- | --- | --- |
| **Idle** | Không nhìn thấy và không còn ký ức hợp lệ. | Dừng, chờ tín hiệu mới. |
| **Chase** | Nhìn thấy, nhưng còn cách xa hơn ngưỡng tiếp cận. | Di chuyển tới vị trí mục tiêu đang nhìn thấy. |
| **Hold** | Nhìn thấy và đã đủ gần. | Dừng ở khoảng cách mong muốn; chưa thực hiện damage. |
| **Investigate** | Mất tầm nhìn nhưng còn nhớ vị trí cuối, chưa tới nơi. | Đi tới `LastSeenPosition`. |
| **Search** | Mất tầm nhìn, đã tới gần vị trí cuối và ký ức còn hạn. | Dừng/quan sát; sau khi hết hạn sẽ về Idle. |

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Chase: Thấy target và còn xa
    Idle --> Hold: Thấy target và đủ gần
    Chase --> Hold: Thấy target và đủ gần
    Hold --> Chase: Target chạy xa
    Chase --> Investigate: Mất dấu, còn nhớ
    Hold --> Investigate: Mất dấu, còn nhớ
    Investigate --> Search: Tới vị trí cuối
    Investigate --> Chase: Nhìn thấy lại, còn xa
    Search --> Chase: Nhìn thấy lại, còn xa
    Search --> Idle: Hết thời hạn nhớ
    Investigate --> Idle: Hết thời hạn nhớ
```

Sơ đồ thể hiện các đường đi tiêu biểu, không liệt kê hết mọi đường chuyển: ví dụ thấy lại mục tiêu ở cự ly gần có thể chuyển thẳng sang **Hold** từ bất kỳ state nào.

### 4.1. Quy tắc ưu tiên và tính thuần

Ưu tiên trong mỗi lượt ra quyết định:

1. Nếu **đang nhìn thấy**, chọn **Chase hoặc Hold** theo khoảng cách.
2. Nếu **không nhìn thấy nhưng còn ký ức**, chọn **Investigate hoặc Search** theo khoảng cách đến vị trí nhớ.
3. Nếu **không còn thông tin**, chọn **Idle**.

Một **decision function thuần** chỉ cần dữ liệu snapshot, vị trí NPC và các ngưỡng; nó trả về command mà không đọc Scene hoặc thay đổi GameObject. Nhờ đó, bạn có thể kiểm tra bằng dữ liệu giả lập, ví dụ “Visible=false, HasMemory=true, khoảng cách tới last seen = 4 m” phải trả **Investigate**.

### 4.2. Tránh dao động quyết định

Khi mục tiêu ở đúng ranh giới phát hiện, NPC có thể liên tục đổi **Chase ↔ Investigate** vì cảm biến lúc thấy lúc không. Một số cách giảm dao động:

- **Bộ nhớ ngắn**: mất tầm nhìn chưa lập tức trở về Idle.
- **Hysteresis**: ngưỡng nhìn thấy và ngưỡng mất dấu khác nhau, hoặc yêu cầu thấy liên tiếp vài lượt.
- **Cooldown/chặn thay state**: chỉ khi có lý do gameplay; không khóa cứng quá mức khiến NPC chậm phản ứng.
- **Nguồn quan sát nhất quán**: tránh đổi nhiều điểm ray và LayerMask không kiểm soát.

Trong demo, ta triển khai bộ nhớ theo **giây game** bằng `Time.time`; khi `Time.timeScale = 0`, bộ nhớ không tự hết hạn vì game đang Pause. Nếu thiết kế cần truy đuổi theo thời gian thực kể cả khi Pause, phải dùng đồng hồ unscaled và có quyết định chủ đích.

## 5. Action: thực thi lệnh mà không quyết định thay AI

`NavMeshAgent` giải quyết phần **đi đến đích trên vùng NavMesh đã bake**. Nó không tự biết người chơi có đang trốn sau tường hoặc AI phải ưu tiên điều tra hay tấn công.

| API/trạng thái | Vai trò | Lưu ý |
| --- | --- | --- |
| `agent.SetDestination(position)` | Yêu cầu tính/đi theo đường tới một điểm. | Có thể cần một số frame để tính đường; trả về true **không có nghĩa đích chắc chắn đi tới được**. |
| `agent.isOnNavMesh` | Agent hiện đang gắn với một NavMesh hợp lệ. | Nếu false, cần kiểm tra NavMesh bake, vị trí spawn và agent type. |
| `agent.pathPending` | Đường đang trong quá trình được tính. | Tránh kết luận thất bại ngay khi vừa `SetDestination`. |
| `agent.pathStatus` | `PathComplete`, `PathPartial` hoặc `PathInvalid` theo kết quả hiện có. | Partial có thể khiến Agent chỉ đi tới điểm gần đích nhất. |
| `agent.remainingDistance` | Khoảng cách còn lại theo đường đang dùng. | Có thể chưa có giá trị hữu ích khi đường đang pending/chưa xác định. |
| `agent.isStopped` | Tạm ngừng/tiếp tục di chuyển theo path. | Không xóa path chỉ bằng cách đặt true. |
| `agent.ResetPath()` | Xóa đường hiện tại. | Dùng khi command chuyển sang Stop/Idle để không tiếp tục đuổi điểm cũ. |

Không nên gọi `SetDestination` mỗi `Update` cho hàng trăm NPC nếu vị trí đích không thay đổi đáng kể. Một actuator hợp lý sẽ:

1. Nhận command **MoveTo** hoặc **Stop**.
2. Dừng và xóa path khi nhận Stop.
3. Nếu đang đi, chỉ yêu cầu đường mới khi mục tiêu đổi vị trí đủ xa hoặc path không còn dùng được.
4. Giãn khoảng cách giữa các lần yêu cầu đường để tránh tốn CPU.
5. Ghi nhận trạng thái path để hệ thống cao hơn có thể xử lý việc đích không tới được.

### 5.1. NavMesh, Physics và Animator là các hệ khác nhau

- **NavMesh** biết vùng nào có thể đi và cách tìm đường.
- **Physics** kiểm tra tầm nhìn/collision/trigger.
- **Animator** trình diễn Idle/Run/Attack theo kết quả controller.

Một bức tường có **Collider** đủ để chặn raycast nhưng **chưa chắc đã chặn đường NavMesh** nếu dữ liệu bake không đánh dấu nó là vật cản. Ngược lại, khu vực không thể đi trên NavMesh vẫn có thể không che khuất raycast. Khi thấy AI “biết đúng nhưng đi xuyên tường”, hãy kiểm tra **dữ liệu NavMesh**, không chỉ Sensor.

## 6. Nhịp cập nhật và quyền sở hữu trạng thái

Đối với một vài NPC, gọi perception/decision mỗi frame có thể chấp nhận được. Với nhiều NPC, không cần Raycast và tính lại chính sách 60–120 lần/giây nếu game chỉ cần phản ứng trong khoảng 0,1–0,2 giây.

| Công việc | Nhịp thông dụng | Ghi chú |
| --- | --- | --- |
| Đọc khoảng cách/FOV/LOS | Mỗi **0,1–0,2 giây game** cho demo. | Lọc rẻ trước: khoảng cách → góc → Raycast. |
| Chọn trạng thái | Sau một snapshot mới. | Không đọc lại môi trường trong Decision. |
| Gửi `SetDestination` | Khi đích đổi đủ xa, hoặc cần path mới; có throttle. | Kết quả path có thể đến bất đồng bộ. |
| NavMeshAgent di chuyển | Hệ navigation của Unity cập nhật theo lịch của nó. | Không tự gọi `Transform.Translate` để “giúp” Agent. |
| Animator nhận tốc độ | `Update`/logic trình diễn tùy kiến trúc. | Có thể đọc `agent.velocity.magnitude` thay vì gắn chặt vào Sensor. |
| Damage/hit/cooldown | Hệ combat có quyền quyết định, thường theo nhịp gameplay/physics thích hợp. | Không sinh damage từ một câu lệnh `MoveTo`. |

Một **AI Brain** duy nhất điều phối pipeline và giữ nhịp update. Sensor chỉ tạo snapshot; Policy trả command; Actuator điều khiển Agent. Có thể thay Policy bằng behavior tree hoặc utility AI mà không cần viết lại Raycast/SetDestination.

## 7. Thực hành: lính gác nhìn, đuổi theo và điều tra

Bài thực hành dùng **Physics 3D** và **NavMeshAgent** trong Scene 3D. Ta tạo **bốn script** độc lập, rồi gắn ba Component vào GuardRoot; script chính gọi chúng theo thứ tự. Không cần Input System để chạy ví dụ: có thể chỉnh vị trí PlayerRoot trong Play Mode hoặc dùng chuyển động mẫu ở mục 7.6.

### 7.1. Dựng Scene và NavMesh

Chuẩn bị trong Editor:

1. Tạo `Ground` (Plane) và `GuardRoot` (Empty GameObject) tại vị trí nằm trên nền.
2. Tạo child `Visual` (Capsule mesh) và `Eyes` ở local `(0, 1.5, 0)` dưới GuardRoot. Nếu dùng primitive Capsule, có thể bỏ Collider mặc định trên **Visual** trong demo để tránh một Collider tĩnh bị di chuyển bởi NavMeshAgent.
3. Tạo `PlayerRoot` với child `Visual` và child `AimPoint` ở gần đầu, ví dụ local `(0, 1.2, 0)`.
4. Tạo `Wall` (Cube) làm vật cản nhìn thấy; đảm bảo có **BoxCollider 3D**.
5. Tạo Layer `VisionBlocker` và gán cho Wall; giữ PlayerRoot và GuardRoot **không thuộc layer đó**.
6. Gắn `NavMeshAgent` vào GuardRoot, để **Base Offset**, Radius, Height, Speed và Angular Speed phù hợp độ lớn mô hình.
7. Với dự án Unity dùng package **AI Navigation**, kiểm tra trong Package Manager đã có `com.unity.ai.navigation`; gắn **NavMeshSurface** cho nền/hệ thống vùng đi, chọn Agent Type phù hợp và **Bake** theo Inspector của phiên bản đang dùng. Trong phiên bản cũ, giao diện bake/navigation có thể khác.
8. Đảm bảo **Ground có vùng NavMesh đi được**, Wall được loại khỏi đường đi bằng dữ liệu bake hoặc **NavMeshObstacle/Carve** nếu đó là vật cản động phù hợp. Kiểm tra vùng đi được bằng visualization trước khi chạy.
9. Đặt GuardRoot **đúng trên NavMesh**, hướng mặc định về **world +Z**, rồi bố trí Player ở phía trước. Lưu Scene ở Edit Mode.

```text
GuardRoot (NavMeshAgent, GuardSensor, GuardActuator, GuardBrain)
├── Visual
└── Eyes

PlayerRoot
├── Visual
└── AimPoint

Ground (NavMeshSurface phù hợp hoặc nằm trong nguồn bake)
Wall   (BoxCollider, Layer VisionBlocker, chặn đường NavMesh nếu cần)
```

**Hai điều kiện độc lập:** Wall phải được Sensor nhận là **vật cản tầm nhìn** (Physics 3D + Layer), và nếu muốn NPC đi vòng, Wall còn phải được **NavMesh coi là vật cản đường đi**. Không dùng việc một bên hoạt động đúng để suy ra bên kia đã cấu hình đúng.

### 7.2. Code 1 — `GuardSensor.cs`: nhận biết và nhớ mục tiêu

Lưu script sau vào `Assets/Scripts/GuardSensor.cs`:

```csharp
using UnityEngine;

public readonly struct GuardObservation
{
    public readonly bool Visible;
    public readonly Vector3 VisibleTargetPosition;
    public readonly float VisibleDistance;
    public readonly bool HasMemory;
    public readonly Vector3 LastSeenPosition;

    public GuardObservation(
        bool visible, Vector3 visiblePosition, float visibleDistance,
        bool hasMemory, Vector3 lastSeenPosition)
    {
        Visible = visible;
        VisibleTargetPosition = visiblePosition;
        VisibleDistance = visibleDistance;
        HasMemory = hasMemory;
        LastSeenPosition = lastSeenPosition;
    }
}

public sealed class GuardSensor : MonoBehaviour
{
    [Header("Mục tiêu và điểm quan sát")]
    [SerializeField] private Transform target;
    [SerializeField] private Transform targetAimPoint;
    [SerializeField] private Transform eyes;

    [Header("Tầm nhìn")]
    [SerializeField, Min(0.1f)] private float viewRadius = 9f;
    [SerializeField, Range(1f, 360f)] private float viewAngle = 130f;
    [SerializeField] private LayerMask visionBlockers;
    [SerializeField, Min(0f)] private float memorySeconds = 5f;

    private bool hasSeenTarget;
    private Vector3 lastSeenPosition;
    private float lastSeenAt;

    public GuardObservation Observe()
    {
        bool visible = false;
        float distance = float.PositiveInfinity;
        Vector3 observedPosition = Vector3.zero;

        if (target != null)
        {
            // NPC đi trên XZ: khoảng cách và FOV tính theo mặt phẳng.
            Vector3 toTarget = target.position - transform.position;
            toTarget.y = 0f;
            float planarDistance = toTarget.magnitude;

            Vector3 forward = transform.forward;
            forward.y = 0f;

            bool inViewAngle =
                toTarget.sqrMagnitude < 0.0001f ||
                forward.sqrMagnitude < 0.0001f ||
                Vector3.Angle(forward, toTarget) <= viewAngle * 0.5f;

            if (planarDistance <= viewRadius && inViewAngle)
            {
                Vector3 from = eyes != null
                    ? eyes.position : transform.position + Vector3.up * 1.5f;

                Vector3 to = targetAimPoint != null
                    ? targetAimPoint.position : target.position + Vector3.up * 1.2f;

                Vector3 delta = to - from;
                bool blocked =
                    delta.sqrMagnitude > 0.0001f &&
                    Physics.Raycast(
                        from, delta.normalized, delta.magnitude,
                        visionBlockers, QueryTriggerInteraction.Ignore);

                visible = !blocked;
            }

            if (visible)
            {
                observedPosition = target.position;
                distance = planarDistance;
                lastSeenPosition = observedPosition;
                lastSeenAt = Time.time;
                hasSeenTarget = true;
            }
        }

        bool hasMemory = hasSeenTarget &&
            Time.time - lastSeenAt <= memorySeconds;

        if (!hasMemory)
            hasSeenTarget = false;

        // Khi bị che, không truyền vị trí hiện tại của target.
        return new GuardObservation(
            visible, observedPosition, distance,
            hasMemory, lastSeenPosition);
    }
}
```

**Cách hiểu script:**

- `target` và `targetAimPoint` được gán qua Inspector để demo, nhưng Policy **chỉ nhận snapshot**, không có quyền đọc trực tiếp Transform mục tiêu.
- `visionBlockers` phải chứa **layer tường/vật cản**, không chứa Player hoặc Guard. Nếu mask rỗng, raycast không phát hiện bất kỳ vật cản nào: NPC có thể nhìn xuyên tường.
- Kiểm tra khoảng cách và FOV trước Raycast để tránh truy vấn vật lý không cần thiết.
- `Time.time` là giây **game**, nên bộ nhớ tạm dừng khi `Time.timeScale = 0`. Nó không phản ánh thời gian server hoặc đồng hồ ngày tháng.
- Nếu mục tiêu không nhìn thấy, `VisibleTargetPosition` trả `Vector3.zero`, không làm lộ vị trí ẩn. Bộ quyết định chỉ dùng `LastSeenPosition` khi `HasMemory`.

### 7.3. Code 2 — `GuardPolicy.cs`: quyết định thuần

Lưu trong `Assets/Scripts/GuardPolicy.cs`. Script **không phải MonoBehaviour** và không gắn vào GameObject:

```csharp
using UnityEngine;

public enum GuardMode
{
    Idle,
    Chase,
    Hold,
    Investigate,
    Search
}

public readonly struct GuardCommand
{
    public readonly GuardMode Mode;
    public readonly bool Move;
    public readonly Vector3 Destination;

    public GuardCommand(GuardMode mode, bool move, Vector3 destination)
    {
        Mode = mode;
        Move = move;
        Destination = destination;
    }
}

public static class GuardPolicy
{
    public static GuardCommand Decide(
        GuardObservation observation,
        Vector3 guardPosition,
        float holdDistance,
        float searchArrivalDistance)
    {
        if (observation.Visible)
        {
            if (observation.VisibleDistance <= holdDistance)
                return new GuardCommand(
                    GuardMode.Hold, false, Vector3.zero);

            return new GuardCommand(
                GuardMode.Chase, true,
                observation.VisibleTargetPosition);
        }

        if (observation.HasMemory)
        {
            Vector3 difference =
                observation.LastSeenPosition - guardPosition;
            difference.y = 0f;

            if (difference.sqrMagnitude <=
                searchArrivalDistance * searchArrivalDistance)
            {
                return new GuardCommand(
                    GuardMode.Search, false, Vector3.zero);
            }

            return new GuardCommand(
                GuardMode.Investigate, true,
                observation.LastSeenPosition);
        }

        return new GuardCommand(
            GuardMode.Idle, false, Vector3.zero);
    }
}
```

`GuardPolicy.Decide` không phụ thuộc `NavMeshAgent`, `Physics.Raycast` hoặc GameObject. Bạn có thể gọi bằng những snapshot giả để kiểm tra:

| Snapshot giả | Vị trí Guard | Kết quả |
| --- | --- | --- |
| Visible=true, distance=6, target=(4,0,5) | (0,0,0) | Chase tới (4,0,5). |
| Visible=true, distance=1, target=(1,0,0) | (0,0,0) | Hold, không gửi đường đi. |
| Visible=false, HasMemory=true, LastSeen=(5,0,0) | (0,0,0) | Investigate tới (5,0,0). |
| Visible=false, HasMemory=true, LastSeen=(0.2,0,0) | (0,0,0) | Search (nếu ngưỡng đến nơi là 0,6). |
| Visible=false, HasMemory=false | (0,0,0) | Idle. |

Trong kiến trúc sản phẩm, logic quyết định có thể chuyển sang **finite-state machine**, behavior tree hoặc utility scoring. Điểm cần giữ là **API đầu vào/đầu ra rõ ràng**, không cho Decision điều khiển NavMesh/Animator trực tiếp.

### 7.4. Code 3 — `GuardActuator.cs`: điều khiển NavMeshAgent

Lưu trong `Assets/Scripts/GuardActuator.cs`:

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class GuardActuator : MonoBehaviour
{
    [SerializeField, Min(0.05f)] private float repathInterval = 0.25f;
    [SerializeField, Min(0.05f)] private float destinationChange = 0.5f;

    private NavMeshAgent agent;
    private bool hasRequestedPath;
    private bool warnedOffNavMesh;
    private Vector3 lastRequestedDestination;
    private float nextRepathAt;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
    }

    public void Execute(GuardCommand command)
    {
        if (agent == null)
            return;

        if (!agent.isOnNavMesh)
        {
            if (!warnedOffNavMesh)
            {
                Debug.LogWarning(
                    "Guard chưa nằm trên NavMesh hợp lệ.", this);
                warnedOffNavMesh = true;
            }
            return;
        }

        warnedOffNavMesh = false;

        if (!command.Move)
        {
            Stop();
            return;
        }

        agent.isStopped = false;

        bool destinationChanged = !hasRequestedPath ||
            (command.Destination - lastRequestedDestination)
            .sqrMagnitude >= destinationChange * destinationChange;

        bool noUsablePath =
            !agent.pathPending &&
            (!agent.hasPath ||
             agent.pathStatus == NavMeshPathStatus.PathInvalid);

        if (Time.time < nextRepathAt ||
            (!destinationChanged && !noUsablePath))
            return;

        nextRepathAt = Time.time + repathInterval;

        if (agent.SetDestination(command.Destination))
        {
            hasRequestedPath = true;
            lastRequestedDestination = command.Destination;
        }
    }

    public void Stop()
    {
        if (agent == null)
            return;

        if (agent.isOnNavMesh)
        {
            if (!agent.isStopped || agent.hasPath || agent.pathPending)
            {
                agent.isStopped = true;
                agent.ResetPath();
            }
        }

        hasRequestedPath = false;
    }

    private void OnDisable()
    {
        Stop();
    }
}
```

**Điều cần nhớ:**

- `SetDestination` chỉ yêu cầu đường đi; kiểm tra `pathPending` và `pathStatus` trong debug, không xem giá trị true của nó là bảo đảm NPC sẽ tới được đích.
- Actuator **không quan tâm đích đó là Player hay vị trí điều tra**. Nó chỉ biết lệnh `Move` và `Destination`.
- `repathInterval` và `destinationChange` giảm số lần yêu cầu tính đường khi target di chuyển rất ít.
- `Stop()` vừa dừng vừa reset path để khi quay về Idle/Hold/Search, Guard không tiếp tục đuổi tọa độ cũ.
- Đây là mẫu cho **một chủ sở hữu NavMeshAgent**. Nếu cutscene/knockback cũng muốn điều khiển Agent, cần hệ thống chuyển quyền sở hữu, không để hai script giành quyền đặt `isStopped` hoặc `SetDestination`.

### 7.5. Code 4 — `GuardBrain.cs`: điều phối theo nhịp

Lưu trong `Assets/Scripts/GuardBrain.cs`:

```csharp
using UnityEngine;

[RequireComponent(
    typeof(GuardSensor), typeof(GuardActuator))]
public sealed class GuardBrain : MonoBehaviour
{
    [SerializeField, Min(0.02f)] private float thinkInterval = 0.12f;
    [SerializeField, Min(0f)] private float holdDistance = 1.8f;
    [SerializeField, Min(0f)] private float searchArrivalDistance = 0.6f;
    [SerializeField] private bool logStateChanges = true;

    private GuardSensor sensor;
    private GuardActuator actuator;
    private float elapsed;
    private GuardMode lastMode;
    private bool hasMode;

    private void Awake()
    {
        sensor = GetComponent<GuardSensor>();
        actuator = GetComponent<GuardActuator>();
    }

    private void OnEnable()
    {
        elapsed = thinkInterval; // Quan sát ngay ở frame đầu tiên.
        hasMode = false;
    }

    private void Update()
    {
        elapsed += Time.deltaTime;
        if (elapsed < thinkInterval)
            return;

        elapsed = 0f;

        GuardObservation observation = sensor.Observe();
        GuardCommand command = GuardPolicy.Decide(
            observation,
            transform.position,
            holdDistance,
            searchArrivalDistance);

        actuator.Execute(command);

        if (logStateChanges &&
            (!hasMode || command.Mode != lastMode))
        {
            Debug.Log(
                "Guard state: " + command.Mode, this);
        }

        lastMode = command.Mode;
        hasMode = true;
    }

    private void OnDisable()
    {
        if (actuator != null)
            actuator.Stop();
    }
}
```

`GuardBrain` là nơi duy nhất quyết định **thứ tự các lớp** và thời điểm chạy. Các script khác không cần tham chiếu lẫn nhau. `Update` chỉ thực hiện pipeline theo một nhịp khoảng 0,12 giây game, còn Agent tự cập nhật chuyển động theo hệ điều hướng.

Đây chưa phải hệ điều phối cho hàng nghìn NPC. Khi mở rộng, có thể **phân tán thời điểm tick** giữa các NPC, tạo AI Scheduler chung, chỉ cập nhật NPC gần Player hoặc giảm tần suất cho NPC đang Idle. Không nên chuyển toàn bộ Physics và NavMesh API vào thread/job tùy tiện: nhiều API Unity yêu cầu chạy trên main thread.

### 7.6. Gắn Component và thử trong Editor

Trên `GuardRoot`:

1. Gắn `NavMeshAgent`, `GuardSensor`, `GuardActuator` và `GuardBrain`.
2. Trong GuardSensor, kéo `PlayerRoot` vào **Target**, `AimPoint` vào **Target Aim Point**, `Eyes` vào **Eyes**.
3. Đặt **View Radius = 9**, **View Angle = 130**, **Memory Seconds = 5**; **Vision Blockers** chỉ chọn Layer `VisionBlocker`.
4. Trong GuardBrain, giữ **Think Interval = 0.12**, **Hold Distance = 1.8**, **Search Arrival Distance = 0.6**.
5. Trong GuardActuator, dùng **Repath Interval = 0.25**, **Destination Change = 0.5**.
6. Trong NavMeshAgent, đặt Speed khoảng **3.5**, Stopping Distance khoảng **1.2**; đảm bảo Radius/Height phù hợp lối đi. Các giá trị chỉ là điểm bắt đầu để demo, không phải chuẩn cho mọi game.
7. Đặt PlayerRoot trong hướng nhìn Guard, nhấn **Play** và quan sát Console ghi **Chase** khi Player đủ xa.
8. Khi Guard tới gần, trạng thái chuyển thành **Hold**. Che mục tiêu bằng Wall hoặc chuyển Player sau vật cản: Guard điều tra **vị trí lần cuối thấy**, không dùng vị trí mới xuyên tường.
9. Sau khi ký ức hết hạn (5 giây game), Guard về **Idle** nếu chưa nhìn thấy mục tiêu lần nữa.

Để mục tiêu tự di chuyển, có thể **tùy chọn** tạo `DemoTargetMotion.cs` trên PlayerRoot:

```csharp
using UnityEngine;

public sealed class DemoTargetMotion : MonoBehaviour
{
    [SerializeField, Min(0f)] private float amplitude = 4f;
    [SerializeField, Min(0f)] private float angularSpeed = 0.7f;

    private Vector3 startingPosition;
    private float phase;

    private void Awake()
    {
        startingPosition = transform.position;
    }

    private void Update()
    {
        phase += Time.deltaTime * angularSpeed;
        transform.position = startingPosition +
            Vector3.right * Mathf.Sin(phase) * amplitude;
    }
}
```

`angularSpeed` ở đây đo bằng **radian/giây game**. Script di chuyển target theo X cho mục đích kiểm thử cảm biến; **không** phải controller Player có va chạm vật lý. Nếu muốn target bị Wall chặn như một nhân vật thật, thay demo bằng CharacterController/Rigidbody và input phù hợp. Khi chạy Play, thay đổi trong Inspector thường không được lưu tự động trở lại Edit Mode.

## 8. Kịch bản kiểm thử ba lớp độc lập

Khi có lỗi, hãy tìm **lớp đầu tiên tạo ra kết quả sai**, không sửa mọi thứ cùng lúc.

| Thử nghiệm | Kết quả kỳ vọng | Cần xem lớp nào? |
| --- | --- | --- |
| Player đứng ngoài View Radius. | Snapshot `Visible=false`; không có ký ức thì Idle. | Perception. |
| Player ở sau lưng Guard. | Không nhìn thấy nếu nằm ngoài FOV, dù khoảng cách gần. | Perception / forward. |
| Player ở trước mặt, không có tường. | `Visible=true`; Chase hoặc Hold tùy khoảng cách. | Perception → Decision. |
| Đặt Wall vào Layer VisionBlocker giữa Eyes và AimPoint. | Mất `Visible`; giữ `LastSeenPosition` nếu đã thấy trước đó. | Physics Raycast / LayerMask. |
| Đổi Player ra sau tường sau khi NPC từng thấy. | Investigate tới vị trí cuối từng thấy, không “đuổi xuyên thông tin”. | Snapshot → Policy. |
| Guard tới gần last seen mà chưa thấy lại. | Search; dừng di chuyển trong thời gian ký ức còn hạn. | Decision → Actuator. |
| Chờ hết Memory Seconds. | Idle, xóa path cũ. | Sensor memory → Policy → Stop. |
| Cho Guard đứng ngoài NavMesh. | Cảnh báo; không điều hướng được. | Actuator / NavMesh bake. |
| Tường chặn LOS nhưng không được đưa vào dữ liệu NavMesh. | Có thể có quyết định đúng nhưng Agent chọn đường xuyên tường. | Navigation data, không phải Sensor. |
| Đích nằm ngoài vùng NavMesh liên thông. | Có thể có `PathPartial`/`PathInvalid`, NPC không tới đúng đích. | Actuator và chính sách xử lý unreachable. |

### 8.1. Kiểm thử Policy mà không chạy Physics

Vì `GuardPolicy.Decide` là hàm thuần, bạn có thể tạo `GuardObservation` giả trong một bài test mã:

```csharp
var seenFar = new GuardObservation(
    true, new Vector3(5f, 0f, 0f), 5f,
    true, new Vector3(5f, 0f, 0f));

GuardCommand order = GuardPolicy.Decide(
    seenFar, Vector3.zero, 1.8f, 0.6f);

Debug.Assert(order.Mode == GuardMode.Chase);
Debug.Assert(order.Move);
```

Đây là đoạn kiểm tra **minh họa**, không phải lời gọi cần đặt trong Update. Với dự án sử dụng Unity Test Framework, chuyển thành các **Edit Mode tests** cho đầy đủ bảng điều kiện (gần/xa, thấy/không thấy, có/không có memory). Lỗi Policy như “quên trạng thái Search” có thể được tìm mà không cần Scene 3D.

### 8.2. Chọn nguồn quan sát để tránh “AI biết tuốt”

Nếu code trong Policy viết:

```csharp
// Sai kiến trúc: Decision bypass Perception.
if (!observation.Visible)
{
    agent.SetDestination(player.position);
}
```

thì ta vừa **bỏ qua ranh giới dữ liệu** vừa tạo ưu thế không công bằng. Trong ví dụ đúng, khi `Visible=false`, Policy chỉ có quyền dùng `LastSeenPosition` nếu `HasMemory=true`. Nếu cần tính năng **nghe tiếng**, Sensor phải tạo thêm một quan sát âm thanh với độ tin cậy/thời hạn riêng.

## 9. Xử lý NavMesh và hành vi nâng cao

### 9.1. Khi SetDestination không tạo đường hoàn chỉnh

`agent.SetDestination` là lời yêu cầu, không đảm bảo thành công. Pathfinding có thể cần vài lượt cập nhật và kết quả là:

- **`PathComplete`:** đường hoàn chỉnh tới đích trong hệ NavMesh hiện tại.
- **`PathPartial`:** chỉ tìm được đường tới một điểm gần nhất có thể tiếp cận.
- **`PathInvalid`:** không có path hợp lệ.

Ở game thật, Actuator nên đưa **trạng thái thực thi** về Brain qua một kết quả riêng, ví dụ `MovementReport{Arrived, Blocked, PathStatus}`. Policy có thể chuyển sang **Search**, **Wait**, đổi điểm điều tra hoặc yêu cầu hệ thống cấp mục tiêu mới. **Không để Actuator tự lén chọn target khác** chỉ vì path fail.

### 9.2. Agent chưa nằm trên NavMesh

Ngay cả khi `NavMeshSurface` đã bake, một NPC có thể được spawn **cao hơn/một bên vùng đi được**, hoặc Agent Type khác loại NavMesh đã xây. Nếu `agent.isOnNavMesh=false`:

1. Kiểm tra vị trí spawn/`Base Offset` và giới hạn NavMesh.
2. Kiểm tra Agent Type và vùng bake.
3. Khi cần, tìm điểm hợp lệ bằng `NavMesh.SamplePosition` với **bán kính nhỏ có kiểm soát**, chỉ sau đó mới đặt/warp Agent theo quy trình spawn.
4. Không tự động `Warp` tới điểm gần nhất với bán kính quá lớn; có thể đưa NPC sang tầng khác hoặc phía sau tường ngoài chủ đích.

### 9.3. Đừng đồng thời điều khiển NavMeshAgent và Rigidbody động

Nếu Agent điều khiển vị trí Transform mà một Rigidbody động cũng có trách nhiệm quyết định chuyển động, hai hệ thống có thể “giành quyền” và gây rung hoặc va chạm khó đoán. Một số cách thiết kế:

- NavMeshAgent điều khiển đường đi và Animator hiển thị tốc độ.
- Khi bị knockback, **chuyển quyền điều khiển** sang hệ vật lý, tạm ngừng hoặc điều chỉnh Agent đúng cách, sau đó khôi phục tại vị trí NavMesh hợp lệ.
- Nếu animation root motion điều khiển vị trí, dùng một quy trình phối hợp `agent.nextPosition`/root motion theo thiết kế, không tự ý bật mọi hệ cùng ghi Transform.

**NavMeshAgent không thay thế cảm biến** và cũng không thay thế một AI Policy. Nó chủ yếu giải quyết một phần của lớp **Action**.

### 9.4. Mở rộng AI mà không phá ranh giới

| Yêu cầu mới | Nên mở rộng ở đâu? |
| --- | --- |
| NPC nghe tiếng súng khi không nhìn thấy. | Perception: thêm SoundObservation/độ tin cậy; Policy quyết định InvestigateAudio. |
| NPC ưu tiên mục tiêu nguy hiểm nhất. | Decision: scoring, utility AI hoặc behavior tree đọc danh sách observation. |
| NPC có animation chạy và dừng. | Action/presentation: cập nhật Animator từ mode/`agent.velocity`. |
| NPC bắn khi đủ gần và không bị che. | Decision chọn AttackIntent; Combat Action xác minh cooldown, hướng, range và damage. |
| NPC tránh vùng lửa nóng. | Perception cung cấp nguy cơ; Decision đổi đích; navigation dùng area cost hoặc vùng cấm phù hợp. |
| NPC cần tuần tra khi không thấy Player. | Decision tạo Patrol command; Actuator tiếp tục chỉ nhận MoveTo. |
| Game có 300 NPC. | Scheduler phân tán tick, giảm số Raycast, nhóm cấp độ chi tiết AI và đo CPU. |

### 9.5. Hiệu năng và bất đồng bộ

Trong một frame, 200 NPC cùng thực hiện Raycast, tính FOV và gọi SetDestination có thể tạo đỉnh tải CPU. Một số biện pháp:

1. **Tính khoảng cách trước**: loại phần lớn mục tiêu ngoài tầm mà không cần Physics query.
2. **Cập nhật có chu kỳ**: sensor/decision có thể chạy mỗi 0,1–0,3 giây, tùy mức phản ứng gameplay.
3. **Phân pha thời điểm tick** để không phải tất cả NPC xử lý cùng một frame.
4. **Chỉ tính lại đường khi cần**; dùng khoảng thay đổi đích và throttle.
5. **Cache tham chiếu** Component, LayerMask, Hash hoặc dữ liệu không đổi; tránh `FindObjectOfType`/tìm đối tượng toàn Scene trong vòng AI.
6. **Dùng Profiler** quan sát CPU, AI Navigation/Physics và GC trên thiết bị đích thay vì tối ưu theo cảm giác.

Việc `SetDestination` có thể dẫn tới công việc tính đường ở bên trong hệ Unity **không đồng nghĩa** bạn được gọi trực tiếp API Transform, Physics hoặc NavMesh từ thread tùy ý. Nếu sử dụng Job System/DOTS trong một kiến trúc khác, phải tuân thủ hợp đồng truy cập dữ liệu và API của hệ đó.

## 10. Những lỗi phổ biến và thứ tự debug

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Guard không bao giờ thấy Player. | Sai Target/Eyes/AimPoint, View Radius/FOV nhỏ, Wall mask chứa Player. | Kiểm tra Inspector, khoảng cách, forward và Physics ray. |
| Guard nhìn xuyên tường. | `visionBlockers` rỗng hoặc Wall không đúng Layer/Collider. | Gán đúng LayerMask, kiểm tra BoxCollider 3D và đường từ Eyes tới AimPoint. |
| Guard thấy rồi đuổi theo cả khi target trốn. | Policy đọc trực tiếp target.position; không dùng snapshot/memory. | Chặn truy cập vị trí target hiện tại khi `Visible=false`. |
| Guard chỉ đứng một chỗ dù báo Chase. | Không có NavMesh, Agent ngoài NavMesh, target không ở vùng đi được hoặc path invalid. | `isOnNavMesh`, `pathPending`, `pathStatus` và Bake. |
| Guard đi xuyên tường dù Sensor mất LOS. | Wall cản Raycast nhưng không cản NavMesh/path. | Kiểm tra navigation bake/obstacle carve và visualization. |
| Guard liên tục Chase ↔ Investigate. | Mục tiêu sát ranh FOV/range hoặc tường che ngắt quãng. | Thêm memory/hysteresis, kiểm tra điểm mắt/ray và tick. |
| Guard tiếp tục chạy sau khi chuyển Idle. | Actuator không stop/reset path. | Kiểm tra `agent.isStopped`, `ResetPath` khi command.Move=false. |
| Guard giật/đổi hướng liên tục. | Gọi `SetDestination` quá dày, agent/animator/physics cùng ghi vị trí. | Repath throttle; xác định một hệ sở hữu di chuyển. |
| Guard kẹt gần vị trí last seen. | PathPartial, điểm nhớ không đi tới được, ngưỡng Search quá nhỏ. | Xem pathStatus và vùng NavMesh, thiết kế xử lý unreachable. |
| Guard không trở về Idle. | Memory timer dùng đồng hồ không như dự kiến hoặc liên tục quan sát lại. | Log last seen time, Time.timeScale và snapshot theo tick. |
| Animator báo Run khi Guard đứng yên. | Animation đọc trạng thái Chase thay vì vận tốc thực. | Dùng Agent velocity và trạng thái path phù hợp, thêm damping. |
| CPU tăng khi số NPC lớn. | Cùng frame Raycast/SetDestination hàng loạt hoặc log mỗi tick. | Profiling, tick stagger, tránh per-frame log. |

**Thứ tự debug:** **World/Layer/Collider → Observation → Command → NavMesh path → Transform/Animator**. Khi Sensor đã báo Visible=false đúng, không cần sửa FOV để giải quyết một `PathPartial`; đó là lỗi lớp thực thi/đường đi.

## 11. Bài tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Phân lớp trách nhiệm

Một NPC nghe tiếng súng ở tọa độ A, chạy tới A, nhưng khi nhìn thấy người chơi tại B thì đổi sang đuổi theo B. Hãy đặt từng công việc sau vào Perception, Decision hoặc Action: “nhận tín hiệu tiếng súng”, “ưu tiên mục tiêu đang nhìn thấy”, “gọi SetDestination”, “ghi nhớ A trong 3 giây”.

### Bài 2 — Raycast và NavMesh

Một bức tường có BoxCollider và Layer `VisionBlocker`. Guard không nhìn xuyên tường nhưng vẫn đi xuyên qua tường trên đường tới Player. Tại sao có thể xảy ra? Hệ nào cần sửa?

### Bài 3 — Mất dấu

Guard nhìn thấy Player ở `(8,0,4)`, sau đó Player chạy ra sau tường tới `(10,0,8)`. Snapshot mới có `Visible=false`, `HasMemory=true`, `LastSeenPosition=(8,0,4)`. Command hợp lý là gì? Có được dùng vị trí `(10,0,8)` không?

### Bài 4 — Quyết định thuần

Với `holdDistance=1.8` và `searchArrivalDistance=0.6`, hãy dự đoán mode:

1. Visible=true, VisibleDistance=1.2.
2. Visible=true, VisibleDistance=5.0.
3. Visible=false, HasMemory=true, khoảng cách tới LastSeen=0.2.
4. Visible=false, HasMemory=false.

### Bài 5 — NavMesh path

`agent.SetDestination` trả true nhưng Guard không tới được target. Có thể kết luận đường đi chắc chắn hoàn chỉnh không? Nên quan sát các thuộc tính nào và cần quyết định dự phòng ra sao?

### Bài 6 — Tần suất cập nhật

Game có 100 NPC. Mỗi NPC Raycast 60 lần/giây và gọi SetDestination trong mọi lần Update. Nếu giảm Sense/Decision xuống 10 lần/giây/NPC, số lượt Sense tối đa trong một giây lý tưởng giảm từ bao nhiêu xuống bao nhiêu? Tại sao vẫn cần giãn nhịp giữa các NPC?

### Bài 7 — Trạng thái Search

Guard đã đến vị trí mục tiêu được thấy cuối cùng, không còn nhìn thấy người chơi, nhưng ký ức chưa hết hạn. Vì sao chuyển thẳng về Chase là sai? Vì sao không nên để Agent liên tục SetDestination cùng một điểm?

### Bài 8 — Test không cần Scene

Hãy nêu hai test dữ liệu giả cho `GuardPolicy.Decide` mà không cần chạy Physics/NavMesh. Điều đó chứng minh lợi ích nào của việc phân lớp?

### Tự đối chiếu

1. **Bài 1:** Nghe tiếng súng và lưu A là **Perception**; ưu tiên Player nhìn thấy là **Decision**; SetDestination là **Action**.
2. **Bài 2:** Physics Raycast dùng collider/layer còn NavMesh dựa trên dữ liệu bake/obstacle; phải cấu hình/bake lại hệ **navigation**, không chỉ sửa Sensor.
3. **Bài 3:** **Investigate** tới `(8,0,4)` nếu chưa đến; **Search** nếu đã đến. Không dùng vị trí ẩn `(10,0,8)` khi cảm biến không quan sát được.
4. **Bài 4:** Lần lượt **Hold**, **Chase**, **Search**, **Idle**.
5. **Bài 5:** Không. Kiểm tra `isOnNavMesh`, `pathPending`, `pathStatus`, `remainingDistance` sau khi có đường; nếu Partial/Invalid thì Policy chọn đích thay thế, chờ hoặc kết thúc điều tra.
6. **Bài 6:** Từ **6.000** lượt Sense/giây xuống **1.000** lượt/giây lý tưởng; nếu cùng tick, vẫn có thể dồn 100 lượt Sense vào một frame gây CPU spike.
7. **Bài 7:** Không còn quan sát trực tiếp nên không có thông tin để Chase; Search biểu thị đang kiểm tra vị trí nhớ. Dừng/reset path thay vì gửi cùng một đích liên tục.
8. **Bài 8:** Ví dụ snapshot Visible=true, Distance=5 phải ra Chase; Visible=false, HasMemory=false phải ra Idle. Có thể kiểm tra Policy **không cần dựng Scene**, vì Decision không phụ thuộc Physics/NavMesh.

## 12. Checklist và ghi nhớ

- [ ] Perception chỉ trả **thông tin thực sự được phép biết** (Visible/LastSeen/Âm thanh…), không tự điều khiển Agent.
- [ ] Decision đọc observation và trạng thái cần thiết, trả **command rõ ràng**, không Raycast/SetDestination.
- [ ] Action thực thi command, báo lỗi đường đi nếu cần, không tự chọn luật chiến thuật.
- [ ] Đã kiểm tra cả **khoảng cách, FOV và LOS**; `visionBlockers` chỉ chứa vật cản hợp lệ.
- [ ] `HasMemory` có thời hạn và dùng đúng đồng hồ game/unscaled theo thiết kế.
- [ ] Có phân biệt **mất dấu** với **mất đường đi**; Sensor và NavMesh được debug riêng.
- [ ] NavMesh đã bake, Agent Type/spawn phù hợp; kiểm tra `isOnNavMesh` và `pathStatus` khi cần.
- [ ] Không gọi `SetDestination` vô điều kiện mỗi frame; có throttling theo thời gian và thay đổi vị trí đích.
- [ ] Khi chuyển sang Idle/Hold/Search, actuator dừng và xóa path cũ đúng lúc.
- [ ] Chỉ một hệ thống sở hữu chuyển động NavMesh/Transform/Rigidbody tại một thời điểm.
- [ ] Animator/Audio đọc trạng thái hoặc sự kiện gameplay phù hợp, không tự quyết định lại AI.
- [ ] Đã thử các tình huống nhìn thấy, bị che, mất dấu, tìm kiếm, hết hạn nhớ và đường đi không hợp lệ.
- [ ] Với nhiều NPC, đã giãn tick, kiểm tra Physics query/pathfinding và đo bằng Profiler trên thiết bị đích.

**Ghi nhớ:** **Perception trả lời “Tôi biết gì?”**, **Decision trả lời “Tôi nên làm gì?”**, còn **Action trả lời “Tôi thực hiện thế nào?”**. Ranh giới đó giúp một NPC canh gác dễ mở rộng từ đuổi theo thành tuần tra, nghe tiếng, điều tra, tấn công hoặc hợp tác đội nhóm mà không biến mỗi thay đổi thành một bản sửa lớn trong `Update`. Trong Unity, việc tách các lớp còn cho phép kiểm thử quyết định bằng dữ liệu giả, debug riêng Physics/NavMesh và tối ưu hệ AI theo tải thực tế của thiết bị đích.
