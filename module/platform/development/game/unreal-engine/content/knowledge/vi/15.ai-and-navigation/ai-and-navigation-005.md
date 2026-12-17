# Tổ chức hành vi bằng Behavior Tree và Blackboard

> **Trọng tâm:** Một hướng dẫn viên ảo có thể biết hiện vật cần giới thiệu nhưng vẫn chọn sai hành vi nếu thứ tự ưu tiên, điều kiện vào nhánh và vòng đời của tác vụ không rõ ràng. Bài này tách dữ liệu quyết định khỏi công việc đang chạy, rồi dựng một quầy bảo tàng có thể giới thiệu, giữ yên và trở về lời chào.
>
> **Nguyên tắc cốt lõi:** Blackboard mô tả dữ kiện mà cây được phép đọc; Behavior Tree quyết định nhánh; Task chịu trách nhiệm hoàn thành hoặc dọn dẹp công việc của mình. Một thay đổi khóa không tự bảo đảm giao diện, callback và tham chiếu của nhánh cũ đã hết hiệu lực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Blackboard, Composite, Decorator, Task và Service trong một hệ hành vi cụ thể.
- Chuyển yêu cầu sản phẩm thành thứ tự ưu tiên có thể giải thích và kiểm thử.
- Khai báo khóa với kiểu, bên ghi và thời điểm công bố rõ ràng.
- Dựng một Selector gồm ba nhánh và chọn Observer Aborts phù hợp cho từng nhánh.
- Viết Task Blueprint có đường Execute, Tick hữu hạn và Abort không để lại nội dung cũ.
- Ghép Pawn, AIController, Blackboard, cây và giao diện thành một artifact đầu-cuối.
- Kiểm tra hành vi bằng trạng thái cây, khóa, mã yêu cầu và bằng chứng thực tế, không chỉ nhìn một dòng chữ.

## 1. Bối cảnh và hợp đồng của sản phẩm

Sản phẩm là **Museum Behavior Desk**: một hướng dẫn viên đứng cố định tại quầy bảo tàng ảo. Người dùng chọn một trong ba hiện vật để đọc phần giới thiệu trong ba giây thời gian game. Sau đó bảng trở lại lời chào. Nút Quiet chuyển sang chế độ giữ yên; Resume cho phép nhận yêu cầu mới; End kết thúc phiên.

Đây là hành vi nhân vật trong trò chơi, không phải hệ tự động ngoài đời. Bài không triển khai nhận biết người, truy đuổi, chiến đấu, né tránh, di chuyển bằng NavMesh hoặc thiết bị vật lý. Hướng dẫn viên dùng Pawn có mesh trang trí, không cần Character Movement. “Trở về quầy” ở bài này nghĩa là trở về **chế độ nội dung tại quầy**, không có dịch chuyển Actor.

Artifact gồm một Blackboard, một Behavior Tree, hai lớp Task Blueprint, Pawn, AIController, Desk và Widget. Tất cả graph được đặc tả đủ để dựng lại; các tên như AcquirePage hoặc CompleteAnnouncement là hàm do người học tạo theo hợp đồng trong bài, không phải node có sẵn.

**Giới hạn xác nhận:** chưa biên dịch Blueprint hay chạy Editor, PIE hoặc bản đóng gói. Mọi hàng nghiệm thu thực nghiệm bắt đầu bằng **NOT RUN**. Ba giây, dữ liệu hiện vật và chính sách từ chối là thiết kế của bài, không phải hành vi mặc định mà Epic cam kết cho mọi project.

### 1.1. Luật hành vi

| Điều kiện | Hành vi được chọn | Điều không được xảy ra |
|---|---|---|
| Phiên đang mở, Quiet=true | Giữ trang Quiet | Không bắt đầu giới thiệu mới |
| Quiet=false, HasRequest=true | Giới thiệu hiện vật đã nhận | Không lấy nội dung từ nút vừa bị từ chối |
| Quiet=false, HasRequest=false | Giữ lời chào tại quầy | Không lặp việc tạo Widget mỗi frame |
| Có lỗi cấu hình trong phiên | Giữ trang lỗi, chỉ cho End | Không tiếp tục nhận yêu cầu như bình thường |
| Phiên kết thúc hoặc mất Pawn | Không còn hành vi do phiên sở hữu | Không để Task cũ công bố trang mới |

Một yêu cầu mới khi đang giới thiệu bị từ chối BUSY. Bài **không có hàng đợi**, không thay yêu cầu giữa chừng và không lưu để phát sau Resume. Quiet hủy yêu cầu hiện tại. End là thao tác một chiều; muốn thử lại từ nguồn sạch thì bắt đầu phiên Play mới.

### 1.2. Dữ liệu hiện vật cố định

| ExhibitId kiểu Name | Tiêu đề | Nội dung |
|---|---|---|
| ceramics | Gốm trang trí | Hoa văn trên chiếc bình ảo minh họa ba lớp hình học và màu. |
| weaving | Dải vải trưng bày | Mẫu dệt ảo giới thiệu cách các dải màu tạo nhịp lặp. |
| paper | Mô hình giấy | Mô hình giấy ảo cho thấy hình khối đơn giản có thể ghép thành một tác phẩm. |

Hàm ResolveExhibit dùng Switch on Name với đúng ba nhánh trên. Default trả Found=false, không dùng dòng đầu tiên làm fallback. Tên hiển thị có thể là Text; mã Name là danh tính nội bộ, không suy ngược từ tiêu đề đã dịch.

## 2. Mô hình tư duy: dữ kiện, lựa chọn và công việc

Blackboard là bộ khóa mà cây đọc để quyết định. Trong artifact này, nó giữ bốn giá trị của chính phiên đang chạy; nó không phải cơ sở dữ liệu nội dung, lịch sử thao tác hay trạng thái Widget.

Composite tổ chức cách thử các con. Selector thử theo thứ tự trái sang phải cho đến khi tìm được một nhánh có thể chạy; Sequence dùng khi nhiều bước phải thành công theo thứ tự. Bài chỉ cần Selector vì ba chế độ là những lựa chọn ưu tiên, không phải ba bước của cùng một chuỗi. Đối chiếu ý nghĩa node trong [Composites, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-behavior-tree-node-reference-composites?application_version=5.6).

Decorator đặt cổng trước một nhánh. Task thực hiện công việc sau cổng. Service phù hợp với cập nhật định kỳ khi cần, nhưng bài không dùng Service: đầu vào là nút UI và nội dung cố định, không có dữ liệu cần quét lại liên tục.

