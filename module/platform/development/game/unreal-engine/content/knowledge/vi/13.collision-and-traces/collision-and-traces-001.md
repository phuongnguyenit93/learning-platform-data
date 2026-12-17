# Phân biệt object type, trace channel và collision response

> **Trọng tâm bài học:** Một bảng tên hiện vật có thể được truy vấn để đọc nhãn mà không cản bước người xem; một vách có thể cản chuyển động nhưng không thuộc nhóm nhãn cần thống kê. **Nguyên tắc cốt lõi:** Xác định đúng Primitive Component và cổng tham gia trước, rồi tách Object Type, chính sách truy vấn và response; chỉ kết luận từ output của đúng thao tác, không dùng một ô Block hay một bool để thay cho cả query, chuyển động và event.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ đúng Primitive Component chứa cấu hình collision, thay vì chỉ nhìn tên Actor hoặc lớp Blueprint.
2. Phân biệt Object Type của component với Trace Channel được chọn cho một lời gọi truy vấn.
3. Đọc riêng ba response Ignore, Overlap, Block và điều kiện phát overlap event.
4. Dự đoán sự khác nhau giữa Multi Line Trace By Channel và Multi Line Trace For Objects trong một cảnh có thứ tự hình học đã biết.
5. Kiểm tra hai phía của một phép di chuyển có sweep, không suy từ response của riêng vật cản.
6. Viết hồ sơ nghiệm thu tách query result, chuyển động và event; không biến bảng expected thành log đã chạy.

## 1. Phạm vi kỹ thuật và mức bằng chứng

Bài thuộc chương **Va chạm và truy vấn**, module Unreal Engine với Blueprint và C++. Bạn dựng một triển lãm ảo bằng Blueprint trong project thử riêng: làn đọc bảng tên và làn mô hình hóa chuyển động, không cần asset trả phí.

Mốc hướng dẫn là **UE 5.6**; API ghim 5.5 chỉ dùng đối chiếu hợp đồng node. Cần rà phiên bản thực trước tích hợp. **Không có asset nào được tạo, compile hoặc chạy trong Unreal ở đây.** Mọi oracle bên dưới là dự kiến, chứng cứ hiện có **NOT RUN**.

Giới hạn: Standalone một người; không networking, không rigid-body simulation; Box/Sphere là collision root, visual No Collision; không trace mỗi Tick; không bắt đầu trong penetration; không thay Project Settings khi PIE; không dùng BlockAll chữa setup. Sphere có Object Type Pawn nhưng vẫn là Actor, không là Character movement.

Các hàm tự đặt trong recipe phải được dựng theo mục tương ứng; chúng không phải node sẵn có của engine.

## 2. Ba câu hỏi trước khi đổi cấu hình

**Object Type** trả lời “body này thuộc nhóm nào?”. Cấu hình thuộc Primitive Component, không phải một nhãn chung chắc chắn áp cho mọi thành phần của Actor. Trong fixture, Box nhãn thuộc ExhibitLabel, tấm che thuộc WorldStatic và Sphere mô hình khách thuộc Pawn. Mesh trang trí không tham gia query. Body có type Pawn không tự trở thành đối tượng kế thừa lớp Pawn, nhận Controller hoặc có vận động Character.

**Trace Channel** trả lời “lần hỏi này dùng chính sách nào?”. LabelRead là câu hỏi riêng của ứng dụng đọc nhãn, không là Object Type của nhãn và không tự chọn Actor theo tên. Graph phải chọn đúng tên ở pin channel. Hai node cùng Start/End nhưng hỏi theo hai chính sách có thể có kết quả khác mà vẫn đúng.

**Collision Response** trả lời “component phản hồi ra sao với channel hoặc loại phía kia?”. Vì vậy câu “A là Overlap” thiếu ngữ cảnh. Viết đầy đủ: “A.Box thuộc ExhibitLabel; với LabelRead nó Overlap; với Pawn nó Ignore”.

| Tình huống | Đầu vào phân loại | Dữ kiện cần đọc |
| --- | --- | --- |
| By Channel | LabelRead của lời gọi | Response của component với LabelRead |
| For Objects | Mảng Object Types | Danh tính component và khả năng tham gia query |
| Move có sweep | Object Type hai phía | Cặp response đối ứng, actual và Sweep Hit |
| Event vùng | Cặp component đang tiếp xúc | Response, cờ event và lifecycle observer |

Epic mô tả Object Type, collision responses và trace responses như những phần khác nhau của cùng hệ thống. [Collision Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6) Tên đúng chưa là quyền nghiệp vụ: component ExhibitLabel còn phải qua registry mới được đổi thành mã nhãn của báo cáo.

## 3. Cổng tham gia và tầng diễn giải

Collision Enabled phải được kiểm tra trước response. Mốc tài liệu dùng ở đây phân biệt No Collision, Query Only, Physics Only và cả query/physics. Fixture chỉ dùng Query Only cho primitive và No Collision cho visual, không bật mô phỏng để chữa một query. [Collision Response Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6)

Một Box No Collision không tạo hit chỉ vì response còn Block; mesh vẫn render không chứng minh Box tồn tại trong query. Ngược lại, Ignore đối với LabelRead không loại component khỏi mọi query theo type.

Geometry cũng là precondition riêng: đoạn Q ở z=100 phải cắt đúng Box. Dùng primitive với extent cố định để không nhầm render bounds với collision. Sau query, report đổi Hit Component qua registry, không gọi hành vi tùy ý trên Actor:

```text
Query engine → Hit Component hợp lệ → registry → PieceId → báo cáo
```

Screen có thể là một hàng chặn nhưng không là nhãn A/B/C. Không lọc nó khỏi report thô rồi nói query không gặp vật cản.

## 4. Sản phẩm mẫu: hợp đồng GalleryCollisionVocabulary

### 4.1. Sản phẩm cần dựng

Bộ sản phẩm gồm:

1. Enum E_GalleryPieceId.
2. Enum E_QueryLabCase.
3. Enum E_MoveLabCase.
4. Struct ST_GalleryHitRow.
5. Blueprint Actor BP_GalleryCollisionPiece.
6. Blueprint Actor BP_GalleryCarrier.
7. Blueprint PlayerController BP_GalleryCollisionController.
8. Blueprint GameModeBase BP_GalleryCollisionMode.
9. Map L_GalleryCollisionVocabulary với năm Piece, một Carrier và một CameraActor.

Không cần Widget. Output dùng Print String có bật Print to Log và một mảng hàng báo cáo trên Controller. Không đọc kết quả bằng cách đếm đường debug còn trên màn hình.

Cả ba enum và struct là tài sản người học tạo, không có sẵn trong engine. Blueprint recipe bên dưới là đặc tả để dựng graph; các khối text không tự trở thành file .uasset.

### 4.2. Hai làn không dùng chung mục tiêu nghiệm thu

**Làn Q**, y=0, dành cho truy vấn nhãn:

| PieceId | Tâm world, cm | Box Extent, cm | Object Type baseline | LabelRead baseline |
| --- | --- | --- | --- | --- |
| A | (200,0,100) | (30,50,50) | ExhibitLabel | Overlap |
| Screen | (400,0,100) | (30,50,50) | WorldStatic | Ignore |
| B | (600,0,100) | (30,50,50) | ExhibitLabel | Block |
| C | (800,0,100) | (30,50,50) | ExhibitLabel | Block |

Đoạn khảo sát Q là Start=(0,0,100), End=(1000,0,100), đơn vị cm. Không có vật nào khác cắt đoạn ấy với collision đang query.

**Làn M**, y=400, dành cho chuyển động có sweep:

| Đối tượng | Vị trí đầu | Hình collision | Object Type |
| --- | --- | --- | --- |
| Carrier | (0,400,100) | Sphere radius 20 | Pawn |
| Barrier | (300,400,100) | Box Extent (30,50,50) | WorldStatic |

Tất cả rotation bằng 0, Actor scale (1,1,1), root relative scale (1,1,1). Chuyển động thử giữ y=400, z=100. Không có sàn collision hoặc vật khác can thiệp làn M. Bạn có thể thêm một sàn trang trí No Collision để nhìn khoảng cách.

### 4.3. Các bất biến

