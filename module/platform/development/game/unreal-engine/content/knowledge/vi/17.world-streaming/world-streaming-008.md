# Giữ tham chiếu và trạng thái gameplay đúng khi vùng nội dung bị unload

> **Trọng tâm:** Khi cánh bảo tàng ảo bị gỡ, phiếu ghi nhận vẫn ở lại, còn Actor của cánh không được tiếp tục sử dụng chỉ vì reference khác None.
>
> **Nguyên tắc cốt lõi:** State cần sống lâu thuộc chủ sở hữu sống lâu. Actor streaming là biểu diễn tạm; mỗi lần trở lại cần kiểm nguồn, cấp activation mới và phục hồi từ ledger, không từ local state cũ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt định danh nghiệp vụ, reference tới UObject, vòng đời Actor và vòng đời trạng thái của ứng dụng.
- Chọn nơi giữ tiến độ khi một sublevel bị gỡ nhưng persistent world vẫn còn.
- Tránh reference chéo ngoài ý muốn bằng schema chỉ chứa giá trị và việc resolve Actor trong phạm vi lời gọi hữu hạn.
- Xây giao thức bind, phục hồi, đọc lại và thu hồi quyền cho hai hiện vật trong vùng có thể unload.
- Ngăn view cũ, lần bấm lặp và dữ kiện của đợt nạp trước sửa tiến độ hiện tại.
- Tách xác nhận trạng thái streaming, sự hiện diện của Actor, hình hiển thị và trải nghiệm đọc của người dùng.
- Lập bộ ca có load, unload, reload, lỗi nguồn và callback muộn mà không tự nhận đã chạy engine.

Bài dùng Blueprint trong chương Thế giới và streaming của module Unreal Engine. Tên hàm/struct riêng là đặc tả do bài tạo, không phải node tích hợp sẵn.

**Giới hạn xác nhận:** chưa tạo/build/chạy project, đóng gói, đo memory hoặc quan sát người dùng. Runtime giữ **NOT RUN**; thông số dưới đây là điều kiện fixture, không phải mặc định hay cam kết của engine.

## 1. Bốn thứ dễ bị gọi chung là “hiện vật A”

| Lớp | Ví dụ | Có thể còn ý nghĩa sau unload không? |
|---|---|---|
| Định danh | ExhibitId=A, ContentRevision=R01 | Có, nếu hợp đồng nội dung còn đúng |
| Bản ghi ứng dụng | A đã được ghi nhận, RowRevision=1 | Có, trong phạm vi persistent world của bài |
| Instance biểu diễn | BP_StreamExhibit cụ thể trong cánh | Không được giả định còn sử dụng được |
| Snapshot giao diện | Tiêu đề A của Activation=3, ViewSerial=8 | Chỉ là dữ kiện của mốc đã cấp, không tự gia hạn |

Dùng ID A/B cố định, không dùng Actor Label, Display Name hoặc Actor reference làm khóa phiếu.

NOTED chỉ nghĩa người dùng bấm Ghi nhận sau khi mở nội dung, không chứng minh đã đọc hiểu; log dùng CONTENT_OPENED và NOTED.

### 1.1. Độ bền cần được nói rõ

Phiếu ở lại khi **sublevel** của cánh được unload. Phiếu không được hứa sống qua Open Level, đóng ứng dụng, máy khác hay tài khoản khác. BP_VisitLedger nằm trong persistent level của cùng một world; world kết thúc thì phiếu RAM kết thúc.

## 2. Vòng đời Actor không đồng nhất với thu hồi bộ nhớ

EndPlay có thể do unload, Destroy hoặc world kết thúc; không tự gán nguyên nhân. Xem [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6).

Tài liệu cũng nêu reload nhanh có thể tái dùng object với local state cũ. Fixture vì thế luôn PreparePresentation theo ledger cho activation mới.

Ba ranh giới cần giữ riêng:

1. **Quyền ứng dụng đã đóng:** ngay khi bắt đầu unload, không nhận thao tác vào hiện vật nữa.
2. **Engine báo level không còn loaded/visible:** phải được đọc lại, không suy từ một nút vừa bấm.
3. **Bộ nhớ đã được thu hồi:** cần công cụ đo riêng; bài không xác nhận bằng hai bool trên.

Không ép GC để tạo object mới. Thiết kế phải đúng với cả instance mới lẫn instance được dùng lại; memory cần đo riêng.

### 2.1. Reference mạnh, yếu và mềm giải quyết các việc khác nhau

Trong C++, reference mạnh được engine theo dõi có thể ảnh hưởng tới GC; weak object pointer dùng để quan sát mà không giữ object sống như reference mạnh. Soft reference mô tả đường tới asset/object và có thể cần resolve/load; nó không phải giấy phép sử dụng một Actor đã rời gameplay.

Blueprint của bài không giữ Actor cánh trong ledger/widget; chỉ resolve trong hàm đồng bộ. TWeakObjectPtr nếu mở rộng C++ vẫn cần token và cổng vùng; không thay UObject bằng TSharedPtr.

## 3. Kiến trúc: tiến độ lâu hơn cách biểu diễn

Fixture chọn classic streaming một cánh để cô lập lifetime. Với World Partition, hướng state vẫn hữu ích nhưng cổng cell/source cần thiết kế lại.

```mermaid
flowchart TD
    A[Ý định từ Widget] --> B{Đúng PC và view?}
    B -->|Không| C[REJECT không sửa phiếu]
    B -->|Có| D{Loại thao tác}
    D -->|Load| E[Gửi một yêu cầu nạp]
    E --> F[Đợi ack và trạng thái engine]
    F --> G[Resolve đúng hai Actor]
    G --> H[Cấp activation mới]
    H --> I[Phục hồi từ ledger và đọc lại]
    I --> J[Vùng Available]
    D -->|Mở hoặc Ghi nhận| K[Resolve mới trong hàm]
    K --> L[Kiểm identity và activation]
    L --> M[Đọc phiếu hoặc commit một lần]
    M --> N[Công bố snapshot giá trị]
    D -->|Unload| O[Thu hồi quyền và xóa view]
    O --> P[Gửi một yêu cầu gỡ]
    P --> Q[Đợi trạng thái Off]
    Q --> R[Phiếu giữ nguyên ở Absent]
    R --> E
    J --> K
```

Các đường load/unload là bất đồng bộ; các hàm sửa phiếu, tạo snapshot và restore hai panel là đồng bộ, không Delay. Không đặt latent node bên trong transaction dữ liệu. Chỉ một operation streaming được phép mở; không có hàng đợi ngầm.

## 4. Sản phẩm mẫu: Museum Durable Note Lab

### 4.1. Danh mục asset và ranh giới level

| Nguồn | Vị trí | Vai trò |
|---|---|---|
| L_MuseumNotes_P | Persistent, không World Partition | Sàn, camera, PC, ledger và HUD |
| L_MuseumNotes_Wing | Sublevel, streaming type Blueprint | Hai BP_StreamExhibit và đồ trang trí của cánh |
| GM_MuseumNotes | Gán cho P | Chọn PC và Pawn quan sát |
| PC_MuseumNotes | World hiện tại | Tạo widget, route ý định, đóng UI |
| BP_VisitLedger | Một instance trong P | Chủ tiến độ, streaming operation, activation |
| BP_StreamExhibit | Hai instance trong Wing | Hiển thị ID/nội dung/trạng thái đã phục hồi |
| WBP_MuseumNotes | Do PC tạo | Chỉ giá trị và button request |
| Các Enum/Struct | Content của project | Schema rõ, không chứa Actor cho dữ liệu bền |

Maps ở /Game/MuseumNotes/Maps, WingName=L_MuseumNotes_Wing, không có map trùng tên. Cook/package inclusion cần kiểm riêng.

Trong Levels window của P, thêm Wing Existing Level, đổi Streaming Method sang Blueprint, Initial Loaded=false và Initial Visible=false. Không Always Loaded. Gỡ mọi streaming volume liên kết và mọi Level Blueprint tự load/unload. World Settings của cả hai không chuyển thành WP giữa bài.

### 4.2. Layout nhỏ, không dựa vào di chuyển để nhận action

Persistent có sàn cube tâm (0,0,-20), kích thước đầy đủ (1400,1800,40), BlockAll; PlayerStart/camera quan sát ở (0,-600,160), nhìn +Y. Pawn là camera tĩnh, không có movement hoặc gameplay item. PC dùng UI Only khi widget mở.

