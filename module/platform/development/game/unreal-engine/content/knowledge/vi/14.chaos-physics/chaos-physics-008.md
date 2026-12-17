# Xây câu đố cân bằng hoặc kéo vật thể và kiểm tra tình huống vật lý mất ổn định

> **Trọng tâm:** Biến một chuyển động vật lý thành câu đố cần nhiều hơn việc thấy chiếc khay nằm ngang. Phải xác định ai được điều khiển vật thể, đầu vào nào được chấp nhận, khoảng thời gian nào đủ để kết luận và điều gì xảy ra khi mô phỏng hoặc phép quan sát không còn hợp lệ.
>
> **Nguyên tắc cốt lõi:** Không để mã trò chơi vừa ép tư thế vừa yêu cầu Chaos quyết định chuyển động của cùng một body. Tách cấu hình lượt, mô phỏng, quan sát và quyết định thắng; khi dữ liệu thiếu hoặc sai, không biến thiếu bằng chứng thành “đã cân bằng”.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển ý tưởng “đặt hai khối cho cân” thành một hợp đồng có vùng hợp lệ, tốc độ, góc nghiêng và thời gian giữ.
- Tổ chức Blueprint đầu-cuối với lệnh ở Pre Physics, đọc kết quả ở Post Physics và giao diện không tự thay đổi body.
- Tạo khay trưng bày ảo có một bậc tự do quay nhỏ, cùng hai khối màu có khối lượng và collision được kiểm kê.
- Phân biệt tình huống chưa giải được câu đố, mất hiệu lực kỹ thuật và thiếu chất lượng quan sát.
- Thiết kế reset bằng instance mới, ngăn kết quả của lượt cũ đi vào lượt mới.
- Ghi kế hoạch nghiệm thu, Expected/Observed và giới hạn xác nhận thay vì tự điền kết quả chạy.

Bài chọn nhánh **câu đố cân bằng** của đề, không triển khai kéo bằng chuột. Bối cảnh là bàn trưng bày tương tác trong bảo tàng ảo: hai khối xốp màu được bố trí trước, sau đó thả mô phỏng nhẹ trên khay. Đây chỉ là cấu hình phần mềm trong trò chơi, không phải thiết kế hoặc xác nhận cơ cấu ngoài đời.

Tài liệu là đặc tả Blueprint có thể dựng lại. **Chưa biên dịch hoặc chạy Unreal Editor, PIE hay bản đóng gói**. Mọi ca thực nghiệm ở đây bắt đầu bằng NOT RUN. Các con số cấu hình, dung sai và mốc thời gian là lựa chọn của bài thực hành, không phải bảo đảm chung của Chaos.

## 1. Bối cảnh và đầu ra: câu đố nhỏ, hợp đồng rõ

Người chơi chọn một trong bốn kế hoạch: khối A ở trái hoặc phải, khối B ở trái hoặc phải. Hai khối có cùng khối lượng. Kế hoạch được hiển thị bằng chữ và các dấu vị trí không collision. Khi bấm bắt đầu, hệ thống tạo đúng hai khối, kiểm tra đầu vào, bật mô phỏng và quan sát hữu hạn. Muốn đổi kế hoạch sau đó phải đặt lại lượt.

Điều kiện thắng không phải “tổng bên trái bằng tổng bên phải” tính trên dữ liệu kế hoạch. Nó là một mệnh đề trên **snapshot được đọc từ body trong lượt hiện tại**:

1. Hai khối vẫn tồn tại, đang mô phỏng và nằm trong vùng tâm cho phép của khay.
2. Tâm một khối ở bên trái, tâm khối kia ở bên phải theo hệ tọa độ hiện tại của khay.
3. Khay gần ngang, trục khớp và điểm neo vẫn trong dung sai của fixture.
4. Vận tốc tuyến tính và vận tốc góc được đọc đều dưới các ngưỡng đã công bố.
5. Các điều kiện trên duy trì qua một chuỗi mẫu đủ dày trong ít nhất 1,2 giây thời gian game không gián đoạn.

Một kế hoạch đối xứng là **ứng viên hợp lý**, không phải đáp án runtime đã được chứng minh. Nếu asset sai tâm, có body khác chạm vào khay hoặc solver khác điều kiện, kế hoạch ấy có thể không đạt hợp đồng.

### 1.1. Những thứ phải bàn giao

| Thành phần | Nội dung cần có |
|---|---|
| Map riêng | Một bàn trưng bày, camera cố định, không Pawn va vào fixture |
| Asset | Khay, khối, neo, Physical Material với kích thước/collision được audit |
| BP_BalanceHost | Nhận input, giữ Generation, tạo/hủy lượt, xuất UI và hồ sơ |
| BP_BalancePuzzle | Sở hữu khay, khớp, hai khối và bộ đánh giá snapshot |
| BP_BalanceBlock | Một StaticMeshComponent làm root, cấu hình body đơn |
| WBP_BalancePanel | Bốn kế hoạch, Start, Reset và bảng trạng thái |
| Hồ sơ nghiệm thu | Dữ kiện, Expected, Observed, kết quả, version và sai khác |

Giữ một instance host và một instance puzzle. Không đưa multiplayer, replication, skeletal mesh, phá vỡ, lực liên tục, mouse drag hoặc tối ưu cho hàng trăm body vào bài này. Số lượng nhỏ giúp lần theo quyền sở hữu và bằng chứng.

### 1.2. Ba loại kết luận không được nhập chung

- **Solved:** bộ đánh giá đã thấy chuỗi mẫu đạt đúng hợp đồng trò chơi.
- **NotSolved:** hết cửa sổ quan sát mà chưa đủ điều kiện; không tự đồng nghĩa solver lỗi.
- **Invalid hoặc Inconclusive:** đầu vào/body không hợp lệ hoặc quan sát bị thiếu; không được trình bày như một thất bại kỹ năng của người chơi.

Ví dụ một khối bị xóa bởi công cụ debug phải dẫn đến InvalidMissingBody. Không được để Get Velocity mặc định trả zero rồi dùng zero ấy như bằng chứng đang đứng yên.

## 2. Mô hình tư duy: tách cấu hình, body và luật

Khi Planning, người chơi chọn dữ liệu Left/Right. Khi Running, chỉ Chaos quyết định chuyển động; không ép transform để khối ở đúng chỗ. Widget chỉ trình bày snapshot, không giữ tham chiếu body.

[SetSimulatePhysics, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetSimulatePhysics?application_version=5.5) lưu ý simulation trên body đơn có thể detach component, còn tắt không tự reattach. Vì vậy đọc TrayMesh trực tiếp và reset bằng instance mới.

Constraint giữ quan hệ có dung sai, không hứa hết rung. Các ngưỡng thắng là luật trò chơi có revision, không phải định luật vật lý. Giá trị UI được làm mượt không được đưa ngược vào bộ chấm.

## 3. Luồng đầu-cuối và quyền sở hữu

```mermaid
flowchart TD
    A[Host tạo Generation mới] --> B[Puzzle kiểm tra fixture]
    B -->|Sai| C[Invalid và khóa Start]
    B -->|Đúng| D[Planning chọn Left Right]
    D --> E[Start được xếp hàng]
    E --> F[PrePhysics khóa kế hoạch]
    F --> G[Tạo đúng hai khối]
    G --> H[Cấu hình collision mass và transform]
    H -->|Sai| C
    H -->|Đúng| I[Bật simulation và nối constraint]
    I --> J[PostPhysics đọc snapshot mới]
    J -->|Body hoặc frame sai| C
    J -->|Khoảng mẫu thiếu| K[Xóa thời gian giữ và ghi gap]
    K --> L[Tiếp tục trong thời hạn]
    J -->|Mẫu hợp lệ chưa đạt| M[Xóa thời gian giữ]
    M --> L
    J -->|Mẫu hợp lệ đạt| N[Cộng thời gian liên tục]
    N -->|Đủ 1.2 giây| O[Solved tại mốc ghi nhận]
    N -->|Chưa đủ| L
    L -->|Chưa hết 12 giây| J
    L -->|Hết| P[NotSolved hoặc InconclusiveSampling]
    C --> Q[Reset xếp hàng]
    O --> Q
    P --> Q
    Q --> R[Retire lượt cũ và hủy body]
    R --> A
```

Lệnh người dùng đi qua host; host không đọc body mỗi lần nút được vẽ lại. Puzzle giữ dữ liệu mới nhất, trả một struct báo cáo bằng giá trị. Widget nhận struct rồi đặt chữ. Không bind Text mỗi frame vào getter vật lý.