- Registry có đúng A, Screen, B, C, Barrier, không trùng reference hoặc PieceId.
- Mỗi Piece chỉ có **một** collision component, chính là root Box.
- Carrier chỉ có root Sphere tham gia query; visual không tạo body thứ hai.
- Mỗi ca Q tái áp cấu hình của riêng nó, không cộng dồn thay đổi từ ca trước.
- Mỗi ca M bắt đầu bằng Carrier ở StartM và chưa có initial penetration.
- Thay cấu hình để thử nghiệm là quyền của Controller duy nhất; không có Tick khác đổi response.
- Query rows được xóa ở đầu **một query mới**, không xóa counter sự kiện của Carrier.
- Counter event không được dùng thay số hit; số hit không được dùng thay số event.
- CaseId, serial của lần query và hàng kết quả được ghi cùng nhau.
- Kết thúc World thì Controller hết quyền gọi; không giữ reference của PIE cũ để kiểm tra.

### 4.4. Tiêu chí chấp nhận baseline

Q1 theo LabelRead phải cho hai hàng A rồi B, B là hàng blocking; C không nằm trong tập channel đó. O1 theo Object Type ExhibitLabel phải liệt kê A/B/C. Screen không thuộc loại được hỏi ở O1, dù hình học của nó nằm giữa A và B.

M1 với hai phía Block phải dừng trước Barrier khi sweep từ StartM tới EndM=(600,400,100). M2 với phía Barrier Overlap phải không tạo chặn chuyển động của cùng đoạn. Không dùng bool SetActorLocation như một phép đo “đã tới đích”.

Đây là ba oracle khác loại. O1 nhìn được C không có nghĩa chính sách LabelRead đã thông qua mọi vật phía trước; M1 bị chặn không xác nhận một query nhãn đã được gọi.

```mermaid
flowchart TD
    A["Chọn ca thử trong World hiện hành"] --> B{"Preflight registry và hình học đạt"}
    B -->|Không| C["Dừng, ghi lỗi setup"]
    B -->|Có| D{"Query nhãn hay di chuyển"}
    D -->|Query| E["Áp case Q có tên"]
    E --> F{"By Channel hay For Objects"}
    F -->|Channel| G["Dùng LabelRead và bảng response"]
    F -->|Objects| H["Dùng bộ lọc ExhibitLabel"]
    G --> I["Chuyển từng Hit Component thành hàng"]
    H --> I
    I --> J["Đọc bool, số hàng và blocking riêng"]
    D -->|Di chuyển| K["Reset Carrier và áp hai phía"]
    K --> L["SetActorLocation có Sweep"]
    L --> M["Đọc vị trí thực và Sweep Hit"]
    M --> N["Đối chiếu overlap state và event riêng"]
    J --> O["Lưu chứng cứ hoặc giữ NOT RUN"]
    N --> O
```

### 4.5. Case đầu-cuối: bàn giao một phòng triển lãm kiểm chứng được

**Yêu cầu cụ thể.** Người phụ trách triển lãm ảo cần phân biệt ba câu trả lời: nhãn nào được chính sách LabelRead trả về, nhãn nào thuộc danh mục ExhibitLabel trên cùng đoạn, và mô hình trưng bày di động Carrier có bị Barrier chặn khi sweep hay không. Đầu vào là đúng năm Piece, một Carrier, các tọa độ/kích thước ở mục 4.2 và hai channel có tên ở mục 5. Không nhập thêm hình học, endpoint tùy ý hoặc class Character để làm kết quả “giống trực giác” hơn.

**Luồng tạo và sử dụng sản phẩm.** Đây là trình tự triển khai/đối chiếu, không phải biên bản đã chạy:

1. Tạo channels, enum và struct ở mục 5; dựng Piece/Carrier với một root collision và visual No Collision theo mục 6–7. Lưu riêng vai trò hình học của Box/Sphere với vai trò hiển thị của mesh.
2. Dựng Controller với registry, preflight, các hàm áp case, hai query wrapper và report ở mục 8–9. Đặt đúng instance trong map, gán GameMode và driver ở mục 10; không thay graph bằng các thao tác editor không được ghi lại.
3. Từ World Standalone hiện hành, gọi K. Chỉ qua cổng khi ConfigureLab và hậu kiểm thành công; chép cấu hình root cùng registry vào hồ sơ. Nếu setup bị từ chối, chưa được gọi kết quả tiếp theo là Q1.
4. Áp Baseline rồi chạy T: oracle Q1 là A/B, với B blocking. Chạy O trên chính case đó: oracle O1 là A/B/C theo bộ lọc ExhibitLabel. Lưu hai report riêng, mỗi report có kind, serial, accepted, nodeBool và các hàng thực tế; không ghép chúng thành một câu trả lời.
5. Áp ScreenBlocks rồi chạy T/O, tiếp đó AllLabelsOverlap rồi T, theo mục 10.3 và bảng 11.1. Các ca này kiểm chứng sự khác nhau giữa chính sách và danh tính; đặc biệt ca toàn Overlap vẫn cần giữ array khi bool channel false.
6. Reset bằng F1 và đi P cho M1; reset bằng F2 rồi đi I/P cho M2. Lưu response hai phía, requested/actual/Sweep Hit và notification theo checkpoint như mục 12. Không lấy việc query thấy nhãn làm phép thử di chuyển của Carrier.
7. Bàn giao map/Blueprint tự dựng cùng bộ record mục 14. Người nhận phải phân biệt được điều gì là kỳ vọng viết trong bài và điều gì đã có log của đúng lượt. Khi chưa mở Unreal để compile/chạy, tất cả cổng runtime vẫn là NOT RUN.

**Lý do chọn thiết kế.**

- Hai làn Q/M tách hình học truy vấn nhãn khỏi mô hình trưng bày di động; sai lệch của một làn không được dùng để “sửa” oracle làn kia.
- Dùng hai tên ExhibitLabel và LabelRead làm rõ một bên là danh tính body, một bên là câu hỏi. Chọn theo tên trong project giúp tránh việc mang nhầm slot numeric sang project khác.
- Registry ánh xạ đúng root component sang PieceId giúp phát hiện visual tạo hit phụ hoặc reference lạ. Chỉ đếm Actor có thể cho tổng đúng nhưng nguồn hit sai.
- Mỗi case áp lại nền và hậu kiểm field đã viết để kết quả không phụ thuộc thứ tự bấm trước đó. Enum đã chọn không thay cho cấu hình thực đọc bằng getter.
- Hai wrapper giữ riêng accepted, bool node và rows vì chúng trả lời ba câu khác nhau. Cách báo cáo này cho phép nhận ca AllLabelsOverlap có dữ liệu mà không biến false thành một lỗi giả.
- Mô hình Query Only và Blueprint đồng bộ giới hạn điều cần giải thích. Nó không làm phép đo Character movement, rigid-body physics, mạng hoặc hiệu năng đóng gói trở nên hợp lệ.

**Ngoại lệ và điểm dừng.** Nếu channel không còn đúng tên, registry thiếu/trùng hoặc geometry lệch preflight, giữ mã lỗi và dừng trước query, không thay bộ lọc để đủ số hàng. Nếu BuildRows thấy hit không đăng ký hoặc cùng Piece xuất hiện hai lần, giữ dữ kiện thô để chẩn đoán, không AddUnique để hợp thức hóa kết quả. Nếu setup đã đổi cấu hình rồi hậu kiểm thất bại, hạ readiness và báo lỗi theo mục 8.2; đây không phải lời hứa rollback. Muốn chứng minh một ngoại lệ đã được sửa, mở ca mới có preflight và chứng cứ mới, không sửa nhãn trên log cũ.

## 5. Tạo channels và dữ liệu của artifact

### 5.1. Project Settings trong project thử riêng

Mở Edit → Project Settings → Engine → Collision. Tạo:

| Nhóm tạo | Tên chính xác | Default Response |
| --- | --- | --- |
| New Object Channel | ExhibitLabel | Ignore |
| New Trace Channel | LabelRead | Ignore |

Hai tên không thay thế nhau. Nếu thấy ExhibitLabel ở Object Types nhưng không thấy trong Trace Channel, đó là đúng nhóm. Không tạo hai trace channels trùng ý nghĩa để chữa dropdown.

Sau khi tạo, lưu cấu hình project. Đóng và mở lại Blueprint nếu danh sách lựa chọn còn cũ; không xóa channel đang được asset dùng. Tài liệu của Epic nêu nơi tạo object/trace channel và preset. [Add a Custom Object Type, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/add-a-custom-object-type-to-your-project-in-unreal-engine?application_version=5.6)

### 5.2. Enum

E_GalleryPieceId có các giá trị:

