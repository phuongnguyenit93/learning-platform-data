# Thiết lập collision preset cho nhân vật, vật thể và vùng tương tác

> **Trọng tâm bài học:** Một tủ trưng bày phải cản nhân vật, một vùng đọc nhãn phải cho nhân vật đi xuyên qua, còn hình trang trí không nên tạo thêm một nguồn va chạm. **Nguyên tắc cốt lõi:** Chọn preset theo trách nhiệm của từng component, kiểm tra cả hai phía tương tác và tách tín hiệu overlap khỏi quyền thực hiện hành động.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập một bảng preset có tên, Object Type, Collision Enabled và response rõ ràng cho capsule, vật thể rắn, vật mô phỏng và vùng tương tác.
2. Giải thích vì sao Query Only vẫn có thể phù hợp với CharacterMovement, còn Physics Only không thay thế một vùng cần truy vấn overlap.
3. Cấu hình đúng hai component tham gia overlap, thay vì chỉ đánh dấu một Actor là “trigger”.
4. Dựng một phòng thử có cùng dữ kiện, kiểm tra riêng chuyển động, sự kiện và lệnh đọc nhãn.
5. Từ chối một yêu cầu tương tác nếu sai người, sai component, ngoài vùng, cấu hình đã lệch hoặc phiên đã đóng.
6. Ghi hồ sơ bằng chứng theo ca, không coi tên preset, một ảnh Details hoặc một dòng BeginOverlap là chứng nhận toàn bộ sản phẩm.

## 1. Phạm vi và sản phẩm cần dựng

Bài thuộc chương **Va chạm và truy vấn**, trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Ví dụ là một phòng triển lãm ảo: khách đi trên sàn, gặp tủ kính, bước vào vùng đọc nhãn và nhìn một quả cầu mô phỏng trong làn riêng. Không có cơ chế chiến đấu, ngắm, vật thể gây sát thương hoặc tương tác với hệ thống ngoài trò chơi.

**Mốc thiết kế:** Unreal Engine 5.6, project Blueprint Blank riêng, một người ở Standalone. Các trang API được ghim 5.5 hoặc 5.6 sẽ ghi rõ ở liên kết. Nếu dùng nhánh engine khác, đối chiếu node và trường thực tế trước khi dựng; không đổi một node chỉ vì tên gần giống.

**Trạng thái bằng chứng:** Toàn bộ Blueprint, bảng cấu hình, tọa độ và kết quả dưới đây là thiết kế học tập. Chưa có asset được tạo, Blueprint được compile, phiên PIE/Standalone được chạy hoặc output packaged được nghiệm thu trong bài. Các ô NOT RUN là chủ đích, không phải kết quả thất bại.

Sản phẩm đầu-cuối gồm:

- Hai Object Channel của project: GalleryCase và GalleryZone.
- Sáu preset có tên bắt đầu bằng GP_.
- Một Character, một PlayerController, một GameMode và ba Actor Blueprint cho tủ, vùng nhãn, quả cầu.
- Map L_GalleryProfiles với sàn, vách, vị trí xuất phát và một vùng nhãn duy nhất.
- Graph setup có ngân sách chờ; graph di chuyển chỉ gửi ý định vào CharacterMovement.
- Graph overlap có lọc đúng capsule và API đọc nhãn tự kiểm tra lại điều kiện.
- Phiếu ca thử tách cấu hình, chuyển động, sự kiện, lệnh nghiệp vụ và mô phỏng.

Phần input chỉ là driver thử nghiệm bằng bàn phím, không phải bài triển khai Enhanced Input hay menu. Phần vật lý chỉ đối chiếu vật mô phỏng với sàn ở vận tốc thấp do trọng lực; không đánh giá mô phỏng tốc độ cao, ragdoll hoặc tính xác định xuyên nền tảng.

## 2. Preset là hợp đồng của component, không phải nhãn của Actor

### 2.1. Bốn lớp dữ kiện

Khi chọn một component hình học, hãy đọc bốn lớp khác nhau:

| Lớp | Câu hỏi cần trả lời trong phòng thử |
| --- | --- |
| Geometry | Engine đang dùng capsule, box hay simple collision của mesh nào? |
| Collision Enabled | Component tham gia truy vấn, mô phỏng, cả hai hay không tham gia? |
| Object Type và responses | Nó tự nhận loại gì và phản ứng thế nào với loại/channel khác? |
| Sự kiện và gameplay | Có yêu cầu phát overlap không, listener có đúng không, hành động còn hợp lệ không? |

Tên preset chỉ giúp tái sử dụng một tập cấu hình. Nó không tự thêm collision geometry cho một mesh rỗng, không bật Simulate Physics cho một vật vốn chưa mô phỏng và không định nghĩa ai được đọc nhãn.

Epic trình bày presets như các cấu hình có thể chọn trên physics body/component, gồm chế độ collision, loại object và response. Query Only dành cho truy vấn; Physics Only dành cho mô phỏng, không tham gia raycast/sweep/overlap query; chế độ cả hai hỗ trợ cả hai nhóm. [Collision Response Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6)

### 2.2. Hai component trên cùng Actor có thể có hai nhiệm vụ

Một BP_ProfileCase có:

- CaseBody: Box Collision vô hình, quyết định vùng rắn.
- CaseVisual: Static Mesh chỉ vẽ hình, NoCollision.

Nếu cả hai cùng block, một lần sửa box có thể chưa thay hành vi vì mesh vẫn là nguồn cản thứ hai. Nếu chỉ đổi preset trên CaseVisual, CaseBody vẫn giữ cấu hình cũ. Trước khi tranh luận response, xác định **đúng component đang tham gia**.

Tương tự, trên Character:

- CapsuleComponent mang GP_Visitor và là hình học để CharacterMovement kiểm tra sàn, vách, tủ và quan hệ với vùng.
- Mesh kế thừa cùng phần hình vẽ bổ sung giữ GP_Decor, tránh tạo một body thứ hai làm lệch kết quả của capsule.
- Camera biểu diễn góc nhìn, không thay capsule để kết luận khách đã vào vùng hoặc đã chạm tủ. Khi hai dấu hiệu khác nhau, ghi riêng vị trí camera và capsule.

### 2.3. Phải đọc cả hai phía

Với hai body cần chặn nhau, cấu hình một bên Block chưa đủ để kết luận có chặn. Nếu phía còn lại Ignore, kết quả không thể được suy từ ô Block đầu tiên. Overlap cũng không chỉ là một checkbox trên vùng. [Collision Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6)

Bảng suy luận giấy dùng cho các cặp của bài:

| Bên A phản ứng với loại B | Bên B phản ứng với loại A | Kết luận mục tiêu của fixture |
| --- | --- | --- |
| Block | Block | Có thể cản nhau khi hình học/chế độ chuyển động phù hợp |
| Overlap | Overlap | Không tạo tường; là ứng viên overlap khi điều kiện query/event phù hợp |
| Ignore | Overlap | Không nhận đây là cặp phát overlap của sản phẩm |
| Ignore | Ignore | Hai bên cố ý không có tương tác collision với nhau |

## 3. Sản phẩm mẫu: GalleryProfilesLab

### 3.1. Các chủ thể và giới hạn

Fixture có đúng một khách V và một vùng Z trong map. V được GameMode spawn qua PlayerStart. Z tồn tại sẵn, được Controller đăng ký đúng V sau khi các BeginPlay cần thiết hoàn tất. Không tự tìm khách khác sau setup.

| Chủ thể | Trách nhiệm | Không có trách nhiệm |
| --- | --- | --- |
| V.Capsule | Di chuyển, bị sàn/tủ/vách cản, overlap Z | Mô phỏng rigid body hoặc làm nguồn nhãn |
| CaseBody | Hình rắn của tủ | Phát sự kiện đọc nhãn |
| Z.ZoneBox | Biểu diễn phạm vi cho phép đọc | Cản bước chân hoặc tự tăng số lần đọc |
| Prop.Mesh | Quả cầu có trọng lực trong làn riêng | Đóng vai khách hoặc kích hoạt nhãn |
| Visual | Trình bày màu/hình | Tạo collision phụ |
| Controller | Setup, input, hiển thị kết quả thử | Đặt lại vị trí để giả đã vượt ca va chạm |

### 3.2. Các bất biến