| Vai trò | Được làm | Không được làm |
|---|---|---|
| Host, Pre Physics | Nhận lệnh đã xếp hàng, tạo/reset puzzle, gọi Start | Tự chấm thắng từ kế hoạch |
| Puzzle, Post Physics | Đọc component, tính gate, cập nhật báo cáo | Ép transform body đang chạy |
| Block | Giữ body và cấu hình được giao | Tự kéo về slot sau khi release |
| Widget | Phát yêu cầu bằng dispatcher, trình bày snapshot | Giữ quyền sở hữu body hoặc tự thay simulation |
| Log | Lưu Generation, sample, lý do và giá trị | Biến dòng Expected thành Observed |

[Actor Ticking, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6) phân biệt các tick group; Post Physics đọc dữ liệu sau phần mô phỏng của frame. Điều đó giúp tránh đọc trước cập nhật, nhưng không biến Blueprint Tick thành callback của từng substep. Mẫu của bài là mẫu game-frame, không phải toàn bộ lịch sử contact bên trong solver.

## 4. Sản phẩm mẫu: câu đố khay trưng bày đầu-cuối

**Đầu vào cố định:** một host, một puzzle, khay 4 kg và hai khối 1 kg theo mục 4; bốn kế hoạch LR/RL/LL/RR chỉ xác định vị trí trước release. **Đầu ra cần dựng:** map cùng ba Blueprint, widget và hồ sơ P01–P12 ở mục 1.1. Các graph ở mục 6–9 thuộc cùng một sản phẩm, không phải những snippet độc lập cho cảnh khác nhau.

Người nhận đi qua chuỗi audit asset → dựng component/biến → nối input và ownership → tạo Generation → chọn kế hoạch → release trong Pre Physics → đọc ở Post Physics → chấm chuỗi mẫu → bàn giao report hoặc reset. Mỗi điểm dừng phải giữ lý do: thiếu body là Invalid, timeout có gap là Inconclusive, còn kế hoạch chưa được chạy vẫn là NOT RUN.

| Quyết định thiết kế | Vì sao chọn cho sản phẩm này? | Đánh đổi và cách đối chiếu |
|---|---|---|
| Đặt trước hai khối, không kéo khi đang chạy | Tách lựa chọn của người chơi khỏi quyền điều khiển rigid body của Chaos | Ít cách chơi hơn nhưng P05 kiểm được một Start chỉ tạo một cặp body |
| Chấm snapshot thực thay vì cộng mass theo kế hoạch | Kế hoạch không biết khối đã trượt, mất reference hay rời khay | Phải kiểm vị trí, mass, frame và sáu speed; P07/P08 phân biệt thiếu dữ liệu với đứng yên |
| Hai tick group có vai trò riêng | Lệnh và readout nằm ở hai phía của phần physics frame | Chỉ là mẫu game-frame, không quan sát mọi substep; P09 giữ giới hạn chất lượng lấy mẫu |
| Giữ theo chuỗi, không cộng dồn mẫu rời | Một khoảng không đạt hoặc thiếu quan sát không được nhận công như đang cân bằng | Cần PreviousCandidate và delta hợp lệ; giải thích reset tiến độ rõ trên UI |
| Reset bằng instance mới và Generation | Tách ownership của lượt cũ khỏi lượt mới, không phải đoán cách phục hồi mọi trạng thái body | Phải hủy đúng reference và chặn report cũ; P06/P11 kiểm hai đường này |

**Ngoại lệ cần lần theo:** sau khi Start hợp lệ, nếu Block A bị xóa thì không có một số đo vận tốc mới cho A. Đường xử lý tạo sample Invalid/MissingBody và trình bày N/A; không lấy zero hoặc sample cũ để duy trì tiến độ. Khi Reset, report cũ được lưu có nhãn lịch sử, còn Generation mới bắt đầu với chưa có quan sát runtime. Cùng một giao diện vì thế phải phân biệt dữ liệu hiện hành, dữ liệu thiếu và lịch sử.

### 4.1. Hệ tọa độ và giả định nền

Dùng centimeter cho chiều dài trong level, kilogram cho mass và degree cho góc. Map có trọng lực theo -Z với thiết lập mặc định dự án được ghi lại, Time Dilation=1, không pause khi lấy mẫu. Không bật hoặc tắt async physics/substepping giữa các ca mà vẫn gọi đó là cùng baseline.

Puzzle đặt tại Location=(0,0,0), Rotation=(0,0,0), Scale=(1,1,1). Không parent puzzle vào Actor chuyển động. Bài không hỗ trợ non-uniform scale ở Actor; asset có kích thước được bake, component scale đều 1.

Quy ước:

- Base X: từ bên trái sang bên phải của khay.
- Base Y: dọc trục mà khay được phép quay.
- Base Z: hướng lên của phòng.
- Left có X âm, Right có X dương.
- Góc dương do phép tính của bài là đầu +X của tray cao hơn đầu -X; không suy dấu từ tên Roll/Pitch trên UI.

### 4.2. Kích thước và các điểm cố định

| Đối tượng | Tâm khi nghỉ, theo gốc puzzle | Kích thước đầy đủ | Body |
|---|---|---|---|
| AnchorMesh | (0,0,100) | (8,8,8) | Không mô phỏng, neo cố định |
| TrayMesh | (0,0,78) | (140,70,4) | Mô phỏng khi bắt đầu |
| Hinge | (0,0,100) | Component constraint | Nối AnchorMesh với TrayMesh |
| Block A | X chọn ±35, Y=-14, Z=86.5 | (12,12,12) | Mô phỏng khi bắt đầu |
| Block B | X chọn ±35, Y=+14, Z=86.5 | (12,12,12) | Mô phỏng khi bắt đầu |
| CatchDesk | (0,0,45) | (200,120,6) | WorldStatic, bắt vật rời khay |

Các vị trí khối theo bảng chỉ đúng khi tray ngang. Trong graph vẫn tạo vị trí bằng Transform Location của TrayMesh từ local (±35,±14,8.5), không chép lại world Z ở nhiều nơi. Mặt trên tray là local Z=2; khối nửa cao 6 nên có khe khởi tạo 0,5 cm. Hai khối cùng bên vẫn khác Y, không chồng thể tích ban đầu.

Điểm khớp nằm cao hơn tâm tray 22 cm. Đây là fixture treo ảo có tâm khay bên dưới trục, không phải một tấm đặt lên mép nhọn. Có thể dùng một đường trang trí không collision để người chơi nhìn thấy ý tưởng treo; hình trang trí không tham gia quyết định thắng.

### 4.3. Asset và collision phải khớp hợp đồng

Tạo SM_BalanceTray và SM_FoamBlock từ hình hộp có kích thước được bake; pivot tại tâm hình. Mỗi mesh có đúng một simple box bao hình, không thêm convex dư hoặc collision phức tạp làm simple. Kiểm tra overlay collision trong Static Mesh Editor và lưu ảnh gắn revision asset.

Tray và block dùng Collision Enabled=Query and Physics, Object Type=PhysicsBody, Block PhysicsBody và WorldStatic. Bỏ tác động của Pawn bằng map không có Pawn trong khu vực; không thay profile của project toàn cục chỉ để phục vụ bài. AnchorMesh dùng Query and Physics để có body neo, Object Type=WorldStatic, không simulate và phản hồi Ignore với mọi channel; nó không tạo contact với fixture. Đây là component được chỉ rõ cho constraint, không dùng tên trống để vô tình nối vào world.

CatchDesk là một StaticMeshComponent WorldStatic không simulate. Nó ở đủ thấp để không chạm tray trong phạm vi góc ±10 độ. Nếu khối rơi xuống desk và nằm yên, bộ chấm vẫn không được chấp nhận vì tâm khối không còn trong vùng local của tray.

Physical Material PM_BalanceFoam có friction=0,6, restitution=0; hai phía dùng cùng vật liệu, quy tắc combine được ghi rõ theo bản engine. Đây là nền ổn định cho bài, không phải dự đoán khoảng trượt chính xác. Không thêm damping rất lớn để che việc khối xuyên hình hoặc constraint sai.

### 4.4. Thiết lập body

| Trường | TrayMesh | Mỗi BlockMesh |
|---|---:|---:|
| Mobility | Movable | Movable |
| Simulate Physics ban đầu | false | false |
| Enable Gravity | true | true |
| Mass Override | 4 kg, bật override | 1 kg, bật override |
| Linear Damping | 0,1 | 0,1 |
| Angular Damping | 1,0 | 1,0 |
| Scale | (1,1,1) | (1,1,1) |
| Weld | Không | Không |
| Vận tốc đặt thủ công trong lượt | Không | Không |

