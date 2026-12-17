# Xử lý yêu cầu di chuyển, đích không tới được và nhân vật bị cản

> **Trọng tâm:** Gửi một yêu cầu đi tới hiện vật không có nghĩa nhân vật đã tới nơi. Trong bảo tàng ảo, cần giữ riêng ý định của người dùng, yêu cầu đang chạy, tín hiệu kết thúc từ engine và điều kiện để mở lời giới thiệu. Khi không hoàn thành được, hệ thống phải dừng đúng công việc, xóa trạng thái đang đi và cho biết phần nào thực sự đã được xác nhận.
>
> **Nguyên tắc cốt lõi:** Một lần thử có một danh tính và chỉ được công bố một kết quả cuối. Callback cũ không được sửa lần thử mới; “không thấy tiến triển” không đồng nghĩa đã chứng minh không tồn tại đường đi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt yêu cầu được gửi, path following đang hoạt động và điều kiện đến đích của ứng dụng.
- Đọc kết quả Success, Blocked, OffPath, Aborted hoặc Invalid mà không tự bịa nguyên nhân chi tiết hơn dữ liệu.
- Tổ chức Blueprint một lần thử với snapshot đích cố định, cổng sở hữu Pawn–Controller và đường kết thúc duy nhất.
- Đặt giới hạn thời gian cùng phép quan sát đứng yên, không gọi MoveTo lặp trên Tick để che lỗi.
- Xử lý hủy, callback muộn, mất Pawn hoặc Controller và việc dọn trạng thái trước khi nhận lệnh kế tiếp.
- Dựng một sản phẩm đầu-cuối với ca tới được, đích tách rời, đích ngoài vùng và vật cản tĩnh; ghi Expected/Observed độc lập.

Bài thuộc AI và điều hướng trong phát triển trò chơi Unreal Engine bằng Blueprint và C++. Sản phẩm chọn Blueprint để nhìn rõ vòng đời yêu cầu; các tên hàm tự định nghĩa được giải thích trước khi dùng. Đây chỉ là NPC hướng dẫn trong bảo tàng ảo, đi tới các vị trí trưng bày cố định. Không theo dõi người, không truy đuổi và không điều khiển thiết bị ngoài đời.

**Giới hạn xác nhận:** Nội dung là đặc tả triển khai, chưa có project được biên dịch hoặc chạy Unreal kèm theo. Mọi hàng thực nghiệm bắt đầu là NOT RUN. Con số vị trí, dung sai và thời gian là lựa chọn của fixture, không phải giá trị mặc định hoặc bảo đảm của Epic. Tài liệu được đối chiếu với guide 5.6 và API 5.5; một số trang Blueprint không ghim phiên bản hiện hiển thị 5.9. Người dựng phải ghi phiên bản thực của mình.

## 1. Ba lớp câu hỏi cần tách riêng

| Câu hỏi | Dữ liệu phù hợp | Kết luận chưa được phép |
|---|---|---|
| Lệnh có được ứng dụng nhận? | RequestSerial và bản ghi Accepted | NPC chắc chắn sẽ tới |
| Node có báo kết thúc? | Nhánh callback và Movement Result | Đã xác định chính xác vật cản |
| NPC có ở vùng đọc nhãn? | Snapshot vị trí chân, GoalSnapshot và dung sai | Mọi đích khác đều tới được |
| Lần thử đã dọn xong? | ActiveTicket=None, trạng thái controller và vận tốc đọc lại | Tất cả nguồn chuyển động ngoài lab đã bị loại |
| Vì sao không thành công? | Reason của ứng dụng cộng kết quả engine, đầu vào, log | Không tồn tại đường đi trong mọi cấu hình |

## 2. Chọn node và hiểu những điều node không cung cấp

### 2.1. Dùng AI MoveTo cho đúng phạm vi

Bài dùng node **AI MoveTo** có đầu vào Pawn, Destination, Target Actor, Acceptance Radius và Stop on Overlap; có nhánh On Success, On Fail cùng Movement Result. [Trang Blueprint của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/AIMoveTo) liệt kê giao diện đó. Fixture chỉ nối Destination và để Target Actor trống: đích là một vector chụp tại lúc nhận lệnh, không phải đối tượng di động.

AI MoveTo này không có các pin điều khiển partial path và filter giống mọi biến thể Move To khác. Không vẽ thêm pin tưởng tượng vào graph. Nếu sản phẩm cần từ chối partial ngay ở tầng yêu cầu hoặc chọn filter riêng, đó là lý do đổi công cụ theo một thiết kế khác; không được nói rằng pin không tồn tại đã được đặt false trong bài hiện tại.

### 2.2. Hai enum khác nhau

**Movement Result** mô tả một kết quả cuối của path following. Theo [EPathFollowingResult::Type, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/Navigation/EPathFollowingResult__Type?application_version=5.5), các kết quả sử dụng ở đây là Success, Blocked, OffPath, Aborted và Invalid. Không dùng mục deprecated làm trạng thái nghiệp vụ mới.

**Get Move Status** trả trạng thái hiện tại như Idle, Waiting, Paused hoặc Moving. Nó giúp kiểm tra còn path following hoạt động hay không, không cho biết hiện vật đã được giới thiệu thành công. Bài đọc node này trên đúng Controller; xem [Get Move Status](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/Navigation/GetMoveStatus).

### 2.3. Hủy yêu cầu khác đặt vận tốc về không

[AAIController::StopMovement, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/AAIController/StopMovement?application_version=5.5) là API liên quan đến việc chấm dứt move do Controller đang thực hiện. Trong fixture chỉ có một nguồn gửi lệnh, Coordinator có thể gọi node này khi kết thúc lần thử thuộc quyền mình.

[UMovementComponent::StopMovementImmediately, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UMovementComponent/StopMovementImmediately?application_version=5.5) xử lý chuyển động ở component. Bài dùng thêm bước đó trên CharacterMovement của NPC hợp lệ, sau khi dừng path following, rồi quan sát lại. Nó không thay cho việc đóng callback, không chứng minh nguồn chuyển động khác sẽ không phát lệnh mới.

## 3. Vòng đời của một lần thử

Sản phẩm có một Coordinator đặt trong level và một Ticket Actor mới cho mỗi lần được chấp nhận. Ticket không phải NPC; nó là phong bì giữ serial, snapshot đích và cặp Pawn–Controller của **một** lần gọi node. Ticket không nhận lần gọi MoveTo thứ hai.

```mermaid
flowchart TD
    A[Người dùng chọn marker cố định] --> B[Kiểm context và trạng thái Ready]
    B -->|Sai| C[REJECT không tạo lần thử]
    B -->|Đúng| D[Tạo serial và Ticket mới]
    D --> E[Đăng ký ActiveTicket trước Start]
    E --> F[AI MoveTo đúng một lần]
    F --> G[Theo dõi context và dữ liệu hữu hạn]
    G --> H{Callback hoặc giới hạn?}
    H -->|Chưa| G
    H -->|Callback Success| I[Đối chiếu khoảng cách và độ cao]
    H -->|Fail hay hủy hay hết hạn| J[Chọn reason đúng lớp]
    I -->|Đạt| K[Outcome Arrived]
    I -->|Không| L[Outcome EndedAway]
    J --> M[Đóng Ticket và tháo Active]
    K --> M
    L --> M
    M --> N[Stop thuộc quyền và ghi report]
    N --> O[Clearing kiểm dừng hữu hạn]
    O -->|Đạt| P[Ready không tự đi tiếp]
    O -->|Sai hoặc mất context| Q[Error khóa lệnh]
```

Các bất biến cần đọc được từ graph:

1. Chỉ một ActiveTicket cho Coordinator và một nguồn điều khiển movement của NPC.
2. Ticket, RequestSerial và cặp context cùng khớp mới được đổi trạng thái.
3. Mỗi serial được chấp nhận có nhiều sample nhưng tối đa một SUMMARY.
4. Mọi nhánh kết thúc đi qua một hàm FinishOwned của Coordinator.
5. LastReport là dữ liệu lưu để xem, không phải “lệnh còn đang chạy”.
6. Một lần bị từ chối không tăng AcceptedSerial, không tạo Ticket và không dừng lần đang có.
7. Ready chỉ được trở lại sau cổng Clearing; callback không tự bấm nút chạy lần sau.


## 4. Sản phẩm mẫu: Museum Move Desk

### 4.1. Kịch bản và đầu ra

Một người xem điều khiển bảng UMG cố định. Bảng có bốn nút tới marker, một nút Hủy và vùng report. NPC chỉ đi bộ trong phòng trưng bày ảo. Người dùng bấm một điểm, thấy serial mới, trạng thái hiện tại và cuối cùng một kết quả có lý do. Nội dung hiện vật chỉ mở khi Outcome=Arrived của serial ấy.