1. Chỉ một nơi ghi vị trí V: CharacterMovement. Driver không gọi SetActorLocation, AddActorWorldOffset hoặc teleport.
2. Capsule là primitive duy nhất của V được dùng cho collision trong ca nền.
3. Chỉ ZoneBox có listener overlap của vùng. Không gắn thêm ActorBeginOverlap để tăng cùng bộ đếm.
4. Event không tự đọc nhãn. Mỗi E hợp lệ mới là một yêu cầu nghiệp vụ.
5. OutCaption rỗng ở mọi lần TryReadCaption trả false.
6. AcceptedReads chỉ tăng sau toàn bộ validation của lần gọi đó.
7. Profile name đúng nhưng response/flags sai vẫn bị xem là cấu hình không đạt.
8. CloseZone thu quyền đọc ngay, không cần chờ một EndOverlap.
9. Begin/End counters là chứng cứ của đường event trong fixture, không là số người của toàn level.
10. Một lần EndPlay không được dùng để chứng minh mọi asset hoặc mọi bộ nhớ đã bị thu hồi.

### 3.3. State và counters

Trên Zone:

- InitFinished: BeginPlay của vùng đã hoàn tất; không có nghĩa cấu hình đã đạt.
- ConfigValid và InitError: kết quả kiểm tra nền của vùng.
- bOpen: vùng đang nhận lệnh.
- RegisteredVisitor: đúng instance V được đăng ký.
- bObservedInside: cờ tiện hiển thị từ event hợp lệ, không là quyền đọc.
- RawBegins/RawEnds: callback đã tới ZoneBox khi vùng còn initialized.
- RelevantBegins/RelevantEnds: callback qua filter actor/component của V.
- AcceptedReads: số lệnh đọc được nhận.
- LastResult: mã kết quả gần nhất, chỉ là diagnostic.

Trên Controller:

- bSetupComplete, bSetupFault, SetupAttempts và SetupStartTime.
- Visitor, Zone: các reference của đúng lượt.
- LastCaption, LastRequestResult: kết quả lần nhấn E gần nhất.
- bEnding: chặn input khi Controller kết thúc.

Các flag là Boolean; InitError/LastResult là Name; RegisteredVisitor là BP_ProfileVisitor reference. Counters dùng Integer, mặc định 0; cờ mặc định false, reference None. InitError ban đầu NOT_INITIALIZED, LastResult=NOT_READY. Counters bắt đầu 0 trong phiên mới. Không có ResetCounters trong lúc chạy baseline. Muốn ca mới, dừng phiên và mở fixture mới; nếu đổi cấu hình, lưu và ghi rõ thay đổi trước lần chạy tiếp.

### 3.4. Luồng nhận một yêu cầu đọc

```mermaid
flowchart TD
    A["E trên Controller đã setup"] --> B{"Controller và đúng Visitor còn hợp lệ"}
    B -->|Không| X["Từ chối, caption rỗng"]
    B -->|Có| C["Gọi Zone.TryReadCaption"]
    C --> D{"Zone initialized và open"}
    D -->|Không| X
    D -->|Có| E{"Requester là visitor đã đăng ký"}
    E -->|Không| X
    E -->|Có| F{"Đúng fixture và đúng capsule"}
    F -->|Không| X
    F -->|Có| G{"Preset, responses, query và event flags đạt"}
    G -->|Không| X
    G -->|Có| H{"ZoneBox đang overlap capsule"}
    H -->|Không| X
    H -->|Có| I["Tăng AcceptedReads"]
    I --> J["Trả caption và mã kết quả"]
    X --> K["Ghi diagnostic không dùng caption cũ"]
    J --> K
    L["Begin hoặc End overlap"] --> M["Lọc actor/component rồi cập nhật quan sát"]
    M -.->|"Không cấp quyền thay validation"| H
```

## 4. Từ vựng channel và bảng preset

### 4.1. Tạo channel trong project thử

Mở Project Settings → Engine → Collision trong project Blank riêng. Tạo:

| Tên | Loại | Default Response |
| --- | --- | --- |
| GalleryCase | Object Channel | Block |
| GalleryZone | Object Channel | Ignore |

Không tạo hai tên ấy dưới Trace Channels. Không dùng số ECC_GameTraceChannel cụ thể trong recipe: số nội bộ phụ thuộc cấu hình project. Trong Blueprint, chọn enum theo tên đang hiện. Nếu không thấy tên, đóng/mở lại các editor liên quan theo yêu cầu của phiên engine rồi kiểm tra; không chọn một enum khác cho xong.

Epic cho phép tạo Object/Trace Channel với tên và default response, đồng thời tạo Custom Preset ở phần Collision của Project Settings. [Add a Custom Object Type — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/add-a-custom-object-type-to-your-project-in-unreal-engine?application_version=5.6)

### 4.2. Sáu preset của bài

Tạo từng preset có tên chính xác. Dấu B/O/I trong các bảng nghĩa Block/Overlap/Ignore. Với các channel không liệt kê, đặt **Ignore** trong fixture này; không giữ giá trị cũ tùy tiện.

| Preset | Collision Enabled | Object Type | Simulate Physics đặt trên component |
| --- | --- | --- | --- |
| GP_Visitor | Query Only | Pawn | false |
| GP_WalkSolid | Query and Physics | WorldStatic | false |
| GP_DisplayCase | Query and Physics | GalleryCase | false |
| GP_LabelZone | Query Only | GalleryZone | false |
| GP_SimProp | Query and Physics | PhysicsBody | true |
| GP_Decor | No Collision | WorldDynamic | false |

“Simulate Physics đặt trên component” là cột recipe riêng, không phải lời hứa preset tự bật nó. Cả Mobility, gravity và geometry vẫn phải được cấu hình ở Actor/Component.

| Preset | WorldStatic | WorldDynamic | Pawn | PhysicsBody | GalleryCase | GalleryZone |
| --- | --- | --- | --- | --- | --- | --- |
| GP_Visitor | B | B | B | B | B | O |
| GP_WalkSolid | B | B | B | B | B | I |
| GP_DisplayCase | B | B | B | B | B | I |
| GP_LabelZone | I | I | O | I | I | I |
| GP_SimProp | B | B | B | B | B | I |
| GP_Decor | I | I | I | I | I | I |

Trace responses được ghi riêng, dù baseline không dùng trace để đọc nhãn:

| Preset | Visibility | Camera |
| --- | --- | --- |
| GP_Visitor | Ignore | Ignore |
| GP_WalkSolid | Block | Block |
| GP_DisplayCase | Block | Block |
| GP_LabelZone | Ignore | Ignore |
| GP_SimProp | Block | Block |
| GP_Decor | Ignore | Ignore |

### 4.3. Các flags không được bỏ quên

| Component | Generate Overlap Events | Simulation Generates Hit Events | Mobility |
| --- | --- | --- | --- |
| Visitor.Capsule | true | false | Theo Character |
| Visitor.Mesh và Visual phụ | false | false | Theo cha, NoCollision |
| CaseBody | false | false | Static |
| CaseVisual | false | false | Static, NoCollision |
| ZoneBox | true | false | Static |
| ZoneMarker | false | false | Static, NoCollision |
| SimProp.Mesh | false | false | Movable |
| Sàn/vách | false | false | Static |

Không bật hit notifications chỉ để biết vật đã bị chặn. Ca này không tiêu thụ OnHit; nếu sau này cần một listener hit, đó là một đường chứng cứ khác phải thiết kế và lọc riêng.

Với overlap events, cả component phát vùng lẫn component kia đều cần Generate Overlap Events. API OnComponentBeginOverlap của Epic ghi rõ điều kiện ở cấp component. [OnComponentBeginOverlap — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentBeginOverlap?application_version=5.5)

### 4.4. Cách rà thay vì chụp một tên

Sau khi chọn GP_Visitor trên capsule, mở rộng Collision và đối chiếu bảng response. Làm tương tự với ZoneBox. Nếu chỉnh một response riêng làm UI chuyển sang Custom, đó là dấu hiệu cấu hình instance đã lệch hợp đồng, không phải lỗi tên preset.

Khi dùng Set Collision Profile Name ở một thiết kế runtime khác, nhớ nó thay tập collision settings; những override trước đó không có quyền mặc nhiên sống sót. Bài nền chọn preset trong defaults/editor và không đổi profile runtime. [SetCollisionProfileName — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetCollisionProfileName?application_version=5.5)

## 5. Dựng hình học và các Blueprint không có logic ẩn

### 5.1. Danh mục asset

Tạo dưới /Game/GalleryProfilesLab:

| Asset | Parent hoặc loại | Vai trò |
| --- | --- | --- |
| E_GalleryBodyKind | Blueprint Enum | Visitor, WalkSolid, DisplayCase, LabelZone, SimProp, Decor |
| F_GalleryResponseRule | Blueprint Struct | Một cặp Channel/Response |
| F_GalleryProfileSpec | Blueprint Struct | Kỳ vọng cấu hình của một vai trò |
| BFL_GalleryProfileChecks | Blueprint Function Library | Dựng spec và đọc lại component |
| BP_ProfileVisitor | Character | Capsule đi bộ và camera |
| BP_ProfileController | PlayerController | Setup, input, yêu cầu nhãn |
| BP_ProfileMode | GameModeBase | Chọn đúng Pawn/Controller |
| BP_ProfileCase | Actor | Box rắn cùng visual |
| BP_ProfileLabelZone | Actor | ZoneBox, listener, quyền đọc |
| BP_ProfileSimProp | Actor | Quả cầu mô phỏng ở làn riêng |
| L_GalleryProfiles | Level | Cảnh thử đã lưu |

