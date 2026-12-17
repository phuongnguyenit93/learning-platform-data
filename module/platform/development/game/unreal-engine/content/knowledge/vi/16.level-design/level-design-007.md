# Kiểm tra lối đi, điểm mắc kẹt và khả năng nhìn thấy thông tin quan trọng

> **Trọng tâm:** Một căn phòng trông thông thoáng trong Editor vẫn có thể cản capsule của nhân vật; một tấm biển có mặt trên màn hình vẫn có thể bị che hoặc không đọc được. Bài này dựng một phòng bảo tàng ảo nhỏ, ghi lại một lượt đi bộ và kiểm các dấu hiệu hiển thị theo từng lớp bằng chứng, thay vì lấy một ảnh đẹp làm nghiệm thu.
>
> **Nguyên tắc cốt lõi:** Tách ba kết luận: hình học cho phép, chuyển động đã quan sát và thông tin đã được người dùng hiểu. Công cụ chỉ phát hiện các điều kiện đã định nghĩa; thiếu tiến triển không tự chứng minh nguyên nhân mắc kẹt, còn trace không bị che không chứng minh chữ dễ đọc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một tuyến đi trong bản vẽ thành hợp đồng về capsule, collision, điểm đầu, điểm kết thúc và cách thu bằng chứng.
- Phân biệt khe hẹp, collision thừa, điều khiển sai và hành vi đứng yên có chủ ý.
- Dựng một Blueprint ghi chuyển động hữu hạn, có danh tính lượt, dữ liệu thiếu và đường kết thúc rõ ràng.
- Kiểm thông tin quan trọng qua các cổng: đúng mặt, phép chiếu, che khuất theo kênh truy vấn và quan sát đọc thực tế.
- Dùng các ca thay đổi đúng một yếu tố để khoanh vùng vấn đề, không sửa đồng thời kích thước người chơi, cửa và camera.
- Bàn giao một báo cáo có thể tái hiện, phân biệt tiêu chí kỹ thuật với kết quả trải nghiệm và giới hạn hỗ trợ tiếp cận.

Bài thuộc chương Thiết kế màn chơi của module Unreal Engine với Blueprint và C++. Phần triển khai chọn Blueprint để người học tập trung vào cách hỏi và kiểm một màn chơi. Các tên hàm Museum Passage Audit dưới đây là hàm cần tạo theo đặc tả, không phải thư viện có sẵn.

**Giới hạn xác nhận:** chưa có project được biên dịch, chạy Unreal Editor/PIE hay đóng gói kèm tài liệu. Bảng ca là thiết kế nghiệm thu; mọi ô runtime khởi đầu **NOT RUN**. Các con số bố cục là dữ kiện của bài, không phải chuẩn tiếp cận kiến trúc ngoài đời hay giá trị Unreal bảo đảm trong mọi cấu hình. Bối cảnh chỉ là đi bộ, đọc biển và dừng trong bảo tàng ảo, không mô phỏng tình huống đối kháng.

## 1. Hỏi đúng câu trước khi dùng công cụ

Câu “người chơi bị kẹt” có thể đang chỉ năm chuyện khác nhau:

| Quan sát ban đầu | Câu hỏi cần kiểm tiếp | Chưa được kết luận |
|---|---|---|
| Nhân vật dừng trước cửa | Khe collision rộng bao nhiêu so với capsule hiệu lực? | Mesh cửa nhìn rộng là đủ |
| Nhân vật trượt dọc một bệ | Collision có trùng bệ nhìn thấy, input đang chỉ về đâu? | CharacterMovement bị lỗi |
| Không tới được marker trong thời gian thử | Có phát input liên tục, có rẽ sai, dữ liệu có bị ngắt? | Không tồn tại đường đi |
| Biển ở trong khung hình nhưng không mở ra được | Mặt biển, collision query và phần bị che khác nhau thế nào? | Chữ không được render |
| Công cụ trả điều kiện hình học đạt nhưng người thử đọc sai | Kích thước chữ, tương phản, HUD, ngôn ngữ và thời điểm có phù hợp? | Người thử đã không chú ý |

### 1.1. Chọn phần thông tin thật sự quan trọng

Biển cần kiểm ghi hai dòng: **CỬA A** và **ĐI THẲNG**. Đây là thông tin cần có trước khi người chơi quyết định đi qua vách. Đèn trang trí có thể bị che một phần mà không làm sai luật; biển chỉ dẫn bị che ở vị trí ra quyết định thì khác.

## 2. Mô hình bằng chứng: ba lớp không thay thế nhau

### 2.1. Hình học và cấu hình

Capsule, collision của vách, bước lên tối đa, tốc độ, góc nhìn và kích thước viewport đều là đầu vào. Chúng phải được đọc hoặc audit từ đúng instance đang thử. Con số ở một Blueprint cha không đủ khi instance con đã override.

Trong [Viewport Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6), Epic tách chế độ Player Collision khỏi Visibility Collision. Hai chế độ phục vụ hai câu hỏi khác nhau: phần nào cản Pawn và phần nào trả lời một truy vấn Visibility. Hình nhìn đẹp ở Lit không thay thế việc xem hai lớp đó.

### 2.2. Chuyển động đã quan sát

CharacterMovement tiếp nhận input, trạng thái và collision để tạo chuyển động. Nó không đơn thuần là “tốc độ nhân thời gian”. Tài liệu [UCharacterMovementComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent?application_version=5.5) mô tả nhiều mode chuyển động và vai trò của vận tốc, gia tốc, input. Bài giới hạn Walking để tránh gom các hợp đồng khác nhau vào một phép thử.

### 2.3. Thông tin được nhìn và hiểu

Cổng hình học của biển chỉ gồm những phép kiểm hữu hạn:

1. Người quan sát ở phía trước mặt biển.
2. Các điểm mẫu có thể chiếu vào vùng màn hình đã chọn.
3. Đường truy vấn tới các điểm mẫu gặp đúng mặt biển trước.
4. Tấm biển chiếm một phần màn hình đủ lớn theo chính sách của fixture.

Sau các cổng đó vẫn cần người đọc nội dung thật, ở điều kiện đầu ra thật. Chữ quá nhỏ, hậu cảnh nhiễu, ngôn ngữ không phù hợp hoặc HUD che lên có thể làm thông tin thất bại. Không dùng Was Recently Rendered làm cờ “người dùng đã nhìn thấy”: tên gọi đó không mô tả việc đọc, hiểu hay chú ý của người chơi.

## 3. Quy trình kiểm tra đầu-cuối

```mermaid
flowchart TD
    A[Chọn một CaseId và revision] --> B[Audit nguồn và cấu hình]
    B --> C{Đầu vào hợp lệ}
    C -->|Không| D[SetupRejected có lý do]
    C -->|Có| E[Khởi tạo một lượt]
    E --> F{Ca lối đi hay biển}
    F -->|Lối đi| G[Ghi input và chân capsule]
    F -->|Biển| H[Chụp view và điểm mẫu]
    G --> I[Phát hiện dấu hiệu ít tiến triển]
    I --> J[Đến vùng đích hoặc hết cửa sổ]
    H --> K[Kiểm mặt và phép chiếu]
    K --> L[Trace từng điểm có danh tính]
    L --> M[Ghi điều kiện hình học riêng]
    J --> N[Đóng một report duy nhất]
    M --> N
    N --> O[Đối chiếu Expected với Observed]
    O --> P[Quan sát đọc và hiểu độc lập]
    P --> Q[Lưu sai khác và quyết định sửa]
    Q --> R[Tạo revision và lượt thử mới]
```

## 4. Sản phẩm mẫu: Museum Passage Audit

### 4.1. Phạm vi và danh mục

Sản phẩm là một level tĩnh có vách ngăn, một bệ trưng bày, một biển, Character điều khiển bằng bàn phím/chuột và công cụ thu báo cáo. Mỗi phiên Play chỉ chạy **một CaseId**, tối đa một lượt. Muốn thử lại thì dừng Play, chọn ca và tạo phiên mới. Không có teleport xuyên cửa để tính thành công, không dùng NavMesh làm oracle cho người chơi.

| Asset | Vai trò |
|---|---|
| L_PassageAudit | Level riêng, không kéo dữ liệu từ map đang phát triển |
| BP_PassageFixture | Toàn bộ hình học, cấu hình ca, sampler và report |
| BP_AuditWalker | Character capsule và camera, chỉ đi bộ/nhìn |
| PC_AuditWalker | Nhận lệnh, tạo HUD và kết nối đúng fixture |
| GM_PassageAudit | Chọn Pawn/PlayerController tương ứng |
| WBP_PassageAudit | Hiển thị snapshot, hướng dẫn và phần che thử nghiệm |
| EAuditCase | P01, P02, P03, V01, V02, V03, V04, V05 |
| EAuditState | Boot, Ready, Capturing, Finished, Error, Closing |
| FWalkRow, FSignRow, FAuditReport | Dữ liệu có danh tính, không để Widget tự đọc cảnh |