Đầu ra triển khai gồm:

| Thành phần | Vai trò |
|---|---|
| L_MuseumMoveDesk | Hình học tĩnh, NavMesh và các marker được kiểm kê |
| BP_GalleryWalker | Character đơn giản, một Capsule và CharacterMovement |
| AIC_GalleryWalker | AIController không có Behavior Tree hoặc nguồn MoveTo khác |
| BP_MoveDesk | Coordinator giữ registry, ActiveTicket, sampling, kết quả và UI |
| BP_MoveTicket | Actor không render, một lần gọi AI MoveTo và hai nhánh callback |
| WBP_MoveDesk | Gửi ý định; hiển thị snapshot text, không điều khiển Pawn |
| Các Enum và Struct | Trạng thái, lý do, sample và summary được định nghĩa bên dưới |

### 4.2. Dữ kiện level

Đơn vị là uu, với quy ước thông thường 1 uu tương ứng 1 cm. Mọi box trong bảng ghi **half extent**, không phải kích thước đầy đủ; mặt sàn trên ở Z=0. Mesh trang trí không tham gia collision và không tác động navigation. Dùng box có collision đơn giản; ghi scale thực sau khi dựng.

| Thành phần | Tâm | Half extent | Ghi chú |
|---|---|---|---|
| MainFloor | (900,0,-10) | (1100,600,10) | Mặt đi chính |
| WallNorth | (900,130,100) | (600,10,100) | Mép trong Y=120 |
| WallSouth | (900,-130,100) | (600,10,100) | Mép trong Y=-120 |
| SideRoomFloor | (1800,900,-10) | (250,250,10) | Sàn riêng, không nối sàn chính |
| RoomWest | (1560,900,100) | (10,250,100) | Vách kín phòng phụ |
| RoomEast | (2040,900,100) | (10,250,100) | Vách kín phòng phụ |
| RoomNorth | (1800,1140,100) | (250,10,100) | Vách kín phòng phụ |
| RoomSouth | (1800,660,100) | (250,10,100) | Vách kín phòng phụ |
| Blocker, chỉ ca biến thể | (900,0,100) | (30,120,100) | Chặn lòng lối, không sửa NavMesh |

Các vách phòng phụ có overlap tại góc; không để khe mở do chỉ nhìn mesh. Floor/vách Block Pawn. Fixture không có stairs, jump link, smart link, off-mesh link hoặc nguồn lực vật lý đẩy NPC. Blocker không mô phỏng vật lý. Nó được dựng đúng vị trí **trước** khi thử và giữ nguyên suốt lượt.

Ca Blocker cố ý đặt Can Ever Affect Navigation=false trên component của nó, trong khi collision vẫn Block Pawn. Như vậy câu hỏi là “đường điều hướng và collision không đồng ý thì ứng dụng kết thúc ra sao”, không phải “engine có dựng lại NavMesh động không”. Không dùng sự khác biệt cố ý này làm cấu hình production mặc định.

NavMeshBoundsVolume bao đủ hai vùng sàn và các đích kiểm tra nằm trên sàn; ví dụ khoảng X=[-250,2150], Y=[-650,1200], Z=[-100,500]. Đích OUT ngoài khoảng này. Runtime Generation=Static cho fixture. Kiểm tra chỉ có một loại tác nhân và một NavData dùng cho NPC, không có lớp filter tùy chỉnh.

Đặt agent radius/height phù hợp capsule; ghi giá trị hiệu lực vào hồ sơ thay vì chỉ dựa mesh người. Giữ Min Region Area=0 trong fixture để không chủ động xóa vùng trong phòng phụ; đây chỉ là lựa chọn dạy học cho ca tách rời. Dựng navigation, bật hiển thị và kiểm riêng vùng sàn chính với đảo phòng phụ. Không có đảo đúng cấu hình thì ca ISLAND chưa đủ tiền điều kiện; không sửa Expected để hợp thức hóa cảnh sai.

### 4.3. NPC và registry đích

BP_GalleryWalker kế thừa Character; Capsule radius=34, half height=88, scale=(1,1,1). Đặt Actor tại (0,0,90), hướng về +X. CharacterMovement Walk Speed=160 uu/s, orient rotation to movement bật, controller yaw trên Pawn tắt. Không có root motion, network, crowd/RVO, input điều khiển trực tiếp hay logic tự đi lặp.

AI Controller Class=AIC_GalleryWalker; Auto Possess AI=Placed in World cho nhân vật đặt sẵn trong lab. AIC không chạy Behavior Tree, StateTree hay timer movement. Chỉ BP_MoveDesk gửi yêu cầu. Bắt đầu phiên, Desk chờ NPC hợp lệ, có đúng controller hai chiều và đang đi bộ trên đất rồi mới Ready; hết cửa sổ khởi tạo thì Error. Không mặc định BeginPlay cung cấp ngay controller.

Bốn marker là TargetPoint có rotation tùy ý nhưng scale đơn vị. Chúng không collision, không di chuyển khi chạy. Registry trong Desk có ID duy nhất và actor reference:

| ID | Tọa độ mặt sàn | Ý nghĩa |
|---|---|---|
| CLOSE | (0,0,0) | Ngay dưới vị trí xuất phát |
| MAIN | (1800,0,0) | Cuối lối chính |
| ISLAND | (1800,900,0) | Bên trong phòng phụ kín |
| OUT | (2600,0,0) | Ngoài sàn và vùng navigation |

Destination được chụp từ marker vào GoalSnapshot mỗi lần nhận; không dùng Target Actor. Registry gồm đúng bốn ID trên, không tự quét mọi TargetPoint. Marker thiếu, trùng ID hoặc tọa độ không đúng revision làm ValidateSetup fail; không đoán một actor khác thay thế.

### 4.4. Chính sách và ngưỡng

| Biến | Giá trị fixture | Vai trò |
|---|---|---|
| NativeAcceptance | 40 uu | Pin Acceptance Radius của AI MoveTo |
| NativeStopOnOverlap | false | Không chủ ý cộng radius qua pin này |
| ArrivalXY | 60 uu | Kiểm tra nghiệp vụ giữa chân NPC và GoalSnapshot trên XY |
| ArrivalZ | 25 uu | Sai khác độ cao chân so với marker |
| SamplePeriod | 0.1 s game | Nhịp mục tiêu để quan sát, không phải fixed timestep |
| MaxSampleGap | 0.5 s game | Khoảng lấy mẫu lớn hơn bị xem là thiếu chất lượng quan sát |
| ProgressDistance | 5 uu XY | Dời đủ xa khỏi anchor để cập nhật LastProgressTime |
| NoProgressSeconds | 3 s game | Không đạt dịch chuyển trên thì kết thúc theo policy |
| AttemptLimit | 20 s game | Tổng thời gian một lần thử được nhận |
| MaxSamples | 256 | Mảng hữu hạn; đầy sớm không cắt im lặng |
| ClearLimit | 1 s game | Hạn kiểm việc dừng sau terminal |
| ClearSpeed | 1 uu/s | Vận tốc đọc lại đủ nhỏ cùng native Idle |
| MaxAccepted | 3 | Giới hạn số lần được nhận trong một phiên lab |

Thời gian dùng Get Game Time in Seconds, không đo wall-clock. Không dùng pause hoặc đổi time dilation trong ca nền. Pause không phải “hết hạn theo thời gian thực”; nếu muốn yêu cầu ấy, cần một policy khác. Không trình bày SamplePeriod như bảo đảm engine sẽ gọi Tick mỗi 0.1 giây.

### 4.5. Lý do thiết kế và nhánh ngoại lệ

**Một Ticket mới cho một lần thử** giúp callback mang identity của lần tạo ra nó. Đánh đổi là cần spawn/destroy một Actor nhỏ; giới hạn ba lượt giữ số đối tượng hữu hạn. Không tuyên bố pattern này là tối ưu cho hàng nghìn NPC.

**Đích chụp một lần** tách câu hỏi về lifecycle khỏi câu hỏi đích đang di động. Nếu marker đổi vị trí khi đang chạy, app vẫn có đích snapshot cũ và phải ghi cảnh sai revision; không lặng lẽ đổi GoalSnapshot.

**Watchdog đo dịch chuyển, không ép giảm khoảng cách mỗi sample.** Một đường hợp lệ có thể vòng ra xa đích trước khi tới. Anchor XY cho biết NPC có dời chỗ; AttemptLimit chặn trường hợp đi vòng mãi. Không xem cặp đó là bộ chứng minh tối ưu đường.