Wing có hai bục trang trí tâm (-240,300,45) và (240,300,45), kích thước (180,180,90). Hai panel đặt lần lượt ở (-240,300,150) và (240,300,150), TextRender hướng về camera. Mesh/Text không collision và không Tick; không cần query bề mặt hoặc phạm vi đọc trong bài này.

### 4.3. Nguồn nội dung cố định

| ExhibitId | ContentRevision | Title | Body |
|---|---|---|---|
| A | R01 | Gốm: dấu của bàn tay | Quan sát các đường vân trên mẫu gốm cách điệu. |
| B | R01 | Dệt: nhịp của sợi | So sánh hai nhịp lặp trên mẫu vải cách điệu. |

Trên mỗi instance BP_StreamExhibit, gán đúng ID và bốn trường nguồn. Không ghép Title từ Actor Label. RegionKey=MUSEUM_WING và SourceRevision=MDN-R01. Cả hai cùng class, một ID một instance trong loaded level của Wing.

Catalog Manager giữ đúng A/B và nội dung bảng làm oracle. Đổi nội dung phải tăng revision có chủ đích, không tự nhận mọi câu Panel trả.

### 4.4. Quyết định thiết kế và đánh đổi

| Quyết định | Lý do | Điều phải kiểm |
|---|---|---|
| Ledger trong P | Vòng đời bao phủ nhiều đợt hiện diện của Wing | Ledger không lỡ thuộc Wing |
| Tiến độ bằng ID và bool | Không cần giữ Actor để nhớ một lựa chọn | ID đúng schema, không trùng |
| Resolve mới trong hàm | Không dùng cache từ activation cũ | Membership và số lượng trước mỗi action |
| Activation cấp từ Manager | Không phụ thuộc object mới hay BeginPlay sạch | Token đổi qua reload, phiếu không bị reset |
| Thu hồi quyền trước unload | UI ngừng sử dụng nội dung ngay tại ý định hợp lệ | View cũ bị từ chối cả khi object chưa GC |
| Commit dữ liệu trước Present | Lỗi render không xóa ghi nhận đã chấp nhận | Fault phải giữ phiếu và báo phần chưa xác nhận |
| Không SaveGame | Bài cô lập unload trong cùng world | Không hứa bền qua tắt game |

Bàn giao map/graph, membership manifest, report từng ca và Unknowns; ảnh có hai dấu tick chưa đủ.

### 4.5. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–13 triển khai cùng một Museum Durable Note Lab: biên soạn nguồn → mở owner bền → xác nhận Absent → nạp và bind → mở nội dung rồi commit → thu hồi quyền và gỡ → khôi phục activation mới. Người nhận phải dựng được cả đường ấy từ hai map, catalog và schema đã nêu, không chỉ sao một node Load hoặc giữ hai dấu tick trên HUD.

| Cổng bàn giao | Bằng chứng cần nối với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Membership P/Wing, hai ID/revision, catalog và ba đường latent đúng MDN-R01 | Sửa nguồn trước world mới; không lấy Actor ngoài Wing bù cặp thiếu |
| Owner và Boot | Một ledger/PC/Pawn đúng hai chiều, khởi tạo phiếu một lần, ack và hai Off mẫu tăng | Giữ lỗi setup; chưa có vùng sẵn sàng hoặc tiến độ đã giữ qua unload |
| Nạp và phục hồi | OpSerial, L/V/P, membership, activation mới và readback cả A/B cùng ledger | Giữ Binding/Fault; một panel đúng không bù panel còn lại |
| Mở và ghi nhận | ViewSerial/token còn hiệu lực, phiếu trước–sau, ActionSerial và kết quả trình bày tách biệt | REJECT không commit; lỗi sau commit không bị đổi tên thành từ chối trước commit |
| Gỡ và nạp lại | Thu hồi view trước send, OpBeforeState, Off được xác nhận rồi restore theo token mới | Giữ timeout hoặc sai khác; không dùng object cũ hay default mới thay chuỗi bằng chứng |
| Đóng và chuyển giao | Một terminal, timer/widget đúng owner đã dọn, report/revision và Unknowns còn đọc được | Chưa quan sát thì giữ NOT RUN; không suy GC, memory hoặc đọc hiểu từ flags |

Bảy quyết định ở mục 4.4 có dấu vết đối chiếu ngay: membership bảo vệ nơi giữ phiếu; schema bảo vệ dữ liệu thuần; fresh-resolve bảo vệ ranh giới instance; activation bảo vệ quyền; thứ tự revoke bảo vệ cửa sổ unload; hai kết quả commit/presentation bảo vệ ghi nhận đã nhận; phạm vi cùng world bảo vệ lời hứa độ bền. Mỗi quyết định có chi phí thêm guard hoặc report, đổi lại không phụ thuộc một ảnh trông đúng.

**Ngoại lệ cần bàn giao rõ:** đã commit A rồi panel mất trước readback. Phiếu A vẫn true; báo COMMITTED_PRESENTATION_UNCONFIRMED và Fault, clear view, không nhận retry như lần ghi đầu. Nếu chỉ có ảnh mất chữ mà thiếu phiếu/report thì chưa xác nhận được commit. Đây là tiêu chí để triển khai và kiểm, không phải kết quả engine đã chạy.

## 5. Schema: dữ liệu nào được phép sống lâu?

Tạo Enum E_NoteStage: Boot, Absent, Loading, Binding, Available, Unloading, Fault, Closed. Tạo E_NoteAction: LoadWing, UnloadWing, OpenA, OpenB, NoteA, NoteB, Close. Không biến byte tùy ý thành Enum bằng index.

Các struct dưới đây chỉ chứa Name, String/Text, Bool, Integer và số thời gian. Không có Object, Actor, Component, Widget, Interface reference, Soft Object Reference hoặc delegate.

### 5.1. F_ExhibitNote — phiếu có thẩm quyền

| Field | Kiểu / đầu kỳ | Ý nghĩa |
|---|---|---|
| ExhibitId | Name A/B | Khóa ổn định theo catalog |
| bNoted | Bool false | Người dùng đã Ghi nhận trong world này |
| RowRevision | Integer 0 | Tăng đúng lần chuyển false→true |
| NotedActionSerial | Integer 0 | Ý định đã commit, 0 là chưa có |
| ContentRevision | String R01 | Phiếu đang nói về phiên bản nội dung nào |

Notes là array hai phần tử theo thứ tự A, B. Không cho UI thêm/xóa hàng. GetNoteIndex nhận Name, dùng Switch A/B và trả Found=false với mọi tên khác; không mặc định tên lạ thành A. Mọi phép Get array có kiểm Is Valid Index.

GlobalStateRevision bắt đầu 0, tăng mỗi first-note. LastNotedId bắt đầu None, chỉ đổi khi first-note được commit; nhấn lại một hiện vật đã ghi không kéo “checkpoint” về nó. NotedCount là tổng bool tính lại từ Notes, không phải counter tăng độc lập.

### 5.2. F_ContentView — một quyền dùng snapshot hữu hạn

| Field | Khi rỗng | Khi mở nội dung |
|---|---|---|
| bOpen | false | true |
| WorldEpoch | 0 | Epoch của ledger hiện tại |
| Activation | 0 | Đợt Available đã phục hồi |
| ViewSerial | 0 | Mã tăng mỗi lần mở được chấp nhận |
| ExhibitId | None | A hoặc B |
| Title/Body | Chuỗi rỗng | Bản sao từ nguồn đã kiểm |
| StateRevisionAtOpen | 0 | GlobalStateRevision hiện tại |
| bNotedAtOpen | false | Giá trị phiếu tại thời điểm mở |
| ObservedAtGameTime | 0 | Mốc đọc engine, không phải giờ người dùng hiểu |

Manager giữ CurrentView. Widget giữ LastSnapshot chỉ để vẽ và đưa ExpectedViewSerial/Activation/StateRevision khi bấm Ghi nhận. Tất cả trường quyền phải khớp; lấy mỗi Id từ view cũ chưa đủ.

Sau một commit, unload, Fault hoặc Close, gọi ClearContentView với lý do; không chỉ ẩn TextBlock mà vẫn giữ bOpen=true. ViewSerialCounter không lùi về 0 trong cùng session; CurrentView rỗng có ViewSerial=0, counter tiếp tục tăng.

### 5.3. F_PanelState — giá trị readback của hiện vật

