# Tổ chức Actor tương tác thành các nhóm có thể tái sử dụng

> **Trọng tâm:** Hai bảng thông tin đặt cạnh nhau chưa tạo thành một nhóm tương tác. Một nhóm tái sử dụng cần ranh giới sở hữu, cấu hình đầu vào, trạng thái riêng, cách nhận lệnh và đường dọn dẹp rõ ràng. Bài này dựng một cụm trưng bày trong bảo tàng ảo, rồi đặt hai instance của cùng Blueprint để kiểm tra hoạt động độc lập.
>
> **Nguyên tắc cốt lõi:** Gom để cùng chỉnh sửa trong Editor khác với đóng gói một đơn vị hành vi. Hình học có thể cùng di chuyển nhưng trạng thái phải có một nơi quyết định; reference của instance A không được trỏ nhầm vào phần con của instance B.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt folder, Actor Group, attachment, Blueprint Class và Child Actor Component theo vấn đề chúng giải quyết.
- Chọn phần nên là component và phần cần giữ tư cách Actor riêng.
- Đặt pivot và hệ tọa độ local để cụm đổi vị trí hoặc quay mà không sai bố cục nội bộ.
- Tạo Blueprint cụm có hai Child Actor Component, lấy đúng instance con và cấu hình theo hợp đồng.
- Tách dữ liệu mặc định class, nội dung override và tiến độ riêng của mỗi instance.
- Dựng luồng đầu-cuối từ input tới trạng thái cụm, readback của bảng và HUD.
- Nghiệm thu nhân bản, lỗi một phần, reset và EndPlay bằng bằng chứng có giới hạn.

Bài thuộc chương **Thiết kế màn chơi**, module Unreal Engine với Blueprint và C++. Ví dụ dùng Blueprint để nhìn rõ thứ tự thực thi. Những tên như StartGroup, ApplyPair hay ReadGroupSnapshot là hàm **do người học tạo theo recipe**, không phải node có sẵn.

**Giới hạn xác nhận:** đây là đặc tả dựng lại, không kèm project đã biên dịch hoặc chạy Unreal. Mọi ca runtime bắt đầu là **NOT RUN**. Tên, số và oracle của bảo tàng là dữ kiện thiết kế riêng, không phải giá trị mặc định hay cam kết hiệu năng của Epic. Hướng dẫn Editor được đối chiếu UE 5.6, API UE 5.5; chưa biết engine người học đang dùng.

## 1. Bối cảnh: một cụm, hai bảng, nhiều instance

Bảo tàng có những cụm gồm chân đế, tiêu đề và hai bảng đọc. Khách chọn đọc bảng trái hoặc phải; khi cả hai đã đọc, cụm hiện hoàn thành. Người phụ trách muốn đặt nhiều cụm nội dung khác nhau mà không chép graph.

Ba nhu cầu phải tách:

1. **Bố cục:** đổi transform gốc mà các phần vẫn đúng vị trí tương đối.
2. **Hành vi:** nhận lệnh đọc, cập nhật đúng tiến độ và công bố cùng phiên bản tới hai bảng.
3. **Tái sử dụng:** thêm instance, đổi dữ liệu riêng mà không sửa instance đã có.

Một lần bấm chỉ đánh dấu đã đọc theo luật thực hành, không chứng minh người thật đã hiểu hoặc nhìn hết nội dung. Không chấm điểm hay xử phạt. Người dùng được đặt lại đúng cụm đang chọn.

Fixture là một người dùng local, level tĩnh, hai cụm đặt sẵn, không network, không save qua phiên, không đổi class con lúc chạy. Input chọn mã cụm và đọc bằng phím; không trộn thêm raycast, khoảng cách hoặc điều hướng.

| Đầu ra | Nội dung bàn giao |
|---|---|
| Asset dùng lại | BP_ExhibitPair và BP_ExhibitPanel |
| Cảnh | Hai instance G_A/G_B, mã và nội dung khác nhau |
| Điều phối | BP_PairDesk, PlayerController, HUD |
| Vòng đời | Mở phiên, chọn, đọc, reset riêng, audit, stop |
| Hồ sơ | SourceRevision, cấu hình, report từng action và từng ca |
| Giới hạn | Chưa build/runtime; không suy isolation từ ảnh hai cụm |

G_A/G_B là nhãn thuận tiện. Logic không tìm Actor Label hoặc thứ tự Outliner. Desk nhận hai reference **gán tường minh** vào GroupA và GroupB.

## 2. Chọn đúng loại “nhóm”

Folder giúp tìm trong Outliner, không cấp state/vòng đời chung. Actor Group giúp chọn và biến đổi nhiều Actor trong Editor; xem [Grouping Actors, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/grouping-actors-in-unreal-engine?application_version=5.6). Group không tự sửa reference của bảng còn trỏ sang gian cũ.

Attachment biểu đạt transform tương đối, không tự đăng ký tương tác hay cấp quyền. GetOwner không thay mọi quan hệ: fixture dùng GetParentActor cho child Actor, map slot qua CAC và caller/session riêng.

| Nhu cầu | Cơ chế của bài |
|---|---|
| Bố cục local | Component hierarchy dưới PairRoot |
| Hành vi tái dùng | BP_ExhibitPair |
| Actor con riêng API | Hai Child Actor Component |
| Nguồn tiến độ | Cờ ở từng Pair |
| Điều phối phiên | Desk đã chốt |

Chân đế/chữ thụ động dùng mesh/TextRender component. Hai bảng giữ Actor để học API configure/readback; nếu chỉ hai mesh không hành vi, component có thể đơn giản hơn. Actor ngoài hợp khi vòng đời do nơi khác giữ; Pair không được Destroy đối tượng ngoài chỉ vì giữ reference.

Blueprint Class dùng chung graph nhưng state mỗi instance riêng. Nội dung Instance Editable, tiến độ runtime không editable. [Blueprint Best Practices, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6) phân biệt logic level/class. Không giữ bản sao luật hai bảng trong Level Blueprint.

[Creating Blueprint Classes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-blueprint-classes-in-unreal-engine?application_version=5.6) phân biệt Child Actors và Harvest Components. Đóng gói theo hành vi cần giữ, không theo số click ít nhất. Level Instance/packed visual có mục đích khác; bài không triển khai chúng hoặc suy mọi logic tương tác được giữ khi gộp.

## 3. Từ cấu trúc tới vòng đời

[UChildActorComponent, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UChildActorComponent?application_version=5.5) mô tả Actor con được tạo khi component đăng ký và loại khi hủy đăng ký. CAC_Left là component, không phải Actor bảng trái.

Muốn gọi bảng: CAC_Left → Get Child Actor → Is Valid → Cast To BP_ExhibitPanel. Không cast CAC trực tiếp. Lấy identity ở StartGroup và so lại khi action/audit; không tin reference lấy từ Construction Script là vĩnh viễn.

Fixture cấm hot-swap class con. Nếu class hoặc reconstruction làm con đổi identity, báo Fault thay vì tự nhận con mới và giữ tiến độ cũ. Chỉ cùng class, parent và chữ giống nhau chưa đủ.

Không dựa thứ tự BeginPlay giữa Desk/Pair/Panel. Desk mở qua timer một lần sau BeginPlay, nhưng StartGroup vẫn kiểm mọi đầu vào. Panel BeginPlay không xóa cấu hình. Setup thiếu thì lỗi có tên, sửa nguồn và mở world mới; không thêm Delay retry vô hạn.

```mermaid
flowchart TD
    A[Audit class và instance] --> B[Desk kiểm reference và mã]
    B --> C{Nguồn hợp lệ}
    C -->|Không| D[SetupError không nhận input]
    C -->|Có| E[StartGroup A rồi B]
    E --> F{Hai cụm Ready}
    F -->|Không| G[Stop phần đã mở]
    F -->|Có| H[Chọn đúng GroupId]
    H --> I[Nhận đọc hoặc reset]
    I --> J[Kiểm session và identity con]
    J --> K{Hợp đồng còn đúng}
    K -->|Không| L[Fault và thu hồi view]
    K -->|Có| M[Tạo candidate state]
    M --> N[Gửi hai snapshot]
    N --> O{Readback khớp}
    O -->|Không| L
    O -->|Có| P[Commit cờ và revision]
    P --> Q[HUD nhận snapshot]
    Q --> H
    H --> R[Stop hoặc EndPlay]
    R --> S[Đóng input và clear timer]
    S --> T[Release đúng owner]
```