Các struct/function library là dữ liệu và recipe Blueprint phải tự dựng trong Editor. Các khối text dưới đây mô tả thứ tự node, giá trị pin và các nhánh, **không phải script có thể dán nguyên văn để engine tự sinh asset**.

Dùng Engine Basic Shapes Cube và Sphere hoặc bản sao trong project thử, sau khi mở Static Mesh Editor và xác nhận simple collision của chúng. Không chọn một mesh đẹp chưa có geometry rồi quy mọi hành vi đi xuyên cho preset. Epic tách việc tạo collision geometry của Static Mesh khỏi việc chọn preset trên component. [Setting Up Collisions With Static Meshes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-collisions-with-static-meshes-in-unreal-engine?application_version=5.6)

### 5.2. Cấu trúc Character

Trong BP_ProfileVisitor:

1. Giữ CapsuleComponent làm root. Đặt Capsule Radius=34 cm, Capsule Half Height=88 cm, Scale=(1,1,1), preset GP_Visitor.
2. Đặt Generate Overlap Events=true, Simulate Physics=false trên capsule.
3. Mesh inherited dùng GP_Decor, overlap=false; có thể để chưa gán skeletal mesh. Fixture không cần animation.
4. Có thể thêm Cube visual tại relative (0,0,-30), scale (0.4,0.4,0.8), dùng GP_Decor. Đây chỉ là dấu thấy nhân vật, không là body.
5. Thêm SpringArm gắn vào capsule, relative location=(0,0,55), relative rotation=(-15,0,0), Target Arm Length=260, Use Pawn Control Rotation=false.
6. SpringArm: Do Collision Test=true, Probe Channel=Camera, Probe Size=12; camera lag và rotation lag=false trong ca nền.
7. Camera gắn socket cuối arm, relative location/rotation bằng 0, FOV=80, Use Pawn Control Rotation=false.
8. Use Controller Rotation Yaw/Pitch/Roll=false. CharacterMovement Orient Rotation to Movement=false; hướng camera vì thế cố định theo World của map.
9. CharacterMovement Max Walk Speed=180 cm/s, Max Acceleration=800, Braking Deceleration Walking=800; giữ Gravity Scale=1, Movement Mode mặc định đi bộ khi có sàn.
10. Không tạo graph Tick đặt transform, không bật physics cho capsule, không đặt Auto Possess Player trên một Character được kéo vào map.

SpringArm chỉ hỗ trợ xử lý khoảng camera bị cản theo cấu hình probe; nó không bảo đảm loại bỏ mọi trường hợp xuyên hình. [Using Spring Arm Components — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-spring-arm-components-in-unreal-engine?application_version=5.6) Ca đọc nhãn không dùng vị trí camera nên không cần suy quyền tương tác từ việc camera có rút lại hay không.

Trên Character tạo biến:

| Tên | Kiểu | Ban đầu |
| --- | --- | --- |
| InitFinished | Boolean | false |
| ConfigValid | Boolean | false |
| InitError | Name | NOT_INITIALIZED |
| Ending | Boolean | false |

Event BeginPlay gọi CheckProfile trên Capsule với Kind=Visitor và trên Cube/Mesh có dùng với Kind=Decor. Nếu có lỗi, ConfigValid=false, lưu diagnostic, sau đó InitFinished=true. Nếu đạt hết, ConfigValid=true, InitError=None, InitFinished=true. Không gọi SetCollisionProfileName để “tự chữa” defaults; ca cấu hình sai phải được nhìn thấy.

Event EndPlay đặt Ending=true, ConfigValid=false. Không cần đợi một destructor hoặc GC để ngừng nhận lệnh.

### 5.3. Tủ, vùng và quả cầu

**BP_ProfileCase:**

- Thêm Box Collision làm root, tên CaseBody; Box Extent=(50,50,50), Scale=(1,1,1).
- GP_DisplayCase, overlap=false, simulate=false, Mobility=Static.
- Thêm Cube mesh con CaseVisual, relative transform 0/0/1 để full size 100 cm khớp box. GP_Decor, overlap=false.
- Không có input, event overlap, Tick hoặc graph di chuyển.

**BP_ProfileLabelZone:**

- Box Collision làm root, tên ZoneBox; Box Extent=(130,120,100), Scale=(1,1,1).
- GP_LabelZone, overlap=true, simulate=false, Mobility=Static.
- Thêm visual marker tùy chọn làm con, GP_Decor. Có thể dùng Cube mỏng tại relative Z=-98, scale (2.6,2.4,0.02) để thấy dấu trên sàn.
- Marker không thay Box Extent và không được có overlap listener.
- Logic của vùng ở mục 8.

**BP_ProfileSimProp:**

- Sphere Static Mesh làm root, tên PropBody; Scale=(0.6,0.6,0.6) nếu mesh Sphere cơ sở có đường kính 100 cm.
- Xác nhận simple collision của asset trước; GP_SimProp, Mobility=Movable, Simulate Physics=true, Enable Gravity=true.
- Generate Overlap Events=false, Simulation Generates Hit Events=false.
- Không gọi AddImpulse, SetPhysicsLinearVelocity hoặc Tick đổi transform trong ca nền.
- Đặt xa đường đi của V để hai phép thử không làm nhiễu nhau.

### 5.4. Tọa độ map

Đơn vị cm, rotation của các Actor dưới đây là (0,0,0), scale 1 trừ mesh có ghi riêng. Cube cơ sở full size 100 cm:

| Đối tượng | Location | Kích thước hoặc cấu hình |
| --- | --- | --- |
| Sàn Cube | (600,0,-20) | Scale (20,12,0.4), mặt trên Z=0, GP_WalkSolid |
| Vách trái Cube | (600,-580,150) | Scale (20,0.4,3), GP_WalkSolid |
| Vách phải Cube | (600,580,150) | Scale (20,0.4,3), GP_WalkSolid |
| PlayerStart | (0,0,100) | Một instance, không lồng tường/tủ |
| BP_ProfileLabelZone | (600,0,100) | Box Extent giữ (130,120,100) |
| BP_ProfileCase | (1000,0,50) | Hộp cao 100 cm, không nằm trong ZoneBox |
| BP_ProfileSimProp | (600,300,200) | Làn vật lý riêng, không ở trên khách |
| Ánh sáng | Theo nhu cầu nhìn cảnh | Không dùng làm điều kiện collision |

Sàn trải X từ -400 đến 1600 và Y từ -600 đến 600 theo kích thước mesh nêu trên. Tủ trải X khoảng 950–1050. Vùng nhãn trải X=470–730 trước khi xét kích thước capsule; ranh giới callback thực còn phụ thuộc geometry và quá trình cập nhật overlap.

Thêm đèn đủ nhìn, lưu level. Trong World Settings chọn BP_ProfileMode. Không đặt thêm BP_ProfileVisitor: GameMode tạo đúng một khách từ PlayerStart.

## 6. BFL_GalleryProfileChecks: kiểm tra dữ liệu thật, không tự sửa

Trong mọi graph dưới đây, dùng exec Branch/Return riêng để bảo vệ reference: Is Valid đạt rồi mới đọc field. Boolean AND thuần không được dùng như một cam kết short-circuit. Các khối mô tả if là trình tự nhánh, không là biểu thức dán vào một node.

### 6.1. Hai struct

F_GalleryResponseRule:

```text
Channel   : Collision Channel
Response  : Collision Response
```

F_GalleryProfileSpec:

```text
ProfileName     : Name
Enabled         : Collision Enabled
ObjectChannel   : Collision Channel
OverlapEvents   : Boolean
Simulates       : Boolean
Rules           : Array<F_GalleryResponseRule>
```

Tên kiểu hiển thị trong picker có thể có chữ Type tùy phiên Editor. Chọn enum được các node Get Collision Enabled, Get Collision Object Type và Get Collision Response to Channel sử dụng, không tạo ba enum mới trùng tên.

Tạo BuildExpectedSpec(Kind) trả F_GalleryProfileSpec. Switch on E_GalleryBodyKind với sáu nhánh. Mỗi nhánh Make Struct đúng dòng của bảng mục 4; Rules là Make Array gồm tám cặp: WorldStatic, WorldDynamic, Pawn, PhysicsBody, GalleryCase, GalleryZone, Visibility và Camera.

