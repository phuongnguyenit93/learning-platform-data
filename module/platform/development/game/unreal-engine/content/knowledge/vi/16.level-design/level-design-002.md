# Dựng blockout để kiểm tra tỷ lệ không gian và thời gian di chuyển

> **Trọng tâm:** Một hành lang nhìn vừa trong cửa sổ Editor có thể quá chật khi đi bằng Character và camera thật của trò chơi. Một tuyến dài 30 mét cũng không tự có thời gian đi là 10 giây. Bài này dựng ba hành lang trưng bày ảo có cùng chiều dài nhưng khác bề rộng, rồi tách kích thước hình học, khả năng đi qua, thời gian quan sát và cảm nhận của người dùng thành các loại bằng chứng khác nhau.
>
> **Nguyên tắc cốt lõi:** Khóa hợp đồng người chơi và cách đo trước khi so phương án không gian. Thay một biến mỗi lượt; không dùng con số tính tay thay dữ liệu chạy, không dùng một lượt đi nhanh làm chứng nhận khả năng tiếp cận.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển mô tả không gian thành bảng kích thước có đơn vị, điểm mốc và revision.
- Phân biệt render mesh, collision, capsule, camera và cảm nhận tỷ lệ.
- Dựng blockout có thể thay bề rộng mà không vô tình thay chiều dài hoặc vị trí đích.
- Tạo Character, bộ điều phối lượt và HUD đơn giản để thu thời gian cùng quãng đường lấy mẫu.
- Đọc sai số lấy mẫu tại vạch đích, phân biệt thời gian quyết định, thời gian đi và thời gian nghỉ.
- Ghi kết quả kỹ thuật và ghi chú trải nghiệm riêng; chỉ đưa ra quyết định tới mức bằng chứng cho phép.
- Bàn giao một bản blockout có recipe, tiêu chí nghiệm thu, giới hạn và câu hỏi cho vòng thử tiếp theo.

Bài nằm trong chương Thiết kế màn chơi của module phát triển và phát hành trò chơi bằng Unreal Engine với Blueprint và C++. Sản phẩm là **Museum Scale Walk Lab**: ba hành lang bảo tàng ảo trống, điều khiển đi bộ không có nhảy, chiến đấu hay chướng ngại gây hại. Không thiết kế không gian chiến thuật hoặc công trình ngoài đời.

**Giới hạn xác nhận:** đây là đặc tả Editor/Blueprint để người học dựng lại. Chưa có project được biên dịch, chưa chạy PIE/Standalone, chưa playtest hay thu số đo kèm bài. Tất cả hàng runtime bắt đầu bằng **NOT RUN**. Các tọa độ, thời hạn và dung sai là dữ kiện thiết kế của fixture, không phải mặc định hoặc cam kết của Unreal Engine.

## 1. Blockout trả lời câu hỏi nào?

Blockout là bản nháp không gian có thể kiểm tra bằng hình đơn giản để giảm chi phí sửa. Với phòng trưng bày, cần biết Character đi qua được theo hợp đồng không, camera có cho thấy đích không, người đi có phải sửa hướng và đoạn chuyển tiếp có dài hơn ý định không.

Bản vẽ top-down không chứa FOV, chiều cao mắt hay tăng tốc. Ngược lại, cảm giác trong một lượt không cho biết chính xác khe rộng bao nhiêu. Audit và quan sát phải kiểm tra lẫn nhau.

| Thành phần câu hỏi | Ví dụ | Giới hạn |
|---|---|---|
| Giả thuyết | W400 thoáng hơn W120 với cùng camera | Không bảo đảm mọi người thích W400 |
| Biến giữ nguyên | Chiều dài, Character, FOV, movement, ánh sáng | Không suy từ tên template |
| Bằng chứng | Audit, report và ghi chú từng lượt | Không chỉ một ảnh Perspective |

Fixture thẳng giúp học phép đo nền. Thêm ngã rẽ hay trưng bày sau này cần revision và câu hỏi mới. [Project Setup and Level Blockout, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine?application_version=5.6) trình bày workflow blockout và tỷ lệ; bài này dùng fixture bảo tàng riêng.

## 2. Hợp đồng tỷ lệ: ai đang đi trong không gian?

### 2.1. Đơn vị và quy ước đọc

Fixture dùng 1 uu=1 cm, 100 cm=1 m; thời gian là Get Game Time in Seconds. Scale Character bằng một, các scale khác dương. Biến có hậu tố Cm/CmPerSec/Sec. [Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine) giúp đối chiếu đơn vị; đổi đơn vị hiển thị không tự đổi mọi hằng số graph.

Bề rộng thông thủy tính giữa mặt collision phía trong, không giữa pivot. Tường dày 20 cm có tâm Y=210 thì mặt trong ở Y=200. Kích thước đầy đủ khác Box Extent nửa kích thước; ghi rõ loại số đọc.

### 2.2. Bộ đo không phải người thật

Hợp đồng Character ở revision R01:

| Thuộc tính | Giá trị thiết kế | Vì sao cần ghi |
|---|---:|---|
| Capsule radius | 34 cm | Đường kính cơ học là 68 cm |
| Capsule half height | 88 cm | Chiều cao đầy đủ là 176 cm |
| Actor/component scale | 1,1,1 | Tránh kích thước hiệu lực khác Details nhập |
| Camera relative location | 0,0,64 cm so với capsule center | Mắt danh nghĩa gần 152 cm khi chân ở sàn |
| Camera rotation | Pitch=0, Yaw=0, Roll=0 | Cùng nhìn dọc +X |
| FOV | 90 độ | Biến hình ảnh phải giữ khi so bề rộng |
| Max Walk Speed | 300 cm/s | Giới hạn tốc độ, không phải tốc độ mọi mẫu |
| Max Acceleration | 1.200 cm/s² | Xuất phát từ nghỉ không đạt trần tức thời |
| Braking Deceleration Walking | 1.200 cm/s² | Dừng có quá độ, không dùng làm vạch đích |
| Jump/crouch/sprint | Không triển khai | Không có đường khác làm thay hợp đồng |
| Network | Một local player, Standalone hoặc PIE một người | Không trộn độ trễ mạng vào bài cơ bản |

Những giá trị này phục vụ mô hình chơi ảo. Không dùng capsule để kết luận không gian thật đạt chuẩn tiếp cận, không chuyển số trong bài thành tiêu chuẩn thiết kế tòa nhà. Người dùng có khác biệt về thị giác, vận động, cách điều khiển và khả năng chịu chuyển động camera; kiểm bằng một Character không thay đánh giá với họ.

### 2.3. Ba phép so sánh phải giữ riêng

**Khe hình học:** W lớn hơn đường kính D chỉ cho phần dư danh nghĩa W−D. Nó chưa chứng minh collision thực hoặc camera đúng.

**Đi qua được:** cần Character đúng cấu hình, collision hiệu lực và một lượt quan sát; một mesh đứng giữa không thay được thử movement.

**Trải nghiệm:** cần câu hỏi, điều kiện và người thử; hoàn thành không đồng nghĩa thoải mái hay dễ đọc.

Với W400/W240/W120, phần dư tổng là 332/172/52 cm; khi ở giữa, mỗi bên 166/86/26 cm. Đây là số tính mô hình, không phải số contact hoặc điểm dễ dùng.

## 3. Thời gian di chuyển: công thức có ích nhưng chưa phải kết quả

Nếu đi đúng 3.000 cm với vận tốc không đổi 300 cm/s, phép tính là 10 giây. Đây là mốc số học để phát hiện nhầm đơn vị, không phải oracle runtime. Character xuất phát từ nghỉ, nhận input theo frame, có tăng tốc, có thể dừng hoặc đi lệch. [UCharacterMovementComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent?application_version=5.5) mô tả MaxWalkSpeed như tốc độ mặt đất tối đa khi đi; đó không phải lời hứa mọi đoạn chuyển động có cùng vận tốc.

Bài tách bốn đại lượng:

1. **NominalLengthCm:** chiều dài thiết kế giữa hai mặt phẳng X=0 và X=3000.
2. **SampledPathCm:** tổng độ dài các đoạn nối vị trí XY được lấy mẫu trong lượt.
3. **TraversalUpperSec:** thời gian từ mốc nhận Start tới mẫu đầu tiên ở hoặc qua mặt phẳng đích.
4. **CrossingBracketSec:** khoảng giữa mẫu cuối còn trước đích và mẫu đầu tới/quá đích; nếu chuyển động hợp lệ theo điều kiện, thời điểm cắt mặt phẳng nằm trong khoảng này.