Panel trả struct gồm RegionKey, ExhibitId, SourceRevision, ContentRevision, Title, Body, bBound, BoundEpoch, BoundActivation, bDisplayedNoted, DisplayRowRevision và bEnding. Đây là lời mô tả state của graph; riêng bDisplayedNoted chưa chứng minh pixel hiển thị đúng.

PreparePresentation nhận Epoch, Activation, CatalogRow và NoteRow; trả Accepted/Reason cùng F_PanelState. ReadPresentation không tham số, chỉ sao local state. ApplyNote nhận Epoch, Activation, NoteRow; chỉ đổi phần trình bày trạng thái nếu token/source còn hợp lệ.

Không trả Actor reference nằm trong struct. Caller đã có reference tạm làm target trong phạm vi hàm. Để report chỉ chứa giá trị có thể đọc lại sau unload.

### 5.4. Biến của Manager

```text
Catalog[2], Notes[2]                    // fixed-size value arrays
Stage = Boot
WorldEpoch = 1                         // một session cho một world
ActivationCounter = 0
ActiveActivation = 0
ActionSerialCounter = 0
ViewSerialCounter = 0
GlobalStateRevision = 0
LastNotedId = None
CurrentView = empty

OwnerPC = None                         // chỉ reference hạ tầng trong P
PulseHandle = invalid
PulseCount = 0
PrevPulseTime = unset
SessionStartGameTime = 0

OpSerial = 0
OpKind = None                          // BootOff / Load / Unload
OpStartTime = 0
OpAck = false
StableSamples = 0
LastStableTime = unset
bOperationTerminal = false
CloseReason = empty
LastActionReason = empty
LastObservedL = false
LastObservedV = false
LastObservedP = false

EventRows = empty                      // chỉ giá trị
EventCapacity = 1024
MaxPulses = 1200
MaxSessionGameSeconds = 300
PulsePeriod = 0.25
MaxPulseGap = 1.0
OperationDeadline = 12.0
```

WorldEpoch=1 chỉ dùng cho một session không reopen trong world này; không nhận dữ kiện xuyên world hoặc network.

### 5.5. Event row và ngân sách ghi

F_NoteEvent có Sequence, GameTime, ActionSerial, OpSerial, StageText, Kind, Reason, ActiveActivation, GlobalStateRevision, NotedA, NotedB, LastNotedId, L/V/P, Ack và Id tùy sự kiện. Không chứa reference hoặc địa chỉ bộ nhớ.

AppendEvent kiểm capacity trước Add. Poll chỉ ghi trong operation hữu hạn; Available ghi transition/lỗi, không log liên tục mọi panel.

Trước action có mutation, ReserveRows(4) xác nhận đủ chỗ cho action/commit/presentation/result. Nếu không đủ, vào Fault BUFFER_LIMIT trước commit. Dành riêng biến LastTerminalSummary nằm ngoài EventRows để vẫn nêu được Fault khi mảng đầy; không cố Add thêm rồi vượt capacity. Event limit là giới hạn fixture, không phải cơ chế lưu log bền.

## 6. BP_StreamExhibit: biểu diễn có thể bị bỏ đi

### 6.1. Component và nguồn

Tạo Actor Blueprint BP_StreamExhibit với SceneRoot, StaticMesh trang trí, Text_Title, Text_Body, Text_Status. Tắt Tick, collision và auto receive input. Ba TextRender giữ kích thước/chữ rõ để người dựng quan sát; không dùng màu làm tín hiệu duy nhất.

Biến instance-editable: RegionKey, ExhibitId, SourceRevision, ContentRevision, Title, Body. Biến runtime: bBound=false, BoundEpoch=0, BoundActivation=0, bDisplayedNoted=false, DisplayRowRevision=0, bEnding=false. Không có Notes array trong Panel.

Event BeginPlay chỉ gọi LocalNeutral("Chưa được bind") và đặt bEnding=false. Không gọi ghi tiến độ ở đây. Không tự tăng số lần ghi nhận, không tự nhận mình là current activation và không lấy default bDisplayedNoted làm phiếu đã lưu.

### 6.2. ValidateSource và LocalNeutral

ValidateSource đối chiếu ID có trong A/B, RegionKey và SourceRevision đúng MDN-R01, ContentRevision=R01, Title/Body đúng catalog nhận vào. Cần đủ TextRender component và Is Valid chúng trước Set Text.

LocalNeutral nhận StatusText. Đặt bBound=false, BoundEpoch=0, BoundActivation=0; bDisplayedNoted=false và DisplayRowRevision=0 chỉ là state trình bày local. Set Text_Status bằng StatusText, không sửa Title/Body nguồn hoặc gửi gì lên ledger. Nếu component mất, ghi local error, không giả đã vẽ được.

LocalNeutral không xóa bản ghi Manager. Khi EndPlay, có thể không còn cơ hội quan sát chữ trung tính; tác dụng quan trọng là đóng local quyền và không tiếp tục công việc.

### 6.3. PreparePresentation phải làm việc cả với object được dùng lại

Đây là Function đồng bộ, đầu ra mặc định Accepted=false. Caller là Manager; thêm input CallerLedger kiểu BP_VisitLedger chỉ dùng để kiểm lời gọi. Panel không lưu CallerLedger thành member.

```text
PreparePresentation(CallerLedger, Epoch, Activation, CatalogRow, NoteRow)
  Output Accepted=false, Reason=UNSET
  IsValid(CallerLedger) và CallerLedger.CanBindNow(Epoch,Activation) ?
  Epoch>0, Activation>0 ?
  CatalogRow.Id == self.ExhibitId == NoteRow.ExhibitId ?
  NoteRow.ContentRevision == self.ContentRevision ?
  ValidateSource(CatalogRow) ?
  Mọi guard sai: LocalNeutral(Bind lỗi), return Reason cụ thể

  // bỏ local state của đợt hiện diện trước, dù object address có trùng
  bEnding=false
  bBound=false
  BoundEpoch=0
  BoundActivation=0

  Set Text_Title = Title
  Set Text_Body = Body
  Set Text_Status = NoteRow.bNoted ? "Đã ghi nhận" : "Chưa ghi nhận"
  bDisplayedNoted = NoteRow.bNoted
  DisplayRowRevision = NoteRow.RowRevision
  BoundEpoch=Epoch
  BoundActivation=Activation
  bBound=true
  Return Accepted=true, Reason=PREPARED, ReadPresentation()
```

CanBindNow là hàm của Manager chỉ true khi Stage=Binding, WorldEpoch và ActiveActivation khớp, owner đúng và chưa Closed/Fault. Nó không sửa state. Panel kiểm để caller vô tình dùng đường Prepare trong Available bị từ chối.

### 6.4. ApplyNote và ReleasePresentation

ApplyNote đầu ra mặc định false. Kiểm CallerLedger đang ở Available, Epoch/Activation khớp local, bBound=true, bEnding=false, ID/revision khớp NoteRow. Kiểm NoteRow.RowRevision không nhỏ hơn DisplayRowRevision. Nếu cùng revision nhưng bNoted khác, báo REVISION_VALUE_CONFLICT, không tự chọn true.

Sau guard, Set Text_Status theo NoteRow, sao bDisplayedNoted và DisplayRowRevision, trả readback. Nó không sửa Manager. Khi Manager đã commit mà ApplyNote hỏng, ledger vẫn có bNoted=true; Fault ghi riêng phần presentation chưa xác nhận.

ReleasePresentation nhận Epoch/Activation. Nếu token đúng local thì LocalNeutral("Cánh không sẵn sàng"), trả Released=true. Nếu không đúng trả STALE_RELEASE và không xóa state của token mới. Không gọi manager từ đây; không có delegate vòng ngược.

Event EndPlay: đặt bEnding=true trước, gọi LocalNeutral, không Save/Commit, không Reset ledger và không khẳng định GC đã xong. Panel không có timer, callback latent hoặc input cần tháo. Mở rộng resource thì dọn đúng handle/owner, không toàn world.

### 6.5. Vì sao không “save state trong EndPlay”?

Mở A rồi unload trước Note phải giữ Notes[A]=false. EndPlay không được tự suy “đã mở” thành “đã ghi nhận”.

## 7. ResolvePair: không lưu một target rồi dùng mãi

### 7.1. Lấy level và tập ứng viên đúng ngữ cảnh

ResolvePair đồng bộ, không latent hoặc event đổi streaming; trả Success/Reason, A/B refs **local của caller** và readback giá trị. Không gán reference vào member.