ApplyPair là thủ tục tuần tự của bài, không phải giao dịch engine. Nếu bảng thứ hai lỗi, không công bố thành công; Fault và thử trung tính hóa cả hai. Không gọi việc ấy là rollback nguyên tử hoặc hứa mọi frame luôn đồng thời.

## 4. Sản phẩm mẫu: Museum Reusable Pair Lab

### 4.1. Asset và trách nhiệm

Tạo thư mục thực hành riêng trong Content, không sửa nguồn template.

| Asset | Loại | Trách nhiệm |
|---|---|---|
| BP_ExhibitPanel | Actor | Nhận cấu hình/snapshot, xuất chữ, readback |
| BP_ExhibitPair | Actor | Gói bố cục, luật hai bảng, identity các con |
| BP_PairDesk | Actor | Mở một phiên, route action, audit hữu hạn |
| BP_PairPC | PlayerController | Nhận phím, gọi Desk đã gán |
| BP_PairGameMode | GameModeBase | Chọn PC dùng trong map |
| WBP_PairHUD | User Widget | Chỉ trình bày snapshot |
| EPairPhase | Enum | Cold, Ready, Complete, Fault, Stopped |
| EPanelSlot | Enum | Left, Right |
| ST_PanelReadback | Struct | Dữ liệu bảng, không chứa Actor reference |
| ST_GroupSnapshot | Struct | State của cụm để gửi HUD |
| L_ReusablePairs | Level | Hai cụm và một Desk |

Các recipe là cùng một artifact. Không chỉ dựng ApplyPair rồi bỏ setup, PC hoặc cleanup.

### 4.2. Hình học, pivot và local transform

Fixture hiểu 1 uu là 1 cm. Scale Actor=(1,1,1); không scale âm/non-uniform. Root ở giữa mép trước chân đế trên sàn. Đổi pivot sau đặt hàng loạt instance cần revision mới.

```text
BP_ExhibitPair
PairRoot : SceneComponent
  BaseMesh : StaticMeshComponent
  GroupTitle : TextRenderComponent
  GroupStatus : TextRenderComponent
  CAC_Left : ChildActorComponent, class BP_ExhibitPanel
  CAC_Right : ChildActorComponent, class BP_ExhibitPanel
```

| Component | Location XYZ | Rotation P/Y/R | Chi tiết |
|---|---|---|---|
| PairRoot | (0,0,0) | (0,0,0) | Scale một |
| BaseMesh | (0,0,25) | (0,0,0) | Cube100, scale(2.8,0.9,0.5) |
| CAC_Left | (0,-70,80) | (0,0,0) | Scale một |
| CAC_Right | (0,70,80) | (0,0,0) | Scale một |
| GroupTitle | (8,0,175) | (0,0,0) | Chữ hướng +X, căn giữa |
| GroupStatus | (8,0,155) | (0,0,0) | Có chữ trạng thái |

BP_ExhibitPanel có PanelRoot, dưới đó PanelMesh và ba TextRender PanelTitle/PanelBody/PanelState. PanelMesh local(0,0,35), cube100 scale(0.08,1.1,0.7). Ba chữ tại (5,0,57), (5,0,35), (5,0,10), hướng mặt +X. Căn giữa, World Size 10–13 rồi kiểm xuống dòng không tràn.

Tắt collision, simulation và overlap cho mọi mesh/chữ của cụm. Đây là mô hình đọc bằng phím, không là vật cản đi bộ. Component mobility Movable để không nhập nhằng khi kiểm biến đổi ở các ca; không suy Movable luôn rẻ hơn.

Sàn riêng có mặt trên Z=0, ánh sáng cố định đủ đọc. CameraActor tại (650,0,220) hướng về tâm hai cụm, chỉnh trong viewport để thấy chữ. Desk gán CameraRef, PC Set View Target With Blend thời gian 0. Đây là camera ảo trong game, không đọc ảnh ngoài đời.

### 4.3. Hai instance cùng class

| Instance | World transform | GroupId | Heading |
|---|---|---|---|
| G_A | Loc(0,-260,0), Rot(0,0,0), Scale1 | PAIR_A | Vật liệu của phòng trưng bày |
| G_B | Loc(0,260,0), Rot(0,0,0), Scale1 | PAIR_B | Ánh sáng của phòng trưng bày |

| Field | A | B |
|---|---|---|
| LeftTitle | Bảng A trái | Bảng B trái |
| LeftBody | Bề mặt nhám phân tán ánh sáng. | Ánh sáng chính giúp đọc hình khối. |
| RightTitle | Bảng A phải | Bảng B phải |
| RightBody | Bề mặt bóng tạo vùng phản xạ rõ. | Ánh sáng phụ làm mềm vùng tối. |

Nội dung ngắn để phân biệt instance, không phải bài vật liệu/chiếu sáng chuyên sâu. Chốt chính xác văn bản sau khi xuống dòng. Desk gán GroupA=G_A, GroupB=G_B, ExpectedIdA=PAIR_A, ExpectedIdB=PAIR_B, CameraRef đúng camera lab.

Pair không có reference G_A/G_B hoặc Desk cụ thể trong class default. Chỉ Desk giữ reference ngoài.

### 4.4. Lý do thiết kế

| Quyết định | Lý do | Dấu hiệu kiểm |
|---|---|---|
| Pair giữ hai cờ | Một nguồn luật Complete | Panel không tăng tiến độ |
| Hai CAC slot cố định | Không tìm theo thứ tự world | Child/parent/slot/identity đúng |
| Nội dung ở Pair instance | Chung graph, khác dữ liệu | Sửa B không đổi A |
| Configure tại StartGroup | Tách preview và runtime | BeginPlay con không reset |
| Epoch + Revision | Tách reset và snapshot | Lệnh cũ bị từ chối |
| Readback trước commit | Không báo thành công một phần | Có Fault khi bảng không nhận |
| Desk audit timer | Phát hiện lỗi có giới hạn | Không hứa phát hiện tức thời |
| Không dispatcher panel | Ít binding, dễ theo dõi | Desk route mọi action |

Nếu số slot tăng mạnh, xem lại schema thay vì thêm Left2/Left3 vô hạn.

### 4.5. Cổng bàn giao của một nhóm tái sử dụng

Người nhận phải dựng được cả đường **class → hai instance → mở phiên → đọc/reset → readback → HUD → đóng**, không chỉ một cụm có hình giống ảnh. Đầu vào cố định là hai mã PAIR_A/PAIR_B, bốn nội dung ở mục 4.3 và đúng một Desk; đầu ra gồm asset, level, graph mục 5–12 cùng hồ sơ từng ca mục 14. Các recipe ấy là các phần của cùng một sản phẩm.

| Cổng | Bằng chứng phải nối được với nhau | Khi thiếu hoặc không khớp |
|---|---|---|
| Nguồn | Class/hierarchy, local transform, hai CAC/slot và nội dung từng instance cùng revision | Sửa nguồn và audit lại; ảnh hai cụm không thay kiểm reference |
| Mở phiên | Hai StartGroup, cấu hình con, owner/session và readback e1/r1 đúng cả hai group | Giữ lỗi đầu cùng cleanup phần đã mở; chưa cấp quyền input |
| Nhận lệnh | Desk ActionSerial, group được chọn, caller/session và Before của đúng instance | Giữ REJECT riêng; không tính nút bị từ chối thành mutation thành công |
| Công bố | Candidate, hai kết quả Present và readback khớp trước commit | Fault và ghi kết quả từng phần; không lấy một panel đúng bù panel còn lại |
| Cách ly | Report A thay đổi trong khi state/text B giữ nguyên, và kiểm chiều ngược lại | Điều tra reference/state dùng chung; hai ảnh chụp khác thời điểm chưa đủ |
| Đóng và chuyển giao | Stop/EndPlay, handle/ref đúng owner, neutral readback và giới hạn quan sát | Chưa thu được thì giữ CleanupConfirmed=false hoặc NOT RUN, không suy từ màn hình đã đóng |

Tám quyết định ở mục 4.4 cần dấu vết đối chiếu, không chỉ lời giải thích. Ví dụ, **slot cố định** được kiểm từ CAC tới accepted identity; **nội dung theo instance** cần P06 và ca cách ly; **readback trước commit** cần hàng Present trái/phải riêng. Timer chỉ đặt nhịp audit có giới hạn, không chứng minh lỗi được phát hiện ngay khi xảy ra.

