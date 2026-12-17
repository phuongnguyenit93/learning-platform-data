# Phân biệt ActorComponent, SceneComponent và PrimitiveComponent

> **Trọng tâm bài học:** Chọn ActorComponent, SceneComponent hoặc lớp con PrimitiveComponent theo trách nhiệm và năng lực cần có, rồi xác nhận bằng đúng đối tượng và dữ liệu của bàn thử. **Nguyên tắc cốt lõi:** kiểu lớp, Owner, attachment parent, phần nhìn, query và luật trạng thái là các trục khác nhau; thay một trục phải đi kèm phép kiểm và đối chứng, không suy từ một ảnh nhìn thấy.

## Mục tiêu học tập

1. Phân loại ba họ Component theo cây kế thừa, không xếp chúng thành ba nhóm loại trừ nhau.
2. Chọn lớp gốc theo năng lực cần có: hành vi thuần, vị trí/attachment hoặc hình học cho phần nhìn và truy vấn.
3. Phân biệt Actor sở hữu một Component với một Scene Component làm attachment parent của Component khác.
4. Lần theo Target của một node Blueprint để xác định đang sửa dữ liệu, điểm neo, mesh hay vùng truy vấn.
5. Kiểm chứng tính độc lập của phần nhìn, Transform, query và trạng thái bằng hai instance đối chứng cùng các lượt thay một biến.

Một bệ trưng bày có thể giữ số lượt chọn, có điểm đặt nhãn, có khối hộp nhìn thấy và có vùng nhận truy vấn lớn hơn khối hộp đó. Bốn nhu cầu cùng thuộc một Actor nhưng không cần cùng một loại Component. Nếu lấy hình đang thấy làm căn cứ duy nhất, bạn dễ đặt bộ đếm vào một mesh, tìm tọa độ trên một Component không có Transform, hoặc tưởng tắt phần nhìn đã tắt vùng tương tác.

Bài này xây bàn thử **KindDesk** để tách các câu hỏi: ai giữ hành vi, đâu là mốc không gian, thứ gì biểu diễn hình học và cấu hình nào làm một truy vấn thật sự trúng. Các bảng kết quả dưới đây là giá trị suy ra từ đặc tả, không phải nhật ký đã chạy Unreal Engine. Người thực hành phải điền bằng chứng của phiên mình; mục chưa chạy giữ **NOT RUN**.

## 1. Bối cảnh và điều kiện thực hành

Bàn thử dùng dự án Blueprint riêng, một Level mới, một lớp Actor và một lớp Actor Component do bạn tự tạo. Không cần plugin, C++, asset mua ngoài, nhân vật di chuyển hoặc mô phỏng vật lý. Cần biết thêm Component, tạo biến/function, đọc Details và nối dây thực thi trong Blueprint.

Tên node tiếng Anh giúp tra cứu; ghi phiên bản engine thực và đối chiếu tooltip/pin, không ép vị trí menu theo ảnh cũ. Nguồn khái niệm dùng UE 5.6; API đọc ở 5.5 có caveat tại tham khảo.

Đây là bài phân loại và lắp ghép trách nhiệm. Nó chưa chứng minh hiệu năng, đóng gói, nhiều người chơi, lưu tiến trình hay khả năng truy cập của một giao diện hoàn chỉnh.

## 2. Ba lớp nằm trong cùng một cây kế thừa

Quan hệ cần nhớ là:

```text
UObject
└── UActorComponent
    └── USceneComponent
        └── UPrimitiveComponent
            ├── UStaticMeshComponent qua lớp trung gian UMeshComponent
            └── UBoxComponent qua lớp trung gian UShapeComponent
```

Sơ đồ rút gọn, không liệt kê toàn bộ lớp dẫn xuất. Một Box Component đồng thời là một Primitive Component, một Scene Component và một Actor Component. Vì vậy, câu “đây là Primitive, nên không phải Scene Component” sai về quan hệ kiểu.

Khi nói “Actor Component thuần” trong bài, ta nói về một lớp trực tiếp dựa trên ActorComponent để giữ hành vi, **không** có thêm năng lực Transform của SceneComponent. Đây là cách nói cho rõ phạm vi, không phải tên một lớp engine mới.

| Câu hỏi | ActorComponent thuần trong bài | SceneComponent thuần trong bài | PrimitiveComponent hoặc lớp con cụ thể |
|---|---|---|---|
| Có thể giữ biến, function, hành vi? | Có | Có, do kế thừa | Có, do kế thừa |
| Có Transform riêng? | Không | Có | Có, do kế thừa |
| Tham gia cây attachment không gian của Scene Component? | Không như một node không gian | Có | Có |
| Tự có hình học render/collision chỉ vì chọn lớp này? | Không | Không | Có năng lực hình học; hành vi cụ thể còn tùy lớp và cấu hình |
| Có bảo đảm nhìn thấy trong trò chơi? | Không | Không | Không |
| Có bảo đảm đang chặn hoặc tạo overlap? | Không | Không | Không |
| Vai trò KindDesk | Bộ đếm lựa chọn | Origin, LabelAnchor | Display và QueryBox |

Bảng là bản đồ năng lực, không phải phép đo chi phí. Không thể suy ra một lớp “nhanh hơn” chỉ vì nó ở hàng cao hơn. Đoạn việc, số instance và cấu hình thực mới quyết định phép đo thích hợp.

[Components của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6) mô tả ba cấp nền tảng: hành vi không có Transform, hành vi gắn vị trí, rồi hình học phục vụ render/collision. Phần dưới áp dụng quan hệ đó vào một thiết kế nhỏ do bài tự đặt.

### 2.1. Có năng lực không đồng nghĩa đã bật

StaticMeshComponent có thể render khi No Collision. BoxComponent có thể nhận query mà không là hình trang trí nhìn thấy. Primitive là lớp nền; trong Editor ta chọn lớp con cụ thể như Static Mesh hoặc Box.

Cũng không nói “mọi Scene Component đều vô hình”: chỉ SceneComponent thuần không cung cấp mesh/collision; lớp con có thể thêm năng lực.

### 2.2. Đọc vị trí của Owner không tạo Transform riêng

Tally có thể gọi GetOwner rồi đọc vị trí Actor đó, nhưng đây là tọa độ của Owner, không phải Transform riêng của Tally. API [UActorComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent?application_version=5.5) mô tả quan hệ sở hữu, không phải attachment parent. Ghi hai quan hệ thành hai cột.

## 3. Sở hữu, attachment và asset là ba quan hệ khác nhau

Xét Actor A của KindDesk:

```text
Actor instance: Desk_A
Owned Components do bài tạo:
- Tally: BPC_ChoiceTally
- Origin: SceneComponent, Root Component
- LabelAnchor: SceneComponent
- Display: StaticMeshComponent
- QueryBox: BoxComponent

Attachment tree:
Origin
├── LabelAnchor
├── Display
└── QueryBox

Tally thuộc Desk_A, nhưng không là node Transform trong cây trên.

Asset nguồn:
Display ──tham chiếu──> Engine BasicShapes Cube
```

**Sở hữu** trả lời “Component này thuộc Actor nào?”. **Attachment** trả lời “Transform của Scene Component này được biểu diễn tương đối với parent nào?”. **Tham chiếu asset** trả lời “Component dùng tài nguyên nào để biểu diễn?”.

Đổi attachment parent của Display không tự biến Tally thành Component của Actor khác. Cho hai Display cùng dùng Cube cũng không làm hai instance Tally chia sẻ bộ đếm.

Trong Blueprint Editor, một Actor Component không có Transform có thể xuất hiện ở vùng danh sách khác với cây Component không gian. Vị trí dòng trong giao diện không phải bằng chứng rằng nó không thuộc Actor. Kiểm lớp, tên instance và Owner.

### 3.1. Root và tài nguyên dùng chung

Origin là Scene Component thuần làm root, còn LabelAnchor, Display và QueryBox là các nhánh ngang hàng. [Actors của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6) giải thích Actor dùng Transform của root.

Di chuyển Actor làm các nhánh đi theo; đổi riêng LabelAnchor không kéo hai nhánh còn lại. Count chỉ đổi khi có lệnh sửa state. Root này phục vụ bàn thử không physics, không chứng minh mesh con tự chống xuyên khi Actor di chuyển.