1. Gọi Get Streaming Level với WingName trong world của Manager; Is Valid.
2. Đọc một lần Is Level Loaded, Is Level Visible và Is Streaming State Pending vào local L/V/P.
3. Chỉ tiếp tục khi L=true, V=true, P=false.
4. Get Loaded Level, kiểm Is Valid; gọi Get All Actors Of Class(BP_StreamExhibit).
5. Với từng Actor hợp lệ, lấy Get Level và chỉ xét Actor có level bằng LoadedLevel.
6. Kiểm tổng số đúng hai; phân ID A/B duy nhất; source/các component đúng schema.
7. Không bỏ một Actor sai ID để giữ lại hai Actor “đẹp”; một Actor thứ ba trong Wing làm fixture sai.

Không dùng thứ tự discovery để chọn A/B. Get All Actors có chi phí; fixture chỉ hai Actor, không là khuyến nghị scan mọi Actor mỗi Tick trong world lớn.

### 7.2. Hai chế độ của cùng kiểm tra

ResolveForBinding chỉ cần metadata/component, không đòi bBound. ResolveAvailable còn đòi ReadPresentation của cả A/B có bBound=true, bEnding=false, BoundEpoch/BoundActivation đúng và bDisplayedNoted/DisplayRowRevision đúng Notes tương ứng.

ResolveAvailable kiểm cả cặp: Available nghĩa hai panel đều đúng. Readiness từng phần là hợp đồng khác, không tự bỏ B lỗi để cho A hoạt động.

### 7.3. Phạm vi reference tạm

LocalA/LocalB và array tạm không vượt qua Delay/Timer hoặc thành member. ResolvePair trả A/B cho **caller đồng bộ** như mục 7.1; không xóa output trước khi caller nhận. Sau khi caller hoàn tất restore/action/readback trong cùng hàm, caller đặt refs local về None và clear array tạm trước khi kết thúc. Không giữ chúng cho pulse hoặc operation sau.

## 8. Boot của Manager và quyền sở hữu hạ tầng

### 8.1. Không dựa vào thứ tự BeginPlay giữa Actor

PC_MuseumNotes tạo WBP_MuseumNotes bằng Create Widget, Owning Player=self. Get All Actors Of Class(BP_VisitLedger), yêu cầu đúng một Manager; PC gọi InitializeOwner(self, Widget). Không dùng Get Actor Of Class rồi chấp nhận bất kỳ instance đầu tiên.

InitializeOwner chỉ nhận khi Stage=Boot, OwnerPC=None, CallerPC hợp lệ thuộc world này và CallerPC.GetPawn có controller đúng chính PC. Pawn và widget đều ở hạ tầng P. Manager lưu OwnerPC, không lưu widget; mọi PublishSnapshot gọi OwnerPC.ShowSnapshot nhận struct giá trị. PC kiểm ManagerRef==caller trước khi vẽ.

Nếu PC đến trước BeginPlay Manager, hàm InitializeOwner vẫn phải gọi InitializeValueStateOnce tường minh. Hàm này có bValueStateInitialized guard, điền hai Notes ban đầu và counters một lần. BeginPlay cũng gọi hàm ấy nhưng không reset nếu đã có; không có hai đường reset phiếu.

Tạo đúng một timer trên Manager: Set Timer by Function Name, FunctionName=LabPulse, Time=0.25, Looping=true, Max Once Per Frame=true, initial delay=0.25, variance=0. Lưu handle, đọc Game Time in Seconds cho SessionStartGameTime và PrevPulseTime. Timer không là đồng hồ độ chính xác 0.25 tuyệt đối; mỗi pulse lấy Now thực.

Close clear đúng PulseHandle; Widget không tạo timer và không dọn timer của PC/công cụ khác.

### 8.2. Boot xác nhận Absent thay vì tin Initial Loaded

Sau validate catalog, notes và Wing streaming object, gọi BeginOperation(BootOff). OpSerial tăng, OpStartTime=Now, OpAck=false, StableSamples=0, bOperationTerminal=false; Stage vẫn Boot. Ghi BOOT_OFF_SENT rồi gọi custom event SendBootOff.

SendBootOff chứa một node Unload Stream Level riêng, LevelName=WingName, Should Block on Unload=false. Từ Completed đi vào OnBootOffAck. Đây không là Function vì node latent cần đường Event Graph. Không gửi lại mỗi pulse.

OnBootOffAck chỉ đặt OpAck=true nếu Stage=Boot, OpKind=BootOff, bOperationTerminal=false và chưa Closed. Ghi ACK; không tự đổi Stage=Absent. Nếu sau Fault/Closed, không sửa Notes/view/Stage; ghi LastLateCallbackKind riêng nếu còn owner, không cố Add vào mảng đã đóng.

LabPulse chờ cả ack và trạng thái Off hai lần ở GameTime khác nhau. Off là L=false, V=false, P=false. Không đòi Get Loaded Level bằng None làm bằng chứng GC. Khi đạt, CompleteOperation(BOOT_ABSENT), Stage=Absent, ActiveActivation=0, publish “Cánh chưa nạp; tiến độ 0/2”.

Tên map sai thì lỗi trước gửi; hết hạn thì Fault. Không dùng Delay cố định thay readback và không mở trực tiếp Wing làm setup.

### 8.3. Cổng chung cho action

RequestAction nhận CallerPC, ActionEnum, ExpectedViewSerial, ExpectedActivation, ExpectedStateRevision. Widget gửi mọi tham số từ snapshot nó đang vẽ; Load/Unload không cần có view nhưng vẫn qua caller guard.

Đầu vào mặc định Accepted=false. Trước hết kiểm CallerPC==OwnerPC, Is Valid OwnerPC và đúng hai chiều PC–Pawn. Route Close riêng tới CloseSession để nhánh Fault vẫn đóng được như mục 12; Closed trả ALREADY_CLOSED, không mở lại phiên. Với các action còn lại mới yêu cầu Stage không Closed/Fault, bInAction=false và đủ reserve rows. bInAction được bật sau guard và hạ trên **mọi** nhánh return. Function không latent; event streaming được gọi sau đã chốt state.

ActionSerialCounter chỉ tăng cho action đi qua caller/lifecycle guard, kể cả một business REJECT như BUSY để có thể đối chiếu ý định hợp lệ. Guard caller sai không được cho caller tác động counter nội bộ. ActionSerial và OpSerial có nghĩa khác nhau.

| Action | Stage được nhận | Tác dụng |
|---|---|---|
| LoadWing | Absent | Mở một operation Load |
| UnloadWing | Available | Thu hồi quyền, mở một operation Unload |
| OpenA/OpenB | Available | Resolve mới, tạo CurrentView |
| NoteA/NoteB | Available | Kiểm snapshot, resolve mới, ghi một lần |
| Close | Mọi stage chưa Closed | Đóng quyền/UI/timer; không hứa hủy engine |

Load ở Available trả ALREADY_AVAILABLE, không bind lại hoặc reset phiếu. Unload ở Absent trả ALREADY_ABSENT. Khi Loading/Binding/Unloading, mọi action trừ Close trả BUSY. Không queue một Note để tự chạy sau load; người dùng phải bấm lại khi có snapshot Available.

## 9. Load: đợt hiện diện mới không phải phiếu mới

### 9.1. Gửi một lần và giữ operation tách khỏi nội dung

StartLoad thực hiện trong RequestAction khi Stage=Absent. Gọi FreshStreamingSnapshot trước; cần Off. Nếu world đã drift sang Loaded do script khác, Fault EXTERNAL_STREAMING_DRIFT thay vì hợp thức hóa nó bằng “đã ở đó”.

ClearContentView("Đang nạp"), ActiveActivation=0; BeginOperation(Load), Stage=Loading. Event SendLoad có duy nhất một node Load Stream Level, WingName, Make Visible After Load=true, Should Block on Load=false. Completed vào OnLoadAck.

OnLoadAck chỉ đặt OpAck khi đúng Loading/Load và operation chưa terminal. Không lấy việc Completed đã nối dây làm bằng chứng callback đã chạy trong một test. Report có LoadSent và LoadAckObserved riêng.

### 9.2. LabPulse: thời gian và mẫu ổn định

Mỗi pulse:

```text
LabPulse:
  Nếu Stage==Closed: return
  Kiểm OwnerPC và world/Pawn ownership; sai -> EnterFault(OWNER_LOST)
  Now = Get Game Time in Seconds
  Nếu Now < PrevPulseTime: EnterFault(TIME_REVERSED)
  Gap = Now - PrevPulseTime
  Nếu Gap<=0: return                         // không đếm cùng mốc làm mẫu thứ hai
  Nếu Gap>MaxPulseGap: EnterFault(OBSERVATION_GAP)
  PrevPulseTime=Now; PulseCount += 1
  Nếu PulseCount>MaxPulses hoặc Now-SessionStart>=300:
      CloseSession(SESSION_LIMIT); return

  FreshStreamingSnapshot -> L,V,P,Valid
  Nếu không Valid: EnterFault(STREAMING_OBJECT_MISSING); return

  Nếu Stage trong Boot/Loading/Unloading:
      Nếu Now-OpStartTime > 12: EnterFault(OP_TIMEOUT); return
      Desired = Stage==Loading ? (L && V && !P) : (!L && !V && !P)
      Nếu !OpAck hoặc !Desired:
          StableSamples=0; LastStableTime=unset
      Ngược lại:
          Nếu LastStableTime unset hoặc Now>LastStableTime:
              StableSamples += 1
              LastStableTime=Now
      Ghi poll row còn capacity
      Nếu StableSamples>=2: FinishDesiredState()
      return

  Nếu Stage==Available:
      AuditAvailablePair()
  Nếu Stage==Absent và (L hoặc V hoặc P):
      EnterFault(EXTERNAL_STREAMING_DRIFT)
```

Hai mẫu chỉ qua cổng quan sát hữu hạn; action vẫn kiểm mới. Deadline được xét trước success, mẫu muộn không cứu operation.

Gap dùng game time, không là wall clock. Max Once Per Frame và Now tăng ngăn nhiều callback cùng frame thành nhiều mẫu; version thiếu pin phải ghi rõ.

### 9.3. Binding hai hiện vật với activation mới

FinishDesiredState khi Loading đạt cổng: Stage=Binding, ActivationCounter tăng sau kiểm chưa tràn Integer; ActiveActivation=ActivationCounter. Chưa publish Available.

1. ResolveForBinding lấy cặp local đúng Wing và catalog.
2. Sao Notes[A/B] vào local restore rows; không sửa Notes.
3. Gọi PreparePresentation trên A rồi B với cùng WorldEpoch/ActiveActivation và catalog/row tương ứng.
4. Kiểm Accepted cả hai, ReadPresentation trả mọi field khớp, component còn hợp lệ.
5. Gọi ResolveAvailable lần nữa sau hai Prepare để xác nhận đúng cặp và state phục hồi.
6. Chỉ khi đủ mới CompleteOperation(LOAD_RESTORED), Stage=Available, clear CurrentView và publish tổng tiến độ.

CanBindNow phải true trong bước 3; ResolveAvailable trong bước 5 cho phép một cờ nội bộ bFinalBindingAudit để đối chiếu cùng token khi Stage=Binding. Cờ chỉ true trong hàm FinishBinding, không expose cho Widget, rồi hạ trước return. Không bỏ kiểm stage toàn bộ ResolveAvailable chỉ để “cho code chạy”.

Nếu một panel fail, Manager đóng ActiveActivation về 0 trước khi công bố lỗi, gọi ReleasePresentation với token vừa cấp cho các panel local còn hợp lệ rồi EnterFault(BIND_RESTORE_FAILED). Notes không đổi. Một panel đúng không bù một panel sai; người dùng thấy vùng không sẵn sàng, không thấy nửa trạng thái được gọi Available.

### 9.4. CompleteOperation phải có một terminal

CompleteOperation chỉ nhận bOperationTerminal=false. Đặt true trước AppendEvent SUMMARY để chống đường lặp, ghi OpKind/OpSerial/Ack/LVP/phiếu trước–sau và kết quả restore. Không tăng tiến độ trong hàm này.

Không gọi CompleteOperation lần hai từ Completed pin. Pin ack và poll có vai trò khác nhau. Report cuối của operation giữ các giá trị chụp, không để timer sau ghi đè LastSummary như thể operation cũ đổi kết quả.

## 10. Mở nội dung và Ghi nhận: transaction theo ID

### 10.1. OpenExhibit tạo view từ nguồn mới

OpenA/OpenB ánh xạ Enum thành ID bằng Switch rõ ràng. Sau cổng RequestAction, ResolveAvailable; fail thì EnterFault với Reason và giữ Notes. Thành công lấy panel local tương ứng, đọc Title/Body đã đối chiếu catalog và NoteRow hiện hành.

ViewSerialCounter tăng, tạo CurrentView mới với WorldEpoch, ActiveActivation, ID, GlobalStateRevision và thời điểm Now. Publish snapshot giá trị qua PC. Log CONTENT_OPENED. Không thay bNoted, LastNotedId hoặc RowRevision.

### 10.2. Guard của NoteExhibit

NoteA/NoteB trước mutation kiểm đủ:

- Stage=Available và ActiveActivation>0.
- CurrentView.bOpen=true, CurrentView.Id đúng action.
- ExpectedViewSerial, ExpectedActivation, ExpectedStateRevision bằng CurrentView và state Manager hiện tại.
- CurrentView.WorldEpoch=WorldEpoch.
- ResolveAvailable mới trả đúng cặp và phiếu/presentation nhất quán.
- NoteRow.ContentRevision khớp source; ledger invariant vẫn đúng.
- Đủ capacity cho commit/presentation/result và không bInAction lặp.

View sai trả STALE_VIEW/NO_OPEN_CONTENT, không tạo phiếu. ID lạ trả UNKNOWN_ID, không clamp version hoặc đoán lại payload.

Nếu NoteRow.bNoted đã true: trả ALREADY_NOTED, không tăng RowRevision/GlobalStateRevision/LastNotedId và không cấp quyền lợi thêm. CurrentView vẫn có thể giữ để đọc; report ghi một ý định nhưng state không đổi.

### 10.3. Commit trước presentation, và thừa nhận lỗi từng phần

```text
FirstNote(Id):
  BeforeNotes = Notes                         // giá trị
  BeforeGlobal = GlobalStateRevision
  BeforeCheckpoint = LastNotedId

  Candidate = NoteRow
  Candidate.bNoted = true
  Candidate.RowRevision = NoteRow.RowRevision + 1
  Candidate.NotedActionSerial = current ActionSerial
  ValidateNoteInvariant(Candidate) ?

  Notes[Index] = Candidate                    // điểm commit dữ liệu
  GlobalStateRevision += 1
  LastNotedId = Id
  ClearContentView("Đã ghi nhận; mở lại nếu muốn đọc")
  AppendEvent(NOTED_COMMITTED)

  LocalPanel.ApplyNote(self,WorldEpoch,ActiveActivation,Candidate)
  ReadPresentation và so đủ field
  Nếu thất bại:
      EnterFault(COMMITTED_PRESENTATION_UNCONFIRMED)
      // KHÔNG gán BeforeNotes trở lại và KHÔNG tự tăng lần nữa
      return Accepted=true, PresentationConfirmed=false
  PublishSnapshot(PROGRESS_CONFIRMED)
  return Accepted=true, PresentationConfirmed=true
```

Không gọi lỗi sau commit là REJECT; báo riêng dữ liệu đã nhận và presentation chưa xác nhận.

ValidateLedgerInvariant sau commit yêu cầu hai ID không trùng, revision phiếu R01, bNoted=false đi với RowRevision=0/serial=0, bNoted=true đi với RowRevision=1/serial>0, GlobalStateRevision bằng số bNoted, LastNotedId=None iff count=0 và nếu khác None thì hàng ấy true. Bài chỉ cho một chuyển false→true, không có Reset tiến độ giữa world.

### 10.4. AuditAvailablePair không tự “chữa” progress

Trong Available, pulse chạy ResolveAvailable và so giá trị. Nếu mất Actor, source drift, display drift hoặc level không còn đủ điều kiện, thu hồi activation, clear view, EnterFault. Không lấy bDisplayedNoted từ panel làm state mới; không tự gọi Prepare mỗi pulse để che việc biểu diễn đang bị sửa ngoài owner.

Audit thành công chỉ lưu LastAuditGameTime/giá trị, không refs. Giữa hai pulse có thể có drift nên mỗi action vẫn fresh-resolve.

## 11. Unload: thu hồi quyền trước, giữ phiếu sau

