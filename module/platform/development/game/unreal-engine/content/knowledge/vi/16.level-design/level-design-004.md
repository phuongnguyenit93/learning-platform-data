# Phân chia điểm bắt đầu, checkpoint và vùng hoàn thành

> **Trọng tâm:** Điểm nhân vật xuất hiện, vị trí được phép quay lại và vùng xác nhận kết thúc là ba hợp đồng khác nhau. Bài này dựng một tuyến tham quan bảo tàng ảo có hai bàn ghi nhận tiến độ. Người dùng có thể quay về bàn đã xác nhận mà không phải làm lại phần trước, nhưng đứng gần cửa ra chưa tự động kết thúc lượt.
>
> **Nguyên tắc cốt lõi:** Chỉ thay đổi tiến độ khi điều kiện của hành động đã được kiểm bằng dữ liệu hiện tại. Khi phục hồi vị trí, phải đọc lại kết quả trước khi công bố “đã quay lại” hoặc xóa tiến độ cho lượt mới.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt điểm khởi tạo Pawn, checkpoint của ứng dụng, điểm đặt lại Pawn và vùng hoàn thành.
- Chuyển một tuyến trải nghiệm thành bảng không gian, điều kiện vào và phản hồi có thể đối chiếu.
- Đặt PlayerStart, hai bàn checkpoint và cửa ra mà không nhầm tâm capsule với điểm chạm sàn.
- Dựng Blueprint giữ tiến độ theo thứ tự, xử lý tương tác lặp và ngăn checkpoint cũ kéo lùi tiến độ.
- Tạo luồng quay lại có khóa lệnh, đọc lại vị trí và nhánh lỗi không giả vờ thành công.
- Phân biệt hoàn thành, quay lại cùng lượt và bắt đầu lượt mới; thiết kế xác nhận xóa tiến độ không gây bất ngờ.
- Lập ca nghiệm thu cho khởi tạo sai chỗ, vùng biên, đích đặt lại bị cản và yêu cầu đến trong lúc phục hồi.

Bài thuộc chương Thiết kế màn chơi của module Unreal Engine với Blueprint và C++. Ví dụ chọn Blueprint để làm rõ luật và vòng đời. Sản phẩm là một bảo tàng hư cấu, không có cơ chế gây hại hoặc hình phạt.

**Giới hạn xác nhận:** đây là đặc tả để người học dựng lại. Chưa có project được biên dịch, chạy Editor/PIE/Standalone, đóng gói hoặc quan sát người dùng kèm bài. Mọi hàng thực nghiệm khởi đầu **NOT RUN**. Tọa độ, ngưỡng và thông điệp là dữ kiện của bài, không phải mặc định hay bảo đảm chung của Unreal.

## 1. Bối cảnh: ba mốc phục vụ ba nhu cầu

Người xem bước vào một gian trưng bày dài. Bàn A xác nhận đã xem khu thứ nhất; bàn B xác nhận đã đi qua phần kế tiếp. Cửa ra cho phép kết thúc sau cả hai bàn. Một phím riêng đưa người xem về mốc đã xác nhận gần nhất, hữu ích khi họ đi lạc hoặc muốn tiếp tục sau một lần gián đoạn trong cùng phiên.

Checkpoint chỉ sống trong world hiện tại. Dừng PIE, mở lại map hoặc đóng ứng dụng tạo phiên mới. Tiếp tục qua ngày khác cần hợp đồng lưu/tải, revision và lỗi đọc riêng; bài không triển khai SaveGame.

### 1.1. Điều gì được giữ, điều gì không?

| Thành phần | Ý nghĩa trong sản phẩm |
|---|---|
| PlayerStart | Nguồn vị trí và hướng ban đầu do GameMode dùng khi tạo Pawn |
| Start mark | Mốc ứng dụng dùng làm nơi quay lại trước khi có checkpoint |
| Checkpoint A/B | Xác nhận tiến độ theo thứ tự, đồng thời chọn mốc quay lại |
| Vùng Finish | Nơi cho phép gửi ý định kết thúc, không tự tạo tiến độ |
| Return | Đưa cùng Pawn về mốc đã ghi, giữ nguyên lượt và tiến độ |
| Restart | Sau xác nhận, đưa Pawn về Start; chỉ xóa tiến độ khi đặt lại được kiểm lại |
| Completed | Kết quả cuối của một lượt; không phải chuyển map hay tự đóng ứng dụng |

Bài chọn E tại bàn để tách đi ngang vùng khỏi ý định ghi nhận. Một thiết kế khác có thể dùng checkpoint tự động.

## 2. Mô hình tư duy: không gian, tiến độ và vòng đời

### 2.1. Điểm bắt đầu không chỉ là một tọa độ

PlayerStart còn thể hiện hướng nhìn dự kiến và cần chỗ đủ cho Pawn. [Player Start Actor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/player-start-actor-in-unreal-engine?application_version=5.6) giải thích vai trò spawn, cảnh báo BADsize và việc tùy chọn Play From Here có thể thay chỗ xuất hiện khi thử trong Editor.

Vì thế, ảnh PlayerStart đứng đúng chưa chứng minh Pawn thật đã xuất hiện đúng. Cần đọc location của Pawn sau khi có quan hệ điều khiển hợp lệ. Nếu đang thử từ camera Editor, bài phải báo sai điều kiện đầu chứ không âm thầm “sửa” lần thử bằng cách dịch Pawn.

### 2.2. Checkpoint là một bản ghi luật, không phải Actor vừa chạm

Một bàn chỉ thành checkpoint có hiệu lực sau khi kiểm ID/instance, quyền Caller, vị trí hiện tại, điều kiện thứ tự và trạng thái cần giữ khi thất bại.

Không lưu Transform tùy ý mỗi lần người dùng bấm E. Bài dùng ba mốc phục hồi đã biên soạn: Start, A và B. Chúng dễ kiểm kê, có chỗ trống xung quanh và không mang theo hướng đứng bất thường lúc bấm.

### 2.3. Vùng hoàn thành xác nhận một quyết định riêng

Đi vào vùng cửa ra chỉ làm xuất hiện gợi ý. Người dùng vẫn có thể quay lại xem. E ở đó mới gửi ý định hoàn thành. Điều kiện Rank=2 phải được xét lại tại thời điểm E, không lấy từ màu của bảng chỉ dẫn hoặc một bool đã lưu lúc BeginOverlap.

Khi hoàn thành, khóa di chuyển và giữ bảng tổng kết; N vẫn cho yêu cầu lượt mới. Không tự chuyển map hoặc tạo thành tích bên ngoài.

### 2.4. Một thao tác dịch vị trí có ba loại bằng chứng

| Lớp | Ví dụ | Chưa chứng minh |
|---|---|---|
| Yêu cầu | Gọi Teleport tới mốc A | Pawn đã đứng ổn định ở A |
| Kết quả tức thời | Node trả true | Location đúng dung sai, hướng nhìn và movement đã phù hợp |
| Đọc lại | Hai mẫu đủ điều kiện sau chuyển động | Mọi map, mọi capsule hoặc tình huống động đều an toàn |

Theo [AActor::TeleportTo, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/TeleportTo?application_version=5.5), engine có thể điều chỉnh vị trí để Actor vừa chỗ và trả false khi không đặt được. Bài vì thế không lấy DesiredLocation làm ActualLocation. Không bật cách bỏ kiểm va chạm chỉ để buộc ca đạt.

## 3. Luồng đầu-cuối và các bất biến

```mermaid
flowchart TD
    A[Đọc fixture và tạo world] --> B[GameMode tạo Pawn tại PlayerStart]
    B --> C[PC tìm đúng Manager và Pawn]
    C --> D{Preflight đủ và đúng Start?}
    D -->|Chưa sẵn trong hạn| C
    D -->|Sai hoặc hết hạn| X[Error với lý do cụ thể]
    D -->|Đúng| E[Touring Rank 0]
    E --> F{Ý định hiện tại}
    F -->|E| G[Đọc foot point và vùng mới]
    G --> H{Luật vùng và thứ tự đạt?}
    H -->|Checkpoint mới| I[Tăng Rank rồi xuất snapshot]
    I --> E
    H -->|Chưa đủ hoặc lặp| J[Giữ tiến độ và giải thích]
    J --> E
    H -->|Finish với Rank 2| K[Completed một lần]
    F -->|R hoặc N đã xác nhận| L[Restoring và khóa lệnh]
    K -->|N đã xác nhận| L
    L --> M[Stop movement và gọi Teleport]
    M --> N{Đọc lại hai mẫu đạt?}
    N -->|Có| O[Commit Return hoặc Restart]
    O --> E
    N -->|Lỗi hoặc hết hạn| X
    X --> P[Giữ hồ sơ và sửa fixture ở phiên mới]
```