Hai Display cùng tham chiếu Cube không làm hai Tally chia sẻ state. Bài chỉ chỉnh Component instance, không sửa Engine asset nguồn.

## 4. Chọn lớp theo trách nhiệm trước khi nghĩ đến giao diện

Dùng chuỗi câu hỏi:

```mermaid
flowchart TD
    A["Viết trách nhiệm cần thêm"] --> B{"Cần Transform riêng?"}
    B -- "Không" --> C["ActorComponent: giữ luật hoặc dữ liệu"]
    B -- "Có" --> D{"Cần hình học render hay query?"}
    D -- "Không" --> E["SceneComponent: điểm neo hoặc mốc"]
    D -- "Có" --> F["Chọn lớp con Primitive phù hợp"]
    F --> G{"Chỉ cần hình query đơn giản?"}
    G -- "Có" --> H["Box, Sphere hoặc Capsule"]
    G -- "Không" --> I["Mesh hoặc lớp hình học phù hợp"]
    C --> J["Xác định Owner và API"]
    E --> K["Xác định parent và Transform"]
    H --> K
    I --> K
    K --> L["Chốt visibility và collision riêng"]
    J --> M["Viết ca kiểm với đối chứng"]
    L --> M
```

Sơ đồ không nói rằng mọi chức năng có vị trí đều phải tự viết Scene Component mới. Nếu lớp dựng sẵn đáp ứng việc cần làm, hãy dùng nó. Camera, audio, light và mesh có khác biệt riêng; đừng đoán toàn bộ họ lớp chỉ từ tên “có thể nhìn/nghe”.

Một phiếu thiết kế nhỏ đủ dùng:

| Trách nhiệm | Dữ liệu riêng | Cần tọa độ riêng? | Loại chọn trong KindDesk | Điều không giao cho nó |
|---|---|---:|---|---|
| Giữ Count trong đoạn 0–3 | Count, MaxCount | Không | BPC_ChoiceTally | Không đặt vị trí, không trace |
| Định vị chỗ đặt nhãn sau này | Relative Location | Có | LabelAnchor Scene | Không tự sinh chữ/mesh |
| Biểu diễn khối hộp | Mesh reference, visibility | Có | Display Static Mesh | Không giữ luật bộ đếm |
| Nhận ray query trong vùng lớn hơn khối | Box Extent, query settings | Có | QueryBox Box Collision | Không tự cấp một lần chọn |

Đây là hợp đồng của bài, không phải luật engine bắt buộc bạn chia đúng bốn phần. Lợi ích ở đây là có thể đổi một trục rồi kiểm các trục còn lại đứng yên.

## 5. Sản phẩm mẫu: đặc tả KindDesk

### 5.1. Đầu vào cố định

Tạo vùng nội dung riêng, chẳng hạn:

```text
/Game/KindDeskLab/
├── Blueprints/BPC_ChoiceTally
├── Blueprints/BP_KindDesk
└── Maps/L_KindDesk
```

Tên là quy ước của bàn thử. Không đổi tên hoặc di chuyển nội dung có sẵn của dự án khác để chạy bài.

Dùng Level trống hoặc Level thử có ánh sáng đủ nhìn mesh. Nếu giữ sàn, đảm bảo các trace ngang ở Z = 50 không bắt trúng một vật cản khác trước QueryBox. Không dùng một cảnh đang có nhiều trigger làm baseline.

Đặt hai instance cùng lớp:

| Actor label | Actor Location, cm | Rotation | Scale |
|---|---|---|---|
| Desk_A | (0, 0, 0) | (0, 0, 0) | (1, 1, 1) |
| Desk_B | (400, 0, 0) | (0, 0, 0) | (1, 1, 1) |

Hai Actor không attach vào nhau. Không bật mô phỏng physics. Các nhánh có Absolute Location/Rotation/Scale đều giữ tắt; bài dùng quan hệ tương đối bình thường.

### 5.2. Cấu trúc Component đích

| Tên | Lớp cụ thể | Parent không gian | Relative Location | Relative Rotation | Relative Scale |
|---|---|---|---|---|---|
| Origin | SceneComponent thuần | Root | Gốc của Actor | 0 | 1 |
| LabelAnchor | SceneComponent thuần | Origin | (0, 0, 150) | 0 | 1 |
| Display | StaticMeshComponent | Origin | (0, 0, 50) | 0 | 1 |
| QueryBox | BoxComponent | Origin | (0, 0, 50) | 0 | 1 |
| Tally | BPC_ChoiceTally từ ActorComponent | Không áp dụng | Không áp dụng | Không áp dụng | Không áp dụng |

Chọn Cube nguồn có cạnh 100 cm và pivot tâm; xác nhận kích thước trước khi dùng hình học bên dưới. Nếu nguồn khác, ghi khác biệt và sửa đặc tả có chủ ý. Không lấy Scale = 1 làm bằng chứng mọi Cube đều có cạnh 100 cm.

QueryBox có **Box Extent = (75, 75, 75)**, Scale = 1. Extent là nửa kích thước, nên hộp query có cạnh 150 cm, không phải 75 cm. API [UBoxComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UBoxComponent?application_version=5.5) xác định ý nghĩa extents; phép tính của KindDesk dùng dữ kiện đó.

Tâm Display và QueryBox trùng nhau. Ở Desk_A:

- Display phủ X/Y từ -50 tới 50, Z từ 0 tới 100.
- QueryBox phủ X/Y từ -75 tới 75, Z từ -25 tới 125.
- LabelAnchor nằm ở (0, 0, 150).

Ở Desk_B, cộng thêm 400 vào X của từng điểm. Cả hai hộp vẫn có kích thước như nhau. Không thêm parent Scale hoặc Rotation trong bài chuẩn.

### 5.3. Cấu hình phần nhìn và truy vấn

| Component | Phần nhìn | Collision/query | Thiết lập bổ sung |
|---|---|---|---|
| Display | Visible; không Hidden in Game | No Collision | Simulate Physics tắt |
| QueryBox | Không dùng làm hình trang trí trong game | Query Only; Custom; Visibility = Block | Các response khác Ignore; Generate Overlap Events tắt; Simulate Physics tắt |
| Origin | Không có mesh của riêng nó | Không dùng cho query | Không gán vai trò vật cản |
| LabelAnchor | Không có chữ/mesh của riêng nó | Không dùng cho query | Chỉ là mốc để đọc |
| Tally | Không có hình học | Không tham gia trace | Không dùng Tick |

Dùng Object Type WorldDynamic cho QueryBox trong fixture; trace theo channel Visibility là phép thử của bài. Không sửa Project Settings để tạo channel mới.

[Collision Response Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6) phân biệt No Collision và Query Only. Cấu hình query không tự tạo mô phỏng rigid body. Bài chủ ý tắt overlap events để tách trace khỏi bài toán đếm BeginOverlap.

Đường viền hộp hoặc icon thấy trong Editor là trợ giúp quan sát. Không coi nó là một hình trưng bày đã được render trong bản game. Nếu bật debug khi chạy, ghi rõ đó là debug, không phải mesh của QueryBox.

## 6. Tạo Actor Component giữ hành vi thuần

Tạo Blueprint Class dựa trên **Actor Component**, đặt tên `BPC_ChoiceTally`. Nếu giao diện tạo Blueprint có danh sách lớp thường dùng, chọn Actor Component; nếu phải tìm trong cây lớp, xác nhận parent class là ActorComponent, không phải Actor hay SceneComponent.

Trong Class Defaults, tắt Start with Tick Enabled nếu tùy chọn hiện ra. Không đặt logic vào Event Tick. Bài chỉ thay trạng thái khi có lệnh gọi rõ ràng.

### 6.1. Dữ liệu và hợp đồng

| Tên | Kiểu | Giá trị ban đầu | Quyền dùng trong fixture |
|---|---|---:|---|
| Count | Integer | 0 | Nội bộ Component; không Instance Editable |
| MaxCount | Integer | 3 | Cấu hình cố định của bài; không sửa trong các lượt |
| Amount | Integer | Input của AddChoices | Dương để yêu cầu tăng; 0/âm bị từ chối |
| AppliedAmount | Integer | Output của AddChoices | Số thực sự được nhận |
| NewCount | Integer | Output của AddChoices | Count sau khi xử lý |