Bảng nêu giá trị yêu cầu. Sau activation phải đọc Is Simulating Physics và Get Mass cho đúng component. Khối lượng đo chưa phù hợp thì trả InvalidMass, không lấy giá trị vừa Set làm bằng chứng Get đã đúng.

Không đặt Center Of Mass Offset tùy ý trong bài. Nếu asset có pivot hoặc tâm collision khác mô tả, sửa asset rồi tạo revision mới; không bù bằng một offset bí mật ở BeginPlay.

### 4.5. Constraint một trục

Theo [Physics Constraint Component User Guide, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-constraint-component-user-guide-in-unreal-engine?application_version=5.6), cần chỉ rõ component nối, vị trí constraint và hướng tương ứng các giới hạn. Bài dùng Hinge ở pivot đã công bố, với local X của constraint song song Base Y: đặt relative rotation Yaw=90°, Pitch=0°, Roll=0°, rồi kiểm trục hiển thị thay vì tin mỗi con số.

- Linear X/Y/Z Motion: Locked.
- Twist Motion: Limited, góc 10°; Swing 1 và Swing 2: Locked.
- Linear/Angular motor: tắt.
- Linear/Angular breakable: tắt.
- Soft limit: tắt ở baseline.
- Disable Collision giữa hai body nối: bật; Anchor đã Ignore các kênh contact.
- Không tự thay projection, mass conditioning hay shock propagation trong lúc thử; ghi các mục nâng cao giữ mặc định của bản engine.

Kiểm hình gizmo: trục twist local X phải dọc Base Y, không dọc chiều trái/phải Base X. Hướng quay được phép làm một đầu tray nâng lên và đầu kia hạ xuống. Nếu tray xoay như mâm quay, đừng đổi công thức chấm để hợp thức hóa; sửa frame.

Gọi Set Constrained Components với AnchorMesh, BoneName=None, TrayMesh, BoneName=None sau khi cấu hình activation đã đủ. [UPhysicsConstraintComponent, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/PhysicsEngine/UPhysicsConstraintComponent?application_version=5.5) mô tả hàm này nối component trực tiếp và cập nhật frame theo vị trí hiện tại. Vì thế binding phải thực hiện khi tray còn đúng tư thế nền, không đợi nó đã trôi rồi mới gọi mỗi Tick.

## 5. Dữ liệu, trạng thái và hợp đồng hàm

### 5.1. Enum và struct

Tạo các Enum sau, không dùng chuỗi tự do cho nhánh logic:

```text
EPlanSide = Unset, Left, Right
EPuzzleState = Planning, Preparing, Running, Solved,
               NotSolved, Inconclusive, Invalid, Retired
ECommand = None, PlanLR, PlanRL, PlanLL, PlanRR, Start, Reset
EEndReason = None, HoldSatisfied, WindowExpired, SamplingGap,
             MissingBody, InvalidFixture, InvalidMass,
             UnexpectedSimulation, PivotDrift, AxisDrift,
             EscapedBounds, ExcessMotion, LogCapacity, Retired
```

Có thể hiển thị tiếng Việt khác tên Enum, nhưng giữ mapping một chiều. Ví dụ NotSolved + WindowExpired thành “Chưa đạt trong lượt này”; Inconclusive + SamplingGap thành “Chưa đủ chất lượng lấy mẫu, hãy thử lại”. Không viết cả hai là “Vật lý hỏng”.

Struct FBalanceSample:

| Field | Kiểu | Nguồn |
|---|---|---|
| Generation, SampleId | Integer | Host/lượt và bộ đếm |
| GameTime, DeltaSample | Float | Get Game Time in Seconds và mẫu trước |
| TrayWorld, BlockAWorld, BlockBWorld | Transform | Component tương ứng |
| LocalA, LocalB | Vector | Inverse Transform Location của TrayWorld |
| TrayTiltDeg, AxisAgreement, PivotErrorCm | Float | Tính từ transform snapshot |
| TraySpeed, ASpeed, BSpeed | Float | Độ dài Get Physics Linear Velocity |
| TrayAngular, AAngular, BAngular | Float | Độ dài Get Physics Angular Velocity in Degrees |
| TrayMass, AMass, BMass | Float | Get Mass |
| bBodiesValid, bGeometryValid, bGoodTime | Boolean | Các gate riêng |
| bInside, bOppositeSides, bSlow, bNearLevel | Boolean | Luật trò chơi |
| bCandidate, StableSeconds | Boolean, Float | Kết quả mẫu và chuỗi giữ |
| State, Reason | Enum | Trạng thái sau xử lý mẫu |

Một snapshot giữ cả transform và vận tốc dùng để chấm. Không đọc lại Get World Location lúc cập nhật widget rồi trộn với góc từ frame trước. Struct là dữ liệu giá trị; nó không chứa tham chiếu Actor để widget dereference về sau.

### 5.2. Biến trên Host

```text
Generation: Integer = 0
CurrentPuzzle: BP_BalancePuzzle reference = None
PendingCommand: ECommand = None
SelectedA: EPlanSide = Left
SelectedB: EPlanSide = Right
Panel: WBP_BalancePanel reference = None
LastPublished: FBalanceSample
bHostReady: Boolean = false
SpawnTransform: Transform = identity
```

Host không tick khi pause. Class Defaults đặt Tick Group=Pre Physics, Tick Interval=0, Start with Tick Enabled=true. Giữ Auto Receive Input=Disabled; BeginPlay gọi Enable Input với PlayerController cục bộ đã kiểm hợp lệ. Map chỉ có một người dùng và một host.

Widget có dispatcher RequestCommand(ECommand). Các nút chỉ gọi dispatcher. Host bind đúng một lần khi tạo Panel. Input bàn phím cũng gọi cùng QueueCommand, không có đường tắt gọi Start trực tiếp.

### 5.3. Biến trên Puzzle

```text
Generation: Integer, Expose on Spawn
OwnerHost: BP_BalanceHost reference, Expose on Spawn
State: EPuzzleState = Planning
PlanA, PlanB: EPlanSide
BlockA, BlockB: BP_BalanceBlock reference
SampleId: Integer = 0
bHavePreviousTime: Boolean = false
PreviousTime: Float = 0
StartTime: Float = 0
StableSeconds: Float = 0
GoodIntervals, GapIntervals: Integer = 0
LatestSample: FBalanceSample
LastLogTime: Float = 0
LogRows: Array of String, tối đa 96 hàng
bPublishedTerminal: Boolean = false
```

Các ngưỡng cấu hình là biến thường có giá trị mặc định dưới đây. Không cho UI của người chơi sửa chúng trong lượt:

| Tên | Giá trị | Ý nghĩa |
|---|---:|---|
| MaxRunSeconds | 12,0 s | Cửa sổ đánh giá tối đa |
| HoldRequired | 1,2 s | Chuỗi mẫu liên tiếp đạt luật |
| MaxSampleGap | 0,05 s | Khoảng mẫu lớn hơn bị coi thiếu quan sát |
| MaxTilt | 2,0° | Độ nghiêng để được tính tiến độ |
| MaxTrayLinear | 3,0 cm/s | Tốc độ tịnh tiến cho tray |
| MaxBlockLinear | 3,0 cm/s | Tốc độ mỗi khối |
| MaxTrayAngular | 3,0°/s | Tốc độ góc tray |
| MaxBlockAngular | 10,0°/s | Tốc độ góc mỗi khối |
| MaxPivotError | 1,5 cm | Khoảng sai khác điểm nối |
| MinAxisAgreement | 0,995 | Độ song song trục tray Y với Base Y |
| FailLinearSpeed | 250 cm/s | Cổng dừng kỹ thuật của fixture chậm |
| FailAngularSpeed | 180°/s | Cổng dừng kỹ thuật của fixture chậm |
| MassTolerance | 0,02 kg | Dung sai đọc khối lượng |
| LogInterval | 0,25 s | Tối đa bốn log định kỳ mỗi giây |

FailLinearSpeed và FailAngularSpeed là giới hạn vận hành của mẫu này. Chúng không định nghĩa “nguy hiểm” ngoài đời và không phải kiểm thử của một vật thể thực. Vượt chúng trả Invalid + ExcessMotion để người dựng điều tra, không tự tăng damping rồi tiếp tục tính thắng.

### 5.4. Giao diện hàm

Các hàm QueueCommand, NewGeneration, ConfigurePlan, PrepareAndStart, CaptureAndEvaluate, MakeTerminal, Retire, PublishReport và AppendLog được tạo trong Blueprint theo recipe ở mục 6–9. Đây không phải tên API sẵn có; các node engine được chỉ rõ bên trong từng bước.

## 6. Dựng các Blueprint và giao diện

### 6.1. BP_BalanceBlock: root là body