**Ngoại lệ đầu-cuối:** A đang Complete, B đang Ready; một action của B gửi thành công sang trái nhưng phải từ chối. B phải Fault/inactive, không commit candidate; A vẫn được audit và dùng theo policy runtime. Giữ kết quả trái, lỗi phải và cleanup thực tế, không gọi đó là hai bảng đã rollback đồng thời. Đây là giả định để kiểm đường lỗi, không phải kết quả engine đã quan sát.

## 5. Schema, state và bất biến

### 5.1. ST_PanelReadback

| Field | Kiểu | Nghĩa |
|---|---|---|
| Configured | Bool | Bảng giữ cấu hình hợp lệ |
| GroupId | Name | Mã từ StartGroup |
| Epoch | Int | Lượt dữ liệu |
| Slot | EPanelSlot | Left/Right |
| AppliedRevision | Int | Snapshot mới nhất |
| DisplayTitle/Body/State | Text | Đọc từ TextRender |
| Visited | Bool | Bản sao do Pair gửi |
| Reason | Name | OK hoặc reason |

Không có Actor reference. GetPanelReadback dùng Get Text của ba TextRender, không chỉ trả biến nguồn. Đọc component chưa chứng minh frame đã render hoặc người dùng đọc được; visual gate riêng.

### 5.2. ST_GroupSnapshot

GroupId:Name; Heading:Text; Epoch/Revision:Int; Phase:EPairPhase; HasProgress:Bool; LeftVisited/RightVisited:Bool; LeftTitle/RightTitle:Text; LastAction/Reason:Name; LastAuditGameTime:Float; CleanupConfirmed:Bool.

HasProgress chỉ true khi Ready/Complete và state đã audit. Fault/Stopped xuất false và hai cờ false cho view, không trình bày như một nhóm khỏe chưa đọc. Giữ report cũ trong log nếu cần, không giữ cờ cũ trên UI như hiện hành.

### 5.3. Biến Pair

Instance Editable: GroupId mặc định None; Heading/LeftTitle/LeftBody/RightTitle/RightBody. Các reference panel không hiện ở Details.

```text
Phase=Cold
DeskOwner=None : BP_PairDesk
DeskSession=0
Epoch=0
Revision=0
LeftRef=None, RightRef=None : BP_ExhibitPanel
VisitedLeft=false, VisitedRight=false
Busy=false
LastAction=None
Reason=NOT_STARTED
LastAuditGameTime=-1
CleanupConfirmed=false
```

Pair BeginPlay không mở phiên, không tìm Desk, không gọi con. Construction Script không sửa runtime state.

Panel có OwnerGroup:BP_ExhibitPair, BoundGroupId:Name, BoundEpoch:Int, BoundSlot:EPanelSlot, AppliedRevision:Int, Configured/Ending/Visited:Bool. Mặc định owner None, số0, Configured=false, Ending=false. Panel BeginPlay **không reset**; mặc định TextRender là “Chưa mở”, rỗng, “Chưa cấu hình”.

### 5.4. Bất biến

1. Hai CAC cố định, hai Actor con khác nhau.
2. Pair chỉ nhận mutation từ DeskOwner/DeskSession đã chốt.
3. Chỉ Pair ghi cờ đã đọc và Phase Complete.
4. Panel chỉ nhận đúng parent, slot, epoch và revision mới.
5. Epoch đổi khi reset; Revision tăng trong epoch.
6. ApplyPair và hàm panel không Delay, latent, timer hoặc callback gọi ngược.
7. Lỗi trình bày/readback không được commit thành công.
8. Fault không tự chữa cấu trúc bằng Reset.
9. Panel không nhận input và không giữ Desk/PC/HUD.
10. Desk không Set cờ hoặc text của panel trực tiếp.

Guard là hợp đồng đúng đắn của project, không phải chống mã độc. Caller parameter vẫn có thể bị nối sai; phải audit các nơi gọi.

## 6. BP_ExhibitPanel: API nhỏ, không tự quyết định tiến độ

### 6.1. CheckParentAndSlot

Tạo hàm có exec, input Caller:BP_ExhibitPair và Slot:EPanelSlot; outputs Accepted:Bool, Reason:Name. Không làm pure vì ta muốn nhìn rõ thứ tự guard.

1. Đặt Accepted=false, Reason=INVALID_PARENT.
2. Is Valid self và Ending=false; kiểm ba TextRender valid.
3. Is Valid Caller rồi Get Parent Actor trên self phải bằng Caller.
4. Gọi Caller.IsActorAtSlot(self,Slot); hàm chỉ so CAC, không gọi Configure ngược.
5. Pass thì Accepted=true, Reason=OK.

[AActor API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5) liệt kê GetParentActor/GetParentComponent cho trường hợp Child Actor. Không suy parent bằng tên hoặc GetOwner.

IsActorAtSlot trong Pair: Switch on EPanelSlot → IsValid CAC tương ứng → GetChildActor → so Actor input. Không mutation, không đọc tiến độ. Trước mỗi getter trên reference phải có Branch IsValid riêng; không dựa biểu thức AND lớn để tránh dereference invalid.

### 6.2. ConfigurePanel

Inputs: Caller, NewGroupId, NewEpoch, NewSlot, NewTitle, NewBody. Outputs: Accepted, Reason.

```text
ConfigurePanel
  Accepted=false
  CheckParentAndSlot(Caller, NewSlot)
  reject nếu parent/slot sai hoặc Ending
  reject nếu NewGroupId=None hoặc NewEpoch<=0
  reject nếu Title/Body rỗng sau TextToString + Trim
  nếu Configured: return ALREADY_CONFIGURED, không đổi gì
  OwnerGroup=Caller
  BoundGroupId=NewGroupId
  BoundEpoch=NewEpoch
  BoundSlot=NewSlot
  AppliedRevision=0
  Visited=false
  PanelTitle.SetText(NewTitle)
  PanelBody.SetText(NewBody)
  PanelState.SetText("Chưa đọc")
  Configured=true
  Accepted=true, Reason=OK
```

AppliedRevision0 nghĩa mới cấu hình, chưa nhận snapshot. Không Configure mỗi Tick. Nếu SetText không có bool thì không bịa pin thành công: kiểm component trước, readback sau.

Không cho Configure lần hai khi đang bound. Reset phải Release cấu hình cũ rồi Configure epoch mới. Điều này tách thay cấu hình với cập nhật hiển thị.

Nội dung giữ trong TextRender và có thể giữ thêm ExpectedTitle/Body nội bộ nếu tiện debug, nhưng GetPanelReadback bắt buộc đọc component. Bản sao Expected không được đưa vào DisplayTitle để che một lần SetText sai target.

### 6.3. PresentPanel

Inputs Caller, ExpectedEpoch, NewRevision, bVisited, ExpectedSlot; outputs Accepted/Reason.

- Configured=true và Ending=false.
- CheckParentAndSlot đúng; Caller==OwnerGroup.
- ExpectedEpoch==BoundEpoch; ExpectedSlot==BoundSlot.
- NewRevision>AppliedRevision và >0.
- Ba TextRender còn valid.
- Set PanelState theo bVisited: “Đã đọc” hoặc “Chưa đọc”.
- Visited=bVisited; AppliedRevision=NewRevision; Accepted=true/OK.

Present không đổi Title/Body; Configure đã chốt. Epoch sai là WRONG_EPOCH; owner sai WRONG_OWNER; revision cũ hoặc bằng là STALE_REVISION. Đường bị từ chối không thay text, cờ hoặc revision.

Không dùng >= để cho cùng mã revision hai payload khác nhau. Fixture không cần resend idempotent; mỗi Present thuộc một ApplyPair mới.

### 6.4. GetPanelReadback và ReadNeutralView

GetPanelReadback trả struct mới, không side effect:

1. Mặc định Configured=false, Visited=false, Reason=NOT_CONFIGURED.
2. Nếu Ending/chưa Configured: giữ trung tính.
3. Nếu Configured: kiểm OwnerGroup và CheckParentAndSlot.
4. Pass thì điền bound fields/revision/Visited, Get Text ba component, Reason=OK.
5. Fail thì không trả Configured=true từ biến cũ.

Tạo ReadNeutralView outputs ComponentsValid:Bool; Title/Body/State:Text; IsConfigured:Bool. Hàm chỉ đọc ba component sau IsValid, không đòi owner còn valid. Dùng đối chiếu sau Release: title “Tạm dừng”, body rỗng, state “Không hoạt động”, IsConfigured=false.