Thứ tự mảng cố định như trên để diagnostic có thứ tự. Channel/Response trong từng cặp được chọn bằng dropdown, không chuyển chuỗi tên thành số nguyên.

Ví dụ Kind=LabelZone:

```text
ProfileName=GP_LabelZone
Enabled=Query Only
ObjectChannel=GalleryZone
OverlapEvents=true
Simulates=false
Rules=[
  (WorldStatic,Ignore), (WorldDynamic,Ignore),
  (Pawn,Overlap), (PhysicsBody,Ignore),
  (GalleryCase,Ignore), (GalleryZone,Ignore),
  (Visibility,Ignore), (Camera,Ignore)
]
```

### 6.2. CheckProfile

Hàm Blueprint có execution pins, không đánh dấu Pure vì cần đường return sớm dễ theo dõi:

```text
Inputs:
  Target : PrimitiveComponent reference
  Kind   : E_GalleryBodyKind
Outputs:
  Pass   : Boolean
  Error  : Name
  Detail : String
```

Đặt đầu ra mặc định Pass=false, Error=CHECK_NOT_COMPLETED, Detail rỗng. Graph:

1. Is Valid(Target) sai → Error=COMPONENT_UNAVAILABLE, Return.
2. BuildExpectedSpec(Kind) → local Spec.
3. Get Collision Profile Name(Target) khác Spec.ProfileName → PROFILE_NAME_MISMATCH; Detail ghi actual/expected.
4. Get Collision Enabled(Target) khác Spec.Enabled → ENABLED_MISMATCH.
5. Get Collision Object Type(Target) khác Spec.ObjectChannel → OBJECT_TYPE_MISMATCH.
6. Get Generate Overlap Events(Target) khác Spec.OverlapEvents → OVERLAP_FLAG_MISMATCH.
7. Is Simulating Physics(Target), Bone Name=None, khác Spec.Simulates → SIMULATION_MISMATCH.
8. For Each Loop With Break trên Spec.Rules. Đọc Get Collision Response to Channel(Target, Rule.Channel). Khác Rule.Response → lưu local bRulesPass=false, Error=RESPONSE_MISMATCH, Detail gồm channel/actual/expected; Break.
9. Completed của loop: nếu bRulesPass=false, Return với lỗi đã lưu. Nếu true, Pass=true, Error=None, Detail rỗng, Return.

Đặt bRulesPass=true **trước mỗi loop**, không để giá trị của lần gọi trước. Nhánh Break không được vô tình nối sang một Return Pass=true riêng. Cả hoàn tất loop lẫn break đi qua cùng phép xét bRulesPass.

Readback dùng getter hiện hành, không chỉ đọc defaults của class. Không có setter trong BFL. Hàm chỉ kiểm tra tám channel cần cho hợp đồng này; nó không chứng nhận mọi custom channel của một project khác.

### 6.3. Giới hạn của CheckProfile

Không dùng CheckProfile để kết luận một mesh đã có simple collision đúng kích thước. Những getter này đọc chính sách, không đo hull. Cổng geometry ở mục 5 vẫn phải giữ riêng.

## 7. Driver Character/Controller có setup hữu hạn

### 7.1. GameMode và input

BP_ProfileMode chọn:

- Default Pawn Class=BP_ProfileVisitor.
- PlayerController Class=BP_ProfileController.
- Không override SpawnDefaultPawnFor hoặc tự spawn thêm khách.

Lưu GameMode và map override. Hướng dẫn Epic phân biệt defaults của GameMode với lựa chọn override trên từng map; chỉ sửa một Blueprint chưa bảo đảm map đang dùng nó. [Setting Up a Game Mode — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine?application_version=5.6)

Driver dùng raw keyboard trong project thử để tập trung vào collision:

- W/S: ý định World +X/-X.
- D/A: ý định World +Y/-Y.
- E Pressed: xin đọc nhãn.
- P Pressed: in snapshot, không sửa state.
- C Pressed: đóng vùng nhãn một chiều.
- Không có nút teleport, mở lại vùng, reset counters hoặc thay preset runtime.

Chỉ Controller nhận các phím. Các Actor vùng/tủ không bật Auto Receive Input. Không thêm Level Blueprint nghe E để cùng gọi TryReadCaption lần thứ hai.

### 7.2. Preflight hiện hành

Trong Controller BeginPlay:

```text
bEnding=false
bSetupComplete=false
bSetupFault=false
SetupAttempts=0
SetupStartTime=Get Game Time in Seconds
LastCaption=empty
LastRequestResult=NOT_READY
Set Input Mode Game Only(Self)
Show Mouse Cursor=false
```

Trong Play Settings chọn Standalone, một người, không listen/dedicated server. Đây là điều kiện cấu hình phải ghi trong phiếu thử; fixture không cài một node tự xác minh NetMode. Has Authority hoặc Is Local Controller không thay điều kiện ấy và không chứng minh đã khóa multiplayer. Không nghiệm thu mạng bằng recipe một người này.

Để tránh phụ thuộc thứ tự BeginPlay, Controller Tick có một nhánh setup. Khi chưa complete/fault:

1. Nếu Ending, return.
2. Tăng SetupAttempts một lần trong nhánh này.
3. Get Controlled Pawn → Cast BP_ProfileVisitor; chưa có Pawn hoặc InitFinished=false thì chỉ chờ.
4. Get All Actors of Class BP_ProfileLabelZone trong World của Controller. Đúng một phần tử mới là cấu hình hợp lệ; 0 hoặc hơn 1 là ZONE_COUNT_MISMATCH sau khi các Actor đã có cơ hội khởi tạo.
5. Zone.InitFinished=false → chờ, không gọi RegisterVisitor vội.
6. Nếu Visitor.ConfigValid hoặc Zone.ConfigValid false sau InitFinished → latch fault với InitError, không tự sửa preset.
7. CheckProfile capsule/ZoneBox lại tại thời điểm đăng ký. Nếu lệch → latch fault.
8. Gọi Zone.RegisterVisitor(Visitor). Thành công → lưu Visitor/Zone vào Controller, bSetupComplete=true, in SETUP_READY.
9. Nhánh còn đang chờ chỉ được thử khi chưa quá 2 giây game và chưa quá 120 attempts. Vượt một trong hai → bSetupFault=true, LastRequestResult=SETUP_NOT_READY, in điều còn thiếu.

Cần triển khai bước đếm zone sau khi đã lấy Pawn đúng class và InitFinished, để một lần query quá sớm không bị nhận nhầm là cấu hình cuối. Nếu lần đầu thấy 0 vùng nhưng đang còn cửa sổ setup, có thể giữ trạng thái chờ; đến hạn thì ghi ZONE_COUNT_MISMATCH cùng count cuối. Nếu thấy hơn 1, latch cấu hình sai ngay. Hai nhánh phải được ghi trong graph, không chọn phần tử đầu của mảng.

### 7.3. PollMovementIntent

Trong cùng Controller Tick, nhánh vận động chỉ chạy khi bSetupComplete và không Ending/Fault:

1. Get Controlled Pawn phải chính là Visitor đã lưu; Is Valid và Visitor.ConfigValid/InitFinished còn đạt, Ending=false.
2. Nếu không, latch CONTROL_CONTEXT_LOST, ngừng gửi input. Không tự chiếm lại Pawn.
3. X = Select Float(W down,1,0) − Select Float(S down,1,0).
4. Y = Select Float(D down,1,0) − Select Float(A down,1,0).
5. Make Vector(X,Y,0) → Clamp Vector Size với Min=0, Max=1.
6. Visitor.Add Movement Input(World Direction=(1,0,0), Scale Value=V.X, Force=false).
7. Visitor.Add Movement Input(World Direction=(0,1,0), Scale Value=V.Y, Force=false).

Không nhân Delta Seconds vào Scale Value ở đây. Đây là input không thứ nguyên cho CharacterMovement, không phải một delta vị trí. Thả phím làm ý định về 0; chuyển động thực có thể còn hãm theo component. Một vật không dừng ngay trong cùng frame không đủ để kết luận response Ignore.

### 7.4. Nhấn E và P

E Pressed:

- Đặt LastCaption rỗng trước mọi guard.
- Chưa setup/đang fault/ending → LastRequestResult=DRIVER_NOT_READY, in và return.
- Visitor chưa hợp lệ hoặc Get Controlled Pawn khác Visitor → CONTROLLER_PAWN_CHANGED, return.
- Zone chưa hợp lệ → ZONE_UNAVAILABLE, return.
- Gọi TryReadCaption(Requester=Visitor), nhận Success/Caption/Result.
- Chỉ nếu Success=true mới gán LastCaption=Caption để hiển thị.
- In Success, Result, LastCaption, AcceptedReads của snapshot hiện tại.