Tạo Actor Blueprint BP_BalanceBlock. Xóa DefaultSceneRoot bằng cách đưa StaticMeshComponent tên BlockMesh làm root. Chọn SM_FoamBlock, scale 1, mobility Movable, Simulate Physics=false, Collision Enabled=No Collision khi sinh. Không tick Actor.

Expose on Spawn BlockId (Name A hoặc B) và Generation (Integer). Không viết BeginPlay tự bật simulation. Tạo hàm ConfigureBody với các bước:

1. Kiểm BlockMesh và Static Mesh hợp lệ; nếu sai trả Success=false, Error=MissingMesh.
2. Set Collision Enabled=Query and Physics; gán profile/response đúng bảng fixture.
3. Set Phys Material Override=PM_BalanceFoam.
4. Set Mass Override in Kg, BoneName=None, Mass=1, Override Mass=true.
5. Set Enable Gravity=true; Set Linear Damping=0,1; Set Angular Damping=1,0.
6. Xác nhận Is Simulating Physics=false trước release. Nếu đã true bất ngờ, không cố kéo về slot; trả UnexpectedSimulation.
7. Trả Success=true. Giá trị mass sẽ được gate lại bằng getter sau activation.

Không đặt vận tốc định kỳ và không tự canh vị trí trong Block Tick. Block không biết luật thắng; nó chỉ cung cấp component cho Puzzle đọc.

Màu A/B phải có chữ hoặc biểu tượng khác nhau bên cạnh, không chỉ phân biệt màu sắc. Dùng material hiển thị riêng, không vì đổi màu mà vô tình đổi Physical Material của collision.

### 6.2. BP_BalancePuzzle: component tree

```text
BP_BalancePuzzle
└─ BaseRoot (SceneComponent, đứng yên)
   ├─ AnchorMesh (StaticMeshComponent, body neo, không simulate)
   ├─ TrayMesh (StaticMeshComponent, chưa simulate)
   ├─ Hinge (PhysicsConstraintComponent)
   ├─ GhostA (StaticMeshComponent, No Collision)
   ├─ GhostB (StaticMeshComponent, No Collision)
   └─ CatchDesk (StaticMeshComponent, WorldStatic)
```

Đặt các relative transform theo mục 4. AnchorMesh Mobility=Static, Query and Physics, mọi response Ignore. Ghost dùng cùng kích thước khối nhưng material bán trong suốt và không body mô phỏng. Chúng chỉ hiện khi Planning, được ẩn trước release. Đừng dùng Ghost làm body thật rồi đổi mục đích giữa lượt, vì sẽ làm bằng chứng danh tính khó theo dõi.

Tick Group của Puzzle=Post Physics, Tick Interval=0, Start with Tick Enabled=true, Tick Even When Paused=false. Tick chỉ làm việc khi State=Running; những trạng thái khác return ngay. Bật/tắt Tick hoàn toàn là tối ưu tùy chọn, không cần để đạt logic; nếu bật lại khi reset phải kiểm đường ấy, nên mẫu giữ return theo State.

Hinge chưa bind body ở lúc Planning. Cấu hình limits trong Details, không bật drive. Giữ component Hinge ở vị trí nền; khi TrayMesh detach do simulate, các phép đọc tray dùng TrayMesh, còn BaseRoot và AnchorMesh vẫn đứng yên.

### 6.3. Preflight trên Puzzle

BeginPlay của Puzzle chỉ kiểm cấu hình tĩnh và báo Host. Không sinh Block ở đây. Bắt buộc:

- Generation>0, OwnerHost hợp lệ và OwnerHost.CurrentPuzzle đã được gắn trước lúc dùng báo cáo; nếu thứ tự Spawn gây báo sớm, Host đọc State sau Spawn thay vì dựa vào callback BeginPlay.
- Actor transform identity theo hợp đồng; component scale 1; TrayMesh không simulate.
- Các asset đúng kích thước, simple collision đã audit và revision được ghi trong hồ sơ.
- Neo/tray/constraint có đúng tên, world vị trí và hướng nền.
- Không có khối mô phỏng cũ trong vùng; đây là kiểm map và ownership, không quét rồi tự xóa Actor lạ.
- Giá trị ngưỡng dương, HoldRequired<MaxRunSeconds, LogInterval>0, MaxSampleGap>0.

Những mục asset audit không có getter Blueprint thuận tiện vẫn là cổng triển khai phải ghi bằng chứng. Không tạo một bool luôn true tên bAssetAudited rồi gọi đó là kiểm tự động; Host UI có thể hiển thị “cần audit asset” và khóa bản phát hành demo cho tới khi người dựng xác nhận ở hồ sơ.

Nếu preflight sai, State=Invalid, Reason=InvalidFixture, StableSeconds=0 và hiển thị lỗi cụ thể. Không âm thầm sửa scale hoặc dịch constraint của bản đang đo.

### 6.4. WBP_BalancePanel

Root Canvas chứa Border nhận input và các control sau:

- Bốn Button kế hoạch: “A trái, B phải”, “A phải, B trái”, “Cả hai trái”, “Cả hai phải”.
- StartButton, ResetButton.
- Text State, Plan, Reason, Generation, Sample.
- Text Tilt, Speed, StableTime, DataQuality.
- ProgressBar cho StableSeconds/HoldRequired đã clamp 0..1.
- Dòng chú thích “Kết quả là tại mốc ghi nhận; reset để thử kế hoạch mới”.

Button kế hoạch phát Enum tương ứng. Start chỉ được Enabled khi Host có Puzzle Planning và hai Side khác Unset. Reset Enabled khi host sẵn sàng và không đang xử lý reset. Không dùng Enabled làm gate duy nhất: QueueCommand và PrepareAndStart vẫn phải tự kiểm state khi gọi.

Host tạo widget bằng Create Widget với PlayerController hợp lệ, Add to Viewport, Show Mouse Cursor=true, Set Input Mode Game and UI. Các nút nhận chuột; input bàn phím là lựa chọn phụ. Không dùng input chuột ngoài UI để tác động body trong bài này.

### 6.5. Host: đăng ký và định tuyến input

BeginPlay Host:

```text
Get Player Controller (index 0)
  -> Is Valid?
     false: bHostReady=false; ghi lỗi; return
Create Widget WBP_BalancePanel (Owning Player=controller)
  -> Is Valid?
     false: bHostReady=false; ghi lỗi; return
Bind RequestCommand -> Host.QueueCommand
Add to Viewport
Enable Input(controller)
Show Mouse Cursor=true
Set Input Mode Game and UI
bHostReady=true
NewGeneration()
```

Các phím 1,2,3,4 phát PlanLR,PlanRL,PlanLL,PlanRR; Space phát Start; R phát Reset. Không dùng key repeat cho Start hoặc Reset. Nếu UI đang focus làm phím không tới Actor, nút vẫn là đường chính; không giải quyết bằng cách thêm một Actor input thứ hai.

QueueCommand từ chối khi bHostReady=false. Reset có ưu tiên cao nhất: gán PendingCommand=Reset và không để một Start tới sau ghi đè. Nếu đã có PendingCommand khác None, từ chối lệnh mới với thông báo Busy, không xếp hàng vô hạn.

Host Event Tick, ở Pre Physics, lấy bản sao PendingCommand rồi đặt PendingCommand=None trước khi xử lý. Đây là cách “consume một lần”. Một sự kiện UI gọi trong lúc xử lý sẽ trở thành lệnh của frame sau, không bị thực thi lồng trong hàm đang chạy.

Với lệnh kế hoạch, kiểm CurrentPuzzle hợp lệ và State=Planning rồi cập nhật SelectedA/B, gọi ConfigurePlan. Với Start, gọi PrepareAndStart đúng một lần theo gate. Với Reset, gọi NewGeneration; không xử lý thêm lệnh nào cùng Tick.

## 7. Bắt đầu lượt: đặt trước rồi để mô phỏng quyết định

### 7.1. ConfigurePlan chỉ vẽ dự định

Mapping kế hoạch:

| Lệnh | PlanA | PlanB |
|---|---|---|
| PlanLR | Left | Right |
| PlanRL | Right | Left |
| PlanLL | Left | Left |
| PlanRR | Right | Right |

Chuyển Side thành X bằng Select Float: Left=-35, Right=35; Unset không có vị trí hợp lệ. GhostA ở local (XA,-14,8.5) so với tray nền; GhostB ở (XB,+14,8.5). Transform Location qua TrayMesh để đặt GhostWorldLocation. Cả hai ghost không collision, chỉ hiện khi Planning.

Không đánh dấu “đúng” bằng dấu tích trên kế hoạch LR/RL. UI chỉ nói “dự kiến đối xứng”. Kết quả cần được quan sát sau release.