SampledPathCm không phải chiều dài quỹ đạo liên tục chính xác; đường uốn giữa mẫu bị bỏ qua. Không so nó với đường thẳng rồi gọi phần chênh là “quãng đường lãng phí thật”. Nó là một chỉ dấu hữu ích nếu khoảng mẫu và cách điều khiển tương đương.

Thời gian từ lúc đọc đề tới lúc bấm Start không được tính trong phép đo đi. Vì vậy bài không đo thời gian hiểu nhiệm vụ. Khi nghiên cứu việc tìm đường trong màn chơi thật, phải đưa quyết định đó thành một phép đo khác thay vì trộn ngầm vào báo cáo này.

## 4. Sản phẩm mẫu: Museum Scale Walk Lab

### 4.1. Đầu vào, đầu ra và câu hỏi quyết định

Đầu vào là ba LaneGeometry đặt sẵn, một Character/Controller đúng hợp đồng, một Manager và HUD thụ động. Đầu ra gồm level, graph, bảng audit, báo cáo từng lượt và phiếu ghi chú trải nghiệm. Không cần asset trả phí hay model đẹp; dùng Engine Basic Shapes Cube và vật liệu phẳng.

Câu hỏi đầu tiên: **có thể giữ nguyên Character, camera và chiều dài trong khi thay đúng bề rộng?** Chỉ sau khi trả lời được mới xem thời gian và ghi chú. Nếu ba làn lệch độ dài, không “chuẩn hóa” số sau để che lỗi nguồn; sửa blockout và tạo lượt mới.

```mermaid
flowchart TD
    A[Đặt câu hỏi và revision] --> B[Audit Character và camera]
    B --> C[Dựng ba làn cùng chiều dài]
    C --> D[Audit collision và mặt trong]
    D --> E[Prepare một làn khi đã nhả phím]
    E --> F[Đặt Character và xác nhận ổn định]
    F --> G[Ready]
    G --> H[Nhận Start]
    H --> I[Cho phép input và chụp mẫu đầu]
    I --> J[Lấy snapshot Post Physics]
    J --> K{Mẫu còn hợp đồng}
    K -->|Không| L[Đóng Invalid với lý do]
    K -->|Có, chưa tới| M{Hết thời hạn}
    M -->|Chưa| J
    M -->|Rồi| N[Đóng Timeout, không điền thời gian tới]
    K -->|Có, đã qua đích| O[Đóng Reached và khoảng cắt]
    L --> P[Giữ báo cáo và ghi chú riêng]
    N --> P
    O --> P
    P --> Q[So cùng điều kiện hoặc yêu cầu thử lại]
```

### 4.2. Danh mục asset

| Asset | Class/loại | Trách nhiệm |
|---|---|---|
| L_MuseumScale_R01 | Level | Giữ floor, ba lane, Manager và ánh sáng |
| BP_ScaleLane | Actor | Hình học một làn; khai báo WidthCm và LaneId |
| BP_ScaleWalker | Character | Capsule, camera và nhận vector đi khi được phép |
| BP_ScalePC | PlayerController | Đọc phím; chỉ chuyển ý định tới Walker/Manager |
| BP_ScaleWalkLab | Actor | Sở hữu lượt, snapshot, trạng thái và báo cáo |
| WBP_ScaleReadout | UserWidget | Hiển thị snapshot chữ, không đo hay điều khiển |
| GM_ScaleWalkLab | GameModeBase | Chọn Pawn và Controller cho map |
| EScaleLabState | Enum | Boot, Prepared, Settling, Ready, Running, Terminal, Error, Closed |
| FScaleSample / FScaleReport | Struct | Dữ liệu có đơn vị và danh tính lượt |

Lưu chúng trong thư mục học tập riêng của project do bạn tạo, không sửa template dùng cho module khác. Tên graph ở bài là đặc tả hàm do người học tạo, không phải tất cả đều là node engine có sẵn.

### 4.3. Hình học không gian có thể dựng lại

Hệ tọa độ: X là chiều đi, Y sang phải, Z lên; sàn trên cùng ở Z=0. Mọi rotation của ba LaneGeometry bằng 0; actor scale bằng một. Gán Static Mesh Cube chuẩn 100×100×100 cm cho các component tường; kiểm kích thước asset thật trong Editor trước khi dùng bảng scale.

Floor chung: tâm (1500,800,−10), kích thước đầy đủ (4000,2600,20). Scale cube tương ứng (40,26,0.2), mặt trên Z=0. Floor không simulate physics, mobility Static, collision BlockAll trong map riêng này.

| LaneId | Actor location | WidthCm | Khoảng Y thông thủy |
|---|---|---:|---|
| W400 | (0,0,0) | 400 | −200 tới +200 |
| W240 | (0,800,0) | 240 | 680 tới 920 |
| W120 | (0,1600,0) | 120 | 1540 tới 1660 |

Mỗi BP_ScaleLane có SceneRoot và các StaticMeshComponent sau; tọa độ là relative với root của làn:

| Component | Tâm relative | Kích thước đầy đủ |
|---|---|---|
| LeftWall | (1500,−WidthCm/2−10,150) | (3600,20,300) |
| RightWall | (1500,+WidthCm/2+10,150) | (3600,20,300) |
| BackCap | (−310,0,150) | (20,WidthCm+40,300) |
| EndCap | (3310,0,150) | (20,WidthCm+40,300) |
| Ceiling | (1500,0,310) | (3600,WidthCm+40,20) |
| StartLine | (0,0,1) | (4,WidthCm,2) |
| FinishLine | (3000,0,1) | (4,WidthCm,2) |

StartLine và FinishLine là hình đánh dấu, No Collision. Chúng không phát overlap, không điều khiển thời gian. Ceiling có đáy Z=300; mặt trong hai tường ở ±WidthCm/2. Các cap đóng ở X=−300 và X=3300, xa ngoài hai mốc đo. Tường kéo từ X=−300 tới 3300. Không có cửa vô hình cắt ngang tuyến.

Construction Script của BP_ScaleLane: kiểm WidthCm thuộc đúng 120/240/400 theo LaneId; đặt relative location và scale từng mesh bằng kích thước chia 100. Không clamp một giá trị sai thành hợp lệ rồi giấu lỗi: thêm TextRender đỏ “INVALID LANE CONFIG” khi cặp ID/Width không đúng, và Manager sẽ từ chối. Các component geometry để Static; Construction Script cập nhật khi chỉnh trong Editor, không di chuyển chúng trong lượt.

Sàn của ba làn dùng cùng vật liệu xám; tường trái sáng hơn tường phải một chút nhưng không đổi theo làn. Vạch đích có chữ FINISH dễ đọc; không dùng màu là kênh duy nhất. TextRender chỉ là hỗ trợ định hướng, không làm collision.

### 4.4. Những lựa chọn thiết kế có chủ đích

**Cùng tuyến thẳng 30 m:** giảm nhập nhằng từ số góc ngoặt, hướng nhìn và khoảng dừng đọc. Đổi lại, chưa đại diện nhịp trải nghiệm màn chơi thật.

**Ba làn tách rời:** mỗi phương án có geometry riêng và vị trí Y cố định. Không hot-swap tường lúc Character đứng trong đó. Đổi lại, cần audit cả ba thay vì tin một thông số runtime.

**Camera cố định nhìn +X:** thu hẹp câu hỏi về bề rộng trong cùng phối cảnh. Không có mouse look trong fixture nền. Đổi lại, kết luận không áp dụng trực tiếp cho trò chơi nhìn tự do hoặc third person.

**Mặt phẳng đích bằng tọa độ:** tránh nhầm thời điểm capsule bắt đầu chạm trigger với lúc tâm đi qua mốc. Đổi lại, phải giữ giới hạn lấy mẫu và không báo độ chính xác dưới frame.

**HUD không lưu Actor:** giao diện chỉ nhận text và số snapshot. Đổi lại, Manager phải cập nhật đầy đủ cả đường thành công lẫn lỗi.

### 4.5. Bảng audit trước runtime

Dùng Top/Side orthographic để kiểm mặt trong, sàn và trần; Perspective chỉ xem phối cảnh. Grid vị trí 10 cm, xoay 90 độ; nhập scale từ bảng. Hồ sơ ghi revision, root/component transforms, mesh/collision, Camera và CharacterMovement, không chỉ tên blueprint vì instance có thể override.

Kiểm simple collision và response Pawn riêng; hình render không thay collision. Không thêm Blocking Volume vô hình mà không ghi revision. Audit tĩnh nếu thực sự làm không thay các hàng đi qua/thời gian/cảm nhận đang NOT RUN.