### 4.2. Đơn vị và hình học nền

Dùng cm, Actor scale bằng (1,1,1), mặt sàn ở Z=0. Mọi box trong bảng là **kích thước đầy đủ**, không phải extent. Khi gán Box Extent, chia từng chiều cho 2. Các cube hiển thị chỉ là mesh minh họa, đặt No Collision; collision đến từ Box Component tương ứng.

| Phần | Tâm world | Kích thước đầy đủ X,Y,Z |
|---|---|---|
| Floor | (1000,0,-10) | (2600,1200,20) |
| NorthWall | (1000,610,150) | (2600,20,300) |
| SouthWall | (1000,-610,150) | (2600,20,300) |
| WestWall | (-310,0,150) | (20,1240,300) |
| EastWall | (2310,0,150) | (20,1240,300) |
| Vách cửa | X=800, hai cánh theo công thức dưới | X=40, cao=300 |
| Điểm bắt đầu | chân capsule gần (200,0,0) | bán kính chấp nhận XY=40 |
| Vùng đích P | chân capsule gần (1200,0,0) | bán kính XY=50, chênh Z tối đa=5 |
| Tâm biển C | (650,0,152) | mặt hộp (2,200,70) |

Với khe cửa rộng W:

```text
WingLengthY = 600 - W/2
NorthWingCenter = (800, (600 + W/2)/2, 150)
SouthWingCenter = (800,-(600 + W/2)/2, 150)
WingFullSize = (40, WingLengthY, 300)
BoxExtent = WingFullSize / 2
```

Ví dụ W=120 cho hai đoạn tường từ Y=60 tới 600 và từ -600 tới -60. W=60 để lại khe [-30,30]. Hai cánh nối kín với tường biên; không có đường vòng ngoài cánh trong miền fixture. Chưa có mái, nhưng Character không có lệnh nhảy/bay và ca không cho đổi movement mode. Điều này là giả định của fixture, không là luận chứng về mọi cách di chuyển khác.

PlayerStart đặt gần (200,0,88), yaw=0. Character có thể được engine điều chỉnh vị trí khi spawn, nên bước khởi động phải đọc chân thực. Không so vị trí root với Z=0 vì root là tâm capsule.

### 4.3. Character hiệu lực

| Thuộc tính | Giá trị thiết kế |
|---|---|
| Capsule Radius / Half Height | 34 / 88 |
| Scale | (1,1,1), không thay runtime |
| Camera local location | (0,0,64), world dự kiến gần Z=152 khi đứng |
| Camera FOV | 90 độ |
| Camera Use Pawn Control Rotation | bật |
| Constrain Aspect Ratio | tắt, chỉ một viewport/local player |
| Max Walk Speed | 180 cm/s |
| Max Step Height | 30 cm |
| Walkable Floor Angle | 44 độ |
| Orient Rotation to Movement | tắt |
| Use Controller Rotation Yaw | bật |
| Jump/crouch/sprint | không tạo input; không gọi trong graph |
| Root Motion / mô phỏng vật lý capsule | không dùng |

Tổng khoảng dư hình học ở cửa 120 là 120−2×34=52 cm, tương đương 26 cm mỗi bên khi tâm nằm giữa. Khe 60 nhỏ hơn đường kính 68 là 8 cm. Những phép tính đó kiểm quan hệ hình học; chúng không dự đoán mọi cảm giác điều khiển, sai số tiếp xúc hoặc khả năng lọt với một capsule khác.

### 4.4. Các ca hữu hạn

| Ca | Loại | Khác biệt so nền | Câu hỏi |
|---|---|---|---|
| P01 | Lối đi | W=120, không bumper | Có quan sát được lượt đi từ Start qua cửa tới Goal? |
| P02 | Lối đi | Chỉ W=60 | Report có giữ rõ chưa tới đích và điều kiện khe hẹp? |
| P03 | Lối đi | W=120, bật collision bệ lệch | Có khoanh vùng dấu hiệu cản không khớp render? |
| V01 | Biển | W=120, mặt trước, không screen | Các cổng hình học ở view chuẩn trả gì? |
| V02 | Biển | Chỉ bật screen che biển | Trace có trả đúng vật che trong khi projection còn đúng? |
| V03 | Biển | Chỉ đảo mặt biển | Có phân biệt chiếu được với đứng đúng mặt? |
| V04 | Biển | Chỉ giảm chữ và tương phản | Có tránh kết luận “dễ đọc” từ hình học? |
| V05 | Biển | Chỉ bật một panel HUD che giữa | Có nhận ra giới hạn trace world trước UI? |

Trong P03, render bệ là cube tâm (1100,-170,50), size (100,100,100). Collision thử lỗi là box tâm (1100,-70,80), size (200,220,160), tức lấn tới Y=40 trong lối giữa. Nó là lỗi cố ý để học cách đối chiếu, không là một mẫu collision nên dùng. Visual No Collision; BumperBox Block Pawn, Ignore Visibility. P01/P02 và mọi ca V tắt cả visual bệ lẫn BumperBox.

Biển luôn Ignore Pawn để không tạo thêm chướng ngại đi bộ. P01–P03 không chấm visibility của biển; người đi có thể đi xuyên hộp query của biển theo đúng cấu hình này. Tính chất “không cản” phải có trong audit, không suy từ tấm biển trông mỏng.

### 4.5. Vì sao chọn thiết kế này?

- **Tách ca đi và ca biển:** giữ view chuẩn cho phép đối chiếu; vẫn cần vòng tích hợp sau đó.
- **Một ca mỗi phiên:** giảm lỗi reset velocity/camera/report, đổi lại phải quản lý hồ sơ nhiều phiên.
- **Box tường minh:** tính khe và rà extent được; không đại diện mọi mesh phức tạp.
- **Input khác dịch chuyển:** phân biệt đứng yên có chủ ý với dấu hiệu bị cản, không tự chẩn đoán nguyên nhân.
- **Điểm mẫu hữu hạn:** dễ audit nhưng không phủ mọi pixel/chữ/UI.
- **Không có readable=true:** giữ kiểm đọc thật độc lập, tránh lời cam kết ngoài bằng chứng.

### 4.6. Cổng bàn giao của một lượt đầu-cuối

Các mục 5–10 triển khai cùng một Museum Passage Audit, không phải các snippet độc lập. Đầu vào là một CaseId khóa, hình học/collision đúng revision, cặp PC–Walker và viewport đã kiểm; đầu ra là level cùng graph, raw rows, một SUMMARY và hồ sơ đối chiếu. Người nhận đi từ dựng nguồn → Initialize → nhận một Start → chụp dữ kiện → Finish → bàn giao, không lấy một ảnh collision thay toàn bộ chuỗi.

| Cổng bàn giao | Bằng chứng cần nối với nhau | Khi thiếu hoặc không khớp |
|---|---|---|
| Nguồn | Khe cửa, bệ, mặt biển, response và capsule hiệu lực đúng ca/revision | Sửa nguồn rồi tạo phiên mới; không đổi tên P02 thành P01 để hợp thức hóa khe |
| Sẵn sàng | Một fixture, đúng hai chiều sở hữu, HUD và view/viewport đã khóa | Giữ BootError/SetupRejected; chưa có một lượt được thu thành công |
| Nhận ý định | Một Start được nhận, RunId và report mới sau mọi guard | REJECT không tăng RunId hoặc xóa dữ liệu; F lặp không tạo lượt thứ hai |
| Thu mẫu | WalkRows có input/gap hoặc SignRows có view/projection/first component cùng mốc | Giữ reason và phần dữ liệu đã có; không đổi missing thành zero hoặc trộn snapshot |
| Kết thúc | Một SUMMARY, terminal reason đúng, mảng ngừng đổi và input do fixture cấp đã dừng | Không gộp WindowEnded với GoalObserved; thiếu cleanup chưa được gọi là hoàn tất |
| Kết luận | A01–A16 có hồ sơ riêng; hình học, chuyển động và đọc/hiểu tách biệt | Chưa chạy giữ NOT RUN, chưa quan sát người đọc giữ NOT TESTED |

Sáu quyết định ở mục 4.5 phải có dấu vết tương ứng trong artifact. Ví dụ, **tách ca đi/biển** thể hiện ở quyền input và loại row; **một ca mỗi phiên** thể hiện ở bRunEverStarted; **không có readable=true** thể hiện ở hai trường HumanReadability/HumanUnderstanding. Đây là đánh đổi để cô lập câu hỏi, không phải tuyên bố công cụ đã bao quát toàn màn chơi.