```text
None
A
Screen
B
C
Barrier
```

E_QueryLabCase có:

```text
Baseline
ScreenBlocks
AllLabelsOverlap
NoQueriesOnB
AChangesType
NoQueriesOnAll
```

E_MoveLabCase có:

```text
BothBlock
BarrierOverlaps
CarrierIgnores
EventsDisabled
```

Các giá trị là tên fixture. NoQueriesOnB là thay cổng tham gia query của B, không phải đặt LabelRead=Ignore. AChangesType chỉ đổi Object Type của A, không đổi response LabelRead của nó.

### 5.3. Struct hàng query

ST_GalleryHitRow có:

| Field | Kiểu Blueprint | Ý nghĩa |
| --- | --- | --- |
| QuerySerial | Integer | Số lần query được Controller nhận |
| PieceId | E_GalleryPieceId | Danh tính qua registry, không qua tên Actor |
| ActorName | String | Chẩn đoán trong lượt hiện tại |
| ComponentName | String | Chỉ rõ component vừa query |
| Blocking | Boolean | Sao chép Blocking Hit, chủ yếu đọc trong ca channel |
| InitialOverlap | Boolean | Sao chép Initial Overlap |
| DistanceCm | Real | Giá trị Hit Result, chỉ đọc khi có hàng |
| ImpactPoint | Vector | Dữ kiện không dùng thay identity |

Tên Actor không bền qua PIE hoặc duplicate. Nó có ích để đọc log nhưng không là khóa chính của oracle. Không dùng phần chuỗi “Label” để phân loại hit.

## 6. BP_GalleryCollisionPiece: hình học riêng, visual riêng

### 6.1. Component và biến

Tạo Actor Blueprint BP_GalleryCollisionPiece:

```text
Box              [root, Box Collision]
└── VisualCube   [Static Mesh, chỉ để nhìn]
```

Trên Box:

- Mobility=Movable trong fixture để không thay cấu trúc khi đổi cấu hình thử.
- Box Extent=(30,50,50).
- Relative Location/Rotation=0; Relative Scale=1.
- Collision Enabled=Query Only.
- Simulate Physics=false.
- Generate Overlap Events=false ở defaults.
- Mọi collision response mặc định Ignore; Controller sẽ áp từng case.
- Không bật hit notification chỉ để có output query.

Trên VisualCube:

- Chọn Engine Basic Shapes Cube nếu có trong editor.
- Relative Location/Rotation=0.
- Scale=(0,6;1;1) theo cách nhập ba thành phần, để hình gần khớp Box có kích thước toàn phần 60×100×100 cm.
- Collision Enabled=No Collision.
- Generate Overlap Events=false.
- Simulate Physics=false.

Biến PieceId kiểu E_GalleryPieceId, Instance Editable, mặc định None. Đặt đúng giá trị trên từng instance. Không có Construction Script tự đổi channel theo tên Actor. Không có BeginPlay tự reset cấu hình sau lệnh của Controller.

### 6.2. Hai helper chỉ đọc

Tạo GetCollisionBox, pure, trả reference Box đã có trên Blueprint. Không tìm component theo chuỗi tên.

Tạo DescribePiece, trả String, đọc:

```text
PieceId
Get Object Type của Box
Get Collision Enabled của Box
Get Collision Response To Channel(LabelRead)
Get Collision Response To Channel(Pawn)
Get Generate Overlap Events
Actor location / scale
Box scaled extent
```

Nếu phiên bản editor hiển thị node getter khác tên, kiểm tra đúng Target là Primitive Component. Không gọi getter trên VisualCube rồi báo đó là cấu hình của root.

DescribePiece không đổi profile hoặc tạo trace. Nó dùng để chụp cấu hình trước/sau, không dùng làm bằng chứng rằng đoạn Q thật sự đi qua Box.

### 6.3. Không giấu hai chủ ghi cấu hình

Fixture cho Controller trực tiếp gọi setter trên Box reference nhận từ GetCollisionBox. Không tạo đồng thời Construction Script, Tick và button riêng cùng sửa Box.

Các setter theo channel chỉ đổi mục được yêu cầu, không đổi cả danh tính của component. [SetCollisionResponseToChannel, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetCollisionResponseToChannel?application_version=5.5)

Để đọc recipe dễ hơn, mỗi lần Controller áp case sẽ chủ động ghi lại mode, Object Type và mọi response của phạm vi mình quản lý. Nó không dựa vào defaults cũ còn sót. Đây là chính sách của phòng thử riêng, không là lời khuyên xóa cấu hình của component do feature khác sở hữu.

## 7. BP_GalleryCarrier: mô hình sweep có đầu ra kiểm tra được

### 7.1. Component và dữ liệu

Tạo Actor Blueprint BP_GalleryCarrier:

```text
Sphere          [root, Sphere Collision, radius 20]
└── VisualBall  [Static Mesh No Collision]
```

Sphere có Mobility=Movable, scale=1, Simulate Physics=false, Query Only. VisualBall dùng hình cầu trang trí và No Collision. Actor Tick tắt; Carrier chỉ di chuyển khi được gọi.

Biến:

| Tên | Kiểu | Giá trị đầu |
| --- | --- | --- |
| ObservedBarrier | BP_GalleryCollisionPiece reference | None |
| bCollectEvents | Boolean | false |
| BeginObserved | Integer | 0 |
| EndObserved | Integer | 0 |
| bClosed | Boolean | false |
| LastMoveRequested | Vector | (0,0,0) |
| LastMoveActual | Vector | (0,0,0) |
| LastMoveHadBlock | Boolean | false |
| LastMoveInitialOverlap | Boolean | false |
| LastMoveHitActor | Actor reference | None |
| LastMoveHitComponent | PrimitiveComponent reference | None |

Không giữ Hit Result cũ rồi đọc một field lẻ sau khi một move mới bị từ chối. Controller phân loại “lệnh không được nhận” riêng, còn dữ liệu LastMove chỉ có nghĩa khi hàm move trả bAccepted=true.

### 7.2. MoveToCheckpoint

Tạo hàm MoveToCheckpoint:

```text
Input:
    Destination : Vector

Output:
    bAccepted : Boolean
    ErrorCode : Name
    bMovedReturn : Boolean
```

Ở đầu hàm đặt bAccepted=false, ErrorCode=None, bMovedReturn=false. Kiểm tra bClosed=false, IsValid(ObservedBarrier), IsValid(root Sphere). Chỉ nhận Destination bằng một trong ba checkpoint của làn M, sai số vị trí 0,1 cm:

```text
StartM  = (0,400,100)
InsideM = (300,400,100)
EndM    = (600,400,100)
```

Nếu không khớp checkpoint, trả DESTINATION_NOT_REGISTERED và không gọi setter. Hàm này không là API di chuyển tổng quát.

Nếu hợp lệ:

1. Reset các field LastMoveHitActor/Component về None và các cờ kết quả về false.
2. Gán LastMoveRequested=Destination.
3. Gọi Set Actor Location trên Self, New Location=Destination, **Sweep=true**, Teleport=false.
4. Lưu return của node vào bMovedReturn.
5. Break Sweep Hit Result, sao chép Blocking Hit, Initial Overlap, Hit Actor, Hit Component.
6. Đọc Get Actor Location **sau** setter vào LastMoveActual.
7. Đặt bAccepted=true, ErrorCode=None, trả kết quả.

Không có bước “nếu bool false thì teleport tới đích”. Điều đó thay một phép thử sweep bằng cách bỏ qua chính điều cần quan sát.

API SetActorLocation chỉ sweep root và có thể dừng sớm; bool của move không đồng nghĩa với yêu cầu đã tới đúng endpoint. [SetActorLocation, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/SetActorLocation?application_version=5.5)

Trong recipe này, LastMoveHitActor/Component chỉ được in an toàn bằng IsValid ở ngay lần báo cáo đồng bộ. Không dùng chúng nhiều frame sau khi Actor đã bị gỡ khỏi World. Phần report bền là các chuỗi/cờ/vị trí đã sao chép.

### 7.3. Observer của overlap event

Thêm event **On Component Begin Overlap** của chính Sphere, không dùng Actor Begin Overlap để mất danh tính component.

Graph:

```text
OnComponentBeginOverlap(Sphere)
    nếu bClosed hoặc không bCollectEvents: return
    nếu ObservedBarrier không hợp lệ: return
    ExpectedBox = ObservedBarrier.GetCollisionBox()
    nếu OtherActor != ObservedBarrier: return
    nếu OtherComp != ExpectedBox: return
    BeginObserved += 1
    PrintToLog("EVENT_BEGIN", BeginObserved, OtherComp)
```

End Overlap dùng cùng bộ lọc và tăng EndObserved. Không cast mọi OtherActor trong World thành Barrier.

Cả hai component cần cho phép overlap event mới có điều kiện phát loại thông báo này. [OnComponentBeginOverlap, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentBeginOverlap?application_version=5.5)

Counter là chẩn đoán của đúng subscription. Bài không dùng một con số event cố định để chứng minh mọi transition bên trong engine. Khi thay config, reset hoặc gỡ Actor, event có thể liên quan lifecycle chứ không là một bước đi của khách. Vì thế mỗi report còn ghi checkpoint và trạng thái Is Overlapping Component.

### 7.4. ReadMoveState và kết thúc

ReadMoveState trả một String gồm requested, actual, block, initialOverlap, hit component đã hợp lệ, BeginObserved, EndObserved và:

```text
IsOverlappingBarrier =
    Sphere.IsOverlappingComponent(ObservedBarrier.Box)
```

Chỉ tính phép kiểm tra cuối nếu hai component còn hợp lệ. Không thay missing reference bằng false rồi báo “không overlap đã xác nhận”; trường hợp missing có diagnostic SOURCE_UNAVAILABLE.

Event EndPlay:

1. bClosed=true.
2. bCollectEvents=false.
3. Xóa ObservedBarrier và các reference Hit đã lưu.
4. Không gọi Controller cũ để tự giành quyền cấu hình lại.
5. Không báo rằng toàn bộ collision state của World đã được dọn.

Hàm này không chờ GC và không dùng sự mất bộ nhớ làm tín hiệu đóng ca.

## 8. Controller: registry, preflight và áp case

### 8.1. Biến và readiness

Tạo BP_GalleryCollisionController kế thừa PlayerController. Biến:

```text
Pieces              Array<BP_GalleryCollisionPiece>
ARef, ScreenRef      BP_GalleryCollisionPiece
BRef, CRef           BP_GalleryCollisionPiece
BarrierRef          BP_GalleryCollisionPiece
CarrierRef          BP_GalleryCarrier
LabCamera           CameraActor
CurrentQueryCase    E_QueryLabCase = Baseline
CurrentMoveCase     E_MoveLabCase = BothBlock
QuerySerial         Integer = 0
Rows                Array<ST_GalleryHitRow>
LastQueryBool       Boolean = false
LastQueryKind       Name = None
LastQueryAccepted   Boolean = false
LastError           Name = None
bReady              Boolean = false
bInOperation        Boolean = false
bEnded              Boolean = false
```

Không đặt bReady=true chỉ vì BeginPlay đã gọi. Một Controller còn tồn tại không chứng minh registry và scene đã đúng.

Tạo hàm CanOperate trả true khi:

- bEnded=false, bReady=true, bInOperation=false.
- Controller Is Local Controller=true.
- World là Standalone theo node Get Net Mode của phiên bản đang dùng.
- Các reference đã cấu hình còn IsValid.

Nếu editor không có Get Net Mode trong context graph, dùng Switch on Net Mode tương đương; chỉ đi nhánh Standalone. Không thay điều kiện ấy bằng Has Authority rồi gọi đó là cùng phạm vi.

### 8.2. ConfigureLab

Hàm nhận A, Screen, B, C, Barrier, Carrier và Camera references, trả bool/ErrorCode. Đây là đăng ký, không chạy bất kỳ query nào.

Preflight trước thay registry:

1. Tất cả input IsValid, đúng lớp.
2. Năm Piece khác reference nhau; Carrier không phải Piece.
3. Get All Actors Of Class(BP_GalleryCollisionPiece) của World hiện hành có đúng năm phần tử và chứa đủ năm input.
4. Get All Actors Of Class(BP_GalleryCarrier) có đúng một phần tử, là Carrier input.
5. Camera input nằm trong Get All Actors Of Class(CameraActor) của World này.
6. PieceId đúng theo từng pin; không None hoặc lặp.
7. Vị trí/rotation/scale từng Piece đúng bảng 4.2 trong dung sai 0,1 cm và 0,1 độ.
8. Box Extent **không scale** đúng (30,50,50); root component là Box nhận từ helper.
9. Visual của mọi Piece và Carrier là No Collision, physics tắt.
10. Sphere radius=20, Actor/root scale=1, ở vị trí StartM hoặc checkpoint do fixture đã xác nhận khi cấu hình lại.
11. Controller local Standalone, không bEnded, không đang bInOperation.

Cần một scene mới hoặc dùng reset có chủ đích để Carrier về StartM trước cấu hình lại. Không di chuyển nó ngầm trong phần kiểm tra.

Nếu có lỗi, trả mã đầu tiên theo thứ tự trên và không thay registry cũ. Với lần setup đầu, bReady vẫn false. Nếu registry cũ không còn hợp lệ, gate vận hành sẽ từ chối dù hàm đăng ký mới chưa thay nó.

Sau khi mọi điều kiện đạt:

- Gán refs và Pieces theo thứ tự A, Screen, B, C, Barrier.
- Gán Carrier.ObservedBarrier=Barrier.
- Đặt view target sang Camera bằng blend time 0 để quan sát cảnh, không dùng camera làm endpoint query.
- bReady=true.
- Gọi ApplyQueryCase(Baseline), rồi PrepareMoveCase(BothBlock).
- Nếu một hậu kiểm của hai hàm ấy không đạt, hạ bReady=false và báo SETUP_POSTCHECK_FAILED. Không công bố rollback cấu hình.

Lần Setup có thể đã đổi collision trước khi phát hiện hậu kiểm không đạt. Vì vậy hai nhánh “preflight thất bại” và “postcheck thất bại” không có cùng cam kết side effect.

### 8.3. ApplyQueryCase

Hàm nhận E_QueryLabCase, chỉ chạy khi CanOperate đạt. Bật bInOperation trong phạm vi graph đồng bộ, không có Delay hoặc callback tùy ý ở giữa.

Bước đặt nền trên bốn Piece của làn Q:

```text
For each A / Screen / B / C:
    Box.SetGenerateOverlapEvents(false)
    Box.SetCollisionEnabled(QueryOnly)
    Box.SetCollisionResponseToAllChannels(Ignore)

A.Box.SetCollisionObjectType(ExhibitLabel)
B.Box.SetCollisionObjectType(ExhibitLabel)
C.Box.SetCollisionObjectType(ExhibitLabel)
Screen.Box.SetCollisionObjectType(WorldStatic)

A.Box.SetCollisionResponseToChannel(LabelRead, Overlap)
B.Box.SetCollisionResponseToChannel(LabelRead, Block)
C.Box.SetCollisionResponseToChannel(LabelRead, Block)
Screen.Box.SetCollisionResponseToChannel(LabelRead, Ignore)
```

Sau nền, Switch theo case:

| Case | Thay đổi thêm |
| --- | --- |
| Baseline | Không thêm |
| ScreenBlocks | Screen.LabelRead=Block |
| AllLabelsOverlap | B.LabelRead=Overlap, C.LabelRead=Overlap |
| NoQueriesOnB | B.CollisionEnabled=No Collision |
| AChangesType | A.ObjectType=WorldDynamic |
| NoQueriesOnAll | A/B/C/Screen.CollisionEnabled=No Collision |

Không đổi vị trí. Không sửa type của Carrier/Barrier ở đây. Mỗi case khởi đầu lại từ nền, do đó AChangesType sau NoQueriesOnAll không để lại trạng thái vô hình của ca trước.

Hậu kiểm bằng getter các field mà hàm đã yêu cầu, ghi CurrentQueryCase chỉ khi khớp. Getter khớp là chứng cứ **cấu hình**, không thay query. Nếu không khớp, hạ bReady=false, ghi QUERY_CASE_POSTCHECK_FAILED; không query tiếp trên cấu hình nửa vời.

Cuối đường thành công hoặc lỗi đều hạ bInOperation trước trả. Vì recipe đồng bộ không có latent node, không cần giả một timeout để gỡ guard.

### 8.4. PrepareMoveCase

CanOperate đạt rồi:

1. Bật bInOperation.
2. Carrier.bCollectEvents=false.
3. Tắt Generate Overlap Events trên Sphere và Barrier.Box.
4. Đưa Carrier về StartM bằng SetActorLocation **Sweep=false**, Teleport=false trong thao tác reset có tên. Chỉ fixture không physics được dùng bước này.
5. Đọc lại vị trí, nếu không đúng StartM thì Fault, không bắt đầu ca mới.
6. Sphere/Barrier.Box đều Query Only; Simulate Physics=false; mọi response Ignore.
7. Sphere ObjectType=Pawn; Barrier.Box ObjectType=WorldStatic.
8. Sphere.WorldStatic=Block; Barrier.Box.Pawn=Block.
9. Áp thay đổi của case ở bảng sau.
10. Reset các LastMove fields và counter quan sát của Carrier.
11. Carrier.ObservedBarrier=BarrierRef, bCollectEvents=true.
12. Hậu kiểm cấu hình hai phía rồi commit CurrentMoveCase.
13. Hạ bInOperation.

| Move case | Sphere.WorldStatic | Barrier.Pawn | Generate Overlap Events hai bên |
| --- | --- | --- | --- |
| BothBlock | Block | Block | false / false |
| BarrierOverlaps | Block | Overlap | true / true |
| CarrierIgnores | Ignore | Overlap | true / true |
| EventsDisabled | Block | Overlap | false / false |

Reset không là một lượt đi bộ. Không dùng event phát trong phần thay cấu hình để tăng số “khách đã vào”. Counter được bắt đầu cho bước quan sát sau reset và luôn đi cùng checkpoint; muốn đếm người thật cần mô hình identity và chính sách lifecycle khác.

Sau Prepare thành công, Carrier ở StartM, chưa ở trong Barrier. Cờ QueryOnly và cặp response phải được ghi vào log trước khi Move; đừng chỉ tin CurrentMoveCase là enum đã chọn trong UI.

## 9. Hai query cùng hình học, khác câu hỏi

### 9.1. ResolvePieceByComponent và BuildRows

Tạo helper ResolvePieceByComponent, input PrimitiveComponent reference, output bKnown và PieceId.

- Khởi tạo bKnown=false, PieceId=None.
- For Each Pieces trong registry hiện hành.
- Với Piece còn IsValid, so sánh **reference** GetCollisionBox với component input.
- Gặp đúng một match thì trả PieceId của Piece đó.
- Không match hoặc có nhiều match thì trả lỗi registry, không chọn phần tử đầu một cách âm thầm.

BuildRows nhận Array HitResult và Serial, tạo **mảng tạm**:

```text
TempRows = empty
bRowsValid = true
ForEach OutHits:
    Break Hit Result
    nếu HitComponent không hợp lệ:
        bRowsValid = false; dừng
    ResolvePieceByComponent(HitComponent)
    nếu không known:
        bRowsValid = false; dừng
    nếu PieceId đã có trong TempRows:
        bRowsValid = false; dừng
    Make ST_GalleryHitRow:
        QuerySerial = Serial
        PieceId / ActorName / ComponentName
        Blocking / InitialOverlap / DistanceCm / ImpactPoint
    Add TempRow
nếu lỗi:
    OutRows = empty
    ErrorCode = UNREGISTERED_OR_DUPLICATE_HIT
ngược lại:
    OutRows = TempRows
```

Không silently AddUnique theo Actor để che trường hợp visual có collision. Fixture đã yêu cầu một collision component mỗi Piece; hit thứ hai của cùng Piece là bằng chứng setup sai, không phải dữ liệu cần làm đẹp.

Hàm này cũng không sắp xếp lại hit theo tên A/B/C. Thứ tự khoảng cách của query được giữ để oracle có thể phát hiện cấu hình sai. Nếu cần một bảng UI sắp theo alphabet, tạo bản trình bày khác, không sửa báo cáo thô.

### 9.2. RunChannelQuery

Hàm không có input hình học tùy ý, dùng đúng StartQ/EndQ cố định. Lưu các output kể cả khi bool engine false.

```text
RunChannelQuery -> bAccepted / ErrorCode

LastQueryAccepted = false
Rows.Clear()
LastQueryBool = false
LastQueryKind = "Channel"
LastError = None

nếu !CanOperate:
    LastError = NOT_READY
    return false

nếu QuerySerial == MaxInt32:
    LastError = SERIAL_EXHAUSTED
    return false

bInOperation = true
QuerySerial += 1

Multi Line Trace By Channel:
    Start = (0,0,100)
    End = (1000,0,100)
    Trace Channel = LabelRead [chọn tên]
    Trace Complex = false
    Actors To Ignore = [Self, CarrierRef, BarrierRef]
    Ignore Self = true
    Draw Debug Type = For Duration
    Draw Time = 2

lưu Return Value vào LastQueryBool
gọi BuildRows(OutHits, QuerySerial)
nếu BuildRows lỗi:
    LastError = mã lỗi
    bInOperation = false
    return false

Rows = OutRows
LastQueryAccepted = true
bInOperation = false
DumpQuery()
return true
```

Draw Time=2 chỉ là thời gian hỗ trợ nhìn đường vẽ, không là delay trước khi được phép đọc kết quả. Fixture không sử dụng màu đường để quyết định kết quả. Nếu debug draw không xuất hiện trên cấu hình build, log vẫn là dữ kiện cần giữ.

**Không đặt Branch theo Return Value trước BuildRows.** Với node Multi Line Trace By Channel được dẫn, bool phản ánh có blocking hit; các hàng không chặn vẫn có thể cần được đọc. [LineTraceMulti, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceMulti?application_version=5.5)

bAccepted của wrapper lại trả lời câu khác: request đã qua preflight, node đã được gọi, report đã chuyển đổi được. Do đó một lần bAccepted=true, LastQueryBool=false, Rows.Num=3 không phải mâu thuẫn trong case AllLabelsOverlap.

### 9.3. RunObjectQuery

Đầu hàm reset Rows và các field tương tự. LastQueryKind="Objects". Vẫn kiểm tra gate và serial, nhưng node là **Multi Line Trace For Objects**:

```text
Start/End             cùng đoạn Q
Object Types          Make Array [ExhibitLabel]
Trace Complex         false
Actors To Ignore      [Self, CarrierRef, BarrierRef]
Ignore Self           true
Draw Debug Type       For Duration
Draw Time             2
```

Chọn ExhibitLabel trong phần tử của Object Types, không chọn LabelRead. Nếu phần tử hiển thị WorldStatic vì channel tùy chỉnh đã bị đổi hoặc xóa, dừng setup; không sửa oracle thành “chọn thứ gì cũng được miễn có hit”.

API này lọc theo Object Types và bool biểu thị có hit. [LineTraceMultiForObjects, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceMultiForObjects?application_version=5.5)

Không đem nghĩa bool đó áp cho node channel. Với object query, bài chỉ dùng PieceId/tập kết quả để nghiệm thu. Field Blocking vẫn được giữ như dữ liệu thô, nhưng không dùng nó suy rằng một tấm che ngoài bộ lọc đã được xét hoặc rằng luồng đi của khách được phép xuyên vật cản.

Một danh mục thống kê “có ba nhãn trên đoạn” và một dịch vụ đọc nhãn “không đọc qua tấm che” là hai chức năng khác nhau. Lựa chọn for objects trong mẫu là để minh họa bộ lọc danh tính, không là cách tránh chính sách che khuất.

### 9.4. DumpQuery

In một dòng header:

```text
QUERY | case=<CurrentQueryCase> | kind=<Channel/Objects>
serial=<QuerySerial> | accepted=<true/false>
nodeBool=<LastQueryBool> | rows=<Rows.Length>
error=<LastError>
```

Mỗi row in một dòng với ordinal, PieceId, ComponentName, Blocking, InitialOverlap, DistanceCm. Nếu không có row, in rõ "(no rows)" để người đọc không nhầm log cũ trên màn hình là kết quả mới.

Print String bật **Print to Log**. Khi giao hồ sơ, xuất các dòng của đúng serial cùng preflight/config dump, không chỉ chụp hàng B đang còn ở góc màn hình.

Dump không làm query mới, không tăng serial, không thay collision. Nó chỉ đọc snapshot được wrapper công bố. Nếu LastQueryAccepted=false, lời gọi Dump phải giữ nhãn rejected, không xuất các hàng của lần thành công trước.

## 10. Nối driver và chạy một vòng không cần đoán thứ tự BeginPlay

### 10.1. GameMode và map

