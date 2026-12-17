# Tạo nhân vật hướng dẫn biết dẫn đường, chờ người chơi và phản ứng khi lối đi thay đổi

Trong một trò chơi phiêu lưu, nhân vật hướng dẫn (guide NPC) cần đưa người chơi tới mục tiêu nhưng không được bỏ người chơi lại phía sau. Khi cửa đóng, cầu nâng hạ hoặc vật cản xuất hiện, NPC phải tìm đường còn đi được; nếu không có đường, NPC cần dừng an toàn và thử lại khi môi trường thay đổi. Bài học này xây dựng hành vi đó trong **Unreal Engine 5** bằng **Character, AIController, Navigation Mesh và Blueprint**, đồng thời chỉ ra cách chuyển phần điều phối sang **C++** hoặc Behavior Tree khi dự án lớn hơn.

## 1. Mục tiêu và kịch bản thực hành

Sau bài học, bạn có thể:

- Thiết lập NavMesh để AI tự tìm đường tới các điểm hướng dẫn.
- Thiết kế các trạng thái **di chuyển → chờ người chơi → tiếp tục**, không gọi lệnh di chuyển liên tục mỗi khung hình.
- Cho NPC thích ứng với vật cản động, phân biệt **đường vòng còn tồn tại** với **đích tạm thời không thể tới**.
- Kiểm thử việc tìm lại đường, tránh đứng kẹt và quan sát chi phí cập nhật điều hướng.

**Kịch bản:** Một NPC dẫn người chơi từ sảnh qua hành lang tới phòng điều khiển. Tuyến đường gồm ba điểm **A (cửa sảnh), B (ngã rẽ), C (bảng điều khiển)**. Giữa A và B có cửa an ninh: khi đóng, NPC phải đi vòng qua một hành lang khác nếu NavMesh cho phép; nếu cả hai lối đều bị chặn, NPC đợi thay vì đi xuyên cửa. Nếu người chơi tụt quá xa, NPC đứng chờ và chỉ tiếp tục khi người chơi đến gần.

Các giá trị khởi đầu dưới đây là **tham số ví dụ**, cần điều chỉnh theo kích thước màn chơi và tốc độ di chuyển. Trong cấu hình mặc định của Unreal, **1 Unreal Unit (uu) ≈ 1 cm**.

| Tham số | Giá trị mẫu | Mục đích |
| --- | ---: | --- |
| Khoảng cách bắt đầu chờ, **WaitDistance** | 800 uu | Người chơi cách NPC quá xa thì NPC dừng. |
| Khoảng cách tiếp tục, **ResumeDistance** | 500 uu | Người chơi tới đủ gần thì NPC đi tiếp. |
| Bán kính chấp nhận điểm đến, **AcceptanceRadius** | 120 uu | Không cần đứng đúng tâm điểm đích. |
| Chu kỳ kiểm tra người chơi | 0,25 giây | Giữ hành vi phản hồi tốt mà không kiểm tra đường đi mỗi Tick. |
| Chu kỳ thử lại khi đường bị chặn | 1–2 giây | Tránh liên tục yêu cầu tìm đường thất bại. |

**Vì sao dùng hai ngưỡng?** Nếu cùng một ngưỡng 600 uu cho cả dừng và chạy, người chơi dao động quanh 600 uu có thể khiến NPC giật cục. Cặp 800/500 uu tạo khoảng đệm (*hysteresis*).

## 2. Chuẩn bị màn chơi và hệ thống điều hướng

### Bước 1 — Tạo các Actor

1. Tạo **BP_GuideNPC** từ lớp **Character**. Giữ **Capsule Component** làm va chạm và **Character Movement Component** làm bộ điều khiển di chuyển; đặt mesh, animation, tốc độ đi phù hợp.
2. Tạo **BP_GuideAIController** từ **AIController**. Trong BP_GuideNPC, đặt **AI Controller Class** trỏ đến controller này và **Auto Possess AI = Placed in World or Spawned**.
3. Đặt ba **Target Point** trong Level, lần lượt là A, B, C. Trong BP_GuideNPC khai báo mảng **RoutePoints** kiểu **Actor Object Reference**, bật **Instance Editable** để gán đúng thứ tự A → B → C từ Details.
4. Đặt **BP_DoorBlocker** giữa A và B; bố trí thêm hành lang vòng đủ rộng cho capsule của NPC. Nếu dùng một cửa đang mở nhưng vẫn có collision chặn Pawn, NPC vẫn có thể không đi qua được.