**Ngoại lệ cần giữ nguyên:** V05 có thể qua mọi cổng world nhưng panel vẫn che thông tin; bàn giao bGeometricGate và bOverlayDeclared riêng, kèm quan sát đầu ra thực. Không xóa cảnh báo để ảnh “đạt”. Tương tự, một hàng P có gap quá mức phải đi nhánh dữ liệu lỗi trước khi dùng nó làm bằng chứng đích hoặc cửa sổ ít tiến triển.

## 5. Khai báo component, dữ liệu và quyền sở hữu

### 5.1. Component tree của fixture

Tạo BP_PassageFixture kế thừa Actor; đặt Root ở world (0,0,0), rotation 0 và scale 1. Không di chuyển cả fixture sau Initialize.

```text
Root
├─ FloorBox + FloorVisual
├─ NorthWallBox + NorthWallVisual
├─ SouthWallBox + SouthWallVisual
├─ WestWallBox + WestWallVisual
├─ EastWallBox + EastWallVisual
├─ NorthWingBox + NorthWingVisual
├─ SouthWingBox + SouthWingVisual
├─ BumperBox + BumperVisual
├─ ScreenBox + ScreenVisual
├─ SignFaceBox
├─ SignBoardVisual
├─ SignText
├─ SignNormalArrow
└─ StartMarker + GoalMarker + P0 + P1 + P2 + P3 + P4
```

Dùng cube Engine kích thước nguồn 100 cm và scale visual bằng FullSize/100. Box không đi theo scale visual; đặt trực tiếp Box Extent bằng FullSize/2. Mọi visual, TextRender, Arrow và marker là No Collision. Không để một cube mặc định âm thầm tạo collision thứ hai.

| Component collision | Enabled | Object type | Pawn | Visibility |
|---|---|---|---|---|
| Floor, Walls, Wings | Query and Physics | WorldStatic | Block | Block |
| SignFaceBox | Query Only | WorldStatic | Ignore | Block |
| BumperBox khi bật | Query and Physics | WorldStatic | Block | Ignore |
| ScreenBox khi bật | Query and Physics | WorldStatic | Block | Block |
| BumperBox/ScreenBox khi tắt | No Collision | giữ nguyên | không dùng | không dùng |

Capsule của Walker dùng Pawn, Query and Physics, Block WorldStatic; các response khác giữ theo profile đã audit. Không bật physics simulation cho các box. ScreenVisual và SignBoardVisual dùng vật liệu opaque để câu hỏi hình học dễ hiểu; ca không dạy suy visibility qua kính hoặc vật liệu bán trong suốt.

P0 là C. Bốn điểm inset của mặt biển:

```text
P1 = C + (0,-90,-30)
P2 = C + (0, 90,-30)
P3 = C + (0, 90, 30)
P4 = C + (0,-90, 30)
N  = (-1,0,0) ở mặt trước chuẩn
```

Các điểm nằm bên trong hình chữ nhật, không đặt đúng biên để tránh để sai số biên thành chủ đề chính. Năm tia chỉ lấy mẫu tâm và bốn góc inset; vật nhỏ che phần nằm giữa vẫn có thể bị bỏ sót.

SignBoardVisual hiển thị phía trước Box khoảng 2 cm để không z-fight. SignText đặt trên mặt nhìn, căn giữa ngang/dọc và kiểm rằng hai dòng nằm gọn trong panel. World Size chuẩn 20; V04 là 5 và màu chữ gần nền. Font có dấu tiếng Việt phải được kiểm riêng; không giả định mọi font nhập đều có glyph.

V03 đảo SignNormalArrow và SignText 180 độ để mặt có chữ quay đi, đồng thời ghi N=(1,0,0). Hộp query vẫn cùng vị trí/kích thước. Không thay cả vị trí biển lẫn hướng vì sẽ làm ca không còn chỉ kiểm hướng mặt.

### 5.2. Dữ liệu cần tạo

FAuditReport gồm CaseId, RunId, SceneRevision, EngineVersion do người dựng ghi, StartTime, EndTime, State/TerminalReason, StartViewport, EffectiveCapsule, EffectiveSpeed, bReachedGoal, WalkRows, SignRows, LowProgressWindowCount và Unknowns. Expected không nằm chung field với Observed. Chuỗi EngineVersion hoặc SceneRevision rỗng bị từ chối, không tự lấy một tên có vẻ đúng.

FWalkRow:

| Field | Ý nghĩa |
|---|---|
| RunId, Sequence, T | Danh tính lượt, số tăng và game time từ khi Start |
| Foot | Actor Location trừ (0,0,Scaled Half Height), do capsule thẳng đứng |
| VelocityXY, MovementMode | Giá trị đọc thực của cùng Pawn |
| IntentKnown, IntentMagnitude, IntentWorld | Input ứng dụng đã xử lý, không phải lực tiếp xúc |
| InputAge | Tuổi của lần cập nhật input gần nhất |
| Gap | Khoảng game time so hàng trước |
| MaxRadiusInWindow, bLowProgressWindow | Chỉ hợp lệ khi cửa sổ đủ dữ liệu |
| GoalDistanceXY, HeightError | Hai thành phần của cổng đích |

FSignRow có RunId, SnapshotId, T, ViewLocation/Rotation, Viewport, FrontDot, RawProjectionSuccess[5], UV[5], HitComponentLabel[5], bHitExpectedFace[5], SpanU, SpanV, bGeometricGate, bOverlayDeclared và Reason. Nhãn component được chuyển thành chuỗi khi chụp; không giữ raw reference cho Widget dereference về sau.

### 5.3. Biến runtime và bất biến

```text
State = Boot
bInitialized = false
bRunEverStarted = false
bPendingStart = false
bPendingStop = false
bPendingRead = false
PCRef / WalkerRef / HUDRef
CaseLocked / SceneRevisionLocked
RunId = 0
StartTime / LastWalkSampleTime
WalkRows = empty, capacity 256
SignRows = empty, capacity 10
NextWalkSequence = 0
NextSnapshotId = 0
LowProgressWindowCount = 0
bTerminalWritten = false
SamplePeriod = 0.10
MaxAllowedGap = 0.30
RouteDuration = 12.0
ReadDuration = 6.0
```

Hai bất biến quan trọng:

1. Khi bRunEverStarted=true, không có lệnh nào tạo lượt thứ hai trong phiên. Một request bị từ chối không tăng RunId và không xóa report.
2. Chỉ Post Physics Tick của fixture sửa WalkRows/SignRows và kết thúc lượt. Input chỉ xếp ý định; Widget chỉ nhận snapshot.

## 6. Dựng Walker, input và khởi tạo

### 6.1. Walker và input có thể kiểm tra

BP_AuditWalker kế thừa Character, dùng Capsule làm root và Camera attach trực tiếp. Không có Spring Arm, camera shake, thay view target hoặc animation root motion trong fixture. Các tính năng đó hữu ích ở sản phẩm thật nhưng thêm nguồn biến đổi ngoài câu hỏi đang kiểm.

Tạo IA_Move Axis2D, IA_Look Axis2D, IA_Start Boolean, IA_Read Boolean, IA_Stop Boolean và IMC_PassageAudit. Mapping:

| Input | Action | Xử lý |
|---|---|---|
| W/S | Move.Y dương/âm | Swizzle trục; S thêm Negate |
| D/A | Move.X dương/âm | A thêm Negate |
| Mouse XY | Look | cập nhật yaw/pitch, không nhân mouse delta thêm theo thời gian |
| F | Start | Started, một ý định mỗi lần bấm |
| E | Read | Started |
| Q | Stop | Started |

Chỉ tạo các mapping này; không mang nguyên context có Jump/Sprint từ template vào fixture. [Enhanced Input, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6) là nơi đối chiếu Action, Context và event state. Ở đây Started dành cho nút một lần; Move dùng Triggered, còn Completed/Canceled xóa ý định.

Khi Move Triggered:

```text
Nếu Walker không được Fixture cho phép di chuyển:
    ClearMoveIntent()
    return
Axis = Clamp Vector2D Length(ActionValue, max 1)
YawOnly = Make Rotator(0, PC.ControlRotation.Yaw, 0)
Forward = Get Forward Vector(YawOnly)
Right = Get Right Vector(YawOnly)
WorldRequest = Forward * Axis.Y + Right * Axis.X
StoredIntentMagnitude = Length(Axis)
StoredIntentWorld = SafeNormal(WorldRequest)
LastMoveEventTime = Get Game Time in Seconds
Add Movement Input(Forward, Axis.Y)
Add Movement Input(Right, Axis.X)
```