Bất biến của bàn thử là `0 <= Count <= 3`. `AppliedAmount` không nhất thiết bằng `Amount`: khi còn một chỗ, yêu cầu hai chỉ nhận một.

Tạo function thuần `GetCount` trả Integer bằng Count. Không sửa Count trong getter. Tạo function có dây thực thi `AddChoices`, có input Amount, output AppliedAmount và NewCount. Không đánh dấu function thay trạng thái là Pure.

Graph bằng mô tả node:

```text
AddChoices(Amount)
  Entry
  -> Branch (Amount > 0)
     False:
       Return AppliedAmount = 0
              NewCount = Count
     True:
       Remaining = MaxCount - Count
       Step = Min (Integer) (Amount, Remaining)
       Set Count = Count + Step
       Return AppliedAmount = Step
              NewCount = Count
```

Remaining và Step có thể là local variables của function. Mọi Return Node đều phải điền đủ hai output.

Với trạng thái đúng bất biến, Step không vượt phần còn thiếu. Cách tính này không cộng Amount nguyên vẹn trước khi chặn, nên phép tăng trong fixture chỉ cộng tối đa 3. Không mở đường khác cho graph bên ngoài Set Count tùy ý.

Đây là luật do bài đặt, không phải node engine có sẵn mang tên AddChoices. `Min (Integer)`, phép so sánh, phép trừ, Set và Return là các khối bạn dùng để dựng function của mình. Ghi chú tên function rõ để người khác không tìm nhầm trong API engine.

### 6.2. Tự đối chiếu bộ đếm

Bảng suy luận, chưa phải kết quả chạy:

| Count trước | Amount | AppliedAmount | NewCount |
|---:|---:|---:|---:|
| 0 | 2 | 2 | 2 |
| 2 | 2 | 1 | 3 |
| 3 | 0 | 0 | 3 |
| 3 | -1 | 0 | 3 |
| 3 | 1 | 0 | 3 |

Từ chối input không reset Count. Khi chạy thật, ghi output từng call, không chỉ Count cuối. [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) hướng dẫn biến/kiểu; luật 0–3 là hợp đồng KindDesk.

## 7. Lắp BP_KindDesk và đọc đúng Target

Tạo Blueprint Class dựa trên Actor, đặt tên `BP_KindDesk`. Không dùng một StaticMeshActor có sẵn rồi suy rằng nó đã có đủ cấu trúc đích.

### 7.1. Thêm các Component

1. Thêm một Scene Component và đặt tên Origin.
2. Đặt Origin làm root thay cho DefaultSceneRoot của Actor mới. Sau thao tác, đọc lại cây, không để lại một root trung gian ngoài đặc tả.
3. Thêm Scene Component LabelAnchor, gắn trực tiếp dưới Origin.
4. Thêm Static Mesh Component Display, gắn trực tiếp dưới Origin.
5. Thêm Box Collision Component QueryBox, gắn trực tiếp dưới Origin.
6. Thêm BPC_ChoiceTally; đặt tên Component instance là Tally.
7. Chọn lần lượt từng Component, nhập đúng bảng Transform và cấu hình ở mục 5.
8. Compile và Save.

Nếu kéo nhầm QueryBox xuống dưới Display, sửa parent và nhập lại Relative Transform đích. Đừng cố giữ nguyên những con số trước đó mà bỏ qua việc mốc đo đã đổi.

Một kiểm tra tĩnh có ích: chọn Tally thì không có nhóm Transform riêng như LabelAnchor. Chọn LabelAnchor có Transform nhưng không có ô Static Mesh. Chọn Display có mesh reference. Chọn QueryBox có Box Extent và cấu hình collision. Khác biệt trong Details là dấu vết để điều tra, không phải phép đo duy nhất.

### 7.2. Gán Cube mà không sửa nguồn

Gán Engine BasicShapes Cube cho Display; bật hiển thị Engine Content nếu cần. Hoặc dùng Cube thử đã xác minh cạnh 100 cm, pivot tâm, rồi ghi package path. Không sửa asset Engine, không bật physics và giữ Display No Collision.

Material mặc định đủ quan sát; nếu cảnh tối, kiểm ánh sáng của Level thử trước khi kết luận mesh không tồn tại.

### 7.3. Mở API tối thiểu trên Actor

Trong BP_KindDesk, tạo function `AddToThisDesk` có input Amount và hai output AppliedAmount/NewCount:

```text
AddToThisDesk(Amount)
  -> Tally reference
  -> Call AddChoices, Target = Tally
  -> Return đúng AppliedAmount và NewCount vừa nhận
```

Tạo function thuần `ReadCount`:

```text
ReadCount
  -> Tally reference
  -> Call GetCount, Target = Tally
  -> Return Count
```

Ở mỗi node, nhìn pin Target:

- AddToThisDesk được gọi trên một BP_KindDesk instance.
- AddChoices bên trong được gọi trên Tally của chính instance ấy.
- Set Relative Location khi thử điểm neo phải có Target = LabelAnchor, không phải Self.
- Set Visibility khi thử phần nhìn phải có Target = Display.
- Set Collision Enabled khi thử truy vấn phải có Target = QueryBox.

Tên node giống nhau không bảo đảm đang tác động cùng đối tượng. Nếu thả một node từ menu trống và không đọc Target, bạn có thể vô tình gọi phiên bản dùng Actor hoặc Component khác.

### 7.4. Kiểm Owner và attachment bằng identity

Tạo function ReportIdentity có dây thực thi:

```text
Tally.GetOwner                    -> so sánh object với Self
LabelAnchor.GetAttachParent       -> so sánh object với Origin
QueryBox.GetAttachParent          -> so sánh object với Origin
In ba kết quả và ngữ cảnh Actor đang kiểm
```

Cả ba so sánh phải true. Không yêu cầu attachment parent của Tally vì nó không là Scene Component. Bắt đầu GetOwner từ reference **Component** Tally, không dùng AActor.GetOwner. Không thay phép so sánh object bằng tên chuỗi; nhãn đổi không làm Owner đổi.

## 8. Tạo phép query không phụ thuộc phần nhìn

Bài dùng một đường trace ngang đi qua tâm QueryBox. Nó là phép kiểm hình học trên các vật thể ảo của bàn thử, không phải ray từ camera người chơi. Không cần mô phỏng input hay cho nhân vật đi qua hộp.

### 8.1. Hàm ProbeDesk

Trong BP_KindDesk, tạo function có dây thực thi `ProbeDesk` với outputs:

- HitAny: Boolean, Return Value của Line Trace.
- HitThisBox: Boolean, đúng khi hit actor là Self và hit component là QueryBox.
- HitActor: Actor reference, để báo cáo khi có hit.
- HitComponent: PrimitiveComponent reference, để báo cáo khi có hit.

Nối theo recipe:

```text
ProbeDesk
  -> OriginWorld = Get Actor Location, Target = Self
  -> Start = OriginWorld + Vector (0, -200, 50)
  -> End   = OriginWorld + Vector (0,  200, 50)
  -> Line Trace By Channel
       Start = Start
       End = End
       Trace Channel = Visibility
       Trace Complex = false
       Ignore Self = false
       Actors to Ignore = các Actor ngoài bàn thử đã xác định cần bỏ qua
       Draw Debug Type = For Duration
       Draw Time = 3 giây nếu pin có ở bản dùng
  -> Branch trên Return Value
     False:
       Return HitAny = false
              HitThisBox = false
              HitActor/HitComponent = None
     True:
       Break Hit Result
       HitThisBox =
         (Hit Actor == Self) AND (Hit Component == QueryBox)
       Return HitAny = true
              HitThisBox = kết quả trên
              HitActor/HitComponent = đúng dữ liệu Out Hit
```

Nếu mặc định Ignore Self = true còn giữ nguyên, node trong BP_KindDesk có thể bỏ qua chính Actor bạn muốn query. Đây là thiết lập quan trọng của fixture.