### 11.1. StartUnload không cần chờ Actor biến mất mới khóa view

Chỉ Available nhận UnloadWing. Fresh ResolveAvailable trước để có cặp local; lưu ClosingActivation=ActiveActivation. Sau đó theo đúng thứ tự:

1. Stage=Unloading và ActiveActivation=0: mọi cổng Open/Note đã đóng.
2. ClearContentView("Cánh đang gỡ; tiến độ vẫn giữ").
3. Chụp Notes/GlobalStateRevision/LastNotedId vào OpBeforeState thuần giá trị.
4. Gọi ReleasePresentation(WorldEpoch, ClosingActivation) trên hai local panel, ghi result; không đòi EndPlay đã xảy ra.
5. Bỏ local refs; BeginOperation(Unload), gửi node SendUnload đúng một lần.

Release thất bại không được làm ledger mất tiến độ. Trong fixture, mismatch release dẫn tới Fault trước gửi vì readiness đã trái hợp đồng; người dựng phải kiểm nguồn. Nếu đã gửi unload rồi có lỗi callback, không mở lại Available chỉ vì panel vẫn còn nhìn thấy.

SendUnload có node Unload Stream Level riêng, WingName, Should Block on Unload=false; Completed vào OnUnloadAck. Không dùng chung node BootOff.

OnUnloadAck chỉ đặt OpAck trong Unloading/Unload chưa terminal; poll đợi ack và Off qua hai mốc. Array Actor rỗng không chứng minh GC.

### 11.2. FinishUnload xác nhận cái gì?

FinishUnload so Notes hiện tại với OpBeforeState từng field, GlobalStateRevision và LastNotedId. Nếu khác, Fault LEDGER_MUTATED_DURING_UNLOAD. Không đổi nó về Before rồi im lặng: sai khác là bằng chứng cần điều tra, không được che.

Khi phiếu nguyên vẹn, CompleteOperation(UNLOADED_NOTES_RETAINED), Stage=Absent, ClosingActivation=0. Publish snapshot tổng tiến độ cùng content placeholder. Không gọi ReadPresentation trên panel cũ, không gán cached Actor vào UI.

HUD có thể hiện:

```text
Cánh: chưa nạp
Đã ghi nhận: 1/2
A: đã ghi nhận
B: chưa ghi nhận
Mốc ghi nhận gần nhất: A
Nội dung hiện tại: không khả dụng khi cánh chưa nạp
Kết quả operation: Unloaded, trạng thái engine đã đọc lại
Bộ nhớ đã thu hồi: NOT MEASURED
```

Đây chỉ là mẫu định dạng, không phải log đã chạy. Không giữ title/body cũ ở ô nội dung hiện tại khi Absent; fixture không có lịch sử đọc.

### 11.3. Reload không reset Notes

Chuỗi minh họa bằng luật, chưa chạy:

| Bước | Phiếu A/B | Activation mở | View |
|---|---|---|---|
| Boot Absent | false / false | 0 | rỗng |
| Load và restore | false / false | 1 | rỗng |
| Open A, Note A | true / false | 1 | rỗng sau commit |
| Unload bắt đầu | true / false | 0 | rỗng |
| Off được xác nhận | true / false | 0 | rỗng |
| Load và restore lại | true / false | 2 | rỗng |
| Open A rồi Note A | true / false | 2 | ALREADY_NOTED, state không tăng |

## 12. Fault, Close và callback muộn

### 12.1. EnterFault là kết thúc quyền, không phải xóa dữ liệu

EnterFault trước hết Stage=Fault, ActiveActivation=0, bOperationTerminal=true nếu operation chưa có terminal; clear CurrentView và đặt LastTerminalSummary với Reason, state commit hiện tại và phần bằng chứng còn thiếu. Nếu đang có operation đã gửi, ghi ENGINE_ACTION_MAY_CONTINUE.

Không nhận Load/Unload/Open/Note từ Fault. Chỉ Close; để sửa fixture dùng world mới. Điều này tránh tái dùng một latent operation chưa biết đã xong hay chưa. Không gửi yêu cầu ngược để “rollback engine” ngay trong Fault.

Phiếu giữ để report, không reset true về false. Với lỗi trước commit, phiếu chưa đổi; với lỗi sau commit, report đánh dấu CommitApplied=true, PresentationConfirmed=false. Hai trường hợp không được ghép thành một thông báo “thất bại” chung.

### 12.2. CloseSession phải idempotent

Close có thể tới khi Available, Loading hoặc Fault. Nếu Stage=Closed trả ALREADY_CLOSED và không sửa Notes. Lần đầu chụp trạng thái cũ, Stage=Closed trước, ActiveActivation=0, clear CurrentView, Clear and Invalidate PulseHandle, OwnerPC.ShowClosedSnapshot.

PC tháo button delegates do nó tạo, Remove From Parent đúng widget của mình, đưa input mode về Game Only nếu vẫn là PC sở hữu phiên và đã vào UI Only trước đó; Show Mouse Cursor về giá trị đã lưu lúc mở. Sau đó đặt WidgetRef/ManagerRef=None. Không đóng widget khác hoặc reset input của controller mới.

Close không gọi “Cancel Load Stream Level” tự tưởng tượng. Node đã gửi có thể hoàn tất sau Close; callback kiểm stage và bỏ qua, không publish hoặc mở phiên lại. Manager ấy không reopen. EndPlay của Manager gọi cùng CloseSession nếu chưa Closed, tránh phụ thuộc PC hay Manager kết thúc trước.

Giữ LastTerminalSummary giá trị để người dựng chụp nếu còn world; không ghi file, SaveGame hoặc log ngoài phạm vi bài. Print String bật Print to Log cho transition/action có metadata, không chứa tên người dùng.

### 12.3. Hết ngân sách cũng có kết quả rõ

MaxSessionGameSeconds hoặc MaxPulses hết thì CloseSession(SESSION_LIMIT), không tự load lại để người dùng tiếp tục mà không có audit. Buffer đầy trước mutation thì Fault BUFFER_LIMIT. Deadline streaming hết thì Fault OP_TIMEOUT; ack tới sau không đổi kết quả terminal.

Thay Time Dilation hoặc pause giữa ca phải ghi; đừng diễn giải 12 game seconds thành 12 giây đồng hồ. Muốn đo tải thực cần clocks/công cụ khác và môi trường có kiểm soát. Bài chỉ có hợp đồng chờ theo game time.

## 13. Widget, thao tác và một lần dựng đầu-cuối

WBP_MuseumNotes có Text_Region, Text_ProgressA, Text_ProgressB, Text_Checkpoint, Text_Title, Text_Body, Text_Status; Buttons_Load, Unload, OpenA, OpenB, NoteCurrent, Close. Không binding Text mỗi frame vào Actor; PC.ShowSnapshot gọi Set Text từ struct.

Khi Absent, chỉ Load và Close bật; Available bật OpenA/B và Unload; NoteCurrent chỉ bật nếu view bOpen. Loading/Binding/Unloading chỉ Close bật. Guard Manager vẫn kiểm đầy đủ ngay cả nút đã disabled: UI không là hàng rào thẩm quyền.

OnClicked NoteCurrent dùng snapshot đang vẽ để chọn NoteA/NoteB và gửi ExpectedViewSerial/Activation/StateRevision. Không đọc Manager variables trực tiếp để “làm payload mới nhất” rồi bấm trên nội dung cũ. Snapshot cũ phải thất bại thay vì được nâng quyền ngầm.

Dựng theo thứ tự:

1. Tạo maps, membership và source manifest.
2. Tạo schema không có ref trong phiếu/report.
3. Dựng Panel, Manager/invariant/ResolvePair.
4. Nối ba latent nodes và pulse.
5. Dựng restore/Open/Note/release.
6. Nối PC/HUD/Close và compile từng Blueprint.
7. Kiểm Boot/Load nền rồi reload; chưa chạy giữ NOT RUN.

## 14. Nghiệm thu: đúng trạng thái chưa đủ chứng minh bộ nhớ

Các ca độc lập ở world mới, trừ hàng ghi chuỗi. Mọi Observed hiện là **NOT RUN**. Trước biến thể phá nguồn, sao manifest; sau ca phục hồi MDN-R01, không cộng dồn ID lỗi vào ca timeout rồi tự bịa nguyên nhân.

