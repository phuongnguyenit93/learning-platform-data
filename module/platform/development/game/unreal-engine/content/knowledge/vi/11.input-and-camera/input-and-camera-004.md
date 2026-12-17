# Thay đổi mapping context khi chuyển giữa chơi, menu và điều khiển đặc biệt

> **Trọng tâm bài học:** Một phím không mang sẵn ý nghĩa “đi”, “xoay” hay “chọn mục”; ý nghĩa phụ thuộc chế độ đang được phép nhận lệnh. **Nguyên tắc cốt lõi:** Thiết kế việc chuyển chế độ như một lần bàn giao có chủ sở hữu: đổi đúng mapping context, đổi đường nhận của UI khi cần, xử lý phím đang giữ và chặn lệnh không còn phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mapping context, action binding, chế độ định tuyến game/UI và trạng thái nghiệp vụ.
2. Xác định đúng LocalPlayer nhận thay đổi, thay vì lấy tùy tiện player đầu tiên.
3. Thay một context chế độ bằng context khác nhưng không xóa context của hệ thống ngoài.
4. Viết thứ tự preflight, thay đổi, đối chiếu và commit cho một yêu cầu chuyển.
5. Kiểm thử phím Boolean đang giữ, menu có focus và sự kiện từ chế độ cũ.
6. Báo cáo riêng danh sách context đã yêu cầu, mapping đã rebuild và hành vi thực sự quan sát.

## 1. Bối cảnh và phạm vi

Trong chương **Input và camera**, module Unreal Engine với Blueprint và C++, bài này xây dựng một bộ điều phối input cho phòng triển lãm ảo. Người dùng chuyển giữa theo dõi tuyến đi bộ, đọc menu và kiểm tra hiện vật. Bài tập trung vào Enhanced Input cùng ranh giới PlayerController–LocalPlayer–UMG; không triển khai hệ vận động nhân vật, camera vật lý, networking hoặc lưu keybinding.

**Mốc tích hợp:** project thử nghiệm Unreal Engine 5.6 có Enhanced Input và UMG. Đối chiếu node/header với engine thực tế khi dùng nguồn API khác phiên bản. Không có tuyên bố rằng artifact bên dưới đã được dựng, compile Blueprint hoặc chạy trong Unreal. Mọi bảng ghi kết quả là oracle hoặc kế hoạch **NOT RUN**, không phải log đo được.

Walk chỉ mô phỏng quãng đường, không di chuyển Pawn; Inspect chỉ ghi nấc trưng bày. Adapter vận động/mesh thật cần nghiệm thu riêng.

## 2. Bốn lớp cần tách riêng

| Lớp | Trách nhiệm | Không chứng minh |
| --- | --- | --- |
| Mapping context | Tập ánh xạ tham gia trên LocalPlayer | Callback đã chạy |
| Action binding | Nơi nghe action để gọi logic | Context đang applied |
| Game/UI routing | Cơ hội nhận trước của UI hay game | Luật cho phép ghi |
| Mode nghiệp vụ | Quyền nhận từng lệnh | Mapping đã rebuild |

Epic hướng dẫn thêm, bỏ và ưu tiên context theo từng LocalPlayer. Fixture dùng nhóm chung cùng một nhóm chế độ loại trừ nhau. [Enhanced Input, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6)

FInputModeGameAndUI cho UI xử lý trước và game có cơ hội nếu UI chưa xử lý. Vì vậy menu hiện hoặc context có mặt không bảo đảm action game nhận Escape. [FInputModeGameAndUI, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/FInputModeGameAndUI?application_version=5.5)

Fixture dùng nút Close bằng chuột làm đường thoát bắt buộc. Mỗi callback dữ liệu vẫn kiểm tra Mode để không nhận lệnh đã lỗi thời. Một ảnh menu hoặc một dòng debug context không thay thế được bằng chứng của cả bốn lớp.

## 3. Sản phẩm mẫu: bộ điều phối GalleryInputModes

### 3.1. Artifact và dữ kiện cố định

Bộ sản phẩm gồm:

- BP_GalleryInputRouter: Blueprint con của PlayerController, giữ state và nhận action.
- WBP_GalleryModeMenu: UMG widget với ba nút Close, Mark và Report.
- BP_GalleryModeGame: GameModeBase chọn Controller trên, không tạo Pawn gameplay.
- L_GalleryInputModes: Level thử với một CameraActor cố định và một graph setup ngắn.
- Bảy Input Action Boolean, bốn context của router và một context ngoài để thử quyền sở hữu.
- Hồ sơ từng ca với Mode, tập context/priorities, đường gọi và snapshot trước/sau.

Các bộ đếm ban đầu:

| Trường | Ban đầu | Lệnh nhận làm gì? |
| --- | --- | --- |
| WalkDistanceCm | 0 | Mỗi WalkStep hợp lệ tăng 25, tối đa 100 |
| InspectStep | 0 | Mỗi InspectStep hợp lệ tăng 1 theo vòng 0..3 |
| MenuMarks | 0 | Mỗi MenuMark hợp lệ tăng 1, tối đa 3 |
| TransitionSerial | 0 | Mỗi chuyển chế độ thực sự được commit tăng 1 |
| ForeignCount | Do probe ngoài giữ | F9 tăng 1 nếu đường probe nhận được |

Không reset ba bộ đếm đầu khi đổi chế độ. Đóng menu không có nghĩa mở lượt mới. TransitionSerial chỉ đo commit của router, không đo số lần Enhanced Input rebuild hoặc số frame.

### 3.2. Các trạng thái

Tạo enum EGalleryInputMode với đúng:

```text
Boot
Walk
Inspect
Menu
Faulted
Stopped
```

Boot nghĩa là chưa giành quyền quản lý context. Faulted nghĩa là đã phát hiện bất biến sau thay đổi hoặc mất điều kiện vận hành; nó không tự retry. Stopped là đã kết thúc phạm vi router và không nhận lệnh nữa.

ResumeMode chỉ có nghĩa khi Mode=Menu và phải là Walk hoặc Inspect. Nó là nơi quay về, không là stack menu lồng nhiều tầng.

### 3.3. Chuyển nào được phép?

| Hiện hành | Yêu cầu | Kết quả trong fixture |
| --- | --- | --- |
| Boot | StartRouter | Sang Walk nếu preflight đạt |
| Walk | Inspect | Sang Inspect |
| Inspect | Walk | Sang Walk |
| Walk hoặc Inspect | Menu | Lưu nơi quay về rồi mở Menu |
| Menu | Resume | Quay về đúng ResumeMode |
| Walk/Inspect | Chính nó | Thành công no-op, không rebuild/không tăng serial |
| Menu | Menu | Thành công no-op, không thêm widget lần nữa |
| Menu | Chế độ khác không khớp ResumeMode | Từ chối |
| Faulted/Stopped | Chuyển thường | Từ chối |
| Bất kỳ | StopRouter | Dọn tài nguyên của router; không xóa tài nguyên ngoài |

### 3.4. Bất biến cần giữ

1. Khi đang hoạt động, Common có mặt cùng **đúng một** trong Walk, Inspect, Menu.
2. Context riêng của router không được asset/hệ thống khác cùng quản lý.
3. Ngoài Mode phù hợp, lệnh chỉ đọc snapshot hoặc trả lỗi, không tăng số.
4. Nút menu phải gọi đúng owning Controller; không dùng Get Player Controller 0 trong widget.
5. Không Clear All Mappings trong router.
6. Preflight từ chối phải xảy ra trước khi bỏ context cũ.
7. Lỗi phát hiện sau side effect không được báo là “không có gì thay đổi”.
8. EndPlay chỉ dọn context/widget mà router chịu trách nhiệm; không chỉnh focus cho Controller mới.

### 3.5. Luồng bàn giao và đường lỗi cần phân biệt

Sơ đồ mô tả một yêu cầu chuyển trong router đã Start, không thay graph đầy đủ ở mục 7. Nhánh Stop là yêu cầu riêng; QueryOwnedSet chỉ kiểm tra membership/priorities, không xác nhận UI focus hay lần phím sau đã đi qua mapping mới.