Khi có Player Pawn do GameMode tạo và nó chắn ray, có thể thêm đúng Pawn đó vào Actors to Ignore sau kiểm Is Valid. Không thêm Desk_A hoặc Desk_B vào danh sách bỏ qua. Ghi lý do cho từng Actor được ignore. Nếu vẫn hit một vật thể lạ, báo BLOCKED do môi trường thử, không tự động ignore mọi vật cho đến khi thấy kết quả mong muốn.

[Single Line Trace by Channel](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-a-single-line-trace-raycast-by-channel-in-unreal-engine?application_version=5.6) là tài liệu tra node và Out Hit. KindDesk thay cách lấy hai đầu ray: dùng vector cố định quanh root, không sao chép recipe camera hoặc Event Tick của ví dụ nguồn.

### 8.2. Vì sao phải ghi cả HitAny và HitThisBox?

Có ba kết quả khác nhau:

| HitAny | HitThisBox | Ý nghĩa trong fixture |
|---|---|---|
| false | false | Không có blocking hit trên đoạn trace |
| true | true | Hit đúng QueryBox thuộc Desk đang thử |
| true | false | Hit vật khác; chưa đạt điều kiện bàn thử |
| false | true | Mâu thuẫn trong graph/báo cáo; phải sửa |

Nếu chỉ ghi HitThisBox = false, bạn không biết query thật sự miss hay bị một vật khác che. Với một trace trả hit đầu tiên, sự phân biệt đó quyết định cách xử lý.

Chỉ đọc tên HitActor/HitComponent trên nhánh HitAny = true và có reference hợp lệ. Không in “None chính là vật không collision” như thể đó là một Component thật.

### 8.3. Hình học của trace

Ở A, ray từ (0, -200, 50) tới (0, 200, 50) đi qua tâm hộp (0, 0, 50), extent75, Scale1. Hai đầu ở ngoài hộp. Ở B, cộng400 vào X cả hai đầu. Khoảng cách X400 tách hai đường khỏi hộp còn lại.

Với response đúng và không blocker khác, yêu cầu là hit QueryBox của Actor đang thử. Ghi object identity, không chỉ màu debug; màu hoặc thời gian vẽ không thay dữ kiện hit.

### 8.4. Query không tự cập nhật Count

Bản thân Line Trace không biết luật bộ đếm. ProbeDesk không gọi AddChoices.

Khi cần “trúng vùng thì thêm lượt chọn”, phải có dây điều kiện rõ từ kết quả query đến function thay trạng thái. Không suy rằng chỉ cần gắn hai Component vào một Actor thì chúng tự trao đổi nghiệp vụ.

Đây là chỗ phân tách năng lực và hành vi thực: QueryBox có hình truy vấn, Tally có luật tăng. Actor điều phối hai trách nhiệm bằng API cụ thể.

## 9. Chạy bảy lượt độc lập với một đối tượng đối chứng

### 9.1. Chuẩn bị bộ gọi thử

Save hai instance đúng mốc trong L_KindDesk. Trong BP_KindDesk, tạo các function thử; chúng chỉ sửa Component của Self:

| Function | Input | Thân xử lý |
|---|---|---|
| SetAnchorHeightForTest | Z: Float | LabelAnchor → Set Relative Location (0, 0, Z) |
| SetDisplayVisibleForTest | bVisible: Boolean | Display → Set Visibility; Propagate to Children = false |
| SetQueryEnabledForTest | bEnabled: Boolean | QueryBox → Set Collision Enabled: Query Only nếu true, No Collision nếu false |
| ReportSnapshot | TrialId: String | In TrialId với root/anchor world, Count và cấu hình cần đối chiếu |

Trong Level Blueprint, tạo reference tới đúng Desk_A và Desk_B đã đặt. Event BeginPlay đi qua Is Valid có dây thực thi của A rồi B; reference sai thì in BLOCKED và dừng. Sau đó Switch on Int của biến CaseId mặc định 1–7 chọn đúng nhánh dưới đây; in dữ liệu A và B ở mỗi nhánh.

Chỉ chọn **một case mỗi phiên PIE**. Nếu nối bảy case cùng frame, ẩn rồi hiện mesh có thể chỉ render trạng thái cuối, không đủ ảnh chứng minh từng case. Stop PIE trước khi thay CaseId và Compile; không dùng Keep Simulation Changes, SaveGame hoặc GameInstance giữ Count.

Mỗi phiên mới bắt đầu Count = 0 và cấu trúc Level đã lưu. Các function ForTest là API của fixture, không phải quyền sửa mở sẵn cho gameplay thật.

### 9.2. K01: đọc baseline

Không sửa gì:

1. Gọi ReportIdentity của A rồi B.
2. Gọi ReadCount của cả hai.
3. Gọi ProbeDesk của cả hai.
4. Đọc world location của LabelAnchor và QueryBox.
5. Chụp hai Display trong cảnh.

Kết quả yêu cầu:

| Dữ kiện | Desk_A | Desk_B |
|---|---|---|
| Count | 0 | 0 |
| LabelAnchor world | (0, 0, 150) | (400, 0, 150) |
| QueryBox world | (0, 0, 50) | (400, 0, 50) |
| Display nhìn thấy | Có | Có |
| HitAny/HitThisBox | true/true | true/true |
| Tally.GetOwner == Actor đang kiểm | true | true |

Nếu mốc sai, dừng. Không lấy kết quả của một nhánh khác để bù một baseline chưa hợp lệ.

### 9.3. K02: đổi điểm neo, không đổi phần nhìn hoặc vùng query

Từ phiên mới:

1. A.SetAnchorHeightForTest(200).
2. Đọc lại LabelAnchor world của A.
3. ProbeDesk trên A và B.
4. Đọc Count và tọa độ của Display/QueryBox.

A.LabelAnchor phải lên (0, 0, 200), cao hơn mốc 50 cm. A.Display vẫn tâm (0, 0, 50), A.QueryBox vẫn tâm (0, 0, 50), Count hai phía vẫn 0. B.LabelAnchor vẫn (400, 0, 150).

Không có chữ hoặc vật thể nào tự xuất hiện ở điểm neo. Thấy “không có gì thay đổi” bằng mắt chưa đủ kết luận node không chạy: đầu ra cần đọc là world location của một Scene Component thuần.

Nếu Display cùng đi lên, đọc lại attachment tree và những dây Set Relative Location. Một nhánh ngang hàng không nên bị kéo theo chỉ vì anh em của nó đổi relative Z.

### 9.4. K03: ẩn mesh, giữ hình query

Từ phiên mới:

1. A.SetDisplayVisibleForTest(false).
2. Giữ QueryBox của A ở Query Only/Visibility Block.
3. ProbeDesk A và B.
4. Đọc Count và LabelAnchor.

A.Display không còn là khối trang trí nhìn thấy; A.ProbeDesk vẫn phải trả đúng QueryBox. B.Display vẫn hiện và B.ProbeDesk vẫn hit đúng hộp của B. Hai Count vẫn 0.

Lượt này phân biệt visible mesh với invisible query geometry. Nó không khẳng định mọi cách ẩn Actor ở mọi lớp tùy biến đều có cùng tác dụng. Bài chỉ thay Visibility của **Display**, không gọi một hàm project tự viết có thể đồng thời tắt collision.

### 9.5. K04: tắt query, giữ mesh

Từ phiên mới:

1. A.SetQueryEnabledForTest(false).
2. Giữ Display A visible và No Collision.
3. ProbeDesk A rồi B.
4. Ghi cả HitAny và HitThisBox.

A vẫn là khối hộp nhìn thấy nhưng yêu cầu của đường ray là HitAny = false và HitThisBox = false. B vẫn true/true.

Nếu A.HitAny = true mà HitThisBox = false, bạn chưa chứng minh “mesh nhìn thấy mà không query”. Bạn đang có blocker khác trên đường ray. Đọc HitComponent trước, không tiếp tục đổi loại lớp của Tally hoặc LabelAnchor.

### 9.6. K05: tăng trạng thái, không di chuyển không gian

Từ phiên mới, gọi tuần tự trên **A**:

```text
A.AddToThisDesk(2)   -> ghi AppliedAmount và NewCount
A.AddToThisDesk(2)   -> ghi AppliedAmount và NewCount
A.AddToThisDesk(0)   -> ghi AppliedAmount và NewCount
A.AddToThisDesk(-1)  -> ghi AppliedAmount và NewCount
A.AddToThisDesk(1)   -> ghi AppliedAmount và NewCount
B.ReadCount         -> ghi riêng
```