Bất biến dùng xuyên suốt:

- Một world của fixture có đúng một Manager và một PC địa phương.
- Manager chỉ điều khiển đúng Character đã bind; hai chiều Controller–Pawn phải còn khớp.
- Rank chỉ thuộc 0, 1 hoặc 2; trong một TourEpoch, nó không giảm.
- Completed chỉ được công bố sau E hợp lệ ở Finish và chỉ một lần mỗi TourEpoch.
- Mỗi RestoreSerial có một kết quả cuối, không có hai terminal.
- Return giữ Rank và TourEpoch; Restart chỉ đổi chúng sau readback đạt.
- HUD chỉ nhận snapshot chữ và số, không tự sửa Rank hay dereference mốc.
- Vùng dùng cho hành động được đọc mới; prompt định kỳ không có quyền xác nhận thay người dùng.
- Error không được tự chuyển lại Touring chỉ vì một frame sau trông bình thường.

## 4. Sản phẩm mẫu: Museum Checkpoint Walk

### 4.1. Danh mục asset và bên sở hữu

| Asset | Loại | Trách nhiệm |
|---|---|---|
| L_CheckpointWalk | Level | Sàn, mốc và tuyến tham quan cố định |
| BP_TourMode | GameModeBase | Chọn class Pawn và PC; spawn khởi đầu qua PlayerStart |
| BP_TourCharacter | Character | Di chuyển template đã thêm cổng quyền; không giữ tiến độ |
| BP_TourPC | PlayerController | Nhận input, bind phiên và sở hữu HUD |
| BP_TourSession | Actor | Luật, Rank, phục hồi, snapshot và báo cáo |
| BP_TourMark | Actor | ID, anchor và vùng tương tác đã biên soạn |
| WBP_TourHUD | UserWidget | Hiện hướng dẫn, tiến độ, kết quả và lý do |
| E_TourState / E_TourMark | Enum | Trạng thái phiên và định danh mốc |
| ST_TourSnapshot / ST_TourReport | Struct | Dữ liệu trình bày và hồ sơ hành động |

Các tên hàm BeginTour, ReadFootSample, ValidateLayout, RequestActivate, StartRestore và Publish dưới đây là hàm bạn tạo theo recipe, không phải lời khẳng định có node Unreal cùng tên.

### 4.2. Hình học phòng và Pawn

Dùng đơn vị cm theo cấu hình thông dụng của Unreal; giữ scale world và component bằng 1 đối với nhân vật và mốc. Mọi mốc có pitch=roll=0, yaw=0.

| Thành phần | Tâm world | Kích thước đầy đủ | Collision |
|---|---|---|---|
| Floor, cube chuẩn cạnh 100 | (1800,0,-10) | (4400,1600,20) | Block Pawn, mặt trên Z=0 |
| Biên trái/phải dọc phòng | (1800,-825,150), (1800,825,150) | (4400,50,300) | Block Pawn |
| Biên đầu/cuối | (-425,0,150), (4025,0,150) | (50,1600,300) | Block Pawn |
| Pawn capsule | Do GameMode sinh | radius 42, half height 96 | Capsule đứng thẳng, scale 1 |
| PlayerStart | (0,0,96), yaw 0 | Theo class | Không BADsize; chỉ một instance |
| Điểm trưng bày phụ | Ngoài các pad và lối đi | Tùy mỹ thuật tối giản | Không chặn pad; ghi revision |

Trong BP_TourCharacter, dùng CharacterMovement đi bộ, Max Walk Speed=300, không crouch, không nhảy trong fixture này; xóa đường gọi Jump khỏi mapping dùng cho bài. Không root motion, moving platform, lực tác động hay script dịch Character ngoài Manager. Camera theo template Third Person, không đổi capsule theo animation.

### 4.3. Mốc và vùng tương tác

Tạo bốn BP_TourMark, gán ref trực tiếp trong Manager:

| MarkId | Actor/Anchor center | Yaw | Vùng foot point theo XY |
|---|---|---|---|
| Start | (0,0,96) | 0 | Chỉ dùng kiểm đầu vào và phục hồi |
| A | (1200,-300,96) | 0 | X 1020..1380; Y -480..-120 |
| B | (2400,300,96) | 0 | X 2220..2580; Y 120..480 |
| Finish | (3600,0,96) | 0 | X 3420..3780; Y -180..180 |

Với A, B và Finish, FootZ phải nằm trong [-8,8]. Các biên trong bảng là đóng: dùng phép <= nhất quán. Tâm capsule lý tưởng ở Z=96; khe sàn nhỏ do movement có thể tồn tại, nên không dùng so sánh float bằng tuyệt đối.

Actor root của Mark đặt tại tâm capsule phục hồi, không phải trên mặt sàn. SceneComponent Anchor là con có relative transform identity. Thêm Arrow để biểu diễn hướng. Thêm BoxPreview ở relative Z=-86, extent (180,180,12), No Collision, chỉ để nhìn pad. BoxPreview không phát overlap và không được dùng làm nguồn luật. Nhãn TextRender đặt lệch ra mép pad, No Collision.

Vùng được tính từ tâm Anchor.XY với half size 180; mặt sàn kỳ vọng là Anchor.Z-96. Vì Anchor ở Z96, mặt sàn là Z0. Cách này giữ hai hệ quy chiếu có tên rõ: Anchor là nơi đặt tâm capsule; vùng tương tác dùng foot point.

Mốc phục hồi của A/B nằm giữa pad. Hãy để một thể tích trống quanh anchor đủ cho capsule và camera. Dùng kiểm tra collision trong Editor và ca runtime riêng; hình pad No Collision không tự chứng nhận khoảng trống.

### 4.4. Vì sao chọn các quyết định này?

| Quyết định | Lý do | Đánh đổi |
|---|---|---|
| Checkpoint chủ động bằng E | Người dùng thấy thời điểm xác nhận; đi ngang không tự ghi | Cần prompt và lời dẫn rõ |
| Rank biểu diễn prefix A→B | Dữ liệu nhỏ, không có tổ hợp “B đã ghi nhưng A chưa” | Không phù hợp tuyến tự do nhiều nhánh |
| Anchor biên soạn riêng | Nơi quay lại có thể audit, hướng nhìn thống nhất | Người thiết kế phải bảo trì pad theo revision |
| Return không respawn | Giữ một Pawn và quan hệ điều khiển đơn giản | Không minh họa việc tạo Pawn mới |
| Readback trước commit Restart | Không xóa tiến độ khi dịch vị trí thất bại | Có thêm trạng thái Restoring và báo lỗi |
| Finish cần ý định riêng | Người dùng có thể ghé cửa rồi quay lại | Cần giải thích khác nhau giữa tới cửa và kết thúc |
| Một world, không SaveGame | Tập trung luật và vòng đời | Không tiếp tục qua lần đóng ứng dụng |

Mẫu chỉ phục vụ fixture này, không tổng quát cho mọi thể loại.

### 4.5. Cổng bàn giao của một lượt đầu-cuối

Các mục 5–10 triển khai cùng một Museum Checkpoint Walk: nguồn đã audit → bind đúng Pawn → ghi tiến độ → xác nhận ý định quay lại hoặc lượt mới → đọc lại placement → công bố kết quả → dọn phiên. Đầu ra bàn giao là level, bộ Blueprint/Enum/Struct, các input mapping và hồ sơ từng ca cùng revision; không chỉ là ảnh nhân vật cạnh bàn B.

| Cổng | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | PlayerStart, bốn Mark/Anchor, capsule, vùng và khoảng trống phục hồi đúng MCW-R01 | Sửa nguồn và audit lại; không dùng bool bLayoutAudited để thay hồ sơ collision |
| Bind | Một PC–Character–Manager, hai chiều sở hữu khớp, foot point đầu hợp lệ trước Touring | Giữ BIND_TIMEOUT hoặc lý do setup; không dịch Pawn về Start để che sai nguồn |
| Ghi tiến độ | Một InputSerial, Foot mới, Region, RankBefore/After và counter của cùng TourEpoch | Từ chối có tên phải giữ Rank; không lấy prompt hoặc vị trí hiện tại làm mốc đã ghi |
| Phục hồi | Một RestoreSerial với Source/Pending tách biệt, bool Teleport và hai row readback đủ điều kiện | Giữ Restoring hoặc Error đúng lý do; không điền Desired vào Actual hoặc xóa Rank trước commit |
| Kết thúc lượt | E tại Finish với Rank2, một COMPLETE; Restart chỉ tạo Epoch mới sau readback | Giữ kết quả cũ khi đặt lại thất bại; không dùng việc đã tới cửa để bỏ qua ý định |
| Chuyển giao | Graph/asset cùng revision, report, HUD đủ field và cleanup đúng owner | Chưa chạy giữ NOT RUN; ảnh kết quả không thay bằng chứng hủy input hay dọn refs |