```mermaid
flowchart TD
    A["Yêu cầu điều khiển router"] --> B{"Chuyển mode hay Stop"}
    B -->|Chuyển| C{"CanOperate và target/resume hợp lệ"}
    C -->|Không| D["Từ chối trước đổi context"]
    C -->|Có| E{"Target là mode hiện tại"}
    E -->|Có| F["NO_CHANGE không tăng serial"]
    E -->|Không| G{"Serial và preflight widget đạt"}
    G -->|Không| D
    G -->|Có| H["Bật guard và thêm display nếu vào Menu"]
    H --> I{"Display được nhận hoặc không cần thêm"}
    I -->|Không| J["Hạ guard và báo display bị từ chối"]
    I -->|Có| K["Bỏ exclusive cũ và yêu cầu context mới"]
    K --> L{"QueryOwnedSet khớp target"}
    L -->|Không| M["LatchFault và dọn phần riêng"]
    L -->|Có| N["Đổi routing UI cursor và display"]
    N --> O["Commit Mode và tăng TransitionSerial"]
    B -->|Stop| P["Thu quyền ghi và bỏ context display của router"]
    D --> Q["Ghi kết quả cùng snapshot thực"]
    F --> Q
    J --> Q
    M --> Q
    O --> Q
    P --> Q
```

Context ngoài không nằm trên đường dọn phần riêng. Các cạnh này biểu diễn thứ tự trách nhiệm trong recipe; chúng không biến Remove/Add, rebuild và UI thành một transaction của engine.

## 4. Cấu hình action và context chính xác

### 4.1. Bảy action

Trước khi tạo asset, xác nhận plugin Enhanced Input được bật. Trong Project Settings → Input, đối chiếu lớp Player Input là EnhancedPlayerInput và Input Component là EnhancedInputComponent của project thử; không dùng receiver legacy để giả kết quả. Kiểm tra Default Mapping Contexts không tự áp dụng quartet của router. Nếu cấu hình editor khác hướng dẫn, ghi engine patch và dừng tích hợp trước khi sửa luật.

Tạo các asset dưới một folder riêng, ví dụ /Game/GalleryModes/Input. Tất cả có Value Type **Digital (bool)**; giữ trigger và modifier trống ở cả action và từng mapping cho fixture nền. Không thêm Hold, Pulse, Chord hoặc Pressed chỉ vì tên action nghe giống thao tác nhấn.

| Asset | Nơi bind | Event dùng | Nhiệm vụ |
| --- | --- | --- | --- |
| IA_GM_OpenMenu | BP_GalleryInputRouter | Started | Mở menu từ Walk/Inspect |
| IA_GM_EnterInspect | Như trên | Started | Walk → Inspect |
| IA_GM_Back | Như trên | Started | Inspect → Walk |
| IA_GM_Report | Như trên | Started | In snapshot, không sửa counters |
| IA_GM_WalkStep | Như trên | Started | Tăng quãng đường |
| IA_GM_InspectStep | Như trên | Started | Đổi nấc kiểm tra |
| IA_GM_MenuMark | Như trên | Started | Thêm dấu menu |

Ở cấu hình Boolean không có trigger bổ sung này, ta dùng event bắt đầu đánh giá để biểu diễn một lần kích hoạt, không nhận mỗi frame như cách tăng counter trong Tick. Nếu người học đổi trigger, oracle về thời điểm Started/Triggered phải được xem lại; bài không gắn ý nghĩa “đã giữ đủ thời gian” cho Started.

Giữ Consume Input theo cấu hình đã chọn và ghi trong hồ sơ. Với ca nền, bật nó trên các action của fixture; việc Walk/Inspect loại trừ nhau mới là biện pháp chính chống W mang hai ý nghĩa đồng thời. Không dùng thứ tự các event Blueprint làm cơ chế khóa.

### 4.2. Bốn context thuộc router

| Context | Priority cố định | Mapping |
| --- | --- | --- |
| IMC_GM_Common | 100 | M → OpenMenu; E → EnterInspect; Q → Back; P → Report |
| IMC_GM_Walk | 10 | W → WalkStep |
| IMC_GM_Inspect | 20 | W → InspectStep |
| IMC_GM_Menu | 30 | H → MenuMark |

Cả bốn là **bốn asset khác nhau**. Không gán Common và Walk tới cùng asset rồi hy vọng priority tách được quyền sở hữu. Không đặt Default Mapping Context của dự án tự thêm lại một trong bốn asset này.

Priority cao hơn được xét trước và có thể chặn mapping thấp hơn nếu nó tiêu thụ input; đó là phạm vi API AddMappingContext đã mô tả, không phải bảo đảm “cao là độc quyền tuyệt đối”. [AddMappingContext, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5)

### 4.3. Context ngoài để thử tính không phá ngang

Tạo IA_GM_Foreign Boolean và IMC_GM_Foreign, priority 5, F9 → action này. Context do graph probe ở Level thêm/bỏ riêng, không do router. Có thể chỉ quan sát membership để tránh thêm receiver; nếu cần kiểm tra F9, đặt event action riêng tại Level Blueprint và tăng ForeignCount ở đó, ghi chính xác Controller/input receiver của ca thử.

Graph probe độc lập phải nhận đúng LocalPlayer từ controller của ca rồi AddMappingContext(Foreign,5). Không để nó tự thêm một context trong quartet của router ở baseline. Sau StopRouter, query Foreign qua subsystem còn hợp lệ; khi kết thúc thử, probe tự RemoveMappingContext(Foreign).

Không thêm Foreign vào mảng OwnedContexts của router. Ca chỉ cần chứng minh membership/priorities trước và sau router; chứng cứ event F9 là cổng bổ sung, không được dùng ngược để suy ra mọi receiver đều nhận input.

### 4.4. Tùy chọn thay context

Ở mỗi Add/Remove của router, truyền Make Modify Context Options với:

```text
Ignore All Pressed Keys Until Release = true
Force Immediately = false
Notify User Settings = false, nếu node của phiên bản có field này
```

Không dựa vào giá trị mặc định hiển thị sẵn. Epic mô tả tùy chọn bỏ qua phím đang giữ cho tới khi được thả; nhánh tài liệu mới còn ghi giới hạn với Boolean. Vì vậy bài **chỉ kiểm thử Boolean**, không suy ra cùng hành vi cho Axis2D hay cò analog. [bIgnoreAllPressedKeysUntilRelease, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/FModifyContextOptions/bIgnoreAllPressedKeysUntilReleas-?application_version=5.5)

## 5. Dựng PlayerController và dữ liệu điều phối

### 5.1. Biến Blueprint

Tạo BP_GalleryInputRouter từ PlayerController. Các asset reference dưới đây là **object reference đúng loại**, được gán trong Class Defaults, không tìm bằng chuỗi tên lúc chạy.

| Tên | Kiểu | Mặc định |
| --- | --- | --- |
| CommonContext | Input Mapping Context Object Reference | IMC_GM_Common |
| WalkContext | Như trên | IMC_GM_Walk |
| InspectContext | Như trên | IMC_GM_Inspect |
| MenuContext | Như trên | IMC_GM_Menu |
| MenuWidgetClass | WBP_GalleryModeMenu Class Reference | WBP_GalleryModeMenu |
| MenuWidget | WBP_GalleryModeMenu Object Reference | None, Transient |
| OwnedSubsystem | Enhanced Input Local Player Subsystem Reference | None |
| OwnedContexts | Array Input Mapping Context Object Reference | Empty |
| Mode | EGalleryInputMode | Boot |
| ResumeMode | EGalleryInputMode | Boot |
| bInitialized | Boolean | false |
| bTransitioning | Boolean | false |
| bShuttingDown | Boolean | false |
| bOwnsMenuDisplay | Boolean | false |
| TransitionSerial | Integer | 0 |
| WalkDistanceCm | Integer | 0 |
| InspectStep | Integer | 0 |
| MenuMarks | Integer | 0 |
| LastResult | String | BOOT |
| LastRequest | String | Empty |

OwnedContexts là nhật ký quản lý riêng, không là owner token của engine. Hai hệ thống cùng thêm một asset vẫn cần chính sách/broker phối hợp, không thể phân biệt quyền bằng membership.

### 5.2. Hình thái log

Tách hai hàm:

- BuildDescription: chỉ đọc, trả String.
- PrintDescription: gọi BuildDescription rồi Print String với Print to Log bật.

Chuỗi cần có ít nhất:

```text
Mode=<enum> Resume=<enum> Init=<0/1> Switching=<0/1>
Serial=<n> WalkCm=<n> Inspect=<n> Marks=<n>
Common=<present:priority> Walk=<...> Inspect=<...> Menu=<...>
WidgetValid=<0/1> InViewport=<0/1> OwnsDisplay=<0/1>
LastRequest=<...> LastResult=<...>
```

Lấy membership bằng node Has Mapping Context với Target=OwnedSubsystem, đúng context và đọc Out Found Priority. Node này mô tả context áp dụng cho owner của subsystem. Nó không đo focus hoặc báo lần callback đầu tiên sau rebuild. [Has Mapping Context, Blueprint API UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Input/MappingQueries/HasMappingContext_Message?application_version=5.6)