Bảng yêu cầu là 2/2, 1/3, 0/3, 0/3, 0/3 cho hai output tương ứng. B.ReadCount vẫn 0.

ProbeDesk A và B vẫn true/true. Các Transform không đổi. Mesh không tự đổi màu hay text vì chưa có graph trình bày Count. Việc state đổi mà phần nhìn chưa phản hồi là đúng hợp đồng của lượt này, không phải bằng chứng Actor Component không hoạt động.

Nếu cần trình bày Count trong tính năng thật, nối một API trình bày riêng sau khi nhận dữ liệu đã xác nhận. Đừng biến “nhìn thấy số mới” thành nơi thực hiện phép tăng thứ hai.

### 9.7. K06: di chuyển Owner, không phát minh Transform cho Tally

Từ phiên mới:

1. Gọi Set Actor Location trên A tới (100, 0, 0), Sweep = false cho bàn thử không có mô phỏng này.
2. Giữ Rotation = 0, Scale = 1.
3. Đọc root A, LabelAnchor A, Display A, QueryBox A.
4. ProbeDesk tính lại hai đầu từ root hiện tại.
5. Gọi ReportIdentity và ReadCount của A/B.

Giá trị yêu cầu:

| Điểm | Desk_A sau dịch | Desk_B đối chứng |
|---|---|---|
| Root | (100, 0, 0) | (400, 0, 0) |
| LabelAnchor | (100, 0, 150) | (400, 0, 150) |
| Display/QueryBox center | (100, 0, 50) | (400, 0, 50) |
| Count | 0 | 0 |

A.ProbeDesk vẫn nhắm vào hộp A vì Start/End được tính từ root mới. Nếu bạn dùng hai vector world cũ thay vì recipe, kết quả có thể khác; đó là lỗi mốc trace, không phải Tally không đi theo Owner.

Tally.GetOwner vẫn là A. Tally không có một Relative Location riêng cần cộng 100. Bạn chỉ có thể nói “Owner của Tally đã dịch”, không nói “Tally đã sở hữu Transform mới”.

Lượt này không kiểm sweep hay chống xuyên vật cản. Sweep = false là giới hạn cố ý để cô lập quan hệ không gian, không phải cách di chuyển khuyến nghị cho mọi gameplay.

### 9.8. K07: điều phối query và hành vi qua dây rõ ràng

Từ phiên mới, Level Blueprint làm:

```text
1. A.ProbeDesk
   -> nếu HitThisBox = true:
        A.AddToThisDesk(1)
      nếu hit vật khác hoặc không hit:
        không gọi AddToThisDesk, ghi lý do

2. B.ProbeDesk
   -> nếu HitThisBox = true:
        B.AddToThisDesk(2)

3. A.SetQueryEnabledForTest(false)

4. A.ProbeDesk
   -> nếu HitThisBox = true:
        A.AddToThisDesk(1)
      nếu không:
        không tăng; ghi Count trước/sau

5. A.ReadCount; B.ReadCount; ReportSnapshot cả hai
```

Yêu cầu cuối: Count A = 1 và Count B = 2. Lượt query A sau khi tắt không được tăng thêm. Phần nhìn cả hai vẫn visible; điểm neo không đổi.

Điều làm bộ đếm tăng là lời gọi AddToThisDesk trên nhánh đúng, không phải “Primitive tự gửi lựa chọn cho Actor Component”. Hai instance dùng chung class Tally nhưng có state riêng.

AddChoices là phép tăng có giới hạn, **không** phải API chống trùng request. Nếu cố ý gọi nhánh tăng hai lần từ hai query hợp lệ, hai lần tăng có thể được nhận tới MaxCount. Muốn “một quyền nhận đúng một lần” cần hợp đồng danh tính và xử lý riêng, không suy ra từ một pin Boolean hoặc một Component được attach.

## 10. Giải thích thiết kế và ghi kết quả đủ để bàn giao

### 10.1. Những lựa chọn có lý do

1. **Tally tách khỏi mesh:** luật 0–3 kiểm được cả khi Display ẩn; nó không phải quản lý collision hay độ cao nhãn.
2. **LabelAnchor thuần Scene:** cần một mốc nhưng chưa cần geometry; Transform không đồng nghĩa phần nhìn.
3. **Display và QueryBox độc lập:** vùng query lớn hơn mesh theo số liệu rõ; đổi visibility không cần đổi vùng chọn.
4. **Các nhánh cùng dưới Origin:** tránh Scale của Display làm QueryBox thay kích thước ngoài ý muốn. Nếu cần bám socket hoặc mesh biến dạng, thay đặc tả rồi kiểm lại.
5. **Lệnh thay cho Tick:** fixture chỉ cần cập nhật ở điểm nhận yêu cầu; không poll mỗi frame khi không có yêu cầu liên tục.

Đây là lý do cho KindDesk, không phải bằng chứng tối ưu cho mọi dự án.

### 10.2. Phiếu đầu ra tham chiếu

Đây là một **manifest mong muốn**, chưa phải kết quả chạy:

```json
{
  "fixture": "KindDesk",
  "map": "/Game/KindDeskLab/Maps/L_KindDesk",
  "baseline": {
    "actorA": [0, 0, 0],
    "actorB": [400, 0, 0],
    "rotation": [0, 0, 0],
    "scale": [1, 1, 1],
    "countPerInstance": 0,
    "queryExtent": [75, 75, 75]
  },
  "expected": {
    "K01": "both queries hit their own QueryBox",
    "K02": "only A.LabelAnchor rises by 50 cm",
    "K03": "A.Display hidden; A.QueryBox still hit",
    "K04": "A.Display visible; A query has no blocking hit",
    "K05": "A.Count=3; B.Count=0; transforms unchanged",
    "K06": "A.Owner root shifts +100 X; B unchanged",
    "K07": "A.Count=1; B.Count=2; second A query cannot add"
  },
  "observed": null,
  "executionStatus": "NOT RUN"
}
```

Khi thực hành, thay observed bằng dữ liệu phiên thật. Ghi phiên bản engine, CaseId, input, output, object/component identity và đường dẫn ảnh/log. Giữ expected nguyên nghĩa để so sánh.

| Mã bằng chứng | Nội dung cần lưu | Câu hỏi nó trả lời |
|---|---|---|
| KD-STRUCT | Parent class và cây Component trước Play | Chọn đúng họ và đúng parent chưa? |
| KD-OWNER | GetOwner/attachment parent equality | Có nhầm sở hữu với attachment không? |
| KD-TRANSFORM | Root/anchor/query world theo K01/K02/K06 | Đã đổi đúng mốc chưa? |
| KD-QUERY | Start/End, HitAny, HitActor, HitComponent | Trace hit đúng hộp hay một blocker khác? |
| KD-STATE | Input/AppliedAmount/NewCount cho từng call | Luật bão hòa và state độc lập có đúng? |
| KD-VISUAL | Ảnh K03/K04 cùng CaseId | Phần nhìn có độc lập với query trong fixture? |
| KD-REOPEN | Dữ liệu blueprint/level sau lưu, mở lại | Baseline và API đã lưu đúng chưa? |

Không cần ghi đường dẫn riêng tư ngoài phạm vi project vào báo cáo. Dùng tên fixture và object identity đã kiểm thay vì chia sẻ toàn bộ ổ đĩa hoặc log không liên quan.

### 10.3. Điều kiện công nhận một lượt đạt

Mỗi case dùng baseline đúng và phiên mới, hai Actor reference hợp lệ, khác nhau. K03 phải hit QueryBox khi mesh ẩn; K04 phải miss khi mesh hiện, nếu hit vật khác ghi BLOCKED. K05 cần đủ output từng call; K02/K06 cần A đổi và B đối chứng; K07 chỉ tăng tại nhánh đã nối. Save/mở lại phải giữ cấu trúc, không vô tình lưu trạng thái thử thay mốc.

Nếu nguồn Cube khác kích thước, có parent Scale hoặc hệ thống khác sửa collision, dừng xác lập lại điều kiện. Khi chưa chạy, kết luận là “đã chuẩn bị và dự đoán”, không phải “đạt”.