P Pressed chỉ gọi DescribeSnapshot trên Zone nếu còn hợp lệ và in cả Visitor location, Capsule profile cùng Enabled/response cần thiết. Nó không gọi RegisterVisitor, không tăng AcceptedReads và không thực hiện truy vấn làm thay luật.

C Pressed gọi CloseZone(Requester=Visitor) theo guard của mục 8.5. Đóng vùng không xóa collision của nó; cấu hình vẫn có thể overlap vật lý nhưng không còn quyền đọc.

## 8. ZoneBox: quan sát có lọc, hành động có kiểm tra lại

### 8.1. Khởi tạo và RegisterVisitor

Trên BP_ProfileLabelZone tạo các biến ở mục 3.3. Thêm CaptionText kiểu Text với giá trị “Bình gốm: đọc nhãn tại vùng phía trước tủ”. Không dùng output Text như mã kiểm tra equality; các ca dựa vào bool/Name/counters.

Zone BeginPlay:

1. Đặt InitFinished=false, ConfigValid=false, bOpen=false, RegisteredVisitor=None.
2. CheckProfile(ZoneBox, LabelZone), CheckProfile(ZoneMarker, Decor) nếu marker có primitive.
3. Sai → lưu InitError, sau đó InitFinished=true; không nhận đăng ký.
4. Đúng → ConfigValid=true, InitError=None, InitFinished=true.
5. Không đặt bOpen=true ở đây: chưa có visitor được đăng ký.

RegisterVisitor(NewVisitor) trả Success/Result:

```text
Default: Success=false, Result=REGISTER_NOT_COMPLETED
if !InitFinished or !ConfigValid: ZONE_NOT_INITIALIZED
if RegisteredVisitor is valid: ALREADY_REGISTERED
if NewVisitor invalid or !NewVisitor.InitFinished: VISITOR_NOT_READY
if !NewVisitor.ConfigValid or NewVisitor.Ending: VISITOR_INVALID
if CheckProfile(ZoneBox,LabelZone) fails: ZONE_PROFILE_DRIFT
if CheckProfile(NewVisitor.Capsule,Visitor) fails: VISITOR_PROFILE_DRIFT
if ZoneBox.IsOverlappingComponent(NewVisitor.Capsule): SETUP_STARTS_INSIDE
otherwise:
  RegisteredVisitor=NewVisitor
  bObservedInside=false
  bOpen=true
  Success=true, Result=REGISTERED
```

Controller lấy V từ Controlled Pawn và Z từ actor discovery của chính World, không nhận arbitrary reference từ một file ngoài hoặc instance của phiên trước. Map không streaming, không travel trong fixture. Nếu mở rộng các nguồn reference, phải bổ sung kiểm tra World/owner và chính sách thay thế; đừng suy từ hai object cùng GameInstance rằng chúng luôn cùng World.

Yêu cầu bắt đầu ngoài vùng giúp baseline không phụ thuộc callback có thể đã xảy ra trước đăng ký. Một sản phẩm cần cho phép spawn sẵn trong vùng phải có bước đồng bộ membership hiện hành riêng; không chỉ bỏ SETUP_STARTS_INSIDE rồi mong BeginOverlap phát lại.

### 8.2. Lọc sự kiện đúng component

Từ Components chọn ZoneBox, thêm On Component Begin Overlap và On Component End Overlap. Không thêm một listener thứ hai vào ActorBeginOverlap.

Begin graph:

1. Nếu !InitFinished, return; nếu không tăng RawBegins.
2. Nếu !bOpen hoặc RegisteredVisitor không hợp lệ, return.
3. OtherActor phải bằng RegisteredVisitor.
4. OtherComp phải bằng chính RegisteredVisitor.Get Capsule Component.
5. OverlappedComponent phải bằng ZoneBox.
6. Qua cả filter → RelevantBegins tăng một, bObservedInside=true; in BEGIN_RELEVANT cùng actor/component names.

End graph tương tự nhưng tăng RawEnds, RelevantEnds và đặt bObservedInside=false. Không tăng AcceptedReads và không tự xóa lịch sử đọc ở hai graph.

bObservedInside là cache quan sát. Nó có thể không còn phù hợp khi đổi cấu hình, teardown, di chuyển kiểu khác hoặc thêm body. Cổng đọc ở mục sau không dựa riêng vào cache ấy.

### 8.3. TryReadCaption: thứ tự validation là một phần API

Tạo function có exec pins:

```text
Inputs:
  Requester : BP_ProfileVisitor reference
Outputs:
  Success   : Boolean
  Caption   : Text
  Result    : Name
```

Đầu hàm luôn Success=false, Caption=empty, Result=READ_NOT_COMPLETED. Mỗi guard dùng exec Branch riêng và Return sớm; sau Is Valid đạt mới đọc field của reference. Không ghép Is Valid với getter trên object chưa hợp lệ trong một Boolean AND rồi trông đợi short-circuit. Thứ tự:

1. !InitFinished hoặc !ConfigValid → ZONE_NOT_READY.
2. !bOpen → ZONE_CLOSED.
3. !IsValid(RegisteredVisitor) → REGISTERED_VISITOR_UNAVAILABLE.
4. !IsValid(Requester) → REQUESTER_UNAVAILABLE.
5. Requester != RegisteredVisitor → WRONG_VISITOR.
6. Requester.Ending hoặc !Requester.ConfigValid → VISITOR_UNAVAILABLE.
7. CheckProfile(ZoneBox,LabelZone) false → ZONE_PROFILE_DRIFT.
8. CheckProfile(Requester.Capsule,Visitor) false → VISITOR_PROFILE_DRIFT.
9. Is Overlapping Component, Target=ZoneBox, Other Comp=Requester.Capsule, false → OUTSIDE_ZONE.
10. Nếu AcceptedReads đã bằng giới hạn Integer có dấu của biến Blueprint → COUNTER_EXHAUSTED.
11. AcceptedReads += 1; Success=true; Caption=biến CaptionText của Zone; Result=READ_ACCEPTED.

Mọi Return của TryReadCaption gán LastResult=Result trước khi thoát; DescribeSnapshot chỉ đọc, không thay LastResult. Biến nội bộ CaptionText khác output Caption để không nhầm gán output vào chính nó. Việc tăng counter đặt ngay trước Return thành công, sau mọi cổng; không tăng trong branch đã bị từ chối.

Node Is Overlapping Component hỏi quan hệ overlap của hai component hiện hành, không tự là phép tính khoảng cách hoặc chứng nhận quyền nghiệp vụ. [PrimitiveComponent — API phản chiếu UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PrimitiveComponent?application_version=5.6) Nguồn này dùng để đối chiếu tên/ý nghĩa API; không có Python chạy trong fixture.

### 8.4. DescribeSnapshot không cấp quyền

Hàm trả struct hoặc String chứa:

```text
Zone instance name
InitFinished, ConfigValid, bOpen
Registered visitor instance name, hoặc None
bObservedInside
ActualCapsuleOverlap : Boolean
RawBegins, RawEnds, RelevantBegins, RelevantEnds
AcceptedReads
ZoneProfileName, ZoneEnabled, ZoneObjectType
VisitorProfileName, VisitorEnabled, VisitorObjectType
LastResult
```

Nếu RegisteredVisitor không hợp lệ, ActualCapsuleOverlap=false và điền None, không dereference để lấy tên. Cờ false khi không có visitor là mặc định của báo cáo, không phải một quan sát geometric đã hoàn tất.

### 8.5. CloseZone và EndPlay

CloseZone(Requester) chỉ nhận đúng RegisteredVisitor còn hợp lệ. Kiểm tra identity trước; sai người trả WRONG_VISITOR và không đóng.

Nếu đã đóng, trả true/ALREADY_CLOSED, counters giữ nguyên. Nếu đang mở, đặt bOpen=false rồi bObservedInside=false, LastResult=ZONE_CLOSED và trả true. Không đổi collision preset, không xóa AcceptedReads và không phát một EndOverlap giả.

Ngay sau Close, đứng trong vùng rồi E phải bị ZONE_CLOSED ở cổng 2, dù ActualCapsuleOverlap có thể vẫn true. Đây là bằng chứng phân biệt trạng thái nghiệp vụ với quan hệ hình học.

Zone EndPlay đặt bOpen=false, InitFinished=false, ConfigValid=false, bObservedInside=false và RegisteredVisitor=None. Không đợi EndOverlap để dọn quyền. Controller EndPlay đặt bEnding=true, bSetupComplete=false, Visitor/Zone=None; không gọi tiếp API trên Actor đã kết thúc để tìm một dòng log cuối đẹp.

Fixture không tự mở lại sau Close và không tự đăng ký Pawn mới sau possession/travel. Muốn ca mới dùng phiên mới. Đây là giới hạn cố ý để các counters và cổng setup có một nguồn gốc rõ.