### 4.6. Cổng bàn giao của một lượt đầu-cuối

Các mục 5–9 triển khai cùng một Museum Scale Walk Lab: nguồn đã audit → chọn làn/giao thức → Prepare và ổn định → Start → snapshot → terminal → hồ sơ so sánh. Người nhận phải dựng được toàn bộ đường này từ các asset ở bảng 4.2, không chỉ sao một graph input hoặc bảng thời gian.

| Cổng bàn giao | Bằng chứng cần nối với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Revision của ba làn, mặt collision phía trong, capsule, camera và movement hiệu lực | Sửa nguồn rồi audit lại; không đổi nhãn W120 để hợp thức hóa khe thực khác |
| Sẵn sàng | Cặp PC–Walker–Lab đúng, Prepare được nhận, Settling đạt rồi Ready với đúng Lane/Protocol | Giữ lỗi binding/pose/settle; chưa có thời gian đi và chưa tăng serial vì bấm Prepare |
| Khởi chạy | Một Start được nhận, sample0 và StartTime cùng RunSerial, mọi cờ quan sát đã reset | Request bị từ chối là REJECT, không phải một lượt mới hay một số đo bằng zero |
| Thu mẫu | Snapshot Post Physics đúng nguồn, gap/bounds/config hợp lệ trước xét finish | Giữ Invalid và dữ liệu hợp lệ trước lỗi; không nội suy để biến lượt hỏng thành Reached |
| Kết thúc | Một terminal, Upper/bracket còn nhãn, input dừng nhưng pose chưa bị đưa về đầu | Tách Timeout/Cancelled/Invalid; không dùng thời hạn hoặc dữ kiện lượt khác làm thời gian tới |
| Chuyển giao | Report, audit và ghi chú cùng serial/revision; nhóm Auto/Manual và giới hạn tiếp cận rõ | Giữ hàng thiếu bằng chứng; chưa chạy là NOT RUN, không lấy ảnh Editor ký kết quả movement |

Năm quyết định ở mục 4.4 có đánh đổi cụ thể cần bảo vệ: tuyến thẳng cô lập chiều dài; ba làn riêng tránh hot-swap; camera cố định giữ phối cảnh; mặt phẳng đích giữ hợp đồng vị trí; HUD snapshot ngăn dữ liệu cũ. Có thể rà các lựa chọn trên graph và bảng nguồn, nhưng chỉ quan sát trong engine mới kiểm hành vi thực. Một phần đã audit không tự nâng các phần còn lại thành PASS.

**Ngoại lệ điển hình:** sample mới có X=3008 nhưng gap=0.20 giây. Bảng 8.2 yêu cầu loại sample trước cổng finish, nên lượt là Invalid, không có bracket tới đích được xác nhận. Giữ vị trí quan sát lỗi riêng nếu đọc được, giữ report cùng serial, rồi thử lại với serial mới sau khi tìm nguyên nhân gap; không giảm số gap hoặc ghép sample của lượt sau vào đây.

## 5. Dựng Character và nguồn input có thể kiểm kê

### 5.1. Component và camera

Tạo BP_ScaleWalker từ Character. Không dùng mesh nhân vật làm collision; Capsule là root, CharacterMovement là bên di chuyển. Đặt radius 34, half height 88, scale 1. Bỏ Skeletal Mesh hoặc để nó không collision; fixture không cần hoạt ảnh.

Thêm Camera trực tiếp dưới Capsule, relative location (0,0,64), rotation zero, FOV 90. Không Spring Arm, camera shake, head bob, crouch hoặc thay FOV theo tốc độ. Tắt Use Pawn Control Rotation ở Camera, tắt Use Controller Rotation Pitch/Yaw/Roll ở Character, tắt Orient Rotation to Movement. Actor được giữ rotation zero trong cả lượt. Vì input đi theo trục world, không cần xoay theo hướng vận tốc.

Đặt giá trị CharacterMovement theo bảng mục 2. Movement Mode mặc định Walking, Air Control=0, không nối Jump. Không thêm physics simulation cho Capsule hoặc Actor. Giữ friction/braking còn lại theo một class revision đã ghi; không tuyên bố các con số bài không chỉ ra đều là mặc định thống nhất giữa phiên bản.

Nếu dùng Get Scaled Capsule Size để audit, half height đã gồm phần chỏm cầu. Không cộng thêm radius lần nữa. [UCapsuleComponent::GetScaledCapsuleSize](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UCapsuleComponent/GetScaledCapsuleSize?application_version=5.8) mô tả rõ đầu ra đã áp dụng component scale; người dựng phải đối chiếu API theo bản engine thực.

### 5.2. Hai giao thức, không gộp dữ liệu

Tạo Enum EScaleProtocol gồm AutoStraight và ManualWalk.

**AutoStraight** phát một vector đi +X khi Running, qua CharacterMovement bình thường. Không SetActorLocation mỗi Tick, không nội suy vị trí để ép đúng 10 giây. Người dùng không giữ phím di chuyển trong giao thức này. Nó tạo baseline có kiểm soát để kiểm chiều dài, mode và hệ đo; không phải playtest hay chứng cứ cảm giác.

**ManualWalk** đọc W/S/A/D từ local PlayerController để tạo vector trong mặt phẳng XY. Camera vẫn cố định. Người dùng có thể sửa ngang, đi lùi hoặc dừng; báo cáo giữ nguyên điều đó. Nó phù hợp quan sát việc điều chỉnh đi trong khe, nhưng không đại diện trò chơi mouse-look hay gamepad.

Nếu cần nghiên cứu look tự do, thêm một protocol/revision riêng sau bài. Không bật giữa lượt rồi vẫn gán cùng tên ManualWalk.

### 5.3. Graph nhận vector đi

BP_ScaleWalker có biến LabRef kiểu BP_ScaleWalkLab, mặc định None, không Instance Editable. Hàm BindLab(InLab) chỉ nhận nếu InLab valid, LabRef chưa có hoặc trùng cùng instance; kiểm InLab.WalkerRef=self. Mất cặp sở hữu thì không nhận input. Không dùng Get All Actors mỗi Tick để tự chọn một Manager khác.

Event Tick của Walker đặt Pre Physics, Tick Interval=0:

```text
Event Tick
    Nếu LabRef invalid: return
    Nếu LabRef.WalkerRef != self: return
    Nếu Controller != LabRef.PCRef hoặc PCRef.GetPawn != self: return
    Nếu LabRef.State != Running: return

    Nếu Protocol == AutoStraight:
        Nếu PCRef đang giữ W/S/A/D:
            LabRef.RequestInvalid("MANUAL_INPUT_IN_AUTO")
            return
        Desired = (1,0,0)

    Nếu Protocol == ManualWalk:
        X = int(IsInputKeyDown(W)) - int(IsInputKeyDown(S))
        Y = int(IsInputKeyDown(D)) - int(IsInputKeyDown(A))
        Desired = (X,Y,0)
        Nếu VectorLength(Desired) > 1:
            Desired = Normalize(Desired)

    LabRef.NoteInputForCurrentRun(Desired)
    Nếu State vẫn Running và Desired không zero:
        Add Movement Input(WorldDirection=Desired, ScaleValue=1, Force=false)
```

Get Player Controller không được gọi lại để bỏ qua cặp đã bind. [APlayerController, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5) có IsInputKeyDown để đọc trạng thái nút; fixture này cố ý không phụ thuộc tên Input Action có sẵn của template. Đây là binding học tập cho bàn phím, không thay một hệ remapping hoàn chỉnh.

Không nhân Desired với Delta Seconds trước Add Movement Input. Đây là yêu cầu hướng/cường độ, không phải độ dời. Nếu nhân thêm Dt, cường độ sẽ phụ thuộc nhịp frame. Chuẩn hóa đường chéo để W+D không thành độ dài vector lớn hơn một. NoteInput lưu ý định mới nhất trong Manager, không tự tạo sample chuyển động.

### 5.4. Controller và phím lệnh

Tạo BP_ScalePC, chỉ local player, không cursor, Input Mode Game Only. Dùng sự kiện Pressed của các phím sau; không nối Repeat hoặc Released vào cùng request:

| Phím | Ý định | Điều kiện tiếp nhận |
|---|---|---|
| 1 / 2 / 3 | Prepare W400/W240/W120 | Không Running hoặc Settling |
| T | Chuyển protocol cho lần Prepare kế tiếp | Chỉ ngoài Running/Settling; phải Prepare lại |
| Enter | Start lượt đã Ready | Đã nhả W/S/A/D, nguồn không đổi |
| Backspace | Cancel lượt hiện tại | Running; kết thúc có nhãn Cancelled |
| H | Bật/tắt vùng hướng dẫn HUD | Không đổi Character, hình học hoặc đồng hồ |