### Bước 2 — Tạo vùng NavMesh đi được

1. Đặt **Nav Mesh Bounds Volume** bao phủ toàn bộ sàn, cả hành lang đi vòng và các điểm đích. Nhấn **P** trong viewport để xem vùng NavMesh đi được (thường hiển thị màu xanh lá).
2. Xác nhận Character có kích thước capsule phù hợp với cấu hình **Supported Agents/Agent Radius/Agent Height** của navigation. Hành lang quá hẹp so với agent radius sẽ không có lối đi hợp lệ.
3. Với bản đồ có cửa hoặc chướng ngại thay đổi lúc chạy, chọn **Runtime Generation = Dynamic** trong cấu hình **Navigation Mesh (RecastNavMesh)** phù hợp với dự án. Chỉ đặt cửa có collision mà vẫn để NavMesh ở chế độ tĩnh sẽ không bảo đảm dữ liệu đường đi thay đổi khi cửa đóng/mở.
4. Kiểm tra thành phần gây cản đường có ảnh hưởng tới hệ thống navigation (**Can Ever Affect Navigation** hoặc thành phần **Nav Modifier** phù hợp). Nếu muốn một vùng **không được phép đi qua**, dùng **NavArea_Null**; **NavArea_Obstacle** thường biểu diễn vùng chi phí cao và không nhất thiết là cấm đi.

**Phân biệt hai lớp kiểm tra:** Collision quyết định nhân vật có va vào cửa hay không; NavMesh quyết định bộ tìm đường có coi lối đó là đi được hay không. Hai hệ này phải phản ánh cùng trạng thái cửa. Với cửa mở/đóng, cần cập nhật collision và ảnh hưởng navigation thực tế của Actor/thành phần; sau đó quan sát NavMesh thay đổi trong Play In Editor (PIE). Việc cập nhật ô NavMesh có thể không hoàn thành ngay trong đúng khung hình cửa đổi trạng thái.

Nếu NPC phải đi qua mép vực bằng cú nhảy, leo thang hoặc dùng cửa dịch chuyển có animation riêng, cân nhắc **Nav Link Proxy / Smart Link** cho chuyển động đặc biệt. Đây là trường hợp khác với một lối đi bộ thông thường bị vật cản che đi.

## 3. Tổ chức trách nhiệm và trạng thái

Đặt logic điều phối trong BP_GuideNPC (hoặc một component chuyên trách) và dùng AIController để thực thi yêu cầu **AI MoveTo**. Cách này đủ đơn giản để học và dễ chuyển thành hệ thống lớn hơn:

| Thành phần | Trách nhiệm |
| --- | --- |
| **BP_GuideNPC** | Giữ danh sách waypoint, chỉ số đang đến, trạng thái, khoảng cách với người chơi, phát lời thoại/hướng dẫn. |
| **BP_GuideAIController** | Possess NPC, quản lý lệnh MoveTo và hệ thống Path Following. |
| **NavMesh / RecastNavMesh** | Cung cấp đường đi hợp lệ theo hình học và vật cản hiện tại. |
| **BP_DoorBlocker** | Đổi trạng thái cửa, collision/navigation; thông báo cho hệ thống dẫn đường khi lối đi thay đổi. |
| **Player Character** | Đối tượng để tính khoảng cách và quyết định có chờ hay không. |

Tạo enum **EGuideState** với sáu giá trị:

| Trạng thái | Ý nghĩa | Chuyển trạng thái chính |
| --- | --- | --- |
| **Idle** | Chưa bắt đầu hoặc thiếu dữ liệu. | Có player, controller và điểm đến hợp lệ → Moving. |
| **Moving** | Đang nhận lệnh đi tới RoutePoints[CurrentIndex]. | Người chơi quá xa → Waiting; đến đích → điểm kế tiếp; MoveTo lỗi → Replanning. |
| **Waiting** | Đã dừng vì người chơi tụt lại. | Khoảng cách ≤ ResumeDistance → Moving. |
| **Replanning** | Đang kiểm tra lại đường tới **điểm hiện tại**. | Có đường đầy đủ → Moving; chưa có đường → Blocked. |
| **Blocked** | Chưa có đường hợp lệ; NPC giữ vị trí, báo cho người chơi. | Cửa thay đổi hoặc đến kỳ thử lại → Replanning. |
| **Finished** | Đã tới điểm cuối. | Phát tín hiệu hoàn thành, không yêu cầu MoveTo mới. |