Bảy lựa chọn ở mục 4.4 có đánh đổi cần giải thích bằng artifact. Chẳng hạn, **Rank prefix** được kiểm bằng C03/C06; **Return dùng cùng Pawn** cần đối chiếu identity trước/sau; **readback trước commit** cần hai row cùng RestoreSerial; **Finish cần E** cần ca đứng tại cửa nhưng chưa kích hoạt. Một trace kỹ thuật không tự chứng minh người xem hiểu các khác biệt đó.

**Ngoại lệ cần bàn giao rõ:** người dùng đã Completed ở Rank2/Epoch5, xác nhận Restart, Teleport trả true nhưng readback không đạt trước deadline. Hồ sơ phải giữ Rank2/Epoch5 và kết quả lượt cũ, ghi một restore lỗi với Desired/Actual có cờ cùng lý do; State hiện tại là Error, không phải Touring của Epoch6. Giữ hàng sai khác và kiểm placement/ownership theo từng biến trong phiên mới. Không gọi một lần teleport ngược là rollback đã xác nhận.

## 5. Dữ liệu Blueprint và hợp đồng hàm

### 5.1. Enum và trạng thái

E_TourMark gồm Start, A, B, Finish. E_TourState gồm AwaitingBind, Touring, Restoring, Completed, Error, Closed. E_RestoreKind gồm Return, Restart. Không gán thứ tự tiến độ bằng chỉ số enum tự động; tạo hàm RankToMark bằng Switch để mapping 0→Start, 1→A, 2→B.

ST_TourSnapshot không có Actor ref:

```text
TourEpoch: Integer
StateText: Text
Rank: Integer
SavedMarkText: Text
NearbyText: Text
ActionHint: Text
StatusText: Text
RestartConfirmText: Text
LastInputSerial: Integer
LastRestoreSerial: Integer
RuntimeEvidence: Text
```

ST_TourReport có các field sau; field số chưa có dữ liệu đi kèm cờ, không giả bằng 0:

```text
TourEpoch, InputSerial, RestoreSerial: Integer
Operation, Kind, Reason, SceneRevision: String
RankBefore, RankAfter: Integer
HasFoot: Boolean
Foot: Vector
RegionText: String
HasDesired, HasActual: Boolean
DesiredCenter, ActualCenter: Vector
DesiredYaw, ActualYaw: Float
AtGameTime: Float
TeleportReturnedTrue: Boolean
GoodReadbackCount: Integer
```

Print String chỉ phục vụ đối chiếu ở Development, không là lưu audit bền vững.

### 5.2. Biến của Manager

| Nhóm | Biến và khởi tạo |
|---|---|
| Refs biên soạn | StartRef, ARef, BRef, FinishRef; SceneRevision=MCW-R01 |
| Binding | BoundPC=None, BoundCharacter=None, BoundMove=None |
| Tiến độ | State=AwaitingBind; Rank=0; TourEpoch=1; CheckpointCommitCount=0; CompletionCount=0 |
| Serial | InputSerial=0; RestoreSerial=0; bRestoreTerminalEmitted=false |
| Xác nhận | bRestartArmed=false; RestartDeadline=0 |
| Prompt | PromptAccumulator=0; NearbyText; LastReason |
| Restore | PendingKind; PendingTargetRef; PendingCenter; PendingYaw; PendingRank; PendingEpoch; RestoreStartTime |
| Readback | GoodReadbackCount=0; LastGoodTime=0; bHasLastGoodTime=false |
| Audit | bLayoutAudited=false; bClosed=false; CachedMarkTransforms và cấu hình |
| Trình bày | LastSnapshot; LastReport |

PendingRank và PendingEpoch là **dự kiến**, không thay cho Rank/TourEpoch hiệu lực. Không bind TextBlock trực tiếp tới các biến Pending.

### 5.3. Hàm nhỏ có thể tự kiểm tra

**ReadFootSample:** trả Ok, Reason, Center, Foot, Velocity, Speed2D, bGrounded và ActorYaw. Kiểm BoundCharacter hợp lệ, Root là CapsuleComponent dự kiến, scale không đổi, BoundMove hợp lệ, hai chiều Controller–Pawn khớp. Đọc Get Actor Location vào biến Center một lần; Get Scaled Capsule Half Height vào H; Foot=Center-(0,0,H). Đọc velocity từ CharacterMovement, Speed2D từ Vector Length XY; bGrounded từ Is Moving On Ground. Dùng Is Valid cho refs trước dereference.

**InMarkRegion:** nhận Foot và một mark đã audit; DX=Abs(Foot.X-Anchor.X), DY tương tự, DZ=Abs(Foot.Z-(Anchor.Z-96)). True khi DX<=180, DY<=180, DZ<=8. Đây là hợp đồng điểm tham chiếu, không phải phép kiểm toàn capsule nằm trong Box hoặc bằng chứng có đường đi tới vùng.

**FindActionRegion:** xét A, B, Finish bằng cùng một Foot snapshot; đếm số true. Count=0 trả None; =1 trả đúng ID; >1 trả AMBIGUOUS_REGION. Không chọn “Actor đầu tiên” để che dữ liệu chồng vùng.

**WithinRestoreTolerance:** XYDistance(ActualCenter,PendingCenter)<=5, Abs(Zdiff)<=5; Abs(NormalizedDeltaYaw)<=1 độ; Speed2D<=2; Abs(Velocity.Z)<=2; bGrounded=true. Đọc thêm Control Rotation, đòi yaw lệch<=1 độ và pitch/roll<=1 độ. Góc camera trình bày có lag vẫn là quan sát riêng. Các ngưỡng phục vụ fixture tĩnh, chưa được hiệu chỉnh bằng chạy thật.

**AuthorizedCaller:** CallerPC đúng BoundPC, PC.Pawn đúng BoundCharacter và Character.Controller đúng BoundPC, Manager chưa Closed. Việc Caller gửi một ref hợp lệ không có nghĩa Caller có quyền.

Các hàm pure chỉ tính từ dữ liệu truyền vào, không thay Rank hoặc phát UI. Hàm đọc engine có thể là impure để buộc lưu snapshot một lần; đừng dùng pure getter bị gọi lặp ở nhiều dây rồi gọi đó là cùng một mẫu.

## 6. Dựng world, binding và nguồn input

### 6.1. GameMode tạo Pawn, Manager không tạo Pawn thứ hai

Tạo BP_TourMode từ GameModeBase. Đặt Default Pawn Class=BP_TourCharacter, Player Controller Class=BP_TourPC. Trong World Settings của L_CheckpointWalk, gán GameMode Override tương ứng. Chỉ giữ một PlayerStart; không đặt thêm Character có Auto Possess Player trong level.

[Game Mode and Game State, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6) mô tả trách nhiệm chọn class và luồng tạo/khởi động Pawn. Bài không thay các hàm spawn mặc định. BP_TourSession chỉ nhận Pawn do luồng ấy tạo, không tự Spawn Actor một Character khác rồi gọi nó là người chơi hiện tại.

Chọn Play từ Default Player Start khi thử ca nền. Nếu dùng SIE không có Pawn điều khiển, hoặc Play From Here ở giữa phòng, ghi đúng chế độ; không dùng ảnh đó để nghiệm thu ca khởi đầu.

### 6.2. ValidateLayout: kiểm đầu vào trước luật

Trong BP_TourSession, tạo ValidateLayout với output Ok/Reason. Gọi trước BeginTour và trước mỗi hành động có thay đổi. Các mục cần kiểm:

1. Bốn ref khác null, khác nhau và là BP_TourMark.
2. MarkId đúng với field chứa ref; không có hai ref dùng chung Actor.
3. Anchor relative identity; root/anchor scale=1; pitch/roll/yaw đúng bảng.
4. Center đúng bảng 4.3 trong dung sai biên soạn 0.1 cm, góc 0.1 độ.
5. Ba vùng hành động không giao nhau; half size đều 180, độ cao sàn đúng.
6. PlayerStart duy nhất có transform theo bảng; không có Pawn đặt tay làm nguồn thay thế.
7. SceneRevision có giá trị, bLayoutAudited do người dựng bật sau kiểm asset/collision.
8. Khi đã bind, transform và cấu hình hiệu lực còn khớp snapshot đã chốt lúc đầu.

Bước 6 có thể làm bằng Get All Actors Of Class PlayerStart một lần khi preflight. Việc audit collision của sàn và khoảng trống pad vẫn cần hồ sơ nguồn; không có một bool tự đặt nào chứng minh hình học đúng.