Nếu subsystem chưa có, ghi Unavailable thay vì thay bằng bốn false rồi kết luận “đã dọn xong”. Hai trạng thái “không truy vấn được” và “đã truy vấn, không có context” không tương đương.

### 5.3. Hàm ResolveLocalSubsystem

Đầu ra: Success, Subsystem, Error.

```text
ResolveLocalSubsystem
  1. Nếu bShuttingDown: false, SHUTTING_DOWN.
  2. Nếu không Is Local Controller: false, NOT_LOCAL_CONTROLLER.
  3. Dùng node Is Standalone với World Context=Self và yêu cầu true:
       không đạt -> false, OUT_OF_SCOPE.
  4. Từ Self lấy Local Player tương ứng.
       không có -> false, NO_LOCAL_PLAYER.
  5. Từ Local Player đó lấy Enhanced Input Local Player Subsystem.
       không có -> false, NO_ENHANCED_INPUT_SUBSYSTEM.
  6. Nếu OwnedSubsystem đã được gán và instance tìm được khác nó:
       false, SUBSYSTEM_CHANGED.
  7. Trả true cùng instance vừa resolve.
```

Lấy subsystem từ **Self PlayerController**, không từ player 0 ngầm. Nếu node chưa xuất hiện, kiểm tra kiểu dây/plugin; không Construct Object để tạo subsystem.

Mẫu giới hạn Standalone để giữ kiểm chứng cục bộ. Một PlayerController local trên listen server không có nghĩa artifact đã hỗ trợ mạng; guard NetMode là rào phạm vi, không là cơ chế bảo mật của trò chơi thật.

### 5.4. Hàm ValidateAssets

Đầu ra: Success, Error. Không side effect.

```text
ValidateAssets
  1. IsValid cả bốn Context.
  2. So mọi cặp Context; không cặp nào bằng nhau.
  3. MenuWidgetClass khác None.
  4. Nếu Mode hoạt động:
       MenuWidget hợp lệ;
       OwnedSubsystem hợp lệ;
       OwnedContexts chứa đúng bốn asset đã nhận quản lý.
  5. Không đạt -> false với lỗi đầu tiên.
```

Ở bước 4, OwnedContexts chứa cả bốn context dù chỉ hai đang áp dụng; nó biểu diễn quyền quản lý dành riêng đã giành tại Start, không biểu diễn tập applied. Đặt tên hai khái niệm riêng để cleanup không chỉ xóa context đang hiển thị trong một nhánh if.

Trước Start, chỉ kiểm tra 1–3. Start không cần OwnedContexts đã có sẵn. 

## 6. Khởi tạo có preflight và giành quyền riêng

### 6.1. StartRouter là một hàm có đầu ra rõ ràng

Tạo hàm StartRouter trả Accepted Boolean và Error String. Driver Level gọi sau khi lấy được đúng Controller; Blueprint event action đã là nơi binding, nên không có thao tác Bind Action lặp trong Start.

```text
StartRouter
  Nếu bInitialized:
      false / ALREADY_STARTED.
  Nếu Mode không phải Boot:
      false / INVALID_START_STATE.
  Nếu bTransitioning hoặc bShuttingDown:
      false / BUSY_OR_STOPPING.
  ResolveLocalSubsystem -> S; thất bại thì giữ Boot và trả lỗi.
  ValidateAssets (pre-start); thất bại thì giữ Boot và trả lỗi.
  Kiểm tra HasMappingContext trên S cho từng context của router.
      Nếu bất kỳ cái nào đã có:
          false / OWNERSHIP_CONFLICT; không Remove cái nào.
  CreateWidget(MenuWidgetClass, Owning Player=Self) -> CandidateWidget.
      Không hợp lệ: false / MENU_CREATION_FAILED.
  Cast CandidateWidget tới WBP_GalleryModeMenu nếu output còn kiểu UserWidget.
      Sai kiểu: false / MENU_TYPE_MISMATCH, chưa đổi context.
  Set bTransitioning=true.
  Set OwnedSubsystem=S.
  Set MenuWidget=CandidateWidget.
  Set OwnedContexts=[Common,Walk,Inspect,Menu].
  AddMappingContext(Common,100,Options).
  AddMappingContext(Walk,10,Options).
  QueryOwnedSet(Expected=Walk).
      Sai -> LatchFault(START_MEMBERSHIP_MISMATCH); false.
  Set Mode=Walk, ResumeMode=Boot, bInitialized=true.
  SetInputMode GameOnly; ShowMouseCursor=false.
  Set bTransitioning=false.
  LastResult=START_ACCEPTED; true.
```

CandidateWidget được tạo nhưng chưa Add To Player Screen, nên menu không hiện ở Walk. Không cho Construct/PreConstruct của widget gọi Start hoặc chuyển mode. PreConstruct còn có ngữ cảnh designer; nó không phải một mốc giành quyền input.

### 6.2. QueryOwnedSet không đếm mọi context của người chơi

Đầu vào ExpectedMode=Walk/Inspect/Menu; đầu ra Match Boolean và Detail String.

1. Đọc Common và priority, yêu cầu present=true/priority 100.
2. Với ba context exclusive, đọc từng cái.
3. Context ứng với ExpectedMode phải present với priority đúng.
4. Hai context exclusive còn lại phải absent.
5. Không xét asset ngoài OwnedContexts để quyết định sai/đúng.

```text
Expected Walk    -> Common 100 + Walk 10; Inspect/Menu absent
Expected Inspect -> Common 100 + Inspect 20; Walk/Menu absent
Expected Menu    -> Common 100 + Menu 30; Walk/Inspect absent
```

QueryOwnedSet chỉ kiểm tra membership/priorities đã đăng ký. Mapping thực có thể còn chờ rebuild và UI có thể chặn phím. Đừng đặt tên hàm là VerifyAllInputWorks.

### 6.3. Cách gắn camera và driver

Trong L_GalleryInputModes đặt một CameraActor nhìn toàn cảnh phòng trống. Trong Level Blueprint, BeginPlay:

```text
Get Player Controller 0 -> Cast BP_GalleryInputRouter
    -> Set View Target with Blend(CameraActor, BlendTime=0)
    -> StartRouter
    -> Print Accepted/Error
    -> PrintDescription
```

Get Player Controller 0 chỉ xuất hiện ở **driver Standalone một người đã giới hạn**. Nó không xuất hiện trong widget hoặc hàm resolve của router. Khi mở rộng nhiều local player, driver cũng phải nhận đúng controller thay vì sao chép dòng này.

GameMode của map dùng BP_GalleryModeGame với Player Controller Class=BP_GalleryInputRouter, Default Pawn Class=None. Không đặt Character template có sẵn để nó âm thầm thêm IMC_Default và giành input. Floor, đèn và mesh triển lãm chỉ là trang trí, không có Enable Input.

## 7. Chuyển Walk, Inspect và Menu

### 7.1. Hàm CanOperate

Đầu ra Allowed, Error:

```text
Nếu !bInitialized -> NOT_INITIALIZED.
Nếu bTransitioning -> TRANSITION_IN_PROGRESS.
Nếu bShuttingDown -> SHUTTING_DOWN.
Nếu Mode không thuộc Walk/Inspect/Menu -> INVALID_ACTIVE_STATE.
ResolveLocalSubsystem phải trả đúng OwnedSubsystem.
ValidateAssets(active) phải đạt.
QueryOwnedSet(Mode) phải khớp.
Lệch trước yêu cầu -> từ chối và ghi CONTEXT_DRIFT.
```

Với CONTEXT_DRIFT, đường tự phục hồi không được chạy lén. Driver dừng ca, giữ snapshot và gọi StopRouter có chủ đích để dọn **phần của router**, rồi bắt đầu một phiên thử mới sau khi sửa nguồn tranh quyền. Không cho Start ở trạng thái Stopped để biến fixture thành một service restart phức tạp chưa định nghĩa.

CanOperate không được tự thêm lại context bị mất. Tự chữa ở hàm kiểm tra sẽ xóa dấu vết nguyên nhân. Hàm trả Error chứ không chỉ bool để caller phân biệt sai quyền mode, thiếu context và teardown.

### 7.2. Hàm RequestMode

Đầu vào Target, đầu ra Accepted/Error. Tạo helper ContextFor và PriorityFor bằng Select hoặc Switch theo enum; nhánh Boot/Faulted/Stopped trả None/invalid, không thay bằng Walk mặc định.