Các biến chính trong Blueprint:

| Biến | Kiểu gợi ý | Khởi tạo |
| --- | --- | --- |
| **RoutePoints** | Array of Actor References | Gán A, B, C trong Level. |
| **CurrentIndex** | Integer | 0. |
| **PlayerRef** | Character Reference | Lấy và kiểm tra tại BeginPlay. |
| **GuideState** | EGuideState | Idle. |
| **WaitDistance**, **ResumeDistance** | Float | 800 và 500. |
| **AcceptanceRadius** | Float | 120. |
| **RetryDelay** | Float | 1,5 giây. |
| **bMoveRequestActive** | Boolean | false; ngăn phát nhiều MoveTo cho cùng chặng. |

**Quy tắc quan trọng:** **CurrentIndex chỉ tăng sau khi chặng hiện tại thực sự hoàn thành**. Khi đường bị chặn, giữ nguyên điểm đến. Không tăng chỉ số nhằm “né lỗi”, vì việc đó có thể bỏ qua nhiệm vụ hoặc đẩy NPC sang một điểm không tới được.

## 4. Triển khai bằng Blueprint

### 4.1 Khởi tạo và bắt đầu dẫn đường

Trong **Event BeginPlay** của BP_GuideNPC:

1. Lấy **Get Player Character (0)** làm PlayerRef cho bài thực hành một người chơi; kiểm tra **Is Valid**. Dự án nhiều người chơi phải chọn đúng player cần dẫn và xử lý quyền điều khiển từ server.
2. Kiểm tra RoutePoints không rỗng, phần tử đầu hợp lệ và **Get Controller** có AIController. Nếu không, giữ Idle và in thông báo debug mô tả lỗi.
3. Tạo **Set Timer by Event** lặp mỗi 0,25 giây, gọi **UpdateGuide** để đo khoảng cách. Với NPC chưa bắt đầu, chỉ vào Moving/StartMove khi player và tuyến đường đã sẵn sàng.

Tạo một custom event **StartMoveToCurrentPoint**:

~~~text
StartMoveToCurrentPoint
  Nếu CurrentIndex >= Length(RoutePoints): State = Finished; phát OnGuideFinished; return
  Nếu RoutePoints[CurrentIndex] không hợp lệ: State = Blocked; báo lỗi cấu hình; return
  Nếu bMoveRequestActive: return
  State = Moving
  bMoveRequestActive = true
  AI MoveTo:
    Pawn             = Self
    Target Actor     = RoutePoints[CurrentIndex]
    Acceptance Radius= AcceptanceRadius
    Stop on Overlap  = true (hoặc điều chỉnh theo capsule)
  On Success:
    Nếu State khác Moving: bỏ qua callback cũ
    bMoveRequestActive = false
    CurrentIndex = CurrentIndex + 1
    Nếu hết tuyến: State = Finished; OnGuideFinished
    Nếu còn điểm: kiểm tra khoảng cách người chơi, rồi StartMoveToCurrentPoint
  On Fail:
    Nếu State khác Moving: bỏ qua callback do chủ động dừng
    bMoveRequestActive = false
    State = Replanning
    ScheduleReplan
~~~

**AI MoveTo** là tác vụ bất đồng bộ: đầu ra **On Success** và **On Fail** nhận kết quả sau khi yêu cầu di chuyển hoàn thành hoặc thất bại. Không nối nhánh thực thi ngay sau khi khởi động MoveTo vào bước tăng waypoint. Nếu NPC đã ở trong AcceptanceRadius của điểm đích, chặng đó có thể hoàn tất gần như tức thời; hàm xử lý phải chịu được tình huống này.

Với kiểu **Target Actor**, AI theo đuổi vị trí của Actor đích. Nếu các điểm hướng dẫn cố định, dùng **Destination = GetActorLocation** cũng phù hợp; nhưng nên chọn thống nhất một cách để dễ debug.

### 4.2 Đợi người chơi và tiếp tục

Custom event **UpdateGuide**, chạy từ timer:

~~~text
Nếu PlayerRef không hợp lệ hoặc State là Idle/Finished: return
Distance = Vector Distance(GetActorLocation(Self), GetActorLocation(PlayerRef))

Nếu State == Moving và Distance > WaitDistance:
    State = Waiting                // đổi trạng thái TRƯỚC khi dừng
    bMoveRequestActive = false
    Get Controller -> Stop Movement
    Phát OnGuideWait: "Tôi đợi bạn ở đây."

Nếu State == Waiting và Distance <= ResumeDistance:
    Phát OnGuideResume
    StartMoveToCurrentPoint
~~~

Lệnh **Stop Movement** có thể làm yêu cầu MoveTo hiện tại kết thúc ở dạng hủy/thất bại. Vì vậy phải đổi sang Waiting **trước** khi dừng và trong callback On Fail chỉ xử lý khi vẫn ở Moving. Nếu không, thao tác chờ chủ động sẽ bị hiểu nhầm là đường bị chặn.

Để người chơi dễ hiểu, khi Waiting có thể cho NPC quay về phía người chơi, phát animation vẫy tay hoặc đặt marker lên vị trí NPC. Không nên dùng một lệnh MoveTo lặp mỗi Tick: nó có thể hủy/làm mới yêu cầu cũ liên tục, khiến NPC rung hoặc tiêu tốn CPU.

Khoảng cách Vector là cách đơn giản để bắt đầu. Trong màn chơi nhiều tầng hoặc tường ngăn, hai nhân vật có thể gần nhau theo đường thẳng nhưng cách nhau rất xa theo đường đi. Khi gặp trường hợp đó, bổ sung kiểm tra tầm nhìn (**Line Trace**) hoặc chiều dài đường trên NavMesh ở tần suất thấp; xử lý riêng khi player rời vùng NavMesh.

### 4.3 Di chuyển qua các waypoint

Ở mỗi điểm, có thể gắn metadata nhẹ như lời thoại, hướng nhìn hoặc thời gian đứng chờ. Chỉ gọi **StartMoveToCurrentPoint** khi có điểm mới hoặc sau khi được phép tiếp tục. Ví dụ:

~~~text
Điểm A: "Đi theo tôi, chúng ta sẽ qua cửa an ninh."
Điểm B: "Phòng điều khiển ở ngay phía trước."
Điểm C: "Đã đến nơi." -> Finished
~~~

Nếu cần NPC đứng 2 giây tại B để phát animation, tạo một trạng thái **PerformingAction** hoặc cờ chặn StartMove và dùng timer cho việc kết thúc animation. Tránh dùng **Delay** dài trong chuỗi có thể bị hủy bởi cửa, đổi map hoặc người chơi rời trò chơi.

## 5. Phản ứng khi lối đi thay đổi

Một hệ thống dẫn đường bền vững không chỉ tìm đường ở thời điểm bắt đầu; nó phải xử lý khi **đường đang đi không còn hợp lệ**.

### 5.1 Cửa và NavMesh động

Trong BP_DoorBlocker, tạo event **SetDoorOpen(bOpen)**. Event thay đổi animation/collision phù hợp với trạng thái vật lý của cửa, cập nhật thành phần ảnh hưởng Navigation và phát dispatcher **OnPassageChanged**. BP_GuideNPC có thể bind sự kiện này. Vùng bị khóa hoàn toàn nên trở thành vùng không thể đi qua trong NavMesh; khi mở lại, tuyến đường phải được nối thông.

Khi cửa đóng giữa một chặng:

1. RecastNavMesh cập nhật các tile liên quan nếu Runtime Generation và ảnh hưởng navigation được thiết lập đúng.
2. Path Following có thể phát hiện đường cũ không còn hợp lệ và tự yêu cầu tính lại, tùy loại đường và cấu hình. Không được giả định mọi thay đổi đều tự hồi phục.
3. Nếu còn hành lang vòng và điểm B vẫn tới được, lệnh di chuyển có thể tiếp tục theo đường mới.
4. Nếu không còn đường, MoveTo có thể thất bại; NPC chuyển sang Replanning/Blocked, hiển thị thông báo và thử lại có giới hạn.