Khi lỗi, trả tên field như MARK_A_ID_MISMATCH hoặc START_TRANSFORM_MISMATCH. Không tự sửa tọa độ, xóa mốc dư hoặc đổi ID trong runtime để qua preflight.

### 6.3. Bootstrap hữu hạn của PC

PC sở hữu một HUD và duy nhất một phiên bind. Trong BeginPlay:

```text
BeginPlay của BP_TourPC
  nếu không là local controller -> dừng bootstrap với UNSUPPORTED_CONTROLLER
  Create Widget WBP_TourHUD, Owning Player=self -> lưu HUDRef
  nếu không hợp lệ -> báo HUD_CREATE_FAILED, không bắt đầu tour
  Add To Viewport đúng một lần; ApplySnapshot "Đang chuẩn bị"
  Get All Actors Of Class BP_TourSession -> yêu cầu Length=1
  lưu PendingSession từ phần tử duy nhất
  InitDeadline = Get Game Time In Seconds + 2.0
  bTryingBind=true; bBound=false; SessionRef=None
```

Trong Tick của PC, chỉ khi bTryingBind:

- Lấy Now một lần. Nếu Now>InitDeadline, ghi BIND_TIMEOUT, đặt bTryingBind=false và hiện lỗi.
- Lấy Get Pawn, cast BP_TourCharacter; nếu chưa có thì chờ Tick sau trong hạn.
- Nếu Pawn có nhưng Controller khác self, trả lỗi OWNERSHIP_MISMATCH; không chiếm quyền.
- Gọi PendingSession.TryBeginTour(self,Character). Hàm trả Wait, Accepted hoặc Rejected cùng Reason.
- Wait chỉ dùng cho trạng thái chưa grounded trong cửa sổ đầu; dữ liệu mốc sai là Rejected ngay.
- Accepted: lưu SessionRef, bBound=true, bTryingBind=false; nhận LastSnapshot của phiên và áp vào HUD.
- Rejected: dừng bootstrap, không vòng lại vô hạn.

TryBeginTour của Manager kiểm State=AwaitingBind, ValidateLayout, capsule đúng radius/half height, CharacterMovement Walking hoặc chưa sẵn sàng, transform upright, ownership hai chiều và foot point tại Start. Đòi hỏi khoảng cách XY tới Start<=10, Abs(FootZ)<=8, Speed2D<=2. Nếu đã grounded nhưng xuất hiện ở giữa map thì START_LOCATION_MISMATCH, không Wait.

Chỉ sau các kiểm tra mới lưu BoundPC/Character/Move, gán SessionRef cho Character bằng một hàm BindTourSession có guard “đang chưa bind”. Nếu Character đã có session khác thì từ chối, không ghi đè. Manager thêm CharacterMovement vào tick prerequisite của mình, State=Touring, Rank=0, TourEpoch=1 rồi chuẩn bị snapshot đầu.

PC đã có PendingSession trong lúc bootstrap; nó chỉ xử lý snapshot gameplay sau khi SessionRef được nhận. Không để Publish lúc nửa bind gọi tới Widget chưa tạo. TryBeginTour trả snapshot đầu bằng output; các lần Publish tiếp theo mới gọi đường PC.ReceiveSessionSnapshot.

### 6.4. Character là bên nhận input, không là bên giữ checkpoint

Dùng bản BP_TourCharacter riêng từ Third Person Blueprint Template, giữ di chuyển/camera cần thiết.

Tạo IMC_Tour và ba Input Action kiểu Boolean:

| Action | Phím | Event dùng |
|---|---|---|
| IA_TourActivate | E | Started |
| IA_TourReturn | R | Started |
| IA_TourRestart | N | Started |

Thêm IMC_Tour một lần vào Enhanced Input Local Player Subsystem của local player trong đường khởi tạo Character đã có. Lưu bAddedTourContext; EndPlay chỉ Remove Mapping Context nếu chính instance đã thêm. Không xóa mọi context của người dùng.

Trước đường Add Movement Input của IA_Move, thêm Branch CanMoveForTour. Hàm chỉ true khi SessionRef hợp lệ, session bound đúng self, Controller là BoundPC và State=Touring. Khi false, không gọi AddMovementInput. Loại input Jump khỏi fixture. Camera look có thể tiếp tục trong Touring và Completed; khi Restoring, chặn thêm IA_Look để giữ hướng kiểm lại.

Các event E/R/N lấy Controller, cast BP_TourPC rồi gọi RelayActivate, RelayReturn, RelayRestart. PC kiểm bBound và SessionRef trước khi gọi Manager với CallerPC=self. Không để Character truyền một Pawn tùy ý để Manager điều khiển.

Started không gửi lặp mỗi frame khi giữ phím; vẫn cần guard cho hai yêu cầu thật liên tiếp.

### 6.5. Tick của Manager có mục đích rõ

Đặt Tick Group của Manager là Post Physics; khi bind, dùng Add Tick Prerequisite Component với CharacterMovement đã lưu. Tick này không phải tác vụ tìm checkpoint tự động và không gọi Teleport định kỳ.

Nó chỉ làm ba việc:

1. Khi Restoring, thực hiện bước đọc lại ở mục 9.
2. Khi Touring hoặc Completed, hết hạn xác nhận N theo thời gian game.
3. Khi Touring, tối đa mỗi 0.1 giây cập nhật prompt gần vùng từ một ReadFootSample mới.

Prompt 0.1 giây là tối ưu trình bày của fixture, không là độ chính xác của luật. E vẫn tính lại vùng tại thời điểm hành động. Không “bù” các prompt bị bỏ lỡ bằng vòng lặp nhiều lần trong một frame.

## 7. Xác nhận checkpoint và hoàn thành

### 7.1. Đầu vào chung

Tạo hàm BeginInput(CallerPC,Operation) trả Ok và ReportBase. Nó không tự đoán vùng:

- Nếu Closed hoặc Caller không đúng binding, trả từ chối mà không thay Rank.
- Với caller hợp lệ, tăng InputSerial một lần, lấy Now, chụp RankBefore và TourEpoch.
- Kiểm ValidateLayout và hai chiều sở hữu. Mất hợp đồng tĩnh hoặc binding thì EnterError với lý do.
- Hàm hành động quyết định State được phép.
- E và R hủy xác nhận Restart đang mở; N tự xử lý cửa sổ của nó.

Một lệnh bị từ chối có thể tăng InputSerial vì đó là số yêu cầu được ghi nhận, không phải số lần đổi tiến độ. CheckpointCommitCount mới là số lần Rank tăng trong lượt. Đừng đặt hai counter cùng tên “progress”.

### 7.2. RequestActivate: dữ liệu mới thắng prompt cũ

Trong RequestActivate:

```text
BeginInput(CallerPC,"Activate") không đạt -> return
hủy RestartArmed

nếu State=Restoring -> Emit REJECT/BUSY_RESTORING, giữ Rank, return
nếu State=Completed -> Emit REJECT/ALREADY_COMPLETED, return
nếu State khác Touring -> Emit REJECT/STATE_NOT_INTERACTIVE, return

ReadFootSample -> lưu toàn bộ một lần
nếu !Ok -> EnterError(Reason), return
nếu !Grounded hoặc Speed2D>20 hoặc Abs(Velocity.Z)>2
    Emit REJECT/STOP_ON_FLOOR, giữ Rank, return

FindActionRegion(Foot) -> Region
nếu Ambiguous -> EnterError(AMBIGUOUS_REGION), return
nếu None -> Emit REJECT/NO_ACTION_REGION, giữ Rank, return
Switch Region -> ActivateA / ActivateB / CompleteAtFinish
```

Ngưỡng Speed2D<=20 cho phép một dao động nhỏ thay vì đòi float bằng 0. Nếu người dùng đang di chuyển nhanh, HUD nhắc “Dừng trên pad rồi bấm E”. Đây là lựa chọn UX cần kiểm thử; không gán nó thành giới hạn engine.

Hai field HasFoot=true và Foot trong report cho phép giải thích vì sao prompt vừa thấy A nhưng hành động báo None: người dùng có thể đã đi qua biên giữa lần cập nhật prompt và lần bấm. Không sửa luật để lấy prompt cũ làm nguồn sự thật.

### 7.3. Nhánh A và B

ActivateA:

| Rank trước | Quyết định | Rank sau | Mốc quay lại |
|---|---|---|---|
| 0 | Commit A | 1 | A |
| 1 | ALREADY_RECORDED_A | 1 | A |
| 2 | OLDER_CHECKPOINT_KEPT | 2 | B |
| Ngoài miền | Error INVALID_RANK | Giữ hồ sơ | Chưa xác nhận |