Tạo BP_GalleryCollisionMode từ GameModeBase:

- PlayerController Class=BP_GalleryCollisionController.
- Default Pawn Class=None trong fixture.
- Không có logic spawn Carrier; Carrier đã được đặt trong map.

Tạo map L_GalleryCollisionVocabulary, đặt năm BP_GalleryCollisionPiece theo bảng mục 4.2 và một BP_GalleryCarrier tại StartM. Gán PieceId trên từng instance. Đặt CameraActor đủ cao nhìn hai làn; FOV/ảnh không tham gia query nên có thể chỉnh để quan sát.

World Settings chọn GameMode Override=BP_GalleryCollisionMode. Không chạy Simulate thay Play rồi dùng sự tự do của camera làm bằng chứng làn M không chặn.

Trong Level Blueprint, tạo reference trực tiếp đến A, Screen, B, C, Barrier, Carrier và Camera. Phím **K Pressed**:

1. Get Player Controller 0 trong World hiện tại.
2. Cast BP_GalleryCollisionController.
3. Gọi ConfigureLab với bảy reference.
4. In bool và ErrorCode.

Chỉ dùng index 0 vì hợp đồng một local player. Không đưa nguyên recipe này sang splitscreen rồi coi cùng index vẫn là đúng owner.

Controller BeginPlay chỉ đặt input mode Game Only và bEnded=false; nó không đánh Ready. Việc người thử nhấn K sau khi phiên đã hiện tránh một chuỗi Delay đoán mò để chờ các Actor bắt đầu. Nếu K không gọi được, sửa route input trước; chưa có ca query.

### 10.2. Bộ phím Controller

Dùng keyboard events trong chính Controller thử nghiệm, không tạo thêm input handler trên Piece hoặc Carrier:

| Phím | Gọi |
| --- | --- |
| 1 | ApplyQueryCase(Baseline) |
| 2 | ApplyQueryCase(ScreenBlocks) |
| 3 | ApplyQueryCase(AllLabelsOverlap) |
| 4 | ApplyQueryCase(NoQueriesOnB) |
| 5 | ApplyQueryCase(AChangesType) |
| 6 | ApplyQueryCase(NoQueriesOnAll) |
| T | RunChannelQuery |
| O | RunObjectQuery |
| F1 | PrepareMoveCase(BothBlock) |
| F2 | PrepareMoveCase(BarrierOverlaps) |
| F3 | PrepareMoveCase(CarrierIgnores) |
| F4 | PrepareMoveCase(EventsDisabled) |
| I | Carrier.MoveToCheckpoint(InsideM), in result/state |
| P | Carrier.MoveToCheckpoint(EndM), in result/state |
| L | DumpQuery và Carrier.ReadMoveState, không di chuyển |

Nếu project dùng một input stack làm phím này bị feature khác xử lý, dựng project Blank riêng như đã nêu; không thêm cùng phím vào mọi Actor để “chắc ăn”. Mục tiêu bài này không phải khảo sát mọi cấu hình input.

Mỗi event gọi CanOperate trước; các lệnh gọi Carrier vẫn phải kiểm tra bAccepted trả về của Carrier. Blueprint không dereference CarrierRef nếu Controller đã hết vòng đời.

### 10.3. Baseline thao tác tuần tự

Một vòng sử dụng Q rõ nghĩa:

1. K, ghi Configure=true và cấu hình hai làn.
2. 1 rồi T: Q1.
3. O không đổi case: O1.
4. 2 rồi T: Q2.
5. O không đổi case: O2.
6. 3 rồi T: Q3.
7. 1 rồi T: Q1 mới với serial mới, xác nhận reset case.
8. L chỉ đọc lại, serial không tăng.

Một vòng M độc lập:

1. F1, ghi StartM và cặp Block/Block.
2. P một lần, đọc position/sweep block.
3. F2 để reset rồi I, ghi state khi ở giữa Barrier.
4. P, ghi state khi đã ra khỏi Barrier.
5. F3 để reset rồi I/P, đối chiếu Ignore.
6. F4 để reset rồi I/P, đối chiếu không có event notification.
7. L chỉ đọc, không nhận một chuyển động mới.

Không nhấn hai nút đổi case cùng frame rồi đoán thứ tự. Không dùng log M của trước F2 để kết luận ca F2, vì reset tạo precondition mới.

### 10.4. Cổng đóng

Controller EndPlay đặt bEnded=true, bReady=false, Rows.Clear(), bỏ registry/Carrier/Camera references. Không tự restore view hoặc collision của World đang chuyển quyền. Fixture chỉ sở hữu map thử; một sản phẩm tích hợp vào hệ lớn phải có owner/config lifecycle khác.

Các events direct trên Sphere thuộc Blueprint instance; recipe không tạo binding dynamic lặp mỗi lần Prepare. Nếu bạn thay sang event dispatcher đăng ký ngoài, cần handle/unbind rõ ràng, không dùng nhiều lần Bind để tạo một counter nhân đôi.

## 11. Ma trận Q: dự đoán theo đúng chính sách

### 11.1. Oracle của hàng đọc nhãn

Tất cả ca bên dưới bắt đầu bằng ApplyQueryCase tương ứng thành công. Distances chỉ dùng làm kiểm tra hình học phụ với dung sai 1 cm trong fixture box đơn giản; oracle chính là component/tập/Blocking. Nếu engine hoặc geometry khác cho sai lệch, ghi lại để điều tra, không tăng dung sai không giới hạn.

| Case | Query | nodeBool dự kiến | PieceId theo thứ tự | Blocking ở ca channel |
| --- | --- | --- | --- | --- |
| Baseline | Channel | true | A, B | false, true |
| Baseline | Objects | true | A, B, C | Không dùng làm oracle chặn |
| ScreenBlocks | Channel | true | A, Screen | false, true |
| ScreenBlocks | Objects | true | A, B, C | Không xét Screen ngoài filter |
| AllLabelsOverlap | Channel | false | A, B, C | false, false, false |
| AllLabelsOverlap | Objects | true | A, B, C | Không đổi object types |
| NoQueriesOnB | Channel | true | A, C | false, true |
| NoQueriesOnB | Objects | true | A, C | B không tham gia query |
| AChangesType | Channel | true | A, B | false, true |
| AChangesType | Objects | true | B, C | A không thuộc ExhibitLabel |
| NoQueriesOnAll | Channel | false | Không hàng | Không có hit |
| NoQueriesOnAll | Objects | false | Không hàng | Không có hit |

Mọi InitialOverlap dự kiến false vì StartQ nằm ngoài các Box. Dữ kiện này sai nghĩa là cần dừng kiểm tra hình học đầu vào, không phải “một cách khác để có cùng count”.

Khoảng cách entry theo thiết kế: A≈170, Screen≈370, B≈570, C≈770 cm. Chúng được tính từ tâm x trừ nửa chiều Box trên X; đó là tính toán trên hình học khai báo, không phải số đo engine. Không ghi Impact Point của một row không tồn tại bằng vị trí cuối trace.

Epic phân biệt multi trace by channel dừng tại blocking đầu tiên với multi for objects lấy những loại được chọn trên đoạn. [Traces Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/traces-in-unreal-engine---overview?application_version=5.6) Vì vậy bảng không thể được thay bằng quy tắc “multi luôn đi qua mọi thứ”.

### 11.2. Ba phép đối chiếu làm rõ từng trục

**Giữ type, đổi response:** Baseline → ScreenBlocks làm kết quả Channel đổi nhưng bộ lọc Objects vẫn có cùng ba nhãn. Đây là bằng chứng dự kiến rằng phản hồi LabelRead và danh tính ExhibitLabel không cùng một trường.

**Giữ response, đổi type:** Baseline → AChangesType giữ A.LabelRead=Overlap nhưng loại A đổi sang WorldDynamic. Channel vẫn có A, Objects mất A. Nếu cả hai query đều mất A, cần kiểm tra việc Apply case có vô tình đổi CollisionEnabled/response không.

**Giữ type/response, bỏ query participation:** NoQueriesOnB loại B khỏi cả hai đường. Đây là cổng trước chính sách. Không dùng việc B vẫn render để bác kết quả query.

Các cặp trên là ca độc lập để nhận diện biến, không là chứng minh toàn bộ hệ collision của game. Chúng chỉ có nghĩa khi preflight geometry và registry giữ nguyên.

### 11.3. Số hàng không bằng số nhãn nghiệp vụ