### 7.2. PrepareAndStart: graph có đường thất bại

Hàm chỉ được Host gọi trong Pre Physics. Logic ở đây mô tả pin và thứ tự, không phải script đã chạy:

```text
PrepareAndStart(SideA, SideB)
  if State != Planning: return RejectedState
  State = Preparing
  StableSeconds = 0
  bHavePreviousTime = false
  SampleId = 0
  GoodIntervals = 0
  GapIntervals = 0
  LogRows.Empty

  if SideA==Unset or SideB==Unset: Invalid(InvalidFixture); return
  if TrayMesh.IsSimulatingPhysics: Invalid(UnexpectedSimulation); return
  if BlockA valid or BlockB valid: Invalid(InvalidFixture); return

  lấy TrayStartTransform một lần
  ASpawn = TransformLocation(TrayStartTransform, (XA,-14,8.5))
  BSpawn = TransformLocation(TrayStartTransform, (XB,+14,8.5))
  SpawnActor BP_BalanceBlock A, rotation=TrayStartRotation, scale 1
  SpawnActor BP_BalanceBlock B, rotation=TrayStartRotation, scale 1
  cấu hình Owner, BlockId, Generation theo lượt hiện tại
  kiểm IsValid(A) và IsValid(B)
  gọi ConfigureBody trên cả hai, kiểm từng Success
  nếu bất kỳ bước sai: Invalid và cleanup khối đã tạo; return

  Ẩn GhostA/GhostB
  cấu hình TrayMesh collision, material, mass override 4, damping
  kiểm transform nền còn đúng
  TrayMesh.SetSimulatePhysics(true)
  A.BlockMesh.SetSimulatePhysics(true)
  B.BlockMesh.SetSimulatePhysics(true)
  Hinge.SetConstrainedComponents(AnchorMesh,None,TrayMesh,None)

  StartTime = GetGameTimeInSeconds
  PreviousTime = StartTime
  bHavePreviousTime = false
  State = Running
  AppendLog("START", kế hoạch và giá trị requested)
```

Spawn Collision Handling Override=Always Spawn chỉ được dùng vì các block được tạo với No Collision rồi được cấu hình trong vùng đã audit không chồng hình. Đây không phải giấy phép bỏ qua vị trí chồng lấn. Nếu asset lớn hơn hợp đồng hoặc tray không ở nền, reject trước activation.

Cả ba lệnh bật simulate và binding khớp nằm trong cùng nhánh game-thread trước phần physics frame đó. Không đặt Delay hoặc timer xen giữa bật tray với nối constraint. Nếu graph của bản engine yêu cầu quy trình tạo physics state khác, ghi rõ sai khác và thử lại trong bản fork fixture; không tuyên bố fixture này đã được xác nhận chạy.

Sau lệnh setters, không tự gán bBodiesValid=true. Mẫu Post Physics đầu tiên sẽ đọc flags, mass, frame và độ hữu hạn. Nếu không đạt, Invalid giữ lý do và dữ liệu thực. Khi Invalid do lỗi chuẩn bị, các block được hủy có kiểm ownership; khi Invalid sau release, không sửa transform để “chữa” cùng lượt.

### 7.3. Tại sao không có chức năng “giữ khay ngang” trong runtime?

Khi câu đố gần thành công, một cám dỗ là đặt rotation=(0,0,0) để người chơi thấy kết quả đẹp. Nếu làm vậy, bộ chấm lại quan sát chính kết quả do code ép và gọi đó là ổn định vật lý. Mẫu không làm điều này.

Khi đạt Solved, chỉ kết thúc **chấm điểm** và giữ báo cáo. Physics có thể tiếp tục chuyển động. UI phải ghi “đạt tại t=...” chứ không hứa hiện tại vẫn đạt sau mọi tương tác. Nếu sản phẩm thật muốn khóa triển lãm sau thắng, đó là một state trình diễn riêng, có nhãn và chính sách rõ, không dùng làm bằng chứng cho lượt vừa qua.

## 8. Đọc một snapshot và chấm đúng khoảng thời gian

### 8.1. Thu dữ liệu trước, quyết định sau

Event Tick trên Puzzle return nếu State khác Running. Khi Running, lấy Now bằng Get Game Time in Seconds rồi gọi CaptureAndEvaluate. Không dùng số frame làm thời gian, không cộng “mỗi mẫu 0,016” vì máy có thể không chạy 60 FPS.

Đầu hàm tạo một FBalanceSample mới với Generation hiện tại, SampleId tăng một. Kiểm Is Valid của BlockA, BlockB và các component trước mọi getter. Nếu thiếu, sample mới có bBodiesValid=false và phần số đo hiển thị N/A; gọi MakeTerminal(Invalid,MissingBody). Không copy sample cũ rồi để số 0 che sự thiếu dữ liệu.

Đọc các giá trị đúng một lần:

```text
TrayWorld  = TrayMesh.GetWorldTransform
BlockAWorld = BlockA.BlockMesh.GetWorldTransform
BlockBWorld = BlockB.BlockMesh.GetWorldTransform

TrayV = TrayMesh.GetPhysicsLinearVelocity(None)
AV = BlockA.BlockMesh.GetPhysicsLinearVelocity(None)
BV = BlockB.BlockMesh.GetPhysicsLinearVelocity(None)

TrayW = TrayMesh.GetPhysicsAngularVelocityInDegrees(None)
AW = BlockA.BlockMesh.GetPhysicsAngularVelocityInDegrees(None)
BW = BlockB.BlockMesh.GetPhysicsAngularVelocityInDegrees(None)

đọc IsSimulatingPhysics và GetMass cho đúng ba component
```

[GetPhysicsLinearVelocity, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetPhysicsLinearVelocity?application_version=5.5) đọc vận tốc một body; BoneName=None dùng cho body root trong mẫu đơn này. Dùng node angular velocity **in degrees**, không trộn ngưỡng độ/giây với node radians. Tên và chữ trên node phải được đối chiếu với API của bản engine đang dùng.

Các getter ở đây nằm trong cùng lượt gọi trên game thread sau physics. Đó là tính nhất quán của snapshot mà bài thiết kế, không phải giao dịch khóa toàn solver hoặc một lời hứa về mọi cấu hình async.

### 8.2. Kiểm dữ liệu hữu hạn và hợp đồng geometry

Trước phép chia hoặc góc, kiểm từng thành phần số đọc được nằm trong miền hữu hạn có giới hạn của fixture. Có thể tạo hàm thuần IsBoundedReal(Value,Limit) bằng hai phép so sánh Value>=-Limit AND Value<=Limit; cả hai phải đúng. Khi Value không phải số hữu hạn, không được coi nhánh kiểm là thành công.

Áp dụng cho thành phần location/velocity với Limit=1.000.000, mass trong (0,10.000], basis vector trong [-1,001;1,001]. Các giới hạn rộng này chỉ phát hiện dữ liệu ngoài hợp đồng; không thay thế ngưỡng tốc độ chậm ở mục 5.

Kiểm các cờ simulation phải true. Kiểm |TrayMass-4|<=0,02, |AMass-1|<=0,02, |BMass-1|<=0,02. Nếu không, InvalidMass hoặc UnexpectedSimulation. Một body đang ngủ vẫn có thể là body đang simulate; không dùng trạng thái nhìn thấy đứng yên để thay cờ này.

Từ TrayWorld trong snapshot, tính:

```text
LocalA = InverseTransformLocation(TrayWorld, BlockAWorld.Location)
LocalB = InverseTransformLocation(TrayWorld, BlockBWorld.Location)

TrayForward = GetForwardVector(TrayWorld.Rotation)
TrayRight   = GetRightVector(TrayWorld.Rotation)
BaseX = (1,0,0)
BaseY = (0,1,0)
BaseUp = (0,0,1)

U = Dot(TrayForward, BaseX)
V = Dot(TrayForward, BaseUp)
TrayTiltDeg = RadiansToDegrees(Atan2(V,U))

AxisAgreement = Abs(Dot(TrayRight,BaseY))
PivotOnTray = TransformLocation(TrayWorld,(0,0,22))
AnchorPoint = BaseRoot.TransformLocation((0,0,100))
PivotErrorCm = VectorLength(PivotOnTray - AnchorPoint)
```

Nếu |U| và |V| đều quá nhỏ, không có góc dùng được theo mặt phẳng đã chọn; InvalidFixture. Fixture chỉ quay nhỏ nên cũng yêu cầu U>0,95. Điều này chặn trường hợp tray bị xoay gần ngược nhưng công thức độ nghiêng bị hiểu sai.