Commit A gồm đặt Rank=1, tăng CheckpointCommitCount, LastReason=CHECKPOINT_A_RECORDED, tạo report RankBefore=0/RankAfter=1, rồi Publish. Không có latent node hoặc Delay giữa các setter của cùng quyết định.

ActivateB:

| Rank trước | Quyết định | Rank sau |
|---|---|---|
| 0 | ORDER_REQUIRES_A | 0 |
| 1 | Commit B, tăng CheckpointCommitCount | 2 |
| 2 | ALREADY_RECORDED_B | 2 |

Ở Rank=0, lời nhắc chỉ rõ “Hãy ghi nhận bàn A trước; chưa thay tiến độ”. Không tự dịch người dùng về A hoặc xóa một trạng thái khác. Họ vẫn được tự đi xem trong phòng.

Mốc phục hồi được suy từ Rank bằng RankToMark; không giữ một LastCheckpointRef thứ hai có thể mâu thuẫn. Khi cần report, Manager đọc mapping đúng trong cùng quyết định. Nếu mapping thất bại, đó là lỗi dữ liệu, không chọn mốc gần Pawn nhất.

### 7.4. CompleteAtFinish

Nếu Rank chưa là 2, trả NEED_CHECKPOINTS với nội dung thiếu A/B theo tiến độ. Nếu Rank=2:

1. Xác nhận State vẫn Touring, CompletionCount=0.
2. Đặt State=Completed trước khi gọi các thao tác dừng.
3. Stop Movement Immediately, Consume Movement Input Vector, Disable Movement trên đúng BoundCharacter/Move còn sở hữu.
4. CompletionCount=1; xóa RestartArmed; LastReason=TOUR_COMPLETED.
5. Emit một report loại COMPLETE với Region=Finish, RankBefore=RankAfter=2.
6. Publish bảng tổng kết: “Đã hoàn thành lượt này. N hai lần để bắt đầu lượt mới”.
7. Không gọi Finish lần nữa từ Tick hoặc từ việc vẫn đứng trong pad.

[DisableMovement, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/DisableMovement?application_version=5.5) chuyển movement mode sang MOVE_None. Điều đó khác với chỉ giảm velocity một lần; vì thế lượt mới phải chủ động đặt lại Walking sau khi chuyển vị trí.

Nếu mất binding trước thao tác dừng, EnterError thay vì tác động một Character do controller khác đang giữ. Completed không phải quyền chạm vào mọi Pawn trong world.

## 8. Ý định quay lại và bắt đầu lượt mới

### 8.1. Return giữ nguyên ý nghĩa của checkpoint

RequestReturn dùng BeginInput, hủy RestartArmed rồi:

- Touring: xác định target từ Rank; gọi StartRestore(Return).
- Restoring: REJECT/BUSY_RESTORING, không tăng RestoreSerial.
- Completed: REJECT/FINISHED_NO_RETURN, nhắc dùng N nếu muốn lượt mới.
- Error hoặc AwaitingBind: REJECT/SESSION_NOT_READY.
- Closed: không nhận lệnh.

Ví dụ Rank=1 tại gần B nhưng chưa bấm E: R về A. Vị trí hiện tại không tự tạo checkpoint B. Ngược lại, Rank=2 rồi đi về A vẫn R về B. Tên “gần nhất” ở đây là **mới nhất theo tiến độ**, không phải gần nhất theo khoảng cách.

Trước Rank=1, R về Start nhưng vẫn trong cùng TourEpoch. Báo “Đã quay lại điểm bắt đầu; chưa có checkpoint”.

### 8.2. Restart có xác nhận hữu hạn

RequestRestart được phép từ Touring hoặc Completed. Dùng thời gian game từ Get Game Time In Seconds; bài không hỗ trợ thay time dilation hoặc pause menu trong fixture.

```text
RequestRestart(CallerPC)
  BeginInput(...,"Restart") không đạt -> return
  nếu State=Restoring -> REJECT/BUSY_RESTORING, return
  nếu State không thuộc Touring/Completed -> REJECT/SESSION_NOT_READY, return
  Now = thời điểm đã chụp trong BeginInput
  nếu bRestartArmed và Now < RestartDeadline
      bRestartArmed=false
      StartRestore(Restart)
  ngược lại
      bRestartArmed=true
      RestartDeadline=Now+3.0
      Emit CONFIRM_REQUIRED, Rank không đổi
      Publish "Bấm N lần nữa trong 3 giây để về Start và xóa tiến độ lượt này"
```

Khi Now bằng deadline, coi như hết hạn. Tick có thể chưa kịp xóa cờ, nhưng phép so ngay trong action vẫn quyết định đúng. Nếu không có lần N thứ hai, không dịch Pawn và không xóa Rank. E hoặc R trong cửa sổ đóng xác nhận trước khi xử lý action ấy.

Chỉ gọi StartRestore sau lần xác nhận thứ hai. Không đặt Rank=0 ở lần N đầu, không dựng HUD như thể thao tác đã hoàn tất. Sự khác nhau này cần được thể hiện bằng hai dòng rõ: “đang chờ xác nhận” và “đang đặt lại”.

## 9. StartRestore: đặt lại có kết quả đọc lại

### 9.1. Chuẩn bị giao dịch

StartRestore chỉ được gọi từ hai đường đã kiểm ở mục 8. Kiểm lại State, Rank, layout và binding trước khi tác động Pawn. Chọn PendingRank=Rank nếu Return, hoặc 0 nếu Restart; PendingTargetRef=RankToMark(PendingRank).

Chụp PendingCenter/Yaw từ anchor đã audit. Chụp SourceRank=Rank, SourceEpoch=TourEpoch và PendingEpoch=SourceEpoch đối với Return hoặc SourceEpoch+1 đối với Restart. Lưu chúng trong Manager, không nhận transform do Widget gửi.

Tăng RestoreSerial một lần; bRestoreTerminalEmitted=false; GoodReadbackCount=0; bHasLastGoodTime=false; RestoreStartTime=Now; RestoreLastTick=Now. State=Restoring trước khi di chuyển. Mọi input movement sau đó bị cổng Character chặn.

```text
StartRestore sau preflight
  lưu snapshot pending và source; tăng RestoreSerial
  State=Restoring; hủy RestartArmed
  Publish "Đang quay lại..." hoặc "Đang bắt đầu lượt mới..."
  BoundMove -> Stop Movement Immediately
  BoundCharacter -> Consume Movement Input Vector
  BoundMove -> Disable Movement
  BoundCharacter -> Teleport(PendingCenter, rotator(0,PendingYaw,0))
  lưu Boolean trả về vào TeleportReturnedTrue
  nếu false -> FailRestore(TELEPORT_FAILED), return
  BoundPC -> Set Control Rotation(rotator(0,PendingYaw,0))
  BoundMove -> Stop Movement Immediately
  BoundCharacter -> Consume Movement Input Vector
  BoundMove -> Set Movement Mode Walking
  Emit RESTORE_STARTED, chưa thay Rank/TourEpoch
```

Node cần dùng là **Teleport của Actor**, tương ứng Blueprint-callable K2_TeleportTo trong [AActor API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5). Không dùng node có tên tương tự của một plugin kiểm thử và không đưa tùy chọn bỏ kiểm lấn chỗ vào bài.

Consume Movement Input Vector lấy và xóa vector input tích lũy của Pawn; nó không xóa trạng thái phím đang giữ ở thiết bị. [APawn API, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn?application_version=5.5) là nơi đối chiếu hàm. Cổng IA_Move vẫn cần thiết để frame tiếp theo không tự thêm yêu cầu trong Restoring.

Không Disable Input toàn PC rồi quên bật lại. Không dùng Set Ignore Move Input cộng dồn theo nhiều nhánh nếu không giữ được số lần cân bằng. Bài chọn cổng trong Character và movement mode có đường phục hồi tường minh.

### 9.2. Readback ở Post Physics

Trong Tick của Manager, nếu State=Restoring, gọi UpdateRestoreReadback. Không gọi StartRestore lần nữa. Mỗi Tick chỉ xét một mẫu; không dùng While để tạo hai mẫu từ cùng thời điểm.

Thứ tự của UpdateRestoreReadback:

1. Chụp Now. Nếu bRestoreTerminalEmitted thì return.
2. Nếu binding/layout mất hợp đồng, FailRestore với lý do.
3. Nếu Now-RestoreStartTime>0.75 giây, FailRestore(READBACK_TIMEOUT).
4. Tính Gap=Now-RestoreLastTick. Gap<=0 thì bỏ mẫu, không gọi đó là tiến triển; Gap>0.2 thì FailRestore(READBACK_GAP).
5. Đặt RestoreLastTick=Now. Chưa đủ 0.05 giây từ start thì chờ.
6. ReadFootSample, chụp Center/Velocity/Grounded/Yaw. Nếu đọc không hợp lệ, FailRestore(Reason).
7. So WithinRestoreTolerance theo mục 5.3.
8. Nếu không đạt, reset GoodReadbackCount=0, bHasLastGoodTime=false; giữ Actual vừa đọc để giải thích. Chờ trong deadline.
9. Nếu đạt và chưa có mẫu tốt, GoodReadbackCount=1, LastGoodTime=Now, bHasLastGoodTime=true.
10. Nếu đạt tiếp và Now-LastGoodTime>=0.05, GoodReadbackCount=2; gọi CommitRestore.
11. Nếu chưa cách đủ 0.05, giữ count=1, không tạo thêm bằng chứng giả.

Khoảng cách 0.05 giây là tối thiểu giữa hai mẫu được tính; nó không có nghĩa solver chỉ chạy 20 Hz. Deadline và gap là chính sách quan sát của bài. Ở một máy rất chậm, có thể chưa đủ điều kiện nghiệm thu; không tự làm ngưỡng lớn lên rồi giữ nguyên revision.

Việc đặt Walking không chứng minh ngay grounded. Mẫu sau movement mới xét điều đó. 

### 9.3. CommitRestore: chỉ một điểm đổi tiến độ

Trước commit, kiểm State=Restoring, serial hiện tại còn đúng, SourceRank/SourceEpoch vẫn bằng Rank/TourEpoch hiệu lực và terminal chưa phát. Vì bài không cho các action khác sửa trong Restoring, khác biệt là dấu hiệu có writer ngoài hợp đồng.

- Với Return: giữ Rank, TourEpoch, CheckpointCommitCount và CompletionCount. Bản thân Return chỉ được bắt đầu từ Touring nên CompletionCount đang 0.
- Với Restart: đặt Rank=0, TourEpoch=PendingEpoch, CheckpointCommitCount=0, CompletionCount=0.
- Đặt bRestoreTerminalEmitted=true trước khi Publish hoặc gọi callback trình bày.
- State=Touring; LastReason tương ứng RETURN_READY hoặc RESTART_READY.
- Emit một TERMINAL chứa Desired và Actual, hai mẫu tốt và Rank trước/sau.
- Xóa PendingTargetRef cùng các cờ pending không còn dùng; giữ LastReport để kiểm lại.
- Publish snapshot. Từ frame tiếp theo, input di chuyển lại được chấp nhận.

W đang giữ có thể làm nhân vật đi tiếp sau commit. Đó là điều khiển mới; không so ảnh muộn với report của mốc trước.

### 9.4. FailRestore giữ sự thật, không giữ vẻ ngoài thành công

FailRestore(Reason) trước hết đặt terminal guard, State=Error và hủy RestartArmed. Nếu vẫn sở hữu đúng Character, Stop Movement Immediately, Consume Movement Input Vector và Disable Movement. Nếu binding đã chuyển sang controller khác, chỉ dừng phần việc của phiên, không can thiệp movement của bên khác.

Không sửa Rank hoặc TourEpoch. Không tự quay ngược lần teleport bằng một lệnh teleport khác: vị trí hiện tại có thể đã đổi một phần, và “rollback” không được kiểm cũng là một lời hứa mới.

Báo cáo lỗi phải có:

- Kind=RESTORE_FAILED và reason cụ thể.
- Desired có dữ liệu; Actual có cờ cho biết đã đọc được chưa.
- Boolean tức thời của Teleport.
- GoodReadbackCount, RestoreSerial và Rank vẫn hiệu lực.
- Câu “Chưa xác nhận đã quay lại; tiến độ lượt vẫn được giữ. Kiểm tra fixture rồi chạy phiên mới”.

Nếu Restart được yêu cầu từ Completed rồi thất bại, Rank=2 và CompletionCount=1 vẫn giữ trong hồ sơ, nhưng State hiện tại là Error. Không tiếp tục hiện banner “lượt mới sẵn sàng”. Bài không triển khai chức năng thử phục hồi lỗi nhiều lần trong cùng world.

## 10. HUD, thông điệp và dọn vòng đời

### 10.1. WBP_TourHUD nhận snapshot đầy đủ

Dùng Canvas/Vertical Box và sáu TextBlock:

| Field nhìn thấy | Nội dung |
|---|---|
| StateText | Đang chuẩn bị / Đang tham quan / Đang quay lại / Hoàn thành / Lỗi |
| ProgressText | “Đã ghi 0/2”, “Đã ghi 1/2” hoặc “Đã ghi 2/2” |
| SavedMarkText | Start, A hoặc B cùng ý nghĩa “nơi quay lại hiện tại” |
| NearbyText | Bàn/vùng đang gần theo lần cập nhật prompt |
| ActionHint | E, R, N và hành động khả dụng |
| StatusAndConfirm | Kết quả gần nhất, lỗi hoặc xác nhận N đang chờ |

ApplySnapshot phải cập nhật **mọi field trong một lần gọi**, kể cả placeholder. Không chỉ thay tiêu đề mà để “Đã quay lại B” cũ còn dưới dòng lỗi.

PC.ReceiveSessionSnapshot(Sender,Snapshot) chỉ nhận Sender đúng SessionRef đã bind và HUDRef hợp lệ. Widget không gọi Get All Actors, không lưu ref Pawn và không tự quyết định “đủ hai bàn”. Khi PC chưa bind, nó tự hiển thị snapshot chuẩn bị/lỗi bootstrap riêng.

[UMG Quick Start, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-ui-designer-quick-start-guide-in-unreal-engine?application_version=5.6) cung cấp cách tạo Widget và thêm vào viewport. Bài dùng kỹ thuật giao diện đó với dữ liệu tour riêng, không nhập luật từ ví dụ của trang.

### 10.2. Từ kỹ thuật tới lời nhắc có ích

| Reason | Thông điệp gợi ý |
|---|---|
| NO_ACTION_REGION | “Đứng trên pad A, B hoặc Finish rồi bấm E.” |
| STOP_ON_FLOOR | “Dừng trên sàn để ghi nhận.” |
| ORDER_REQUIRES_A | “Chưa ghi bàn A; tiến độ chưa thay đổi.” |
| OLDER_CHECKPOINT_KEPT | “Bàn A đã qua. Nơi quay lại vẫn là B.” |
| BUSY_RESTORING | “Đang kiểm tra vị trí quay lại; chưa nhận thao tác mới.” |
| CONFIRM_REQUIRED | “N lần nữa trong 3 giây để xóa tiến độ lượt này.” |
| READBACK_TIMEOUT | “Chưa xác nhận vị trí. Tiến độ vẫn giữ; cần kiểm tra phiên thử.” |
| TOUR_COMPLETED | “Đã hoàn thành. N hai lần để bắt đầu lượt mới.” |

### 10.3. EndPlay và mất quyền sở hữu

Manager.CloseSession là idempotent:

1. Nếu bClosed đã true, return.
2. Lưu bWasRestoring=(State=Restoring), rồi đặt bClosed=true, State=Closed trước mọi callback.
3. Nếu bWasRestoring và chưa có terminal, ghi RESTORE_INTERRUPTED một lần, không commit pending.
4. Hủy xác nhận và xóa pending; ngừng Tick cần thiết.
5. Gỡ tick prerequisite nếu CharacterMovement còn hợp lệ.
6. Nếu hai chiều Controller–Pawn vẫn khớp, dừng movement; không dùng AuthorizedCaller ở đây vì bClosed đã true, không đụng Pawn đã chuyển controller.
7. Xóa SessionRef của Character chỉ khi nó còn trỏ về self.
8. Gửi snapshot đóng nếu PC/HUD còn sống; sau đó bỏ refs do Manager giữ.

PC.EndPlay đặt bTryingBind=false, chỉ CloseSession nếu SessionRef đúng phiên nó đã mở; Remove From Parent HUDRef nếu chính nó đã tạo rồi đặt None. Character.EndPlay xóa context mình đã thêm và bỏ SessionRef. Không Destroy Actor các Mark hay floor mà phiên không tạo.

Nếu Pawn/PC mất giữa lượt trước EndPlay của Manager, Tick hoặc action tiếp theo phát hiện binding invalid thì EnterError. EnterError hủy xác nhận, đóng công bố pending như lỗi nếu cần và giữ hồ sơ. Không Get Player Character lần nữa rồi bind lén vào Pawn thay thế.

## 11. Nghiệm thu đầu-cuối và hồ sơ bằng chứng

### 11.1. Lắp và phân loại kết quả

Dựng map/Mark → Enum/Struct → Character/PC → Manager → HUD/input; compile từng Blueprint trước runtime. Lượt nền: Start → A/E → B/E → Finish/E → N hai lần → Start với Epoch mới. Thử Return từng Rank trong ca riêng.