Khi nhận **OnPassageChanged**, không nhất thiết gọi MoveTo ngay cùng khung hình. Có thể lên lịch kiểm tra sau một khoảng ngắn để NavMesh kịp cập nhật; nếu cần dừng tức thời vì cửa vừa chắn trước mặt, chuyển sang Replanning và **Stop Movement** một cách có chủ ý.

### 5.2 Kiểm tra đường trước khi thử lại

Trong Blueprint, có thể dùng **Find Path to Location Synchronously** (Navigation System) từ vị trí hiện tại đến RoutePoints[CurrentIndex]. Sau đó kiểm tra đối tượng **Navigation Path** nhận được:

- **Is Valid**: có đường dẫn sử dụng được hay không.
- **Is Partial**: đường chỉ đến gần đích, chưa tới đích thực sự hay không.
- **Path Points**: có thể vẽ đường debug để thấy AI định đi qua đâu.

Chỉ coi là **có đường đầy đủ** khi path hợp lệ **và không partial**. Nhiều tác vụ MoveTo cho phép đường partial theo cấu hình; với NPC dẫn người chơi đến điểm nhiệm vụ, nên tắt **Allow Partial Path** ở nơi có tùy chọn đó (ví dụ task Move To trong Behavior Tree hoặc lời gọi C++), hoặc chủ động kiểm tra đường đầy đủ trước khi phát lệnh.

Sơ đồ xử lý gợi ý:

~~~text
MoveTo thất bại hoặc nhận OnPassageChanged
                |
                v
          Replanning
                |
        kiểm tra NavPath
          /           \
   Đầy đủ             Không có / partial
      |                       |
  StartMove            Blocked + thông báo
                              |
                   đợi timer hoặc cửa đổi trạng thái
                              |
                         Replanning
~~~

Khi **Blocked**, thử lại sau khoảng 1–2 giây hoặc theo sự kiện OnPassageChanged; tăng khoảng cách giữa các lần thử nếu liên tục thất bại. Không chạy Find Path to Location Synchronously mỗi Tick hoặc yêu cầu MoveTo hàng chục lần mỗi giây, đặc biệt khi nhiều NPC cùng hoạt động. Nếu vẫn không có đường sau một số lần thử, giữ trạng thái Blocked, hiện gợi ý cho người chơi mở cửa và chỉ kiểm tra lại định kỳ chậm hơn hoặc khi có sự kiện.

**Đường vòng và tuyến nhiệm vụ khác nhau.** Nếu B vẫn tới được bằng hành lang phụ, NavMesh có thể tìm đường vòng mà không cần thay RoutePoints. Nếu cần chuyển sang **một điểm thay thế khác** (ví dụ phòng điều khiển có hai cửa vào), trò chơi phải cung cấp các mục tiêu thay thế hợp lệ hoặc một đồ thị nhánh nhiệm vụ; Navigation System tự tìm đường trong hình học, nhưng không tự quyết định mục tiêu nào có thể thay nhiệm vụ B.

## 6. Phần C++ tương ứng

Với nhiều NPC hoặc logic điều phối phức tạp, có thể đưa trạng thái và MoveTo vào một lớp kế thừa **AAIController**. Đoạn mã sau minh họa **phần lõi** của controller: giả sử lớp đã khai báo **State**, **CurrentWaypoint**, **AcceptanceRadius**, cùng các hàm **AdvanceWaypoint()** và **ScheduleReplan()**. Đây là ví dụ về luồng xử lý, chưa phải toàn bộ class có thể biên dịch độc lập.

~~~cpp
// GuideAIController.cpp (trích đoạn, UE5)
#include "GuideAIController.h"
#include "Navigation/PathFollowingComponent.h"

void AGuideAIController::StartCurrentLeg()
{
    if (!CurrentWaypoint || !GetPawn())
    {
        State = EGuideState::Blocked;
        return;
    }

    State = EGuideState::Moving;
    const EPathFollowingRequestResult::Type Request = MoveToActor(
        CurrentWaypoint,
        AcceptanceRadius,
        true,    // StopOnOverlap
        true,    // UsePathfinding
        true,    // CanStrafe
        nullptr, // FilterClass
        false    // AllowPartialPath: yêu cầu tới được đích
    );

    if (Request == EPathFollowingRequestResult::AlreadyAtGoal)
    {
        AdvanceWaypoint();
    }
    else if (Request == EPathFollowingRequestResult::Failed)
    {
        State = EGuideState::Replanning;
        ScheduleReplan();
    }
}