PivotOnTray dùng điểm local cố định của tray đã audit, không dùng location của component Hinge đang thuộc BaseRoot để tự so với chính nó. So HingeWorld với AnchorWorld chỉ có thể chứng minh hai marker cùng đứng yên, không chứng minh body động còn giữ điểm nối.

Nếu PivotErrorCm>1,5 hoặc AxisAgreement<0,995, Invalid với reason tương ứng. Đừng chỉ nhìn angle gần zero: một khay đã rơi thẳng xuống vẫn có thể nằm ngang.

### 8.3. Vùng chơi và luật mẫu đạt

Hai tầng giới hạn được tách riêng:

1. **Vùng còn được quan sát:** mỗi tâm khối có |LocalX|<=100, |LocalY|<=70 và -30<=LocalZ<=40. Ra ngoài vùng này thì kết thúc NotSolved + EscapedBounds; không teleport khối về.
2. **Vùng được tính tiến độ:** mỗi tâm có |LocalX|<=60, |LocalY|<=25 và 6<=LocalZ<=12. Đây là điều kiện vị trí tâm trong hợp đồng trò chơi, không phải phép chứng minh contact hình học hoặc mọi đỉnh cube đều nằm trên mặt.

bOppositeSides đúng nếu (LocalA.X<-15 AND LocalB.X>15) OR (LocalB.X<-15 AND LocalA.X>15). Dải giữa [-15,15] không thuộc bên nào. Việc chọn kế hoạch trái/phải lúc đầu không thay thế phép kiểm vị trí thực này.

bNearLevel = Abs(TrayTiltDeg)<=2.
bSlow yêu cầu độ dài ba vector linear và ba vector angular đều không vượt ngưỡng tương ứng. Dùng Vector Length, không chỉ kiểm một thành phần; một khối có X-speed=0 vẫn có thể rơi theo Z.

Nếu một linear speed>250 hoặc angular speed>180, kết thúc Invalid + ExcessMotion. Đây là cổng điều tra cho fixture chuyển động nhẹ; giữ snapshot gây dừng để biết component nào vượt, không chỉ in chữ “unstable”.

```text
bCandidate =
    bBodiesValid
    AND bGeometryValid
    AND bInside
    AND bOppositeSides
    AND bNearLevel
    AND bSlow
```

Cờ candidate nói về **một mẫu**. Không gọi nó là Solved. Nó cũng không chứng nhận tiếp xúc đã diễn ra trong mọi thời điểm giữa hai frame.

### 8.4. Thời gian giữ liên tục, khoảng trống và sample đầu

Thêm hai biến Puzzle: PreviousCandidate=false và bHavePreviousTime=false lúc Start. Xử lý thời gian theo thứ tự:

```text
if not bHavePreviousTime:
    DeltaSample = 0
    bGoodTime = false
    StableSeconds = 0
    PreviousCandidate = false
    PreviousTime = Now
    bHavePreviousTime = true
else:
    DeltaSample = Now - PreviousTime
    PreviousTime = Now

    bGoodTime = DeltaSample > 0 AND DeltaSample <= MaxSampleGap
    if not bGoodTime:
        GapIntervals += 1
        StableSeconds = 0
        PreviousCandidate = false
    else:
        GoodIntervals += 1
        if bCandidate AND PreviousCandidate:
            StableSeconds += DeltaSample
        else:
            StableSeconds = 0
        PreviousCandidate = bCandidate
```

Sample đầu tiên không chứng minh thời gian giữ trước nó. Sample đạt đầu tiên sau một khoảng mất dữ liệu cũng không được nhận toàn bộ thời gian đã trôi. Cần hai đầu liên tiếp cùng candidate và một delta hợp lệ mới cộng delta.

Nếu đang đạt 0,9 giây rồi một mẫu không đạt, StableSeconds trở về 0; không trừ một lượng nhỏ rồi tiếp tục, vì luật là liên tục. UI có thể giải thích “đang thiết lập lại khoảng giữ” để người chơi hiểu thay vì che reset bằng hiệu ứng.

Khi StableSeconds>=1,2, MakeTerminal(Solved,HoldSatisfied). Nếu chưa đủ, kiểm Now-StartTime>=12:
- GapIntervals=0: NotSolved + WindowExpired.
- GapIntervals>0: Inconclusive + SamplingGap.

Cách phân loại timeout này cố ý thận trọng: dù một vài đoạn tốt, lượt có mất quan sát và không chứng minh được chuỗi thắng thì không đổ lỗi cho người chơi. Nếu đã thu được một chuỗi hợp lệ 1,2 giây sau gap, vẫn có thể Solved; gap cũ không phủ định bằng chứng mới.

World pause hoặc Time Dilation khác 1 nằm ngoài baseline. Khi sản phẩm muốn hỗ trợ pause, cần định nghĩa lại thời gian giữ và reset previous time ở ranh giới pause/resume; không ghép mẫu hai phía khoảng dừng rồi cộng “thời gian đứng yên”.

### 8.5. Thứ tự xử lý trong CaptureAndEvaluate

```text
1. State phải Running.
2. Tạo sample mới, gắn Generation và SampleId.
3. Kiểm reference/component; thiếu -> Invalid, không đọc tiếp.
4. Đọc một bộ transform, velocity, simulation, mass.
5. Kiểm miền số, mass, simulation, trục và pivot.
6. Kiểm ExcessMotion; nếu vi phạm -> Invalid.
7. Kiểm vùng chơi rộng; ra ngoài -> NotSolved/EscapedBounds.
8. Tính bInside, bOppositeSides, bNearLevel, bSlow, bCandidate.
9. Cập nhật thời gian theo hai mẫu và delta.
10. Nếu đủ Hold -> Solved; nếu hết hạn -> timeout phù hợp.
11. Gán LatestSample rồi PublishReport cùng Generation.
12. AppendLog nếu chuyển trạng thái hoặc qua LogInterval.
```

Để không mất sample gây dừng, MakeTerminal nhận sample đang xây làm tham số hoặc được gọi sau khi sample ấy gán LatestSample. Trong Blueprint, chọn một quy ước và dùng nhất quán. Mẫu triển khai thuận tiện: hàm Evaluate trả FBalanceSample + RequestedState + RequestedReason, phần cuối Event Tick gán LatestSample rồi gọi MakeTerminal nếu RequestedState khác Running.

Không gọi MakeTerminal trong một hàm con rồi để nhánh ngoài tiếp tục ghi State=Running. Dây execution phải có return ở đường terminal; thử một ca body bị xóa để bắt lỗi ghi đè này.

## 9. Kết thúc, reset và giới hạn vòng đời

### 9.1. MakeTerminal không sửa body để làm đẹp kết quả

Hàm kiểm bPublishedTerminal; nếu đã true thì return. Gán State/Reason, StableSeconds và report tương ứng, đặt bPublishedTerminal=true, xuất một hàng TERMINAL. Chỉ trả thành công khi Host còn tồn tại và Generation khớp.

Không gọi Set Simulate Physics(false), Set World Transform hoặc Set Velocity ở đây. Physics tiếp tục trong thế giới nhưng bộ chấm đã dừng. Nhờ vậy snapshot thắng không bị thay bằng tư thế do code khóa sau thắng.

Nếu cần ngừng demo để tiết kiệm tài nguyên, người dùng Reset hoặc rời level; quy trình retire sẽ xóa body đúng ownership. Một phiên bản trình diễn có Freeze state phải ghi rõ đó là trình diễn, không giả làm phép quan sát.

### 9.2. NewGeneration trên Host

```text
NewGeneration:
  nếu CurrentPuzzle hợp lệ:
      sao chép report cuối và tối đa 96 dòng log vào LastRunReport của Host
      gọi Retire trên đúng CurrentPuzzle
      DestroyActor(CurrentPuzzle)
      CurrentPuzzle = None

  Generation += 1
  SpawnActor BP_BalancePuzzle tại SpawnTransform identity
      Expose: Generation, OwnerHost=self
  kiểm Spawn thành công
  CurrentPuzzle = actor vừa sinh
  gọi kiểm/đọc trạng thái sẵn sàng sau Spawn
  SelectedA=Left; SelectedB=Right
  gọi ConfigurePlan(Left,Right) nếu Planning
  Panel hiển thị Generation mới, stable 0, chưa có sample runtime
```

Retire trên Puzzle đặt State=Retired trước, StableSeconds=0, PreviousCandidate=false, không Publish Solved nữa. Hủy BlockA/BlockB chỉ khi reference hợp lệ, Owner/Generation đúng lượt; sau đó đặt reference=None. Không quét tất cả Actor cùng class trong level rồi xóa, vì có thể đụng fixture khác.