Unreal tổ chức Behavior Tree theo hướng nhận sự kiện thay đổi thay vì bắt buộc quét mọi nhánh mỗi frame. Điều đó **không** có nghĩa không Task nào được Tick. Ở đây, chỉ Task giới thiệu Tick để đếm một khoảng hữu hạn; hai Task giữ trang không Tick. Xem [Behavior Tree Overview](https://dev.epicgames.com/documentation/unreal-engine/behavior-tree-in-unreal-engine---overview).

### 2.1. Ba trạng thái kết thúc khác nhau

- **Succeeded:** Task thực hiện xong công việc theo hợp đồng của nó.
- **Failed:** Task không thể hoàn tất công việc; cây có thể thử lựa chọn khác.
- **Aborted:** Công việc bị ngắt vì nhánh không còn được chọn hoặc cây dừng.

Một Task giữ trang có thể hợp lệ khi vẫn đang chạy. Nó không cần trả Success ngay sau khi vẽ chữ. Nếu nó kết thúc ngay, cây có thể quay lại nhánh ấy và thực hiện việc xuất trang lặp đi lặp lại; trạng thái “đang giữ” phải được biểu diễn bằng một Task còn hoạt động, không phải vòng tạo mới Widget.

### 2.2. Luồng dữ liệu của bài

```mermaid
flowchart TD
    A[Nút UI] --> B[Desk kiểm phiên]
    B --> C[Controller kiểm lệnh]
    C -->|Từ chối| D[Log lý do không đổi yêu cầu]
    C -->|Chấp nhận| E[Ghi payload trước]
    E --> F[Công bố khóa cổng sau]
    F --> G[Decorator quan sát]
    G --> H[Selector ưu tiên]
    H --> I[Quiet Hold]
    H --> J[Announce]
    H --> K[Idle Hold]
    J --> L[Nhận lease và snapshot]
    L --> M[Tick hữu hạn]
    M -->|Đủ thời gian| N[Hoàn tất đúng RequestSerial]
    M -->|Quiet hoặc dừng| O[Abort và thu hồi lease]
    I --> P[Trang thuộc một lease]
    K --> P
    N --> G
    O --> G
    P --> Q[Desk và Pawn hiển thị]
    Q --> R[Đối chiếu log và cây]
```

## 3. Blackboard: ít khóa nhưng có hợp đồng

Tạo BB_MuseumDesk. Không kế thừa một Blackboard khác trong fixture. Bỏ Instance Synced cho cả bốn khóa; mỗi Controller phải có dữ liệu phiên riêng.

| Khóa | Kiểu | Giá trị khởi tạo | Bên ghi hợp lệ |
|---|---|---|---|
| Quiet | Bool | false | Controller qua RequestQuiet/RequestResume |
| HasRequest | Bool | false | Controller qua RequestExhibit, CompleteAnnouncement hoặc MarkFault |
| ExhibitId | Name | None | Controller, là payload của một yêu cầu |
| RequestSerial | Int | 0 | Controller, tăng khi nhận yêu cầu mới |

Các node Task **không tự Set Blackboard** từ nhiều graph rải rác. Chúng gọi đúng hàm Controller để giữ một nơi chịu trách nhiệm ghi. Giá trị khóa được đọc qua Blackboard Component của Controller đó, không qua một Actor tìm bằng Get All Actors of Class.

Tên khóa phân biệt với tiêu đề node. Đổi tên Task thành “Has Request” không tạo khóa HasRequest. Kiểu Name không thay được bằng String nếu các setter/getter vẫn là Name. Khi một getter trả false hoặc None, trước hết phải xác minh schema, không coi giá trị mặc định là bằng chứng khóa đã đọc đúng.

[UBlackboardComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/BehaviorTree/UBlackboardComponent?application_version=5.5) liệt kê các getter/setter theo kiểu. Trong Blueprint dùng Set Value as Bool, Set Value as Name, Set Value as Int và các getter tương ứng trên cùng Blackboard Component.

### 3.1. Công bố payload trước cổng

Khi nhận ceramics với serial mới, thứ tự ghi là ExhibitId → RequestSerial → HasRequest=true. Nhờ đó lúc nhánh giới thiệu đủ điều kiện, payload đã sẵn sàng. Không dựng graph HasRequest=true rồi dùng Delay mới điền mã hiện vật.

Khi hoàn tất, Controller xóa HasRequest trước rồi dọn ExhibitId. Decorator của nhánh giới thiệu ở bài được chọn Lower Priority, không phải Self; vì vậy chính thao tác đóng yêu cầu không tự ngắt Task đang hoàn tất. Lý do cấu hình này được phân tích ở mục 8.

### 3.2. Không dùng Blackboard làm thùng chứa mọi thứ

Widget không cần bản sao Quiet riêng để tự quyết nhánh. Nó nhận snapshot đã được Controller cho phép công bố. Catalog nội dung ở ResolveExhibit; thời gian đã tích lũy ở Task đang chạy; token quyền hiển thị ở Controller. Chỉ dữ kiện thực sự dùng để chọn hành vi mới nằm trên Blackboard.

## 4. Sản phẩm mẫu: Museum Behavior Desk

### 4.1. Danh mục asset và trách nhiệm

| Asset | Loại | Trách nhiệm |
|---|---|---|
| L_MuseumBehaviorDesk | Level | Một Guide, một Desk, góc nhìn cố định |
| BP_MuseumGuide | Pawn | Mesh trang trí và TextRender; không tự chọn hành vi |
| AIC_MuseumDesk | AIController | Phiên, khóa, lease và kiểm lệnh |
| BB_MuseumDesk | Blackboard Data | Bốn khóa đúng schema |
| BT_MuseumDesk | Behavior Tree | Selector ba lựa chọn ưu tiên |
| BTT_DeskHold | BTTask_BlueprintBase | Giữ Quiet hoặc lời chào/lỗi đến khi Abort |
| BTT_DeskAnnounce | BTTask_BlueprintBase | Giới thiệu trong thời gian hữu hạn |
| BP_MuseumDesk | Actor | Sở hữu Widget và Controller của fixture |
| WBP_MuseumDesk | User Widget | Các nút và bốn vùng chữ |

Dùng một Enum E_DeskPageMode với Transition, Welcome, Exhibit, Quiet, Fault, Ended và một Struct S_DeskPage gồm Epoch(Int), Lease(Int), Mode(Enum), ExhibitId(Name), RequestSerial(Int), Title(Text), Body(Text). Đây là dữ liệu do bài định nghĩa, không phải kiểu có sẵn trong engine.

Tạo thêm Enum E_HoldKind với Idle và Quiet. BTT_DeskHold có biến HoldKind Instance Editable. Hai node trong cây cùng dùng lớp này nhưng một node đặt Quiet, một node đặt Idle. Chúng là hai vị trí tác vụ, không phải một biến local dùng chung cho toàn bộ NPC.

### 4.2. Scene tối thiểu

Đặt Guide ở (0,0,0), Desk ở (0,-200,0), một CameraActor nhìn thấy mesh cùng bảng chữ. Floor và mesh chỉ là hình nền; không tạo NavMesh hoặc perception. Trong Level Blueprint BeginPlay, lấy PlayerController 0 rồi Set View Target with Blend tới CameraActor đã gán, thời gian blend=0. Chỉ dùng một local player ở chế độ Standalone.

Guide đặt Auto Possess Player=Disabled, Auto Possess AI=Disabled. Lớp AI Controller Class có thể trỏ AIC_MuseumDesk để rõ ý đồ nhưng fixture vẫn spawn Controller thủ công một lần. Không vừa Auto Possess vừa gọi Spawn Default Controller.

Desk có GuideRef Instance Editable gán đúng Guide. WidgetClass và ControllerClass gán chính xác hai asset ở bảng. Tắt Tick của Pawn và Desk; Widget không dùng binding Tick. Controller cũng không dùng Event Tick; chỉ Task giới thiệu có Receive Tick AI.

### 4.3. Những lựa chọn thiết kế cần bảo vệ

| Quyết định | Vì sao chọn | Đánh đổi |
|---|---|---|
| Guide đứng tại quầy | Tách bài hành vi khỏi pathfinding và animation | Chưa chứng minh khả năng đi tới hiện vật |
| Từ chối yêu cầu khi BUSY | Không cần thay payload trong Task đang chạy | Người dùng phải bấm lại sau khi xong |
| Quiet ưu tiên cao nhất | Có đường ngắt dễ quan sát | Yêu cầu cũ bị hủy, không tiếp tục sau Resume |
| Payload trước HasRequest | Tránh nhánh đọc dữ liệu đang dở | Mọi đường ghi phải qua Controller |
| Một lease cho một trang | Cleanup cũ không xóa trang của Task mới | Phải truyền đúng Epoch/Lease |
| Hold không hoàn thành ngay | Không lặp xuất trang khi không có sự kiện | Phải có đường Abort kết thúc rõ ràng |

### 4.4. Hợp đồng đầu-cuối và các cổng bàn giao

Đầu vào của artifact là ba mã hiện vật cố định, một cặp Desk–Guide đã gán và đúng bộ BB/BT ở bảng 4.1. Đầu ra cần bàn giao là các asset hoàn chỉnh cùng graph ở mục 5–11, không phải chỉ một ảnh Selector. Người dựng đi theo chuỗi: audit schema và references → khởi tạo hai chiều sở hữu → liên kết Blackboard → chạy cây → nhận lệnh → công bố trang có lease → hoàn tất hoặc Abort → đóng phiên. Mỗi đoạn có bên chịu trách nhiệm và dữ kiện đọc lại, nên một nút “đã bấm” không thay được bằng chứng của đoạn sau.

| Cổng | Bằng chứng cần nối với nhau | Khi chưa đạt |
|---|---|---|
| Nguồn | Đúng bốn khóa/kiểu, Instance Synced tắt, đúng BT/BB và HoldKind ở từng node | Sửa asset và tạo revision mới; không lấy false/None mặc định làm xác nhận schema đúng |
| Khởi tạo | Desk sở hữu Controller, hai chiều Controller–Pawn khớp, Use Blackboard và Run Behavior Tree có kết quả phù hợp | Giữ lỗi setup cùng phần đã tạo; không thay bằng Controller khác tìm tự động |
| Nhận lệnh | Mã trả về, Id và serial trước/sau, Quiet/HasRequest của cùng instance | Lệnh BUSY hoặc UNKNOWN_ID là từ chối có tên, không phải một request đã chờ sẵn |
| Thực thi | Nhánh được chọn, Execute/Abort và lease của cùng Epoch/Serial | Thiếu trace thì chưa kết luận observer sai; không sửa nhiều policy cùng lúc |
| Hiển thị | Cả Guide và Widget nhận cùng snapshot hợp lệ, cleanup cũ không xóa trang mới | Giữ lỗi sink hoặc token; không dùng một nơi đã thấy chữ để báo cả Acquire thành công |
| Kết thúc | Completed hoặc Abort đúng yêu cầu, rồi hàng rào End và cleanup đúng owner | Giữ NOT RUN cho phần chưa chạy; kết thúc tự nhiên, bị hủy và phiên đóng là ba kết luận riêng |

Ba lựa chọn cần người nhận giải thích được ngay trên graph là **một nơi ghi khóa** để kiểm thứ tự payload/cổng, **hai Hold không Tick** để chờ thay đổi mà không xuất trang lặp, và **lease theo Controller/Epoch** để cleanup muộn chỉ dọn quyền cũ. Bảng 4.3 còn chỉ ra đánh đổi của từng quyết định; đó là cơ sở chọn thiết kế, không phải lời hứa mọi dự án đều cần cùng policy.

Ngoại lệ điển hình: Quiet được nhận trước khi Announce đủ Duration. Request ấy phải đi tới đường hủy, không ghi Completed rồi vẫn giữ lại để Resume phát nốt. Nếu chỉ có một ảnh Quiet và một log Completed không cùng serial, bằng chứng chưa phân biệt được hai thứ tự sự kiện. Bàn giao nguyên trace có danh tính, giữ kết luận INCONCLUSIVE ở tiêu chí chưa ghép được, thay vì xóa dòng bất tiện hoặc đoán nguyên nhân.

## 5. Pawn, Widget và Desk: chỉ hiển thị và chuyển ý định

### 5.1. BP_MuseumGuide

Component tree: DefaultSceneRoot → StaticMesh và TextRender. Mesh không mô phỏng vật lý, không có logic điều hướng. Tạo DisplayOwner kiểu AIC_MuseumDesk, DisplayEpoch Int, mặc định None/0.

Hàm ApplyGuidePage(Sender, Page) trả Applied Bool:

1. Khởi tạo Applied=false.
2. Is Valid Sender, rồi so Get Controller của chính Pawn bằng Sender.
3. So Sender.Get Pawn bằng Self và Sender.Epoch bằng Page.Epoch.
4. Gán DisplayOwner=Sender, DisplayEpoch=Page.Epoch.
5. Format Text từ Title và Body, Set Text của TextRender; không dùng ExhibitId để tự tra catalog.
6. Applied=true.

Hàm ClearGuidePage(Sender, Epoch) chỉ so Sender với DisplayOwner và Epoch với DisplayEpoch. Nếu khớp, Set Text rỗng rồi xóa DisplayOwner/DisplayEpoch. Đường clear này không yêu cầu Pawn vẫn đang được điều khiển: khi UnPossess xảy ra, nội dung cũ vẫn phải được dọn. Nó cũng không cho một Controller khác xóa trang mới.

### 5.2. WBP_MuseumDesk

Tạo bốn TextBlock: ModeText, TitleText, BodyText, CommandText. Tạo sáu Button: Ceramics, Weaving, Paper, Quiet, Resume, End. Biến DeskRef kiểu BP_MuseumDesk được Expose on Spawn.

Hàm ApplyPage(Page) thay đủ ModeText, TitleText và BodyText từ snapshot, kể cả khi Body rỗng. Hàm ShowCommandResult(Result) chỉ sửa CommandText. Hai luồng tách nhau để BUSY không vô tình xóa trang Exhibit hợp lệ đang chạy.

Sáu OnClicked gọi DeskRef.SendExhibit với Name tương ứng, SendQuiet, SendResume hoặc SendEnd sau Is Valid. Không lưu Controller riêng trong Widget, không dùng Get Player Character để tìm Guide. UI nút có thể tạm Disabled sau End, nhưng **Controller vẫn phải kiểm lại lệnh**; trạng thái nút không phải rào chắn duy nhất.

### 5.3. BP_MuseumDesk: startup theo thứ tự

Các biến: GuideRef, ControllerRef, WidgetRef, bClosing=false, bStarted=false. BeginPlay chỉ chấp nhận một lần. Kiểm GuideRef hợp lệ, GuideRef.GetController=None, ControllerClass và WidgetClass đúng asset.

Dựng graph:

```text
Desk.BeginPlay
  nếu bStarted: return
  bStarted = true
  kiểm GuideRef và các class; sai -> ShowSetupFailure, return
  PC = Get Player Controller(0)
  Create Widget(WBP_MuseumDesk, Owning Player=PC, DeskRef=Self)
  kiểm ReturnValue -> WidgetRef
  Add to Viewport
  Set Show Mouse Cursor(PC, true)
  Set Input Mode UI Only(PC, In Widget to Focus=WidgetRef)
  Spawn Actor from Class(AIC_MuseumDesk) -> ControllerRef
  kiểm ControllerRef
  ControllerRef.ConfigureDesk(Self, GuideRef)
  nếu Configure trả false -> ShowSetupFailure, dọn ControllerRef, return
  ControllerRef.Possess(GuideRef)
  đọc lại ControllerRef.GetPawn == GuideRef
  đọc lại GuideRef.GetController == ControllerRef
  nếu không đúng -> ControllerRef.EndSession("PossessionMismatch")
```

ShowSetupFailure ghi lỗi cụ thể vào Widget nếu Widget đã tạo; nếu chưa có Widget thì Print String tới Output Log. Không dereference WidgetRef chỉ để báo rằng chính việc tạo Widget đã thất bại.

Hàm OwnsController(C) trả C==ControllerRef và Is Valid C và !bClosing. Controller dùng nó ở startup và lúc nhận lệnh. Sau khi Desk EndPlay, không còn đầu vào hợp lệ.

### 5.4. Chuyển lệnh và nhận snapshot

SendExhibit/SendQuiet/SendResume kiểm !bClosing và ControllerRef hợp lệ rồi gọi đúng hàm Controller. Kết quả trả về được gửi tới Widget.ShowCommandResult. Chúng không gọi thẳng Task hoặc thay Blackboard.

ReceivePage(Sender, Page) kiểm Sender==ControllerRef, WidgetRef hợp lệ, Page.Epoch==Sender.Epoch và !bClosing; sau đó ApplyPage. Hàm trả Applied Bool. Không gọi một nút UI từ trong ApplyPage; đây là sink hiển thị, không phải nguồn lệnh lồng nhau.

SendEnd gọi Controller.EndSession("UserEnd"). Không hủy Controller ngay trong OnClicked. Controller còn cần hoàn tất đường dọn dẹp và nhận Abort của Task. Desk vẫn giữ Widget để hiện Ended; xóa Widget ở Desk EndPlay.

Desk.EndPlay đặt bClosing=true trước, gọi EndSession("DeskEndPlay") nếu Controller còn hợp lệ, Remove from Parent nếu Widget còn hợp lệ, hủy Controller do Desk đã spawn và xóa các tham chiếu. Không hủy Guide đặt sẵn hoặc Actor không thuộc phiên.

## 6. AIC_MuseumDesk: sở hữu phiên và Blackboard

### 6.1. Biến và các bất biến

| Biến | Kiểu/giá trị đầu | Ý nghĩa |
|---|---|---|
| DeskRef, ExpectedGuide | Tham chiếu đúng lớp/None | Cặp do ConfigureDesk cung cấp |
| BBRef | Blackboard Component/None | Component đã liên kết đúng asset |
| Epoch | Int/1 | Danh tính phiên của Controller này |
| NextRequest | Int/0 | Nguồn cấp RequestSerial |
| NextLease, ActiveLease | Int/0 | Nguồn cấp và quyền hiển thị hiện tại |
| bConfigured, bStartAttempted | Bool/false | Ngăn cấu hình/chạy lặp |
| bLive, bEnding, bFaulted | Bool/false | Hợp đồng phiên, không phải khóa chọn nhánh |
| bMutatingCommand | Bool/false | Chặn gọi lệnh lồng nhau |
| LimitHandle | Timer Handle | Hạn 60 giây thời gian game |

Class Defaults đặt Start AI Logic On Possess=false. Bài chỉ khởi động qua graph bên dưới. Thuộc tính này tách khỏi Auto Possess AI của Pawn; [bStartAILogicOnPossess, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/AAIController/bStartAILogicOnPossess?application_version=5.5) giải thích vai trò tự khởi động logic. Khi công cụ có Stop AI Logic On Unpossess, giữ bật; graph vẫn có cleanup riêng.

Hai bất biến quan trọng:

- Có nhiều node Task trong asset nhưng chỉ ActiveLease của Controller được phép công bố một trang tác vụ.
- bEnding=true là hàng rào một chiều. Callback hoặc Abort đến muộn có thể dọn quyền cũ nhưng không được khởi động lại cây hay đưa nội dung Exhibit trở lại.

### 6.2. ConfigureDesk và ValidateContext

ConfigureDesk(D, G) chỉ thành công nếu chưa configured, chưa StartAttempted, D/G hợp lệ, D.OwnsController(Self) đúng và GetPawn=None. Gán DeskRef/ExpectedGuide, bConfigured=true. Sai thì không tự tìm đối tượng khác.

ValidateContext dùng cho hoạt động bình thường:

```text
ContextOK =
  bConfigured AND bLive AND NOT bEnding
  AND IsValid(DeskRef) AND DeskRef.OwnsController(Self)
  AND IsValid(ExpectedGuide)
  AND GetPawn == ExpectedGuide
  AND ExpectedGuide.GetController == Self
  AND IsValid(BBRef)
```

Các cổng cần Is Valid phải được nối bằng Branch tuần tự trước khi gọi hàm trên object. Không dựng một AND Boolean rồi cho rằng Blueprint chắc chắn không đánh giá pin pure của một tham chiếu None. Công thức trên mô tả logic, không thay graph kiểm hiệu lực.

### 6.3. On Possess: liên kết dữ liệu trước, chạy cây sau

On Possess nhận Pawn. Nếu bStartAttempted hoặc Pawn khác ExpectedGuide, dừng khởi tạo và báo lỗi. Nếu ConfigureDesk chưa hoàn tất, không chạy cây. Trên đường hợp lệ đặt bStartAttempted=true.

Gọi Use Blackboard với asset BB_MuseumDesk trên Self. Kiểm Return Value và Blackboard Component output; gán BBRef. [Use Blackboard](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/UseBlackboard) mô tả việc liên kết asset và tạo component nếu cần.

Trước Run Behavior Tree, đặt bLive=true, bEnding=false, bFaulted=false, ActiveLease=0 và khởi tạo bốn khóa đúng bảng mục 3. Cây có thể bắt đầu công việc trong quá trình khởi chạy, nên không chờ Run Behavior Tree trả về mới cho phép Task dùng phiên.

```text
OnPossess hợp lệ
  Use Blackboard(BB_MuseumDesk) -> kiểm success + BBRef
  đặt các biến phiên
  BBRef.SetValueAsBool("Quiet", false)
  BBRef.SetValueAsBool("HasRequest", false)
  BBRef.SetValueAsName("ExhibitId", None)
  BBRef.SetValueAsInt("RequestSerial", 0)
  Run Behavior Tree(BT_MuseumDesk)
  nếu ReturnValue=false -> EndSession("TreeStartFailed"), return
  Set Timer by Event(60.0, Looping=false)
    event: EndSession("SessionLimit")
  lưu LimitHandle
```

Giới hạn là 60 giây **thời gian game**, không phải cam kết 60 giây đồng hồ nếu game bị pause. Không có timer lặp kiểm tra trạng thái cây. Nếu thử nhanh nhiều ca, bắt đầu phiên Play mới trước mỗi ca cần trạng thái nền; không kéo dài timer bằng mỗi nút bấm.

### 6.4. EndSession và UnPossess

EndSession(Reason) idempotent: nếu bEnding thì return. Nếu chưa Live do khởi tạo lỗi, vẫn dọn phần đã tạo. Thứ tự:

1. Đặt bEnding=true, bLive=false trước mọi thao tác có thể dẫn đến callback.
2. Clear and Invalidate Timer by Handle cho LimitHandle nếu có.
3. Lấy Brain Component còn hợp lệ, gọi Stop Logic với Reason.
4. Thu hồi ActiveLease, xóa trang Guide bằng DisplayOwner/Epoch và gửi trang hệ thống Ended tới Desk nếu Desk còn nhận được.
5. Nếu GetPawn còn là ExpectedGuide và Pawn.GetController là Self, gọi Un Possess.
6. Xóa BBRef và ExpectedGuide sau khi cleanup đã dùng chúng; không ghi request mới.

[StopLogic, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/UBrainComponent/StopLogic?application_version=5.5) là thao tác dừng logic brain. Trong artifact, Abort của hai Task không có công việc dọn bất đồng bộ nên hoàn tất ngay. Không suy rộng rằng mọi task bên ngoài cũng có thể hủy tức thì.

On UnPossess gọi EndSession("Unpossess"); lần gọi lồng lại bị bEnding chặn. Controller.EndPlay cũng gọi EndSession. Các đường phải chịu được Pawn hoặc Desk đã mất: bỏ qua phần hiển thị không còn hợp lệ, không truy cập một reference chỉ vì nó từng hợp lệ ở đầu phiên.

## 7. API lệnh: ghi dữ liệu tại một nơi

### 7.1. RequestExhibit(Id)

Trả một mã Name: ACCEPTED, NOT_LIVE, FAULTED, REENTRANT, QUIET, BUSY, UNKNOWN_ID hoặc REQUEST_LIMIT. Các đường từ chối không tăng serial, không đổi payload và không thay trang đang hợp lệ.

```text
RequestExhibit(Id):
  nếu !ValidateContext: return NOT_LIVE
  nếu bFaulted: return FAULTED
  nếu bMutatingCommand: return REENTRANT
  nếu BBRef.GetValueAsBool("Quiet"): return QUIET
  nếu BBRef.GetValueAsBool("HasRequest"): return BUSY
  ResolveExhibit(Id) -> nếu !Found: return UNKNOWN_ID
  nếu NextRequest >= 100: return REQUEST_LIMIT

  bMutatingCommand = true
  NextRequest = NextRequest + 1
  BBRef.SetValueAsName("ExhibitId", Id)
  BBRef.SetValueAsInt("RequestSerial", NextRequest)
  BBRef.SetValueAsBool("HasRequest", true)
  bMutatingCommand = false
  log ACCEPT với Epoch, NextRequest, Id
  return ACCEPTED
```

bMutatingCommand chỉ chặn **lệnh nhập lồng nhau**. Task có thể được cây gọi do thông báo Blackboard khi biến này đang true, nên AcquirePage không được từ chối chỉ vì bMutatingCommand. Payload đã được ghi trước cổng chính là điều làm đường này an toàn theo hợp đồng bài.

### 7.2. Quiet và Resume

RequestQuiet kiểm Context, bFaulted và reentrant giống trên. Nếu Quiet đã true, trả ALREADY_QUIET và không tạo lại một trang. Trên đường nhận:

```text
bMutatingCommand = true
BBRef.SetValueAsBool("Quiet", true)
BBRef.SetValueAsBool("HasRequest", false)
BBRef.SetValueAsName("ExhibitId", None)
bMutatingCommand = false
return ACCEPTED
```

Quiet được công bố trước. Nhánh Quiet chỉ cần Quiet, không đọc payload giới thiệu, nên dù quan sát của cây được xử lý trong hoặc sau chuỗi setter, nhánh mới không dùng một request đang dở. Abort của Task cũ chỉ thu hồi lease, không xóa khóa của Task mới.

RequestResume kiểm tương tự, nếu Quiet đã false trả ALREADY_RESUMED. Nếu đang Quiet thì đặt bMutatingCommand=true, SetValueAsBool Quiet=false, đặt bMutatingCommand=false rồi trả ACCEPTED. HasRequest đã bị xóa khi vào Quiet, nên Resume không phục hồi bài nói dở. UI phải yêu cầu lại hiện vật nếu muốn đọc từ đầu.

Nút End không đi qua kiểm bFaulted: người dùng phải kết thúc được phiên lỗi. End vẫn idempotent. Không có nút “chạy tiếp cây cũ” sau End trong artifact.

### 7.3. MarkFault: lỗi tác vụ không được biến thành luồng bình thường

MarkFault(Reason) chỉ có tác dụng khi Live và chưa Ending. Đặt bFaulted=true, xóa HasRequest và ExhibitId, thu hồi lease hiện tại, xóa trang tác vụ rồi công bố trang hệ thống Fault với Lease=0, Title="Phiên cần kết thúc", Body=Reason.

Nó không đổi Quiet, không bắt đầu cây mới, không gọi một nút UI và không dùng Force Success để che lỗi. Mọi RequestExhibit/Quiet/Resume sau đó trả FAULTED; chỉ End còn hợp lệ.

Nếu Task giới thiệu báo lỗi, nó gọi MarkFault rồi Finish Execute(false). Nhánh Idle bên phải có thể giữ trạng thái lỗi; nó không tự khôi phục Live bằng việc nhập lại dữ liệu. Khi cả context đã mất, lifecycle của Controller phải dừng cây; Task chỉ có thể ngừng công bố, không tự tìm Controller thay thế.

## 8. Dựng Behavior Tree và chọn Observer Aborts

Gán Blackboard Asset của BT_MuseumDesk bằng BB_MuseumDesk. Từ Root nối đúng một Selector, đặt tên ChooseDeskBehavior. Bố trí các con theo đúng thứ tự **trái sang phải**:

```text
Root
└── Selector: ChooseDeskBehavior
    ├── BTT_DeskHold (HoldKind=Quiet)
    │   └── Blackboard: Quiet Is Set
    │       Notify Observer=On Result Change
    │       Observer Aborts=Both
    ├── BTT_DeskAnnounce
    │   └── Blackboard: HasRequest Is Set
    │       Notify Observer=On Result Change
    │       Observer Aborts=Lower Priority
    └── BTT_DeskHold (HoldKind=Idle)
        không Decorator
```

Decorator gắn **trên node Task** trong Editor; phần thụt vào của sơ đồ chỉ mô tả node mang điều kiện, không tạo một Task con bên dưới Task khác.

Theo [Decorators, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-behavior-tree-node-reference-decorators?application_version=5.6), Self cho phép ngắt nhánh của chính node; Lower Priority tác động các node bên phải; Both bao gồm hai hướng. On Result Change quan tâm điều kiện đổi đúng/sai; On Value Change quan tâm khóa được quan sát đổi giá trị.

### 8.1. Vì sao Quiet dùng Both?

Khi đang Idle hoặc Announce, Quiet chuyển false→true phải ngắt lựa chọn thấp hơn. Khi đang Quiet, Resume làm điều kiện true→false phải ngắt chính Hold Quiet để cây chọn nhánh khác. Hai nhu cầu này cần cả Lower Priority lẫn Self.

Nếu Quiet chỉ dùng Self, nút Quiet có thể chưa ngắt được nhánh đang nằm bên phải. Nếu chỉ dùng Lower Priority, lúc đang Quiet có thể không thoát đúng lúc điều kiện của chính nó trở thành false. Cần kiểm bằng debugger và log Abort, không sửa bằng cách gọi thủ công Task mới từ Widget.

### 8.2. Vì sao HasRequest chỉ dùng Lower Priority?

Có yêu cầu mới phải ngắt Idle bên phải. Nhưng khi Announce hoàn tất, nó gọi Controller để đóng HasRequest trước Finish Execute. Ta **không muốn chính việc đóng yêu cầu ngắt đường hoàn tất của Task**.

Hủy Announce do người dùng không đi qua HasRequest=false đơn độc; nó đi qua Quiet=true ở nhánh ưu tiên hơn. Vì vậy lựa chọn Lower Priority là nhất quán với API lệnh của bài.

Nếu thêm nút Cancel chỉ Set HasRequest=false, cấu hình hiện tại chưa bảo đảm Task bị Abort ngay. Phải thiết kế lại policy, observer và cleanup thay vì coi một setter mới là đủ.

### 8.3. Vì sao không thêm Wait ở cuối mọi nhánh?

Hai Hold Task đã biểu diễn việc chờ một sự kiện hợp lệ. Chúng không trả Success cho đến khi bị Abort; vì vậy Selector không liên tục quay về Root trong lúc đứng yên.

## 9. Quyền hiển thị: một lease, một chủ

Lease trong bài là số do Controller cấp, không phải API đặc biệt của Unreal. Một Task giữ MyEpoch và MyLease của riêng lần Execute. Controller giữ ActiveLease cùng ActivePage. Cặp object Controller + Epoch + Lease phân biệt trang hiện tại với trang của Task cũ.

### 9.1. AcquirePage

Tạo hàm AcquirePage(PawnArg, Mode, Id, Serial), output Granted Bool, OutLease Int. Mặc định false/0. Các cổng kiểm tuần tự:

1. ValidateContext phải đúng và PawnArg==ExpectedGuide.
2. bFaulted=false, ActiveLease=0 và NextLease<1000.
3. Với Mode Quiet: Blackboard Quiet=true; Id=None, Serial=0.
4. Với Mode Welcome: Quiet=false và HasRequest=false; Id=None, Serial=0.
5. Với Mode Exhibit: Quiet=false, HasRequest=true, Id/Serial bằng hai khóa payload, Serial>0 và ResolveExhibit Found=true.
6. Không nhận Mode Transition/Fault/Ended từ Task.

Sau cổng, tăng NextLease, gán ActiveLease=NextLease, dựng ActivePage với Epoch hiện tại. Mode Exhibit lấy Text từ ResolveExhibit; Welcome dùng Title="Chào mừng tới quầy", Body="Chọn một hiện vật để xem giới thiệu."; Quiet dùng Title="Đang giữ yên", Body="Chọn Resume để nhận yêu cầu mới.".

Gọi ExpectedGuide.ApplyGuidePage(Self, ActivePage) rồi DeskRef.ReceivePage(Self, ActivePage). Kiểm cả hai trả Applied=true. Nếu có bên thất bại, thu hồi quyền vừa cấp, xóa trang cũ còn sở hữu, gọi MarkFault("PageSinkRejected") và trả false/0. Không trả Granted=true chỉ vì một trong hai nơi đã thấy chữ.

Trên đường thành công gán OutLease=ActiveLease, Granted=true và ghi sự kiện PAGE_BEGIN. Hàm này không đặt timer, không Delay và không thay khóa chọn nhánh.

### 9.2. ReleasePage và trang hệ thống

ReleasePage(E, L) chỉ tác động nếu E==Epoch, L>0 và L==ActiveLease. Khi khớp, xóa trang Guide qua ClearGuidePage, đặt ActiveLease=0, xóa ActivePage và gửi một snapshot Transition với Lease=0, Title="Đang chuyển trang", Body rỗng tới Desk nếu còn hợp lệ.

Khi không khớp, trả Released=false và **không xóa bất cứ trang nào**. Đây là cổng bảo vệ cleanup đến muộn. Không dùng lệnh “xóa Widget toàn cục” trong Abort của mọi Task.

Fault và Ended là trang hệ thống Lease=0 do Controller tạo, không thuộc một Task. PublishSystemPage không cấp ActiveLease mới; nó xóa trang tác vụ còn sở hữu trước rồi hiện trạng thái hệ thống. Nếu Guide vẫn thuộc Controller, có thể hiện cùng snapshot; khi đã nhả Pawn chỉ cần dọn chữ cũ và giữ kết quả trên Widget.

### 9.3. CompleteAnnouncement

Hàm CompleteAnnouncement(E, L, Id, Serial) output Completed=false mặc định. Kiểm Context, không Fault, Quiet=false, lease khớp, ActivePage.Mode=Exhibit, ActivePage.Id/Serial khớp và hai khóa payload hiện tại vẫn tương ứng.

Trên đường thành công:

```text
BBRef.SetValueAsBool("HasRequest", false)
BBRef.SetValueAsName("ExhibitId", None)
ReleasePage(E, L)
log ANNOUNCEMENT_COMPLETED(E, L, Serial, Id)
Completed = true
```

Không reset RequestSerial về 0; nó còn giúp đối chiếu yêu cầu gần nhất. Task gọi Finish Execute(true) ngay sau khi hàm này trả true. Không chèn Delay hoặc phát sự kiện gọi lệnh mới giữa CompleteAnnouncement và Finish Execute.

Khi cổng không đạt trong một phiên còn Live, Task báo lỗi qua MarkFault rồi kết thúc thất bại. Khi phiên đã Ending, không gọi MarkFault để làm hiện Fault đè lên Ended; chỉ bỏ quyền cũ nếu còn khớp.

## 10. BTT_DeskHold: đang chờ cũng là một trạng thái hợp lệ

Tạo Blueprint con của BTTask_BlueprintBase. Biến HoldKind Instance Editable, C kiểu AIC_MuseumDesk, MyEpoch Int, MyLease Int, bActive Bool. Không triển khai Receive Tick và không đăng ký timer hay dispatcher bên ngoài.

### 10.1. Receive Execute AI

Dùng bản AI của sự kiện. Reset bActive=false, MyLease=0, MyEpoch=0, C=None cho lần Execute mới. Cast OwnerController sang AIC_MuseumDesk; kiểm ControlledPawn và hai chiều sở hữu như Context của Controller.

- Nếu cast/context không hợp lệ: ghi TASK_CONTEXT_REJECTED và **giữ Task tại chỗ, không công bố trang**. Đây là fail-closed parking trong fixture, không phải Success. Lifecycle Stop/UnPossess/EndPlay phải thu hồi cây; audit trước chạy không được bỏ qua lỗi này.
- Nếu C.bFaulted=true: không Acquire, không ghi đè trang hệ thống Fault; giữ Task hoạt động cho tới End.
- Nếu HoldKind=Quiet: gọi AcquirePage với Mode Quiet, None/0.
- Nếu HoldKind=Idle: gọi AcquirePage với Mode Welcome, None/0.

Nếu Granted, lưu MyEpoch=C.Epoch, MyLease=OutLease và bActive=true. Nếu không Granted nhưng C vẫn Live và chưa Ending, gọi MarkFault("HoldAcquireRejected") trừ khi đã Fault. Task vẫn giữ tại chỗ, không lặp Acquire mỗi frame.

**Không gọi Finish Execute(true) ở cuối đường giữ trang.** Theo [UBTTask_BlueprintBase, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/BehaviorTree/Tasks/UBTTask_BlueprintBase?application_version=5.5), Task Blueprint còn hoạt động cho tới khi được kết thúc. Bài chủ động dùng điều đó để chờ thay đổi quyết định.

### 10.2. Receive Abort AI

Graph có đúng một đường kết thúc:

```text
Receive Abort AI
  bActive = false
  nếu C còn hợp lệ và MyLease > 0:
    C.ReleasePage(MyEpoch, MyLease)
  MyLease = 0
  C = None
  Finish Abort
```

Kể cả Acquire chưa thành công, Abort vẫn phải đi tới Finish Abort. Không dùng Finish Execute(false) thay cho kết thúc Abort. Không cần đợi animation, network hoặc file vì Task không sở hữu các công việc đó.

Bản thân engine có cơ chế dọn latent action của Task Blueprint khi Abort, nhưng tài liệu cũng lưu ý external event phải được xử lý an toàn. Artifact tránh đăng ký external event trong Task; nếu mở rộng có dispatcher hoặc timer, người thêm phải hủy đăng ký và kiểm hiệu lực ở callback, không coi Abort là phép xóa mọi công việc ngoài instance.

## 11. BTT_DeskAnnounce: công việc hữu hạn và cleanup

Tạo Blueprint con thứ hai của BTTask_BlueprintBase. Biến: C, MyPawn, MyEpoch, MyLease, MyId(Name), MySerial(Int), Elapsed(Float), Duration(Float)=3.0, bDone(Bool). Duration không Expose on Spawn và chỉ dùng giá trị đã audit trong fixture.

### 11.1. Execute: chụp đúng yêu cầu

Receive Execute AI khởi tạo bDone=false, Elapsed=0, MyLease=0 và xóa biến reference cũ. Cast OwnerController, kiểm ControlledPawn, ValidateContext. Đọc Id và Serial từ **BBRef của C**, không đọc từ Widget.

Gọi AcquirePage(ControlledPawn, Exhibit, Id, Serial). Khi Granted, lưu toàn bộ C/MyPawn/Epoch/Lease/Id/Serial. Ghi TASK_BEGIN có danh tính Task, nhưng chưa Finish Execute. Khoảng giới thiệu đang diễn ra.

Nếu cast thất bại thì Finish Execute(false); nhánh Idle phía sau sẽ parking không công bố dữ liệu nếu cũng không có context đúng. Nếu C hợp lệ nhưng không thể Acquire, gọi MarkFault với lý do cụ thể khi còn Live, rồi Finish Execute(false). Không để một lỗi đầu vào chạy lại thành công bằng cách lấy ceramics mặc định.

### 11.2. Tick: kiểm quyền trước, cộng thời gian sau

Triển khai Receive Tick AI, không triển khai đồng thời bản generic Receive Tick. Dùng Delta Seconds của sự kiện. Đây là thời gian game của callback, không phải số solver step hay đồng hồ thật.

```text
Receive Tick AI(OwnerController, ControlledPawn, Dt)
  nếu bDone hoặc Is Task Aborting: return
  nếu Is Task Executing=false: return
  kiểm C và MyPawn còn hợp lệ
  kiểm OwnerController==C và ControlledPawn==MyPawn
  kiểm C.ValidateContext
  kiểm C.Epoch==MyEpoch và C.ActiveLease==MyLease và MyLease>0
  nếu Quiet=true: return để observer hoàn tất đường Abort
  kiểm HasRequest=true
  kiểm ExhibitId==MyId và RequestSerial==MySerial
  nếu cổng sai -> FailCurrent("AnnouncementContextChanged"), return

  nếu NOT (Dt >= 0.0 AND Dt <= 0.25):
    FailCurrent("InvalidSampleDt"), return
  nếu Dt == 0.0: return
  Elapsed = Elapsed + Dt
  nếu Elapsed < Duration: return

  bDone = true
  Completed = C.CompleteAnnouncement(MyEpoch, MyLease, MyId, MySerial)
  nếu !Completed và C còn Live/chưa Ending:
    C.MarkFault("CompletionRejected")
  MyLease = 0
  Finish Execute(Success=Completed)
```

Phép kiểm khoảng Dt loại số ngoài hợp đồng; với NaN, điều kiện khoảng không đúng. Ngưỡng 0.25 là giới hạn của bài nhằm không diễn giải một sample gap dài như tiến độ quan sát đầy đủ. Nó không phải khuyến nghị phổ quát cho mọi Task.

Cây và input có thể được xử lý ở các thời điểm khác nhau trong một frame. Điều được yêu cầu là thứ tự **sự kiện đã được nhận**: Quiet nhận trước completion thì không ghi Completed cho yêu cầu bị hủy; completion đã xảy ra trước thì Quiet chuyển từ trạng thái sau hoàn tất. Không kết luận chỉ từ hai thao tác trông như đồng thời trên màn hình.

### 11.3. FailCurrent và Abort

FailCurrent(Reason) là macro/đoạn graph không latent của Task, không phải lời gọi hàm engine:

1. Nếu bDone thì return; đặt bDone=true.
2. Nếu C còn hợp lệ, ReleasePage token cũ và MarkFault khi C còn Live, chưa Ending.
3. Xóa MyLease; Finish Execute(false) nếu Task vẫn executing và không aborting.

Receive Abort AI đặt bDone=true trước; nếu C còn hợp lệ gọi ReleasePage token cũ; xóa token/reference rồi **Finish Abort**. Đường Abort không gọi CompleteAnnouncement và không tăng bộ đếm Completed.

Task không dùng Delay, timer hoặc callback âm thanh. Muốn phát âm thanh thật phải bổ sung chính sách dừng sound handle và phân biệt “đủ thời gian hiển thị” với “âm thanh phát xong”; không thay một hằng 3.0 bằng âm lượng rồi coi hai việc tương đương.

### 11.4. Các sự kiện cần ghi để lần theo một yêu cầu

| Sự kiện | Trường tối thiểu | Ý nghĩa |
|---|---|---|
| REQUEST_ACCEPTED | Epoch, Serial, Id | Controller đã nhận payload |
| PAGE_BEGIN | Epoch, Lease, Mode, Serial | Một Task đã được quyền hiển thị |
| TASK_BEGIN | TaskName, Epoch, Lease | Task hữu hạn bắt đầu |
| TASK_ABORT | Epoch, Lease, Serial, lý do nếu có | Công việc bị ngắt, không phải Completed |
| ANNOUNCEMENT_COMPLETED | Epoch, Lease, Serial, Id | Đủ điều kiện kết thúc tự nhiên |
| FAULT | Epoch, Reason | Phiên không nhận công việc mới |
| SESSION_ENDED | Epoch, Reason | Hàng rào dừng đã được đặt |

Print String bật Print to Log tại những chỗ chuyển trạng thái; không Print mỗi Tick. Để kiểm một ca, lọc theo Controller instance và Epoch. CommandText hiển thị lý do của từng nút; lỗi từ chối không cần biến thành chuỗi log vô hạn khi người thử bấm lặp.

## 12. Ghép artifact và lần theo một lượt

### 12.1. Thứ tự dựng để phát hiện lỗi sớm

1. Tạo Enum/Struct, catalog ResolveExhibit và BB schema.
2. Dựng Guide/Widget là các sink không tự quyết nhánh.
3. Dựng Desk startup, AIC configure/context, lease và cleanup.
4. Dựng hai Task; compile từng Blueprint trước khi gắn vào cây.
5. Tạo Selector và hai Decorator đúng cấu hình, gán HoldKind của từng node.
6. Gán BT/BB trong AIC, class/reference trong Desk và Guide.
7. Compile lại các Blueprint phụ thuộc; ghi engine version và asset revision.
8. Chạy thử từng ca độc lập, chọn đúng Controller trong BT debugger, giữ bằng chứng.

### 12.2. Trace kỳ vọng của một đường bình thường

Đây là **trace dự kiến**, không phải Output Log đã thu:

```text
khởi động:
  Quiet=false, HasRequest=false, Serial=0
  Idle Hold Acquire -> Welcome, Lease=1

bấm ceramics:
  Id=ceramics, Serial=1 rồi HasRequest=true
  Idle Hold Abort -> Release Lease=1
  Announce Acquire -> Exhibit, Lease=2, Serial=1
  Elapsed tăng trong những Tick hợp lệ
  Complete -> HasRequest=false, Id=None, Release Lease=2
  Finish Execute(true)
  Idle Hold Acquire -> Welcome, Lease=3

bấm Quiet khi Idle:
  Quiet=true
  Idle Hold Abort -> Release Lease=3
  Quiet Hold Acquire -> Quiet, Lease=4

bấm Resume:
  Quiet=false
  Quiet Hold Abort -> Release Lease=4
  Idle Hold Acquire -> Welcome, Lease=5
```

### 12.3. Trace kỳ vọng khi ngắt

Từ phiên mới, bấm weaving rồi Quiet trước khi đủ Duration. Yêu cầu weaving có serial riêng; Quiet làm Task Announce Abort, lease Exhibit bị thu hồi, HasRequest bị xóa. Sau Resume phải là Welcome, không còn weaving chạy nốt.

### 12.4. Đóng phiên giữa chừng

Bấm End khi đang Exhibit. bLive=false và bEnding=true được đặt trước Stop Logic. Cho dù Abort hay cleanup hệ thống chạy trước ở các bước dọn, không đường nào còn được gọi Acquire thành công.

## 13. Ma trận nghiệm thu và hồ sơ bằng chứng

Mỗi ca dùng phiên mới trừ khi ghi rõ chuỗi thao tác. Các thay đổi phá fixture phải được phục hồi trước ca kế tiếp. Tất cả ca dưới đây có trạng thái ban đầu **NOT RUN**.

| Mã | Đầu vào/thao tác | Tiêu chí cần quan sát |
|---|---|---|
| T01 | Mở phiên nền | Đúng một Controller/Widget; Idle Hold giữ Welcome, HasRequest=false |
| T02 | Bấm ceramics | Payload đúng trước cổng; Idle Abort; Announce nhận đúng serial |
| T03 | Để T02 kết thúc | Có đúng một Completed, sau đó Welcome; không còn HasRequest |
| T04 | Trong T02 bấm paper | BUSY; serial và trang ceramics không bị thay |
| T05 | Gọi mã unknown khi Idle | UNKNOWN_ID; không tăng NextRequest hoặc đổi khóa |
| T06 | Trong Announce bấm Quiet | Announce Abort, không Completed cho yêu cầu bị hủy; trang Quiet |
| T07 | Sau T06 bấm Resume | Welcome, không chạy nốt nội dung cũ |
| T08 | Khi Quiet bấm một hiện vật | QUIET; payload không được giữ để phát sau |
| T09 | Bấm Quiet/Resume lặp đúng chế độ | Trả ALREADY tương ứng, không cấp lease mới |
| T10 | End trong Announce | Ended, Guide sạch, không công bố lại; lệnh trực tiếp bị từ chối |
| T11 | Đợi hạn phiên | Ended với SessionLimit; timer không được gia hạn bởi click |
| T12 | Nhả Pawn từ đường kiểm thử | Cleanup phiên, không tự Possess một Pawn khác |
| T13 | Gọi ReleasePage bằng lease cũ khi trang mới đang hiện | Released=false; trang mới giữ nguyên |
| T14 | Cố tạo request thứ hai khi HasRequest=true | BUSY, không tạo một Task song song |
| T15 | Làm sink hiển thị từ chối trong phiên | Fault, không báo Acquire thành công một nửa; chỉ End còn hợp lệ |
| T16 | Tạo sample gap ngoài hợp đồng lúc Announce | Fault InvalidSampleDt, không ghi Completed bằng dự đoán |
| T17 | Hai Guide và hai Desk cấu hình độc lập | Mỗi cây/Blackboard/Widget phản ánh đúng instance, không đồng bộ chéo |
| T18 | EndPlay giữa phiên | Không còn Widget/Controller do Desk tạo; không hủy Guide đặt sẵn |

Hồ sơ cho mỗi ca gồm EngineVersion, build/chế độ chạy, map/revision, Controller instance, Epoch, thao tác, snapshot Blackboard, nhánh/Task đang chạy, dòng log tương ứng, trang UI và kết luận. Ghi Expected khác Observed. Ca thiếu bằng chứng giữ NOT RUN hoặc INCONCLUSIVE có lý do; không dùng ảnh dự kiến thay log thật.

## 14. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách khoanh vùng/sửa |
|---|---|---|
| Bấm Quiet nhưng bài nói vẫn chạy | Decorator sai vị trí hoặc thiếu hướng abort bên phải khiến công việc thấp hơn còn được công bố | Kiểm Quiet trên node trái nhất, Both và instance đang debug; đối chiếu T06 từ REQUEST đến TASK_ABORT |
| Resume không rời Quiet | Chỉ chọn Lower Priority nên thiếu hướng ngắt chính nó; Hold tiếp tục giữ trang dù cổng đã false | Dùng Both cho Quiet, kiểm khóa rồi sự kiện Abort của Hold trong ca Resume riêng |
| Cây lặp xuất Welcome rất nhanh | Hold gọi Finish Execute ngay sau vẽ chữ làm cây vào lại nhánh và cấp quyền hiển thị lặp | Giữ Task hoạt động, chỉ kết thúc bằng Abort; bỏ timer tạo lại trang và kiểm PAGE_BEGIN không tăng khi không có lệnh |
| Request bắt đầu với Id=None | Ghi HasRequest trước payload làm nhánh đọc dở, có thể Fault hoặc công bố sai nội dung | Ghi Id/Serial trước cổng, bỏ Delay giữa setter; lưu snapshot ở thời điểm Task Execute để đối chiếu |
| Task tự Abort khi đang hoàn tất | HasRequest dùng Self/Both trong khi complete tự xóa khóa, trộn kết thúc tự nhiên với hủy | Khôi phục policy Lower Priority và Quiet làm đường hủy; đừng che bằng Force Success, thử riêng T03 và T06 |
| Task treo ở Aborting | Có Receive Abort AI nhưng thiếu Finish Abort, khiến cây không hoàn tất đường chuyển nhánh | Nối mọi đường cleanup tới đúng một Finish Abort, kể cả chưa Acquire được lease |
| UI còn chữ cũ sau End | Chỉ dừng cây mà không thu hồi trang/clear sink khiến nội dung cũ trông như vẫn còn hiệu lực | Dọn lease và nội dung theo owner sau hàng rào End; thử cả mất Pawn, không chỉ nút End |
| Trang paper bị cleanup weaving xóa | Cleanup không kiểm Epoch/Lease nên tác vụ cũ có thể xóa quyền của tác vụ mới | Release chỉ tác động đúng ActiveLease; T13 phải trả false và giữ nguyên cả hai sink |
| Hai NPC chọn cùng hiện vật ngoài ý muốn | Key Instance Synced bật hoặc dùng nhầm Blackboard Component, làm dữ liệu một phiên ảnh hưởng phiên khác | Bỏ synced trong fixture, theo Get Blackboard của đúng Controller và ghi instance khi thử T17 |
| Một lỗi Task lại trở thành Welcome bình thường | Không có policy Fault nên dữ kiện lỗi bị xóa im lặng, người dùng tưởng thao tác đã hoàn tất | MarkFault với lý do, chặn lệnh mới, giữ trang lỗi tới End; không dùng Success để giấu nhánh lỗi |
| Không có hành vi dù đã tạo Controller | Chưa Possess đúng Pawn hoặc chưa chạy đúng tree; tồn tại object bị nhầm thành phiên đã hoạt động | Đọc hai chiều sở hữu, BB asset và ReturnValue khởi chạy; dừng sửa Task khi cổng setup chưa qua |
| Debugger và UI có vẻ mâu thuẫn | Chọn nhầm Controller hoặc ghép ảnh/log khác serial dẫn tới sửa một graph vốn không tạo bộ dữ liệu ấy | Ghép instance/Epoch/Serial/Lease và thứ tự sự kiện trước, rồi chỉ thay một biến có giả thuyết rõ |

## 15. Giới hạn và hướng mở rộng có chủ đích

Thêm di chuyển cần một hợp đồng request/path/completion riêng; bài hiện tại không chứng minh điều hướng. Thêm giọng đọc cần hủy công việc âm thanh và quyết định có tiếp tục sau Quiet hay bắt đầu lại. Thêm mạng cần xác định authority và ai được cập nhật Blackboard; Widget client không tự trở thành nguồn dữ kiện authoritative.

## 16. Bài thực hành

Các đề không cộng dồn biến thể, đi từ đọc trạng thái tới observer, cleanup và tổng hợp bằng chứng. Nộp bảng dữ kiện → quyết định → lý do; giải trước khi mở đáp án. Bài 1 cần bảng trước/sau từng lệnh; bài 2 cần hai ca có điều kiện đầu riêng; bài 3 cần liệt kê cả giá trị được đọc và giá trị phải giữ nguyên; bài 4 cần một phác thảo policy nhất quán; bài 5 cần ma trận bằng chứng còn thiếu, không chỉ trả lời “chưa đủ”. Không cần sửa fixture để giải các đề phân tích.

1. Cây hiện Idle Hold, Quiet=false, HasRequest=false. Người dùng gửi weaving rồi ngay khi Announce đang chạy gửi paper. Viết các khóa được đổi cho từng lệnh, mã trả về và nội dung cuối cùng sau khi weaving đủ thời gian.
2. Một người đổi Observer Aborts của Quiet thành Lower Priority vì “Quiet ở ưu tiên cao nhất”. Phân tích riêng lúc bật Quiet từ Idle và lúc Resume từ Quiet. Đề xuất ca kiểm phân biệt hai hướng.
3. Yêu cầu serial=7 bị Quiet ngắt. Sau Resume, serial=8 đang hiện với lease mới. Một cleanup cũ gọi ReleasePage(Epoch, lease của serial=7). Nêu điều kiện chặn và những giá trị không được sửa.
4. Có đề xuất nhận lệnh mới khi BUSY bằng cách chỉ thay ExhibitId, giữ HasRequest=true. Chỉ ra vì sao hợp đồng Task hiện tại không hỗ trợ đề xuất ấy; nêu ít nhất ba phần cần thiết kế lại nếu muốn latest-wins.
5. Bạn có ảnh ceramics, log Completed của serial=2 và ảnh debugger Quiet=true không ghi thời điểm. Có thể kết luận T06 thất bại không? Liệt kê bằng chứng còn thiếu và hai lịch sự kiện khác nhau có thể tạo bộ ảnh ấy. Lập thêm một tiêu chí nhận hồ sơ bổ sung: những trường nào phải khớp, sự kiện nào phải có thứ tự, và khi nào vẫn giữ INCONCLUSIVE?

<details>
<summary>Đáp án và giải thích bài thực hành</summary>

1. weaving được nhận: ghi Id=weaving, serial mới rồi HasRequest=true. paper trả BUSY, không tăng serial và không đổi payload. Sau completion hợp lệ, HasRequest=false, Id=None và Idle Hold hiện Welcome. Không được hiện paper vì request ấy chưa từng được nhận.
2. Bật Quiet có thể ngắt Idle nhờ hướng Lower Priority; Resume lại cần ngắt chính Hold Quiet khi điều kiện thành false. Cấu hình thiếu Self không đủ cho cổng thứ hai. Hai lượt bật và tắt, có log Abort và nhánh hoạt động, phân biệt rõ hơn một ảnh lúc Quiet đã hiện.
3. Lease cũ khác ActiveLease nên Release trả false. Không sửa ActiveLease, ActivePage, Widget hoặc chữ Guide. Chỉ kiểm Epoch không đủ vì nhiều yêu cầu cùng thuộc một phiên; chỉ kiểm serial cũng chưa chứng minh tác vụ còn giữ quyền xuất trang.
4. Task giữ snapshot Id/Serial và kiểm nhất quán mỗi Tick; sửa Id sẽ làm context thay đổi. HasRequest true→true cũng không bảo đảm một điều kiện Boolean tạo lần chuyển nhánh mới. Cần policy thay request, serial mới, cơ chế hủy/khởi động, token cleanup và thời gian của yêu cầu mới; không chỉ một setter.
5. Chưa đủ kết luận. Cần Controller instance, Epoch, serial/lease gắn từng ảnh, thứ tự Quiet được nhận và Completed, cùng trace Abort. Một khả năng là serial=2 đã hoàn tất rồi mới Quiet; khả năng khác là ảnh ceramics thuộc serial=1 còn Quiet đã ngắt serial=3. Phải ghép cùng yêu cầu trước khi phán T06. Hồ sơ bổ sung chỉ dùng để xét ca khi map/asset revision và instance/Epoch nhất quán, ảnh Exhibit khớp serial/lease của yêu cầu đang xét, còn REQUEST, Quiet được nhận, TASK_ABORT hoặc Completed có thứ tự có thể đối chiếu. Nếu chỉ biết thời điểm chụp UI mà không biết thời điểm lệnh được Controller nhận, vẫn chưa phân biệt hai nhánh. Giữ dữ kiện thiếu là thiếu; không ghép một ảnh của Task khác để lấp khoảng trống.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao biết ExhibitId chưa đủ để quyết định đang giới thiệu?
2. Selector và Sequence giải quyết hai kiểu tổ chức nào?
3. Succeeded khác Aborted ra sao trong artifact?
4. Vì sao không mặc định đặt Both cho mọi Decorator?
5. Event-driven có cấm Receive Tick AI không?
6. Vì sao UI Disabled sau End chưa đủ để xác nhận phiên đã dừng?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Id chỉ là payload. Cần HasRequest, Quiet, context phiên và lease hợp lệ; dữ liệu cũ không tự cấp quyền chạy.
2. Selector chọn lựa ưu tiên; Sequence biểu diễn các bước cần lần lượt đạt. Ba chế độ của quầy là lựa chọn nên dùng Selector.
3. Succeeded của Announce xác nhận completion hợp lệ; Aborted chỉ xác nhận công việc bị ngắt và được dọn, không xác nhận đã đọc đủ thời gian.
4. Phải xét ai ghi khóa và lúc nào. HasRequest bị chính đường completion xóa; thêm Self có thể ngắt đường hoàn tất mà policy không yêu cầu.
5. Không. Cây có thể đổi nhánh từ thông báo trong khi Task hữu hạn vẫn Tick để theo dõi công việc. Hai Hold không cần Tick.
6. Caller khác có thể gọi trực tiếp. Controller phải kiểm bLive/bEnding, dừng brain, thu hồi lease và ngăn công bố đến muộn.

</details>

## 18. Checklist nghiệm thu / rà soát

- [ ] H1 và artifact đúng chủ đề Behavior Tree/Blackboard, Guide chỉ hoạt động trong bảo tàng ảo.
- [ ] BB có đúng bốn key/kiểu, Instance Synced tắt trong fixture.
- [ ] BT dùng đúng BB, thứ tự Quiet → Announce → Idle.
- [ ] Quiet dùng Both, HasRequest dùng Lower Priority theo policy đã nêu.
- [ ] Mọi payload được ghi trước HasRequest=true.
- [ ] Hai Hold không Tick và không Finish Execute ngay khi xuất trang.
- [ ] Announce reset Elapsed và snapshot ở mỗi lần Execute.
- [ ] Mọi Abort hoàn tất và không gọi CompleteAnnouncement.
- [ ] Release kiểm cả owner/Epoch/Lease, không xóa trang mới.
- [ ] End đặt hàng rào trước cleanup, chịu được mất Pawn/Desk.
- [ ] Fault không biến thành Success hoặc tự khởi động lại phiên.
- [ ] Mỗi ca có Expected/Observed và danh tính instance, không lấy ảnh khác lượt.
- [ ] Runtime chưa chạy giữ NOT RUN; không công bố benchmark không có dữ liệu.

## 19. Tài liệu tham khảo

- [Behavior Tree Overview](https://dev.epicgames.com/documentation/unreal-engine/behavior-tree-in-unreal-engine---overview): phân vai cây/Blackboard và cơ chế hướng sự kiện.
- [Composites — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-behavior-tree-node-reference-composites?application_version=5.6): đối chiếu Selector, Sequence và trật tự các con.
- [Decorators — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-behavior-tree-node-reference-decorators?application_version=5.6): tra Notify Observer và Observer Aborts.
- [UBTTask_BlueprintBase — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/BehaviorTree/Tasks/UBTTask_BlueprintBase?application_version=5.5): tra Execute/Abort, Finish và giới hạn cleanup external event.
- [UBlackboardComponent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/BehaviorTree/UBlackboardComponent?application_version=5.5): tra getter/setter và kiểu key.
- [Use Blackboard](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/UseBlackboard): kiểm đầu ra component và kết quả liên kết.
- [StopLogic — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/UBrainComponent/StopLogic?application_version=5.5): đối chiếu thao tác dừng brain logic.

Các hướng dẫn có ghim 5.6 và API 5.5 là phiên bản đã đối chiếu. Hai trang không ghim Overview/Use Blackboard được trả về nhánh 5.9 lúc đọc; không dùng nhánh website để suy engine của project. Ghi phiên bản thực, kiểm tên node/pin rồi mới triển khai. Bài cung cấp tiêu chí và recipe, không chứng nhận project đã chạy.