void AGuideAIController::PauseForPlayer()
{
    State = EGuideState::Waiting; // đổi trạng thái trước khi StopMovement
    StopMovement();
}

void AGuideAIController::OnMoveCompleted(
    FAIRequestID RequestID, const FPathFollowingResult& Result)
{
    Super::OnMoveCompleted(RequestID, Result);

    if (State != EGuideState::Moving)
    {
        return; // callback của yêu cầu đã bị hủy do chờ/đổi trạng thái
    }

    if (Result.IsSuccess())
    {
        AdvanceWaypoint();
    }
    else
    {
        State = EGuideState::Replanning;
        ScheduleReplan();
    }
}
~~~

Trong file header tương ứng, khai báo override:

~~~cpp
virtual void OnMoveCompleted(
    FAIRequestID RequestID,
    const FPathFollowingResult& Result) override;
~~~

Đối với dự án C++, cần module **AIModule** trong phần dependencies của **.Build.cs**; khi dùng trực tiếp API **UNavigationSystemV1** để truy vấn đường đi, thêm **NavigationSystem**. Một implementation hoàn chỉnh còn phải quản lý vòng đời reference, timer, chỉ số waypoint và bảo vệ việc hoàn thành **một chặng đúng một lần** (đặc biệt với kết quả AlreadyAtGoal hoặc callback cũ). Khi phát nhiều yêu cầu nối tiếp, có thể lưu request ID/đời yêu cầu để bỏ qua kết quả không còn thuộc chặng hiện tại.

Nếu cần đường dẫn động hoặc rẽ nhánh phức tạp, tách phần **chọn điểm đến / thay tuyến** khỏi phần **MoveTo**. Controller chỉ nên nhận một mục tiêu đã được kiểm tra, còn hệ thống nhiệm vụ quyết định liệu có đổi sang mục tiêu thay thế hay không.

## 7. Khi nào chuyển sang Behavior Tree?

Blueprint trạng thái ở trên đủ rõ cho một NPC dẫn đường. Khi có thêm hội thoại, cảnh giác kẻ địch, ưu tiên nhiệm vụ hoặc nhiều cách phản ứng, **Behavior Tree + Blackboard** giúp phân chia hành vi:

| Blackboard Key | Kiểu | Sử dụng |
| --- | --- | --- |
| **CurrentWaypoint** | Object (Actor) | Đích của task **Move To**. |
| **PlayerActor** | Object (Actor) | Nhân vật đang được dẫn. |
| **bPlayerTooFar** | Bool | Ưu tiên nhánh Waiting. |
| **bRouteBlocked** | Bool | Chuyển sang nhánh kiểm tra lại đường. |

Một **BT Service** cập nhật bPlayerTooFar theo hai ngưỡng 800/500 uu (giữ trạng thái cũ ở khoảng giữa). Trong Selector, ưu tiên nhánh **WaitForPlayer** và **ReplanRoute** hơn nhánh **Move To CurrentWaypoint**; decorator với **Observer Aborts** phù hợp giúp ngắt nhánh Move To khi cờ thay đổi. Khi đổi Blackboard CurrentWaypoint, kiểm tra tùy chọn quan sát giá trị của task Move To để yêu cầu di chuyển cập nhật đúng lúc. Việc tăng waypoint chỉ xảy ra sau khi Move To thành công, còn nhánh lỗi phải giữ nguyên mục tiêu và yêu cầu xử lý đường bị chặn.

Không nên triển khai song song hai bộ điều khiển di chuyển độc lập (một AI MoveTo lặp trong Character và một Move To trong Behavior Tree) vì chúng có thể liên tục hủy yêu cầu của nhau. Chọn một nơi làm chủ các lệnh di chuyển.

## 8. Kiểm thử, debug và các lỗi thường gặp

Trong PIE, bật hiển thị NavMesh bằng **P** và quan sát đường đi trước, trong, sau khi đổi cửa. Dùng **Print String** hoặc log có giới hạn tần suất để hiển thị **GuideState**, **CurrentIndex**, khoảng cách với người chơi và lý do MoveTo thất bại. Có thể vẽ Path Points và dùng AI Debugger để xem trạng thái AI/Behavior Tree nếu dự án dùng các hệ đó.