Để bàn giao từ đầu vào tới kết luận, dùng các cổng sau cùng phiếu ở mục 10.2. Mỗi hàng chỉ được ghi PASS khi có quan sát thật khớp điều kiện và mã bằng chứng; bảng dưới đây là chuẩn đối chiếu, không điền sẵn kết quả chạy.

| Cổng | Given — điều kiện đầu vào | When — thao tác của lượt độc lập | Then — điều kiện cần chứng minh |
|---|---|---|---|
| KD-G0 | Đúng Level và hai instance khác nhau, cấu trúc/geometry khớp mục 5 | Mở baseline và đọc danh tính, parent, response trước lượt K01 | Tally của mỗi Actor có đúng Owner; các nhánh không gian cùng dưới Origin; không có Scale/physics hoặc blocker chưa giải thích |
| KD-G1 | K01 đạt, phiên mới cho K02 hoặc K06 | Chỉ đổi điểm neo hoặc chỉ dịch Owner theo đúng CaseId | Các world location khớp bảng của case, Count vẫn 0 và B không đổi; KD-TRANSFORM xác định rõ Target cùng mốc trước/sau |
| KD-G2 | Phiên mới cho từng K03/K04, Display No Collision | K03 chỉ ẩn Display; K04 chỉ tắt query của QueryBox | K03 có A hidden và hit đúng A.QueryBox; K04 có A visible và không blocking hit; B giữ true/true ở cả hai lượt |
| KD-G3 | Phiên mới K05, Count hai phía bằng 0 | Gọi năm Amount trên A theo thứ tự đã định | Output lần lượt 2/2, 1/3, 0/3, 0/3, 0/3; B.Count = 0; KD-STATE chứa từng call chứ không chỉ tổng cuối |
| KD-G4 | Phiên mới K07, graph có nhánh kiểm đúng HitThisBox | Query rồi gọi API trên đúng instance; tắt A.QueryBox trước query A cuối | A.Count = 1, B.Count = 2; query cuối không gọi Add; không có dây tăng do visibility hoặc getter |
| KD-G5 | Đã lưu Blueprint và Level baseline, không giữ mutation của phiên thử | Dừng Play, mở lại đúng nội dung và chạy lại K01 trong phiên mới | Cấu trúc/cấu hình baseline vẫn đúng, Count khởi đầu 0; KD-REOPEN phân biệt dữ liệu đã lưu với trạng thái runtime |
| KD-G6 | Một cổng trước không có đủ dữ kiện hoặc quan sát trái dự đoán | Ghi CaseId, input, output và nguyên nhân chưa xác nhận | NOT RUN khi chưa chạy; BLOCKED khi sai điều kiện thử như blocker chưa giải thích; FAIL khi baseline hợp lệ mà kết quả khác; không đổi expected để che sai lệch |

Không gộp bảy case thành một phiên để “qua đủ cổng”. Khi KD-G0 bị chặn, giữ dữ liệu quan sát và xác lập lại một baseline trên bàn thử riêng trước khi xét cổng sau; không xóa vật thể gốc hoặc sửa Engine asset để ép đường ray cho kết quả mong muốn. Kết luận cuối phải chỉ rõ cổng đã có bằng chứng, cổng chưa chạy và giới hạn chưa được kiểm chứng.


## 11. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân cần xét | Hệ quả | Cách sửa và phép kiểm |
|---|---|---|---|
| Tìm Location trên Tally nhưng không thấy | Parent class là ActorComponent thuần | Dễ thêm mesh chỉ để có ô Transform, làm lẫn trách nhiệm | Giữ Tally; đọc Owner location nếu cần vị trí Actor, hoặc tạo Scene Component khi thật sự cần mốc riêng |
| Nói Box không phải ActorComponent | Đọc tên lớp như các nhóm loại trừ nhau | Lọc theo base class rồi tưởng engine trả thừa | Vẽ cây kế thừa; kiểm Box đi qua SceneComponent tới ActorComponent |
| K02 làm cả mesh đi lên | Display bị attach dưới LabelAnchor hoặc gọi sai Target | Điểm neo và phần nhìn không còn độc lập | Đọc parent và dây Set Relative Location; phục hồi cây sibling dưới Origin |
| K03 vẫn thấy khối A | Đổi visibility sai Component, đang xem Editor thay vì world PIE, hoặc có bản sao | Kết luận sai rằng ẩn không hoạt động | Xác nhận đúng instance/world/CaseId; đọc Target Display và kiểm không có mesh chồng |
| K03 query miss | Ignore Self còn true, QueryBox bị tắt hoặc ray sai mốc | Nhầm phần nhìn với collision | Giữ Display ẩn; kiểm riêng query settings, Start/End, HitComponent, Ignore Self |
| K04 query vẫn hit | Display còn collision hoặc có blocker ngoài fixture | Không chứng minh được vùng query đã tắt | Đọc HitComponent; kiểm Display No Collision; không xóa blocker tùy tiện trong project thật |
| Box to gấp đôi dự kiến | Đọc Extent như kích thước đầy đủ | Vùng tương tác vượt dữ kiện | Extent 75 nghĩa là cạnh 150 khi Scale1; kiểm hình học và inherited Scale |
| A tăng thì B cũng tăng | Hai reference trỏ cùng Actor hoặc state đặt ở nguồn dùng chung | Mất tính độc lập của instance | So sánh A != B; gọi Tally từ từng Actor, đọc Owner; không dùng một biến Level chung làm Count của cả hai |
| Count nhảy hai lần sau query | Hai dây tăng hoặc logic trình bày cũng tăng | Lượt query không còn tương ứng input | Giữ một đường AddToThisDesk; in AppliedAmount từng call và mã case |
| Gọi getter làm Count tăng | Function đọc bị gắn tác dụng phụ | Số lần đánh giá pin làm thay nghiệp vụ | GetCount chỉ trả dữ liệu; AddChoices có dây thực thi riêng |
| Tally thuộc A nhưng bị ghi parent là Origin | Trộn GetOwner với GetAttachParent | Báo cáo quan hệ kiểu sai | Ghi hai trường riêng; Tally không có attachment parent không gian |
| Chỉ chụp trạng thái cuối của cả chuỗi case | Các mutation render bị ghi đè cùng frame | Ảnh không chứng minh K03/K04 độc lập | Chọn một CaseId mỗi phiên PIE, chụp khi trạng thái ổn định |
| Dùng camera bay để chờ overlap dù fixture là trace | Thay phép kiểm bằng một tương tác khác | Kết quả không trả lời câu hỏi đã đặt | Chạy ProbeDesk với hai đầu cố định; bài này không dùng overlap events |
| Tự gọi PASS khi chưa chạy | Nhầm bảng suy luận với log engine | Người đọc tin một kiểm thử chưa có | Giữ observed null/NOT RUN; bổ sung dữ liệu thật hoặc ghi BLOCKED |

Các response collision và việc nhận event là một chủ đề riêng có điều kiện hai phía; [Collision Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6) là nguồn tra khi mở rộng sang overlap/blocking. Không dùng việc camera đi xuyên qua hộp làm bằng chứng thay thế cho trace đã cấu hình.

## 12. Bài thực hành

Các đề dưới đây độc lập. Không cộng trạng thái hoặc tọa độ của đề trước sang đề sau. Viết lý do và bằng chứng cần thu, không chỉ tên lớp.

### Bài 1. Chọn loại Component theo trách nhiệm

Bạn đang thiết kế một Actor trưng bày mới có bốn yêu cầu:

- R1: giữ số phiếu trong đoạn 0–5; chỉ thay khi function được gọi; không cần tọa độ riêng.
- R2: một điểm đặt âm thanh tương lai tại vị trí tương đối với Actor; hiện chưa phát âm thanh hoặc render hình.
- R3: một khối trang trí được render nhưng trong bài thử này không nhận collision.
- R4: một hộp query vô hình, dùng để kiểm một ray có đi qua vùng chọn không; không mô phỏng physics.

Chọn loại phù hợp cho từng yêu cầu. Nêu parent không gian có cần không, và chỉ ra vì sao R4 không bắt buộc phải có mesh nhìn thấy. Đề không yêu cầu viết hệ thống âm thanh hoặc bỏ qua một lớp dựng sẵn khi triển khai thật.