Controller giữ LabRef do Manager đăng ký. Hàm RegisterLab chỉ nhận một Lab trong map; nếu đã có instance khác thì trả lỗi, không overwrite. Mỗi request gọi đúng LabRef và nhận Accepted/Reason. Không đưa việc đo vào các event phím.

Tạo GM_ScaleWalkLab với Default Pawn Class=BP_ScaleWalker, PlayerController Class=BP_ScalePC. World Settings của L_MuseumScale_R01 chọn GameMode này. Đặt một PlayerStart ở (−100,0,100), rotation zero; Manager sẽ Prepare vào vị trí đo sau khi bind xong. Không đặt thêm Walker với Auto Possess để tránh có hai nguồn Character.

### 5.5. Không sửa nguồn để làm bảng đẹp

Đọc config hiệu lực ở Prepare và snapshot. Sai thì giữ lỗi, sửa nguồn và tạo lượt mới; không tự đặt lại trong Running hoặc so Expected với chính nó.

## 6. Manager: dữ liệu, trạng thái và hợp đồng hàm

### 6.1. Struct có đơn vị và danh tính

FScaleSample chứa tối thiểu các field sau:

| Field | Kiểu | Nghĩa |
|---|---|---|
| RunSerial, SampleIndex | Integer | Danh tính lượt và thứ tự mẫu |
| GameTimeSec, ElapsedSec, GapSec | Float | Đồng hồ, thời gian từ Start, chênh hai mẫu |
| CenterWorldCm | Vector | Actor location của root Capsule |
| LocalXCm, LateralCm, FootZCm | Float | Dữ kiện theo Lane root đã chốt |
| SpeedXYCmPerSec | Float | Độ dài XY của Velocity |
| DesiredInput | Vector | Ý định cuối được Walker ghi |
| MovementMode | Enum hoặc String | Mode đọc từ CharacterMovement |
| MaxWalkSpeedCmPerSec | Float | Giá trị runtime tại sample |
| SampledPathCm | Float | Tổng các dây cung XY đến mẫu này |
| bInsideCorridor | Bool | Đúng miền và dung sai đang dùng |
| SampleReason | String | OK hoặc lý do invalid có tên |

FScaleReport chứa RunSerial, LaneId, Protocol, SceneRevision, CharacterRevision, StartTimeSec, TerminalTimeSec, TerminalReason, SampleCount, SampledPathCm, MaxLateralAbsCm, MaxGapSec, LastBeforeFinishElapsedSec, FirstAtFinishElapsedSec, bHasCrossingBracket, bReached và NotesStatus. Thêm bHasFirstMotionBracket, LastStillElapsedSec và FirstMotionElapsedSec nếu thu mốc bắt đầu chuyển động theo mục 8.3.

Các field chưa có dữ liệu không được chỉ là số 0. Dùng bool bHas... và xuất NOT OBSERVED trong text. Số 0 hợp lệ cho một độ dời hoặc khoảng thời gian; không được dùng nó đồng thời như ký hiệu “chưa biết”.

### 6.2. Biến Manager

BP_ScaleWalkLab giữ LaneRefs gồm ba references nhập tay; PCRef/WalkerRef/WidgetRef được bind; State, SelectedLaneRef, PendingProtocol và RunProtocol. SceneRevision="MuseumScale_R01", CharacterRevision="Walker_R01", bSourceAudited=false cho tới khi audit thật.

RunSerial/SampleIndex khởi đầu 0; Rows rỗng; Report/LastSample cùng các bHas... và bTerminalPublished được reset ở Start. Giữ StartTimeSec, BootDeadlineSec, SettleDeadlineSec, StableSinceSec, LastInputVector và accumulator Path/MaxLateral/MaxGap.

Hằng fixture: MaxRunSec=45, MaxGapAllowedSec=0.10, SampleCapacity=8000, SettleStableSec=0.25, radius=34, half height=88, PositionToleranceCm=2, GroundFootToleranceCm=5, ConfigFloatTolerance=0.01. Buffer đầy phải dừng BUFFER_FULL, không bỏ mẫu im lặng.

### 6.3. Sơ đồ trạng thái

```text
Boot -> Prepared -> Settling -> Ready -> Running -> Terminal
  |         |          |         |         |
  +-------> Error <----+         |         +-> Terminal(Invalid/Timeout/Cancelled)
                                 +-> Prepared khi chọn lại làn/protocol

Terminal -> Prepared bằng request hợp lệ mới
Error -> chỉ thử Prepare lại khi nguồn đã sửa và context còn hợp lệ
Bất kỳ state nào -> Closed trong EndPlay
```

Prepared là bước đồng bộ ngắn trong RequestPrepare, không là một cửa sổ cho input đi. Settling quan sát Character đứng lên sàn. Ready khóa movement để chờ Start. Running là state duy nhất Walker phát input và Manager cộng quãng đường. Terminal giữ report và dừng vận động. Error là setup/binding thất bại, chưa có một lượt hoàn tất.

Hàm RequestInvalid(Reason) chỉ làm việc khi Running; nó gọi CloseRun(Invalid,Reason). Không tạo RunSerial mới. Không cho Widget hoặc Lane tự gọi CloseRun. Các event không có quyền sở hữu trả REJECT_CALLER, không thay report.

### 6.4. Bind sau BeginPlay, không đoán thứ tự tạo

Manager Event BeginPlay:

```text
State = Boot
BootDeadlineSec = Get Game Time in Seconds + 3
bTerminalPublished = false
Set Actor Tick Group = Post Physics
Đảm bảo Tick Interval = 0, không Tick Even When Paused
Không tạo Widget và không Prepare ngay nếu context chưa sẵn
```

Trong Tick khi Boot, TryBindContext đọc local PC index0, cast BP_ScalePC, lấy Pawn cast BP_ScaleWalker. Đếm BP_ScaleWalkLab trong map riêng này một lần khi đủ context; yêu cầu đúng một instance. Kiểm hai chiều PC.GetPawn=Walker và Walker.Controller=PC; kiểm không network client nhiều người.

Sau đó gọi PC.RegisterLab(self), gán WalkerRef/PCRef trong Manager, gọi Walker.BindLab(self). Chỉ khi cả hai accepted mới Create Widget với Owning Player=PCRef, Add to Viewport và giữ WidgetRef. Nếu Widget fail, thu hồi registration đã sở hữu và Error("HUD_CREATE_FAILED"). Không tiếp tục một lab không có thông báo.

Boot thành công gọi RequestPrepare("W400") qua đường nội bộ, PendingProtocol mặc định AutoStraight. Nếu chưa đủ context, Tick thử lại trong cửa sổ ba giây; quá hạn tới Error("CONTEXT_NOT_READY"). Không sinh Pawn/Controller dự phòng hoặc lấy nhân vật khác. Trong một project thật có quy trình spawn khác, phải điều chỉnh hợp đồng này bằng revision.

## 7. Prepare và Start: làm sạch đầu vào trước khi bấm đồng hồ

### 7.1. ValidateSource và lựa chọn làn

ValidateSource là hàm không side effect, trả bValid/Reason. Kiểm bSourceAudited, revision, ba LaneRefs khác nhau và valid, đúng ID/Width, root/scale/rotation theo bảng; kiểm ownership, Widget, Capsule, Camera và movement config.

BP_ScaleLane cung cấp getter component đã đặt tên để Manager so relative location/scale với công thức. GetActorBounds cả lane không thay audit mặt trong. Asset/collision nội bộ vẫn cần hồ sơ nguồn do người dựng kiểm; bSourceAudited không là hệ chống sửa tài sản. Sửa mesh/collision thì hạ cờ, tăng revision và audit lại.

### 7.2. RequestPrepare

RequestPrepare(Id) được nhận từ đúng PC đã đăng ký hoặc nội bộ sau bind. Nếu Running/Settling, trả BUSY mà không teleport. Nếu một trong W/S/A/D đang down, trả RELEASE_MOVEMENT_KEYS. Không yêu cầu Enter đang up vì người dùng có thể gọi Prepare bằng phím số; ghi rõ key gate chỉ cho bốn phím đi.

Sau ValidateSource thành công:

```text
State = Prepared
Walker.CharacterMovement.Stop Movement Immediately
Walker.CharacterMovement.Disable Movement
Xóa pending movement input bằng Consume Movement Input Vector
bHasLastSample = false
SelectedLaneRef = lane có đúng Id
RunProtocol = PendingProtocol
Rows.Clear; LastInputVector = zero
bTerminalPublished = false
Gọi Set Actor Location and Rotation:
    Target=Walker
    Location=(0, LaneRootY, 90)
    Rotation=(0,0,0)
    Sweep=false
    Teleport=true nếu node bản engine có pin Teleport
Đọc lại location/rotation và Controller/Pawn
Nếu không đúng dung sai: Error PREPARE_POSE_FAILED
Set Movement Mode Walking
SettleDeadlineSec = Now + 2
StableSinceSec = -1
State = Settling
Hiển thị SETTLING và Id/Protocol, chưa có RunSerial mới
```

Teleport chỉ thuộc chuẩn bị ngoài lượt, tại vùng đã audit không chồng vật. Nó không chứng minh điểm spawn an toàn trong mọi map. Không dùng sweep false như cách xử lý Character bị kẹt khi đang Running.

### 7.3. Settling hữu hạn

Tick Post Physics khi Settling đọc một lần Now, location, velocity và movement mode. Điều kiện ổn định: X gần 0 trong 2 cm; Y gần root làn trong 2 cm; FootZ=CenterZ−scaledHalfHeight nằm từ −1 tới +5 cm; SpeedXY<1 cm/s và đang Moving On Ground. Bốn phím di chuyển phải vẫn up.

Nếu mất một điều kiện, StableSinceSec=−1. Khi đủ điều kiện, nếu StableSinceSec<0 thì đặt bằng Now. Giữ liên tục ít nhất 0.25 giây game thì Stop Movement Immediately, Disable Movement và State=Ready. Chụp ReadyPose và hiển thị Enter để bắt đầu. Hết 2 giây mà chưa đạt thì Error("SETTLE_NOT_STABLE"), không tự tăng thời hạn hoặc đổi FootZ.

Khi Ready, không đếm thời gian đi. CharacterMovement đang None là có chủ đích; đừng dùng điều kiện Running để kiểm ở state này. Chung một getter có ý nghĩa khác nhau theo vòng đời.

### 7.4. RequestStart

Chỉ nhận ở Ready, đúng caller, bốn phím đã up. ValidateSource lần nữa; vị trí phải vẫn gần ReadyPose và X0/YLane, không còn vận tốc đầu. Nếu protocol hoặc nguồn khác lúc Prepare, yêu cầu Prepare lại thay vì sửa giữa chừng.

```text
RunSerial += 1
Rows.Clear; SampleIndex=0
bTerminalPublished=false
bObservedMotion=false
Reset mọi bHas... và accumulator
LastInputVector=zero
StartTimeSec = Get Game Time in Seconds
Chụp sample0 tại pose Ready:
    Elapsed=0, Gap=0, SampledPath=0
bHasLastSample=true
Lưu sample0, LastSample=sample0
LastBeforeFinishElapsedSec=0
bHasPreviousBeforeFinish=true
Set Movement Mode Walking
State=Running
Công bố RUNNING với Id/Protocol/RunSerial
```

Sample0 không phải một frame đi. Trong AutoStraight, lệnh đi đầu tiên tới ở Tick hợp lệ tiếp theo của Walker; report tính từ Start nên gồm chênh lịch khởi động đó. Trong ManualWalk, khoảng chờ người dùng bắt đầu nhấn W cũng nằm trong Elapsed. Không gọi Elapsed là “thời gian chân chuyển động thuần”. Mốc first motion dưới đây giúp thấy khác biệt nhưng không loại sai số bằng một phép trừ không kiểm chứng.

## 8. Lấy mẫu và kết thúc: đừng báo chính xác hơn dữ liệu

### 8.1. CaptureSnapshot