Completed và Canceled gọi ClearMoveIntent: magnitude=0, world=(0,0,0), LastMoveEventTime=Now. Look chỉ chạy khi bLookAllowed=true; gọi Add Controller Yaw Input và Add Controller Pitch Input theo mapping. Dùng giới hạn pitch của PlayerCameraManager hoặc clamp ControlRotation trong phạm vi đã ghi, không cho lật camera. Tuyến P cho phép nhìn; ca V khóa nhìn để giữ phép đối chiếu.

Getter GetAuditIntent trả ba giá trị cùng tuổi input. Nếu tuổi >0.25 giây, sampler ghi IntentKnown=false và không dùng hàng ấy để kết luận cửa sổ có chủ ý di chuyển. Không mặc định input vẫn giữ mãi chỉ vì người chơi đã bấm W trước khi mất focus. Đồng thời không tự kết luận focus đã mất chỉ từ tuổi này; đó là giới hạn quan sát.

### 6.2. PC tạo đúng kết nối một lần

Trong GM_PassageAudit đặt Default Pawn Class=BP_AuditWalker, Player Controller Class=PC_AuditWalker. Trong level chọn đúng GameMode override và một PlayerStart tại điểm bắt đầu. Không đặt sẵn một Pawn có Auto Possess gây instance thứ hai.

PC BeginPlay:

- bBooting=true; BootDeadline=Now+1.0.
- Gọi Get All Actors of Class BP_PassageFixture **một lần**, yêu cầu count=1, lưu LabRef. Nếu count khác 1, báo BOOT_FIXTURE_COUNT và không tìm tiếp mỗi frame.
- Lấy Enhanced Input Local Player Subsystem, thêm riêng IMC_PassageAudit, priority=0, ghi bAddedContext khi đã gọi thành công đường khởi tạo phù hợp.
- Set Input Mode Game Only, không hiện mouse cursor.
- PC Tick khi bBooting: thử lấy Get Pawn, cast Walker, kiểm Get Controller==self. Khi sẵn sàng thì tạo WBP_PassageAudit với Owning Player=self, Add to Viewport, gọi Lab.Initialize(self,Walker,HUD). Deadline hết vẫn thiếu thì BootError, không tiếp tục vô hạn.

Tại Initialize của Lab, kiểm PC/Pawn cùng world và quan hệ sở hữu hai chiều. Nếu một nguồn invalid, không gọi bất kỳ getter nào trên nguồn ấy. Chỉ sau khi tạo đủ HUD mới cho Ready; không để UI xuất chữ “sẵn sàng” trước khi graph đã có đường nhận lệnh.

### 6.3. ApplyCase và xác minh nguồn

Construction Script gọi phần ApplyGeometry để sàn/vách đã có cấu hình trước khi Pawn spawn. Các component đặt Mobility=Movable để phép gán lúc khởi tạo có hiệu lực, dù Object Type vẫn là WorldStatic; không simulate và không di chuyển sau Ready. Initialize đọc CaseId vào CaseLocked, khóa SceneRevision rồi ApplyCase cùng dữ liệu; nó đặt toàn bộ box theo bảng 4.2 và công thức, không chỉ phần khác biệt. Ca lạ đi nhánh UNKNOWN_CASE, không fallback sang P01.

- P01/P03/V01–V05: W=120; P02: W=60.
- BumperBox chỉ bật P03, đúng transform/extent đã nêu.
- ScreenBox chỉ bật V02: tâm (425,0,152), full size (20,160,120). Visual trùng box.
- SignFace luôn ở C, không cản Pawn. N chuẩn -X; chỉ V03 đổi sang +X.
- Biển chuẩn dùng chữ tối trên nền sáng, không phát sáng nhấp nháy. V04 giảm kích thước/tương phản có chủ ý, không đổi Box.
- V05 yêu cầu HUD bật panel giữa; tất cả ca khác tắt panel ấy.

ValidateSetup đọc lại transform box, extent, enabled/response, capsule và view target. So hình học với sai số cấu hình 0.1 cm và scale với 0.001; đây là kiểm dữ liệu thiết kế, không là dung sai nghiệm thu va chạm. Kiểm Front Arrow đúng hướng và các marker đúng năm vị trí.

Get View Target của PC phải là Walker. Get Viewport Size phải có hai chiều dương; không split screen, camera không constrain aspect. Bài dùng [ProjectWorldToScreen, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/ProjectWorldToScreen?application_version=5.5) với bPlayerViewportRelative=false và toàn viewport. Không trộn tọa độ raw pixel với tọa độ đã chia DPI để đặt Widget.

Set Control Rotation=(0,0,0) ở Ready, không mở input di chuyển. Camera có thời gian cập nhật trước khi người dùng bấm F. Nếu view ở lúc bắt đầu còn lệch điều kiện, Start bị từ chối để kiểm lại; không tạo report giả gần đúng.

## 7. Nhận lệnh: một ý định không được thành nhiều lượt

Các Action trong PC chỉ gọi QueueStart/QueueRead/QueueStop trên LabRef đã validate, truyền self làm Caller. Hàm phải kiểm Caller==PCRef và PC vẫn giữ Walker. Không dùng việc nút đã disabled để thay guard nghiệp vụ.

QueueStart:

```text
Nếu State != Ready hoặc bRunEverStarted: REJECT NOT_READY
Nếu bPendingStart: REJECT START_ALREADY_PENDING
Nếu Caller != PCRef: REJECT WRONG_OWNER
bPendingStart = true
Trả QUEUED, chưa trả RUN_COMPLETED
```

QueueRead chỉ nhận trong Capturing và ca V; nếu đã pending thì REJECT READ_ALREADY_PENDING. QueueStop chỉ nhận khi Capturing; trước Start trả NOT_CAPTURING. Chưa có lượt thì không tạo report Outcome=UserStopped.

Fixture Tick đặt Tick Group=Post Physics, bắt đầu bằng kiểm State không Closing. Trong Ready, consume bPendingStart rồi StartCapture. Trong Capturing, ưu tiên bPendingStop → Finish(UserStopped), sau đó kiểm context, xử lý Read và sampling. Khi Finished/Error, không tiếp tục các nhánh thu mẫu.

Tại StartCapture:

1. Revalidate cấu hình trọng yếu và hai chiều sở hữu, CaseId/SceneRevision chưa bị đổi.
2. Đọc chân capsule, yêu cầu nằm trong Start XY≤40, |Foot.Z|≤5, đang Walking.
3. Đọc view từ Get Player View Point của PC; ở ca V yêu cầu gần (200,0,152) trong 5 cm, yaw/pitch gần 0 trong 1 độ. Không đặt view cưỡng bức sau khi đã bắt đầu đo.
4. Lấy viewport; lưu cặp Width/Height. V05 đặt panel từ trước Ready và giữ nguyên.
5. Chỉ sau mọi guard: RunId=1, bRunEverStarted=true, State=Capturing, StartTime=Now, bTerminalWritten=false. Khởi tạo report mới và counters một lần.
6. Cho phép di chuyển/nhìn nếu ca P; ca V giữ cả hai false. Ghi hàng đầu ở T=0 hoặc chụp biển đầu tùy loại.

Start bị từ chối không đổi bRunEverStarted. Người dựng có thể sửa vấn đề khởi tạo của đúng phiên trước khi có lượt; nhưng không thay geometry/CaseId đã khóa. Nếu cần thay nguồn thì dừng Play và tạo phiên mới.

## 8. Sampler lối đi: ghi dữ kiện trước, diễn giải sau

### 8.1. Nhịp thu và thứ tự trong Tick

Fixture không tự kéo Character về tuyến và không gọi Add Movement Input thay người thử. Nó quan sát một lượt điều khiển thủ công. Việc đánh giá kỹ năng điều khiển hay tìm đường của người dùng không phải mục tiêu của công cụ này.

Trong Capturing, mỗi Tick giữ một giá trị Now. Kiểm PC/Pawn/ViewTarget, CaseId/revision và viewport chưa đổi. Nếu context mất hiệu lực, Finish với lý do tương ứng. Thời gian là game time; nếu world bị pause, cửa sổ này không đại diện số giây đồng hồ ngoài đời. Ghi chế độ chạy, không trộn hai loại thời gian.

Đối với ca P, gọi CaptureWalk khi Now−LastWalkSampleTime≥0.10; ở Tick đầu đạt deadline 12 giây cũng force một hàng nếu chưa chụp đúng Now. Không chạy vòng while để bù những mốc đã bỏ lỡ bằng cùng một vị trí cuối. Nếu giữa hai hàng có Gap>0.30, giữ dữ liệu trước lỗi và kết thúc INVALID_SAMPLE_GAP.