### Bài 2. Tính đúng mốc và phạm vi thay đổi

Một Actor D không attach vào Actor khác, Rotation = 0, Scale = 1, root tại world (100, 200, 0). Ba Component sau đều là con trực tiếp của root:

| Component | Relative Location |
|---|---|
| Marker: SceneComponent thuần | (0, 0, 120) |
| Body: StaticMeshComponent | (0, 0, 40) |
| Zone: BoxComponent | (0, 0, 40) |

D còn sở hữu Ledger: ActorComponent thuần, Count = 2.

Một function chỉ gọi Set Relative Location trên Marker thành (0, 0, 170). Không có function nào khác, không có physics, không có absolute transform.

Tính world location sau sửa của root, Marker, Body, Zone; nêu Count của Ledger. Nếu người làm báo “Ledger có world location (100, 200, 170)”, câu đó sai ở đâu?

### Bài 3. Kiểm kết quả lọc theo lớp

Một Actor E trong một runtime giả lập có đúng năm Component instance, không có Component phụ:

1. Base: SceneComponent thuần.
2. Hint: SceneComponent thuần, child của Base.
3. Panel: StaticMeshComponent, child của Base.
4. PickBox: BoxComponent, child của Base.
5. Votes: lớp Blueprint trực tiếp dựa trên ActorComponent.

Mỗi component là một object riêng. Theo cây kế thừa của bài, khi lọc các Component kế thừa từ ActorComponent, SceneComponent, PrimitiveComponent và lớp Votes, tập tên nào được trả về? Vì sao tổng số phần tử của bốn kết quả có thể lớn hơn 5?

Nếu kiểm trong Editor thật và danh sách có thêm một visualization Component, bạn phải làm gì trước khi nói phép lọc bị sai?

### Bài 4. Đọc bằng chứng trước khi thay lớp

Trong một bàn thử độc lập:

- Actor F có root ở (0, 0, 0), Rotation = 0, Scale = 1.
- Display là StaticMeshComponent visible, No Collision.
- Zone là BoxComponent tâm (0, 0, 50), extent (75, 75, 75), Query Only, Visibility Block.
- Ray từ (0, -200, 50) tới (0, 200, 50); Ignore Self = false.
- Có thêm Actor G với BoxComponent `FrontBox` tâm (0, -120, 50), extent (30, 20, 30), cũng block Visibility.
- Không Actor nào khác cắt ray.

Người làm tắt collision của F.Zone rồi query được HitAny = true, HitActor = G, HitComponent = FrontBox. Họ kết luận “No Collision không hoạt động, phải đổi F.Zone sang ActorComponent”.

Phản biện kết luận đó. Viết một phép kiểm có kiểm soát trên bản thử để phân biệt F.Zone đã tắt với blocker G, và nêu dữ kiện phải ghi lại. Không dùng Force Delete hay xóa nội dung gốc của project.

### Bài 5. Đọc hợp đồng tăng và dây điều phối

Hai Actor H và J có hai Component Ledger riêng, cùng luật:

- Count ban đầu = 0, MaxCount = 4.
- Amount <= 0 trả AppliedAmount = 0 và không thay Count.
- Với Amount > 0, AppliedAmount = min(Amount, MaxCount - Count); Count tăng đúng AppliedAmount.
- Mỗi Actor có Zone query riêng; query không tự gọi Ledger.

Trong một lượt độc lập:

1. H query trúng Zone của H, graph gọi Add(3) trên H.Ledger.
2. J query trúng Zone của J, graph gọi Add(1) trên J.Ledger.
3. H query trúng lần nữa, graph gọi Add(3) trên H.Ledger.
4. Chỉ ẩn Display của H; Zone giữ nguyên cấu hình; graph không gọi query và không gọi Add.
5. Gọi Add(-2) trực tiếp trên J.Ledger.
6. Tắt query của H.Zone, query miss; graph chỉ gọi Add nếu query trúng đúng Zone.

Ghi AppliedAmount và Count cho các bước có lời gọi Add, rồi ghi Count cuối H/J. Việc ẩn Display ở bước 4 có đủ căn cứ để tăng, giảm hoặc reset Count không? Hệ thống đã có chống lặp request chưa?

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho 5 bài tập</summary>

### Bài 1

- R1 dùng ActorComponent thuần cho luật và state. Không có attachment parent không gian vì không cần Transform riêng.
- R2 dùng SceneComponent thuần làm mốc ở giai đoạn hiện tại. Nó cần một parent không gian, thường là root hoặc nhánh thích hợp. Khi thêm âm thanh thật, xem lớp AudioComponent dựng sẵn thay vì buộc một Scene thuần tự phát âm thanh.
- R3 dùng StaticMeshComponent với mesh hợp lệ; cấu hình No Collision đáp ứng điều kiện không tham gia collision của bài thử. Nó là Primitive và cũng là Scene, nên có Transform và parent không gian.
- R4 dùng BoxComponent với hình query và cấu hình Query Only/response đúng. Nó vẫn là Primitive dù không làm hình trang trí trong game; không cần một Static Mesh chỉ để đường ray có hình hộp để query.

Lý do phân chia là năng lực cần có và trạng thái bật/tắt của từng phần. “Không render” không tự biến R4 thành ActorComponent thuần; “có điểm trong không gian” chưa bắt buộc R2 thành Primitive.

### Bài 2

Vì không có xoay, Scale hay mốc khác, world = root world + relative:

| Đối tượng | World sau sửa |
|---|---|
| Root | (100, 200, 0) |
| Marker | (100, 200, 170) |
| Body | (100, 200, 40) |
| Zone | (100, 200, 40) |

Ledger.Count vẫn 2. Không có dây nào thay state hay các nhánh ngang hàng.

Câu sai đã gán Transform của Marker cho Ledger. Ledger là ActorComponent thuần, không có world transform riêng. Có thể hỏi Ledger.GetOwner rồi đọc root tại (100, 200, 0), nhưng đó phải được ghi là vị trí của Owner, không phải của Ledger.

### Bài 3

- ActorComponent: Base, Hint, Panel, PickBox, Votes; 5 phần tử.
- SceneComponent: Base, Hint, Panel, PickBox; 4 phần tử.
- PrimitiveComponent: Panel, PickBox; 2 phần tử.
- Lớp Votes: Votes; 1 phần tử.

Tổng 12 là tổng kích thước bốn tập có giao nhau, không phải số object khác nhau. Panel xuất hiện trong ba tập đầu do kế thừa. Không tạo thêm instance chỉ vì cùng object thỏa nhiều kiểu.

API chính thức [Get Components By Class](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_GetComponentsByClass?application_version=5.5) xét lớp dẫn xuất, không chỉ exact class. Khi dùng kết quả, vẫn cần reference/kiểu phù hợp cho thao tác tiếp theo; đừng lấy phần tử đầu mà bỏ qua danh tính nếu có nhiều ứng viên.

Trong Editor thật, liệt kê tên, class, Owner và world của từng object. Phân biệt Component do fixture tạo với visualization/template/runtime khác; cập nhật phạm vi đo. Không ép danh sách thật về đúng 5 bằng cách xóa một Component chưa hiểu.

### Bài 4

Kết quả đang nói đường ray gặp G.FrontBox, không nói F.Zone còn query. No Collision của Zone có thể đã đúng trong khi vẫn có một blocker khác.

FrontBox có khoảng Y từ -140 tới -100; ray bắt đầu ở Y = -200 nên gặp nó trước vùng Zone của F tại Y từ -75 tới 75. Vì vậy hit G phù hợp dữ kiện.

Trên bản thử riêng, ghi mốc trước rồi thực hiện hai lượt có chủ đích:

1. Giữ G trong phép query; xác nhận hit G.FrontBox khi Zone F đã tắt.
2. Tạo lượt đối chứng chỉ thêm đúng G vào Actors to Ignore, không đổi F; ghi danh sách ignore. Khi không có blocker khác và F.Zone vẫn No Collision, yêu cầu là HitAny = false.
3. Nếu cần kiểm cấu hình dương, bật lại Query Only cho F.Zone, giữ đúng đối chứng ignore G và ray; yêu cầu hit F.Zone.