```text
RequestMode(Target)
  LastRequest = "RequestMode:<Target>".
  CanOperate; fail -> ghi lỗi, false.
  Target không phải Walk/Inspect/Menu -> INVALID_TARGET.
  Target==Mode -> true / NO_CHANGE; không Add/Remove, không tăng Serial.
  Nếu Mode=Menu và Target!=ResumeMode -> WRONG_RESUME_TARGET.
  Nếu Mode!=Menu và Target là Walk/Inspect/Menu -> theo bảng cho phép.
  Nếu TransitionSerial==giá trị int lớn nhất -> COUNTER_EXHAUSTED.
  Preflight widget:
     vào Menu cần MenuWidget hợp lệ, chưa InViewport,
          bOwnsMenuDisplay=false.
     rời Menu cần widget hợp lệ, InViewport=true,
          bOwnsMenuDisplay=true.
  Lưu OldMode và OldResume vào local.
  Set bTransitioning=true.

  Nếu vào Menu:
     MenuWidget.AddToPlayerScreen(ZOrder=50) -> Added.
     Nếu Added=false:
         bTransitioning=false;
         false / MENU_DISPLAY_REJECTED.
     bOwnsMenuDisplay=true.

  RemoveMappingContext(ContextFor(OldMode),Options).
  AddMappingContext(ContextFor(Target),PriorityFor(Target),Options).
  QueryOwnedSet(Target).
     Nếu sai:
         LatchFault(SWITCH_MEMBERSHIP_MISMATCH);
         false.

  Nếu Target=Menu:
     ResumeMode=OldMode.
     SetInputModeGameAndUI:
        PlayerController=Self, WidgetToFocus=MenuWidget,
        MouseLock=DoNotLock, HideCursorDuringCapture=false.
     ShowMouseCursor=true.
  Ngược lại:
     Nếu OldMode=Menu:
        MenuWidget.RemoveFromParent;
        bOwnsMenuDisplay=false.
     SetInputMode GameOnly; ShowMouseCursor=false.
     SetFocusToGameViewport trong ngữ cảnh local của ca một người.
     ResumeMode=Boot.

  Mode=Target.
  TransitionSerial=TransitionSerial+1.
  bTransitioning=false.
  LastResult=SWITCH_ACCEPTED.
  Nếu Target=Menu: MenuWidget.RefreshStatus (chỉ đọc, không chuyển mode).
  true.
```

Dùng node Add To Player Screen có return value để phát hiện nhánh hiển thị bị từ chối trước khi bỏ context cũ. Không lấy việc CandidateWidget khác None làm chứng nhận hiển thị thành công. Trong engine thực, kiểm tra đúng node và chữ ký đang dùng thay vì thay bằng Add To Viewport rồi vẫn giữ oracle về bool.

RequestMode không có latent node, Delay, async load hoặc broadcast ra caller giữa các thao tác. Cổng bTransitioning chặn yêu cầu tái nhập trong những lời gọi có thể dẫn tới callback UI; nó không làm một chuỗi bất đồng bộ trở thành nguyên tử.

### 7.3. Resume và đường gọi từ widget

Tạo ResumeFromMenu trả Accepted/Error:

```text
Nếu Mode!=Menu -> false / NOT_IN_MENU.
Lấy local ReturnTarget=ResumeMode.
Nếu ReturnTarget không Walk/Inspect -> false / INVALID_RESUME_MODE.
RequestMode(ReturnTarget) -> trả kết quả nguyên vẹn.
```

Nếu widget cũ gọi sau đóng, Mode đã khác Menu nên bị từ chối. Không lấy một bool từ lần đóng trước rồi dùng lại để xác nhận lần gọi mới.

Tạo OpenMenuFromAction:

```text
Nếu bTransitioning hoặc bShuttingDown -> return.
Nếu Mode=Walk hoặc Mode=Inspect -> RequestMode(Menu).
Nếu Mode=Menu -> ghi ALREADY_MENU, không Resume.
Các mode khác -> không làm gì.
```

### 7.4. Handler cho từng action

Nối đúng **Started**, không đồng thời nối Triggered vào cùng function tăng counter.

```text
IA_GM_OpenMenu.Started -> OpenMenuFromAction
IA_GM_EnterInspect.Started:
    nếu Mode=Walk -> RequestMode(Inspect)
IA_GM_Back.Started:
    nếu Mode=Inspect -> RequestMode(Walk)
IA_GM_Report.Started -> PrintDescription

IA_GM_WalkStep.Started -> TryWalkStep
IA_GM_InspectStep.Started -> TryInspectStep
IA_GM_MenuMark.Started -> TryMenuMark
```

Ba hàm nhận lệnh dữ liệu:

```text
TryWalkStep
  CanOperate; nếu sai, trả nguyên lỗi preflight.
  Nếu Mode!=Walk -> false / WALK_NOT_ALLOWED.
  Nếu WalkDistanceCm>=100 -> false / ROUTE_LIMIT.
  WalkDistanceCm = WalkDistanceCm+25.
  true / WALK_STEP_ACCEPTED.

TryInspectStep
  CanOperate; nếu sai, trả nguyên lỗi preflight.
  Nếu Mode!=Inspect -> false / INSPECT_NOT_ALLOWED.
  InspectStep = (InspectStep+1) modulo 4.
  true / INSPECT_STEP_ACCEPTED.

TryMenuMark
  CanOperate; nếu sai, trả nguyên lỗi preflight.
  Nếu Mode!=Menu -> false / MENU_NOT_ALLOWED.
  Nếu MenuMarks>=3 -> false / MENU_MARK_LIMIT.
  MenuMarks=MenuMarks+1.
  true / MENU_MARK_ACCEPTED.
```

## 8. Menu UMG: focus và context là hai cổng

### 8.1. Cấu trúc widget

Tạo WBP_GalleryModeMenu:

```text
Canvas/Border root
  VerticalBox
    Text_Title: "Gallery Menu"
    Text_Status
    Button_Mark -> Text: "Thêm dấu menu"
    Button_Report -> Text: "In trạng thái"
    Button_Close -> Text: "Quay về"
```

Bật Is Focusable cho widget nếu node focus của cấu hình cần nó. Giữ các button là nơi UI nhận click. Không bật input trên một Actor để làm đường thoát thứ hai ngầm.

Ở Event Construct, lấy Get Owning Player, Cast BP_GalleryInputRouter rồi chỉ lưu reference hoặc refresh Text_Status. Không gọi RequestMode hoặc StartRouter tại đây. Construct có thể được thực hiện lại khi widget được gắn sau đó; không đếm nó là số lần tạo phiên.

### 8.2. Graph của ba nút

```text
Button_Mark.OnClicked
  Get Owning Player -> Cast BP_GalleryInputRouter
  -> TryMenuMark -> Print Accepted/Error -> RefreshStatus

Button_Report.OnClicked
  Get Owning Player -> Cast BP_GalleryInputRouter
  -> PrintDescription -> RefreshStatus

Button_Close.OnClicked
  Get Owning Player -> Cast BP_GalleryInputRouter
  -> ResumeFromMenu -> Print Accepted/Error
```

RefreshStatus gọi BuildDescription rồi SetText(Text_Status). Khi router đóng widget trong ResumeFromMenu, không tiếp tục dùng graph OnClicked để phát thêm yêu cầu mở lại. Nếu cần log sau đóng, đọc Controller; không đòi Text_Status trên widget đã rời viewport phải tiếp tục trình bày.

Nếu Cast owning player thất bại, nút chỉ ghi ROUTER_UNAVAILABLE và không thử GetPlayerController 0 làm dự phòng. Đó là lỗi ghép artifact hoặc lifecycle cần sửa, không là lý do điều khiển một người khác.

### 8.3. H nhận hay không nhận nói điều gì?

Ở menu, H được ánh xạ nhưng UI có cơ hội trước trong GameAndUI. Ca H chỉ hợp lệ nếu không có text entry hoặc widget override chủ động handle H. Giữ widget đơn giản, không override OnKeyDown/PreviewKeyDown ở baseline.

- Click Mark tăng MenuMarks qua đường UI, không cần Enhanced action H.
- H tăng MenuMarks qua đường game nếu nó nhận được input chưa bị UI xử lý.
- Click Close luôn là đường thoát cần nghiệm thu.
- Không có event H không đủ kết luận IMC_GM_Menu chưa được áp dụng.

Nếu đổi sang UIOnly, game không còn đường nhận như GameAndUI, dù context vẫn có mặt. Đó là biến thể cần oracle riêng. [FInputModeUIOnly, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/FInputModeUIOnly?application_version=5.5)