Hai getter có mục đích khác: một xác nhận snapshot đang hoạt động, một kiểm phần trình bày đã đóng. Không dùng NOT_CONFIGURED như bằng chứng chữ đã được xóa.


Ở đây “Get Text” là getter của property Text (BlueprintReadOnly), không phải một hàm tự tạo: [UTextRenderComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UTextRenderComponent?application_version=5.5).

### 6.5. ReleasePanel

Inputs Caller, ExpectedEpoch. Nếu Configured=false và OwnerGroup=None, trả ALREADY_RELEASED với ReadNeutralView; không ghi cấu hình mới.

Khi còn bound, cần Caller==OwnerGroup, epoch khớp, parent đúng và Caller valid. Không đòi Pair đang Ready: Fault vẫn được dọn phần mình sở hữu.

```text
Configured=false                    // đóng Present trước
Visited=false
thử SetText neutral trên từng component còn valid
OwnerGroup=None
BoundGroupId=None
BoundEpoch=0
AppliedRevision=0
return RELEASED nếu đủ component, ngược lại COMPONENT_MISSING
```

Nếu component mất, vẫn đóng biến nhưng không tuyên bố view đã clear. EndPlay đặt Ending=true, đóng Configured, xóa reference và thử trung tính phần còn valid; không gọi Desk, không Destroy parent.

Panel không tự Destroy Actor. CAC giữ vòng đời phần con. Không chờ garbage collection để thay cleanup ứng dụng.

## 7. BP_ExhibitPair: mở một phiên có identity

### 7.1. ValidateSource và ResolveSlots

Đây là hàm do người học tạo, outputs Accepted/Reason/CandidateLeft/CandidateRight. Kiểm:

- GroupId khác None; mọi Text không rỗng sau trim.
- Actor scale gần (1,1,1), sai số từng trục 0.001.
- Hai CAC và hai TextRender của Pair valid.
- Child Actor hai CAC valid, cast thành Panel, khác nhau.
- GetParentActor từng con bằng self, IsActorAtSlot đúng.
- Relative transform CAC theo bảng 4.2: location sai số0.1uu, rotation0.1độ, scale0.001.
- Asset/component tree/collision đã audit theo revision.

Chưa lưu Candidate vào LeftRef/RightRef trước khi cả cặp hợp lệ. Không tự sửa transform để làm kiểm tra pass.

Một runtime helper không tự chứng minh mọi property/graph trong asset. Những cờ không có getter Blueprint thuận tiện là phần audit Editor có hồ sơ. Desk có SourceAuditConfirmed và SourceRevision, nhưng cờ true không thay tài liệu đối chiếu.

ResolveCurrentIdentities chỉ kiểm cặp runtime sau Start, không dùng nó như bước tạo lại con. Branch theo thứ tự trước getter, không thử Cast None rồi tiếp tục theo pin exec không phù hợp.

### 7.2. StartGroup

Inputs CallerDesk, Session; outputs Started:Bool và Reason:Name.

1. Started=false; reject nếu Phase!=Cold, Busy, CallerDesk invalid hoặc Session<=0.
2. ValidateSource. Fail thì Phase=Fault, GroupStatus “Lỗi cấu hình”, reason gốc; chưa có một nhóm hoạt động.
3. Busy=true; lưu DeskOwner/DeskSession, LeftRef/RightRef. Epoch=1, Revision=0, hai cờ=false.
4. Configure trái theo dữ liệu Left, phải theo Right; lưu output riêng, không ghi đè result trái bằng result phải.
5. Một Configure fail → EnterFault(CONFIGURE_FAILED), Started=false.
6. Cả hai pass → ApplyPair(false,false,1).
7. Apply pass → GroupTitle.SetText(Heading), Phase=Ready, LastAction=START, Reason=OK, Started=true.
8. Busy=false tại điểm ra chung, dù thành công hay lỗi.

ApplyPair nội bộ không kiểm Busy: Start đã giữ nó. Chỉ API public giữ guard Busy. Giới hạn access của helper khi Blueprint hỗ trợ và audit không có caller ngoài gọi tắt.

GroupTitle cần được Set trước readback audit toàn group lần đầu; ApplyPair chỉ audit panel, còn AuditPanelState sau Start kiểm cả title/status. Không tạo vòng gọi ApplyPair→AuditGroup→EnterFault ngoài ý muốn.

Nếu A mở được nhưng B fail, Desk Stop A và đóng lab. Đầu vào baseline yêu cầu đủ hai group; không chạy nửa lab mà nói mọi điều kiện setup đạt.

### 7.3. Vì sao lưu identity con đã chấp nhận?

Sau Start, kiểm lặp:

```text
LeftRef/RightRef đều valid và khác nhau
CAC_Left.GetChildActor() == LeftRef
CAC_Right.GetChildActor() == RightRef
LeftRef.GetParentActor() == self
RightRef.GetParentActor() == self
```

Child mới có thể cùng class, parent và chữ mà vẫn là object khác. Báo CHILD_IDENTITY_CHANGED, không tự nhận thay thế rồi giữ tiến độ. Không tìm Get All Actors Of Class và lấy phần tử0; lab có bốn panel cùng class.

Đừng biến reference runtime thành Instance Editable để “chọn lại cho đúng” trong lúc chạy. Nếu dùng harness phá state khi kiểm thử, tách bản debug và gỡ trước bàn giao baseline.

## 8. ApplyPair: candidate trước, commit sau

### 8.1. Vấn đề cập nhật một phần

Nếu đặt VisitedLeft=true rồi mới trình bày, panel phải có thể lỗi nhưng HUD vẫn báo Complete. Vì vậy tạo NewLeft/NewRight trong local, gửi cả cặp và readback trước commit.

Gửi lại cả hai panel cho một action có chi phí, nhưng fixture hai slot dễ kiểm nhất quán. Không coi đây là chiến lược tối ưu cho hàng nghìn phần tử.

### 8.2. Recipe nội bộ

Inputs NewLeftVisited, NewRightVisited, CandidateRevision; outputs Applied/Reason. Chỉ gọi từ Start/Read/Reset đã giữ Busy.

```text
Applied=false
ResolveCurrentIdentities -> fail: EnterFault, return false
CandidateRevision phải = Revision+1, thuộc 1..1000000
LResult=LeftRef.PresentPanel(self,Epoch,CandidateRevision,NewLeftVisited,Left)
RResult=RightRef.PresentPanel(self,Epoch,CandidateRevision,NewRightVisited,Right)
một Result false -> EnterFault(PRESENT_FAILED), return false
L=LeftRef.GetPanelReadback()
R=RightRef.GetPanelReadback()
kiểm Configured/Reason/GroupId/Epoch/Slot/AppliedRevision đúng
kiểm Visited và State text đúng candidate từng bảng
kiểm Title/Body bằng cấu hình instance
mismatch -> EnterFault(PRESENTATION_READBACK_MISMATCH), return false
VisitedLeft=NewLeftVisited
VisitedRight=NewRightVisited
Revision=CandidateRevision
GroupStatus.SetText("Hoàn thành 2/2" nếu đủ, ngược lại "Đã đọc n/2")
LastAuditGameTime=GetGameTimeInSeconds
Applied=true, Reason=OK
```

So Text trong fixture bằng Text To String rồi Equal String phân biệt hoa-thường, cùng culture trong một phiên. Đây không là localization hoàn chỉnh. Muốn đổi locale runtime cần định danh nội dung và contract refresh riêng.

Snapshot đọc từ component đúng không chứng minh font/camera/visibility đúng. Không bỏ visual gate chỉ vì text match.

### 8.3. EnterFault

EnterFault(FaultReason):

1. Nếu Stopped thì không mở lại.
2. Phase=Fault, Reason=FaultReason; snapshot HasProgress=false.
3. GroupStatus “Tạm dừng — cần kiểm cấu hình”.
4. Release từng con còn valid của đúng owner/epoch.
5. ReadNeutralView từng con; CleanupConfirmed=true chỉ nếu cả hai đủ bằng chứng neutral.
6. Một con mất → CleanupConfirmed=false, không suy từ “không còn nhìn thấy” thành readback.
7. VisitedLeft/Right=false cho dữ liệu hiện hành; không tăng Revision như action thành công.

Report cũ giữ trong log, không dùng trên UI như hiện hành. Fault không Configure/Spawn chữa lỗi. Hàm public phải hạ Busy ở đường ra; EnterFault không biến lỗi thành một mutation thành công.