```text
Tick Capturing:
    nếu PendingStop:
        PendingStop=false
        Finish(UserStopped)
        return
    nếu !ValidateLiveContext():
        Finish(ContextInvalid)
        return
    Now = GameTime
    nếu Case là P:
        Due = Now-LastWalkSampleTime >= 0.10
        Expired = Now-StartTime >= 12.0
        nếu Due hoặc Expired:
            CaptureWalk(Now) -> RowOK, AtGoal, Error
            nếu !RowOK: Finish(Error); return
            nếu AtGoal: bReachedGoal=true; Finish(GoalObserved); return
        nếu Expired: Finish(WindowEnded); return
    nếu Case là V:
        xử lý PendingRead nếu có
        nếu vẫn Capturing và Now-StartTime >= 6.0:
            chụp terminal sign nếu cần
            Finish(ReadWindowEnded)
```

Ở CaptureWalk, kiểm capacity trước Add. Rows.Num≥256 dẫn tới BUFFER_LIMIT, không bỏ hàng đầu để che quá tải. Với lịch 0.10 và 12 giây, giới hạn 256 dư cho fixture bình thường; vẫn phải có đường lỗi vì dữ liệu cấu hình hoặc đường gọi có thể sai.

### 8.2. Tạo một hàng hợp lệ

Đọc Actor Location, Scaled Capsule Half Height, velocity, Movement Mode và audit intent một lần vào biến local. Tính Foot từ các biến đó, không gọi pure getter nhiều nơi rồi coi chúng chắc chắn là cùng mốc.

Yêu cầu:

- Capsule vẫn thẳng đứng, scale và kích thước không đổi so report đầu.
- Mọi giá trị số hữu hạn; nếu giá trị không hợp lệ, không xuất nó như một tọa độ 0.
- Movement Mode là Walking; mode khác kết thúc UNSUPPORTED_MOVEMENT_MODE. Không lấy một cú rơi ngoài sàn làm thử cửa.
- Foot nằm trong miền sàn thiết kế; nếu ra ngoài miền, báo LEFT_FIXTURE_BOUNDS.
- Viewport không đổi so StartViewport. Dù ca P chủ yếu đo chân, điều kiện camera/UI đổi giữa lượt vẫn là một thay đổi môi trường cần tách phiên.

Sau khi làm đầy row mới, Sequence tăng đúng một, Add vào WalkRows, rồi cập nhật LastWalkSampleTime. T=Now−StartTime chứ không phải Sequence×0.10. Máy có thể chụp tại 0.108, 0.215…; gắn nhãn 0.100, 0.200 sẽ làm người đọc hiểu sai độ đều của quan sát.

Cổng đích:

```text
GoalDistanceXY = Distance2D(Foot, (1200,0,0))
HeightError = Abs(Foot.Z)
AtGoal = GoalDistanceXY <= 50
         AND HeightError <= 5
         AND MovementMode == Walking
```

Ở đây, GoalObserved chỉ có nghĩa đã có một hàng thỏa cổng. Nó không nói người dùng đã không vướng, không đi vòng, không khó chịu hay hiểu đúng biển. Report giữ các dấu hiệu chậm và nhận xét trải nghiệm ngay cả khi GoalObserved.

### 8.3. Cửa sổ ít tiến triển

Giữ tên **LowProgressWindow**, không đặt là StuckCause. Cửa sổ có chủ ý di chuyển cần đủ mọi điều kiện:

1. Tìm anchor là hàng mới nhất có T≤Current.T−1.0.
2. Current.T−Anchor.T nằm trong [1.0,1.30].
3. Mọi khoảng cách thời gian liên tiếp của đoạn không quá 0.30.
4. Mọi hàng có IntentKnown=true, IntentMagnitude≥0.8 và mode Walking.
5. Mọi IntentWorld tạo dot≥0.95 với hướng của anchor; không gom việc đổi hướng qua lại thành một ý định ổn định.
6. Khoảng cách XY lớn nhất từ mọi Foot trong đoạn tới Foot anchor không quá 2 cm.

Nếu thiếu anchor hoặc có input không rõ, ghi WindowEligible=false; MaxRadiusInWindow không được xem là một số đo đủ điều kiện. Nếu đủ thì tính MaxRadius, đặt bLowProgressWindow theo ngưỡng. Counter tăng theo **số cửa sổ được gắn cờ**, không theo số lần kẹt độc lập vì các cửa sổ chồng nhau.

Chọn max bán kính trong đoạn thay vì chỉ lấy khoảng cách đầu–cuối giúp không gắn cờ một người đi ra rồi quay về cùng điểm. Dù vậy, sampling vẫn có thể bỏ qua chuyển động giữa hai hàng. Ngưỡng là bộ lọc hồ sơ để người kiểm quay lại xem, không là chứng cứ rằng toàn bộ thời gian vật thể không chuyển động.

Ví dụ tính từ dữ kiện dựng, **không phải log chạy Unreal**:

| Cửa sổ | Ý định | Foot XY mẫu | Kết luận cho bộ lọc |
|---|---|---|---|
| A | đều hợp lệ, cùng +X | mọi điểm trong bán kính 1.2 cm | có thể gắn LowProgressWindow nếu thời gian/gap đủ |
| B | có một hàng magnitude=0 | như A | không đủ điều kiện ý định |
| C | cùng +X | đi xa 20 cm rồi về | không gắn vì MaxRadius=20 |
| D | cùng +X | như A nhưng gap=0.45 | dữ liệu lượt vi phạm gap; không lấy làm cửa sổ đạt |

Đừng dùng LowProgressWindowCount=0 để tuyên bố không có điểm khó đi. Một góc bệ làm chậm nửa giây hoặc buộc người dùng đổi hướng có thể rất đáng sửa nhưng nằm ngoài chính sách phát hiện này.

### 8.4. Tái hiện và khoanh vùng một dấu hiệu

Khi tìm được row đáng chú ý, lưu Foot, ý định, CaseId và đoạn thời gian liên quan. Quay về Editor đúng revision và làm theo thứ tự:

- Xem Player Collision để tìm hình cản Pawn tại vùng ấy.
- So collision với render mesh, tên component và enabled/response.
- Đọc lại radius/half height hiệu lực, không chỉnh capsule ngay.
- Thử cùng thao tác trong phiên mới; ghi rằng thao tác thủ công không hoàn toàn giống một replay input.
- Chỉ thay một biến nguồn để kiểm giả thuyết, ví dụ sửa BumperBox về trùng visual ở revision R02.

Dùng [Review Collision, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/review-collision-in-your-unreal-engine-game?application_version=5.6) để đối chiếu công cụ chẩn đoán. Tắt debug khi thử trải nghiệm để không vô tình chỉ đường.

## 9. Chụp biển: hình học hữu hạn, không phải máy đọc hiểu

### 9.1. Lấy view và bảo vệ danh tính snapshot

Trong ca V, Walker không được di chuyển hoặc nhìn bằng input. Camera vẫn phải được đọc thực. Dùng Get Player View Point trên PC đã validate; ghi Location/Rotation. Node được mô tả ở [Get Player View Point](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Pawn/GetPlayerViewPoint) là nguồn viewpoint của Controller; trang không ghim phiên bản được đối chiếu ở nhánh 5.8. Nếu engine đang cài khác, kiểm node và target trước khi dựng graph.

Một FSignRow mới phải được tạo rỗng, có flags valid ban đầu false. Không tái sử dụng mảng Hit từ lần trước khi một projection thất bại. Bắt đầu snapshot khi đủ context và SignRows còn chỗ; chỉ tăng SnapshotId khi row đã được làm đầy hợp lệ.

Đọc Size từ Get Viewport Size của UWidgetLayoutLibrary. API [UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Blueprint/UWidgetLayoutLibrary/GetViewportSize?application_version=5.5) trả kích thước game viewport. Hai chiều phải >0, bằng cặp khóa từ lúc Start. Không chọn GetViewportScale rồi chia thêm vào screen coordinates ở một nhánh mà quên nhánh còn lại.

### 9.2. Cổng mặt và phép chiếu

Tính V=Eye−C. Nếu Length(V)≤1 cm, SNAPSHOT_INVALID_VIEW vì phép chuẩn hóa không còn ý nghĩa cho bài. FrontDot=Dot(N,Normalize(V)); mặt đạt khi FrontDot≥0.2 theo chính sách của fixture. Ngưỡng này tránh lấy một góc gần tiếp tuyến thành vị trí đọc chuẩn, không phải định luật chung về TextRender.

Cho mỗi Pi:

```text
ViewForward = Get Forward Vector(ViewRotation)
bInFrontOfView[i] = Dot(ViewForward, Pi-Eye) > 1.0
Project World to Screen(PCRef, Pi, bPlayerViewportRelative=false)
    -> bProjected[i], ScreenXY[i]
nếu bProjected[i] và bInFrontOfView[i]:
    UV[i] = (ScreenX/Width, ScreenY/Height)
    bWithinMargin[i] =
        0.10 <= U <= 0.90 AND 0.10 <= V <= 0.90
ngược lại:
    UVValid[i]=false
    bWithinMargin[i]=false
```