NOT RUN là chưa chạy; PASS là có bằng chứng đúng tiêu chí; FAIL là quan sát trái hợp đồng; INCONCLUSIVE là dữ liệu chưa đủ phân biệt. Compile không thay kiểm luật hoặc quan sát UX.

### 11.2. Ma trận các ca độc lập

Mọi hàng hiện **NOT RUN**. Trừ chuỗi ghi rõ, phục hồi MCW-R01 và dùng world mới mỗi ca.

| Mã | Điều kiện / thao tác | Kỳ vọng cần đối chiếu |
|---|---|---|
| C01 | PIE Default Player Start, nguồn đúng | Touring, Rank0, Start, một Pawn/HUD/Manager |
| C02 | Play From Here ở giữa phòng | START_LOCATION_MISMATCH; không tự dịch về Start |
| C03 | Tới B trước A, dừng rồi E | ORDER_REQUIRES_A, Rank0 |
| C04 | Tới A, dừng rồi E hai lần | Rank1; commit count chỉ 1; lần sau là lặp |
| C05 | A→B, mỗi bàn E một lần | Rank2; commit count 2; mốc quay lại B |
| C06 | Từ C05 về A, E rồi R | Không giảm Rank; Return tới B khi readback đạt |
| C07 | Rank0, đi xa Start rồi R | Về Start trong cùng TourEpoch, Rank0 |
| C08 | Rank1, tới gần B nhưng chưa E, R | Về A; chưa ghi B |
| C09 | Rank1 tới Finish rồi E | NEED_CHECKPOINTS, chưa Completed |
| C10 | Rank2 ở Finish, E hai lần | Một COMPLETE; CompletionCount1; lần sau từ chối |
| C11 | N một lần, chờ quá 3 giây | Không dịch Pawn, không xóa Rank |
| C12 | N, sau 1 giây N nữa | Chỉ sau readback mới Rank0/Epoch+1 tại Start |
| C13 | N rồi E ngoài pad | Xác nhận bị hủy; E trả NO_ACTION_REGION |
| C14 | Trong Restoring gửi E/R/N | BUSY; không tăng RestoreSerial, không action xếp hàng |
| C15 | Chặn kín anchor hiện hành bằng cube Block Pawn | Teleport thất bại hoặc readback không đạt; Error, giữ Rank |
| C16 | Giữ W khi R | Không thêm movement trong Restoring; sau commit có thể đi tiếp |
| C17 | Thay transform Mark sau bind | LAYOUT_CHANGED/Error, không dùng anchor mới âm thầm |
| C18 | Mất Pawn/controller giữa restore | Một terminal lỗi; không tác động Pawn thay thế |
| C19 | Đóng world khi Restoring | Không commit pending; không HUD/context của phiên cũ còn được phiên giữ |
| C20 | Restart từ Completed nhưng pad Start bị chặn | Không xóa Rank2/Epoch cũ; không báo lượt mới sẵn sàng |

C15 là biến thể nguồn có chủ ý: cube bao kín vùng có thể đặt capsule trong dung sai, ví dụ tâm tại anchor, kích thước (600,600,600), Block Pawn. Không thay response của Pawn để “sửa” phép thử. Nếu engine vẫn báo thành công và readback đạt, cần kiểm cube/shape/collision hiệu lực; không mặc định ca âm đã được dựng đúng.

### 11.3. Dữ liệu biên có thể tính tay

Với A, Foot=(1020,-300,0) ở đúng biên X nên đạt vùng; (1019.9,-300,0) không đạt. Foot=(1200,-300,8) đạt biên Z, còn Z=8.1 không đạt. Những ví dụ này chỉ kiểm hàm hình học theo dữ kiện, không phải log từ engine.

Với xác nhận N tại Now=10 và Deadline=13: lần hai ở12.9 thuộc cửa sổ, ở13 không thuộc. Với hai mẫu restore tốt tại 20.06 và 20.09, chưa đủ 0.05; mẫu tốt tiếp tại 20.12 mới đủ khoảng cách để tính mẫu thứ hai. Nếu có mẫu không đạt giữa chúng thì chuỗi tốt phải bắt đầu lại.

Đừng ép Pawn đứng ở tọa độ biên bằng công cụ Editor rồi gọi kết quả đó là chuyển động gameplay bình thường. Có thể dùng dữ liệu dựng để kiểm hàm pure, còn việc điều khiển và placement cần ca runtime riêng.

### 11.4. Hồ sơ tối thiểu và bàn giao

Ghi EngineVersion, chế độ chạy, map/SceneRevision, capsule, PlayerStart, các mốc, input mapping, ca thử và người thực hiện. Với mỗi report giữ Epoch/InputSerial/RestoreSerial, Rank trước/sau, Desired/Actual có cờ, thời gian và kết quả.

Đối với readback, cần hai row mẫu thật cùng RestoreSerial, khoảng thời gian, velocity và grounded. Ảnh Pawn cạnh bảng A không thay được hai row ấy; ảnh chỉ hỗ trợ quan sát vị trí và chữ.

Bàn giao cả graph, asset đúng revision, hồ sơ FAIL/INCONCLUSIVE và giới hạn chưa thử. Không loại ca xấu để có bảng toàn PASS. Kết quả kỹ thuật đúng không chứng minh người xem hiểu “Return” khác “Restart”; cần một lượt quan sát UX riêng với câu hỏi cụ thể.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả có thể có | Cách sửa / đối chiếu |
|---|---|---|
| Spawn giữa phòng dù PlayerStart đúng | PIE đang dùng camera hoặc có Pawn đặt tay; ca đầu không còn cùng điều kiện | Chọn Default Player Start, kiểm một Pawn và C01/C02 |
| Chân chìm khi quay lại | Đưa tâm capsule xuống Z0 thay vì96; model và vị trí vật lý bị lẫn | Dùng anchor tâm capsule, đọc Center/Foot và kích thước thật |
| Đi ngang A đã tăng Rank | Overlap hoặc Tick sửa tiến độ ngoài RequestActivate, khiến tiến độ bị ghi dù chưa có ý định | Chỉ cho RequestActivate commit; thử đi ngang và đứng pad không E rồi đối chiếu counter |
| Rank2 về A thành Rank1 | “Bàn vừa chạm” ghi đè tiến độ; Return bị kéo lùi | Switch theo Rank, giữ OLDER_CHECKPOINT_KEPT và C06 |
| Gần B rồi R lại được ghi B | Dùng vị trí hiện tại làm checkpoint thay vì bản ghi | Chỉ mapping từ Rank hiệu lực; đối chiếu C08 |
| Ở cửa là tự hoàn thành | Tick/overlap bỏ qua ý định hoặc Rank, làm lượt đóng khi người xem vẫn muốn tiếp tục | Tách prompt khỏi CompleteAtFinish; kiểm đứng tại cửa không E, C09 và C10 |
| Teleport true nên xóa Rank ngay | Bỏ readback, có thể mất tiến độ dù placement sai | Giữ Pending riêng, commit sau hai mẫu tốt, kiểm C20 |
| Đã Disable nhưng lượt mới không đi được | Đường thành công thiếu Set Walking hoặc cổng Character còn khóa, nên placement đạt mà điều khiển chưa phục hồi | Đọc movement mode và State tại cùng serial; kiểm đường thành công trước khi sửa mapping, không bật input mọi nơi |
| W kéo Pawn trong Restoring | Chỉ xóa velocity trong khi IA_Move vẫn cấp input, khiến readback trôi hoặc hết hạn không do placement | Chặn AddMovementInput và IA_Look theo Restoring; consume pending vector, đối chiếu C16 trước/sau commit |
| N một lần đã xóa | Xác nhận và hiệu lực bị nhập một; người dùng mất phần đã ghi | Chỉ arm lần đầu, tách PendingRank khỏi Rank |
| Một restore có hai kết quả cuối | Timeout và Close cùng ghi trước khi đóng guard, tạo hai kết luận mâu thuẫn cho cùng giao dịch | Đặt terminal guard trước callback/Publish; ghép mọi terminal theo RestoreSerial và thử đóng world giữa restore |
| HUD nói thành công dưới dòng lỗi | Cập nhật thiếu field khiến nội dung cũ còn hiệu lực | ApplySnapshot đầy đủ, dùng placeholder ở mọi nhánh |

## 13. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn thay đổi vào fixture. Nộp quyết định, field thay đổi/giữ và lý do trước khi mở đáp án. Bài 1–2 đọc luật và biên; bài 3–4 xử lý giao dịch cùng bằng chứng; bài 5 tổng hợp một thay đổi thiết kế. Với bài 5, dùng bảng thay đổi → rủi ro mới → ca đối chiếu, không chỉ liệt kê node.