Nếu cả hai panel đã nhận nhưng readback title sai, vẫn Fault. Việc state logic chưa commit không thu hồi được mọi frame từng được vẽ. Đó là lý do không gọi quy trình “atomic”.

## 9. API mutation: một cổng, một nhóm

### 9.1. CheckCaller

Inputs CallerDesk, Session; outputs Accepted/Reason.

- DeskOwner valid; CallerDesk==DeskOwner; Session==DeskSession>0.
- Phase Ready hoặc Complete, Busy=false.
- ResolveCurrentIdentities pass.
- AuditPanelState khớp state hiện hành, xem mục 10.

Caller sai trả REJECT_WRONG_CALLER, không làm một group khỏe Fault. Lỗi cấu trúc/readback là lỗi của group: EnterFault và return reason. Fault/Stopped trả REJECT_INACTIVE, không tự khởi động.

Không ghi reason từ một input sai lên nguyên nhân terminal đã lưu. API trả ActionReason riêng với Snapshot, trong khi Snapshot.Reason mô tả state. Đây là hai lớp kết quả, không một biến LastError dùng cho mọi việc.

### 9.2. RequestRead

Inputs CallerDesk/Session/Slot; outputs Accepted, ActionReason, Snapshot.

1. CheckCaller, Accepted=false mặc định.
2. NewLeft=VisitedLeft, NewRight=VisitedRight.
3. Slot đã true → ALREADY_READ, không đổi Revision hoặc LastAction đã nhận.
4. Đổi đúng candidate slot thành true.
5. Busy=true; ApplyPair(candidate,Revision+1).
6. Pass → Phase=Complete nếu đủ, ngược lại Ready; LastAction theo slot; Accepted=true/OK.
7. Busy=false ở đường chung; Snapshot mới từ ReadGroupSnapshot.

Luật không đòi trái trước phải. Đọc phải rồi trái hợp lệ. Complete nhận đọc lặp trả ALREADY_READ, không phát “hoàn thành lần nữa”.

### 9.3. RequestReset

Inputs CallerDesk/Session; outputs Accepted, ActionReason, Snapshot. Sau CheckCaller, Busy=true. Epoch chỉ 1..1,000,000; tới giới hạn thì Fault(COUNTER_LIMIT), không wrap.

Reset cùng hai panel khỏe, không đổi CAC class, không spawn Actor mới:

```text
ReleasePanel(self,Epoch) trái và phải
ReadNeutralView cả hai phải xác nhận đóng
lỗi -> EnterFault(RESET_RELEASE_FAILED)
Epoch=Epoch+1
Revision=0
VisitedLeft/Right=false
ConfigurePanel hai con với Epoch mới, nội dung giữ nguyên
lỗi -> EnterFault(RESET_CONFIGURE_FAILED)
ApplyPair(false,false,1)
pass -> Phase=Ready, LastAction=RESET, Accepted=true
Busy=false tại mọi đường kết thúc
```

Guard Revision từng action thuộc0..1,000,000, candidate không vượt giới hạn. Bình thường epoch chỉ có r1 lúc start, r2/r3 hai lần đọc; vẫn ghi guard để không dựa “chắc không overflow”.

Reset một group 0/2 cũng tạo epoch mới theo policy. UI nói “Đã đặt lại lượt”, không phạt. Có thể chọn NO_CHANGE trong sản phẩm khác, nhưng phải sửa contract và oracle.

Đặc biệt, Reset không chữa child identity đổi hoặc component mất. Những trạng thái ấy đã Fault và bị CheckCaller chặn. Recovery cấu trúc là thiết kế khác, không giấu trong nút progress reset.

### 9.4. StopGroup và CloseLocal

StopGroup(CallerDesk,Session) cần caller/session khớp, không cần Ready. Nếu Stopped trả ALREADY_STOPPED. Đặt Phase=Stopped trước, Busy=true khi dọn, thu hồi progress, status “Đã đóng”; Release/read neutral từng con còn valid; xóa DeskOwner/DeskSession; Busy=false; terminal report giữ reason.

EndPlay dùng CloseLocal nội bộ, không đòi Desk còn sống và không gọi ngược Desk. Không Destroy panel trực tiếp, không Destroy PC/Desk và không tìm toàn world để xóa.

## 10. Audit: nhất quán dữ liệu khác nhìn thấy trên màn hình

### 10.1. AuditPanelState

Helper chỉ đọc, outputs Healthy/Reason:

- Phase Ready/Complete.
- Identity/parent/slot cặp con còn đúng.
- Readback hai panel Configured=true, Reason=OK.
- GroupId/Epoch/AppliedRevision/Slot đúng state Pair.
- Title/Body bằng cấu hình, Visited/State text bằng cờ.
- Phase Complete tương đương cả hai true; Ready là chưa đủ.
- GroupTitle/GroupStatus Get Text khớp Heading và số lượng.

Nếu một getter không có dữ liệu, báo reason chứ không dùng giá trị zero mặc định. HasProgress=false không phải “0/2 khỏe”.

Đây không kiểm camera thấy chữ. Component Hidden In Game có thể giữ text đúng; nghiệm thu visual riêng. Nếu muốn runtime visibility guard, phải thêm field và oracle cụ thể, không nói audit hiện tại đã làm.

### 10.2. AuditGroup

Inputs CallerDesk/Session, outputs Healthy/Snapshot. Caller sai không mutation. Inactive trả snapshot inactive, không cố Release lặp mãi. Busy trả AUDIT_BUSY và không Fault; fixture không latent trong mutation nên không có hàng chờ công việc ngầm.

AuditPanelState pass → LastAuditGameTime lấy game time thật; fail → EnterFault(reason). ReadGroupSnapshot chỉ copy, không pure getter có side effect dọn object.

Khi startup chưa đủ hai group, cả lab SetupError. Sau khi đã Running, một group runtime Fault không làm group kia mất quyền; Desk vẫn route tới group khỏe. Hai policy khác nhau phải có ca độc lập.

### 10.3. ReadGroupSnapshot

Tạo struct mới; HasProgress chỉ true ở Ready/Complete có dữ liệu đã chấp nhận. Cờ Visited chỉ có nghĩa khi true. Snapshot inactive có placeholder tiến độ, GroupId/Heading nguồn vẫn để giải thích group nào lỗi.

LastAuditGameTime là mốc đã audit, không tự thay thành Now khi copy. HUD không gọi dữ liệu “vừa kiểm” nếu chỉ copy snapshot cũ. Trước mỗi mutation CheckCaller audit đồng bộ; khi không input, phát hiện lỗi phụ thuộc pulse timer thực sự chạy.

Tách ActionReason với Snapshot.Reason. ALREADY_READ là lệnh không tạo thay đổi, không chứng minh group lỗi. CHILD_IDENTITY_CHANGED là lỗi group, không được che bởi action từ chối tới sau.

## 11. BP_PairDesk và BP_PairPC: một nơi route input

### 11.1. Schema và giới hạn

Desk Instance Editable: GroupA/B:BP_ExhibitPair; ExpectedIdA/B:Name; CameraRef:CameraActor; SourceAuditConfirmed=false; SourceRevision:Text.

Runtime: DeskState enum Cold/Opening/Running/Stopped/SetupError; Session=0; SelectedIndex=0; Closing=false; InitialTimer/AuditTimer:TimerHandle; PCRef:BP_PairPC; HUDRef:WBP_PairHUD; PreviousViewTarget:Actor; ActionSerial/PulseCount=0; StartGameTime=-1; LastActionReason=NOT_STARTED.

Phiên lab tối đa **180 giây game time** hoặc **800 audit pulses**, sau đó Stop SESSION_LIMIT/PULSE_LIMIT. Đây là biên của bài, không benchmark. Pause world có thể dừng timer/game time, không hứa180 giây đồng hồ thực.

### 11.2. OpenLab

BeginPlay Desk đặt timer một lần0.1 giây gọi OpenLab, lưu InitialTimer; không EnableInput trên Desk. Chờ0.1 không chứng minh mọi object sẵn sàng; không retry tự động.