### 8.4. Mở menu không phải pause game

Router không gọi SetGamePaused. Timer, animation hoặc hệ gameplay khác vẫn có thể hoạt động nếu project có chúng. Đổi mapping và chặn TryWalkStep chỉ dừng **đường lệnh của fixture**, không dừng World.

## 9. Phím đang giữ và khoảng chuyển giao

### 9.1. Ca W giữ qua Walk → Inspect

Điều kiện: Mode=Walk, không có UI menu, W đã được nhấn và chưa thả.

1. Started của WalkStep đã tăng quãng đường đúng một lần.
2. Nhấn E trong khi vẫn giữ W; router bỏ Walk, thêm Inspect.
3. Không công bố nấc Inspect mới chỉ vì W có cùng mã vật lý.
4. Thả W, rồi nhấn lại W: lúc này mới yêu cầu InspectStep mới.

Options bỏ qua phím đang giữ là một phần của thiết kế Boolean. State gate là phần còn lại: nếu callback Walk cũ đi qua sau khi Mode đổi, TryWalkStep vẫn từ chối. Chúng bảo vệ hai ranh giới khác nhau, không thay nhau.

### 9.2. Ca W giữ qua menu

Điều kiện: đang Inspect, W giữ, mở menu bằng M rồi click Close trong khi W chưa thả.

Oracle nghiệp vụ là **không có InspectStep mới do lần giữ xuyên menu**. Thả rồi nhấn mới có ý nghĩa thao tác mới. Khi dùng chuột, cần ghi việc mất/lấy focus của viewport vì nó có thể làm engine flush trạng thái phím; đừng mô tả mọi lần release quan sát được như do riêng options.

Sự kiện Canceled/Completed có thể thay đổi theo trigger và rebuild. Fixture không dùng chúng để tăng số và không đặt tổng số event ấy vào oracle. Nếu đang giữ một hành vi liên tục như quay camera, phải có đường reset trạng thái được cache khi rời mode; chỉ chờ Completed là chưa đủ.

### 9.3. Khi chuyển từ Boolean sang Axis

Bài này tránh giữ FVector2D cuối giữa các frame. Nếu mở rộng:

- Xóa vector cache ngay khi chặn quyền mode, trước thay context.
- Adapter vận động kiểm tra Mode mỗi lần tiêu thụ input.
- Tách phím đang giữ khỏi độ lệch joystick chưa về dead zone.
- Thử focus loss, context rebuild và thiết bị khác bằng ca riêng.
- Không lấy kết quả W Boolean để chứng minh không drift cho analog.

### 9.4. Không ép đồng bộ để che lỗi

Force Immediately không sửa guard thiếu hoặc cleanup sai owner.

Request accepted không đồng nghĩa rebuild hoàn tất. Kiểm thử lần phím sau khi mapping có cơ hội cập nhật; không thêm Delay để giả bảo đảm.

## 10. Dọn owner, xử lý drift và lỗi sau side effect

### 10.1. StopRouter khác với ClearAllMappings

Tạo StopRouter với input FromEndPlay Boolean:

```text
StopRouter(FromEndPlay)
  Nếu bShuttingDown=true và Mode=Stopped -> no-op.
  Lưu HadOwnership=(OwnedContexts.Length==4) vào local.
  bShuttingDown=true.
  bInitialized=false.
  bTransitioning=true.
  Dùng OwnedSubsystem đã nhận quản lý nếu còn hợp lệ.
     Với từng Context trong OwnedContexts:
         RemoveMappingContext(Context,Options).
  Nếu bOwnsMenuDisplay và MenuWidget hợp lệ:
         RemoveFromParent.
  bOwnsMenuDisplay=false.
  Nếu HadOwnership và !FromEndPlay và Self còn local, World đúng:
         SetInputMode GameOnly; ShowMouseCursor=false.
  Mode=Stopped; ResumeMode=Boot.
  bTransitioning=false.
  LastResult=STOPPED.
  Không reset counters; giữ chúng cho báo cáo cuối.
```

Remove cụ thể một context là thao tác API riêng; tài liệu mô tả nó có thể gọi khi context chưa được áp dụng. Đây không phải lý do xóa mọi context toàn LocalPlayer. [Remove Mapping Context, Epic interface UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputSubsystemInterface?application_version=5.5)

Nếu subsystem không còn hợp lệ ở EndPlay, ghi cleanup unavailable; không tạo subsystem mới để xóa một asset trên owner khác. Mục tiêu là tránh thao tác nhầm người, không giả kết luận membership từ một query không thực hiện được.

### 10.2. EndPlay không giành focus lần cuối

Nối Event EndPlay → StopRouter(true). Không gọi SetFocusToGameViewport hoặc SetInputMode trên đường này. Controller của map mới hoặc màn kết thúc có thể đã có chính sách focus khác; một callback dọn cũ không nên tranh lại.

### 10.3. LatchFault và sự thật về rollback

Tạo LatchFault(Reason):

1. bInitialized=false và Mode=Faulted ngay để mọi handler mất quyền ghi.
2. Ghi Reason cùng state trước lỗi vào log; không xóa counters.
3. Nếu OwnedSubsystem còn đúng instance, bỏ từng OwnedContext; không chạm Foreign.
4. Nếu router đang hiển thị MenuWidget, RemoveFromParent và xóa cờ display.
5. Với lỗi runtime không phải EndPlay, trả về GameOnly/cursor off trong đúng Controller của fixture.
6. bTransitioning=false; giữ Mode=Faulted và LastResult=Reason.
7. Không tự Start lại, không báo “đã rollback về OldMode”.

Preflight ownership conflict khi Start **chưa** giành quyền thì không gọi LatchFault để remove context ấy. Nó có thể thuộc hệ thống ngoài; cách đúng là từ chối ở Boot và báo nguồn cấu hình xung đột.

### 10.4. Ai được dùng cùng asset?

Enhanced Input context asset không phải một tài nguyên reference-counted theo từng caller AddMappingContext. OwnedContexts của bài chỉ là quy ước độc quyền của router. Nếu một plugin khác cũng dùng IMC_GM_Walk:

- Router không có cách suy luận từ HasMappingContext rằng “phần đó là của tôi”.
- Remove của router có thể làm caller kia mất mapping.
- Thêm lại ở mỗi Tick tạo tranh chấp không giải quyết được bằng priority.

Giải pháp của fixture là asset riêng và một chủ quản lý. Sản phẩm lớn cần một broker phối hợp yêu cầu theo owner token hoặc một chính sách scope rõ ràng; đó là mở rộng, không phải tính năng ngầm của mảng OwnedContexts.

## 11. Ma trận kiểm chứng đầu-cuối

### 11.1. Điều kiện trước mọi ca

Ghi engine patch/build, target, map, Controller runtime, LocalPlayer, subsystem instance, bộ asset và cấu hình Input/UMG. Mỗi ca độc lập mở một phiên mới trừ khi bảng nói tiếp nối.

Dùng PrintDescription và showdebug enhancedinput để quan sát context; chúng không tự chứng minh focus. Không cần input injection hoặc thao tác crash.

### 11.2. Baseline B0–B9

Đây là một chuỗi duy nhất, tất cả phím đều nhấn rồi thả, không giữ xuyên bước.

| Bước | Thao tác | Kỳ vọng dữ liệu sau bước |
| --- | --- | --- |
| B0 | StartRouter thành công | Walk; serial 0; WalkCm 0, Inspect 0, Marks 0; Common 100+Walk 10 |
| B1 | W một lần | WalkCm 25; các số khác giữ |
| B2 | E một lần | Inspect; serial 1; Common 100+Inspect 20 |
| B3 | W hai lần riêng | InspectStep2; WalkCm 25 |
| B4 | M một lần | Menu; Resume=Inspect; serial 2; Common 100+Menu 30; widget hiện |
| B5 | Click Mark một lần | Marks 1; Inspect 2, WalkCm 25 |
| B6 | Click Report | Không đổi counters hoặc serial |
| B7 | Click Close | Inspect; serial 3; widget rời viewport; Common 100+Inspect 20 |
| B8 | Q một lần | Walk; serial 4; Common 100+Walk 10 |
| B9 | W ba lần riêng | WalkCm 100; Inspect 2, Marks 1; serial 4 |

Một W nữa ở B9 bị ROUTE_LIMIT, WalkCm vẫn 100. Một RequestMode(Walk) trực tiếp ở B9 là NO_CHANGE, serial vẫn 4 và không thêm context mới.

### 11.3. Các ca riêng cho handoff và UI