Puzzle EndPlay cũng gọi cleanup theo kiểu idempotent: reference đã None thì bỏ qua. Không dùng một global timer không có handle; mẫu không cần timer. Host EndPlay unbind dispatcher của Panel, Remove from Parent và retire puzzle nếu còn. Không giữ Panel từ lượt trước nếu Host được tạo lại.

Host PublishReport phải kiểm SourcePuzzle==CurrentPuzzle, Sample.Generation==Generation và CurrentPuzzle còn hợp lệ. Sample từ lượt cũ, kể cả số SampleId lớn hơn, bị bỏ. Không chỉ so SampleId vì mỗi Generation bắt đầu lại từ 0.

### 9.3. Lưu hồ sơ có giới hạn

AppendLog xuất Output Log với prefix BALANCE và thêm hàng vào array tối đa 96. Các sự kiện PLAN, START, INVALID, TERMINAL, RETIRE được ghi ngay; log định kỳ chỉ mỗi 0,25 giây. Giữ LatestSample riêng để không cần lưu mọi frame.

Mỗi hàng chứa ít nhất Generation, SampleId, time, state, reason, plan, tilt, pivot error, sáu speed, vị trí local hai khối, stable và gap count. Hàng START ghi requested mass; hàng sample ghi measured mass. Dùng nhãn khác nhau, không dùng một field Mass cho hai nghĩa.

Nếu array đã 96 và còn cần ghi, kết thúc Inconclusive + LogCapacity, in một thông báo ngắn ra Output Log mà không tiếp tục append. Không bỏ lặng hàng terminal hoặc mở rộng array vô hạn. Trong lượt 12 giây bình thường, log định kỳ khoảng 48 hàng; phần còn lại dành cho chuyển trạng thái.

Host chỉ giữ báo cáo lượt hiện tại và lượt trước để UI so sánh, không làm kho lưu nhiều giờ. Muốn bàn giao bằng chứng, người dựng lưu Output Log và ảnh theo quy trình dự án trước khi đóng Editor. Bài không tuyên bố đã tạo file bằng chứng hoặc chạy thử thay cho người dựng.

## 10. Diễn giải mất ổn định theo đúng lớp

Khi rung, kiểm lần lượt asset/collision, frame khớp, chồng hình ban đầu, code tranh quyền transform, chất lượng lấy mẫu và điều kiện chạy. Lưu overlay, transform, delta và revision; chỉ sửa một biến rồi tạo Generation mới.

[Physics Sub-Stepping, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-sub-stepping-in-unreal-engine?application_version=5.6) giải thích chia bước và chi phí. Đây là một biến thí nghiệm, không chữa sai frame hay collision. Không suy một lần đạt thành cam kết deterministic mọi máy; so tiêu chí có dung sai và điều kiện đầu đã ghi.

## 11. Ma trận nghiệm thu và hồ sơ so sánh

Chạy mỗi ca từ Generation mới và phục hồi baseline sau ca biến thể. Không cộng dồn lỗi của P05 vào P06. Tất cả hàng runtime hiện tại là **NOT RUN**.

| Mã | Dữ kiện/thao tác | Expected cần kiểm |
|---|---|---|
| P01 | Mở map nền, chưa Start | Planning, chỉ ghost, không body động, stable 0 |
| P02 | Chọn LR, Start một lần | Đúng hai khối, mass 4/1/1, sample cùng Generation |
| P03 | LR với fixture đã audit | Chỉ Solved khi raw gates giữ đủ 1,2s; chưa có dữ liệu thì không kết luận |
| P04 | LL từ lượt mới | Không chấm thắng chỉ từ khay có lúc ngang; kiểm opposite sides thực |
| P05 | Gửi Start hai lần | Lệnh sau bị từ chối; không sinh thêm cặp khối |
| P06 | Reset khi Running | Lượt cũ retire; đúng một puzzle mới, không body cũ còn sở hữu |
| P07 | Xóa Block A bằng debug trong lượt riêng | Invalid/MissingBody; số đo thiếu thành N/A, không zero-speed win |
| P08 | Đổi sai mass B sang 2 ở bản biến thể | InvalidMass sau readback, không sửa ngưỡng âm thầm |
| P09 | Tạo khoảng mẫu 0,08 s trong thử bộ đánh giá | Stable reset; không cộng thời gian mất; timeout phân loại rõ |
| P10 | Xoay nhầm constraint axis trong bản biến thể | Audit hoặc geometry gate phát hiện; không hợp thức hóa bằng đổi angle |
| P11 | Giả lập sample Generation cũ gửi vào Host | Không thay UI/báo cáo của lượt mới |
| P12 | Kết thúc Solved rồi tiếp tục nhìn scene | UI giữ mốc kết quả lịch sử; không hứa body đã bị khóa |

P09 và P11 có thể kiểm logic bằng dữ liệu tổng hợp qua một hàm EvaluateSample tách riêng; phải gắn nhãn **logic fixture**, không báo đã chạy contact Chaos. P02/P03 cần triển khai và quan sát engine thật. PASS ở logic không thay PASS ở tích hợp.

Hồ sơ từng ca ghi engine/build/map, asset revision, physics settings, ngưỡng revision, Generation, kế hoạch, thao tác, Expected, Observed, trạng thái và đường dẫn bằng chứng do người dựng lưu. Nếu Observed chưa có, ghi NOT RUN. Nếu khác Expected, giữ dữ liệu sai khác; không sửa lại Expected sau chạy để biến mọi hàng xanh.

### 11.1. Cổng bàn giao và giới hạn xác nhận

Người rà nhận đủ ba nhóm bằng chứng, không dùng nhóm này thay nhóm kia:

| Cổng | Điều kiện để chấp nhận | Khi thiếu hoặc sai |
|---|---|---|
| Cấu hình | Asset/collision/frame và ngưỡng cùng revision, đúng component và hai mass đọc lại | Sửa nguồn trong revision mới, giữ lượt cũ với sai khác của nó |
| Vòng đời | Một Start được nhận, một Generation hiện hành, reset hủy đúng body và chặn report cũ | Giữ log request/reason; không gọi việc UI đã đổi chữ là cleanup đã hoàn tất |
| Quyết định | Snapshot cùng mốc, gate đúng, chuỗi hold đủ dày và terminal giữ sample gây dừng | Tách FAIL, thiếu quan sát và NOT RUN; không điền dữ liệu dự kiến vào ô Observed |

Đầu ra bàn giao phải cho người khác giải thích được **vì sao một lượt được chấp nhận hoặc dừng**, không chỉ nhìn một ảnh có chữ Solved. Một ca logic P09 đạt không cho phép ký thay P03 tích hợp; P12 cũng chỉ bảo toàn báo cáo tại mốc ghi nhận, không bảo đảm body tiếp tục yên sau đó.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Khay yên tuyệt đối mọi kế hoạch | Drive bật hoặc code ép rotation khiến bộ chấm nhận tư thế đã bị điều khiển như kết quả tự cân bằng | Tắt drive nền, lần theo mọi setter của body trong Running; tạo Generation mới và thử P04 |
| Khay rơi nhưng vẫn báo gần ngang | Chỉ kiểm góc, bỏ vị trí pivot nên một body đã mất quan hệ với neo vẫn qua gate | Tính PivotOnTray từ TrayWorld và so với neo cố định; giữ reason PivotDrift cùng sample vi phạm |
| Xóa khối lại tăng tiến độ | Getter thiếu reference bị thay zero làm thiếu dữ liệu trở thành “đang yên” | Gate IsValid trước getter, xuất N/A và Invalid/MissingBody; dùng P07 kiểm cả UI lẫn terminal |
| Khối sinh rung mạnh | Collision chồng hình hoặc kích thước chưa bake phá điều kiện đầu, nên hai lượt không còn cùng fixture | Audit extents/scale, vị trí spawn và khe nền; tạo revision/lượt mới, không tăng damping để che |
| Khay xoay sai chiều tự do | Frame constraint sai làm góc đang đo không còn đại diện bậc tự do dự định | So gizmo local X với Base Y, sửa frame nền rồi chạy lại P10; không sửa công thức để hợp thức hóa frame sai |
| Máy chậm lại thắng ngay | Cộng delta lớn qua gap nhận cả khoảng không được quan sát thành thời gian đạt | Reset hold và PreviousCandidate khi delta vượt MaxSampleGap; đối chiếu phép tính P09 |
| Reset xong hiện kết quả cũ | Chỉ so SampleId, bỏ Generation/source nên report cũ ghi đè lượt mới | Host kiểm CurrentPuzzle, SourcePuzzle và Generation trước publish; P11 phải giữ UI của lượt mới |
| Hai khối nhìn đúng nhưng không thắng | Một speed khác trục hoặc chuỗi mẫu chưa đủ liên tục; ảnh đứng riêng không chỉ ra gate nào thiếu | Hiển thị raw gate, sáu speed và StableSeconds cùng SampleId; không bỏ điều kiện chỉ để thanh tiến độ đầy |
| Không còn log cuối lượt | Array đầy hoặc reset xóa trước sao chép làm mất dữ kiện giải thích kết quả | Giữ LogInterval/capacity hữu hạn, copy report trước Retire; đầy thì báo Inconclusive/LogCapacity thay vì bỏ hàng im lặng |
| Khối nằm trên desk vẫn được chấp nhận | Dùng zero velocity mà bỏ local height khiến đứng yên ngoài khay bị hiểu là giải được câu đố | Kiểm vùng tâm theo TrayWorld và cổng escaped trước chấm hold; không teleport về để tiếp tục cùng lượt |