**Đóng trước khi stop** ngăn callback do abort từ chính ứng dụng biến Cancelled thành EngineFail rồi ghi hai SUMMARY. Tất cả nhánh đi qua một hàm cuối, nên có thể audit thứ tự.

**Clearing là trạng thái riêng.** Một thông báo kết thúc không khiến nút lập tức tạo lệnh mới trong cùng chuỗi callback. Chỉ sau khi quan sát native Idle và tốc độ đủ nhỏ ở hai sample riêng, Desk trở lại Ready. Chưa đạt thì Error, không lặp stop vô hạn.

Ba ngoại lệ quan trọng có đầu ra rõ: đăng ký marker thiếu bị SetupError trước mọi request; NPC bị nhận bởi controller khác dẫn ContextLost và khóa phiên; native Success ở xa goal dẫn EndedAway, không mở nội dung dù UI cũ đã có lời giới thiệu.


### 4.6. Cổng bàn giao của một lượt đầu-cuối

Các recipe ở mục 5–9 triển khai cùng một Museum Move Desk, không phải các snippet độc lập để nối tùy ý. Người nhận bắt đầu từ revision hình học và bốn marker đã audit, dựng cặp Walker–Controller, Desk, Ticket và Widget, rồi lần theo một GoalId từ nút bấm tới report cuối. Đầu ra cần bàn giao có cả asset/graph lẫn hồ sơ từng ca; chỉ có ảnh NPC ở gần nhãn chưa hoàn thành hợp đồng.

| Cổng | Bằng chứng cần đối chiếu | Khi thiếu hoặc không khớp |
|---|---|---|
| Nguồn | Layout, collision, NavData, capsule và registry đúng SceneRevision; ca ISLAND có đảo hợp lệ | Dừng nghiệm thu ca đó, sửa nguồn và lập revision mới; không sửa oracle để vừa cảnh sai |
| Nhận lệnh | Một ACCEPT với serial, GoalSnapshot và context; widget không tự gọi movement | Giữ REJECT tách khỏi LastReport; không tính nút bị từ chối là một lượt mới |
| Khởi chạy | ActiveTicket/Running được đăng ký trước một StartTicket; snapshot đầu có cờ hợp lệ | Lỗi sau đăng ký vẫn có report và NativeResult NOT PROVIDED nếu chưa có callback |
| Quan sát | Sample đúng serial, gap và cửa sổ hợp lệ; callback có cả identity lẫn enum thực nhận | Lưu thiếu dữ liệu thành reason có tên; không dùng sample cũ để chứng nhận arrival |
| Kết thúc | Một SUMMARY; native result, Outcome và hình học được giữ riêng | Điều tra hàng mâu thuẫn, không đổi enum hoặc bỏ một SUMMARY để làm hồ sơ đẹp |
| Dọn và chuyển giao | CLEAR thuộc cùng serial, hai sample dừng riêng; UI/ownership đúng trước lệnh kế tiếp | Giữ CLEAR_FAILED/Error và giới hạn xác nhận; không ép Ready để đủ số ca |

Ba quyết định có thể rà ngay trên artifact là **snapshot đích bất biến**, **Ticket một lần gắn serial**, và **đóng công bố trước khi stop**. Quyết định đầu giữ câu hỏi hình học không đổi; quyết định hai chặn dữ kiện của lượt khác; quyết định ba xử lý callback do chính thao tác hủy gây ra. Clearing bổ sung bằng chứng dừng, chứ không viết lại kết luận di chuyển.

Ví dụ ngoại lệ: native Success xuất hiện nhưng Foot ở xa GoalSnapshot. Nếu context và thời gian hợp lệ, report giữ Success đồng thời Outcome=EndedAway, nội dung bị xóa và vẫn đi qua Clearing. Đây không phải “Success sai nên sửa thành Blocked”; đó là hai tầng tiêu chí trả lời hai câu hỏi. Người rà chỉ đánh dấu cổng có bằng chứng của đúng serial, còn phần chưa chạy giữ NOT RUN.

## 5. Dữ liệu Blueprint và các hàm chung

### 5.1. Enum và struct cần tạo

Tạo Enum E_DeskState gồm Booting, Ready, Running, Clearing, Exhausted, Error, Closing. Exhausted nghĩa đã dùng đủ MaxAccepted, không phải lỗi điều hướng. Error khóa yêu cầu mới đến hết phiên; sửa cấu hình rồi bắt đầu PIE mới. Bài không có nút “bỏ qua lỗi” để ép Ready.

Tạo Enum E_MoveOutcome gồm Arrived, EndedAway, EngineFail, UserCancelled, NoProgress, Timeout, ContextLost, TicketLost, ObservationGap, ObservationInvalid, BufferFull và CallbackMismatch. Đây là tên **do lab định nghĩa**, không phải enum có sẵn của Epic. RejectReason là String riêng cho lệnh chưa được nhận.

Struct ST_MoveSample có các field:

| Field | Kiểu | Nguồn |
|---|---|---|
| Serial, SampleIndex | Integer | Coordinator |
| GameTime, Elapsed | Real | Đồng hồ đọc tại sample |
| ActorLocation, FootLocation, Velocity | Vector | Pawn/Movement hiện tại |
| XYToGoal, ZToGoal | Real | Từ cùng snapshot |
| DistanceFromAnchor | Real | Foot XY so AnchorFoot |
| NativeStatus | EPathFollowingStatus | Get Move Status |
| bMovingOnGround | Boolean | CharacterMovement |
| GoalSnapshot | Vector | Copy không đổi của lần thử |

Struct ST_MoveReport giữ Serial, GoalId, GoalSnapshot, Outcome, bHasNativeResult, NativeResult, NativeBranch, StartedAt, EndedAt, SampleCount, bHasTerminalSnapshot, TerminalSample, bHasLastSample, LastSample và ReportNote. NativeBranch là “Success”, “Fail” hoặc “None”. Không có NativeResult thì UI in NOT PROVIDED, không dùng giá trị mặc định enum làm dữ liệu thực.

Tạo thêm field ClearResult dạng String ban đầu PENDING, sau đó VERIFIED_STOPPED hoặc CLEAR_FAILED; nó không sửa Outcome đã ghi. Ví dụ đã hết hạn thì Outcome vẫn Timeout, dừng không xác nhận được sẽ có ClearResult=CLEAR_FAILED. Một report không biến thành “Arrived” chỉ vì Clearing thành công.

### 5.2. Biến của BP_MoveDesk

Biến instance-editable: WalkerRef kiểu BP_GalleryWalker, bSceneAudited, SceneRevision String, bBlockerCase Boolean, TicketClass=BP_MoveTicket, bUseUI=true và bAllowTestHooks=false. Registry dùng bốn reference marker đặt rõ trong Details, không nhận mảng tùy ý do widget gửi.

Biến runtime cần có:

```text
State=Booting; BoundController=None; ActiveTicket=None
AcceptedSerial=0; CurrentSerial=0; bTerminalRecorded=false
CurrentGoalId=""; CurrentGoalSnapshot=(0,0,0)
StartedAt=0; LastSampleAt=0; NextSampleAt=0
AnchorFoot=(0,0,0); LastProgressAt=0
Samples=[]; bHasLastSample=false; LastSample
bHasLastReport=false; LastReport
NextClearSampleAt=0; ClearDeadline=0; ClearGoodCount=0
BootStartedAt=0; bClosing=false
WidgetRef=None; ContentText=""; LastNotice=""
```

### 5.3. ValidContext và đọc snapshot

ValidContext là function do người học tạo trên Desk, trả Boolean. Nó kiểm **tuần tự**: WalkerRef Is Valid; Capsule Is Valid; CharacterMovement Is Valid; BoundController Is Valid; cast đúng AIC_GalleryWalker; Walker.GetController bằng BoundController; BoundController.GetPawn bằng Walker. Hàm này chỉ kết luận quyền sở hữu. Scale và mode được kiểm trong ReadSnapshot; sai hình học không tước quyền gọi stop trên một cặp Pawn–Controller còn đúng.

Không nối các dereference vào một phép Boolean AND rồi mong Is Valid ở vế trái bảo vệ vế phải. Trong Blueprint, pure nodes có thể được đánh giá khi các input được lấy; dùng các Branch nối exec để chỉ đọc đối tượng sau cổng hợp lệ. Đây là một phần recipe, không chỉ là phong cách trình bày.

ReadSnapshot(Serial, Goal) trả bOK, ST_MoveSample, Note. Sau ValidContext, kiểm scale đơn vị và mode đi bộ; sai thì trả false với SCALE_CHANGED hoặc WALK_MODE_CHANGED. Sau đó đọc ActorLocation một lần, Capsule.GetScaledCapsuleHalfHeight, Velocity một lần và GameTime một lần. Với fixture capsule thẳng trục Z:

```text
Foot = ActorLocation - Vector(0,0,ScaledCapsuleHalfHeight)
XYToGoal = VectorLength2D(Foot - Goal)
ZToGoal = Abs(Foot.Z - Goal.Z)
Elapsed = GameTime - StartedAt
NativeStatus = BoundController.GetMoveStatus()
bMovingOnGround = CharacterMovement.IsMovingOnGround()
```

Không dùng công thức chân này cho capsule nghiêng hoặc mesh pivot tùy ý; fixture khóa rotation pitch/roll của Character và scale đơn vị. Mesh trang trí có offset không thay vị trí chân của capsule.

Hàm NumericWithinLab(v) kiểm từng thành phần vector nằm trong [-100000,100000] bằng phép so sánh >= và <=, kết quả tất cả đều true; Elapsed nằm [0,1000]. Đây là cổng finite/phạm vi cho cảnh nhỏ: NaN không thỏa các phép so, vô cực không nằm trong khoảng. Nó không phải hàm kiểm số tổng quát cho một thế giới kích thước bất kỳ.

Nếu số không đạt, trả false và Note=NUMERIC_OUT_OF_RANGE. Nếu context không còn, Note=CONTEXT_LOST. Không điền sample hợp lệ với vector zero để “cho graph chạy tiếp”.

### 5.4. BeginPlay và preflight

Trong BeginPlay của Desk:

1. Đặt bClosing=false, State=Booting, BootStartedAt=GetGameTime, xóa ContentText, LastNotice và hai cờ report/sample.
2. ValidateSetup kiểm bSceneAudited=true, SceneRevision không rỗng, TicketClass đúng, bBlockerCase khớp hồ sơ dựng; bốn marker hợp lệ, bốn ID cố định, không reference trùng nhau và vị trí khớp bảng trong 1 uu.
3. Kiểm bounds các ngưỡng và MaxSamples; ít nhất AttemptLimit/SamplePeriod cộng phần dự phòng phải nhỏ hơn capacity. Bộ 256 không là lý do tăng AttemptLimit tùy ý.
4. Nếu cấu hình sai, State=Error, LastNotice=SETUP_REJECTED kèm field; bật UI để đọc lỗi nhưng vô hiệu nút chạy. Không gọi MoveTo.
5. Nếu cấu hình đạt, tạo WBP_MoveDesk một lần bằng PlayerController cục bộ, giữ WidgetRef, gán DeskRef=Self và Add To Viewport. Input Mode UI Only; không cho người dùng điều khiển Walker trực tiếp.
6. Tick Booting chờ Walker có controller hợp lệ kiểu AIC_GalleryWalker, hai chiều possession khớp, đang đứng trên đất và Get Move Status=Idle. Khi đạt, gán BoundController và State=Ready.
7. Quá 3 giây game mà chưa đạt thì Error/BOOT_CONTEXT_TIMEOUT. Không spawn thêm controller để vá việc Auto Possess sai.

Việc bSceneAudited=true chỉ là người dựng xác nhận đã kiểm cảnh, không phải getter tự chứng minh mọi voxel hay collision shape. Hồ sơ audit phải có revision, ảnh/bảng component và NavMesh hiệu lực. Runtime không tự biết tường bị người sửa Editor làm hở nếu bạn không cung cấp công cụ kiểm điều đó.

## 6. BP_MoveTicket: một node bất đồng bộ, một phong bì danh tính

BP_MoveTicket kế thừa Actor, không component render/collision, không replication, Tick tắt; BeginPlay để trống. Không dùng Set Life Span để tự hủy khi đang chạy; Desk quản lý lifecycle. Các biến Ticket giữ private: DeskRef, PawnRef, ControllerRef, Serial, GoalSnapshot, bConfigured=false, bStarted=false, bClosed=false, bForwarded=false.

### 6.1. Initialize và Start

Function Initialize(Desk, Pawn, Controller, NewSerial, Goal) trả Boolean. Chỉ nhận khi chưa configured, NewSerial>0 và các reference đã qua cổng Is Valid. Kiểm Pawn.Controller=Controller và Controller.Pawn=Pawn, rồi lưu tham số, đặt bConfigured=true và return true. Hàm không phát lệnh và không yêu cầu Desk đã đăng ký ActiveTicket, vì đăng ký diễn ra ngay sau khởi tạo.

Custom Event StartTicket có graph:

```text
StartTicket
  if bClosed: print TICKET_CLOSED; return
  if bStarted: print START_DUPLICATE_IGNORED; return
  if not bConfigured: print TICKET_NOT_CONFIGURED; return
  validate DeskRef and stored Pawn/Controller sequentially
  if invalid: call ForwardStartError if DeskRef valid; return
  ask DeskRef.OwnsTicket(Self, Serial)
  if false: print TICKET_NOT_ACTIVE; return
  set bStarted=true
  AI MoveTo:
    Pawn=PawnRef
    Destination=GoalSnapshot
    Target Actor=None
    Acceptance Radius=40
    Stop on Overlap=false
    On Success -> ForwardNative("Success", Movement Result)
    On Fail -> ForwardNative("Fail", Movement Result)
  Out -> no state change, no second move, return
```

OwnsTicket trên Desk lần lượt kiểm bClosing=false, State=Running, ActiveTicket hợp lệ bằng Ticket nhận vào, serial bằng CurrentSerial và bTerminalRecorded=false. Nó không tự sửa trạng thái.

ForwardStartError gọi Desk.ReceiveTicketStartError(Self,Serial) nếu Desk còn hợp lệ. Desk chỉ chấp nhận lỗi ấy nếu OwnsTicket=true, rồi FinishOwned với ObservationInvalid và Note=TICKET_START_CONTEXT. Không có Start hợp lệ thì không được lưu NativeResult=Invalid như thể engine đã trả lời.

### 6.2. ForwardNative và CloseSilently

```text
ForwardNative(BranchLabel, ResultEnum)
  if bClosed or bForwarded: return
  set bForwarded=true
  if DeskRef Is Valid:
    DeskRef.ReceiveNative(Self, Serial, BranchLabel, ResultEnum)
  return

CloseSilently
  set bClosed=true
  set bForwarded=true
  return
```

EndPlay của Ticket chỉ đóng cờ cục bộ và xóa reference Desk; không phát “thành công” hay “thất bại” mới. Nếu ai phá hủy Ticket đang hoạt động ngoài đường chuẩn, Desk phát hiện ActiveTicket invalid ở Tick và kết thúc TicketLost. Vì vậy không nhầm “không còn Ticket” với “không còn movement”.

### 6.3. Điều gì thực sự chống callback cũ?

Có ba hàng rào khác vai trò. Ticket giữ bClosed/bForwarded để không công bố thêm; Desk kiểm cặp **Actor Ticket + serial** cùng State=Running và bTerminalRecorded=false; ValidContext xác nhận quyền hiện tại với đúng Pawn–Controller. Không hàng rào nào được thay bằng việc chỉ so tên class hoặc nhìn native status.

Ví dụ lượt B/2 đã đóng, lượt C/3 đang chạy: một message từ B/2 bị OwnsTicket từ chối trước khi đọc arrival hay sửa LastReport. Ngay cả message cố mang serial 3 cũng không vượt được phép so Actor identity. Ngược lại, message đúng C/3 vẫn không được chứng nhận vị trí hiện tại nếu Walker đã đổi owner; đó là ContextLost, không phải stale callback. M16 và M12 kiểm hai vấn đề riêng.

CloseSilently chỉ đóng đường công bố của phong bì; DestroyActor(Ticket) không phải bằng chứng đã hủy yêu cầu native. Việc dừng do Desk yêu cầu trên cặp còn thuộc quyền, rồi Clearing đọc lại. Trong cách nói “Desk gửi yêu cầu”, Desk là bên chấp nhận và quản lý lượt; node AI MoveTo thực sự nằm trong Ticket và chỉ chạy một lần. Không tạo Ticket mới chỉ vì callback cũ bị bỏ qua.


## 7. BP_MoveDesk: nhận yêu cầu và lấy mẫu hữu hạn

### 7.1. SubmitGoal không phải gọi MoveTo thẳng từ Widget

Tạo function SubmitGoal(GoalId). Mọi caller, kể cả test hook, đều đi qua hàm này. Graph kiểm theo thứ tự:

```text
SubmitGoal(GoalId)
  if bClosing: Reject("CLOSING"); return
  if State != Ready: Reject("NOT_READY"); return
  if AcceptedSerial >= MaxAccepted: State=Exhausted; Reject("LIMIT"); return
  if not ValidContext: State=Error; Reject("CONTEXT_LOST"); return
  if Controller.GetMoveStatus != Idle: State=Error; Reject("FOREIGN_MOVE"); return
  resolve GoalId from fixed registry; invalid -> Reject("UNKNOWN_GOAL"); return
  read marker location, compare audited revision position
  invalid number or moved marker -> State=Error; Reject("GOAL_CHANGED"); return
  CandidateSerial=AcceptedSerial+1
  spawn one TicketClass, AlwaysSpawn, no collision components
  validate Ticket, then Initialize(Desk,Walker,Controller,CandidateSerial,Goal)
  if spawn/initialize failed:
    close/destroy candidate if valid
    Reject("TICKET_CREATE_FAILED"); return

  AcceptedSerial=CandidateSerial; CurrentSerial=CandidateSerial
  CurrentGoalId=GoalId; CurrentGoalSnapshot=Goal
  StartedAt=GetGameTime; LastSampleAt=StartedAt
  NextSampleAt=StartedAt+SamplePeriod
  Samples.Clear; bHasLastSample=false; bTerminalRecorded=false
  ContentText=""; LastNotice=""
  ActiveTicket=Candidate; State=Running
  capture initial snapshot with CurrentSerial
  if bad:
    FinishOwned(CurrentSerial, ObservationInvalid, native unavailable, note)
    return
  add initial row SampleIndex=0
  LastSample=initial; bHasLastSample=true
  AnchorFoot=initial.FootLocation; LastProgressAt=initial.GameTime
  PublishView
  Candidate.StartTicket()
  return
```

SpawnActor thất bại không tiêu thụ serial vì lần thử chưa được đăng ký. Ngược lại, snapshot đầu thất bại sau đăng ký là một lần được nhận nhưng dừng trước MoveTo; report phải nói NativeResult NOT PROVIDED. Không giấu nó bằng cách giảm bộ đếm trở lại.

Reject chỉ đặt LastNotice và ghi một dòng REJECT cùng GoalId, State và serial đang có nếu có; nó **không** xóa Samples, LastReport, ActiveTicket hay ContentText của một kết quả đã công bố. Trong Running, click lặp không biến thành Cancel hoặc restart. Người dùng phải dùng nút Hủy nếu muốn dừng.

### 7.2. Tick có công việc rõ theo state

Desk Tick không gọi MoveTo. Dùng Switch on E_DeskState:

- Booting: thực hiện cửa sổ chờ context đã mô tả.
- Ready: nếu context mất hoặc có move native bất ngờ thì Error, xóa ContentText và ghi lỗi nguồn sở hữu; không giành lại Pawn.
- Running: gọi ObserveAttempt.
- Clearing: gọi ObserveClearing.
- Exhausted: chỉ hiển thị report; nếu context mất thì xóa nội dung và báo lỗi, không nhận lượt thứ tư.
- Error hoặc Closing: không phát lệnh hoặc sample mới.

ObserveAttempt trước tiên kiểm ValidContext. Context sai thì FinishOwned(ContextLost) với terminal snapshot không có; LastSample nếu có chỉ là **lịch sử**, không được trình bày như vị trí hiện tại. Nếu ActiveTicket không hợp lệ trong khi context vẫn đúng, FinishOwned(TicketLost). Cả hai nhánh không đợi đủ 3 giây.

Sau đó đọc Now một lần. Nếu Now<LastSampleAt hoặc số không đạt phạm vi thì ObservationInvalid. Nếu Now<NextSampleAt thì return; không tạo sample giả để lấp mỗi khoảng 0.1 giây bị bỏ lỡ. Chỉ xử lý một lần ở thời điểm thật đang có.

### 7.3. ObserveAttempt và anchor dịch chuyển

```text
ObserveAttempt
  validate context and active ticket
  Now=GetGameTime()
  if invalid/backward time: Finish ObservationInvalid; return
  if Now<NextSampleAt: return
  Snapshot=ReadSnapshot(CurrentSerial,CurrentGoalSnapshot)
  if read failed: Finish reason ContextLost or ObservationInvalid; return
  Gap=Snapshot.GameTime-LastSampleAt
  if Gap>MaxSampleGap: Finish ObservationGap with fresh snapshot; return
  if Snapshot.Elapsed>=AttemptLimit: Finish Timeout with fresh snapshot; return
  if Samples.Length>=MaxSamples: Finish BufferFull with fresh snapshot; return

  Snapshot.SampleIndex=Samples.Length
  Snapshot.DistanceFromAnchor=Length2D(Snapshot.Foot-AnchorFoot)
  add Snapshot; LastSample=Snapshot; bHasLastSample=true
  LastSampleAt=Snapshot.GameTime
  NextSampleAt=Snapshot.GameTime+SamplePeriod

  if Snapshot.DistanceFromAnchor>=ProgressDistance:
    AnchorFoot=Snapshot.Foot
    LastProgressAt=Snapshot.GameTime

  if Snapshot.GameTime-LastProgressAt>=NoProgressSeconds:
    Finish NoProgress with fresh snapshot; return
  PublishView
```

Nếu ReadSnapshot trả WALK_MODE_CHANGED, fixture mất hợp đồng đi bộ: xử lý ObservationInvalid, không dùng độ cao rơi để kết luận tới đích. Giữ riêng CONTEXT_LOST do possession; còn sở hữu cặp Pawn–Controller thì đường kết thúc vẫn được phép stop.

Anchor không phải “mỗi frame đã đi bao nhiêu”. Nó là vị trí lần gần nhất NPC dời đủ 5 uu, vì vậy chuyển động chậm tích lũy vẫn được ghi khi đủ ngưỡng. Dao động nhỏ trong vùng bán kính dưới 5 uu không liên tục reset đồng hồ. Một NPC đi vòng lớn vẫn có thể reset anchor; AttemptLimit là giới hạn còn lại.

### 7.4. Ví dụ tính tay để kiểm graph, không phải log engine

Các hàng sau là dữ liệu dựng để tự tính anchor, không phải quan sát từ PIE. Đặt LastProgressAt=0, AnchorFoot=(0,0), ngưỡng 5 uu:

| Thời gian | Foot XY | Khoảng từ anchor trước cập nhật | Hành động |
|---|---|---|---|
| 0.0 | (0,0) | 0 | Khởi tạo |
| 0.1 | (2,0) | 2 | Không đổi anchor |
| 0.2 | (4,0) | 4 | Không đổi anchor |
| 0.3 | (6,0) | 6 | Anchor=(6,0), LastProgressAt=0.3 |
| 0.4 | (7,0) | 1 | Không đổi |
| 3.3 | (7,0) | 1 | Nếu chuỗi sample giữa đó hợp lệ, NoProgress đủ 3 giây |

Hàng 0.4→3.3 không cho phép bỏ toàn bộ sample ở giữa rồi vẫn kết luận NoProgress. Trong dữ liệu thực, gap 2.9 giây vượt MaxSampleGap nên phải là ObservationGap trước. Câu “nếu chuỗi sample giữa đó hợp lệ” là điều kiện bắt buộc; thiếu bằng chứng không được biến thành đứng yên liên tục.

## 8. Callback, kết thúc và dọn movement

### 8.1. ReceiveNative nhận dữ liệu, không tin mù quáng

ReceiveNative(Ticket,Serial,BranchLabel,NativeEnum) chỉ chấp nhận khi OwnsTicket=true. Sai identity hoặc serial thì ghi CALLBACK_IGNORED với dữ kiện, không sửa LastReport hoặc trạng thái của lượt hiện tại. Tất cả phép dereference thực hiện sau Is Valid.

Với callback hợp lệ, Desk đọc snapshot mới; không tái dùng LastSample để chứng nhận arrival. Thứ tự phân loại được cố định:

1. Context không còn đúng: ContextLost, không có terminal snapshot hiện tại.
2. Snapshot/số/mode sai: ObservationInvalid.
3. Khoảng tới sample trước lớn hơn MaxSampleGap: ObservationGap.
4. Elapsed đã chạm AttemptLimit: Timeout.
5. Branch không phải Success hoặc Fail, hay Success nhưng enum không phải Success: CallbackMismatch.
6. Branch=Success, enum=Success và XYToGoal<=60, ZToGoal<=25: Arrived.
7. Branch=Success, enum=Success nhưng không đạt một trong hai cổng hình học: EndedAway.
8. Branch=Fail: EngineFail; giữ NativeEnum nguyên vẹn, kể cả cần điều tra một tổ hợp bất thường.

Dù Outcome cuối là ObservationGap hay Timeout, bHasNativeResult vẫn true vì đã thật sự nhận enum; không đánh tráo NativeResult thành mã ứng dụng. Với nhánh Fail/Success không nhất quán, ReportNote giữ cả hai thông tin, không chỉnh enum cho “đẹp”.