1. DeskState Cold, chưa Closing; AuditConfirmed và SourceRevision không rỗng.
2. GroupA/B valid/khác nhau, CameraRef valid; hai expected ID khác None/khác nhau và khớp GroupId từng group.
3. GetPlayerController0, cast BP_PairPC local, chưa bind Desk khác.
4. Session=1, Opening; A.StartGroup rồi B nếu A pass.
5. Một group lỗi: Stop cả group đã mở hoặc đã nhận owner/session khi Start được thử; SetupError giữ reason gốc/cleanup.
6. CreateWidget HUD, OwningPlayer=PCRef; lưu/AddToViewport. Lỗi thì dọn phần đã mở.
7. PC.BindDesk(self,Session); lỗi thì remove widget mình tạo, Stop groups, SetupError.
8. Lưu PreviousViewTarget rồi SetViewTargetWithBlend CameraRef, blend0.
9. SelectedIndex=0, StartGameTime=GetGameTimeInSeconds, Running.
10. AuditPulseAndPublish một lần; còn Running mới tạo AuditTimer0.25 giây lặp.

FailOpen(reason) đặt hàng rào, clear handle, stop group đã mở, unbind đúng mình nếu đã bind, remove HUD mình tạo, SetupError. Không Destroy Actor do level sở hữu. Lưu result riêng từng bước, không ghi đè lỗi đầu bằng lỗi cleanup.

[Set Timer by Event, UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_SetTimerDelegate?application_version=5.5) là tham chiếu handle/nhịp lặp. Lưu ReturnValue đúng biến, không tạo timer mỗi action hoặc ClearAllTimers lên object ngoài.

### 11.3. PC và input

PC có DeskRef:BP_PairDesk, BoundSession:Int, Closing:Bool. BindDesk chỉ nhận khi DeskRef None, chưa Closing, NewDesk valid/Session>0; lưu, không gọi OpenLab ngược. UnbindDesk chỉ xóa khi expected identity/session khớp. PC EndPlay đóng/xóa ref, không Destroy Desk.

EventGraph chỉ **Pressed**, IsValid DeskRef trước mỗi lời gọi:

| Phím | Lời gọi |
|---|---|
| 1/2 | SelectGroup(self,BoundSession,0/1) |
| J/K | SendRead(self,BoundSession,Left/Right) |
| R | SendReset(self,BoundSession) |
| X | StopLab(self,BoundSession) |

Nếu dùng EnhancedInput, tạo action tương đương và một Started/action; không nối thêm key path thứ hai. GameMode chọn BP_PairPC, DefaultPawnClass=None, WorldSettings map override đúng. PC dùng GameOnly, cursor=false; HUD chỉ chữ, không giành focus.

### 11.4. CheckDeskCaller và SelectGroup

Guard Running/chưa Closing, CallerPC==PCRef valid, Session khớp, PCRef.DeskRef==self/BoundSession khớp. ActionSerial0..1,000,000; chạm giới hạn thì CloseLabInternal(COUNTER_LIMIT), không wrap.

Caller/schema hợp lệ được cấp serial kể cả group từ chối ALREADY_READ; serial Desk khác revision group. Caller sai không đổi selected/progress.

SelectGroup chỉ index0/1, resolve bằng Branch, không tên. Group missing trả GROUP_MISSING không dereference. Group valid → AuditGroup; HasProgress=true mới đổi SelectedIndex. Select group inactive bị từ chối, giữ lựa chọn cũ và reason riêng.

Nếu group đang chọn mất, giữ index nhưng SelectedAvailable=false, view placeholder; người dùng chọn group khỏe. Không tự chuyển để che input. Snapshot A/B luôn gắn đúng expected ID, không dùng snapshot B trên nhãn A.

### 11.5. SendRead/SendReset

Sau guard, resolve group, tăng serial, chụp Before nếu valid. Gọi RequestRead hoặc Reset đúng một lần, lấy Accepted/ActionReason/After, ghi report rồi AuditPulseAndPublish.

```text
SendRead
  CheckDeskCaller -> fail:return
  ResolveSelected -> invalid:GROUP_MISSING + placeholder;return
  Before=ReadGroupSnapshot
  RequestRead(self,Session,Slot) -> Accepted,ActionReason,After
  lưu serial + report
  AuditPulseAndPublish
```

Desk không Set cờ hoặc ConfigurePanel/SetText world. Snapshot Complete không thay Accepted: lệnh lặp có thể từ chối dù group Complete. Lỗi audit xảy ra sau report phải ghi sự kiện mới, không sửa ngược kết quả action trước.

### 11.6. AuditPulseAndPublish

Đầu event kiểm Running/chưa Closing. Tăng PulseCount, quá800 thì stop; game time-StartGameTime>=180 thì stop. Time không hợp lệ/âm thì TIME_INVALID.

Mỗi group valid → AuditGroup; missing → snapshot inactive mã expected/GROUP_MISSING. Fault đã dọn không Release lại mãi. Log khi Phase/Reason/Epoch/Revision đổi, không in bốn lần/giây cho state yên. PublishHUD gửi toàn bộ snapshots.

Audit từ action cũng tính pulse, không phải số frame/substep. Mất HUD runtime → CloseLabInternal(HUD_LOST), không CreateWidget retry vô hạn. Sau setup, một group lỗi vẫn cho group kia hoạt động; UI không biến missing thành0/2.

## 12. HUD và cleanup có quyền sở hữu

### 12.1. WBP_PairHUD

Tạo Canvas/VerticalBox, các TextBlock là biến: LabStateText, SelectedText, AProgressText, BProgressText, SelectedLeftText, SelectedRightText, ActionText, HelpText.

ApplyDeskView nhận struct chứa DeskState, SelectedIndex/Available, snapshot A/B, ActionSerial/Reason. Không Actor reference.

Mọi lần Apply phải SetText **tất cả trường**, kể cả placeholder:

| State | Nội dung |
|---|---|
| Selected khỏe | “Đang chọn PAIR_A — lượt e, bản r” |
| Group khỏe | “PAIR_A: n/2 — Ready/Complete” |
| Group inactive | “PAIR_A: không khả dụng — Reason” |
| Không selected khỏe | Hai nội dung chọn là “Không có nội dung hiện hành” |
| Action | “#serial — kết quả của lệnh” |
| Stop/SetupError | State/reason đóng, phần tiến độ neutral |

HasProgress=false không tính n=0 rồi ghi0/2. Màu chỉ bổ sung, mọi trạng thái có chữ. HelpText luôn có phím1/2/J/K/R/X. Font hỗ trợ tiếng Việt; cỡ/chia dòng kiểm trên viewport thực, không tự nhận hỗ trợ mọi thiết bị hoặc screen reader.

Widget không bind Text mỗi Tick tới Actor. Nó chỉ trình bày snapshot; không tự gọi group hay giữ nguồn luật. Nếu cần button sau này, phải thêm routing/focus contract và kiểm click lặp, không chỉ thêm widget rồi bỏ guard.

### 12.2. StopLab và CloseLabInternal

StopLab public kiểm caller/session đúng nhưng cho ALREADY_STOPPED khi đã đóng, không cố reopen. CloseLabInternal dùng cho giới hạn phiên, lỗi HUD và EndPlay, không đòi PC còn sống.

Thứ tự:

1. Closing=true, DeskState=Stopped trước.
2. Clear and Invalidate Timer by Handle cho InitialTimer/AuditTimer.
3. StopGroup từng group valid của đúng Session; lưu cleanup thực.
4. PC còn valid → UnbindDesk(self,Session).
5. Chỉ trả PreviousViewTarget nếu camera đang do lab giữ, CurrentViewTarget==CameraRef và previous còn valid. Không cướp view một hệ khác đã nhận.
6. HUD còn valid → Apply neutral một lần khi phù hợp, Remove from Parent, xóa ref.
7. Xóa PCRef/PreviousViewTarget, giữ terminal report; không Destroy group level sở hữu.
8. Callback/input muộn thấy Closing thì return.

[Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6) hỗ trợ đặt cleanup ở EndPlay thay vì chỉ đường nút X. Group/panel có thể EndPlay trước Desk; mọi nhánh phải chấp nhận object thiếu.

“Không Accessed None từ cleanup” là tiêu chí có thể kiểm. “Mọi bảng đã vẽ neutral trước khi world tắt” có thể không quan sát được. Giữ CleanupConfirmed=false nếu thiếu readback, không nâng suy đoán thành bằng chứng.

## 13. Dựng lại và lần theo một phiên

Tạo enum/struct → Panel/component/API → Pair/hai CAC/layout → helper và API Pair → HUD → Desk/PC/GameMode → map/references. Tạo khung IsActorAtSlot trước để Panel gọi được, compile lại khi kiểu tham chiếu vòng cần cập nhật. Không bỏ guard vì Blueprint kia chưa compile. Audit nguồn/revision rồi mới bật SourceAuditConfirmed.