| ID | Setup/thao tác | Điều cần đối chiếu |
| --- | --- | --- |
| K01 | Walk, giữ W rồi E | Walk tăng một lần; Inspect chưa tăng do lần giữ cũ |
| K02 | Tiếp K01, thả W rồi nhấn lại | Inspect tăng đúng một nấc |
| K03 | Inspect, giữ W qua M/menu/Close | Không có nấc mới chỉ vì cùng W đang giữ |
| U01 | Menu, click Mark rồi Close | Hai đường UI tới đúng owning router, không cần H |
| U02 | Menu đơn giản, H nhấn/thả | Nếu unhandled tới game, Marks tăng; ghi rõ widget/focus |
| U03 | Biến thể widget cố ý handle H | Membership đúng nhưng game không nhận H; không coi là lỗi context |
| U04 | Biến thể UIOnly có hồ sơ riêng | Không đòi H tới game; Close UI vẫn là yêu cầu riêng |
| U05 | Menu mở từ Walk | Resume phải Walk, không mặc định Inspect |
| U06 | Menu mở từ Inspect | Resume phải Inspect; InspectStep không reset |

### 11.4. Các ca từ chối và ownership

| ID | Thao tác trên fixture riêng | Kỳ vọng hợp đồng |
| --- | --- | --- |
| R01 | Bỏ MenuWidgetClass trước Start | Start false, Boot, chưa thêm context router |
| R02 | Gán WalkContext=CommonContext trước Start | Từ chối asset trùng, không Remove context ngoài |
| R03 | Probe thêm sẵn IMC_GM_Walk rồi Start | OWNERSHIP_CONFLICT; router không chiếm/xóa nó |
| R04 | Start thành công rồi Start lần nữa | ALREADY_STARTED, không tăng số hoặc thêm binding |
| R05 | Walk gọi TryInspectStep trực tiếp | False, InspectStep giữ nguyên |
| R06 | Menu gọi RequestMode khác ResumeMode | WRONG_RESUME_TARGET; tập context/menu giữ |
| R07 | Walk gọi ResumeFromMenu | NOT_IN_MENU, không mở widget |
| R08 | Probe bỏ Walk context đang hoạt động | Request kế tiếp từ chối CONTEXT_DRIFT; không tự chữa |
| R09 | StopRouter sau setup có Foreign | Mọi context router absent, Foreign vẫn present |
| R10 | StopRouter gọi lặp | Không thêm context/widget; counters cuối không bị reset |
| R11 | Tắt Enhanced Input hoặc sai Controller runtime | Không nhận setup; chưa có phép thử routing hợp lệ |
| R12 | Chạy cấu hình mạng ngoài Standalone | OUT_OF_SCOPE; không coi là kiểm thử multiplayer |
| R13 | Giả lập widget invalid trước request trong project thử | Từ chối trước bỏ context cũ; lưu cách tạo điều kiện |
| R14 | Lỗi membership sau side effect nếu thật sự tái hiện được | Faulted/dọn riêng, không tuyên bố rollback |

R14 không cần cố tình tạo race bằng tải nặng hoặc chèn Sleep. Nếu chưa có cách kiểm soát điều kiện, ghi NOT RUN/không đủ điều kiện. Reading graph cho thấy đường xử lý lỗi, không chứng minh nó đã chạy.

### 11.5. Phiếu bằng chứng chưa chạy

```json
{
  "case": "B0-B9",
  "environment": {
    "enginePatchBuild": null,
    "target": null,
    "map": "L_GalleryInputModes",
    "netMode": "Standalone",
    "controllerInstance": null,
    "localPlayerInstance": null
  },
  "expectedFinal": {
    "mode": "Walk",
    "transitionSerial": 4,
    "walkDistanceCm": 100,
    "inspectStep": 2,
    "menuMarks": 1
  },
  "evidence": {
    "blueprintCompile": "NOT RUN",
    "assetMembership": "NOT RUN",
    "physicalKeys": "NOT RUN",
    "uiClose": "NOT RUN",
    "foreignPreserved": "NOT RUN",
    "observedSnapshots": []
  }
}
```

Không điền observed bằng expected. Compile lỗi thì dừng ở cổng tích hợp; cấu hình không đúng thì chưa có ca B0 hợp lệ. Cần giữ bước đầu tiên lệch, không chỉ ảnh B9 gần giống.

### 11.6. Cổng chứng cứ và giới hạn của kết quả

Hồ sơ phải gắn với đúng bảy action nền, quartet context của router, context probe ngoài, ba Blueprint và map của ca. Ghi engine patch/build, launch mode, Controller/LocalPlayer/subsystem instance và options thực đã truyền. Bảng sau vẫn là **NOT RUN**, kể cả khi đã rà graph bằng cách đọc recipe.

| Cổng | Bằng chứng phải giữ khi thực hành | Hiện có |
| --- | --- | --- |
| Tích hợp | Blueprint compile, asset types/defaults và runtime classes của đúng binary/phiên | NOT RUN |
| Bàn giao mode | B0–B9 theo thứ tự, bool/error, serial và counters từng bước; quartet membership/priorities trước/sau | NOT RUN |
| UI và focus | U01 cùng Close thực nhận; U02/U03 ghi widget nào có cơ hội xử lý H, không suy từ membership | NOT RUN |
| Phím Boolean đang giữ | K01–K03 có thao tác giữ/thả thật, options và focus đã ghi; không suy sang Axis2D | NOT RUN |
| Từ chối và hậu kiểm | R01–R14 ở fixture riêng, chỉ nhận nhánh lỗi thực sự tạo được; ghi side effect trước Faulted | NOT RUN |
| Ownership và kết thúc | R09/R10 giữ Foreign, counters và trạng thái cleanup; EndPlay không giành focus lại | NOT RUN |

Compile lỗi thì dừng trước runtime, giữ lỗi đầu tiên. B0 không đạt thì chưa có baseline hợp lệ; không bỏ preflight để đi tới một ảnh Menu rồi nhận ca thành công. H bị UI handle không là bằng chứng Remove/Add thất bại, còn QueryOwnedSet đúng không là bằng chứng phím đang giữ đã được xử lý đúng. Nếu chưa tạo được lỗi hậu kiểm R14, giữ NOT RUN/không đủ điều kiện thay vì chèn chờ ngẫu nhiên hoặc tự gọi một bool giả.

Khi một bước lệch, lưu snapshot thực ở bước đầu lệch và ghi các bước sau chưa thử. Không reset counters, sửa oracle hoặc xóa Foreign để làm B9 trông khớp. Một lần Stop xong trong graph chưa chứng minh mapping đã rebuild hay toàn bộ tài nguyên ngoài router được dọn; chỉ kết luận đúng cổng đã thu chứng cứ.

## 12. Lý do thiết kế và đánh đổi

1. **Một router:** widget và action đi qua cùng API; tránh hai nơi tự toggle. Đổi lại, router chỉ điều phối input, không chứa toàn bộ luật trò chơi.
2. **Context loại trừ nhau:** bỏ hẳn Walk khi vào Inspect; priority không phải cổng độc quyền thay state machine. Đổi lại, cần xử lý rebuild và held key.
3. **Guard từng lệnh:** callback cũ hoặc lời gọi debug không sửa sai mode. Guard không cho phép giữ mapping sai mãi; drift phải được sửa ở nguồn.
4. **Precreate menu:** giảm nhánh cấp instance lúc bàn giao; UI chỉ đọc/gửi yêu cầu. Widget valid khi không hiển thị là cache có chủ đích, không tự chứng minh leak.
5. **Fail-closed sau lỗi:** API thay context không trả một transaction chung; lỗi hậu kiểm đi Faulted thay vì giả rollback. Đổi lại, fixture cần phiên thử mới sau khi sửa cấu hình.

Muốn thêm hồi phục tự động, analog liên tục hoặc menu lồng phải đặc tả lại quyền owner, ranh giới reset và oracle. Không coi đó là một checkbox mở rộng vô hại.

### 12.1. Bàn giao ca đầu-cuối và các nhánh từ chối

Baseline bắt đầu Walk/serial 0 với counters rỗng, dùng W rồi E, hai W ở Inspect, M mở Menu, click Mark/Report/Close, Q về Walk và ba W cuối. Đầu ra kỳ vọng là Walk/Resume Boot, serial 4, WalkCm 100, Inspect 2, Marks 1; bộ bàn giao gồm asset, graph cùng hồ sơ B0–B9 chứ không chỉ một ảnh debug hai context. Quãng đường vẫn là dữ liệu mô phỏng, không phải bằng chứng Pawn đã di chuyển 100 cm trong World.