| Mã | Setup / thao tác | Tiêu chí phải đối chiếu |
|---|---|---|
| N01 | Mở P nguồn chuẩn | BootOff gửi một lần, ack và hai Off mẫu tăng; Absent, 0/2 |
| N02 | N01 rồi Load | Một send/ack; hai On mẫu; cặp đúng membership; restore rồi Available |
| N03 | Open A, chưa Note, Unload, Load | A/B vẫn false; việc mở nội dung không là ghi nhận |
| N04 | Open A, Note A | A true/row1, B false/row0, global1, checkpoint A; một commit |
| N05 | N04, mở A lại và Note | ALREADY_NOTED; mọi revision/checkpoint giữ nguyên |
| N06 | N04, Unload rồi Load | Phiếu giữ 1/2; token mới; panel A restore true, B false |
| N07 | N06, gọi Note bằng view token đợt trước | STALE_VIEW; không commit, không tự mở nội dung |
| N08 | Open A rồi Open B, gửi payload A cũ | Snapshot A không được dùng cho B; state không đổi |
| N09 | Note A rồi Note B hợp lệ | Global2, mỗi row1, checkpoint B; unload/reload giữ 2/2 |
| N10 | Bấm Load hai lần khi Loading | Lần hai BUSY; chỉ một native send, không tăng activation hai lần |
| N11 | Bấm Note trong Unloading | REJECT; phiếu bằng OpBeforeState, view rỗng |
| N12 | ID của B sửa thành A trong nguồn | Bind fail do duplicate/missing; không Available, Notes chưa đổi |
| N13 | Thêm Panel A vào P, giữ cặp Wing đúng | Resolve chỉ xét đúng loaded level; Panel P không được chọn |
| N14 | Di chuyển B sang P, Wing chỉ còn A | PAIR_COUNT_MISMATCH; không lấy B ngoài Wing bù thiếu |
| N15 | Sửa local bDisplayedNoted trước reload | Prepare phục hồi từ ledger; không ghi ngược state local |
| N16 | Hủy B khi Available | Audit/action mới fail; clear view/Fault, phiếu giữ trước lỗi |
| N17 | Làm ApplyNote fail sau commit A | CommitApplied=true, A vẫn true; presentation chưa xác nhận, Fault |
| N18 | Close khi Loading, ack sau đó | Closed không đổi, UI/timer đã đóng; không tuyên bố hủy engine |
| N19 | Source ContentRevision sai R02 | Bind/source guard fail, không mặc định chuyển phiếu R01 |
| N20 | Giới hạn capacity nhỏ trước Note | BUFFER_LIMIT trước mutation; thiếu report không biến thành commit |
| N21 | Runtime pulse gap vượt 1.0 | Fault OBSERVATION_GAP trước success; không đếm callback bù |
| N22 | Unload sau ghi A nhưng không có ack đúng hạn | Timeout giữ phiếu và view rỗng; không báo engine Off đã xác nhận |

N15 chỉ kiểm local state; muốn chứng minh object được tái dùng cần lifecycle/identity evidence riêng.

N17 là fault injection có ghi revision test và phải phục hồi nguồn. N18/N22 chưa tái hiện thì ghi NOT REPRODUCED, không tự PASS từ graph.

Hồ sơ ca giữ engine/build/mode/revision, ledger của world, serial/token, phiếu trước–sau, send/ack, L/V/P, panel readback, terminal và bằng chứng. Object debug name không là ID.

## 15. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa và kiểm lại |
|---|---|---|
| Reload làm mất tiến độ | Phiếu nằm trong Panel hoặc BeginPlay reset owner, dữ liệu sống ngắn hơn yêu cầu | Đưa Notes vào P, initialize-once; so N04→N06 cùng ledger |
| UI gọi Actor đã unload | Widget giữ target hoặc chỉ kiểm Is Valid, khiến nội dung đợt cũ tiếp tục có quyền dù vùng đang gỡ | Snapshot chỉ giá trị; thu hồi token trước gửi unload, fresh-resolve khi action; thử N07/N11 |
| Đã EndPlay nhưng tưởng state sạch | Giả định mỗi reload tạo object/default mới nên local cũ lọt vào phiên | Prepare đặt lại tường minh theo ledger; N15 và ca lifecycle riêng |
| Có hai hiện vật A | Copy instance mà không audit ID, dẫn tới restore nhầm | Reject cả cặp, không chọn phần tử đầu; sửa ID/source rồi world mới |
| Actor P bù Actor Wing thiếu | Discovery không kiểm membership, readiness bị giả | So Actor.GetLevel với streaming.GetLoadedLevel trước phân ID; N13/N14 |
| Unload xóa luôn bNoted | EndPlay hoặc Release gửi state local ngược lên ledger, nên cleanup làm mất phiếu đã commit | EndPlay không có API commit; so từng field Notes với OpBeforeState ở FinishUnload |
| Bấm lại được tính hai lần | Counter tăng không dựa false→true hoặc payload cũ được tự làm mới, khiến một ghi nhận sinh nhiều lần đổi state | Guard view/version; ALREADY_NOTED không mutate; so revision/checkpoint trước–sau N05/N07 |
| Loaded=true là đã cho Note | Không chờ visible/pending/bind, nên action có thể dùng Actor chưa phục hồi đúng phiếu/token | Ack + L/V/P + restore/readback rồi Available; action vẫn kiểm mới |
| Mất chữ nên rollback progress | Trộn commit dữ liệu với presentation làm mất ghi nhận đã nhận | Giữ commit, báo presentation unconfirmed và Fault; N17 |
| Timeout xong tự Load lần nữa | Tái dùng latent chưa biết trạng thái, callback cũ có thể sửa operation mới | Fault không reopen; chỉ Close, world mới cho ca sau |
| Off được gọi là hết bộ nhớ | Dùng streaming flag thay công cụ GC/memory nên kết luận quá mức | Ghi Memory NOT MEASURED, không sửa GC để ép kết quả |
| Giao diện đóng nhưng timer còn gọi | Cleanup sai owner/handle hoặc callback không kiểm Closed khiến phiên đã đóng vẫn sửa report/view | Stage Closed trước, clear đúng handle, PC tháo đúng widget; đối chiếu N18 và callback muộn |

Bảng là hướng khoanh vùng, chưa là nguyên nhân đã đo. Giữ log và chỉ đổi một yếu tố mỗi ca.

## 16. Bài thực hành

Các đề độc lập, tăng từ đọc snapshot và membership tới lỗi từng phần rồi đánh giá hồ sơ. Không cộng dồn biến thể; nộp bảng trước–sau, Reason và giới hạn bằng chứng trước khi mở đáp án. Bài 5 cần thêm quyết định chấp nhận/hoãn cho từng phát biểu và dữ kiện cần thu tiếp, không chỉ chọn một mã hồ sơ.

### Bài 1 — Snapshot cũ sau reload

Notes[A]=true/row1, Notes[B]=false/row0, Global=1. View cũ của A có Activation=4, ViewSerial=12, StateRevisionAtOpen=1. Sau unload/reload, ActiveActivation=5; CurrentView rỗng. Caller gửi NoteA bằng payload cũ. Nêu kết quả, mọi field phiếu được phép đổi và thao tác người dùng cần làm nếu muốn xem A.

### Bài 2 — Ba Actor nhưng chỉ hai thuộc cánh

Discovery trả X(A, Wing), Y(B, Wing), Z(A, Persistent). Tất cả Is Valid và SourceRevision đúng. Câu hỏi thứ nhất: cặp nào được resolve? Câu hỏi độc lập thứ hai: Y được chuyển sang Persistent, Wing chỉ còn X; có lấy Y để bù không? Nêu cổng lỗi, không chỉ số lượng array toàn world.

### Bài 3 — Commit rồi mất biểu diễn

Trước action: A=false/row0, Global=0, checkpoint None. Note A qua mọi guard, commit A=true/row1/global1/checkpoint A. ApplyNote trả false vì Text_Status không hợp lệ. Một người đề nghị rollback phiếu và yêu cầu bấm lại. Hãy viết report đúng và giải thích nguy cơ của đề nghị đó.

### Bài 4 — Object có vẻ vẫn là cái cũ

Người dựng nạp lại nhanh, thấy object debug name giống trước và bDisplayedNoted còn true trước Prepare. Ledger[A]=false. Họ muốn dùng biến local làm nguồn khôi phục vì “Actor chưa mất”. Chọn dữ liệu phải thắng, nêu bước reset/bind, đồng thời cho biết quan sát này đã chứng minh GC hay cơ chế tái dùng instance chưa.