Không chỉ kiểm Boolean của projection: điểm có thể chiếu thành tọa độ ngoài viewport. Không clamp UV vào [0,1] rồi mới kiểm vì sẽ biến điểm ngoài màn hình thành điểm trên biên.

Từ P1–P4 đã project hợp lệ, SpanU=max(U)−min(U), SpanV=max(V)−min(V). Fixture yêu cầu SpanU≥0.10 và SpanV≥0.04. Đây là kích thước của hình chữ nhật điểm mẫu, **không phải kích thước glyph**. Chính vì thế V04 có thể giữ nguyên kết quả này dù người đọc không nhìn ra chữ.

### 9.3. Trace và lỗi Ignore Self rất dễ bỏ qua

Với mỗi Pi, gọi Line Trace By Channel từ Eye tới Pi:

| Pin / chính sách | Giá trị |
|---|---|
| Trace Channel | Visibility |
| Trace Complex | false, các box simple là hợp đồng |
| Actors to Ignore | chỉ WalkerRef |
| Ignore Self | **false** |
| Draw Debug Type | None trong ca chấm; có thể bật riêng khi chẩn đoán |
| Kết quả cần đọc | Boolean, Hit Component, Impact Point nếu có |

Ignore Self phải false vì trace được gọi từ BP_PassageFixture, còn chính fixture cũng sở hữu SignFaceBox, ScreenBox và vách. Giữ mặc định bỏ self sẽ bỏ toàn bộ các component cần kiểm; kết quả “không hit” khi đó không có nghĩa đường đọc thông thoáng.

[LineTraceSingle, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceSingle?application_version=5.5) trả blocking hit đầu trên đoạn theo kênh đã chọn. So **Hit Component == SignFaceBox**, không chỉ Hit Actor==self vì ScreenBox và tường cùng một Actor. Boolean false là NoBlockingHit, không được nâng thành bHitExpectedFace=true.

Bốn điểm Pi ở trong hộp mặt biển nên tia bình thường cần gặp SignFaceBox. Nếu first hit là ScreenBox, ghi đúng tên đó; nếu first hit là một wall, giữ wall. Không tự đưa vật che vào ignore list chỉ để có đủ năm tia xanh.

### 9.4. Tổng hợp có giới hạn

```text
bGeometricGate =
    bFrontFace
    AND mọi bInFrontOfView
    AND mọi bProjected
    AND mọi bWithinMargin
    AND SpanU >= 0.10
    AND SpanV >= 0.04
    AND mọi bHitExpectedFace

HumanReadability = NOT TESTED
HumanUnderstanding = NOT TESTED
bOverlayDeclared = (CaseLocked == V05)
```

Không đưa bOverlayDeclared vào định nghĩa bGeometricGate: V05 được thiết kế để cho thấy một cổng world có thể đúng trong khi UI che nội dung. Report phải hiển thị hai hàng tách biệt, không tự xóa cảnh báo vì Geometry=true. Đồng thời panel che là một yếu tố đã biết của fixture; công cụ không phát hiện mọi widget của một dự án bất kỳ.

V02 screen ở giữa Eye chuẩn và C. Các tia tới những điểm inset đi qua đoạn screen thiết kế, nên first blocking component kỳ vọng là ScreenBox nếu nguồn đúng. Đây là oracle hình học có điều kiện. Trước khi chạy, không ghi rằng đã quan sát cả năm hit.

### 9.5. Snapshot theo yêu cầu và cuối lượt

Start chụp một row; E được queue rồi consume trong Post Physics; cuối cửa sổ chụp một row cuối nếu chưa có row đúng Now. SignRows tối đa 10. Khi đã có 9 row, QueueRead bị từ chối READ_LIMIT_RESERVED_TERMINAL để giữ chỗ cho row cuối. Không bỏ raw row cũ để luôn giữ số lượng dưới giới hạn.

## 10. Kết thúc, HUD và vòng đời

### 10.1. Finish chỉ có một đường công bố

Finish(Reason) bắt đầu bằng guard bTerminalWritten hoặc State không Capturing thì return. Đặt bTerminalWritten=true và chuyển State ra khỏi Capturing trước khi gọi thao tác có thể dẫn tới callback/EndPlay.

Thứ tự:

1. Xóa các pending flag; khóa quyền di chuyển/nhìn của Walker thuộc fixture.
2. Lưu EndTime, TerminalReason, số row, số cửa sổ và bReachedGoal đã được quan sát.
3. Nếu Walker còn hợp lệ và đúng owner, chụp TerminalFoot riêng rồi ClearMoveIntent và Stop Movement Immediately. Không ghi vị trí sau khi stop như thể nó là một mẫu trước stop.
4. Xuất SUMMARY đúng một lần với RunId/revision và trạng thái dữ liệu; publish snapshot terminal cho HUD.
5. Giữ mảng chỉ đọc tới khi phiên kết thúc; mọi F/E/Q sau đó trả FINISHED, không sửa report.

GoalObserved, WindowEnded, ReadWindowEnded, UserStopped, ContextInvalid, BUFFER_LIMIT và INVALID_SAMPLE_GAP là các lý do khác nhau. Không đặt tất cả thành Passed/Failed. “Lượt chạy hết cửa sổ hợp lệ” và “tiêu chí thiết kế đạt” không đồng nghĩa.

### 10.2. HUD không tự quyết định kết quả

WBP_PassageAudit có các TextBlock:

- Header: CaseId, RunId, SceneRevision và State.
- Hint: F bắt đầu; E chụp biển; Q dừng; thử lại bằng phiên Play mới.
- WalkSummary: row count, last Foot, input có rõ không, số cửa sổ ít tiến triển.
- SignSummary: Front/Projection/Margin/FirstHit/Span và Geometry riêng từng dòng.
- EvidenceStatus: “Kỹ thuật: chưa đối chiếu; Đọc/hiểu: NOT TESTED”.
- Terminal: lý do kết thúc hoặc request bị từ chối gần nhất.

Widget chỉ có ApplySnapshot(FAuditView). Nó không giữ reference tới SignFaceBox hoặc tự gọi trace trên Tick. Một request bị từ chối xuất thông báo tạm trong RequestStatus, không ghi đè TerminalReason hay báo cáo của lượt đã xong.

Đặt status góc trái trên, giữ khu giữa không bị che ở V01–V04. V05 có Border opaque ở tâm màn hình rộng 400, cao 180 Slate units, chứa nhãn **PANEL THỬ CHE THÔNG TIN**. DPI có thể thay kích thước pixel của panel nên ghi viewport và UI scale; không tuyên bố panel che đúng một số pixel chỉ từ 400×180. Quan sát thực xác nhận mức che ở điều kiện chạy.

Bài chưa chứng nhận hỗ trợ screen reader. [Supporting Screen Readers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/supporting-screen-readers-in-unreal-engine?application_version=5.6) nêu cơ chế và cảnh báo Experimental; thuộc tính Widget không thay thử toàn luồng trên nền tảng đích.

### 10.3. Đóng phiên và mất reference

PC EndPlay đặt bClosing=true trước, gọi Lab.Close nếu còn hợp lệ. Lab.Close chuyển Closing, tắt Tick/pending, khóa các quyền do mình cấp, giữ terminal phù hợp nếu lượt đang chạy và có thể ghi được. Không phát sinh một lượt mới để ghi lý do đóng.

PC chỉ Remove From Parent HUD do mình tạo và Remove Mapping Context đúng IMC mình thêm; không Clear All Mappings vì có thể xóa context của chức năng khác. Mọi nhánh xử lý cleanup phải chịu được HUD hoặc Pawn đã EndPlay trước.

Nếu Walker bị hủy khi Capturing, Tick phát hiện reference invalid và đóng ContextInvalid, không truy cập camera/getter trên nó. Khi fixture EndPlay trực tiếp, không chờ Tick tiếp theo mới tắt công việc. Không có timer thu mẫu nào còn hoạt động: fixture dùng Tick hữu hạn, còn PC bỏ nhánh boot khi ready/error/closing.

## 11. Lắp, chạy ca và bàn giao bằng chứng

### 11.1. Thứ tự tích hợp

1. Tạo enum/struct, Walker/input, Widget, GameMode, component tree và các hàm đã đặc tả; compile từng asset.
2. Kiểm sàn/collision trong Construction Script, PlayerStart và đúng một fixture. Gán revision/engine/CaseId.
3. PC chỉ tạo HUD một lần; boot chờ Pawn/viewport trong deadline. Initialize đủ nguồn thì bInitialized=true, State=Ready và dừng boot; quá hạn báo lỗi.
4. Thử P01 trước; chưa chạy được giữ NOT RUN. Ca sau dùng Play mới, phục hồi nền và metadata, không đổi CaseId giữa lượt.