Năm lựa chọn trên cần được giữ cùng nhau: mảng OwnedContexts không tự cấp owner token, guard không chữa một mapping sai, và precreate widget không làm UI nhận phím ngay. Đặc biệt, chọn loại trừ context giúp diễn đạt quyền của từng mode nhưng vẫn phải xử lý rebuild và routing; không bỏ một trong bốn lớp chỉ vì một ca nền đã đi hết.

**Trước thay đổi:** Start gặp context đã applied thì giữ Boot và không xóa nó vì chưa nhận quyền quản lý. Trong RequestMode, target/resume hoặc preflight widget sai bị từ chối trước bỏ context cũ; LastRequest/LastResult và log vẫn có thể đổi, nên “không đổi context” không phải mọi byte trạng thái bất biến. Target trùng là true/NO_CHANGE, không phải một commit chuyển và không tăng serial.

**Sau side effect:** AddToPlayerScreen có kết quả từ chối riêng, còn Remove/Add rồi QueryOwnedSet sai phải đi Faulted và dọn phần riêng. False ở nhánh này không cam kết còn OldMode, không khôi phục một bộ context cũ đã rebuild và không trao quyền xóa Foreign. Sau khi sửa nguồn tranh quyền, mở phiên thử mới theo phạm vi fixture; không gọi Start ở Stopped hoặc Faulted để giả đã có recovery được thiết kế.

**Khi kết thúc:** Stop giữ counters để báo cáo nhưng thu quyền lệnh; widget cũ gọi lại không được làm Marks tăng. Nếu subsystem đã mất thì ghi cleanup unavailable, không coi bốn ô false được dựng mặc định là chứng cứ đã xóa trên đúng owner. EndPlay không lấy focus lại; việc widget vẫn IsValid sau RemoveFromParent chỉ phù hợp với cache có chủ đích, không chứng minh nó còn hiển thị. Các nhánh này là hợp đồng của recipe, chưa có chứng cứ chúng đã chạy trong Unreal.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Cách sửa trong fixture |
| --- | --- | --- |
| Menu mở nhưng W vẫn làm tăng tuyến | Walk chưa bị bỏ hoặc lệnh không kiểm tra Mode | Đối chiếu membership và handler riêng; giữ cả hai cổng |
| Inspect tăng cùng Walk trên một lần W | Hai context cùng sống hoặc nhiều receiver cùng ghi | Giữ đúng một exclusive; rà graph nhận action |
| Đóng menu xong không có input | GameOnly/focus chưa được trả, hoặc context đích không có | Ghi context trước, rồi game/UI mode và focus, không đổi mọi thứ cùng lúc |
| H không chạy trong menu | UI đã handle hoặc widget khác giữ focus | Dùng Close/Mark UI để xác minh router; kiểm tra đường H riêng |
| M mở rồi đóng ngay | Toggle hai chiều và phím đang giữ qua rebuild | Giữ M chỉ mở, đóng bằng yêu cầu UI riêng |
| W gây nấc đầu ở mode mới dù chưa thả | Options không được truyền đúng hoặc giả định Boolean bị thay | Ghi options/type/trigger; thử thả rồi nhấn lại, không chèn delay chữa |
| Foreign biến mất khi router dừng | ClearAllMappings hoặc xóa mảng context toàn player | Chỉ Remove OwnedContexts |
| Thêm một plugin khiến QueryOwnedSet fail | Invariant đếm tổng context=2 thay vì phần riêng | Chỉ kiểm tra quartet của router, cho phép context ngoài |
| Widget splitscreen điều khiển nhầm người | Dùng player 0 trong widget | Get Owning Player; mở rộng driver đúng controller |
| Stop xong menu mới mất focus | Cleanup cũ gọi SetInputMode/focus ở EndPlay | Không tranh focus ở đường FromEndPlay |
| Counters tăng mỗi frame khi giữ W | Bind Triggered/Tick trong khi oracle dùng Started | Giữ đúng event và trigger của ca nền |
| Start lấy lại context đã có sẵn | Không preflight ownership conflict | Từ chối trước thay đổi; sửa nguồn tự thêm |
| Rebuild được coi là request thành công toàn bộ | Nhầm tín hiệu hệ input với focus và luật | Tách membership, rebuild, action và UI evidence |
| Fault bị log như giữ nguyên mode cũ | Che side effect trước lỗi | Ghi Faulted và snapshot thực, không tự khẳng định rollback |
| Menu được coi là pause World | Gộp input routing với simulation | Đặc tả pause riêng; không dùng pause che lỗi mapping |
| Dọn một router làm mất context dùng chung | Hai owner cùng quản lý một asset | Asset riêng hoặc broker owner-token có thiết kế riêng |

## 14. Bài thực hành độc lập

### Bài 1. Hai context không phải một giao dịch

Một router đang Walk, Common 100+Walk 10 và Foreign 5. Nó bỏ Walk, thêm Inspect 20, nhưng hậu kiểm phát hiện Menu 30 cũng có mặt do một graph ngoài vô tình thêm.

1. Có được báo “yêu cầu false nên Walk vẫn nguyên” không?
2. LatchFault được phép bỏ những asset nào?
3. Foreign phải được xử lý ra sao?
4. Cần lưu bằng chứng gì trước khi sửa graph ngoài?

### Bài 2. Tính snapshot mà không tăng nhầm serial

Bắt đầu Walk với ba counter 0 và serial 0. Chuỗi: W, E, W, W, RequestMode(Inspect), M, click Mark, click Close, Q, W. Mọi phím đều nhấn/thả và mọi chuyển hợp lệ.

Tính Mode, ResumeMode, WalkDistanceCm, InspectStep, MenuMarks và TransitionSerial cuối. Chỉ rõ thao tác không tăng serial.

### Bài 3. Cùng W, hai lần nhấn hay một lần giữ?

Walk nhận Started của W, người dùng giữ W rồi nhấn E. Sau khi Inspect được yêu cầu, có một lần log WalkStep bị từ chối, chưa có InspectStep. Người dùng thả W rồi nhấn lại, Inspect tăng 1.

Phân loại ba quan sát: điểm nào do state gate bảo vệ, điểm nào thuộc chính sách held key, và điều gì chưa được chứng minh về joystick Axis2D?

### Bài 4. Context đúng mà menu không nhận phím

Menu có Common 100+Menu 30. Widget chứa một ô nhập văn bản đang focus và handle H. H không làm tăng MenuMarks, nhưng click Mark có tăng và click Close quay về Inspect.

1. Có đủ căn cứ kết luận AddMappingContext thất bại không?
2. Vì sao không đổi GameAndUI thành GameOnly chỉ để H chạy?
3. Nếu yêu cầu sản phẩm là H luôn hoạt động cả khi đang nhập, cần quyết định UX nào trước?

### Bài 5. Ownership không suy từ IsValid

Một widget đã RemoveFromParent vẫn IsValid và router còn giữ reference. Một plugin đề xuất “nếu widget valid thì ClearAllMappings khi Destruct”.

Phản biện cả hai suy luận. Viết lại trách nhiệm đóng menu, kết thúc router và dọn plugin theo owner của từng tài nguyên.

### Bài 6. Đọc một báo cáo quá rộng

Báo cáo ghi: “Đã thấy Common+Inspect trên debug, nên mọi thiết bị không còn stuck input; menu đã có focus; multiplayer cũng được hỗ trợ. Chưa thử click Close hoặc phím đang giữ”.

Chia từng kết luận thành đã có bằng chứng, chưa có bằng chứng hoặc ngoài phạm vi. Đề xuất tối thiểu bốn ca bổ sung không cần mở rộng mạng và không giả số liệu.

<details>
<summary>Đáp án và gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Không. Remove/Add đã xảy ra trước hậu kiểm, nên false không chứng minh trạng thái trước còn nguyên. Giữ OldMode, tập context/priorities trước/sau, nguồn gọi và lỗi membership. Vì quartet asset dành riêng đã được router nhận quản lý, fail-closed chỉ bỏ Common/Walk/Inspect/Menu của nó và menu display của nó; không bỏ Foreign. Graph ngoài đã vi phạm hợp đồng độc quyền, phải sửa ở nguồn, không bằng Tick liên tục Add lại Inspect. Nếu xung đột được phát hiện trước Start thì khác: chưa giành quyền nên không remove asset có sẵn.