Một hàng là giả thuyết khoanh vùng, không phải chẩn đoán đã xác nhận. Sửa một biến, tạo lượt mới và ghi sai khác. Không thêm nhiều bản vá bù nhau trong cùng lần thử.

## 13. Bài thực hành

Các đề độc lập, đi từ tính theo luật tới xử lý biên rồi thiết kế thay đổi; không cộng dồn biến thể và không cần tạo sai lệch runtime để giải. Mỗi lời giải nộp bảng dữ kiện → quyết định → lý do/giới hạn; bài 2 thêm thứ tự xử lý, bài 4–5 thêm yêu cầu bằng chứng. Tự giải trước khi mở đáp án.

**Bài 1 — Thời gian liên tục.** Ba khoảng liên tiếp có candidate ở cả hai đầu là 0,04;0,04;0,08 giây. Trước chúng StableSeconds=0,70. MaxSampleGap=0,05. Tính StableSeconds sau từng khoảng và cho biết có được thắng không.

**Bài 2 — Dữ liệu thiếu.** B bị hủy, UI vẫn có sample cũ với speedB=0 và tilt 1°. Thiết kế thứ tự xử lý trong frame mới; chỉ rõ số nào được hiển thị và số nào không được tái dùng.

**Bài 3 — Luật vị trí.** Mẫu hợp lệ có LocalA=(-30,-14,8), LocalB=(28,14,8), tilt 1°, mọi tốc độ dưới ngưỡng, StableSeconds mới 0,6. Sau đó B chuyển tới X=10 nhưng các số khác giữ nguyên. Phân loại hai mẫu và tiến độ giữ.

**Bài 4 — Hai kiểu bằng chứng.** Đội kiểm thử chạy hàm EvaluateSample với dữ liệu dựng sẵn và báo P03 đã PASS tích hợp. Viết lời phản biện ngắn, cùng ba bằng chứng còn thiếu để nhận P03.

**Bài 5 — Đổi luật.** Một bản dành cho màn hình nhỏ muốn giữ 3° trong 0,8s. Chỉ ra dữ liệu nào phải đổi revision, điều gì không được thay trong lượt đang chạy và cách tránh so hai bản như cùng baseline.

<details>
<summary>Đáp án bài thực hành và lý do</summary>

1. Sau hai khoảng tốt: 0,74 rồi 0,78. Khoảng 0,08 vượt 0,05 nên reset về 0, tăng gap và bỏ PreviousCandidate. Không thắng; không cộng thành 0,86 vì không có chất lượng quan sát đã cam kết.
2. Kiểm IsValid trước getter, tạo sample mới với bBodiesValid=false, terminal Invalid/MissingBody. Hiển thị B=N/A, giữ sample cũ chỉ trong khu vực lịch sử có nhãn Generation/time; không đưa speedB cũ vào luật frame mới.
3. Mẫu đầu candidate nhưng chưa Solved vì mới 0,6s. Mẫu sau B trong dải giữa nên bOppositeSides=false; StableSeconds=0. Khối vẫn có thể ở vùng chơi, vì vậy không tự kết thúc Invalid.
4. Dữ liệu dựng chỉ kiểm luật và nhánh, không xác nhận asset, contact hay thứ tự runtime. Cần asset/constraint audit theo revision, log body/transform/time từ lượt engine thật và quan sát kèm mốc cho chuỗi đạt. Giữ P03 runtime NOT RUN tới khi có.
5. Tạo threshold revision mới với MaxTilt=3 và HoldRequired=0,8; ghi rõ luật khác. Không đổi ngưỡng giữa Running. Tạo Generation mới, ghi cùng điều kiện phần còn lại và tách kết quả hai revision, không gọi bản dễ hơn là solver ổn định hơn.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao kế hoạch LR chưa phải chứng cứ Solved?
2. Vì sao điểm pivot phải được biến đổi từ TrayWorld thay vì chỉ đọc HingeWorld?
3. Một body ngủ có nhất thiết Is Simulating Physics=false không?
4. Sample đầu tiên đạt có được cộng thời gian từ lúc Start không?
5. Vì sao terminal không khóa rotation để chụp ảnh đẹp?
6. Cải thiện sau bật substepping cho phép kết luận đến đâu?

<details>
<summary>Tự đối chiếu</summary>

1. Kế hoạch là requested input; runtime còn phụ thuộc asset, contact, frame và chuỗi mẫu thực. Hai khối cùng mass chưa chứng minh vị trí thực hoặc chuỗi hold, nên LR chỉ tạo điều kiện thử hợp lý.
2. Hinge thuộc gốc cố định có thể vẫn đúng chỗ khi tray đã trôi. Điểm local của tray kiểm quan hệ body động với neo.
3. Không. Ngủ và bị tắt simulation khác nhau; cần đọc flag, không suy từ chuyển động. Một body yên có thể vẫn tham gia simulation, còn cờ false không được thay bằng velocity=0 rồi cho qua gate.
4. Không. Chưa có hai đầu mẫu đủ điều kiện; thời gian chưa quan sát không được nhận công. Điều tương tự áp dụng khi khôi phục sau gap: tạo lại chuỗi bằng các khoảng có delta hợp lệ, không lấy thời gian đã mất.
5. Vì tư thế do code đặt không còn là bằng chứng cho trạng thái vừa được mô phỏng. Có thể có presentation state riêng, nhưng phải gắn nhãn.
6. Chỉ nói ca trong điều kiện/revision đã ghi có khác biệt đo được. Chưa loại trừ mọi nguyên nhân và chưa chứng minh mọi máy hoặc nền tảng sẽ giống.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] H1, phạm vi và các actor chỉ thuộc câu đố bàn trưng bày ảo.
- [ ] Asset có kích thước bake, scale 1 và simple collision đã audit.
- [ ] Neo có body cố định, response Ignore; frame constraint đúng trục.
- [ ] Khối lượng requested và measured được ghi riêng.
- [ ] Không có setter transform hoặc velocity giữ body trong Running.
- [ ] Host consume lệnh một lần, Reset có ưu tiên và Start không nhân đôi body.
- [ ] Snapshot đọc ở Post Physics, có Generation/time/sample rõ ràng.
- [ ] Góc, pivot, vùng tâm và cả sáu speed đi qua gate.
- [ ] Sample đầu, gap, pause và chuỗi bị đứt không nhận thời gian giữ giả.
- [ ] Invalid, NotSolved và Inconclusive có thông điệp khác nhau.
- [ ] Reset copy report trước cleanup, hủy đúng body sở hữu và chặn sample cũ.
- [ ] Mọi ca chưa chạy giữ NOT RUN; log hoặc ảnh dự kiến không được gọi là kết quả thực.

## 16. Tài liệu tham khảo

- [Physics Constraint Component User Guide, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-constraint-component-user-guide-in-unreal-engine?application_version=5.6): quy trình chọn component, đặt và hướng khớp.
- [UPhysicsConstraintComponent, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/PhysicsEngine/UPhysicsConstraintComponent?application_version=5.5): đối chiếu binding và các hàm constraint.
- [UPrimitiveComponent, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5): đối chiếu GetMass và các getter vận tốc, đơn vị angular degrees.
- [Actor Ticking, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): vị trí đọc dữ liệu theo tick group.
- [Physics Sub-Stepping, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-sub-stepping-in-unreal-engine?application_version=5.6): phạm vi chia bước và chi phí, không phải cam kết deterministic.

Các guide 5.6 và API 5.5 được dùng để giải thích hợp đồng; chúng không xác nhận engine đang cài của người học. Đối chiếu node, property và giới hạn hỗ trợ với phiên bản dự án trước khi thực hiện. Khi bàn giao, ghi rõ phần đã đọc graph, phần đã dựng và phần thực sự đã chạy; ba mức bằng chứng không thay thế nhau.