Ca P: F bắt đầu, đi thủ công hướng +X qua cửa tới vùng Goal; P03 có thể thử riêng một lượt đi thẳng và một lượt chủ động tránh bệ, mỗi lượt ở phiên mới. Không trộn hai thao tác thành cùng oracle. Ca V: từ view khóa chuẩn, F bắt đầu, E chụp nếu cần, chờ hết sáu giây; Q là thử nhánh dừng riêng.

### 11.2. Ma trận chấp nhận

Tất cả hàng dưới đây có Observed=NOT RUN. “Kỳ vọng” là điều phải đối chiếu, không là kết quả đã có.

| Mã | Setup/thao tác độc lập | Tiêu chí cần bằng chứng |
|---|---|---|
| A01 | P01, đi qua cửa | Có row Goal đúng XY/Z/mode trước SUMMARY GoalObserved |
| A02 | P02, đi thẳng | Giữ WindowEnded nếu chưa tới; không tự sửa capsule hoặc báo lỗi nguyên nhân ngoài dữ liệu |
| A03 | P03, thao tác đi thẳng | Giữ dấu hiệu và vị trí liên quan; so được BumperBox lệch render, không bắt buộc bộ lọc luôn gắn cờ |
| A04 | P01, không bấm hướng | Không xem đứng yên không input là LowProgressWindow có chủ ý |
| A05 | V01, view chuẩn | Đối chiếu riêng mặt, năm projection, span và năm Hit Component |
| A06 | V02 | Projection có thể còn đạt; first hit đúng ScreenBox, không phải SignFaceBox |
| A07 | V03 | FrontDot không đạt; không dùng trace hộp để nói đã đọc mặt chữ |
| A08 | V04 | Hình học có thể giống V01; đọc/hiểu vẫn cần thử riêng |
| A09 | V05 | Geometry và cảnh báo overlay giữ riêng; không tự báo readable |
| A10 | Bấm F hai lần khi đã bắt đầu | Một RunId, một bộ mảng và một SUMMARY |
| A11 | Q giữa lượt | UserStopped, không có mẫu mới sau terminal |
| A12 | Resize viewport khi Capturing | Kết thúc VIEWPORT_CHANGED, không ghép hai hệ tọa độ |
| A13 | Hủy Walker giữa lượt | ContextInvalid, không dereference source đã hết hiệu lực |
| A14 | Cố ý đổi revision/capsule runtime | Từ chối dữ liệu không còn cùng contract |
| A15 | Test dữ liệu gap=0.45 hoặc capacity nhỏ | Nhánh INVALID_SAMPLE_GAP/BUFFER_LIMIT rõ; dữ liệu dựng không gọi là bằng chứng engine |
| A16 | Kết thúc Play trong Capturing | Cleanup đúng owner, không còn context/HUD do PC cũ sở hữu |

Với A01, đạt đích không tự xóa A03 hoặc nhận xét khó điều khiển. Với A05, các cổng có thể cần sửa fixture nếu nguồn không đúng; không tự điền giá trị mong đợi để bảng đủ xanh.

### 11.3. Quan sát đọc và hiểu

Sau vòng kỹ thuật, tạo lượt riêng không debug overlay. Nêu nhiệm vụ trung tính: “Hãy đi tới khu tham quan tiếp theo và cho biết bạn dựa vào thông tin nào.” Không nhắc trước biển CỬA A. Giữ cố định viewport, camera và thiết bị đã chọn; ghi điều kiện hỗ trợ được bật.

Phiếu quan sát gồm mã lượt, revision, điều kiện hiển thị, điểm do dự/quay lại, nội dung người thử tự diễn đạt và giới hạn của thử nghiệm. Không cần ghi danh tính cá nhân để kiểm một biển. Nếu chưa có người thử, trường này là NOT TESTED; người dựng tự đi nhiều lần không thay được nhóm thử độc lập.

### 11.4. Hồ sơ có thể rà lại

```text
CaseId / RunId / SceneRevision / EngineVersion / build-mode
viewport / UI scale / FOV / capsule / movement settings
thao tác thực hiện và các khác biệt so kế hoạch
SUMMARY và raw rows thuộc cùng lượt
ảnh collision hoặc ảnh Lit có mã lượt/revision
Expected / Observed / PASS-FAIL-INCONCLUSIVE-NOT RUN
nhận xét đọc-hiểu riêng / điều chưa kiểm / đề xuất thay đổi
```

Nếu một hàng không đủ metadata, ghi INCONCLUSIVE và nêu phần thiếu. Khi sửa bệ, cửa hoặc biển, tạo revision mới. Bàn giao cả lý do thay đổi lẫn ca cần thử lại để người sau không chỉ thấy một tập asset không biết vì sao đã chỉnh.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả có thể có | Cách sửa / bằng chứng đối chiếu |
|---|---|---|
| Cửa nhìn rộng nhưng không qua | Collision thừa hoặc capsule override làm khe hiệu lực khác hình nhìn, nên sửa mỹ thuật có thể không giải quyết chỗ cản | So Player Collision, extent và scaled radius cùng revision trước khi chỉnh; thử lại cùng thao tác ở phiên mới |
| Điểm Goal không bao giờ đạt | Dùng root Z thay Foot khiến độ cao tâm capsule bị so với sàn, loại cả hàng đã tới đúng XY | Tính Foot từ scaled half height, giữ kiểm XY/Z riêng; đối chiếu raw Foot và GoalDistanceXY |
| Đứng đọc biển bị gọi là kẹt | Chỉ kiểm velocity=0, bỏ input nên dừng có chủ ý bị biến thành lỗi lối đi | Dùng đủ cổng WindowEligible, giữ unknown khác input zero; kiểm riêng A04 trước khi diễn giải counter |
| Đi ra rồi về cũng bị gắn cờ | Chỉ so đầu–cuối bỏ chuyển động giữa đoạn, gắn nhầm nhãn ít tiến triển cho lượt đã đi xa | Dùng max bán kính trong các mẫu, ghi giới hạn sampling |
| P03 luôn cho rằng engine lỗi | Counter cửa sổ chồng nhau bị dùng như tên nguyên nhân, dẫn tới sửa engine hoặc cửa mà chưa kiểm dữ kiện | Giữ row/vị trí, kiểm BumperBox với visual và thao tác trước; sửa một biến trong revision mới |
| Tia không bao giờ gặp biển | Ignore Self bỏ chính fixture và cả mặt cần gặp, khiến NoBlockingHit bị hiểu sai là đường đọc thông thoáng | Đặt Ignore Self=false, chỉ ignore Walker; đối chiếu từng first component ở V01/V02 |
| Hit Actor đúng nên báo thông thoáng | ScreenBox cùng Actor với SignFaceBox nên so Actor nhận nhầm vật che thành mặt biển | So Hit Component với SignFaceBox, giữ raw first hit từng điểm; ScreenBox không vào ignore list |
| Biển ngoài màn vẫn đạt | Chỉ dùng Boolean projection hoặc clamp UV sớm làm mất tọa độ ngoài miền, công bố cổng màn hình đạt sai | Kiểm hướng view, margin và tọa độ raw trước mọi clamp; lưu point index bị loại |
| V04 được báo dễ đọc | Span tấm biển bị hiểu là kích thước chữ, nên chữ nhỏ/ít tương phản được chấp nhận mà chưa có bằng chứng đọc | Giữ HumanReadability=NOT TESTED; thử nội dung thật trên điều kiện hiển thị đã ghi, không lấy span làm oracle chữ |
| V05 không có cảnh báo | Chỉ đo world rồi bỏ lớp UI khiến cổng hình học che mất rủi ro panel đang phủ thông tin | Hiển thị overlay risk riêng, giữ UI scale/viewport; quan sát V05 thay vì sửa trace world |
| SUMMARY lặp khi Q/timeout gần nhau | Nhiều đường Finish không có hàng rào tạo nhiều kết luận cuối hoặc tiếp tục sửa report đã đóng | Khóa terminal trước stop/publish; kiểm đúng một SUMMARY và row count ổn định sau Q |
| Log có mốc đều đẹp dù máy khựng | Bù mẫu bằng cùng vị trí cuối, làm giả độ phân giải thời gian | Ghi Now thật, loại gap quá giới hạn, giữ hàng lỗi |

Đây là các giả thuyết khoanh vùng. Một triệu chứng có thể có nhiều nguyên nhân; đừng sửa đồng thời response, camera và input rồi không biết thay đổi nào giải thích kết quả.