## 9. Tích hợp và nghiệm thu theo lớp

### 9.1. Cổng trước khi chạy

1. Compile từng Blueprint; sửa lỗi kiểu enum, reference và pin trước khi thử hành vi. Compile thành công không chứng minh preset đúng.
2. Lưu Project Settings, assets và L_GalleryProfiles. Mở lại bảng Collision để rà tên hai channel và sáu profile.
3. Rà instance trong map: không có override làm lệch defaults. Ghi tên instance của Z, Case và Prop.
4. Kiểm tra simple collision của hai mesh cơ sở, Box Extent, capsule dimensions, scale và điểm xuất phát.
5. Rà GameMode override, chỉ một PlayerStart và một Zone; không đặt thêm Character.
6. Ghi engine build, chế độ Standalone một người, map, thời điểm và thay đổi riêng của ca.
7. Chạy phiên mới; phải thấy SETUP_READY trước ca vận động hoặc E. Nếu setup fault, lưu lỗi và dừng; không tính các bước sau là đã thử.

### 9.2. Ma trận ca độc lập

Tất cả các hàng dưới đây hiện là **NOT RUN**. “Kỳ vọng” là oracle thiết kế, không phải log đã thu. Ca âm sửa một cấu hình trong project thử, chạy phiên mới, ghi đúng thay đổi rồi phục hồi defaults trước ca nền tiếp theo.

| ID | Dữ kiện và thao tác | Kỳ vọng cần đối chiếu | Bằng chứng tối thiểu |
| --- | --- | --- | --- |
| T01 | Cấu hình nền, mở map Standalone | Một V, một Z, SETUP_READY; counters ban đầu 0 | Phiếu setup, instance names, snapshot |
| T02 | Đứng ngoài vùng, E một lần sau setup | OUTSIDE_ZONE, Caption rỗng, AcceptedReads=0 | Log lời gọi và actual overlap=false |
| T03 | Đi W theo Y=0 vào vùng, dừng hẳn rồi E một lần | Đi xuyên vùng; actual overlap=true; READ_ACCEPTED, AcceptedReads tăng đúng 1 | Log Begin đã lọc và kết quả E |
| T04 | Trong vùng, nhấn P hai lần, không E | AcceptedReads không tăng; snapshot không cấp quyền mới | Hai snapshot cùng counter |
| T05 | Đi ra phía X lớn hơn vùng, dừng rồi E | End hợp lệ; OUTSIDE_ZONE, Caption rỗng, counter đọc giữ nguyên | End log, overlap=false, log E |
| T06 | Tiếp tục W tới mặt tủ ở Y=0 | Capsule bị CaseBody cản; không xuyên qua box bằng driver nền | Vị trí/velocity theo thời gian, geometry và cả hai response |
| T07 | Quan sát quả cầu làn Y=300 từ phiên mới | Quả cầu rơi và được sàn đỡ; không có yêu cầu đọc nhãn tự phát | Cấu hình physics, quan sát chuyển động, AcceptedReads |
| T08 | Trong vùng sau một E thành công, C rồi E | Close thành công; ZONE_CLOSED, Caption rỗng, counter không tăng dù overlap có thể true | Snapshot trước/sau C và log E |
| T09 | Trước phiên mới tắt overlap flag trên capsule | Preflight không đạt; không cho người dùng chạy baseline | CheckProfile diagnostic, không SETUP_READY |
| T10 | Đổi ZoneBox thành Physics Only trước phiên mới | Preflight từ chối cấu hình; ENABLED_MISMATCH nếu cổng tên profile đã đạt, không đánh đồng body với query phù hợp | Getter Collision Enabled và diagnostic đầu tiên |
| T11 | Thêm Zone thứ hai trong map thử | ZONE_COUNT_MISMATCH; không lấy phần tử đầu cho chạy tiếp | Số instance và lỗi setup |
| T12 | Đổi response của capsule với GalleryCase thành Ignore | Preflight chặn cấu hình lệch; không lấy ca đó chứng minh preset nền đi xuyên tủ | Actual response và diagnostic đầu tiên |

T10/T12 có thể báo PROFILE_NAME_MISMATCH trước ENABLED_MISMATCH/RESPONSE_MISMATCH tương ứng nếu Editor chuyển preset thành Custom. Đây là kết quả đúng của thứ tự kiểm tra; ghi cả tên lẫn giá trị thực để biết lỗi bị bắt ở đâu, không yêu cầu một mã phía sau khi cổng trước đã thất bại.

### 9.3. Ca API không cần thêm Pawn vào map nền

Các lỗi identity/reference cần test harness riêng gọi hàm, không giả làm input người dùng đã đi qua Controller:

| Ca | Lời gọi và tiền điều kiện | Kết quả theo thứ tự guard |
| --- | --- | --- |
| A01 | Zone đã đăng ký, mở; Requester=None | REQUESTER_UNAVAILABLE, Caption rỗng, không tăng |
| A02 | Zone đã đăng ký V, mở; Requester là một visitor hợp lệ khác ở fixture thử riêng | WRONG_VISITOR, không dùng overlap của V để nhận người khác |
| A03 | Zone đóng; Requester=None | ZONE_CLOSED vì kiểm tra đóng trước reference requester |
| A04 | RegisterVisitor lần hai khi RegisteredVisitor còn hợp lệ | ALREADY_REGISTERED; không đổi người đang được giữ |
| A05 | CloseZone đúng visitor hai lần | Lần hai ALREADY_CLOSED, không tăng/đặt lại counter |
| A06 | EndPlay rồi còn code định gọi trên reference cũ | Caller phải ngừng ở Is Valid/lifecycle guard; không dùng object đã kết thúc để chứng minh một output nghiệp vụ |

Harness chỉ là kế hoạch kiểm thử ở đây, chưa được dựng hay chạy. A02 cần một instance riêng do người thử tạo và quản lý; không thêm nó vào map một V rồi vẫn gọi đó là ca T01 không đổi. Với A06, không cố truy cập object không hợp lệ để ép một dòng log cụ thể.

### 9.4. Phiếu ghi một ca

Mỗi ca có bản ghi riêng, không cộng các phiên thành một chuỗi counters:

```text
Case ID:
Engine/build:
Map / Standalone / player count:
Visitor instance / Zone instance:
Thay đổi so với defaults:
Preflight:
Hành động và vị trí quan sát:
ProfileName / Enabled / ObjectType / overlap flags:
Actual overlap trước và sau:
Raw / Relevant Begin-End:
AcceptedReads trước -> sau:
Success / Result / Caption mới:
Kết quả: NOT RUN | PASS | FAIL | BLOCKED
Bằng chứng / điều còn thiếu:
```

### 9.5. Một vòng sử dụng đầu-cuối và gói bàn giao

**Đầu vào cố định:** dùng đúng L_GalleryProfiles, tọa độ ở mục 5, một V do GameMode spawn, một Z đã đặt trong map và bảng sáu preset ở mục 4. Quả cầu ở làn riêng; không dùng nó làm requester. Không sửa settings giữa các bước của vòng này.

**Sản phẩm bàn giao** là bộ cấu hình project, các Blueprint và map trong danh mục mục 5, cùng graph kiểm tra, đăng ký, input, overlap, TryReadCaption và CloseZone ở mục 6–8. Kèm danh sách instance/component, bảng getter thực tế và phiếu bằng chứng mục 9.4 cho từng ca. Các recipe là chỉ dẫn dựng sản phẩm; chưa có tệp asset thực thi hoặc phiên chạy được đính kèm, nên trạng thái nghiệm thu vẫn **NOT RUN**.

Chuỗi sau là một ca tổng hợp riêng, với oracle dự kiến, không thay thế các ca độc lập T01–T12:

| Bước | Given / When | Then cần chứng minh |
| --- | --- | --- |
| 1 | Mở phiên mới từ defaults, chờ setup hữu hạn | SETUP_READY chỉ xuất hiện khi đúng V/Z được đăng ký; AcceptedReads=0 |
| 2 | V còn ngoài vùng, gửi một E | False, OUTSIDE_ZONE, Caption rỗng, AcceptedReads vẫn 0 |
| 3 | Đi W vào vùng theo Y=0, dừng; ghi actual overlap rồi gửi một E | V đi xuyên ZoneBox; overlap=true; True, READ_ACCEPTED, Caption mới; AcceptedReads=1 |
| 4 | V đứng yên trong vùng, gửi hai P, không E xen giữa | Hai snapshot giữ AcceptedReads=1; P không thay thế một lượt validation để đọc |
| 5 | V vẫn trong vùng, gửi C rồi E | Close thành công; E trả False/ZONE_CLOSED, Caption rỗng; AcceptedReads=1 dù hình học vẫn có thể overlap |
| 6 | Kết thúc phiên và lưu phiếu | Ghi đúng thứ tự lời gọi và snapshot; không suy EndPlay là bằng chứng thu hồi mọi asset |