Ghi CaseId, Start/End, ignore list, cấu hình trước/sau và HitActor/HitComponent. Đây là thay một điều kiện trên fixture được kiểm soát, không phải xóa Actor G khỏi dự án thật. Đổi lớp F.Zone sang ActorComponent sẽ bỏ năng lực hình query, không giải thích hit từ G.

### Bài 5

| Bước có Add | Target | Amount | AppliedAmount | Count sau |
|---|---|---:|---:|---:|
| 1 | H.Ledger | 3 | 3 | H = 3 |
| 2 | J.Ledger | 1 | 1 | J = 1 |
| 3 | H.Ledger | 3 | 1 | H = 4 |
| 5 | J.Ledger | -2 | 0 | J = 1 |

Bước 4 chỉ ẩn Display, không gọi Add nên không thay state. Bước 6 query miss và nhánh tăng không chạy, H vẫn 4. Cuối cùng H = 4, J = 1.

Không có luật chống lặp request trong dữ kiện. Hai query trúng có thể dẫn tới hai Add; giới hạn MaxCount chỉ chặn tổng, không chứng minh hai request có cùng danh tính đã được gộp. Muốn chống trùng cần định nghĩa và kiểm một hợp đồng khác.

</details>

## 14. Câu hỏi tự kiểm tra

Trả lời bằng lập luận, không chỉ Có/Không:

1. Vì sao nói “BoxComponent là Primitive nên không phải SceneComponent” sai?
2. Một SceneComponent thuần có vị trí nhưng không thấy trong game có nhất thiết bị lỗi không?
3. Tally.GetOwner và QueryBox.GetAttachParent trả lời hai câu hỏi nào? Có thể trả cùng object type không?
4. Một StaticMeshComponent đang No Collision có còn thuộc PrimitiveComponent không?
5. Vì sao Hide/Visibility của một mesh không đủ làm bằng chứng về vùng query của một Component khác?
6. Khi một query trả hit đầu tiên là vật khác, tại sao chỉ in HitThisBox = false là chưa đủ?
7. Gắn một ActorComponent và một BoxComponent vào cùng Actor có tự tạo logic tăng Count khi ray trúng không?

<details>
<summary>Đáp án gợi ý cho 7 câu tự kiểm tra</summary>

1. **Các lớp kế thừa theo chuỗi.** BoxComponent đi qua lớp hình học tới PrimitiveComponent, rồi SceneComponent và ActorComponent. Tên lớp cụ thể không loại bỏ các năng lực kế thừa.
2. **Không nhất thiết.** Một mốc thuần có Transform để đối tượng khác hoặc graph đọc; nó chưa được giao hình học render. Cần kiểm tọa độ/parent bằng dữ liệu, không đòi một mesh xuất hiện ngoài hợp đồng.
3. **GetOwner từ Component hỏi Actor sở hữu. GetAttachParent từ Scene Component hỏi parent không gian.** Một kết quả là Actor reference, một kết quả là SceneComponent reference. Trong KindDesk, Tally Owner = Desk_A còn QueryBox attachment parent = Origin của A; không nhập hai cột thành một.
4. **Có.** Kiểu lớp không đổi khi một khả năng tạm bị tắt. Cần tách năng lực do lớp cung cấp với collision configuration hiện tại.
5. **Vì đã thay một Target và một trục cấu hình riêng.** QueryBox có hình và collision settings của nó; Display không nhận quyền tắt QueryBox chỉ vì chúng cùng Owner. Muốn hai việc cùng thay phải có graph/hợp đồng rõ.
6. **Vì false có thể là miss hoặc bị blocker khác che.** HitAny và object/component identity phân biệt hai tình huống, từ đó chọn sửa môi trường thử hay kiểm cấu hình Zone.
7. **Không.** Sự cùng thuộc một Actor không phải dây nghiệp vụ. Một graph phải kiểm đúng query rồi gọi đúng API trên Tally của instance cần tăng; query tự nó không biết luật Count.

</details>

## 15. Checklist nghiệm thu và hướng mở rộng

- [ ] Đọc được quan hệ ActorComponent → SceneComponent → PrimitiveComponent và giải thích lớp con không loại trừ lớp cha.
- [ ] Phân biệt ActorComponent thuần với cách gọi chung ActorComponent bao gồm các lớp dẫn xuất.
- [ ] Chọn Tally có parent class ActorComponent, Count nội bộ bắt đầu 0 và MaxCount cố định 3.
- [ ] Giữ getter không có tác dụng phụ; lệnh tăng trả AppliedAmount và NewCount đầy đủ.
- [ ] Xác nhận Tally Owner bằng object reference, không bằng vị trí dòng trong Components panel.
- [ ] Xác nhận Origin/LabelAnchor/Display/QueryBox đúng attachment tree ngang hàng.
- [ ] Kiểm Cube nguồn, pivot, Extent, Rotation và Scale trước khi dùng bảng tọa độ.
- [ ] Cấu hình Display No Collision và QueryBox Query Only/Visibility Block riêng.
- [ ] Kiểm Start/End, Ignore Self và Actors to Ignore; ghi blocker thay vì che nó bằng một danh sách ignore không giải thích.
- [ ] Chạy một CaseId mỗi phiên, có A thay và B đối chứng; không dùng ảnh cuối của nhiều mutation trong một frame làm chứng cứ cho mọi case.
- [ ] Ghi đủ HitAny/HitActor/HitComponent và đủ từng AppliedAmount/NewCount.
- [ ] Không báo đã build/chạy/đạt nếu chỉ có bảng mong muốn và graph được soạn.
- [ ] Save/mở lại đúng Blueprint và Level thử; không sửa asset Engine nguồn hoặc dữ liệu dự án khác.
- [ ] Ghi rõ giới hạn: chưa có physics, overlap event, save, mạng hoặc phép đo hiệu năng.

Sau khi có bằng chứng đúng, chỉ mở rộng một hướng mỗi lượt: thêm phần trình bày ở LabelAnchor, dùng Tally trong Actor khác, hoặc đổi hình query. Giữ baseline và viết phép kiểm mới, không đổi cả ba rồi mất dấu nguyên nhân.

Chọn Component bằng trách nhiệm, Owner, mốc không gian và dây làm thay đổi state. Đó là quyết định có thể kiểm, không chỉ việc nhớ tên lớp.

## Tài liệu tham khảo

Fixture và các số liệu KindDesk là ví dụ riêng, không phải kết quả đã chạy của Epic. API nhánh 5.5 cần đối chiếu chữ ký/pin với bản engine dùng; các tài liệu khái niệm dưới đây dùng nhánh 5.6.

- [Components, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6) — Tra ba cấp Component, khả năng Transform/hình học và điều kiện đăng ký, cập nhật.
- [Actors, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6) — Tra vai trò chứa Component của Actor, root và quan hệ Transform của các nhánh.
- [UActorComponent API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent?application_version=5.5) — Tra lớp nền hành vi tái sử dụng và các API liên quan Owner; không coi Owner là attachment parent.
- [USceneComponent API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5) — Tra lớp có Transform và attachment nhưng bản thân lớp thuần không cung cấp hình học render/collision.
- [UBoxComponent API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UBoxComponent?application_version=5.5) — Tra hình hộp truy vấn và ý nghĩa Box Extent trước khi tính cạnh và giới hạn không gian.
- [Blueprint Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) — Tra kiểu biến và cấu hình dữ liệu để dựng Count, Amount cùng các reference của fixture.
- [Blueprint Best Practices, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6) — Tra phạm vi biến/function và cách tổ chức hành vi theo sự kiện, không suy ra lợi ích hiệu năng chưa đo.
- [Collision Response Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6) — Tra Query Only, No Collision và response theo channel của Display/QueryBox.
- [Collision Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6) — Tra điều kiện collision/overlap khi mở rộng ngoài trace độc lập của bài.
- [Single Line Trace by Channel, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-a-single-line-trace-raycast-by-channel-in-unreal-engine?application_version=5.6) — Tra Start/End, channel và Out Hit để nhận diện đúng Actor/Component của lần query.
- [Get Components By Class API, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_GetComponentsByClass?application_version=5.5) — Tra phép lọc bao gồm lớp dẫn xuất và kiểu reference trả về cho bài thực hành 3.