Vì Tick và callback không được hứa hẹn thứ tự tuyệt đối khi sát ngưỡng, có thể thấy NoProgress hoặc EngineFail tùy sự kiện nào kết thúc trước. Bất biến nghiệm thu là một SUMMARY, dừng/clear đúng và không công bố Arrived sai; không bắt mọi phiên bản engine trả đúng một code ở ca bị cản.

### 8.2. FinishOwned: cổng cuối duy nhất

Đây là function nội bộ của Desk, không callable từ widget. ReceiveNative đã kiểm OwnsTicket; Cancel và watchdog gọi trực tiếp vì Desk đang sở hữu trạng thái. TicketLost vẫn cần đi vào hàm dù ActiveTicket đã invalid.

```text
FinishOwned(ExpectedSerial, Outcome, NativeInfo, OptionalFreshSnapshot, Note)
  if bClosing or State!=Running: return
  if ExpectedSerial!=CurrentSerial or bTerminalRecorded: return

  bTerminalRecorded=true
  OldTicket=ActiveTicket
  if OldTicket Is Valid: OldTicket.CloseSilently()
  ActiveTicket=None
  State=Clearing
  build LastReport from immutable fields, received native info and snapshot flags
  LastReport.ClearResult="PENDING"
  bHasLastReport=true
  if Outcome==Arrived: ContentText=approved text for CurrentGoalId
  else: ContentText=""

  if ValidContext:
    BoundController.StopMovement()
    Walker.CharacterMovement.StopMovementImmediately()
    NextClearSampleAt=GetGameTime()+SamplePeriod
    ClearDeadline=GetGameTime()+ClearLimit
    ClearGoodCount=0
  else:
    State=Error
    LastReport.ClearResult="CLEAR_FAILED"
    append note "context lost, did not touch another owner"

  if OldTicket Is Valid: DestroyActor(OldTicket)
  print one SUMMARY for ExpectedSerial
  PublishView
  return
```

### 8.3. ObserveClearing và hạn dọn

ObserveClearing không gọi lại StopMovement trên mọi Tick. Chỉ nhận request mới khi việc dọn đã được kiểm:

```text
ObserveClearing
  if not ValidContext:
    set Error, ContentText="", LastReport.ClearResult=CLEAR_FAILED; Publish; return
  Now=GetGameTime()
  if Now>ClearDeadline: Error/CLEAR_FAILED; ContentText=""; Publish; return
  if Now<NextClearSampleAt: return
  NextClearSampleAt=Now+SamplePeriod
  read NativeStatus and Velocity once
  if invalid numbers: Error/CLEAR_FAILED; ContentText=""; Publish; return
  if NativeStatus==Idle and Velocity.Length<=ClearSpeed:
    ClearGoodCount+=1
  else:
    ClearGoodCount=0
  if ClearGoodCount>=2:
    LastReport.ClearResult=VERIFIED_STOPPED
    State = Exhausted if AcceptedSerial>=MaxAccepted else Ready
    print CLEAR verified for LastReport.Serial; Publish; return
  if Now>=ClearDeadline:
    LastReport.ClearResult=CLEAR_FAILED
    State=Error; ContentText=""
    print CLEAR failed; Publish; return
```

Hai mẫu đạt phải tới từ hai lần quan sát thật, không tăng counter hai lần trong cùng Tick. Không lấy một callback NativeResult=Success làm mẫu thứ hai. Nếu frame quá dài, việc dọn chưa được quan sát trong cửa sổ phù hợp; ghi rõ gap ở hồ sơ và xem ca chưa đủ chứng cứ, không quảng cáo một giới hạn dừng chính xác tới mili giây.

Mọi nhánh Error/CLEAR_FAILED của ObserveClearing đều xóa ContentText. Khi ClearResult thất bại, xóa ContentText ngay cả nếu Outcome trước đó Arrived: ứng dụng không muốn giữ bảng nội dung như thể phiên vẫn ổn định. LastReport.Outcome giữ nguyên, có thêm ClearResult giải thích trạng thái bị khóa; không ghi lại SUMMARY thứ hai.

### 8.4. Hủy và kết thúc phiên

CancelCurrent kiểm State=Running, lấy serial hiện tại rồi gọi FinishOwned với UserCancelled, bHasNativeResult=false và snapshot mới nếu đọc được. Nếu context mất trong lúc bấm hủy thì ContextLost được ưu tiên. Khi không Running, Cancel chỉ ghi CANCEL_IGNORED; không xóa report hoặc can thiệp nguồn movement khác.

EndPlay của Desk đặt bClosing=true và State=Closing trước. Lấy OldTicket, gọi CloseSilently nếu còn; tháo ActiveTicket; chỉ dừng Controller/Movement nếu cặp sở hữu đã lưu vẫn đúng. Sau đó hủy Ticket, remove Widget do mình tạo và xóa reference. Không mở UI mới hoặc phát nội dung trong EndPlay.

Kết thúc PIE giữa chừng là **phiên bị ngắt**, không phải một lần di chuyển thành công. Có thể ghi SESSION_END và serial còn dang dở để truy vết. Không bịa một SUMMARY đã tới hoặc một phép đo dừng sau khi world đã đóng; ca runtime đó chưa hoàn thành nghiệm thu.

## 9. Widget và hồ sơ quan sát

WBP_MoveDesk có DeskRef, TextState, TextActive, TextLast, TextNotice, TextContent; nút CLOSE/MAIN/ISLAND/OUT/Hủy. OnClicked các nút chỉ Is Valid DeskRef rồi gọi SubmitGoal với ID cố định hoặc CancelCurrent. Không cầm PawnRef hay tự gọi AI MoveTo.

Desk.PublishView đẩy các chuỗi snapshot tới một function SetView trên widget. TextActive hiện serial/goal/elapsed trong Running; ngoài Running in “không có yêu cầu đang chạy”. TextLast luôn có serial và Outcome riêng, tránh việc report trước bị đọc thành kết quả của nút vừa bấm bị từ chối. NativeResult không có thì in NOT PROVIDED; terminal snapshot không có thì in NOT CAPTURED.

Nút chạy chỉ bật khi State=Ready và chưa quá MaxAccepted, nhưng SubmitGoal vẫn kiểm ở phía Desk. Disable button là tiện dụng, không thay cổng logic. Hủy chỉ bật trong Running. Khi Clear đang PENDING, ghi “đã kết thúc lần thử, đang xác nhận dừng”, không còn ghi “đang đi tới hiện vật”.

Mỗi dòng log nên có nhãn và đơn vị:

```text
ACCEPT session=... serial=... goal=... goalXYZ=... sceneRevision=...
SAMPLE serial=... index=... gameTime_s=... footXYZ_uu=...
       xyToGoal_uu=... zToGoal_uu=... nativeStatus=...
SUMMARY serial=... outcome=... nativeProvided=... nativeBranch=...
        nativeResult=... terminalSnapshot=... sampleCount=... note=...
CLEAR serial=... result=... nativeStatus=... speed_uu_s=...
REJECT requestedGoal=... state=... activeSerial=... reason=...
```


## 10. Bộ ca nghiệm thu độc lập

Mỗi ca nền bắt đầu từ PIE mới với Walker tại vị trí xuất phát, trừ khi cột setup yêu cầu một chuỗi trong cùng phiên. Không cộng dồn Blocker hoặc marker sửa từ ca trước. RuntimeStatus của tất cả hàng hiện là **NOT RUN**.