### Bài 1 — Tiến độ khác vị trí

Một lượt có Rank2/Epoch4. Người dùng về pad A, E, rồi R. Lập bảng Rank, mốc quay lại, Epoch và report cần có ở hai hành động. Chưa có bằng chứng readback thì được phép nói gì?

### Bài 2 — Biên hình học

Với vùng B theo bảng4.3, phân loại Foot (2220,300,0), (2219.8,300,0), (2400,480,8), (2400,480,8.2). Giả sử đã grounded và tốc độ đạt. Nếu có hai vùng cùng nhận một Foot sau lỗi biên soạn, nên chọn vùng nào?

### Bài 3 — Xác nhận và tính nguyên tử

Rank1/Epoch7, N tại giây 30, N tại 33.0; sau đó E ở ngoài pad. Tính trạng thái xác nhận, Rank và việc có RestoreSerial mới không. Làm riêng trường hợp N lần hai tại 32.5 nhưng Teleport trả false.

### Bài 4 — Hồ sơ readback

Một Return có Teleport=true. Mẫu tốt tại 40.06, mẫu không đạt tại 40.10, mẫu tốt tại 40.14 và 40.20. Giả sử mọi gap/deadline hợp lệ. Khi nào được commit? Nếu chỉ có ảnh cuối và DesiredLocation thì thiếu gì?

### Bài 5 — Đề xuất checkpoint tự động

Đội thiết kế muốn đi vào pad là tự ghi. Nêu tối thiểu bốn thay đổi ở hợp đồng luật, UX và nghiệm thu; giải thích vì sao không chỉ nối BeginOverlap vào setter Rank. Giữ phạm vi bảo tàng ảo, không thêm luật phạt.

<details>
<summary>Đáp án bài thực hành và lập luận</summary>

**Bài 1.** E ở A giữ Rank2/Epoch4 và mốc B, trả OLDER_CHECKPOINT_KEPT. R tạo restore tới B, giữ Rank/Epoch hiệu lực. Trước readback chỉ nói “đang quay lại”; sau đạt mới RETURN_READY với Actual. Không suy từ vị trí đã đứng gần A.

**Bài 2.** Lần lượt đạt, không đạt, đạt, không đạt vì biên đóng và Z tối đa8. Hai vùng nhận cùng điểm là lỗi AMBIGUOUS_REGION; không chọn ngẫu nhiên hoặc theo thứ tự mảng vì sẽ che lỗi dữ liệu.

**Bài 3.** 33.0 bằng deadline nên N thứ hai mở một cửa sổ mới, không restore; E sau đó hủy cửa sổ và báo NO_ACTION_REGION, Rank1/Epoch7 giữ. Ở nhánh32.5, bắt đầu restore rồi thất bại: Error, Rank1/Epoch7 không đổi, một terminal TELEPORT_FAILED. RestoreSerial tăng vì có một lần bắt đầu thật; chưa có lượt mới.

**Bài 4.** Mẫu 40.10 xóa chuỗi tốt, nên 40.14 là mẫu thứ nhất và 40.20 là thứ hai, đủ 0.06 giây. Commit tại 40.20 nếu ownership/layout còn đúng. Cần Actual, velocity, grounded, yaw, thời gian và cùng serial của hai mẫu; ảnh và Desired không chứng minh readback.

**Bài 5.** Cần nêu rõ lúc tự ghi, phản hồi không cần E, chính sách vào lại/đứng sẵn/teleport vào pad và luật thứ tự. Vẫn cần lọc đúng Pawn, dữ liệu vị trí hiện tại, guard rank đơn điệu và một writer. Thêm ca spawn trong pad, nhiều component overlap, đi qua mép, quay lại pad cũ, restore vào pad và hủy world; xác định có ghi trong Restoring không. Nối setter trực tiếp bỏ qua các hợp đồng ấy và có thể tạo nhiều lần commit từ một hành động. Ví dụ một hàng thiết kế là “teleport vào pad sau Return → vô tình ghi thêm tiến độ → ca bắt đầu Rank1, Return về A và kiểm counter không tăng”. Đây là đề xuất policy cần chốt trước triển khai, không phải kết quả chạy; nếu muốn tự ghi cả khi restore thì phải định nghĩa lại bất biến và nghiệm thu riêng.

</details>

## 14. Câu hỏi tự kiểm tra

1. PlayerStart và mốc Start của ứng dụng khác nhau thế nào?
2. Vì sao không lưu Transform lúc bấm E làm checkpoint trong bài?
3. Boolean true của Teleport chưa đủ cho lời hứa nào?
4. Tại sao Return Rank0 không phải Restart?
5. Vì sao prompt 0.1 giây không được xác nhận vùng thay action?
6. Chưa chạy Unreal có thể báo cáo điều gì?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. PlayerStart tham gia khởi tạo Pawn qua GameMode; Start mark là dữ liệu luật để kiểm vị trí đầu và phục hồi trong cùng world. Bài cho chúng trùng tọa độ nhưng không nhập hai trách nhiệm.
2. Vị trí tùy lúc có thể sát mép, xoay lệch hoặc không còn chỗ trống. Anchor đã biên soạn tạo đầu vào có thể audit; nó vẫn cần kiểm placement thật.
3. Chưa chứng minh vị trí/hướng nằm trong dung sai, movement đã phù hợp hay người dùng đứng ổn định trong cửa sổ yêu cầu. Phải giữ Desired và Actual riêng.
4. Return giữ TourEpoch và tiến độ; Restart tạo Epoch mới và chỉ xóa sau readback. Cùng về một tọa độ không có nghĩa cùng luật.
5. Người dùng có thể rời vùng giữa hai thời điểm. Action phải chụp Foot mới để quyết định; prompt chỉ hướng dẫn.
6. Có thể mô tả graph, oracle tính tay, nguồn tham khảo và kế hoạch. Build, movement, thứ tự thực và UX phải giữ NOT RUN tới khi có bằng chứng tương ứng.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi đúng điểm bắt đầu, checkpoint, vùng hoàn thành.
- [ ] Một PlayerStart, một Pawn, một Manager và một HUD.
- [ ] Capsule42/96, tâm và foot point có tên riêng.
- [ ] Bốn mốc đúng ID, transform, pad và revision.
- [ ] Rank chỉ thay tại commit checkpoint hoặc Restart đã xác nhận.
- [ ] Đi lại bàn cũ không giảm Rank; B trước A bị từ chối.
- [ ] Finish cần E và Rank2; một COMPLETE mỗi Epoch.
- [ ] Return giữ tiến độ và Epoch, không respawn.
- [ ] N lần đầu chỉ arm; đúng biên deadline và đường hủy.
- [ ] Restoring chặn input mới; không xếp hàng ngầm.
- [ ] Readback có hai mẫu thật, thời gian, gap và serial.
- [ ] Restore lỗi giữ Rank, không tự coi rollback đã thành công.
- [ ] HUD cập nhật đủ field; không hứa lưu qua lần đóng ứng dụng.
- [ ] Cleanup theo owner; không tác động Pawn của controller khác.
- [ ] Hồ sơ tách Expected/Observed; mọi ca chưa chạy giữ NOT RUN.
- [ ] Cùng RestoreSerial nối được Source/Pending, bool tức thời, hai mẫu Actual và một terminal.
- [ ] Restart lỗi từ Completed không tạo Epoch mới hoặc banner sẵn sàng; người xem nhận đúng lý do.

## 16. Tài liệu tham khảo

- [Player Start Actor — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/player-start-actor-in-unreal-engine?application_version=5.6): vị trí spawn, BADsize và tùy chọn thử từ Editor.
- [Game Mode and Game State — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6): class mặc định và trách nhiệm khởi tạo Pawn.
- [AActor::TeleportTo — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/TeleportTo?application_version=5.5): kết quả đặt vị trí và kiểm lấn chỗ.
- [AActor API — UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5): K2_TeleportTo và tick prerequisite.
- [DisableMovement — UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/DisableMovement?application_version=5.5): movement mode khi dừng.
- [APawn API — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn?application_version=5.5): input tích lũy và quan hệ điều khiển.
- [UMG Quick Start — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-ui-designer-quick-start-guide-in-unreal-engine?application_version=5.6): tạo Widget, ref và viewport.

Các tài liệu đã được đối chiếu ở nhánh phiên bản ghi trên liên kết. Chưa biết engine thực của người học; hãy kiểm class/node tương ứng trước triển khai. Tên node “Teleport Actor” của plugin kiểm thử không phải thay thế tự động cho Teleport của Actor. Nguồn tham khảo giải thích API, không xác nhận fixture này đã chạy.