Không ghép T05 ra ngoài vùng hoặc T06 tới tủ vào sau bước đóng rồi đòi OUTSIDE_ZONE: cổng ZONE_CLOSED có ưu tiên trước kiểm tra overlap. Muốn kiểm tra thoát vùng và tủ, chạy các ca độc lập đã nêu từ phiên defaults. Việc tách phiên bảo vệ ý nghĩa từng diagnostic và bộ đếm.

### 9.6. Vì sao thiết kế như vậy, và dừng ở đâu khi có lỗi?

| Quyết định | Lý do và đánh đổi | Dấu hiệu cần đối chiếu |
| --- | --- | --- |
| Tách CaseBody khỏi CaseVisual | Một box dễ đọc chịu trách nhiệm cản; mesh chỉ trình bày. Đổi hình vẽ vẫn phải review box vì hai hình có thể lệch | Mục 5.3 và T06: extent, scale, collision phụ |
| Giữ capsule dùng query, quả cầu có simulation riêng | Di chuyển Character và mô phỏng rigid body không cùng hợp đồng. Không bật physics cho capsule chỉ để bắt chước quả cầu | Getter từng component; T03/T06 khác T07 |
| Kiểm tra tên profile lẫn giá trị thực | Tên giúp giao tiếp, getters phát hiện drift/override. Đổi lại phải bảo trì bảng kỳ vọng khi có thay đổi cấu hình đã được duyệt | CheckProfile dừng ở lỗi đầu tiên; T09/T10/T12 |
| Overlap chỉ ghi quan sát, E mới xin đọc | Callback không bảo đảm quyền còn hiệu lực ở thời điểm hành động. Đổi lại mỗi E phải đi qua validation có thứ tự | Relevant event không tự tăng AcceptedReads; T03/T04/T08 |
| Setup giới hạn một V và một Z, không đợi vô hạn | Fixture nhỏ có kết quả dễ quy nguyên nhân; đây không phải cơ chế tự tìm lại người dùng hay vùng sau thay đổi level | Timeout/ZONE_COUNT_MISMATCH dừng baseline, không chọn phần tử đầu |
| C thu quyền nghiệp vụ, không sửa collision | Quyền đọc và hình học có thể thay đổi độc lập; ca đóng vùng phải kiểm chứng được ngay khi V còn đứng trong vùng | T08: ZONE_CLOSED và counter ổn định dù actual overlap có thể true |

**Nhánh ngoại lệ cấu hình:** nếu setup hết ngân sách chờ, sai số Zone hoặc CheckProfile thất bại, lưu lỗi đầu tiên và getter liên quan, dừng ca tổng hợp trước bước 2. Sửa defaults/instance trong project thử, lưu rồi chạy phiên mới; không gọi tay callback, không đổi profile giữa lượt để “cứu” phiếu. Ca chưa tới E không được ghi là đã kiểm thử quyền đọc.

**Nhánh ngoại lệ hành động:** khi setup đã đạt nhưng requester không hợp lệ, Zone đã đóng hoặc profile bị lệch, TryReadCaption trả false với Caption rỗng và không tăng AcceptedReads theo thứ tự mục 8. Caller chỉ hiển thị caption của lần trả true mới nhất; không dùng snapshot P hay cache bObservedInside để bỏ qua lần kiểm tra này. Mất reference hoặc EndPlay thì caller ngừng gọi; fixture không tự mở lại hay tự đăng ký một V mới.

**Cổng chứng cứ:** compile, cấu hình lưu lại, hình học/chuyển động, sự kiện đã lọc và lệnh nghiệp vụ là năm lớp phải ghi riêng. Một lớp đạt không làm các lớp còn lại thành PASS. Chỉ ghi PASS cho ca đã có đủ quan sát theo oracle; thiếu khả năng chạy thì giữ NOT RUN hoặc BLOCKED và nêu lý do, không điền số callback giả định thành log thực.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Query Only nhưng khách vẫn đứng trên sàn nên bật physics cho capsule | Nhầm query phục vụ CharacterMovement với rigid-body simulation; đổi simulation làm khác hợp đồng nhân vật | Giữ GP_Visitor và Simulate Physics=false; kiểm tra chuyển động T03/T06 riêng với quả cầu T07 |
| Quả cầu có GP_SimProp nhưng không rơi | Tên profile không tự bật gravity/simulation; Mobility hoặc geometry cũng có thể chưa đúng | Rà Simulate Physics, Enable Gravity, Movable và simple collision trên Prop.Mesh; chạy lại T07 từ phiên mới |
| Tủ cản ở vị trí không khớp hình | Box extent/scale lệch visual hoặc mesh còn collision phụ; sửa material không thay geometry | Rà CaseBody và transform ở mục 5; giữ CaseVisual GP_Decor, chỉ nghiệm thu T06 sau khi đối chiếu cả hai |
| Vùng đọc nhãn lại cản chân | Sai primitive, Object Type hoặc response hai phía; marker trong suốt không có nghĩa collision đã tắt | Đọc đúng ZoneBox và capsule, khôi phục GP_LabelZone/GP_Visitor cùng response Overlap; marker GP_Decor |
| Không thấy BeginOverlap nên gọi thủ công event | Thiếu query participation, một overlap flag tắt, sai listener hoặc đã bắt đầu trong vùng; event giả che mất lỗi thật | Kiểm getter hai component, listener ZoneBox và vị trí xuất phát; phục hồi cấu hình, chạy phiên mới rồi đi vào vùng |
| Có Begin nhưng E vẫn bị từ chối | Lẫn tín hiệu quan sát với điều kiện hành động; đóng vùng, sai instance hay profile drift đều có thể chặn E | Đọc Result của đúng lần gọi, dò guard đầu tiên tại mục 8; sửa nguyên nhân tương ứng, không tăng counter trong callback |
| Caption cũ còn sau lỗi | Output không được xóa trước guard hoặc UI bỏ qua Success; người thử tưởng lần mới đã đọc thành công | Đặt Caption rỗng trước mọi nhánh trả về, chỉ hiện caption khi Success=true; phân biệt Print String cũ với kết quả mới |
| Copy Actor từ map khác rồi coi cấu hình tương đương | Override instance hoặc preset/channel của project hiện tại khác; cùng tên chưa chứng minh cùng response | Rà defaults, override và getters trên instance thực; đối chiếu cả bảng mục 4 trước khi ghi SETUP_READY |
| Đổi profile runtime giữa lượt rồi diễn giải counters theo baseline | Thay điều kiện giữa ca làm mất khả năng quy nguyên nhân; fixture không hỗ trợ policy chuyển profile | Tách ca riêng, ghi thay đổi, tái khởi tạo; nếu cần runtime switching thì thiết kế lại chính sách đồng bộ ngoài baseline |
| Chỉ dùng bObservedInside để cấp quyền | Cache có thể không còn phản ánh identity/lifecycle/config hoặc overlap hiện hành; quyền đọc bị cấp từ dữ liệu cũ | Giữ cache để quan sát, cho mọi TryReadCaption qua đầy đủ guard và truy vấn component overlap tại thời điểm gọi |
| Camera đã tới tủ nên kết luận capsule xuyên tủ | Góc nhìn và capsule khác vị trí; nhầm probe Camera với body chuyển động | Ghi vị trí capsule, geometry và response của cặp capsule/CaseBody trong T06; quan sát camera riêng |
| Dùng nguyên fixture một người làm lời giải multiplayer | Thiếu hợp đồng authority, ownership và đồng bộ; ca Standalone không chứng minh hành vi mạng | Giữ phạm vi một người; lập thiết kế và ma trận kiểm thử mạng riêng trước khi thay hợp đồng này |

Bảng profile có tên riêng giúp giao tiếp: “ZoneBox phải dùng GP_LabelZone” rõ hơn “chọn mấy ô như hình cũ”. Đổi lại, thêm channel/preset là thay đổi cấu hình toàn project; cần chủ sở hữu, review và ca regression khi tích hợp. Không phát minh channel mới cho từng Actor instance nếu các instance có cùng trách nhiệm.

## 11. Bài thực hành

Không mở phần đáp án trước khi viết lập luận và phiếu ca dự định. Bài nào chưa có Editor thì nộp thiết kế/NOT RUN, không biến suy luận thành log chạy.