| Mã | Thiết lập và thao tác | Cần đối chiếu, không phải kết quả đã quan sát |
|---|---|---|
| M01 | Cảnh nền, chọn MAIN | Một ACCEPT, một lần Start, khi kết thúc phải có một SUMMARY; chỉ Arrived khi native Success và cả hai cổng arrival đạt |
| M02 | Cảnh nền, chọn CLOSE | Xử lý được callback rất sớm; sau Start không bị ép Running trở lại; report và CLEAR thuộc cùng serial |
| M03 | Chọn ISLAND, audit đảo tách rời trước | Không mở nội dung ở sàn chính; lưu kết quả thực và vị trí cuối, kể cả native kết thúc trên đường không đủ tới |
| M04 | Chọn OUT | Không nhận một điểm bị engine xử lý khác thành arrival tại goal gốc; Outcome/khoảng cách giải thích được |
| M05 | Blocker bật trước phiên, chọn MAIN | Một kết quả hữu hạn như EngineFail hoặc NoProgress; không khẳng định native code chính xác trước khi chạy; không loop gọi lại |
| M06 | MAIN đang Running, gọi SubmitGoal(MAIN) lần nữa | REJECT NOT_READY; không tăng serial, tạo Ticket thứ hai hay reset StartedAt |
| M07 | MAIN đang Running, bấm Hủy | UserCancelled nếu context còn đúng; đóng trước stop, không có SUMMARY thứ hai từ abort callback |
| M08 | Sau M07, chờ CLEAR verified rồi chọn CLOSE | Ticket mới và serial mới; nội dung cũ bị xóa khi nhận; không có message cũ thay đổi report mới |
| M09 | Test marker MAIN thiếu trước BeginPlay | SetupError, không có ACCEPT, không spawn Ticket và không gọi movement |
| M10 | Trong Running, hủy Ticket bằng test hook | TicketLost được phát hiện; có stop nếu còn sở hữu, không coi việc mất actor là đã dừng |
| M11 | Trong Running, phá hủy Walker bằng test hook | ContextLost, terminal geometry NOT CAPTURED, không chạm Controller thay thế; UI khóa |
| M12 | Đổi controller của Walker trong một ca test riêng | Hai chiều context fail; không giành lại quyền hoặc dừng controller mới |
| M13 | Dữ liệu test gây Gap>0.5, chưa có terminal khác | ObservationGap; không suy đứng yên liên tục từ hai mốc cách xa |
| M14 | Chọn ba lần hợp lệ, chờ CLEAR mỗi lần | Sau lần ba là Exhausted; lần thứ tư không có serial mới |
| M15 | Kết thúc PIE giữa Running | Đóng ownership và object do Desk tạo; hồ sơ ghi phiên ngắt, không báo arrived |
| M16 | Gửi message callback sai ticket/serial qua test hook | CALLBACK_IGNORED, không đổi report, ContentText hoặc Active của serial đúng |

Test hook không phải node có sẵn. Với bAllowTestHooks=true trong bản lab riêng, tạo nút debug hủy ActiveTicket, hủy Walker hoặc gọi ReceiveNative bằng reference/serial cố ý sai. Hook chỉ gửi dữ kiện vào cùng cổng bảo vệ; không set thẳng Outcome hay bTerminalRecorded. Tắt và loại các nút ấy khỏi UI thông thường. Không tạo controller khác trong M12 ở cùng ca với M11.

M13 có thể kiểm bằng dữ liệu dựng đi qua một function phân loại thời gian tách ra, hoặc quan sát một phiên thực bị gap. Dữ liệu dựng chỉ chứng minh nhánh logic, không được báo đã đo timing engine. Đừng cố làm máy chậm hoặc chỉnh timing project không ghi nhận để “săn” một kết quả đẹp.

### 10.1. Hồ sơ bàn giao

Bàn giao Blueprint, bảng layout/registry, SceneRevision, engine/build, nav settings, capsule/movement settings và ghi chú bBlockerCase. Với từng ca, có Expected, Observed, RuntimeStatus, serial, callback nhận được, terminal geometry và ClearResult. Phần chưa chạy giữ NOT RUN; phần chạy nhưng thiếu metadata giữ INCONCLUSIVE kèm điều cần bổ sung.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| NPC giật/đứng lại khi liên tục bấm | Gửi MoveTo mỗi click hoặc Tick khiến request mới can thiệp request cũ, mất nghĩa “một lượt” | Chỉ SubmitGoal ở Ready; ghi một ACCEPT và một Start mỗi serial, đối chiếu M06 |
| UI báo tới dù NPC còn ngoài phòng | Chỉ dùng nhánh Success, bỏ geometry nên một kết quả native bị công bố thành arrival sai | Đọc snapshot mới và so goal gốc XY/Z; kiểm M03/M04, giữ NativeResult riêng Outcome |
| Đã hủy rồi lại hiện EngineFail | Stop gây callback khi cổng còn mở, ghi hai terminal và thay lý do người dùng đã thấy | Đặt bTerminalRecorded và CloseSilently trước StopMovement, đối chiếu M07 cùng thứ tự SUMMARY |
| Lượt mới bị kết quả lượt trước ghi đè | So serial thiếu Ticket identity hoặc tái dùng phong bì khiến message sai chủ sửa UI/report | Ticket mới mỗi lần; OwnsTicket kiểm cả hai; thử M16 và xác nhận serial hiện tại không đổi |
| Có vận tốc zero nhưng nhân vật lại đi | Chỉ xóa vận tốc, path following còn request nên có thể tiếp tục phát chuyển động | Stop ở Controller thuộc quyền, xử lý movement component rồi đọc lại CLEAR; không lấy số zero đơn lẻ làm nghiệm thu |
| Nhân vật vòng đường bị coi là kẹt | Ép distance-to-goal giảm mọi sample loại nhầm chuyển động hợp lệ đang vòng qua cảnh | Dùng dịch chuyển từ anchor; giữ timeout riêng, ghi rõ chưa đo chất lượng tối ưu đường |
| Hai mẫu xa nhau bị gọi đứng yên 3 giây | Bỏ kiểm gap làm thiếu bằng chứng bị biến thành một khoảng liên tục và gán sai nguyên nhân | Gap vượt ngưỡng phải ObservationGap trước NoProgress; giữ NativeResult NOT PROVIDED nếu chưa có callback |
| Kiểm tới đích luôn lệch Z khoảng capsule | So Actor center với marker sàn tạo sai khác hình học có hệ thống, dễ “sửa ngưỡng” để che lỗi | Tính Foot từ cùng snapshot capsule của fixture; không đổi Z goal cho vừa số, đối chiếu XY/Z riêng |
| Mất Pawn gây lỗi truy cập | AND pure không bảo vệ dereference như short-circuit, hoặc actor đã bị hủy vẫn được đọc | Branch Is Valid tuần tự; ContextLost không có terminal snapshot giả; LastSample chỉ là lịch sử |
| Cản đường nhưng vẫn có NavMesh xanh | Blocker test không affect navigation nhưng Block Pawn, nên bản đồ đường và collision cố ý khác | Đối chiếu hai lớp và bBlockerCase; không coi màu xanh là bảo đảm qua hoặc tự bật rebuild để đổi câu hỏi |
| Dừng nhầm NPC đã được hệ khác tiếp nhận | Không kiểm hai chiều possession trước stop khiến cleanup can thiệp owner mới | Khi context mất thì khóa phiên, xóa nội dung và không stop/giành lại controller mới; kiểm riêng M12 |
| Đủ ba lượt nhưng còn spawn thêm Ticket | Chỉ disable nút UI, caller khác vẫn vượt giới hạn nên số đối tượng không còn đúng hợp đồng | MaxAccepted kiểm phía SubmitGoal; đối chiếu M14 cùng AcceptedSerial và số Ticket được tạo |
| Sample buffer đầy mà report vẫn “đầy đủ” | Cắt mẫu cũ hoặc giữ tổng giả che mất dữ liệu cần đối chiếu và làm report quá tự tin | BufferFull kết thúc, giữ số lượng thật và note phần thiếu; không dùng dữ liệu cắt để báo trọn cửa sổ |
| Tick Clear tăng hai lần trong một frame | Đếm điều kiện đúng thay hai quan sát khiến một mốc bị trình bày thành bằng chứng dừng lặp | Dùng NextClearSampleAt, một lần mỗi Tick; không lấy callback làm sample thứ hai, đối chiếu thời điểm thực |

## 12. Bài thực hành

Mỗi đề là một tình huống riêng, không cộng dồn thay đổi vào fixture. Làm trước khi mở đáp án; có thể dùng bảng và pseudocode, không cần chạy Unreal để giải phần suy luận. Bài 1 kiểm tiêu chí cơ bản, bài 2–4 xử lý vòng đời và thiếu bằng chứng, bài 5 tổng hợp quyền công bố với quyền điều khiển. Mỗi lời giải cần ghi dữ kiện → quyết định → lý do; kết quả suy luận không được chép vào cột Observed của ca engine.

### Bài 1 — Tín hiệu kết thúc và cổng hình học

Goal=(1000,0,0), Foot=(945,0,10), nhận native Success trong Branch=Success, context và timing hợp lệ. Sau đó xét một trường hợp độc lập Foot=(945,0,40). Với ArrivalXY=60 và ArrivalZ=25, mỗi trường hợp được Outcome nào? Nộp phép tính và điều kiện UI.

### Bài 2 — Hủy có callback nối tiếp

Serial 2 đang Running. CancelCurrent được xử lý; ngay khi StopMovement chạy có callback Fail/Aborted của Ticket 2. Viết thứ tự tối thiểu để chỉ một SUMMARY. Lệnh MAIN bị bấm khi đang Clearing phải làm gì?

### Bài 3 — Dịch chuyển không phải tiến gần