Q2 có hai hàng nhưng chỉ một hàng mang nhãn A; Screen là vật chặn không thuộc A/B/C. Nếu giao diện chỉ muốn in tên nhãn, có thể lọc ở **lớp trình bày** sau report, song vẫn giữ Screen trong report chẩn đoán.

Không gọi O2 để “bổ sung” B/C rồi trình bày như thể chính sách LabelRead đã đọc qua Screen. Làm vậy trộn hai câu hỏi và phá ý nghĩa che khuất của ứng dụng.

Bài này chưa xây hệ đọc nhãn người dùng cuối. Một thiết kế accessibility thật có thể cho phép một danh mục văn bản độc lập với bố cục 3D; cần ghi chính sách đó tường minh thay vì vô tình dựa vào object query.

## 12. Ma trận M: di chuyển, overlap state và event

### 12.1. Cặp response đối ứng

Với Sphere Pawn và Barrier WorldStatic, hai ô cần so là:

```text
Sphere response đối với WorldStatic
Barrier response đối với Pawn
```

Không đọc Barrier.WorldStatic để trả lời câu Sphere có bị chặn không. Barrier đang trả lời cho **loại của phía kia**, không trả lời cho danh tính của chính nó.

Ở phạm vi mẫu, Block/Block tạo cổng chặn; một phía Overlap thay vì Block không tạo cùng chặn; một phía Ignore loại tương tác của cặp. Điều kiện event là lớp bổ sung. Không suy từ bảng này rằng mọi move không sweep hoặc mọi hệ physics đều có cùng đường thực thi.

### 12.2. Oracle của checkpoint

| Ca | Bước | Vị trí / Sweep Hit dự kiến | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| M1 BothBlock | StartM→EndM | Blocking=true, HitComponent=Barrier.Box, actual.X nhỏ hơn 300 | Không có bằng chứng người dùng đã đi bằng Character |
| M2 BarrierOverlaps | StartM→InsideM | Không blocking, actual≈InsideM; cặp overlap được phép quan sát | Chưa xác nhận đếm khách bền qua lifecycle |
| M2 tiếp | InsideM→EndM | Không blocking, actual≈EndM; cuối không còn chồng hình Barrier | Không đòi số event giống mọi cấu hình khác |
| M3 CarrierIgnores | StartM→InsideM→EndM | Không blocking, tới checkpoint; không tương tác cặp được nhận | Không là kiểm thử response LabelRead |
| M4 EventsDisabled | StartM→InsideM→EndM | Không blocking, tới checkpoint; không có notification được yêu cầu | Counter 0 không chứng minh hình học không giao nhau |

Với M1, tâm Sphere tiếp xúc mặt Barrier gần x=250 trong hình học khai báo, nhưng oracle vận hành không buộc tọa độ bằng đúng 250.0000. Kiểm tra không xuyên qua, HitComponent đúng, không initial penetration và ghi actual với dung sai đã nêu. Những chi tiết giải quyết contact không nên bị thay bằng một đẳng thức thập phân không có căn cứ.

Với M2, đọc Is Overlapping Component ở InsideM khi cả hai Generate Overlap Events bật, rồi đọc lại ở EndM. Giữ trace Begin/End như chứng cứ riêng. Nếu StartM đã overlap vì geometry sai, ca không hợp lệ; không reset counter để che precondition.

Với M4, overlap tracking/cache có thể không được duy trì như ca bật event. Do đó **không dùng IsOverlappingComponent=false làm bằng chứng không có giao hình** khi các cờ notification đã tắt. Hình học checkpoint InsideM tự cho thấy Sphere nằm trong Box; notification và query state không phải một định nghĩa hình học duy nhất.

### 12.3. Query không tự thay event

Gọi RunChannelQuery trong Q1 không phải thao tác di chuyển Carrier vào Barrier. OutHits có một row Blocking không yêu cầu OnComponentHit đã chạy trên Piece. Tương tự, một row Overlap của channel không đồng nghĩa Sphere.BeginObserved phải tăng.

Đối chiếu bằng hai nhóm biến khác nhau:

```text
Query:
    QuerySerial / LastQueryBool / Rows

Movement:
    requested / actual / SweepBlocking / SweepComponent

Notification:
    BeginObserved / EndObserved / checkpoint và điều kiện event
```

Nếu bạn đặt cùng một counter cho cả ba nhóm rồi thấy nó tăng, sẽ không biết nhóm nào thực sự đã hoạt động. Tách nhóm là một lựa chọn của thiết kế quan sát, không chỉ là cách đặt tên log.

## 13. Lỗi thường gặp và cách sửa

Giữ snapshot đầu lệch, kiểm tra: World/instance → component → query participation → geometry → policy/filter → output → event. Không đổi tất cả cùng lúc.

| Triệu chứng | Nguyên nhân trong fixture | Sửa có phạm vi |
| --- | --- | --- |
| Thấy mesh nhưng không hit | Visual không phải Box được query, Box không tham gia query hoặc đoạn không cắt Box; hình ảnh không chứng minh root có thể được hỏi | Ghi đúng root, Collision Enabled, vị trí/extent và StartQ/EndQ; sửa precondition lệch rồi áp lại case, không bật collision cho visual |
| Channel mất B/C khi Screen Block | Screen là blocking hit đầu tiên trong ScreenBlocks; đem oracle Baseline sang đây sẽ báo lỗi giả | Giữ A/Screen trong report thô của Channel và đối chiếu đúng hàng ScreenBlocks; muốn khảo sát Objects thì chạy wrapper riêng, không nối thêm B/C vào kết quả Channel |
| AllLabelsOverlap mất mọi row | Caller Branch theo nodeBool trước đọc array, nên tự bỏ các nonblocking hit hợp lệ | Cho BuildRows xử lý OutHits cả khi bool false; đối chiếu accepted=true, nodeBool=false, ba hàng A/B/C với Blocking=false của đúng serial |
| Count nhân đôi | Visual tạo collision phụ, phá invariant một collision component mỗi Piece; số lượng không còn là danh tính hợp lệ | Giữ ActorName/ComponentName của raw hit, đặt visual về No Collision và dựng ca mới; không AddUnique để che vi phạm |
| Sphere xuyên Barrier | Một phía Ignore hoặc move không Sweep; chỉ nhìn response của Barrier bỏ sót cặp đối ứng | Ghi Sphere.WorldStatic và Barrier.Pawn cùng pin Sweep của move; reset bằng PrepareMoveCase đúng tên rồi đo requested/actual/Sweep Hit, không teleport bù sau phép thử |
| Không có Begin event | Hai flag, observer hoặc bộ lọc OtherComp chưa đúng; query row hoặc geometry giao nhau chưa đủ chứng minh notification | Ở ca M2 riêng, hậu kiểm flags hai bên và subscription của Sphere, lọc đúng Barrier.Box, lưu state/event theo I rồi P; không lấy M4 tắt event làm bằng chứng lỗi hình học |
| Move true bị đọc là đến đích | Return của move có sweep báo việc đã dịch chuyển, không cam kết đạt endpoint; kết luận đến đích có thể sai khi bị chặn sớm | So LastMoveActual với checkpoint bằng dung sai của fixture và đọc blocking component/Sweep Hit; giữ cả requested và actual thay vì chỉ in bool |
| Query mới có row cũ | Caller không xóa snapshot khi từ chối hoặc nhặt log của serial khác; trông như ca mới đã chạy | Reset output ở đầu wrapper như mục 9, giữ accepted/error rõ ràng và chỉ ghép hàng cùng kind/case/serial; nếu rejected thì không công bố hàng thành công trước đó |

Không dùng Simulate camera hoặc reference của PIE cũ để bác phép thử Carrier hiện hành.

## 14. Hồ sơ nghiệm thu

Mỗi lượt ghi engine patch/build, map, Standalone, runtime class, channel/type, component names và case/serial. Các cổng độc lập:

| Cổng | Chứng cứ cần giữ | Hiện có |
| --- | --- | --- |
| Tích hợp | Blueprint compile, registry, channels, geometry | NOT RUN |
| Channel | Bool và mọi row kể cả nonblocking | NOT RUN |
| Objects | Bộ lọc và tập component của cùng case | NOT RUN |
| Move | Hai response, sweep, requested/actual/hit | NOT RUN |
| Event | Checkpoint, flags và trace đã lọc | NOT RUN |
| Lifecycle | Không dùng refs/log lượt cũ | NOT RUN |