## 13. Bài thực hành

Các bài không cộng dồn. Giải bằng bảng hoặc pseudocode trước khi mở đáp án. Nộp dữ kiện → quyết định → lý do/giới hạn; bài 4 thêm cặp thử một biến, bài 5 thêm bảng thứ tự và tiêu chí nghiệm thu. Đi từ tính hình học tới đọc dữ liệu, xử lý ngoại lệ rồi thiết kế kết thúc; không cần tạo sai lệch runtime để giải.

### Bài 1 — Khe nhìn thấy và khe hiệu lực

Một biến thể dùng W=110, radius=38. Tính tổng dư và dư mỗi bên khi tâm ở giữa. Nêu hai điều phép tính chưa chứng minh, rồi đề xuất bằng chứng cần giữ trước khi chấp nhận tuyến.

### Bài 2 — Chọn cửa sổ đúng

Ba đoạn đều dài 1.1 giây và gap hợp lệ. A có input rõ/cùng hướng, MaxRadius=1.5; B như A nhưng một hàng input không rõ; C có input rõ/cùng hướng, MaxRadius=8 dù điểm cuối về gần anchor. Hàng nào được gắn cờ? Counter có đại diện số điểm kẹt độc lập không?

### Bài 3 — First hit chưa đúng danh tính

V02 có Front/Projection/Margin/Span đạt, cả năm trace true và Hit Actor đều là fixture. Bốn Hit Component là SignFaceBox, một là ScreenBox. Viết quyết định Geometry cùng thông tin cần đưa vào report. Có được ignore ScreenBox để hoàn thành ca không?

### Bài 4 — Đọc được và công cụ đạt

Hai lượt có kết quả hình học giống nhau. Ở lượt sau, người thử đọc nhầm hướng; viewport nhỏ hơn và UI scale lớn hơn. Lập bảng điều đã biết/chưa biết và thiết kế một cặp thử tiếp chỉ thay một yếu tố. Không bịa tỷ lệ đọc sai.

### Bài 5 — Terminal và dữ liệu trễ

Q được consume rồi một nhánh E còn pending muốn chụp, sau đó Tick timeout tới. Mô tả thứ tự xử lý để chỉ có một terminal. Thêm tiêu chí nhận biết mảng và HUD không tiếp tục công bố dữ kiện như của lượt đang chạy. Nộp bảng cho bốn bước Stop, Read, timeout và request mới sau terminal, mỗi bước ghi state/được sửa row hay không/thông báo; phân biệt kiểm bằng dữ liệu dựng với bằng chứng đã chạy.

<details>
<summary>Đáp án và cách tự đối chiếu bài thực hành</summary>

**Bài 1:** Đường kính 76, tổng dư 34, mỗi bên 17 cm. Chưa chứng minh collision đúng và chưa chứng minh điều khiển/khả năng tiếp cận tốt. Giữ extent/radius hiệu lực cùng revision, thao tác và dữ liệu lượt đi; một screenshot mesh không đủ.

**Bài 2:** Chỉ A đạt bộ lọc đã định nghĩa. B thiếu bằng chứng input, C không thỏa bán kính. Các cửa sổ có thể chồng nhau nên counter không đếm điểm kẹt duy nhất; phải xem chuỗi thời gian/vị trí và nguồn.

**Bài 3:** Geometry=false vì không phải mọi hit đều đúng mặt. Lưu SnapshotId, point index, first component và điều kiện query. Không ignore vật che: sẽ đổi câu hỏi và che lỗi thay vì giải thích ca.

**Bài 4:** Biết một người đọc nhầm trong điều kiện đã đổi ít nhất hai biến; chưa biết biến nào gây ra hoặc mức phổ biến. Có thể cố định viewport cũ rồi so hai UI scale, hoặc cố định UI scale rồi so hai viewport, với revision/nội dung/camera cùng nhau. Cần ghi cách hỏi và nhận xét; không ghép hai kết quả thành thử nghiệm một biến.

**Bài 5:** Consume Stop trước, Finish đặt hàng rào/chuyển state, xóa pending rồi công bố terminal. Nhánh E và timeout thấy không còn Capturing nên không sửa dữ liệu. Bảng quyết định: Stop chuyển Capturing→Finished và được viết terminal; Read đã pending bị xóa nên không thêm row; timeout thấy Finished nên không gọi kết thúc lần nữa; request mới trả FINISHED và chỉ có thể đổi RequestStatus, không TerminalReason. Kiểm một SUMMARY, row count ổn định sau terminal và HUD không tiếp tục tăng thời gian như live capture. Bảng tính tay chỉ rà thứ tự/guard; phải đối chiếu log cùng RunId khi thực sự chạy để xác nhận graph và cleanup.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao NavMesh xanh không đủ nghiệm thu lối đi của người chơi?
2. Khe rộng hơn đường kính capsule chứng minh được điều gì và chưa đủ ở đâu?
3. Vì sao trace false không được hiểu là “đã thấy biển” trong fixture?
4. Projection true khác gì các điểm đều nằm trong margin?
5. Năm tia đúng mặt có chứng minh mọi phần chữ không bị che không?
6. Một dữ liệu tính tay hợp lý có được điền vào Observed runtime không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Dữ liệu điều hướng và capsule/điều khiển thực là các lớp khác nhau. Vẫn cần đúng movement settings và quan sát lượt đi.
2. Chỉ cho thấy quan hệ kích thước ở mặt cắt và giả định đã chọn; collision hiệu lực, đường tới cửa, góc tiếp cận và trải nghiệm còn cần kiểm.
3. Hợp đồng yêu cầu first hit đúng SignFaceBox. False có thể do response/ignore sai; không có hit không thay bằng chứng về mặt biển.
4. Tọa độ chiếu có thể ở ngoài màn; phải giữ hệ tọa độ, hướng và kiểm miền rõ ràng.
5. Không. Năm đoạn chỉ xác nhận first blocking component tại các điểm đã chọn; phần giữa, vật liệu, UI, glyph và đọc/hiểu không nằm trong phép kiểm. Vì thế Geometry=true vẫn không cho phép đổi HumanReadability thành đạt.
6. Không. Dữ liệu tính tay hỗ trợ oracle hoặc kiểm logic dưới giả định đã ghi; nó chưa chứng minh asset, thứ tự Tick, getter hay đầu ra thực. Các ca engine chưa chạy vẫn NOT RUN, kết quả đọc/hiểu chưa thử vẫn NOT TESTED.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi đúng kiểm lối đi, dấu hiệu mắc kẹt và thông tin quan trọng.
- [ ] Mỗi ca chỉ chạy một lượt trong phiên, không teleport để nhận đích.
- [ ] Ghi revision, engine, viewport, capsule và movement hiệu lực.
- [ ] Collision và render được audit riêng; Box Extent không nhầm full size.
- [ ] Input, dịch chuyển, mode và tuổi input có field riêng.
- [ ] LowProgressWindow không được diễn giải thành nguyên nhân kẹt.
- [ ] Sample có thời gian thực, capacity/gap và nhánh lỗi rõ.
- [ ] View/projection/margin/first hit/size của biển được giữ riêng.
- [ ] Trace không ignore chính fixture và so đúng component.
- [ ] UI/đọc/hiểu không được tự suy từ hình học.
- [ ] Finish/Close chỉ dọn công việc đúng owner, một terminal mỗi lượt.
- [ ] Ca chưa chạy giữ NOT RUN; giới hạn hỗ trợ tiếp cận được nói rõ.
- [ ] Bài tập và tự kiểm tra có đáp án giải thích, không chỉ có kết luận.
- [ ] Mỗi cổng bàn giao chỉ rõ evidence cùng CaseId/RunId/revision, không ghép ảnh hoặc row khác lượt.
- [ ] A01 đạt không bù A03 hoặc V05; giữ tiêu chí chưa đủ bằng chứng và kế hoạch kiểm riêng.

## 16. Tài liệu tham khảo

- [Viewport Modes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6): đối chiếu Player Collision và Visibility Collision.
- [Review Collision — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/review-collision-in-your-unreal-engine-game?application_version=5.6): công cụ xem collision trong lúc chẩn đoán.
- [CharacterMovementComponent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent?application_version=5.5): kiểm ý nghĩa mode/input và thuộc tính của component.
- [ProjectWorldToScreen — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/ProjectWorldToScreen?application_version=5.5): tra tọa độ chiếu và viewport-relative.
- [LineTraceSingle — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceSingle?application_version=5.5): tra first blocking hit, kênh, complex và ignore.
- [Supporting Screen Readers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/supporting-screen-readers-in-unreal-engine?application_version=5.6): cơ chế hỗ trợ giao diện và giới hạn cần thử thực.