### Bài 5 — Chọn hồ sơ đủ để kết luận

Có ba hồ sơ: H1 chỉ ảnh trước/sau unload; H2 có send/ack, L/V/P hai mốc, Notes trước–sau và restore tokens cùng ledger/revision, nhưng chưa đo memory; H3 có 2/2 ở world mới sau sửa default Notes=true, không có chuỗi commit. Lập bảng những kết luận mỗi hồ sơ hỗ trợ và còn thiếu. Chọn hồ sơ để xem xét phát biểu “tiến độ giữ qua unload trong cùng world”, không ký thay phần chưa có.

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** STALE_VIEW hoặc NO_OPEN_CONTENT theo thứ tự guard đã triển khai, tuyệt đối không commit. Notes, revisions và checkpoint giữ nguyên; có thể đổi Reason/view placeholder. Người dùng mở A bằng action mới để nhận view activation5. Nếu sau đó Ghi nhận lại, ALREADY_NOTED không tăng state.

**Bài 2.** X/Y là cặp nguồn khi cả hai thuộc loaded level của Wing; Z không tham gia. Ở tình huống thứ hai, Wing chỉ một Actor nên PAIR_COUNT_MISMATCH. Is Valid và ID không thay membership; không tạo một vùng “đủ” từ hai đơn vị vòng đời khác nhau.

**Bài 3.** CommitApplied=true, PresentationConfirmed=false, Reason=COMMITTED_PRESENTATION_UNCONFIRMED, Stage=Fault. Phiếu vẫn A=true/row1/global1/checkpoint A. Rollback vì render lỗi phủ nhận một action đã chấp nhận; retry có thể lặp quyền lợi ở hệ mở rộng. Cần giữ hai kết quả riêng, không giả pixel đã đúng.

**Bài 4.** Ledger thắng. Prepare xóa local token/state tạm rồi vẽ false/row0 và cấp token mới; không ghi local true lên owner. Tên giống nhau và biến còn giá trị chỉ là dấu hiệu cần kiểm lifecycle, chưa là phép đo GC hoặc chứng cứ identity đủ. Không cần ép GC để giải luật.

**Bài 5.** H1 hỗ trợ quan sát hình, không đủ về state/ownership. H2 là ứng viên đúng phạm vi giữ tiến độ, vẫn phải rà giá trị và sai khác từng cổng; memory chưa đo phải giữ NOT MEASURED. H3 chỉ có default mới của world khác, không chứng minh retention. Không hồ sơ nào tự chứng minh qua tắt ứng dụng, đọc hiểu hoặc không tốn RAM. Bảng quyết định tối thiểu: phát biểu giữ tiến độ cùng world → xem xét H2 sau khi xác minh cùng ledger và chuỗi first-note→Off→restore; phát biểu đã thu hồi memory → hoãn ở cả ba, cần phép đo riêng; phát biểu bền qua khởi động lại → ngoài hợp đồng, cần một thiết kế lưu bền khác. Không tự bổ sung phép đo hay lưu bền chỉ để ký hồ sơ hiện tại.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao ExhibitId khác Actor reference và tên Outliner?
2. EndPlay có đồng nghĩa GC đã thu hồi bộ nhớ và reload có local defaults sạch không?
3. Vì sao ActiveActivation bị thu hồi trước khi gọi unload?
4. Loaded/Visible và ack đã đủ công bố Available chưa?
5. Vì sao panel không lưu phiếu lên Manager ở EndPlay?
6. Sau commit dữ liệu mà presentation fail, field nào phải giữ và phải báo gì?
7. Bài này chứng minh trạng thái sống qua những ranh giới nào, và chưa chứng minh gì?

<details>
<summary>Đối chiếu tự kiểm tra</summary>

1. ID là khóa hợp đồng của nội dung; reference chỉ một object, tên Outliner phục vụ biên soạn. Thay instance hoặc rename không được đổi ý nghĩa phiếu.
2. Không. Cần phân biệt kết thúc gameplay với thu hồi memory; local có thể tồn tại khi tái dùng object. Prepare tường minh tránh phụ thuộc giả định ấy.
3. Người dùng không được tiếp tục action chỉ vì engine còn đang gỡ hoặc object chưa biến mất. Quyền ứng dụng đóng ở đầu operation, engine completion là cổng khác.
4. Chưa. Cần membership, đúng cặp/source, token, phục hồi từ phiếu và readback. Các kiểm ấy không thay quan sát pixel hoặc đo memory.
5. EndPlay là cleanup với nhiều nguyên nhân; ghi chính tại đó tạo phụ thuộc thứ tự và nguy cơ state local cũ ghi đè. Commit ngay ý định hợp lệ rõ hơn.
6. Giữ Notes/revision/checkpoint đã commit, clear view và báo presentation chưa xác nhận/Fault. Không đảo commit âm thầm hoặc nhận action lần hai như chưa có gì.
7. Thiết kế giữ qua unload/reload sublevel trong cùng P world. Chưa có bằng chứng engine chạy; chưa hứa qua world mới, khởi động lại, tài khoản, GC, network hay đọc hiểu của người dùng.

</details>

## 18. Checklist nghiệm thu / rà soát

- [ ] H1, phạm vi và nguồn A/B đúng manifest MDN-R01.
- [ ] Ledger/PC/HUD ở P, hai Panel đúng Wing; không có owner sống ngắn ngoài ý muốn.
- [ ] Phiếu, view và report chỉ chứa giá trị; Widget không giữ Actor của Wing.
- [ ] Resolve kiểm GetLevel với loaded level và phân ID không theo thứ tự array.
- [ ] Prepare phục hồi từ Notes và không dựa vào object mới hoặc BeginPlay reset.
- [ ] Một operation streaming, ba đường latent riêng; không queue/gửi trùng.
- [ ] Có ack, snapshot L/V/P và hai mốc tăng trước cổng state.
- [ ] Available chỉ sau bind/readback; action vẫn fresh-resolve.
- [ ] Unload thu hồi token/view trước gửi và giữ Notes bằng OpBeforeState.
- [ ] First-note chỉ false→true; payload cũ và ghi lặp không tăng phiếu.
- [ ] Lỗi sau commit giữ dữ liệu, báo presentation unconfirmed thay rollback ngầm.
- [ ] Timer/gap/deadline/capacity/Closed có đường terminal hữu hạn.
- [ ] Mọi ca N01–N22 có hồ sơ riêng, không lấy expected làm observed.
- [ ] Memory, pixel, trải nghiệm và độ bền qua lần chạy có nhãn bằng chứng riêng.
- [ ] Cổng bàn giao nối được source, phiếu và token trước–sau của cùng ledger; ảnh không thay report.
- [ ] Close vẫn tới đúng owner khi Fault; output resolve chỉ được giải phóng sau khi caller đồng bộ dùng xong.
- [ ] Chưa chạy giữ NOT RUN; không tự tuyên bố đã GC, đã đóng gói hoặc đã playtest.

## 19. Tài liệu tham khảo

- [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): đối chiếu EndPlay và khả năng local state còn qua nạp lại nhanh.
- [Level Streaming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine?application_version=5.6): persistent/sublevel và streaming type Blueprint.
- [LoadStreamLevel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/LoadStreamLevel?application_version=5.5), [UnloadStreamLevel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/UnloadStreamLevel?application_version=5.5): lời gọi latent gửi yêu cầu, không phải phiếu nghiệp vụ.
- [ULevelStreaming, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/ULevelStreaming?application_version=5.5): tra GetLoadedLevel, IsLevelLoaded, IsLevelVisible và IsStreamingStatePending; các getter trả loại bằng chứng khác nhau.
- [AActor::GetLevel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/GetLevel?application_version=5.5): kiểm owning level, không suy từ tên/RegionKey.
- [GetAllActorsOfClass, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetAllActorsOfClass?application_version=5.5): phạm vi discovery và lưu ý chi phí.
- [Object Pointers](https://dev.epicgames.com/documentation/unreal-engine/object-pointers-in-unreal-engine): phân biệt reference sở hữu, weak cache và soft reference; không thay cổng lifecycle ứng dụng.

Guide ghim 5.6, API 5.5 đã đối chiếu; Object Pointers không ghim hiện ở 5.9. Chưa biết engine đang cài; nếu pin/node khác, ghi version và tra API/header tương ứng.