Compile lỗi thì dừng runtime; driver chưa được gọi thì chưa có query. Không có chứng cứ riêng thì không nghiệm thu packaged, hiệu năng hoặc mạng. Đổi/xóa channel dùng chung không là thao tác vô hại. [Collision Settings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-settings-in-the-unreal-engine-project-settings?application_version=5.6)

### 14.1. Gói bàn giao và quyết định đạt theo từng cổng

Đối với mỗi ca, người nhận cần ghép được **đầu vào đã hậu kiểm → thao tác thực sự được gọi → output → đối chiếu oracle**. Lưu record cấu hình trước thao tác, header và toàn bộ rows của query; đối với move lưu checkpoint, requested/actual, Sweep Hit, flags và trace observer. Không ghép ảnh debug draw của lần trước với serial hiện tại. Nếu request rejected, giữ mã lỗi và ghi chưa có phép thử hợp lệ, không coi mảng rỗng là ca NoQueriesOnAll đạt.

Đánh dấu một cổng đạt chỉ khi có chứng cứ thật tương ứng và nó khớp toàn bộ tiêu chí của cổng đó. Một cổng chưa chạy vẫn NOT RUN dù các cổng khác đạt; cổng sai cần giữ record đầu lệch và lý do chưa đạt. Trong tài liệu hiện tại, các giá trị ở ma trận là dự đoán có điều kiện, không phải log thu được hay xác nhận compile thành công.

## 15. Bài thực hành độc lập

Không mở phần đáp án trước khi viết bộ kết quả và lý do.

### Bài 1. Cùng Box, hai câu hỏi

Trong Q baseline, chỉ đổi A.LabelRead từ Overlap sang Ignore. Object Type của A vẫn ExhibitLabel và Query Only còn bật. Dự đoán PieceId của query Channel và Objects. NodeBool của Channel có phải false không?

### Bài 2. Vách và danh mục

Ở ScreenBlocks, một bạn nối Object query để lấy B/C rồi ghi “LabelRead đã đọc đủ ba nhãn”. Chỉ ra lỗi của kết luận và đề xuất hai tên chức năng không gây hiểu nhầm.

### Bài 3. Hai phía của sweep

Sphere thuộc Pawn, Barrier thuộc WorldStatic. Sphere.WorldStatic=Overlap, Barrier.Pawn=Block, cả hai Query Only. Dự đoán chặn chuyển động trong làn M. Nếu cần notification, kiểm tra thêm gì? Có cần đổi class Actor thành Pawn chỉ để thử cặp này không?

### Bài 4. Count đúng nhưng component sai

Q baseline trả hai hit, đều cùng Actor A: một Box và một VisualCube. Có thể chấp nhận vì tổng row bằng hai như oracle không? Viết precondition bị phá và cách giữ bằng chứng thay vì che nó.

### Bài 5. False nhưng ba hàng

AllLabelsOverlap trả nodeBool=false và OutHits có A/B/C. Một bản sửa xóa OutHits khi bool false. Nêu cách phân biệt bAccepted của wrapper, nodeBool và Rows.Num; dự đoán báo cáo đúng của ca này.

### Bài 6. Không có event không phải không giao hình

M4 đi tới InsideM, counter BeginObserved vẫn 0 và IsOverlappingComponent trả false. Người thử báo Sphere không nằm trong Barrier. Dùng tọa độ/hình học và cờ cấu hình để phản biện; nêu chứng cứ nào còn thiếu cho notification.

## 16. Câu hỏi tự kiểm tra

1. Vì sao một Actor có thể có nhiều chính sách collision?
2. LabelRead có là một Object Type của bảng A không?
3. Một row channel nonblocking có tự chứng minh event overlap đã phát không?
4. Tại sao không dùng chỉ số numeric của custom channel từ project khác?
5. Đổi Object Type có tự đổi lớp kế thừa của Blueprint không?
6. Vì sao Sweep Hit và actual location quan trọng hơn việc chỉ nhìn return của SetActorLocation?
7. Tại sao BeginObserved không dùng làm Rows.Num?
8. Một ca Query Only đạt có nghiệm thu rigid-body simulation không?

## 17. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Channel chỉ còn B, B blocking nên nodeBool vẫn true. Objects vẫn A/B/C vì A giữ type và query participation. Không thay hai chính sách bằng một quy tắc “Ignore mọi thứ”.

**Bài 2.** Kết quả Objects không là kết quả của LabelRead. Có thể đặt tên “Danh mục nhãn trên đoạn” và “Đọc theo cổng che khuất”; giữ hai report riêng và công bố chính sách accessibility tường minh.

**Bài 3.** Cặp không tạo chặn như Block/Block. Notification còn cần cờ Generate Overlap Events hai bên, đúng component và bước tiếp xúc được ghi. Body Object Type Pawn không yêu cầu Blueprint phải đổi lớp chỉ để mô hình hóa truy vấn của bài.

**Bài 4.** Không nhận. Visual đã phá điều kiện một collision component mỗi Piece; identity/tập không khớp A/B dù count tình cờ đúng. Lưu raw hit components, sửa Visual về No Collision, mở lượt/ca mới; không AddUnique để hợp thức hóa report cũ.

**Bài 5.** Wrapper có thể accepted=true vì đã query/chuyển report thành công. nodeBool=false vì không có blocking theo node channel. Rows.Num=3, ba Blocking=false. Lỗi ở caller bỏ output, không phải thiếu vật thể.

**Bài 6.** Tâm Sphere (300,400,100) trùng tâm Box Barrier, nên hình học khai báo giao nhau. Hai cờ event đã tắt; cache overlap false không chứng minh khoảng cách hình học. Muốn nghiệm thu notification cần ca M2 riêng với cờ bật, bước đi và trace đã lọc, không đổi nghĩa dữ liệu của M4.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Cấu hình nằm trên từng Primitive Component; capsule, mesh và vùng cảm nhận có thể khác nhau.
2. Không. Nó là câu hỏi trace; A.Box mang Object Type ExhibitLabel trong baseline.
3. Không. Row là kết quả query; event có đường thực thi và điều kiện notification riêng.
4. Slot thuộc cấu hình project; tên đúng trong editor mới nối với định nghĩa đang dùng.
5. Không. Đó là danh tính body cho filtering, không là thay kế thừa hoặc tự thêm input.
6. Sweep có thể dịch một phần rồi bị chặn; bool không là lời hứa đạt endpoint.
7. Counter ghi notification của subscription, trong khi query rows ghi hit của một lần hỏi.
8. Không. Fixture cố ý không mô phỏng rigid body; cần setup và chứng cứ khác.

</details>

## 18. Checklist nghiệm thu

- [ ] Chỉ đúng root collision component và chứng minh visual không tạo hit phụ.
- [ ] Phân loại được ExhibitLabel, LabelRead và ba response bằng ba câu khác nhau.
- [ ] Ghi Collision Enabled trước khi giải thích một response.
- [ ] Dự đoán Q1/Q2/Q3 mà không Branch bỏ nonblocking rows.
- [ ] Đối chiếu đổi response, đổi type và bỏ query bằng ba ca độc lập.
- [ ] Đọc đúng hai response đối ứng của Pawn–WorldStatic.
- [ ] Ghi requested/actual/Sweep Hit thay vì chỉ return bool.
- [ ] Không lấy counter event thay hit count hoặc ngược lại.
- [ ] Phân biệt reset fixture với một lượt chuyển động được nghiệm thu.
- [ ] Giữ NOT RUN cho cổng chưa có chứng cứ thật.
- [ ] Không dùng reference của World cũ để dựng báo cáo lượt mới.
- [ ] Nêu rõ fixture không phải Character movement, physics simulation hoặc sản phẩm đã đóng gói.

## 19. Tài liệu tham khảo chính thức

- [Collision Overview — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6): thuật ngữ và điều kiện tương tác.
- [Collision Response Reference — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): cổng query/body và bảng response.
- [Traces Overview — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/traces-in-unreal-engine---overview?application_version=5.6): channel, object filtering và hit result.

Các API 5.5 về LineTraceMulti, LineTraceMultiForObjects, SetActorLocation, setter response và overlap event đã dẫn ngay tại phần sử dụng. Chúng không chứng nhận fixture nhắm 5.6 đã chạy. Toàn bộ bố cục, registry, graph, oracle và bài tập GalleryCollisionVocabulary là thiết kế học tập riêng, chưa là asset hay binary đã được nghiệm thu.