Chuỗi dưới là Expected, **không phải log đã chạy**:

| Thao tác | A | B |
|---|---|---|
| OpenLab | e1/r1,0/2 | e1/r1,0/2 |
| A:J | e1/r2,trái=true | Không đổi |
| A:J lặp | Không đổi,ALREADY_READ | Không đổi |
| A:K | e1/r3,Complete | Không đổi |
| B:K | Không đổi | e1/r2,phải=true |
| B:R | Không đổi | e2/r1,0/2 |
| X | Stopped,inactive | Stopped,inactive |

Epoch bằng nhau giữa A/B không là token toàn world: object/caller/GroupId còn tham gia identity.

Report qua Print String bật Print to Log cho action/transition, gồm engine/build/map/revision, DeskSession/ActionSerial/action, selected expected/actual ID, Before/After phase-HasProgress-epoch-revision-cờ, Accepted/ActionReason, hai panel readbacks, identity check và CleanupConfirmed. Không dùng DisplayName/pointer làm khóa bền qua phiên. Tính tay ghi CALCULATED_EXAMPLE; chưa chạy giữ NOT RUN.

## 14. Nghiệm thu khả năng tái sử dụng

Mỗi ca baseline mới, trừ chuỗi được nêu rõ. Mọi hàng ban đầu **NOT RUN**.

| Mã | Setup/thao tác | Expected |
|---|---|---|
| P01 | Baseline OpenLab | Hai Ready e1/r1; bốn panel đúng parent/slot/nội dung |
| P02 | A:J rồi A:K | A Complete e1/r3; B không đổi state/text |
| P03 | B:K rồi B:J | Thứ tự phải-trái hợp lệ; A không đổi |
| P04 | A:J hai lần | Lần2 ALREADY_READ; không tăng revision |
| P05 | A Complete, reset B | A giữ; B e2/r1,0/2 |
| P06 | Đổi riêng LeftBody B trước phiên | Chỉ bảng B trái đổi, có revision biến thể |
| P07 | Quay B yaw90 trong Editor, chỉnh camera phù hợp | Local layout/hành vi/slot không đổi |
| P08 | GroupId B=PAIR_A, expected B vẫn PAIR_B | SetupError trước input |
| P09 | GroupB ref bằng GroupA | SetupError, không Start cùng group hai lần |
| P10 | CAC_Right class trống ở bản test | Setup fail, phần đã Configure được dọn có report |
| P11 | Debug thay LeftRef A bằng panel ngoài level | Identity fail, không nhận object ngoài |
| P12 | Debug hủy child trái A | A Fault khi action/audit; B còn khỏe |
| P13 | Present panel A bằng caller Pair B | Owner/parent reject, A không đổi |
| P14 | Reset A rồi thử Present epoch cũ | WRONG_EPOCH, không hồi nội dung cũ |
| P15 | Present revision bằng revision đã nhận | STALE_REVISION, payload không đổi |
| P16 | Sửa PanelState text không qua API | Audit mismatch, Fault/inactive |
| P17 | Giấu PanelBody nhưng giữ Text | Data có thể pass; visual gate không được pass từ getter |
| P18 | Mất HUD runtime | Desk đóng, clear timer/unbind/dọn đúng owner |
| P19 | X rồi J/R/callback audit muộn | Không mutation/recreate HUD sau Closing |
| P20 | EndPlay khi A Fault | Cleanup không Accessed None, giới hạn neutral được ghi |
| P21 | Chờ hết180 giây game time | Stop SESSION_LIMIT, không có pulse tiếp tục công bố |
| P22 | Input dày vượt800 helper pulses | Stop PULSE_LIMIT có report, không wrap/loop vô hạn |

Harness P11–P16 là graph debug tạm trong bản thực hành riêng, mỗi ca một world/revision. Không làm runtime fields Editable trong asset baseline chỉ để dễ phá. Gỡ harness trước bàn giao.

P12 không đoán engine luôn không tự tạo con khác. Nếu phiên bản tạo replacement, tiêu chí vẫn là identity thay phải bị phát hiện, không thầm nhận tiến độ.

### 14.1. Bốn cổng bằng chứng

- **Asset:** class/component/config đúng revision.
- **Logic:** đường exec và tính tay phù hợp bất biến.
- **Runtime dữ liệu:** report thật cho action/readback/guard.
- **Trình bày:** đọc được hai bảng/HUD ở camera và viewport đã ghi.

Ảnh hai cụm không chứng minh isolation; log đúng không thay visual gate. P07 cần kiểm local layout và camera riêng: quay cụm có thể làm camera cũ nhìn mặt sau.

## 15. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả | Cách sửa/đối chiếu |
|---|---|---|
| B đổi A | Ref ngoài hoặc state chung ghi cùng object, làm một instance sửa tiến độ/nội dung của instance khác | Lần từ CAC B tới child/parent/slot; giữ state tại Pair instance, đối chiếu cả P02 và P03 |
| Dời parent, bảng đứng yên | Bảng ở ngoài hierarchy hoặc chép bố cục bằng world transform nên cấu trúc và hình ảnh tách nhau | Audit tree/local transform rồi kiểm instance xoay; không dùng Tick bù vị trí để che reference sai |
| Group Editor được coi là reusable behavior | Nhầm công cụ chọn với asset có API/state; nhân bản hình không bảo đảm có cùng luật và reset | Đặt instance mới từ class, kiểm API/isolation; dùng Group chỉ cho nhu cầu biên tập |
| Cast CAC fail | Component bị coi là Actor nên lời gọi tới bảng không có target hợp lệ | Get Child Actor, Branch IsValid rồi cast Actor; giữ lỗi setup thay vì bỏ qua bảng thiếu |
| Trái nhận chữ phải | Dùng thứ tự tìm toàn world thay slot làm nội dung gắn sai bảng dù class đều đúng | Map CAC cố định, kiểm IsActorAtSlot và bound slot; đối chiếu P01 trước khi xét tiến độ |
| Startup mất config | BeginPlay con reset sau Configure, khiến state Pair và readback panel không còn cùng đầu vào | Bỏ reset ngầm; StartGroup cấu hình/readback tường minh, ghi lỗi nguồn thay vì thêm Delay retry |
| Reset B cũng đổi A | State ở Desk dùng chung hoặc sửa class source thay instance, phá ranh giới reset | Giữ cờ/epoch ở từng Pair; dùng P05 kiểm A giữ nguyên và B tạo epoch mới |
| Complete nhưng bảng phải cũ | Commit trước khi đủ Present/readback khiến luật báo đạt dù một phần trình bày chưa nhận | Tạo candidate trước, chỉ commit khi cả hai readback đúng; lỗi thì Fault với kết quả từng phần |
| Cùng revision hai payload | Guard dùng >= cho phép ghi lại snapshot cùng số nhưng dữ liệu khác, mất thứ tự bản công bố | Dùng > theo contract, kiểm P15 từ chối mà không mutation; không tự thêm resend policy |
| Tự nhận con replacement | Chỉ so class/parent và bỏ accepted identity, khiến state cũ được gán sang object mới | Báo CHILD_IDENTITY_CHANGED, không tự chữa; thiết kế recovery riêng nếu sản phẩm thực sự cần |
| Fault hiện 0/2 | Bỏ HasProgress làm false của dữ liệu inactive bị hiểu là nhóm khỏe chưa đọc | Dùng placeholder “không khả dụng” kèm reason; phân biệt rõ với Ready có 0/2 |
| Một phím hai report | Pressed/Released cùng nối hoặc hai hệ input hoạt động, khiến một ý định thành hai request | Chọn một entrypoint; kiểm ActionSerial/Accepted và ALREADY_READ, không xóa report lặp để che lỗi |
| Timer còn sau đóng | Cleanup chỉ ở X hoặc mất handle, nên callback tiếp tục công bố sau khi hết quyền | Đặt Closing trước, clear đúng handle rồi unbind/remove; kiểm EndPlay và input/callback muộn |
| Text đúng được coi là nhìn thấy | Getter dữ liệu bị nâng thành bằng chứng render nên font, mặt chữ hoặc camera sai vẫn được nghiệm thu | Giữ visual gate riêng với viewport/font/camera, dùng P17; không đổi cờ tiến độ để khớp ảnh |