**Bài 2.** W đầu cho WalkCm 25. E sang Inspect, serial 1; hai W làm Inspect 2. RequestMode(Inspect) là NO_CHANGE, serial vẫn 1. M vào Menu, serial 2, Resume=Inspect. Mark làm Marks 1, không đổi serial. Close về Inspect, serial 3, Resume=Boot. Q về Walk, serial 4. W cuối làm WalkCm 50. Cuối: Walk, Resume Boot, WalkCm 50, Inspect 2, Marks 1, serial 4. Các thao tác dữ liệu và no-op không tăng serial vì serial đo commit chuyển mode, không đo mọi callback.

**Bài 3.** WalkStep tới sau chuyển nhưng bị từ chối cho thấy Mode gate đã ngăn ghi sai, không chứng minh engine chưa phát event cũ. Inspect không tăng cho lần giữ qua chuyển và tăng sau lần nhấn mới phù hợp với chính sách Boolean đang giữ; vẫn phải ghi options, type, trigger và focus. Kết quả ấy không chứng minh analog trở về dead zone hoặc vector cache được xóa; Axis2D cần ca và lifecycle riêng.

**Bài 4.** Membership đúng và click UI hoạt động không chứng minh mọi action game được nhận, nhưng cũng không hỗ trợ kết luận Add thất bại chỉ từ H. GameAndUI cho UI xử lý trước; ô nhập nhận H đúng vai trò. Đổi GameOnly phá nhập văn bản để làm test khác qua. Phải quyết định H là ký tự hay shortcut toàn cục, lúc nào shortcut bị vô hiệu và người dùng được báo ra sao. Sau đó mới thiết kế đường sự kiện/focus tương ứng.

**Bài 5.** IsValid chỉ nói instance còn qua kiểm tra hợp lệ ấy, không nói đang hiển thị hoặc sở hữu input. RemoveFromParent không bắt buộc xóa instance vì router chủ ý cache nó. Đóng menu do router đổi context, routing và display; EndPlay router bỏ đúng OwnedContexts/display của mình; plugin dọn context riêng của plugin. Destruct không có quyền xóa mọi context của LocalPlayer và không là tín hiệu reset toàn cục.

**Bài 6.** Debug membership chỉ cho bằng chứng cấu hình tại thời điểm đọc. Focus, held-key và mọi thiết bị chưa được chứng minh; mạng ngoài phạm vi. Các ca bổ sung: K01/K02 W giữ qua Inspect; U01 click Mark/Close; U05/U06 Resume đúng nơi; R09 giữ Foreign. Có thể thêm focus loss có điều kiện ghi rõ. Mỗi ca cần actual snapshot, không thay bằng lời “hoạt động tốt”. Không cần mở mạng để nghiệm thu điều phối cục bộ.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao Blueprint event action tồn tại không chứng minh context của nó đang applied?
2. Priority cao hơn có thay cho việc bỏ một context chế độ không còn phù hợp không?
3. Ai cung cấp LocalPlayer cho widget, và vì sao player 0 không phải lựa chọn tổng quát?
4. QueryOwnedSet có chứng minh UI có focus hoặc mapping đã xử lý lần phím kế tiếp chưa?
5. Vì sao M chỉ mở menu trong fixture thay vì toggle hai chiều?
6. “Bỏ qua phím đang giữ” có thay cho reset vector chuyển động được cache không?
7. Tại sao RequestMode false sau hậu kiểm không có nghĩa state trước giữ nguyên?
8. StopRouter có được Remove Foreign vì nó cùng LocalPlayer không?
9. Vì sao FromEndPlay không SetFocusToGameViewport?
10. Menu hiện và TryWalkStep bị chặn có chứng minh World đang paused không?

<details>
<summary>Đáp án mười câu tự kiểm tra</summary>

1. Event là binding logic; cần context, input và routing phù hợp để nó nhận callback. Đó là các lớp khác nhau.
2. Không. Priority chỉ tham gia lựa chọn/xung đột theo semantics hệ input. Bỏ context sai và giữ Mode gate tạo hợp đồng rõ hơn.
3. Widget dùng Get Owning Player đã được truyền khi CreateWidget. Player0 có thể là người khác trong splitscreen hoặc không tồn tại theo nhu cầu server.
4. Chưa. Nó chỉ đối chiếu tập/priorities đã áp dụng; cần bằng chứng riêng cho rebuild, action và focus.
5. Để một ý định nhấn đang giữ qua chuyển không trở thành cả mở lẫn đóng; Close UI là yêu cầu độc lập có thể kiểm thử.
6. Không. Dữ liệu cache và adapter vận động có lifecycle riêng, phải ngừng tiêu thụ/xóa khi rời mode.
7. Vì Remove/Add hoặc hiển thị widget có thể đã xảy ra. Faulted nói đúng sự thật thay vì giả rollback.
8. Không. Cùng LocalPlayer không trao quyền xóa context ngoài phạm vi quản lý của router.
9. Cleanup cũ không nên giành focus của Controller/màn mới; chỉ dọn phần của mình.
10. Không. Fixture không gọi pause; chặn đường lệnh của router không dừng simulation, timer hoặc hệ thống khác.

</details>

## 16. Checklist nghiệm thu

- [ ] Bốn context router là asset riêng, không có nguồn tự thêm thứ hai.
- [ ] Bảy action nền đều Boolean, event/trigger/modifier khớp cấu hình đã ghi.
- [ ] Router resolve subsystem từ đúng Self LocalPlayer; widget dùng owning player.
- [ ] Start từ chối context đã có trước mà không xóa nó.
- [ ] Khi hoạt động có Common và đúng một exclusive với priority đã định.
- [ ] Không dùng tổng số context toàn người chơi làm invariant của phần riêng.
- [ ] Mode gate bảo vệ từng hàm dữ liệu, kể cả lời gọi debug trực tiếp.
- [ ] Menu có đường Close bằng UI đã kiểm thử, không phụ thuộc H/Escape tới game.
- [ ] Options held-key được truyền rõ; kết luận Boolean không suy rộng sang analog.
- [ ] NO_CHANGE không Add/Remove hoặc tăng TransitionSerial.
- [ ] Preflight failure được phân biệt với lỗi sau side effect và Faulted.
- [ ] Không ClearAllMappings; Stop giữ Foreign và không reset bằng chứng counters.
- [ ] EndPlay không tranh lại input focus của màn/Controller mới.
- [ ] Hồ sơ giữ expected và observed riêng, runtime còn NOT RUN nếu chưa có lượt thật.
- [ ] Không nhận hỗ trợ multiplayer, physical movement hoặc mọi thiết bị từ fixture này.

## 17. Tài liệu tham khảo chính thức

Các nguồn Epic đối chiếu API; artifact/oracle là thiết kế riêng chưa chạy. Các trang 5.5/5.6/5.7 được ghim rõ trong liên kết, không phải bằng chứng recipe nhắm 5.6 đã compile hoặc chạy. Tài liệu Python chỉ được dùng để tra interface/options đã công bố; fixture không chạy Python.

1. [Enhanced Input — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6): mô hình action/context và công cụ debug.
2. [AddMappingContext — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5): priority cùng Options.
3. [bIgnoreAllPressedKeysUntilRelease — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/FModifyContextOptions/bIgnoreAllPressedKeysUntilReleas-?application_version=5.5): chính sách phím đang giữ.
4. [Has Mapping Context — Blueprint API Unreal Engine 5.6](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Input/MappingQueries/HasMappingContext_Message?application_version=5.6): membership và Out Found Priority của subsystem owner.
5. [EnhancedInputSubsystemInterface — Epic API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputSubsystemInterface?application_version=5.5): remove cụ thể và clear toàn bộ.
6. [FInputModeGameAndUI — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/FInputModeGameAndUI?application_version=5.5): UI trước/game sau khi chưa được xử lý và widget focus.
7. [FInputModeUIOnly — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/FInputModeUIOnly?application_version=5.5): phân biệt với GameAndUI.
8. [ModifyContextOptions — Epic API Unreal Engine 5.7](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/ModifyContextOptions?application_version=5.7): ghi rõ giới hạn Boolean của held-key ở nhánh này.
9. [UUserWidget — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Blueprint/UUserWidget?application_version=5.5): AddToPlayerScreen trả bool, AddToViewport trả void và quyền owning player/focus của widget.
10. [UKismetSystemLibrary — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary?application_version=5.5): IsStandalone là phép hỏi World context về môi trường không networking, không đồng nhất với IsServer.

Khi node hoặc field không khớp editor đang dùng, dừng ở cổng tích hợp và tra đúng phiên bản. Không thay một node khác có tên gần giống rồi giữ nguyên báo cáo PASS cho artifact chưa được thử.