Manager Tick ở Post Physics, Tick Interval=0. [Actor Ticking](https://dev.epicgames.com/documentation/unreal-engine/actor-ticking-in-unreal-engine) giải thích nhóm Tick và quan hệ với cập nhật frame. Trong bài, nhóm này giúp đọc sau bước physics; nó không biến sample game-thread thành sự kiện liên tục hoặc số substep solver.

Khi Running, CaptureSnapshot đọc Now đúng một lần; từ đó tính Elapsed và Gap. Đọc location, Velocity, Capsule size và settings một lần rồi lưu biến local trước khi phân loại. Không gọi lại cùng getter ở nhiều nhánh log và giả sử tất cả cùng một snapshot.

```text
Now = Get Game Time in Seconds
Gap = Now - LastSample.GameTimeSec
Elapsed = Now - StartTimeSec
Center = Walker.GetActorLocation
Velocity = Walker.GetVelocity
Radius/HalfHeight = Capsule.GetScaledCapsuleSize

LocalX = Center.X - SelectedLaneRoot.X
Lateral = Center.Y - SelectedLaneRoot.Y
FootZ = Center.Z - HalfHeight
SpeedXY = sqrt(Velocity.X² + Velocity.Y²)
DeltaXY = VectorLengthXY(Center - LastSample.CenterWorldCm)
CandidatePath = AccumulatedPathCm + DeltaXY
```

SelectedLaneRoot là transform chốt lúc Prepare. ValidateRuntime phải đối chiếu root hiện tại còn khớp; không lấy root mới mỗi frame để một làn bị dời vẫn cho LocalX trông hợp lệ.

### 8.2. ValidateRuntime theo thứ tự

Chỉ khi bHasLastSample=true và mọi tham chiếu còn valid mới đọc sâu. Mất Pawn/Controller/Camera thì CloseRun Invalid với lý do nguồn; không dereference để cố in một row đầy đủ.

Thứ tự xét mỗi Tick:

1. State còn Running, ownership đúng, revision không đổi.
2. Now/Elapsed/Gap hữu hạn, Gap>0 và Gap≤0.10. Khi world tạm dừng, Tick Manager không chạy. Report dùng thời gian game, không tuyên bố đã ghi số giây thực bị pause.
3. Capsule/Camera/MaxWalkSpeed vẫn khớp; đang Moving On Ground. Falling hoặc None khi Running là invalid fixture, không dùng để so bề rộng.
4. X nằm trong [−2,3302], FootZ trong [−1,5], |Lateral|≤Width/2−Radius+2. Đây là cổng số học, không phải bằng chứng capsule không chạm tường.
5. DeltaXY≤300×Gap+2. Vượt ngưỡng là POSITION_DISCONTINUITY. Có thể do teleport hoặc tác động ngoài hợp đồng; không khẳng định duy nhất nguyên nhân.
6. Rows.Num<SampleCapacity. Buffer đầy là BUFFER_FULL; không xóa đầu array rồi giả report còn nguyên.
7. Với sample hợp lệ, xét thời hạn và đích theo mục 8.4.

Lỗi ở bước 2–6 giữ LastSample hợp lệ cuối. Terminal lưu TerminalTimeSec=Now và field InvalidObserved nếu hiện tại còn đọc được. Không cộng sample invalid vào tổng Path chuẩn. Đếm ValidSampleCount riêng với InvalidObservationCount. Có 600 row không chứng minh 600 row đều hợp lệ.

### 8.3. Cộng số và ghi mốc bắt đầu chuyển động

Với sample hợp lệ, tăng SampleIndex, gán RunSerial, DesiredInput=LastInputVector và các field vừa đọc. AccumulatedPathCm=CandidatePath; MaxLateralAbsCm=max(cũ,abs(Lateral)); MaxGapSec=max(cũ,Gap). Thêm array rồi cập nhật LastSample ở cuối nhánh.

Để quan sát độ trễ bắt đầu, tính DisplacementFromStartXY từ Center tới ReadyPose. Nếu chưa bObservedMotion:

- Khoảng dời≤1 cm: cập nhật LastStillElapsedSec=Elapsed.
- Khoảng dời>1 cm lần đầu: đặt bObservedMotion=true, FirstMotionElapsedSec=Elapsed và giữ khoảng [LastStillElapsedSec,FirstMotionElapsedSec].
- Không gọi đây là thời gian phản xạ chính xác. Nó gồm ngưỡng 1 cm, tăng tốc, lịch input và lấy mẫu; AutoStraight cũng có thể có khoảng này.

Không trừ hai mốc ước lượng rồi báo “thời gian walking chính xác”. Có thể thêm ObservedAfterMotionSec là chênh hai sample có nhãn rõ, nhưng quyết định nền vẫn dựa report gốc và phạm vi đã khai báo.

### 8.4. Vạch đích và khoảng cắt

Không Stop Movement Immediately rồi đọc vị trí mới để quyết định đã tới. Trước tiên dùng snapshot hợp lệ vừa chụp. Nếu Elapsed>45 giây, CloseRun Timeout("DEADLINE_NOT_CONFIRMED"); dù sample mới có LocalX≥3000, chưa chứng minh đã qua trước hạn. Không gán 45 giây như thời gian tới đích.

Nếu chưa hết hạn và LocalX<3000, cập nhật LastBeforeFinishElapsedSec=Elapsed và LastSample; tiếp tục. Nếu LocalX≥3000:

```text
bReached=true
FirstAtFinishElapsedSec=Elapsed
bHasCrossingBracket=bHasPreviousBeforeFinish
Nếu có:
    BracketLo=LastBeforeFinishElapsedSec
    BracketHi=Elapsed
    BracketWidth=BracketHi-BracketLo
CloseRun(Reached,"OBSERVED_AT_FINISH")
```

Khoảng này kẹp một lần chuyển từ trước sang tới/quá mặt phẳng giữa hai sample, theo chuyển động liên tục và các cổng đã giữ. Với ManualWalk, có thể đã cắt rồi lùi trong khoảng không được quan sát; vì vậy không hứa đã xác định lần cắt đầu tiên tuyệt đối. Không nội suy tuyến tính để xóa BracketWidth rồi báo chính xác tới 0.001 giây.

SampledPathCm cuối đi tới sample ở/phía sau vạch, có thể gồm overshoot. Không âm thầm cắt đoạn cuối về X=3000 rồi giữ tên cùng một phép đo. Muốn thêm ước tính cắt đoạn cần field và giả định riêng, ngoài fixture nền.

### 8.5. CloseRun công bố một terminal

CloseRun(Result,Reason) là điểm kết thúc duy nhất. Nếu State không Running hoặc bTerminalPublished=true, return NO_ACTIVE_RUN. Đặt bTerminalPublished=true và State=Terminal trước mọi cleanup/update HUD để event phát sinh không kết thúc lượt lần hai.

Lưu report từ accumulator và snapshot đã có; State khóa phát input, sau đó Stop Movement Immediately, Consume Movement Input Vector và Disable Movement. Không teleport về đầu ngay; giữ vị trí để đối chiếu. Widget nhận Terminal và thông báo nhả phím rồi chọn làn để thử lại.

| Terminal | bReached | Thời gian tới đích | Cách dùng |
|---|---|---|---|
| Reached | true | Upper cùng bracket | Chỉ so khi metadata và điều kiện phù hợp |
| Timeout | false | NOT OBSERVED | Không thay bằng 45 trong median thời gian tới |
| Cancelled | false | NOT OBSERVED | Giữ thao tác, không là lượt hoàn thành |
| Invalid | false | NOT VALIDATED | Khoanh vùng lỗi, không gộp nhóm hợp lệ |

bReached=false không có nghĩa đã chứng minh Character không thể qua. Timeout có thể do ManualWalk không nhấn phím; Invalid có thể do sampling gap. Giữ Reason để không đổ mọi lỗi cho bề rộng.

## 9. HUD, báo cáo và dọn vòng đời

### 9.1. HUD chỉ đọc snapshot

WBP_ScaleReadout có TextBlock cho State/Reason, Lane/Protocol/RunSerial, Elapsed/Bracket, Path/Gap và hướng dẫn. Root không focusable; phần trình bày Hit Test Invisible, không Button trong fixture nền. Vì PC dùng raw key, không để ô nhập text giành WASD mà vẫn nghĩ Character không đi được.

ApplyView(ViewStruct) đặt lại mọi TextBlock, kể cả chuỗi chưa có dữ liệu. Ready ghi “Chưa có lượt”; Running chưa Reached ghi bracket=NOT OBSERVED; Invalid không giữ thời gian Reached từ lượt cũ. Không dùng text binding tự gọi Manager mỗi frame.

Manager PublishView sau đổi state hoặc sau sample, giới hạn trình bày mỗi 0.10 giây game bằng LastViewTime. Bỏ một lần update HUD không được bỏ sample array. Terminal cập nhật ngay, không đợi cửa sổ trình bày. Không cần timer thứ hai.

### 9.2. Định dạng report

Report dùng Print String với Print to Log=true ở Terminal; không in 8.000 row mỗi frame. Nếu cần dump Rows, thêm request chỉ ở Terminal, mỗi thao tác gọi một lần và ghi đúng RunSerial.

```text
LAB=MuseumScaleWalk
SCENE_REV=MuseumScale_R01
CHAR_REV=Walker_R01
RUN=<serial>
LANE=<W400|W240|W120>
PROTOCOL=<AutoStraight|ManualWalk>
ENGINE=<người dựng điền version thực>
MODE=<PIE một người|Standalone>
RESULT=<Reached|Timeout|Cancelled|Invalid>
REASON=<mã lý do>
NOMINAL_LENGTH_CM=3000
VALID_SAMPLES=<count, gồm sample0>
VALID_OBSERVED_PATH_CM=<value>
MAX_ABS_LATERAL_CM=<value>
MAX_GAP_SEC=<value>
FINISH_UPPER_SEC=<value hoặc NOT OBSERVED>
CROSSING_BRACKET_SEC=<lo,hi hoặc NOT OBSERVED>
FIRST_MOTION_BRACKET_SEC=<lo,hi hoặc NOT OBSERVED>
EXPERIENCE_NOTES=<PENDING|RECORDED|NOT PART OF AUTO>
```

Đây là placeholder, không phải log đã chạy. Người dựng ghi engine/build, độ phân giải và chế độ hiển thị trong hồ sơ nếu không tự đọc bằng node. ENGINE=Unknown không thể được suy thành 5.6 chỉ vì bài có link 5.6.

ValidObservedPath luôn ghi tới sample hợp lệ cuối. Chỉ khi Reached nó mới là đường lấy mẫu tới sample quan sát đích; không đổi đường của lượt Invalid thành đường đã tới đích. Tần suất HUD và logging cũng là cấu hình phải giữ khi so.

### 9.3. Không hủy tài nguyên không sở hữu

Manager không spawn Walker hoặc PC nên không Destroy họ trong EndPlay. Nó chỉ xóa Widget mình Create, thu hồi registration còn đúng self và ClearLab trên Walker nếu khớp. Chuyển Closed trước cleanup để không nhận lượt mới.

```text
Manager EndPlay:
    Nếu đã Closed: return
    Nếu đang Running: ghi Interrupted/EndPlay nếu context còn đọc được
    State=Closed
    Nếu Walker valid và Walker.LabRef=self:
        Stop Movement Immediately
        Consume Movement Input Vector
        Clear LabRef
    Nếu PC valid và PC.LabRef=self:
        Clear LabRef
    Nếu Widget valid: Remove from Parent
    WidgetRef=None; PCRef=None; WalkerRef=None
```

Không readback sâu khi world teardown để cố giữ report đẹp. Dữ liệu không đủ thì INTERRUPTED, không sinh Reached. Pawn/PC bị hủy giữa lượt dẫn tới Invalid("CONTEXT_LOST") ở Tick còn hợp lệ của Manager; không bind cặp mới vào RunSerial cũ.

### 9.4. Phiếu trải nghiệm riêng

ManualWalk ghi RunSerial, thiết bị, độ dễ nhận đích, chỗ chỉnh hướng, cảm giác chật/thoáng và điều muốn đổi. Không cần dữ liệu cá nhân nhạy cảm. Hỏi không dẫn dắt: “Đoạn nào bạn phải chỉnh hướng?” thay vì “Làn 120 quá chật phải không?”. Không biến ấn tượng thành contact chưa đo.

AutoStraight chỉ hỗ trợ baseline tự đi và quan sát hình ảnh có giới hạn; không được gọi là bằng chứng người chơi điều khiển dễ.

## 10. Kế hoạch kiểm tra và so sánh

### 10.1. Thứ tự dựng và chạy

Audit geometry rồi Character/Controller, sau cùng Manager/HUD. Compile và xử lý lỗi trước Play; chưa chạy thì runtime NOT RUN. Lượt huấn luyện không vào nhóm so sánh. Sau đó mỗi làn/protocol ba lượt là kế hoạch học tập, không chứng minh thống kê tổng quát.

| Vòng cho từng protocol | Thứ tự làn |
|---|---|
| 1 | W400, W240, W120 |
| 2 | W120, W400, W240 |
| 3 | W240, W120, W400 |

Có 18 lượt nền dự kiến, không phải 18 kết quả. Không gộp Auto/Manual. Giữ Invalid/Cancelled/Timeout; thử lại có serial mới và lý do, không ghi đè.

### 10.2. Giữ kết quả trống và đọc dữ liệu đúng loại

Bảng mỗi lượt có Lane/Protocol/RunSerial/Revision/Result/FinishBracket/Notes. Tất cả khởi đầu NOT RUN, bracket NOT OBSERVED. Không điền 10.0 theo phép tính tay; bổ sung row khi có hồ sơ thực.

Sau này có ba Reached đủ điều kiện cùng nhóm thì có thể báo median UpperSec và min/max BracketWidth, vẫn giữ loại số đo. Chênh 0.02 giây với bracket 0.08 giây chưa đủ để quyết định chỉ từ timing. MaxLateralAbs là độ lệch lấy mẫu, không phải contact count. Auto các làn tương đương chỉ hỗ trợ baseline đi giữa.

Manual W120 lâu hơn có thể do dừng đọc HUD, hiểu phím, sửa hướng hoặc collision. Nối report với ghi chú đúng RunSerial và thử bổ sung; không tự chọn nguyên nhân.

## 11. Nghiệm thu sản phẩm và giới hạn tiếp cận

Các ca dưới đây độc lập, bắt đầu từ nguồn đã audit và một lượt mới trừ khi ghi rõ chuỗi. Phục hồi mọi ca sửa nguồn trước ca tiếp theo. Tất cả hiện là **NOT RUN**.

| Mã | Setup/thao tác | Tiêu chí đối chiếu |
|---|---|---|
| B01 | Đối chiếu ba làn trong Editor | Đúng mặt trong, chiều dài 3000, sàn/trần và scale theo bảng |
| B02 | Prepare W400, không giữ phím | Settling rồi Ready; chưa có một lượt Running |
| B03 | Giữ W rồi Prepare | RELEASE_MOVEMENT_KEYS; không teleport, không tăng serial |
| B04 | Auto W400 đi hết | Một terminal Reached nếu dữ liệu đáp ứng; bracket và sample cuối cùng serial |
| B05 | Auto W240 và W120, lượt riêng | Cùng config/độ dài; không đặt oracle thời gian bằng 10.000 |
| B06 | Manual đi ngang rồi về giữa | Ý định/tổng đường và độ lệch phản ánh sample; không báo số contact |
| B07 | Enter hai lần khi Running | Lần sau bị từ chối, không reset clock/serial/array |
| B08 | Phím số chọn làn khi Running | BUSY; giữ làn, pose và report hiện tại |
| B09 | Auto rồi nhấn A | Invalid MANUAL_INPUT_IN_AUTO, một terminal, không tự chuyển Manual |
| B10 | Manual không đi quá thời hạn | Timeout; FinishUpper NOT OBSERVED, không điền 45 làm thời gian tới |
| B11 | Cancel rồi Prepare/Start | Lượt cũ Cancelled, lượt mới serial khác và mọi bHas... reset |
| B12 | Đổi FOV trong Running bằng công cụ debug | Invalid config; không dùng để so nguồn R01 |
| B13 | Một sample gap vượt 0.10 | Invalid; giữ dữ liệu trước lỗi, không nội suy để báo đạt |
| B14 | SampleCapacity nhỏ cho ca âm | BUFFER_FULL trước khi vượt mảng, không xóa đầu im lặng |
| B15 | Hủy Pawn trong Running | ContextLost, không dereference hỏng hoặc bind Pawn khác |
| B16 | Kết thúc PIE rồi mở lại | Không Widget/registration của phiên cũ, nguồn mới Boot bình thường |

B04–B05 không có nghĩa mặc định chắc chắn Reached. Nếu không đạt, giữ lý do và điều tra fixture. B01 có thể là audit tĩnh được thực hiện riêng; B04 cần bằng chứng chạy. Không lấy một ảnh hành lang để ký cả hai.

**Ranh giới tiếp cận:** fixture hỗ trợ chữ thay màu, không có phản hồi trừng phạt, không có camera rung và không bắt giữ nhiều phím để khởi động. Tuy vậy nó chỉ có bàn phím và camera cố định; chưa chứng minh dùng được bằng gamepad, điều khiển một tay, trình đọc màn hình hoặc cho người nhạy chuyển động. Một menu tùy chỉnh và cách thử với người dùng là công việc riêng cần yêu cầu cụ thể, không được tự đánh dấu hoàn tất từ thiết kế này.

Bàn giao tối thiểu gồm level/asset đúng revision, bảng audit, graph đầy đủ, cấu hình engine/input/display, hồ sơ từng ca, report và ghi chú. Một ca FAIL không bị bù bằng các ca khác PASS. Thiếu kết quả thì để NOT RUN hoặc INCONCLUSIVE có lý do; không xóa khỏi bản bàn giao.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa/đối chiếu |
|---|---|---|
| Khe báo 120 nhưng mặt trong khác | Đo tâm tường hoặc nhầm scale cube; biến độc lập đã sai | Tính mặt trong từ tâm và nửa thickness, audit Top theo B01 |
| Nhân vật nhìn nhỏ trong mọi làn | Scale/camera/eye height hoặc FOV khác hợp đồng; cảm giác không so được | Đọc kích thước hiệu lực và camera, sửa trước revision mới |
| W+D đi nhanh hơn W | Không chuẩn hóa vector chéo; manual path bị lệch hợp đồng | Normalize khi độ dài lớn hơn một, không nhân Dt trước AddMovementInput |
| Auto đi chính xác 10 giây mọi lúc | Graph đang ép transform theo timeline; không còn đo CharacterMovement | Bỏ nội suy vị trí trong Running, giữ input qua movement |
| Lượt mới giữ thời gian cũ | Widget chưa reset hoặc accumulator/bHas... còn; dữ liệu bị gán sai serial | Reset cả view và report tại Start, kiểm B11 |
| Vừa Prepare đã ghi Elapsed | Đồng hồ chạy trong Settling/Ready; thời gian chuẩn bị bị cộng | Chỉ chốt StartTime ở RequestStart, kiểm State từng nhánh |
| Capsule bị bay hoặc Falling | Spawn chồng geometry, collision/mode sai; lượt không hợp lệ | Kiểm pose, mặt sàn, simulation và B02; không tăng tolerance để giấu |
| Thời gian tới bị ngắn vì trigger | Đo mép capsule chạm volume thay tâm qua mặt phẳng khiến phép đo đổi mốc mà nhãn report không đổi | Dùng LocalX của snapshot theo hợp đồng; kiểm vị trí tâm cùng sample, không trộn hai cách |
| Gap lớn nhưng vẫn Reached | Cổng finish chạy trước validate; độ chính xác bị thổi phồng | Giữ thứ tự mục 8.2, B13 phải Invalid |
| Chạy tới đâu cũng báo bên trong | Dùng root làn đang di chuyển hoặc bỏ radius khỏi bounds làm vật ngoài miền vẫn qua cổng hợp lệ | Chốt transform, so root hiện tại với nguồn và kiểm Width/2−Radius+2; không đọc một root mới để che cảnh bị dời |
| Timeout được đưa vào median tới đích | Dùng số giới hạn như số đo; kết luận tốc độ sai | Finish NOT OBSERVED, tách kết quả censored/không hoàn thành |
| Thu đủ ba lượt nên kết luận mọi người thích | Số lặp kỹ thuật bị nhầm bằng chứng trải nghiệm, dẫn tới chốt bề rộng không có dữ liệu về người dùng | Giữ câu hỏi/đối tượng/giới hạn, bổ sung ghi chú có đồng thuận; không suy sự thoải mái từ median thời gian |

Đây là hướng khoanh vùng, không phải chẩn đoán chắc chắn chỉ từ triệu chứng. Sửa một biến, tăng revision khi đổi nguồn và chạy lại ca độc lập. Không vừa đổi bề rộng, tốc độ và FOV rồi chọn một thứ làm nguyên nhân.

## 13. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn thay đổi. Nộp phép tính hoặc bảng quyết định trước khi mở lời giải. Thứ tự đi từ đọc hình học và số đo tới xử lý ngoại lệ, quyền nhận lệnh rồi thiết kế phép so sánh; có thể tự giải trên giấy, không cần bịa một lượt engine để hoàn thành.

### Bài 1 — Đọc mặt trong, không đọc tâm

Một làn có hai tường dày 20 cm, tâm Y=−80 và +80, capsule radius=34. Tính bề rộng thông thủy và phần dư mỗi bên khi ở giữa. Có thể báo “chắc chắn đi thoải mái” từ đó không?

### Bài 2 — Kẹp thời điểm cắt

Một lượt hợp lệ có sample trước ở Elapsed=10.21, X=2996; sample sau ở 10.27, X=3012. Nêu Upper, bracket và chiều rộng bracket. Một người đề nghị báo 10.225 giây là thời gian chính xác; bạn trả lời thế nào?

### Bài 3 — Nhóm dữ liệu

Bạn có A: Auto/W240/R01/Reached; B: Manual/W240/R01/Reached; C: Auto/W240/R02 đã đổi FOV/Reached; D: Auto/W240/R01/Timeout. Chọn các hàng có thể gộp vào cùng nhóm thời gian tới với A. Nêu cách giữ các hàng còn lại.

### Bài 4 — Hai lệnh trong một lượt

RunSerial=7 đang Running ở W400. Người dùng nhấn 3 rồi Enter. Viết trạng thái/serial/làn và các side effect được phép của hai request. Nếu graph teleport sang W120 thì lỗi nằm ở lớp nào?

### Bài 5 — Quyết định thiết kế có giới hạn

Ba lượt Manual/W120 đã hoàn thành, người thử ghi “phải chỉnh ngang khi đọc HUD”. Auto của cả ba làn tương tự. Đội muốn lập tức tăng MaxWalkSpeed để “giảm cảm giác chật”. Đề xuất một thử nghiệm tiếp theo chỉ đổi một biến và chỉ ra kết luận chưa thể đưa ra. Nộp bảng bốn cột: giả thuyết, biến đổi/biến giữ, bằng chứng cần thu, điều kiện hoãn kết luận. Giữ riêng số đo di chuyển và lời người thử, không tạo kết quả giả để điền bảng.

<details>
<summary>Đáp án gợi ý và giải thích bài thực hành</summary>

**Bài 1.** Hai mặt trong ở −70 và +70, rộng 140 cm. Đường kính 68, dư tổng 72, mỗi bên 36 cm. Đây là tính hình học với capsule giữa làn; không xác nhận collision asset, camera hay cảm giác thoải mái. Cần audit và thử đúng hợp đồng.

**Bài 2.** Upper=10.27; bracket=[10.21,10.27], rộng 0.06 giây. Có thể tính một nội suy theo giả định vận tốc trên đoạn nhưng không gọi nó là quan sát chính xác. Bài giữ bracket và không dùng ba chữ số thập phân để giả tăng độ chắc chắn.

**Bài 3.** Không hàng nào trong B/C/D đủ để gộp thành cùng nhóm thời gian tới với A. B khác protocol; C khác nguồn/FOV; D không có thời gian tới quan sát. Giữ cả ba trong bảng có metadata; thu thêm Reached cùng Auto/W240/R01 nếu cần ba lượt hợp lệ, vẫn giữ lần Timeout và lý do.

**Bài 4.** Cả chọn làn lẫn Start đều bị từ chối trong Running. Serial 7, W400, clock và array không đổi; có thể log REJECT cùng lý do. Teleport là lỗi vòng đời/cổng nhận lệnh, không phải bằng chứng W120 chật hay thuật toán thời gian sai. Sửa request guard rồi tạo lượt mới.

**Bài 5.** Ví dụ giả thuyết là vị trí HUD làm người thử phải sửa hướng trong Manual. Giữ W120, movement, FOV và protocol; chỉ di chuyển HUD khỏi vùng nhìn trung tâm theo một revision trình bày mới. Bằng chứng cần thu là report có metadata/serial, ghi chú đoạn chỉnh hướng cùng lượt và điều kiện hiển thị; từng ô quan sát vẫn NOT RUN trước khi thực hiện. Hoãn nếu nguồn thay thêm biến, lượt không hợp lệ hoặc ghi chú không nối được với report. Hoặc giữ HUD và chỉ so bề rộng ở vòng có thứ tự đã ghi; không đổi cả hai cùng lúc. Auto tương tự chỉ kiểm baseline đi giữa; chưa chứng minh HUD là nguyên nhân duy nhất, W120 phù hợp mọi người hoặc tăng tốc sẽ cải thiện trải nghiệm. Lời giải đạt khi đề xuất phân biệt được câu hỏi và giữ điều chưa biết, không phải khi dự đoán một phương án chắc thắng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao MaxWalkSpeed=300 không đảm bảo tuyến 3000 cm có thời gian đo đúng 10 giây?
2. Đường nối các sample XY khác quỹ đạo liên tục ở điểm nào?
3. Một frame có Gap=0.20 nhưng sample X đã qua đích được phân loại thế nào trong fixture?
4. Vì sao Ready dùng MovementMode None không tự là lỗi?
5. Đi hết W120 có chứng nhận khả năng tiếp cận ngoài đời không?
6. Khi chưa chạy Unreal, có thể tuyên bố và bàn giao điều gì?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Đó là trần tốc độ, còn tăng tốc, lịch input, thời điểm Start, dừng và đường thực đều ảnh hưởng. Mốc số học giúp kiểm đơn vị chứ không thay runtime.
2. Nó bỏ hình dạng giữa mẫu và có overshoot tới sample đích. Giữ tên SampledPath, gap và metadata, không gọi là chiều dài chính xác.
3. Invalid vì gap vượt hợp đồng được xét trước finish. Giữ dữ liệu trước lỗi; không báo Reached từ sample không đủ điều kiện.
4. Ready cố ý khóa movement khi chờ; chỉ Running yêu cầu Walking/OnGround. Getter phải đọc trong ngữ cảnh state.
5. Không. Một lần Reached chỉ xác nhận cổng tới đích của Character/camera ảo đó theo hồ sơ hợp lệ. Nó chưa đo khả năng đọc, điều khiển hay cảm giác của người dùng đa dạng; càng không là phép kiểm tiêu chuẩn công trình. Tách kết luận đi qua, thời gian và trải nghiệm thay vì dùng một dấu PASS cho cả ba.
6. Có thể bàn giao thiết kế, dữ kiện, graph và kế hoạch kiểm chứng; chỉ ghi audit/compile nếu thực sự thực hiện. Các kết quả chuyển động, thời gian và playtest phải NOT RUN.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] H1 và câu hỏi bài vẫn là tỷ lệ không gian cùng thời gian đi trong blockout.
- [ ] Ba làn có mặt trong, chiều dài và cap đúng bảng, scale được audit.
- [ ] Render, collision, capsule và camera được phân biệt trong hồ sơ.
- [ ] Character/Camera/Movement đọc đúng config hiệu lực, không chỉ tên template.
- [ ] AutoStraight và ManualWalk không trộn nhóm hoặc đổi giữa lượt.
- [ ] Prepare/Settling/Ready không cộng vào thời gian đi.
- [ ] Một RunSerial chỉ có một terminal; request khi Running không teleport.
- [ ] Mẫu lưu thời gian game và gap; invalid không được cộng như số đo hợp lệ.
- [ ] Finish Upper và bracket còn nhãn, không giả độ chính xác dưới frame.
- [ ] HUD xóa dữ liệu cũ ở cả đường thành công và lỗi.
- [ ] Report/ghi chú trải nghiệm có cùng danh tính nhưng không giả là một loại chứng cứ.
- [ ] EndPlay chỉ dọn tài nguyên sở hữu, không hủy Pawn/PC của hệ khác.
- [ ] Mỗi cổng bàn giao có đúng loại bằng chứng; audit nguồn không thay hàng movement.
- [ ] Nhóm so sánh giữ cùng protocol/revision và lưu cả lượt bị loại với lý do.
- [ ] Runtime chưa chạy giữ NOT RUN; không có benchmark hoặc playtest bịa.
- [ ] Giới hạn thiết bị/camera/khả năng tiếp cận được bàn giao rõ.

## 16. Tài liệu tham khảo

- [Project Setup and Level Blockout — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine?application_version=5.6): đối chiếu workflow blockout, tỷ lệ và công cụ Editor; fixture bài này là thiết kế riêng.
- [UCharacterMovementComponent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent?application_version=5.5): tra MaxWalkSpeed, acceleration và movement mode.
- [APlayerController — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5): tra IsInputKeyDown và nguồn input local.
- [GetScaledCapsuleSize — UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UCapsuleComponent/GetScaledCapsuleSize?application_version=5.8): xác nhận radius/half height đã scale và ý nghĩa chỏm cầu.
- [Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine): tra đơn vị và tùy chọn hiển thị.
- [Actor Ticking](https://dev.epicgames.com/documentation/unreal-engine/actor-ticking-in-unreal-engine): đối chiếu Tick group và giới hạn của việc đọc theo frame.

Các trang không ghim phiên bản ở lần kiểm nguồn mở nhánh 5.9; chúng không xác định engine đang cài của người học. Bài đối chiếu hướng dẫn blockout 5.6 và các API được ghi riêng ở trên. Nếu node/pin khác, ghi version thực rồi tra header/API phù hợp; không nối một node gần tên và gọi là đã xác nhận hành vi.