Anchor=(0,0), LastProgressAt=1.0. Ở t=1.2 Foot=(6,0); goal ở (-100,0). Các sample liên tục hợp lệ đến t=4.1 và Foot đứng tại (6,0). Khi nào cập nhật anchor? Tại 4.1 đã đủ NoProgress chưa? Nêu vì sao đi xa goal không tự là lỗi.

### Bài 4 — Thiếu bằng chứng

Một report ghi t=2 Foot=(400,0), t=6 Foot=(400,0), không có mẫu giữa. Người viết kết luận “đứng yên ít nhất 4 giây, engine Blocked”. Hãy sửa kết luận, chọn reason phù hợp với policy và cho biết cột NativeResult nên ghi gì nếu không có callback.

### Bài 5 — Callback cũ và context mới

Desk đang Running serial 3 với Ticket C. Nó nhận message từ Ticket B mang serial 2; sau đó Walker bị một Controller khác tiếp nhận. Nộp bảng hai hàng với cổng bị từ chối, quyền thay đổi report/UI, quyền stop và dữ kiện còn được giữ là lịch sử. Thêm hai tiêu chí nghiệm thu độc lập cho message cũ và mất ownership. Phân biệt stale callback với mất ownership; không thiết kế tự giành lại Walker.

<details>
<summary>Đáp án bài thực hành và giải thích</summary>

**Bài 1.** XY=55 uu cho cả hai trường hợp. Z lần lượt 10 và 40 uu. Trường hợp đầu Arrived; trường hợp sau EndedAway. Chỉ đầu mới mở nội dung, với điều kiện các cổng callback/context/timing đã đúng như đề. Cổng XY đúng không bù được Z sai; giá trị NativeResult vẫn lưu Success trong cả hai.

**Bài 2.** Đánh bTerminalRecorded, đóng Ticket, tháo Active và đặt state Clearing/LastReport trước stop. Callback Aborted bị đóng hoặc OwnsTicket từ chối; Outcome vẫn UserCancelled. Click trong Clearing là REJECT NOT_READY, không tạo serial 3 sớm. CLEAR là phần bổ sung, không phát SUMMARY thứ hai.

**Bài 3.** Tại 1.2, dịch chuyển 6>=5 nên Anchor=(6,0), LastProgressAt=1.2. Tại 4.1 chỉ qua 2.9 giây nên chưa đủ 3. Đường vòng có thể tạm xa goal; watchdog này chỉ đo dịch chuyển đủ lớn. Nếu sample tiếp theo hợp lệ ở 4.2 và chưa có terminal khác, NoProgress chạm ngưỡng.

**Bài 4.** Không chứng minh đứng yên liên tục. Gap=4>0.5 nên ObservationGap là lỗi chất lượng quan sát. Không có callback thì NativeResult=NOT PROVIDED; không tự ghi Blocked. Muốn giải thích vật cản cần bằng chứng collision/nav và chuỗi quan sát phù hợp, không suy từ hai điểm bằng nhau.

**Bài 5.** Message B/2 bị bỏ qua, không đổi Active, report hay nội dung serial 3. Khi possession thay đổi, ContextLost khóa phiên và xóa nội dung; Desk không dừng Controller mới. Nó không được giành lại Walker chỉ vì tên class của controller mới giống cũ. Hai hàng rào xử lý hai vấn đề độc lập: identity của kết quả và quyền điều khiển hiện tại. Tiêu chí một: message B/2 bị bỏ, mọi trường của Active/report C/3 không đổi. Tiêu chí hai: sau đổi owner, nội dung bị xóa, phiên khóa và controller mới không nhận stop từ Desk. LastSample cũ có thể giữ để truy vết nếu gắn nhãn lịch sử, không trở thành terminal geometry hiện tại. Cần hai ca độc lập vì vượt cổng identity không tự chứng minh còn ownership.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao không dùng Get Move Status=Idle để tự mở lời giới thiệu?
2. AI MoveTo trong bài có pin chọn filter hoặc tắt partial path không?
3. Vì sao đăng ký ActiveTicket trước khi StartTicket?
4. Một callback Success nhưng gap quan sát quá lớn được phân loại trước tiên ra sao?
5. Vì sao report cần bHasTerminalSnapshot thay vì dùng vector zero?
6. Clearing thành công có biến Timeout thành Arrived không?
7. Vì sao dùng snapshot vector đích thay Target Actor trong fixture?
8. Chưa chạy Unreal thì có thể tuyên bố điều gì và phải giữ điều gì là NOT RUN?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Idle chỉ là trạng thái path following hiện tại; có thể sau hủy hoặc fail. Arrival cần callback đúng lần và cổng hình học.
2. Không có các pin đó trên node được chọn. Không được mô tả đặt một pin không tồn tại; cần công cụ/thiết kế khác khi sản phẩm yêu cầu chúng.
3. Để callback rất sớm đã gặp đầy đủ identity và state. Đăng ký sau callback có thể làm kết quả thật bị bỏ hoặc bị state phía caller ghi đè.
4. Sau cổng context/snapshot hợp lệ, ObservationGap được ưu tiên trước arrival. NativeResult vẫn là Success vì đã nhận thật, nhưng không đủ bằng chứng theo policy của lab.
5. Zero có thể là vị trí hợp lệ gần marker CLOSE. Không có snapshot phải được thể hiện bằng cờ và NOT CAPTURED, tránh coi số mặc định là arrival.
6. Không. Nó xác nhận dừng theo quan sát của cửa sổ dọn; Outcome cũ và ClearResult là hai trường khác nhau.
7. Để cố định điều được hỏi tại lúc nhận và loại bài toán goal di động. Không thay vị trí đích giữa chừng rồi ghép dữ liệu của hai hợp đồng.
8. Có thể mô tả graph, dữ liệu và kiểm logic bằng ví dụ tính tay. Các ca chuyển động, callback thứ tự thực, collision và stop runtime phải NOT RUN cho tới khi có bằng chứng tương ứng.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi đúng xử lý yêu cầu di chuyển trong bảo tàng ảo.
- [ ] SceneRevision, capsule, agent, NavMesh và bBlockerCase được ghi riêng.
- [ ] Marker/registry đúng bốn ID, không nhầm floor marker với tâm capsule.
- [ ] Chỉ Desk chấp nhận lượt; mỗi Ticket thực thi AI MoveTo đúng một lần và không tái sử dụng.
- [ ] Cổng identity so Ticket cùng serial, không chỉ dùng bộ đếm.
- [ ] State và Active đăng ký trước Start; sau Start không ép state.
- [ ] Tick không phát MoveTo, không tạo lại sample cho mốc đã bỏ lỡ.
- [ ] Gap, no-progress và timeout có reason đúng lớp.
- [ ] Kết thúc đóng trước stop và chỉ một SUMMARY mỗi serial.
- [ ] NativeResult, NativeStatus và Outcome không bị gộp.
- [ ] Clear xác nhận ở hai sample riêng, có hạn dừng và đường Error.
- [ ] Mất ownership không dừng controller mới hoặc tự giành lại Pawn.
- [ ] UI không giữ nội dung cũ cho lần fail; LastReport có serial riêng.
- [ ] Ca chưa chạy giữ NOT RUN; dữ liệu dựng không được gọi là log engine.
- [ ] Sáu cổng bàn giao có hồ sơ đúng revision/serial, không dùng ảnh đơn lẻ thay trace vòng đời.
- [ ] Hủy Ticket và đóng callback không được ghi là native đã dừng nếu chưa có CLEAR phù hợp.

## 15. Tài liệu tham khảo

- [Basic Navigation — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/basic-navigation-in-unreal-engine?application_version=5.6): dựng và quan sát navigation trong level; không dùng màu hiển thị thay bằng chứng chuyển động.
- [AI MoveTo — Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/AIMoveTo): đối chiếu đúng pin và hai nhánh của node đã chọn; trang không ghim phiên bản hiện hiển thị 5.9.
- [CreateMoveToProxyObject — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/Blueprint/UAIBlueprintHelperLibrary/CreateMoveToProxyObject?application_version=5.5): đối chiếu API proxy của Blueprint node, không coi serial của lab là request id native.
- [EPathFollowingResult::Type — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/Navigation/EPathFollowingResult__Type?application_version=5.5): phân biệt các mã kết thúc, tránh diễn giải quá mức.
- [AAIController::StopMovement — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/AAIController/StopMovement?application_version=5.5): thao tác dừng move trên Controller thuộc quyền.
- [UMovementComponent::StopMovementImmediately — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UMovementComponent/StopMovementImmediately?application_version=5.5): phân biệt xử lý vận tốc component với lifecycle yêu cầu.
- [Get Move Status — Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/Navigation/GetMoveStatus): đọc trạng thái path following, không suy ra kết quả giới thiệu; trang không ghim phiên bản hiện hiển thị 5.9.