1. **Lập bảng từ nhu cầu:** Có một bảng giới thiệu chỉ nhìn, một tủ cần cản khách và một vùng đứng đọc không cản. Chọn profile của từng primitive trong bộ sáu, giải thích vì sao visual của tủ không cùng vai trò với CaseBody. Nêu một kiểm tra geometry ngoài CheckProfile.
2. **Chẩn đoán overlap:** Capsule giữ GP_Visitor nhưng ai đó tắt Generate Overlap Events. Vùng vẫn có hai response Overlap. Dự đoán cổng setup, việc nhận E và bằng chứng còn thiếu. Không sửa lỗi bằng gọi thủ công BeginOverlap.
3. **Tính biên hình học:** ZoneBox của bài có tâm X=600, extent X=130; capsule bán kính 34. Nếu cùng trục Y và giao theo Z, vì sao tâm khách ở X=450 có thể đã gần hoặc bắt đầu overlap? Nêu khoảng hình học lý tưởng, rồi giải thích vì sao không cam kết chính xác tọa độ callback thực.
4. **Đọc đúng thứ tự API:** Trong một ca mở vùng đã đăng ký V, gọi TryReadCaption(None). Trong ca khác đóng vùng rồi gọi None. Ghi Result, Caption và AcceptedReads cho từng ca; không cộng hai ca thành một phiên.
5. **Thiết kế ca regression:** Viết ba ca độc lập chứng minh: P không làm tăng số đọc; C thu quyền ngay trong vùng; tủ vẫn cản khi vùng không cản. Mỗi ca phải có tiền điều kiện, thao tác, oracle và bằng chứng, không chỉ mô tả “chạy thấy đúng”.
6. **Review thay đổi:** Một đề xuất xóa CaseBody để chỉ dùng mesh trang trí của tủ. Liệt kê dữ kiện cần thay trong fixture, rủi ro nếu mesh vẫn GP_Decor và vì sao một đổi preset đơn lẻ chưa bảo đảm geometry đúng.

## 12. Câu hỏi tự kiểm tra

1. Preset name đúng có đủ chứng minh cấu hình hiện hành không?
2. Collision Enabled có tự quyết định Simulate Physics không?
3. Vì sao Physics Only không phù hợp với ZoneBox của bài?
4. Hai component nào bắt buộc có Generate Overlap Events trong ca khách/vùng?
5. OtherActor đúng có đủ để nhận mọi OtherComp không?
6. Một BeginOverlap có được tăng AcceptedReads không?
7. Vì sao RegisterVisitor yêu cầu xuất phát ngoài vùng?
8. C đóng vùng có phải tắt collision hoặc phát EndOverlap giả không?
9. P trả snapshot thành công có nghĩa E chắc chắn thành công không?
10. Dừng phiên có tự chứng minh tất cả asset đã được GC không?

## 13. Đáp án gợi ý

<details>
<summary>Gợi ý và tiêu chí cho sáu bài tập</summary>

**1.** Bảng giới thiệu chỉ nhìn dùng GP_Decor; CaseBody dùng GP_DisplayCase; vùng dùng GP_LabelZone; CaseVisual vẫn GP_Decor. Kiểm tra box extent/scale hoặc simple collision mesh là một cổng geometry riêng. Chấp nhận cách diễn đạt khác nếu không tạo nguồn collision dư và có lý do rõ.

**2.** CheckProfile capsule phải từ chối ở overlap flag, trừ khi lỗi tên xuất hiện trước vì UI chuyển Custom. Setup không đạt thì Controller không gửi lệnh E nghiệp vụ; LastCaption phải rỗng. Không có Begin không đủ tự phân biệt query sai, listener sai và flag sai nếu chưa đọc cấu hình.

**3.** Theo hình học lý tưởng, biên trái box là 470; capsule tròn theo mặt phẳng ngang chạm biên khi tâm khoảng 436. Tâm X=450 đã nằm trong dải có thể giao vì 450+34=484 lớn hơn 470, với điều kiện Y/Z phù hợp. Tính này không chứng nhận thời điểm contact/overlap cập nhật của engine; không dùng equality tiếp xúc làm oracle callback.

**4.** Hai ca đều không tăng AcceptedReads và Caption rỗng. Vùng mở với registered hợp lệ, None bị REQUESTER_UNAVAILABLE. Vùng đóng bị ZONE_CLOSED trước khi kiểm requester. Nếu các tiền điều kiện khác thay đổi, phải lập ca khác, không đổi đáp án tùy tiện.

**5.** Ca P cần đã có một đọc hợp lệ, ghi counter trước và sau hai P, không E xen giữa. Ca C cần actual overlap=true, đọc một lần, đóng rồi E; đòi false/ZONE_CLOSED/counter giữ nguyên. Ca tủ đi từ vùng tới tủ theo Y=0 bằng CharacterMovement; ghi cả profile hai phía, geometry và chuỗi vị trí. Cả ba vẫn NOT RUN cho đến khi có bằng chứng.

**6.** Phải xác định mesh nào làm body, simple collision, kích thước và transform, rồi gán profile rắn và cập nhật CheckProfile/ca thử cho component mới. Giữ GP_Decor khiến nó không tham gia collision. Chuyển profile không tự tạo hull, cũng không chứng minh hull khớp visual. Đó là thay thiết kế fixture, không là một override vô hại.

</details>

<details>
<summary>Đáp án cho mười câu tự kiểm tra</summary>

1. Không; cần đọc Enabled, Object Type, flags và responses thực tế vì tên đúng không loại trừ override hoặc cấu hình lệch.
2. Không; Collision Enabled chọn khả năng tham gia query/mô phỏng, còn Simulate Physics là trạng thái riêng phải kiểm tra trên component.
3. Vùng cần query/overlap để xác định khách đang trong phạm vi; Physics Only không cung cấp đường query ấy nên không thay GP_LabelZone.
4. ZoneBox và đúng CapsuleComponent của visitor; cả hai cần bật cờ để tạo cặp overlap event của fixture, không chỉ vùng bật là đủ.
5. Không; phải khớp chính capsule đã quy định vì OtherActor đúng vẫn có thể mang component khác không được hợp đồng chấp nhận.
6. Không; event chỉ cập nhật quan sát, còn API mới tăng sau validation nên một callback không bị tính thành một yêu cầu đọc.
7. Để baseline không phụ thuộc callback có thể đã xảy ra trước đăng ký; bắt đầu ngoài vùng cho phép quan sát một lần đi vào sau SETUP_READY.
8. Không; bOpen=false thu quyền nghiệp vụ trong khi giữ hình học riêng, nhờ đó kiểm chứng được từ chối ngay khi khách còn overlap.
9. Không; snapshot không cấp quyền và trạng thái có thể đổi trước lệnh sau, nên E vẫn phải kiểm tra lại mọi guard.
10. Không; dừng nhận lệnh và thu hồi bộ nhớ/asset là các sự kiện khác nhau, không dùng một dòng EndPlay để chứng nhận GC.

</details>

## 14. Checklist nghiệm thu

- [ ] Exact tên hai Object Channel và sáu preset; không nhầm Object/Trace Channel.
- [ ] Bảng Enabled/ObjectType/response/overlap flag được đọc trên đúng component.
- [ ] Capsule không mô phỏng; Prop có simple collision, gravity và simulation riêng.
- [ ] Visual không tạo collision thứ hai; Zone không cản bước hoặc probe Camera.
- [ ] Map/GameMode/PlayerStart/Standalone và số instance đúng hợp đồng.
- [ ] Setup hữu hạn; lỗi không tự chữa và không chọn phần tử zone đầu tiên.
- [ ] Event lọc Actor cùng OtherComp; cache không là quyền đọc.
- [ ] TryRead đặt output rỗng, guard có thứ tự, chỉ tăng counter một nơi.
- [ ] Close/EndPlay chặn lệnh; reference mất hiệu lực không bị dereference.
- [ ] Mỗi ca có phiếu riêng; phân biệt NOT RUN, BLOCKED, FAIL và PASS.
- [ ] Không nhận suy luận hoặc một ảnh preset thay bằng chứng chạy đầu-cuối.

## 15. Tài liệu tham khảo

Các liên kết Epic trong từng mục là nguồn chính cho khái niệm/API; tọa độ, names, counters, chính sách quyền đọc và ma trận ca là thiết kế riêng của bài.

- [Collision Response Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): phân biệt chế độ, Object Type và response.
- [Collision Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6): xem tương tác hai phía và điều kiện tạo sự kiện.
- [Add a Custom Object Type, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/add-a-custom-object-type-to-your-project-in-unreal-engine?application_version=5.6): tạo channel và custom preset.
- [OnComponentBeginOverlap, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentBeginOverlap?application_version=5.5): đối chiếu điều kiện ở cấp primitive component.

Nếu tên field/node ở build đang dùng khác mô tả, ghi khác biệt và kiểm tra API đúng phiên. Không coi tài liệu một nhánh khác hoặc recipe chưa chạy là biên bản nghiệm thu build của bạn.