Một triệu chứng có nhiều nguyên nhân. Bảng là hướng khoanh vùng, không phải kết luận đã đo. Sửa một yếu tố, giữ revision và chạy lại đúng ca.

## 16. Bài thực hành

Các đề độc lập; giải trước khi mở đáp án. Nộp bảng dữ kiện → quyết định → lý do, không cần chạy lỗi ngoài fixture để trả lời. Thứ tự đi từ chọn ranh giới, lần theo dữ liệu tới identity, giới hạn bằng chứng và thiết kế mở rộng; không cộng dồn biến thể của đề trước.

**Bài 1 — Chọn ranh giới.** Ba chậu cây chỉ trang trí, cặp bảng cùng luật và NPC đi qua nhiều gian đang cùng folder. Chọn component, Pair hoặc Actor ngoài; giải thích vì sao folder không thay hợp đồng state/vòng đời.

**Bài 2 — Hai instance.** Cả A/B e1/r1,0/2. Thực hiện A:J, B:K, A:J, B:R, A:K. Ghi epoch/revision/cờ sau mỗi bước, action từ chối và instance không đổi.

**Bài 3 — Identity.** CAC_Right A trả panel mới, cùng class/parent/chữ nhưng khác RightRef. Có được nhận object mới rồi giữ tiến độ? Nêu reason, HUD và điều cần thiết kế thêm nếu muốn recovery thật.

**Bài 4 — Dữ liệu và ảnh.** Report đúng phiên cho hai panel e1/r3,Visited=true,text khớp. Camera chỉ thấy chân đế và mặt sau một bảng. Tách kết luận logic với nghiệm thu đọc; đề xuất ba yếu tố kiểm.

**Bài 5 — Thêm cụm.** Thêm G_C cùng hai slot và luật. Nêu dữ liệu riêng, phần không được copy graph và thay đổi Desk/HUD. Nếu trái C nhận snapshot, phải C từ chối, viết trạng thái bàn giao đúng; không gọi rollback nguyên tử. Nộp thêm bảng ba cột “đã xác nhận / chưa được kết luận / bằng chứng cần bổ sung”, tách dữ liệu của C khỏi ảnh và trạng thái A/B.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Chậu cây thụ động có thể là component trong asset trang trí hoặc Actor tĩnh theo workflow, không cần API chỉ vì đứng gần. Cặp bảng dùng Pair giữ luật/ownership. NPC có vòng đời riêng nên không nhét vào Pair chỉ để cùng transform. Folder chỉ giúp tìm trong Editor; nếu cây tương tác/streaming riêng cần hỏi lại trước khi chốt.
2. A:J → A e1/r2,true/false; B giữ e1/r1. B:K → B e1/r2,false/true. A:J lặp ALREADY_READ, A không đổi. B:R → B e2/r1,false/false. A:K → A e1/r3,true/true,Complete; B giữ e2/r1. Desk serial có thể tăng cho request xét hợp lệ, khác group revision chỉ tăng khi snapshot được nhận.
3. Không. CHILD_IDENTITY_CHANGED, A Fault và HasProgress=false; HUD không khả dụng, không Complete cũ hoặc0/2 khỏe. Release phần còn có quyền, CleanupConfirmed theo readback. Recovery cần chính sách nhận con mới, epoch mới, chuyển tiến độ, lỗi từng phần và loại ref/callback cũ. Cùng class/parent/chữ chưa chứng minh tất cả.
4. Report thật qua đủ guard có thể hỗ trợ Complete theo luật dữ liệu, với giới hạn ấy. Không nghiệm thu khả năng đọc. Kiểm relative/world rotation/mặt chữ, camera/frustum/occlusion, visibility/font/size/contrast cùng revision. Không sửa cờ để khớp ảnh hoặc dùng getter thay render.
5. Đặt instance cùng class, GroupId/Heading/nội dung riêng, không copy API/luật. Desk cố định hai cần registry/uniqueness/chọn ba group và HUD/cases mới. Khi phải từ chối, không commit candidate; C Fault, neutral hóa đúng owner/epoch, HasProgress=false. Giữ result trái đã nhận/phải lỗi/cleanup thực; không có giao dịch đa-Actor hay cam kết mọi frame neutral. Bảng bàn giao có thể ghi: đã xác nhận nhánh xử lý từng phần theo dữ kiện đề; chưa kết luận cleanup hoặc cách ly A/B ở runtime; cần report đúng session/identity, hai readbacks và ca cách ly thật. Không lấy việc thêm instance thành công trong Editor thay bằng chứng luật và vòng đời của instance mới.

</details>

## 17. Câu hỏi tự kiểm tra

1. Actor Group và Blueprint Class khác mục đích thế nào?
2. Vì sao Get Child Actor rồi cast vẫn chưa đủ kiểm identity?
3. Ai giữ nguồn luật, ai chỉ nhận bản sao?
4. Epoch khác Revision; vì sao Boolean Ready không thay được cả hai?
5. Readback text chứng minh và không chứng minh điều gì?
6. Vì sao cleanup phải có EndPlay và Closing trước clear timer?

<details>
<summary>Đáp án và giải thích</summary>

1. Group giúp chọn/biến đổi tập Actor trong Editor; class gói cấu trúc và hành vi lặp lại. Group không định nghĩa API/reset/state.
2. CAC là component; Actor child mới là target. Class đúng có thể thuộc instance khác hoặc là replacement. Cần parent/slot và identity đã được chấp nhận.
3. Pair giữ Visited/Phase; panel và HUD là bản sao trình bày. Desk route lệnh, không trực tiếp sửa cờ.
4. Epoch đổi lượt reset, Revision phân snapshot trong lượt. Boolean không phân trạng thái cũ/mới, nên có thể nhận dữ liệu hết hạn.
5. Giá trị component đúng contract không chứng minh frame đã render, camera thấy chữ hoặc người đọc hiểu. Logic/runtime/visual có cổng riêng.
6. EndPlay bao nhiều đường kết thúc ngoài nút X. Closing trước chặn callback/input muộn, rồi clear đúng handle, release/unbind/remove đúng identity/session; thiếu readback thì không báo cleanup đầy đủ.

</details>

## 18. Checklist nghiệm thu / rà soát

- [ ] Phân biệt công cụ nhóm Editor với class có API/state.
- [ ] Component thụ động và Actor con có lý do tách rõ.
- [ ] Pivot/local transform/scale hai instance đã audit.
- [ ] GetChildActor/parent/slot/accepted identity cùng được kiểm.
- [ ] Không có world reference ẩn trong default Pair/Panel.
- [ ] Nội dung override và state runtime cách ly A/B.
- [ ] Không phụ thuộc thứ tự BeginPlay hoặc retry vô hạn.
- [ ] Readback trước commit; lỗi một phần không gọi atomic.
- [ ] Epoch/revision, ALREADY_READ và Fault có oracle riêng.
- [ ] Inactive không bị hiển thị như 0/2 khỏe.
- [ ] Timer/input/HUD dọn đúng owner và có giới hạn phiên.
- [ ] Ca chưa chạy giữ NOT RUN; log tính tay không là log engine.
- [ ] Dữ liệu đúng không thay cổng khả năng đọc hình ảnh.
- [ ] ActionSerial của Desk được giữ riêng với epoch/revision của từng Pair trong hồ sơ.
- [ ] Lỗi Present một phần giữ kết quả từng con và cleanup thực, không được gắn nhãn atomic.

## 19. Tài liệu tham khảo

- [Grouping Actors — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/grouping-actors-in-unreal-engine?application_version=5.6): công cụ biên tập nhóm.
- [Creating Blueprint Classes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-blueprint-classes-in-unreal-engine?application_version=5.6): Child Actors/Harvest Components khi đóng gói class.
- [Blueprint Best Practices — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): logic level/class, scope biến và giao tiếp.
- [UChildActorComponent — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UChildActorComponent?application_version=5.5): vòng đời con/GetChildActor/thay class.
- [AActor — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5): GetParentActor/GetParentComponent và khởi tạo.
- [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): load/spawn và EndPlay.
- [K2_SetTimerDelegate — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_SetTimerDelegate?application_version=5.5): Set Timer by Event, handle và nhịp lặp.

Liên kết đã được đối chiếu làm tham chiếu API/quy trình, không là bằng chứng bài đã chạy. Nếu node/pin khác engine đang cài, ghi version và lỗi compile rồi đối chiếu tài liệu/header phù hợp. Không đổi NOT RUN thành PASS vì tài liệu nói node tồn tại.