| Ca kiểm thử | Cách thực hiện | Kết quả cần thấy |
| --- | --- | --- |
| Khởi động bình thường | Đứng gần NPC, bắt đầu màn. | Đi A → B → C, tăng CurrentIndex đúng một lần mỗi điểm. |
| Người chơi tụt lại | Đứng cách NPC hơn 800 uu. | NPC vào Waiting, dừng, không phát MoveTo mới liên tục. |
| Người chơi bắt kịp | Tiến lại trong 500 uu. | NPC tiếp tục từ **waypoint chưa hoàn thành**. |
| Có đường vòng | Đóng cửa chính giữa lúc NPC đang đi. | Khi NavMesh cập nhật, NPC tìm đường vòng tới cùng mục tiêu. |
| Mọi lối bị chặn | Đóng cả lối chính và phụ. | NPC vào Blocked, không đi xuyên cửa, không quay vòng lệnh MoveTo mỗi Tick. |
| Mở lại lối đi | Mở cửa sau khi NPC Blocked. | Sau cập nhật NavMesh và lần kiểm tra kế tiếp, NPC đi tiếp. |
| Điểm đích không hợp lệ | Để một waypoint ngoài NavMesh hoặc xóa reference. | Có thông báo debug và trạng thái an toàn; không crash hay tự tăng chặng. |
| Kiểm tra bản đóng gói | Chạy build phát hành có môi trường động. | Cửa đóng/mở vẫn ảnh hưởng đường đi và hành vi giữ đúng như PIE. |

Những lỗi điển hình và hướng xử lý:

- **NPC đứng yên ngay từ đầu:** chưa có AIController possess Character; waypoint ở ngoài NavMesh; NavMesh Bounds Volume chưa bao phủ sàn hoặc agent radius quá lớn.
- **NPC đi xuyên vùng vừa bị chặn / vẫn mắc ở cửa:** collision và dữ liệu NavMesh không đồng bộ; kiểm tra Runtime Generation, ảnh hưởng navigation của obstacle và vùng NavArea thực tế.
- **NPC rung, quay đầu liên tục:** nhiều nơi đồng thời phát MoveTo, hoặc Stop Movement bị xử lý nhầm thành lỗi; kiểm tra State và cờ bMoveRequestActive.
- **NPC bỏ người chơi ở phía sau:** chỉ kiểm tra khoảng cách tại BeginPlay; cần timer định kỳ và hai ngưỡng chờ/tiếp tục.
- **NPC không tỉnh lại sau khi cửa mở:** không có timer/sự kiện Replan, hoặc đang giữ path partial/waypoint không tới được; xác nhận lại NavMesh đã nối thông.
- **FPS giảm mạnh khi có nhiều NPC:** không truy vấn path đồng bộ mỗi Tick. Cập nhật follower ở khoảng 0,2–0,5 giây, đường bị chặn theo sự kiện hoặc timer thưa; đo bằng **Unreal Insights**, **stat AI** và công cụ profiling navigation tương ứng phiên bản engine.

### Tự thực hành và đối chiếu

1. Dựng Level với hai hành lang từ A đến B, một cửa có thể đóng và một hành lang vòng. Đặt đủ NavMesh Bounds Volume.
2. Cho BP_GuideNPC dẫn player qua A, B, C với hai ngưỡng WaitDistance/ResumeDistance. In trạng thái và chỉ số điểm đến trên màn hình.
3. Đóng cửa khi NPC vừa xuất phát; kiểm tra đường vòng. Sau đó chặn luôn đường vòng, kiểm tra trạng thái Blocked. Mở cửa và kiểm tra NPC tự tiếp tục.
4. Thử đổi **WaitDistance = ResumeDistance** rồi trở lại **800/500** và quan sát sự khác biệt khi người chơi đứng gần ngưỡng.

**Tiêu chí hoàn thành:** NPC tới được C khi còn lối đi; chờ và tiếp tục có chủ đích theo khoảng cách; không bỏ qua waypoint khi đường bị chặn; có phản hồi rõ khi không có đường; không spam MoveTo hoặc truy vấn đường ở mỗi Tick. Khi năm điều kiện này đều đạt, luồng dẫn đường đã đủ nền tảng để tích hợp thêm hội thoại, animation, Behavior Tree và cơ chế nhiệm vụ trong dự án Unreal Engine.
