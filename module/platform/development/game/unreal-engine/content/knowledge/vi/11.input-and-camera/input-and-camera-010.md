# Cho phép đổi phím và lưu lựa chọn điều khiển của người chơi

> **Trọng tâm bài học:** Đổi chữ E thành chữ R trên màn hình chưa có nghĩa người chơi đã dùng được R, và gọi một hàm lưu chưa phải bằng chứng lựa chọn sẽ trở lại sau khi mở game. **Nguyên tắc cốt lõi:** Tách bản nháp của menu, mapping trong hồ sơ người chơi, mapping đang hoạt động và bằng chứng lưu bền; mỗi lớp cần cách kiểm tra và xử lý lỗi riêng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định danh một mục đổi phím bằng mapping name, profile, slot và hardware scope thay vì tên nút được dịch trên giao diện.
2. Dựng một menu có bản nháp, kiểm tra xung đột, áp dụng và trở về mặc định mà không sửa asset IMC dùng chung.
3. Phân biệt đăng ký IMC với User Settings và cài IMC vào người chơi để nhận input.
4. Giải thích giới hạn của ApplySettings, yêu cầu rebuild và SaveSettings trong nhánh engine được chọn.
5. Giữ đúng LocalPlayer, không ghi đè profile đã thay đổi trong lúc menu đang mở.
6. Lập ca kiểm chứng độc lập cho profile readback, input thực, đóng menu, khởi động lại và lưu mặc định.

Bài thuộc chương **Input và camera**, trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Sản phẩm xuyên suốt là bảng đổi phím cho hai thao tác trong bảo tàng ảo. Người chơi đổi phím đọc nhãn và xoay bảng thông tin; không có thao tác chiến đấu, vật phẩm giá trị thật hoặc dịch vụ trực tuyến trong ví dụ.

## 1. Mốc kỹ thuật và phạm vi

Recipe nhắm **Unreal Engine 5.5**, Enhanced Input, UMG và Blueprint. Đây không phải xác nhận phiên bản engine trên máy bạn. Đối chiếu node/header của đúng engine trước khi dùng; không ghép ProfileId kiểu GameplayTag của 5.5 với ví dụ profile dạng khác từ nhánh mới.

**Chưa tạo/compile asset, chạy PIE, executable hoặc kiểm tra ghi đĩa.** Mọi oracle là kỳ vọng và mọi cổng thực thi vẫn NOT RUN.

Baseline dùng một LocalPlayer trong Standalone, một coordinator trên PlayerController, hai action Boolean với đúng một mapping First mỗi hàng. Bốn key ứng viên là E/F/R/T; Tab mở menu cố định. Không hỗ trợ axis, chord, gamepad, nhiều profile hoặc đồng bộ tài khoản trong mẫu.

Menu chọn key bằng button, không bắt phím toàn hệ thống. Không sửa IMC asset, xóa save, reset toàn profile hoặc tự lưu khi mở/đóng menu. Hai Map tuần tự không là transaction engine; recovery phải được kiểm chứng.

Danh sách ứng viên hẹp giúp tách remapping/persistence khỏi bài toán capture mọi thiết bị. Nó chưa phải giao diện accessibility hoàn chỉnh.

## 2. Phân biệt asset, draft, profile và runtime

| Lớp | Ý nghĩa trong fixture | Cách đọc |
| --- | --- | --- |
| Asset mặc định | E cho đọc nhãn, F cho xoay bảng | IMC và DefaultKey |
| Draft | Đề nghị chưa chạm profile | Hai biến Key của menu |
| Profile | Lựa chọn đang ghi trong User Settings | ReadPair |
| Runtime | Key thực đang tới action/handler | Active query và thao tác thiết bị |
| Lưu bền | Lựa chọn trở lại ở executable mới | Ca restart riêng |

Hai mapping name ổn định là Gallery.Interact và Gallery.Inspect; label có thể dịch. Player Mappable Key Settings tách Name khỏi metadata hiển thị. Không dùng tên tiếng Việt trên nút làm identity của save. [PlayerMappableKeySettings — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PlayerMappableKeySettings?application_version=5.5)

Draft được phép tạm trùng để đổi chéo: E/F → draft F/F → draft F/E. Profile vẫn E/F cho tới Apply. Apply chỉ chấp nhận cặp cuối khác nhau; Bỏ nháp không phải rollback side effect.

Một hàng có thể có nhiều slot/hardware mapping. Baseline chỉ nhận exact-one; nhiều phần tử là SCHEMA_MISMATCH, không chọn phần tử đầu set. Struct riêng ST_RebindRow gồm:

```text
MappingName : Name
Action      : InputAction reference
Slot        : EPlayerMappableKeySlot
DeviceName  : Name
CurrentKey  : Key
DefaultKey  : Key
```

CurrentKey=R trên menu không chứng minh R đã tới handler; settings đang giữ R không chứng minh lần mở game sau nạp R. Các lớp ở bảng phải có cổng chứng cứ riêng.

## 3. Sản phẩm mẫu: GalleryBindingsLab

### 3.1. Artifact và dữ kiện

Tạo project thử riêng với 11 asset dưới /Game/GalleryBindingsLab:

- E_RebindPhase: Cold, Playing, Editing, Faulted, Stopped.
- ST_RebindRow như mục 2.
- BP_GalleryRebindController, BP_GalleryRebindMode, WBP_GalleryBindings.
- IA_GalleryInteract, IA_GalleryInspect, IA_OpenBindings.
- IMC_GalleryEditable, IMC_GallerySystem và L_GalleryBindings.

| Action | Mapping name | Default |
| --- | --- | --- |
| IA_GalleryInteract | Gallery.Interact | E |
| IA_GalleryInspect | Gallery.Inspect | F |
| IA_OpenBindings | Không cho đổi | Tab |

Stage/Discard/DefaultsToDraft không Map. Apply không Save. Save không Apply draft. Close không tự Apply/Save. Profile drift từ chối draft cũ; hậu kiểm không rõ thì Faulted và chặn gameplay. Reset chỉ đưa DefaultKey vào draft.

### 3.2. Biến trên Controller

```text
Phase E_RebindPhase = Cold
OwnedSubsystem EnhancedInputLocalPlayerSubsystem
OwnedSettings EnhancedInputUserSettings
OpenedProfileId GameplayTag
BaseInteract, BaseInspect ST_RebindRow
DraftInteract, DraftInspect Key
SelectedRow Name = Gallery.Interact
bOwnEditableContext, bOwnSystemContext bool = false
bBusy, bGameplayArmed, bDraftConflict bool = false
bChangedSinceSaveRequest bool = false
ApplySerial, SaveRequestSerial int = 0
InteractCount, InspectCount int = 0
LastResult, LastFailureTags String
Widget WBP_GalleryBindings reference
```

Owned không trao quyền hủy service. Widget chỉ gọi API của Controller, không giữ một writer settings khác. Serial chỉ có nghĩa trong cùng instance; kiểm tra giới hạn trước tăng, không wrap.

### 3.3. Luồng trách nhiệm

```mermaid
flowchart TD
    A["Mở menu đúng LocalPlayer"] --> B{"Profile và hai hàng hợp lệ"}
    B -->|Không| C["Faulted, không sửa"]
    B -->|Có| D["Chụp baseline và draft"]
    D --> E["Chọn key ứng viên"]
    E --> F{"Draft hợp lệ, không trùng"}
    F -->|Không| G["Báo conflict, chưa Map"]
    G --> E
    F -->|Có| H["Apply đọc lại baseline"]
    H --> I{"Không drift"}
    I -->|Không| J["Từ chối draft cũ"]
    I -->|Có| K["Map từng hàng và readback"]
    K --> L{"Cặp mới khớp"}
    L -->|Không| M["Recovery có hậu kiểm hoặc Faulted"]
    L -->|Có| N["Apply hook và yêu cầu rebuild"]
    N --> O["Nhận profile, chưa xác minh input"]
    O --> P["Save riêng nếu muốn"]
    P --> Q["Yêu cầu lưu, chưa chứng minh durability"]
    O --> R["Close, nhả key, thử input"]
    Q --> R
```

Không coi Map hoặc recovery là atomic. Profile, input và persistence có kết quả riêng.

## 4. Dựng action và cấu hình project

### 4.1. IA và IMC

Ba IA có Value Type Digital/Boolean, trigger Pressed trên action, không modifier/trigger phụ ở mapping. Event Triggered đếm theo cấu hình Pressed; không suy mọi Triggered đều chỉ chạy một lần. [Enhanced Input — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.5)

IMC_GalleryEditable chứa đúng E→Interact và F→Inspect. Dùng Player Mappable Key Settings đúng nhánh 5.5, chốt một nguồn Name ở action hoặc mapping override. Name runtime phải khớp bảng mục 3; DisplayName là Đọc nhãn/Xoay bảng, category Bảo tàng. Không thêm slot fallback hoặc Supported Key Profiles làm lọc mất profile của ca.

IMC_GallerySystem có Tab→OpenBindings và không xuất hiện như hàng được đổi. Không có driver khác cài hai IMC hay nhận raw E/F cho cùng nghiệp vụ.

### 4.2. Bật settings, nhận service hiện hành

Bật Enhanced Input, chọn EnhancedPlayerInput/EnhancedInputComponent nếu project chưa dùng; bật Enable User Settings trong Enhanced Input Project Settings. Trang developer settings hiện hành giải thích cơ chế nhưng có trường mới hơn 5.5: không sao chép nguyên cấu hình mới vào baseline. [Developer settings — trang hiện hành](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputDeveloperSettings?lang=ko)

Tạo lượt thử mới sau đổi cấu hình. GetUserSettings null là USER_SETTINGS_UNAVAILABLE; không NewObject một instance tạm hoặc gọi Initialize thủ công để làm menu qua preflight.

### 4.3. Đăng ký khác add runtime

Is Mapping Context Registered kiểm tra danh mục User Settings; nếu chưa, Register IMC_GalleryEditable và kiểm tra kết quả. Add Mapping Context trên subsystem lại cài input cho LocalPlayer. Không unregister danh mục khi đóng widget. [RegisterInputMappingContext — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/RegisterInputMap-?application_version=5.5)

Controller sở hữu add/remove runtime; registry/settings có lifetime service. Chỉ dùng project thử riêng để Save không ảnh hưởng dữ liệu input khác.

## 5. Hàm đọc hàng và baseline

### 5.1. ReadSingleRow

Input: RowName Name, ExpectedAction InputAction. Output: Success bool, Row ST_RebindRow, Error String. Reset output đầu hàm, rồi nối Branch theo thứ tự:

1. OwnedSettings/OwnedSubsystem/World hợp lệ; Current Key Profile khác null.
2. Find Mappings In Row(RowName), chuyển set sang array để duyệt; Length phải đúng 1.
3. Break Player Key Mapping: MappingName, AssociatedInputAction, Slot, CurrentKey, DefaultKey, HardwareDeviceId.
4. Break Hardware Device Identifier, lấy HardwareDeviceIdentifier kiểu Name làm DeviceName.
5. Tên/action đúng input, Slot=First; current/default thuộc E/F/R/T.
6. Default của Interact phải E, của Inspect phải F.
7. Chép toàn bộ trường vào Row, Success=true; lỗi thì trả output mặc định.

CurrentKey chưa tùy chỉnh phản ánh default. Không sửa bản copy FPlayerKeyMapping rồi mong profile đổi. [FPlayerKeyMapping — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UserSettings/FPlayerKeyMapping?application_version=5.5)

Nếu node break không phơi đủ trường cần kiểm tra, dừng ở cổng tích hợp và đối chiếu engine; không bỏ slot/hardware cho qua. Adapter C++ là hướng khác cần triển khai riêng, không có binary kiểm thử sẵn ở đây.

### 5.2. ReadPair

Gọi ReadSingleRow cho hai tên/action cố định. Yêu cầu DeviceName bằng nhau, current key khác nhau, default E/F. Get Current Key Profile Identifier phải là GameplayTag hợp lệ; trả ProfileId và cặp row, lỗi thì reset output.

Hardware metadata không phải index tay cầm vật lý. Truyền đúng DeviceName đã đọc, không suy tên thiết bị từ label UI. [FHardwareDeviceIdentifier — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/FHardwareDeviceIdentifier?application_version=5.5)

### 5.3. Identity và drift

SameRowIdentity so MappingName, Action, Slot, DeviceName và DefaultKey; CurrentKey được so riêng. SamePairBaseline yêu cầu:

```text
LiveProfileId == OpenedProfileId
SameRowIdentity(LiveInteract, BaseInteract)
SameRowIdentity(LiveInspect, BaseInspect)
LiveInteract.CurrentKey == BaseInteract.CurrentKey
LiveInspect.CurrentKey == BaseInspect.CurrentKey
```

Chụp profile identifier thực, không bịa tag Default. [GetCurrentKeyProfileIdentifier — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/GetCurrentKeyPro-?application_version=5.5)

Giữ lỗi riêng: PROFILE_UNAVAILABLE, SCHEMA_MISMATCH, DEFAULT_MISMATCH, LIVE_KEY_UNSUPPORTED, LIVE_KEY_CONFLICT. Profile live trùng key là lỗi nền; draft tạm trùng là trạng thái chỉnh sửa, không gộp hai tình huống.

## 6. StartLab và gate gameplay

### 6.1. Preflight trước khi add

StartLab gọi từ BeginPlay, bắt đầu Phase=Cold, ownership=false, gate=false:

1. Local Controller, World hợp lệ, NetMode Standalone.
2. Ba IA hợp lệ/khác nhau/Boolean; hai IMC hợp lệ/khác nhau.
3. Get Local Player từ self → Enhanced Input Local Player Subsystem → Get User Settings. Kiểm tra các kết quả rồi gán service đã resolve vào OwnedSubsystem/OwnedSettings **trước** khi gọi helper đọc; ReadSingleRow sử dụng chính hai field này.
4. Has Mapping Context của cả hai IMC phải false; đã có thì CONTEXT_ALREADY_APPLIED, không giành owner.
5. Đăng ký Editable với settings nếu chưa; kiểm tra registered=true.
6. ReadPair thành công trên service vừa gán; chỉ sau đó mới sang nhánh Add ở mục 6.2.

Nếu một cổng preflight thất bại, giữ gate đóng và không đi sang Add; các cờ ownership runtime vẫn false. Việc lưu reference để đọc không phải đã nhận ownership của service, cũng không phải bằng chứng profile/input sẵn sàng. Không gọi ReadPair khi hai field còn null rồi bỏ kiểm tra null để chữa lỗi thứ tự.

Không dùng controller 0 từ widget và không tạo settings thay thế. Interface subsystem có getter settings/query riêng; Python API chỉ làm nguồn tra cứu, không có script Python chạy trong ca. [Subsystem — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputLocalPlayerSubsystem?application_version=5.5)

### 6.2. Add có ownership

Add Editable priority 0 rồi System priority 10, mỗi lần Make Modify Context Options đặt:

```text
Ignore All Pressed Keys Until Release = true
Force Immediately = false
Notify User Settings = false
```

Notify=false vì đăng ký thủ công. Tài liệu 5.5 giới hạn held-key option với Boolean; không suy sang Axis. [ModifyContextOptions — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/ModifyContextOptions?application_version=5.5)

Đánh cờ trách nhiệm sau từng yêu cầu Add; hậu kiểm membership/priority. Sai thì gate đóng, Remove đúng phần vừa nhận, Phase=Faulted, báo CONTEXT_POSTCHECK_FAILED. Không Clear All. Thành công chỉ Phase=Playing, gate vẫn false: membership không chứng minh rebuild/input.

### 6.3. Neutral gate và handler

AllLabKeysReleased chỉ true khi Is Input Key Down cho E/F/R/T/Tab trên self đều false. Raw-key query chỉ dùng cho neutral, không nhận nghiệp vụ.

```text
Tick:
  nếu Playing và not busy và not armed và AllLabKeysReleased:
      armed=true

IA_GalleryInteract Triggered:
  nếu không Playing hoặc busy hoặc not armed: return
  nếu InteractCount hết miền: Fault(COUNTER_LIMIT); return
  InteractCount += 1
  PrintState(INTERACT_ACCEPTED)
```

Inspect tương tự. Không đếm ở Tick hoặc từ raw E/F. IA_OpenBindings chỉ OpenEditor khi Playing, not busy, armed; hạ gate trước tạo widget.

Mất focus/key state bất thường giữ gate đóng để điều tra, không tự tăng counter. Tab chỉ mở từ gameplay; widget có Close/Escape vì UI Only không bảo đảm Controller nhận Tab để đóng.

## 7. OpenEditor, Stage và Discard

### 7.1. Chụp trước khi hiển thị

```text
OpenEditor:
  yêu cầu Playing, not busy, context thuộc fixture
  armed=false
  ReadPair -> LiveProfile, LiveA, LiveB
  lỗi hoặc Widget tồn tại bất thường -> Fault, return false
  OpenedProfileId=LiveProfile
  BaseInteract=LiveA; BaseInspect=LiveB
  DraftInteract=LiveA.CurrentKey; DraftInspect=LiveB.CurrentKey
  SelectedRow=Gallery.Interact
  Create WBP_GalleryBindings với OwningPlayer=self, Add to Viewport
  nếu display thất bại: Playing, gate false, giữ lỗi, return false
  Phase=Editing; cursor=true
  Set Input Mode UI Only với focus vào nút hàng đầu
  RefreshWidget, return true
```

Đang Editing thì Open trả ALREADY_EDITING, không reset draft. Không gán E/F để che lỗi ReadPair.

### 7.2. StageKey

Hai nút chọn row chỉ nhận Gallery.Interact/Inspect. Bốn nút key truyền literal FKey E/F/R/T, không chuyển từ DisplayName.

StageKey yêu cầu Editing, not busy, owner hợp lệ và row/key trong whitelist. Chỉ sửa Draft của row, tính conflict=(hai draft bằng nhau), LastResult=DRAFT_CONFLICT hoặc DRAFT_STAGED, Refresh rồi trả true.

True nghĩa đã stage, không nghĩa đủ điều kiện Apply. Draft tạm trùng cho phép đổi chéo, profile chưa bị chạm.

### 7.3. Discard và defaults

DiscardDraft yêu cầu Editing/not busy, chép Base.CurrentKey vào Draft, clear conflict, báo DRAFT_DISCARDED. Không Map/Save/Remove.

DefaultsToDraft còn phải ReadPair và SamePairBaseline để chặn drift; đạt thì chép Base.DefaultKey vào Draft. Nút ghi “Mặc định vào bản nháp”; chưa Apply thì live không đổi.

ResetAllPlayerKeysInRow tác động cả hàng, không là thao tác draft của sample. Thay bằng reset trực tiếp phải thiết kế lại Cancel/multi-slot/persistence. [ResetAllPlayerKeysInRow — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/ResetAllPlayerKe-?application_version=5.5)

### 7.4. View chỉ đọc

Widget không tự Map settings. Nhãn tách current từ ReadPair mới, draft, default, profile, ApplySerial/Result và SaveRequestSerial/ChangedSinceRequest. ReadPair lỗi thì hiện không đọc được, không giữ current cũ mà im lặng. Label có thể dịch; so sánh vẫn dùng FKey/Name.

## 8. ApplyDraft: sửa profile có kiểm chứng

### 8.1. Điều kiện trước side effect

ApplyDraft trả Success bool và Result String. False có thể xảy ra trước Map hoặc sau một lần Map; caller cần đọc Result, không tự suy false luôn giữ nguyên mọi thứ.

Preflight:

- Phase=Editing; bBusy=false; Widget và owner hiện hành hợp lệ.
- Hai draft trong whitelist, không trùng.
- ApplySerial chưa hết miền.
- Hai context vẫn là context của fixture, priority đúng.
- ReadPair thành công.
- ProfileId và cả hai row identity/key còn khớp baseline.
- Không có hệ khác cùng ghi hai mapping hoặc đổi profile qua callback trong lúc Apply.

Điều cuối là hợp đồng tích hợp của sample. bBusy chỉ chặn lời gọi lồng qua coordinator này, không khóa toàn bộ User Settings của engine. Một feature khác ghi trực tiếp cần dùng coordinator chung hoặc cơ chế điều phối riêng.

Nếu baseline drift, trả STALE_BASELINE trước Map. Không tự chép live mới vào Base rồi áp draft cũ, vì hành động đó có thể ghi đè một thay đổi mà người chơi chưa thấy.

Nếu draft bằng baseline cả hai key, trả NO_CHANGE, không tăng ApplySerial và không gọi Save. NO_CHANGE không xóa bChangedSinceSaveRequest của một lần Apply trước chưa yêu cầu lưu.

### 8.2. MakeArgs và một lần Map

Tạo helper MapOne dùng đúng row snapshot và một Key. Tạo **một FMapPlayerKeyArgs mới** mỗi lần, đặt đủ:

```text
MappingName                     = Row.MappingName
Slot                            = Row.Slot
HardwareDeviceId                = Row.DeviceName
ProfileId                       = OpenedProfileId
NewKey                          = Candidate
CreateMatchingSlotIfNeeded      = false
DeferOnSettingsChangedBroadcast = false
```

Không tái sử dụng FailureReason còn tag lỗi của lần trước. Tạo GameplayTagContainer rỗng, truyền vào Map Player Key và lấy container kết quả.

Nhánh 5.5 dùng ProfileId kiểu GameplayTag; hardware ID là một phần chọn mapping, còn CreateMatchingSlotIfNeeded=false không cho menu bịa một slot mới khi cấu hình lệch. [MapPlayerKeyArgs — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MapPlayerKeyArgs?application_version=5.5)

MapPlayerKey không trả bool thành công trực tiếp theo chữ ký 5.5; FailureReason và readback mới là căn cứ của helper. [MapPlayerKey — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/MapPlayerKey?application_version=5.5)

MapOne phải:

1. Kiểm tra profile đang chọn vẫn là OpenedProfileId trước lời gọi.
2. Gọi Map với args và container mới.
3. Đọc lại chính hàng bằng ReadSingleRow, không ReadPair giữa hai lần map.
4. Yêu cầu identity không đổi, CurrentKey đúng Candidate và FailureReason rỗng.
5. Kiểm tra profile vẫn đúng sau lời gọi.
6. Trả kết quả chi tiết, giữ tags nếu có.

Không dùng ReadPair ngay sau lần map đầu khi đổi chéo E/F. Ở mốc ấy profile có thể tạm E/E hoặc F/F; ReadPair cố ý từ chối cặp trùng và không phù hợp làm validator trung gian. Đọc từng hàng rồi đọc cả cặp ở cuối.

### 8.3. Graph Apply thành công

Trước Map, chụp WantInteract=DraftInteract, WantInspect=DraftInspect vào local variables. Không để widget sửa draft trong cùng lần thực hiện. Đặt bBusy=true; mọi đường return sau đó phải hạ nó, trừ việc Phase đã Faulted vẫn cần trả lại flag đúng.

```text
ApplyDraft:
  chạy toàn bộ preflight
  bBusy=true
  OldInteract=BaseInteract
  OldInspect=BaseInspect
  MapOne(OldInteract, WantInteract) -> A
  nếu A không đạt: đi RecoverOrFault
  MapOne(OldInspect, WantInspect) -> B
  nếu B không đạt: đi RecoverOrFault
  ReadPair -> NewProfile, NewA, NewB
  yêu cầu:
      NewProfile == OpenedProfileId
      SameRowIdentity(NewA, OldInteract)
      SameRowIdentity(NewB, OldInspect)
      NewA.CurrentKey == WantInteract
      NewB.CurrentKey == WantInspect
  nếu không đạt: đi RecoverOrFault
  gọi ApplySettings
  yêu cầu rebuild trên OwnedSubsystem với options đã nêu
  ReadPair thêm một lần, yêu cầu vẫn đúng cặp đã nhận
  nếu không đạt: Phase=Faulted; hạ busy; báo APPLIED_HOOK_DRIFT
  nếu đạt:
      BaseInteract=NewA; BaseInspect=NewB
      DraftInteract=NewA.CurrentKey; DraftInspect=NewB.CurrentKey
      ApplySerial += 1
      bChangedSinceSaveRequest=true
      LastResult=PROFILE_APPLIED_INPUT_NOT_VERIFIED
      bBusy=false
      RefreshWidget
      return true
```

Các node ở đây là recipe cần nối bằng execution wires và Branch, không phải code để dán vào C++. Có đủ local variables cho Old/Want/Readback; không dùng một biến Row chung bị ghi đè giữa hai action rồi gửi nhầm args.

### 8.4. ApplySettings và rebuild có ý nghĩa giới hạn

Theo tài liệu 5.5, ApplySettings mặc định phát OnSettingsApplied để bên liên quan phản ứng; nó không phải lời hứa mọi action của ứng dụng đã qua đúng một frame xử lý. Recipe yêu cầu rebuild riêng trên subsystem và vẫn thử input sau khi rời menu. [ApplySettings — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/ApplySettings?application_version=5.5)

Đặt Request Rebuild Control Mappings với Force Immediately=false, Ignore All Pressed Keys Until Release=true và loại rebuild phù hợp node của 5.5. Không “đợi 0,1 giây” rồi gán InputVerified=true. Truy vấn key hoạt động và thao tác phím mới là nhóm bằng chứng khác.

### 8.5. RecoverOrFault không giả atomic rollback

Lưu riêng Result của lần Map đầu, lần Map sau, readback và FailureReason. Nếu profile đã đổi hoặc row identity không còn khớp, không ghi “rollback” qua một owner đang khác: Phase=Faulted, gate đóng, không Save.

Nếu vẫn cùng profile và hai row identity đúng, chỉ có key ở trạng thái biết trước của lần Apply đang làm, được thử khôi phục:

1. MapOne hàng Interact về OldInteract.CurrentKey.
2. MapOne hàng Inspect về OldInspect.CurrentKey.
3. Dù một bước báo lỗi, thu kết quả cả hai bước, không xóa tags đầu tiên.
4. ReadPair và so toàn bộ cặp với Old.
5. Gọi ApplySettings và yêu cầu rebuild cho cặp đã khôi phục, rồi đọc lại.
6. Chỉ khi tất cả điều kiện của khôi phục đạt, giữ Phase=Editing, Base/Draft không đổi so trước Apply, trả APPLY_FAILED_PAIR_RESTORED.
7. Nếu không đạt, Phase=Faulted và trả APPLY_FAILED_RECOVERY_UNCONFIRMED.

Khôi phục cặp key không thu hồi event mà listener ngoài đã quan sát giữa hai Map. Nó không hoàn tác ghi đĩa của một listener vi phạm hợp đồng. Vì thế sample yêu cầu các listener thay đổi settings chỉ đọc/copy, không tự save, đổi profile hoặc gọi Map lồng trong Apply.

Nếu phát hiện current key ngoài các giá trị Old/Want có thể sinh bởi recipe, giữ Faulted và log; không lấy cờ not busy làm quyền ghi đè dữ liệu lạ. Đây là bảo vệ khỏi side effect ngoài phạm vi, không là một hệ transaction phân tán.

Không Save sau bất kỳ đường failure nào. UI phải nói “chưa xác nhận được trạng thái” nếu đúng là chưa xác nhận, không nói “đã về mặc định” chỉ vì đã gọi helper.

### 8.6. Đổi chéo và giới hạn transaction

Draft tạm trùng chỉ khóa Apply; không tự auto-swap hàng kia khi người chơi chưa xác nhận. Cặp F/E có thể đi qua F/F trong hai Map tuần tự; gate đóng và hợp đồng sole-writer bảo vệ phạm vi sample, không khiến trạng thái trung gian vô hình với plugin. Yêu cầu không bao giờ có trung gian trùng cần thiết kế transaction/profile staging khác.

## 9. Save, Close và kết thúc lifecycle

### 9.1. RequestSave không nhận draft thay profile

Nút **Yêu cầu lưu input settings** gọi RequestSave. Nó chỉ được phép khi Editing, not busy, profile không drift, draft đúng cặp Base đã được nhận và không có conflict.

Nếu draft khác Base, trả UNAPPLIED_DRAFT. Không âm thầm Apply trước Save và không lưu một cặp khác cặp đang được người chơi xem. Khi đã Apply nhưng chưa thử input, menu vẫn có thể yêu cầu lưu; nhãn phải nói rõ chưa có bằng chứng input. Baseline khuyến nghị thử input trước rồi mới trở lại menu để lưu.

Graph:

```text
RequestSave:
  kiểm tra Editing, not busy, settings/owner và serial
  ReadPair và đối chiếu OpenedProfileId + Base
  nếu draft khác Base: trả UNAPPLIED_DRAFT
  bBusy=true
  gọi OwnedSettings.SaveSettings()
  đọc lại profile, yêu cầu vẫn cùng Base
  nếu drift:
      Phase=Faulted; LastResult=SAVE_CALL_WITH_DRIFT; hạ busy
      return false
  SaveRequestSerial += 1
  bChangedSinceSaveRequest=false
  LastResult=SAVE_REQUESTED_DURABILITY_UNVERIFIED
  bBusy=false
  RefreshWidget
  return true
```

bChangedSinceSaveRequest chỉ nói về thay đổi coordinator biết từ yêu cầu gần nhất, không là xác nhận tệp. Chữ ký SaveSettings 5.5 trả void và thực hiện save đồng bộ theo cơ chế slot của lớp. Do đó true của wrapper chỉ nói precondition đạt, lời gọi đã trả về và profile vẫn đọc đúng; nó **không** là bool xác nhận ghi đĩa. [SaveSettings — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/SaveSettings?application_version=5.5)

SaveSettings lưu object settings theo cơ chế của nó, không chỉ hai ô đang hiện trên widget. Vì vậy sản phẩm phải được dựng trong project thử riêng. Khi ghép vào game có sensitivity, accessibility hoặc nhiều profile, nhãn và quyền save cần bao phủ toàn bộ dữ liệu có thể bị lưu, không hứa “chỉ lưu hai key” nếu API đang serialize nhiều hơn.

### 9.2. Nạp lại không phải chép draft vào runtime

Khi tạo LocalPlayer/settings của lượt chạy mới, sử dụng đường settings do hệ input cung cấp. StartLab đăng ký danh mục nếu cần rồi đọc profile. Không có bước “khởi tạo E/F” ghi đè current key mỗi BeginPlay.

Nếu lần trước đã lưu R/T, lần mới phải đọc current R/T và default E/F. Nếu đọc E/F, đó là một kết quả cần điều tra: khác user, khác binary, không nạp save hoặc lần save trước không bền đều là khả năng cần chứng cứ. Không tự gán lại R/T từ một biến editor để làm ca persistence qua.

### 9.3. CloseEditor

CloseEditor khi Editing và not busy:

1. Hạ bGameplayArmed=false.
2. Hủy bỏ draft chưa Apply bằng cách bỏ widget; không Map để khôi phục bất kỳ thứ gì.
3. Remove From Parent của đúng Widget, clear reference.
4. Set Input Mode Game Only trên chính Controller, show cursor=false và trả focus cho game viewport theo thiết kế.
5. Phase=Playing.
6. Để neutral gate ở mục 6.3 quyết định lúc nhận gesture mới.
7. Ghi EDITOR_CLOSED, không đổi InteractCount, InspectCount, ApplySerial hoặc SaveRequestSerial.

Một lần Apply đã thành công vẫn còn hiệu lực sau Close; Bỏ nháp không hoàn tác Apply trước. Cần ghi ý nghĩa này ngay trên menu, tránh tên nút Cancel khiến người chơi tưởng mọi thay đổi từ lúc mở đều được hoàn lại.

Khi Faulted, nút Close có thể tháo display để người thử xem log nhưng không chuyển gameplay về Playing. Giữ Faulted và gate đóng, không cho lỗi bị che bằng một lần đóng/mở UI.

### 9.4. Fault và StopLab

Fault(Error) đặt Phase=Faulted, bGameplayArmed=false, LastResult=Error. Nó không reset key, không Save và không cố chọn một profile thay thế. Giữ widget nếu đang có để hiển thị chẩn đoán và lối đóng.

StopLab:

- Phase=Stopped, bGameplayArmed=false trước khi gỡ context.
- Gỡ đúng Editable/System nếu cờ ownership tương ứng đã được set; không Clear All Mappings.
- Remove widget của mình, clear references về widget.
- Không unregister danh mục settings chỉ vì coordinator kết thúc.
- Không lưu và không hoàn tác profile. Lựa chọn trong User Settings không có lifetime bằng widget.
- Clear các reference dùng việc vận hành sau khi đã dọn; không hủy subsystem/settings.

EndPlay gọi StopLab nhưng **không giành focus cuối cùng** từ World hoặc màn đang tiếp quản. CloseEditor chủ động có thể đổi routing về gameplay; EndPlay teardown không nên dùng cùng nhánh focus một cách mù quáng.

Nếu dừng giữa Apply do callback tùy ý hủy World, hợp đồng đồng bộ của sample đã bị phá. Không có lời hứa recovery sau process bị đóng cưỡng bức, lỗi fatal hoặc listener phá context trong commit. Ghi giới hạn thay vì gọi đó là transaction an toàn tuyệt đối.

## 10. Dựng widget, mode và map

### 10.1. Cấu trúc WBP_GalleryBindings

Tạo Vertical Box chứa:

- Text tiêu đề “Điều khiển bảo tàng”.
- Text profile và Result.
- Hai hàng Current / Draft / Default.
- Button chọn hàng Interact, button chọn hàng Inspect.
- Bốn button ứng viên E, F, R, T.
- Button Apply.
- Button Bỏ nháp.
- Button Mặc định vào bản nháp.
- Button Yêu cầu lưu input settings.
- Button Close.
- Text ghi rõ: “Apply đổi profile; Save riêng; chưa xác nhận lưu bền”.

Đặt các button cần điều hướng là focusable. Khi Construct, lấy Get Owning Player rồi cast BP_GalleryRebindController; sai owner thì vô hiệu button ghi và hiện OWNER_UNAVAILABLE, không fallback sang controller 0.

### 10.2. Execution của button

Mỗi button chỉ có một đường OnClicked:

| Button | Lời gọi |
| --- | --- |
| Chọn Interact | SelectRow(Gallery.Interact) |
| Chọn Inspect | SelectRow(Gallery.Inspect) |
| E/F/R/T | StageKey(SelectedRow, literal tương ứng) |
| Apply | ApplyDraft, hiện Result |
| Bỏ nháp | DiscardDraft |
| Mặc định vào bản nháp | DefaultsToDraft |
| Yêu cầu lưu | RequestSave |
| Close | CloseEditor |

Disable các nút ghi khi bBusy hoặc Faulted. Disable Apply khi draft conflict; Controller vẫn kiểm tra lại để việc khóa UI không thành hàng rào duy nhất.

Override xử lý Escape trong widget: khi nhận đúng key và owner hợp lệ, gọi CloseEditor rồi trả Handled; các key khác để lớp UI xử lý bình thường. Không giả rằng Tab mở menu ở gameplay cũng phải đóng được khi UI Only.

Candidate button chỉ đổi draft khi được kích hoạt như button. Nhấn E ở vùng trống của menu không được hiểu là đang capture E. Đây là lựa chọn thiết kế của sample, không thiếu một bước cài global keyboard hook.

### 10.3. GameMode và level

Trong BP_GalleryRebindMode, đặt PlayerControllerClass=BP_GalleryRebindController. Dùng một map thử không có input driver khác, không có Level Blueprint map E/F, không có widget khác tự Apply settings.

Có thể dùng camera tĩnh đặt trong map để nhìn bảng, nhưng camera không tham gia logic remap. Counters là đầu ra trình bày của fixture; bài không triển khai vận động Pawn hoặc xoay một actor vật lý từ key.

Lưu asset và map, kiểm tra World Settings đang dùng đúng mode. Project có thể dùng pawn mặc định của riêng nó, nhưng baseline chỉ cần đường PlayerController nhận action; nếu pawn/template tự cài context thì phải tắt đường trùng trong project thử hoặc ghi rõ baseline không còn hợp lệ.

Trong BeginPlay của Controller gọi StartLab. Sau đó không mở menu tự động; đợi neutral gate và Tab để phép thử đi qua đúng đường input mở menu.

### 10.4. Truy vấn runtime và log

Tạo PrintState(CaseLabel) in:

```text
Case, Phase, LocalPlayer identity, ProfileId
Interact current/default/draft
Inspect current/default/draft
row slot/device metadata
context membership/priority
ApplySerial, SaveRequestSerial, ChangedSinceRequest
InteractCount, InspectCount, GameplayArmed
LastResult, LastFailureTags
```

Tạo ReadActiveKeys dùng Query Keys Mapped To Action của subsystem cho hai action. Khi context/rebuild ổn định trong baseline, kỳ vọng đúng một key cho mỗi action và khớp profile. Nếu query có key khác, giữ chênh lệch để điều tra context; không thay profile label bằng query như thể chúng là cùng một lớp.

Query không thay thử input thực: một mapping có mặt không chứng minh focus, trigger và guard đã cho phép handler. Ngược lại, một handler bị chặn khi Editing là hành vi chủ đích, không là remap thất bại.

## 11. Ma trận nghiệm thu và hồ sơ chưa chạy

### 11.1. Baseline không trộn với dữ liệu cũ

Trước baseline, dùng project thử với profile đã biết hợp lệ, pair E/F và defaults E/F. Nếu cần đưa về mặc định từ một thử trước, dùng DefaultsToDraft → Apply có chủ đích, rồi bắt đầu hồ sơ baseline mới. Không xóa save hay reset counters giữa các bước để làm số liệu khớp.

Gọi A0 là ApplySerial ở đầu baseline, S0 là SaveRequestSerial lúc đó. Counters hành vi trong một Controller mới bắt đầu 0/0. Nếu tái dùng Controller sau thử khác, ghi counter gốc và đối chiếu delta, không báo tuyệt đối 0.

| Ca | Thao tác | Oracle cần đối chiếu | Hiện có |
| --- | --- | --- | --- |
| B00 | Start, nhả các key | Playing, pair E/F, defaults E/F, armed sau neutral | NOT RUN |
| B01 | Nhấn/nhả E, rồi F | Interact=1, Inspect=1 | NOT RUN |
| B02 | Tab mở menu | Editing, baseline/draft E/F, counters 1/1 | NOT RUN |
| B03 | Stage Interact=R | Draft R/F, profile E/F, ApplySerial A0 | NOT RUN |
| B04 | Stage Inspect=R | Draft R/R conflict, profile E/F, Apply bị chặn | NOT RUN |
| B05 | Stage Inspect=T, Apply | Profile/draft/base R/T, ApplySerial A0+1, save serial S0 | NOT RUN |
| B06 | Close, nhả key, nhấn R rồi T | Counters 2/2, active query R/T | NOT RUN |
| B07 | Nhấn E và F | Counters vẫn 2/2 trong context baseline | NOT RUN |
| B08 | Mở menu, Stage E/F rồi Bỏ nháp | Draft quay R/T, profile vẫn R/T | NOT RUN |
| B09 | Yêu cầu lưu khi draft==base | Serial S0+1, SAVE_REQUESTED_DURABILITY_UNVERIFIED | NOT RUN |
| B10 | Close | Profile R/T, không tự lưu lần nữa | NOT RUN |

Sau B05, query chưa khớp thì chưa nhận B06; không dùng Delay cố định hoặc số callback rebuild làm bằng chứng.

### 11.2. Ca khởi động lại riêng

Persistence cần một lượt executable mới, không chỉ đóng rồi mở widget:

1. Hoàn thành yêu cầu save của B09 và giữ log profile/local-user/executable.
2. Thoát ứng dụng theo đường thông thường, không chỉnh asset hoặc defaults giữa hai lượt.
3. Mở lại đúng output/configuration và cùng phạm vi người dùng.
4. StartLab đọc settings hiện hành, đăng ký danh mục nếu cần.
5. Kiểm tra current R/T, default E/F trước khi gọi Apply hoặc Save mới.
6. Thử R/T tạo đúng hai hành vi, E/F không làm tăng trong context baseline.
7. Ghi cả profile readback và input thực của lượt mới.

P01 xác nhận profile, P02 xác nhận input; không kéo kết quả này sang kết quả kia. Mở lại PIE không chứng minh cold start packaged.

Ca reset mặc định P03 là lượt riêng: DefaultsToDraft → Apply → thử E/F → RequestSave → thoát/mở lại → xác nhận current/default E/F. Không lấy kết quả chưa save rồi suy sau restart bắt buộc về default; vẫn có thể nạp cặp đã lưu ở lần trước.

### 11.3. Các ca từ chối độc lập

| Ca | Điều kiện thử trong project sandbox | Kết luận mong đợi |
| --- | --- | --- |
| R01 | Candidate Tab hoặc Invalid qua lời gọi trực tiếp | Từ chối trước Map, không đổi draft/profile |
| R02 | Draft R/R | DRAFT_CONFLICT, không tăng ApplySerial |
| R03 | Profile đổi sau OpenEditor | STALE_BASELINE, không ghi draft cũ lên profile mới |
| R04 | Bên khác đổi current key sau OpenEditor | STALE_BASELINE trước Map |
| R05 | Hàng có thêm slot/hardware mapping | SCHEMA_MISMATCH, không tự xóa phần tử |
| R06 | DefaultKey không phải E/F do asset đổi | DEFAULT_MISMATCH, dừng kiểm tra migration |
| R07 | Settings null hoặc chưa bật tính năng | USER_SETTINGS_UNAVAILABLE, không tạo instance tạm |
| R08 | IMC đã được owner khác cài trước Start | CONTEXT_ALREADY_APPLIED, không Clear All |
| R09 | Save khi draft chưa Apply | UNAPPLIED_DRAFT, không gọi SaveSettings |
| R10 | Apply có lỗi sau lần Map đầu | Khôi phục có readback hoặc Faulted, không Save |
| R11 | Recovery không được xác nhận | Faulted, gate đóng, giữ lỗi đầu tiên |
| R12 | Close sau Apply nhưng chưa Save | Profile vẫn pair mới; không hứa persistence |
| R13 | Giữ một candidate khi đóng menu | Không tính gesture cũ; cần nhả rồi nhấn mới theo scope thử |
| R14 | EndPlay khi menu đang mở | Gỡ display/context riêng, không Save và không giành focus cuối |

R03/R04/R10/R11 cần harness hoặc điều kiện thật sự tạo được. Chỉ gọi một event giả “MapFailed” trong widget không chứng minh engine đã đi qua đường lỗi ấy. Không phá save thật, không làm đầy đĩa hoặc tác động dữ liệu của ứng dụng khác để tạo ca failure.

### 11.4. Phiếu chứng cứ đầu-cuối

```json
{
  "fixture": "GalleryBindingsLab",
  "engineTarget": "5.5",
  "observedEnginePatch": null,
  "executableAndConfig": null,
  "localUserScope": null,
  "profileIdentifier": null,
  "assetDefaults": ["E", "F"],
  "acceptedProfilePair": null,
  "activeQueryPair": null,
  "observedInputCounts": null,
  "applyResult": "NOT RUN",
  "saveRequestResult": "NOT RUN",
  "restartProfileResult": "NOT RUN",
  "restartInputResult": "NOT RUN"
}
```

Null là chưa quan sát. Giữ expected/observed riêng, không copy R/T vào readback chỉ vì đã bấm hai nút.

Build/compile chưa đạt thì dừng runtime và giữ lỗi đầu tiên. Setup khác schema thì sửa cấu hình hoặc thiết kế migration; không sửa oracle theo profile sai để báo PASS. Một lần reset defaults đúng không chứng minh mọi thiết bị hoặc mọi user đều được bảo vệ.

### 11.5. Cổng chứng cứ không thay thế nhau

Hồ sơ phải gắn với đúng bộ asset mục 3, graph Controller/Widget và dữ liệu của cùng project thử. Ghi engine patch/build, executable/configuration, phạm vi LocalPlayer/user, profile identifier và metadata hai hàng. Bảy cổng dưới đây đều **NOT RUN**; một lời gọi save đã trả về không tự đánh dấu các cổng còn lại đạt.

| Cổng | Chứng cứ phải giữ của đúng ca | Hiện có |
| --- | --- | --- |
| Tích hợp | Blueprint compile, node/struct của 5.5 có đủ trường cần kiểm tra; runtime class và asset thật | NOT RUN |
| Setup và ownership | Service refs được gán trước ReadPair, exact-one row, default E/F, context chưa do bên khác cài | NOT RUN |
| Draft và conflict | B02–B05 ghi profile/draft riêng, lần R/R bị chặn và ApplySerial chỉ tăng sau cặp R/T được nhận | NOT RUN |
| Profile và input | B06/B07 giữ readback, active query, focus/gate và thao tác R/T rồi E/F thực; không dùng label thay handler | NOT RUN |
| Failure/recovery | R03/R04/R10/R11 ở ca độc lập, ghi trạng thái sau từng Map và nhãn restored hoặc unconfirmed đúng thực tế | NOT RUN |
| Save và restart | B09 là lời gọi save riêng; P01/P02 đọc executable mới trước ghi mới và thử input; P03 là ca default riêng | NOT RUN |
| Kết thúc | Close/Stop/EndPlay gỡ phần riêng, không auto-save hoặc giành focus của World tiếp quản | NOT RUN |

Compile chưa đạt thì lưu lỗi đầu tiên và dừng runtime. R10 không dựng được lỗi giữa hai Map thì vẫn chưa thử recovery; không giả một FailureReason trong widget rồi nhận đường engine đạt. Khi một bước lệch, giữ snapshot đầu tiên lệch cùng identity, không đổi oracle hay xóa save để tạo B00 đẹp. Hồ sơ restart thiếu phạm vi user/configuration không đủ để quy một cặp key về lỗi lưu hoặc lỗi nạp.

## 12. Lý do thiết kế và đánh đổi

- **Draft riêng:** bỏ nháp và đổi chéo chưa gây side effect; đổi lại UI cần current/draft/default riêng.
- **Identity đầy đủ:** chặn ghi nhầm profile/slot/device; baseline phải từ chối schema phức tạp thay vì đoán.
- **Whitelist hẹp:** giữ lối mở menu và dễ kiểm chứng; chưa là remap/accessibility cho mọi thiết bị.
- **Readback/recovery:** phát hiện trạng thái lệch; không cấp atomicity hoặc thu hồi callback đã phát.
- **Apply/Save tách biệt:** phân biệt runtime với lưu bền; UI phải giải thích mức bằng chứng.
- **Defaults vào draft:** không sửa live do click nhầm; vẫn cần Apply và Save riêng.
- **Ownership giới hạn:** không phá feature khác; tích hợp nhiều writer cần coordinator chung.
- **Fault không tự chữa:** bảo vệ dữ liệu chưa hiểu; ca lỗi cần chẩn đoán, không retry mù.

Đây là recipe học tập, không là giao diện sản phẩm thương mại hoàn chỉnh. Gộp Apply/Save cần hợp đồng lỗi rõ hơn, không chỉ đổi nhãn.

### 12.1. Bàn giao ca đầu-cuối và nhánh dừng

Bộ sản phẩm gồm enum/struct, Controller, mode, widget, ba action, hai context và map đã liệt kê, cùng các graph mục 5–10 và hồ sơ B/P/R. Các khối text là recipe để người học dựng và compile Blueprint, không phải asset engine đã tạo sẵn. Baseline từ E/F đi qua draft R/R bị từ chối, nhận R/T, thử input rồi yêu cầu save; kết quả cuối B10 là profile R/T, counters 2/2, ApplySerial=A0+1 và SaveRequestSerial=S0+1. Đó mới là oracle của lượt hiện tại, chưa là kết luận P01/P02 sau restart.

Tám lựa chọn trên bảo vệ các ranh giới khác nhau. Draft làm thao tác bỏ nháp có nghĩa nhưng không hoàn tác Apply; identity giữ đúng hàng nhưng không khóa writer ngoài; whitelist giữ lối Tab nhưng không là remap gamepad; readback phát hiện lệch nhưng không tạo transaction. Vì vậy, tích hợp vào sản phẩm nhiều profile cần thay hợp đồng cùng ca nghiệm thu, không chỉ mở thêm button ứng viên.

**Ngoại lệ trước và sau ghi:** STALE_BASELINE hoặc DRAFT_CONFLICT bị chặn trước Map; thất bại sau Map đầu có thể đã đổi một hàng. Chỉ nhãn APPLY_FAILED_PAIR_RESTORED với đủ hậu kiểm mới cho phép tiếp tục Editing; APPLIED_HOOK_DRIFT và recovery không xác nhận giữ Faulted, không Save. Cặp restored có thể là R/T nếu đó là baseline trước lượt Apply, không mặc định E/F. Caller phải giữ kết quả chi tiết thay vì áp quy tắc “false nghĩa mọi trường không đổi”.

**Ngoại lệ của save:** SAVE_CALL_WITH_DRIFT xảy ra sau lời gọi save, nên không có quyền kết luận “không có gì được lưu”. Hạ gate và giữ chẩn đoán/profile thực, không gọi Save lại tự động để cố sửa. Thiết kế tích hợp cần chặn writer ngoài trong khoảng đồng bộ đã nêu; sample không giải quyết listener tùy ý đổi profile hoặc serialize dữ liệu lạ giữa lời gọi. Những giới hạn này được phân tích từ recipe, chưa có bằng chứng runtime.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả | Cách sửa |
| --- | --- | --- |
| Nhãn R nhưng E vẫn tác động | Chỉ sửa draft/UI hoặc context/rebuild chưa phù hợp | Đọc riêng profile, active query và input thực |
| Đổi một người làm người khác đổi theo | Sửa IMC asset hoặc chọn sai owner | Dùng settings của đúng LocalPlayer, không sửa asset |
| Mở game là về E/F | BeginPlay tự ghi defaults hoặc lưu/nạp sai scope | Bỏ ghi defaults tự động; ghi hồ sơ restart |
| Save bấm khi draft R/T nhưng runtime E/F | Save không Apply draft | Khóa Save bằng UNAPPLIED_DRAFT |
| Profile có slot thứ hai bị ghi nhầm | Chọn phần tử đầu set | Chặn schema ngoài scope hoặc thiết kế multi-slot thật |
| UI dịch tên thì mất lựa chọn | Dùng DisplayName làm identity | Giữ Name ổn định, label chỉ để trình bày |
| Trùng key nhưng vẫn Apply | Chỉ kiểm tra key hợp lệ, quên kiểm tra cặp | Validate draft pair trước Map |
| Chọn đổi chéo bị kẹt | Cấm mọi draft tạm trùng | Cho stage riêng, chỉ chặn Apply khi cặp chưa hợp lệ |
| Cancel làm mất thay đổi đã Apply | Gán nghĩa rollback cho nút bỏ draft | Đặt tên và hợp đồng rõ, không Map trong Discard |
| Menu đóng không mở lại được | Cho remap mất đường mở cấu hình | Giữ action System ngoài danh sách đổi |
| Một tag lỗi cũ làm lần sau luôn fail | Tái sử dụng FailureReason container | Container mới cho mỗi Map, lưu lỗi để báo riêng |
| Thêm slot “cho khỏi lỗi” | Bật CreateMatchingSlotIfNeeded khi schema sai | Giữ false trong baseline và sửa metadata gốc |
| Recovery gọi xong là báo thành công | Không đọc lại cặp và profile | Chỉ nhận restored khi tất cả hậu điều kiện đạt |
| ApplySettings được hiểu là lưu | Nhầm notification/apply hook với persistence | Giữ Apply và Save cùng nhãn bằng chứng riêng |
| Save wrapper trả true bị hiện “đã ghi đĩa” | Gộp execution return với kết quả durability | Hiện yêu cầu lưu; xác nhận qua cơ chế có kết quả và ca restart |
| Đóng menu bị nhận phím cũ | Không có neutral gate hoặc scope thử không đúng | Hạ gate trước routing, nhả rồi nhấn mới và kiểm chứng |
| Stop xóa phím feature khác | Clear All hoặc gỡ context không thuộc mình | Remove đúng asset đã nhận ownership |
| Đổi profile ngoài menu vẫn bị ghi draft cũ | Không so lại identifier/baseline | Từ chối STALE_BASELINE trước side effect |
| Query key đúng nhưng action không chạy | Focus, trigger hoặc guard khác | Debug từng lớp, không Map đi Map lại ngẫu nhiên |
| Reset một hàng xóa lựa chọn thiết bị khác | Dùng API reset rộng hơn ô đang chọn | Thiết kế scope reset rõ hoặc dùng draft theo ô đã đọc |

## 14. Bài thực hành độc lập

### Bài 1. Đổi chéo không sửa live sớm

Live ban đầu Interact=E, Inspect=F, ApplySerial=7, SaveRequestSerial=2. Người chơi stage Interact=F, rồi Inspect=E, sau đó Apply thành công và chưa Save.

Ghi draft/live/conflict/serial sau mỗi bước. Một UI auto-Map ở lần stage đầu vi phạm hợp đồng nào?

### Bài 2. Profile mới có cùng key

Menu mở trên profile P với cặp R/T. Trong lúc chỉnh thành E/F, bên ngoài đổi sang profile Q cũng có R/T. Có được coi baseline vẫn đúng vì hai key không đổi không? Nêu kết quả và phần dữ liệu không được phép sửa.

### Bài 3. Một apply thất bại ở nửa sau

Baseline E/F, Want R/T. Map hàng đầu đạt R; hàng sau trả FailureReason khác rỗng và vẫn là F. Profile/identity vẫn nguyên. Mô tả đường recovery, key mong đợi và nhãn được phép báo nếu readback cuối là E/F. Nếu readback là R/F thì khác gì?

### Bài 4. Tính đúng các bộ đếm

Controller mới, cặp R/T đã được profile nạp. Người chơi nhấn R hai lần, T một lần, mở menu, stage E/F rồi Bỏ nháp, đóng menu, nhả key và nhấn R thêm một lần.

Cho InteractCount, InspectCount, current và tình trạng draft ở hai mốc: ngay sau Close, rồi sau lần nhấn R mới cuối cùng. Việc chưa gọi Save trong lượt này có chứng minh profile trên đĩa đang là E/F không?

### Bài 5. Reset và lưu là hai ca

Cặp current R/T, default E/F. Người chơi DefaultsToDraft rồi Close, chưa Apply. Lần khác họ DefaultsToDraft → Apply → thử E/F → RequestSave → thoát/mở lại.

Phân biệt kết quả runtime và bằng chứng persistence của hai ca. Không giả SaveSettings đã trả bool ghi đĩa.

### Bài 6. Nhận định báo cáo

Một báo cáo viết: “Menu hiện T, ApplySettings đã gọi, settings save node chạy xong nên remap mọi tay cầm và tất cả tài khoản đã an toàn.”

Chỉ ra ít nhất năm chỗ vượt chứng cứ, rồi viết lại kết luận ngắn phù hợp với sample một LocalPlayer, một slot bàn phím.

## 15. Câu hỏi tự kiểm tra

1. Vì sao mapping name không nên là chuỗi “Đọc nhãn” được dịch trên widget?
2. RegisterInputMappingContext và AddMappingContext khác nhau ở trách nhiệm nào?
3. Tại sao không đọc phần tử đầu của một set có hai FPlayerKeyMapping?
4. Draft có thể trùng key trong bước trung gian không, và khi nào phải chặn?
5. Vì sao ReadSingleRow phù hợp giữa hai Map khi đổi chéo hơn ReadPair?
6. bBusy có khóa mọi nơi khác sửa User Settings không?
7. ApplySettings mặc định của nhánh được dẫn chứng minh điều gì và chưa chứng minh gì?
8. SaveRequestSerial tăng có đồng nghĩa một tệp đã bền trên đĩa không?
9. Vì sao EndPlay không nên dùng nguyên nhánh CloseEditor giành focus về game viewport?
10. Cần những chứng cứ nào để nhận “R/T trở lại sau khi mở executable mới”?

## 16. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Sau stage đầu, draft F/F conflict=true nhưng live E/F, serial 7/2. Sau stage thứ hai, draft F/E conflict=false, live vẫn E/F. Apply được nhận thì live/base/draft F/E, ApplySerial=8, SaveRequestSerial=2, ChangedSinceSaveRequest=true. Auto-Map ở stage đầu bỏ ranh giới draft và có thể làm profile tạm trùng trước khi người chơi xác nhận.

**Bài 2.** Không. Identifier Q khác P làm STALE_BASELINE dù key trùng. Không ghi draft của P vào Q, không reset Q, không tự chọn lại P để tiếp tục mà người dùng chưa thấy thay đổi. Cần đóng/refresh có chủ đích để bắt đầu lượt chỉnh mới.

**Bài 3.** Giữ lỗi Map thứ hai, thử Map Interact về E rồi Inspect về F với args đúng scope, container mới cho từng lần; đọc lại cặp/profile, apply hook/rebuild và hậu kiểm. Nếu mọi bước khôi phục đạt, báo APPLY_FAILED_PAIR_RESTORED và vẫn Editing, không tăng ApplySerial, không Save. Nếu cuối R/F, không xác nhận restored; chuyển Faulted, gate đóng, giữ trạng thái thực. Không gọi đó là mặc định hoặc atomic rollback.

**Bài 4.** Ngay sau Close, counters vẫn 2/1, current R/T; draft đã bị bỏ cùng menu, baseline cuối của lượt chỉnh vẫn R/T. Stage và Discard không tạo input gameplay. Sau khi nhả rồi nhấn R mới, counters mới thành 3/1, current vẫn R/T. Không gọi Save trong lượt này không cho biết đĩa là E/F: có thể R/T đã được lưu từ lượt trước. Cần đọc/kiểm chứng đúng nguồn, không suy từ sự vắng mặt của một lời gọi.

**Bài 5.** Ca đầu chỉ từng có draft E/F; Close bỏ draft nên runtime vẫn R/T. Ca sau Apply mới đổi profile; input E/F đúng là chứng cứ hành vi của lượt đó. RequestSave là yêu cầu theo API, chưa là bool durability. Chỉ khi executable mới cùng user/configuration đọc E/F và input phù hợp mới nhận các cổng persistence tương ứng của ca sau.

**Bài 6.** Label có thể chỉ là draft; ApplySettings không xác nhận mọi input đã rebuild; lời gọi save void không trả kết quả ghi đĩa; chưa có restart; baseline chỉ một LocalPlayer/slot bàn phím; chưa có gamepad; chưa có tài khoản khác; chưa có bằng chứng rollback hoặc metadata phức tạp. Kết luận phù hợp: “Profile của LocalPlayer thử nghiệm đã được đọc lại theo cặp dự kiến; yêu cầu áp dụng và lưu đã được gửi. Input và lần khởi động mới chỉ được nhận đạt sau các cổng chứng cứ riêng.”

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Tên dịch là trình bày và có thể thay theo ngôn ngữ; mapping name ổn định giữ identity của lựa chọn đã lưu.
2. Đăng ký cung cấp danh mục cho settings; add context cài tập mapping hoạt động cho owner subsystem. Một việc không tự chứng minh việc kia.
3. Set không có “phím chính” theo vị trí; hai phần tử có thể khác slot/hardware. Baseline từ chối schema ngoài scope thay vì đoán.
4. Có, để hoàn tất thao tác đổi chéo trong draft. Apply chặn nếu cặp cuối vẫn trùng hoặc key ngoài whitelist.
5. Sau map đầu cặp có thể tạm trùng; validator từng hàng kiểm tra đúng kết quả trung gian, còn ReadPair dành cho cặp hoàn chỉnh.
6. Không. Nó chỉ ngăn tái nhập qua coordinator. Các writer ngoài cần một hợp đồng chung, không được tự ghi lồng trong callback.
7. Tài liệu 5.5 mô tả hook phát thông báo áp dụng mặc định. Nó không chứng minh input thiết bị, focus, persistence hay mọi target đã đúng.
8. Không. Serial của fixture đếm yêu cầu được gửi trong Controller; chữ ký save void không cấp bool durability.
9. World/UI mới có thể đang tiếp quản focus. Teardown chỉ dọn phần mình sở hữu, không giành đường nhập cho một phiên đã kết thúc.
10. Cần identity ứng dụng/cấu hình/user phù hợp, profile current R/T cùng defaults còn E/F trước khi ghi mới, active mapping và thao tác R/T thực của lượt mới. Chỉ mở lại widget không đủ.

</details>

## 17. Checklist nghiệm thu

- [ ] Ghi rõ nhánh engine và không trộn ProfileId của 5.5 với struct từ bản khác.
- [ ] Dùng đúng owning Controller/LocalPlayer/subsystem/settings.
- [ ] Hai mapping có Name ổn định, đúng IA, First slot và hardware metadata đã đọc.
- [ ] Profile runtime exact-one và default E/F được kiểm tra trước khi chỉnh.
- [ ] Stage, Discard và DefaultsToDraft không gọi Map hoặc Save.
- [ ] Apply kiểm tra whitelist, conflict, drift và serial trước side effect.
- [ ] Mỗi Map có args/container mới, giữ FailureReason và readback riêng.
- [ ] Đổi chéo không dùng validator cặp trùng ở mốc trung gian.
- [ ] Recovery chỉ được nhận khi hậu kiểm đủ, không che trạng thái Faulted.
- [ ] Apply, rebuild query, input thực và save không dùng chung một nhãn PASS.
- [ ] Không tự Save khi startup, Close hoặc EndPlay.
- [ ] Nhãn save nói đúng mức yêu cầu, không suy một bool ghi đĩa không tồn tại.
- [ ] Có lối đóng menu và mở lại cấu hình không bị remap mất.
- [ ] Teardown không Clear All, không xóa save hoặc reset profile ngoài scope.
- [ ] Giữ hồ sơ riêng cho restart, reset-defaults và các ca failure thực sự tạo được.
- [ ] Chưa chạy thì để NOT RUN, không chép oracle sang observed.

## 18. Tài liệu tham khảo chính thức

Recipe không chạy Python; các trang Python API của Epic dùng để đối chiếu struct/property. Liên kết API không chứng minh asset đã compile hoặc save thành công.

1. [User Settings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings?application_version=5.5): profile và service.
2. [Player Mappable Key Settings, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PlayerMappableKeySettings?application_version=5.5): Name và metadata.
3. [FPlayerKeyMapping, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UserSettings/FPlayerKeyMapping?application_version=5.5): current/default/slot/device.
4. [MapPlayerKeyArgs, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MapPlayerKeyArgs?application_version=5.5): các trường chọn mapping.
5. [MapPlayerKey, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/MapPlayerKey?application_version=5.5): FailureReason.
6. [ApplySettings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/ApplySettings?application_version=5.5): hook áp dụng.
7. [SaveSettings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/SaveSettings?application_version=5.5): save trả void.
8. [ResetAllPlayerKeysInRow, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UserSettings/UEnhancedInputUserSettings/ResetAllPlayerKe-?application_version=5.5): reset cả hàng.
9. [LocalPlayer subsystem, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputLocalPlayerSubsystem?application_version=5.5): context/query/rebuild.
10. [ModifyContextOptions, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/ModifyContextOptions?application_version=5.5): options và giới hạn Boolean.

Các nguồn bổ trợ về profile identifier, hardware, registration và developer settings nằm cạnh luận điểm tương ứng. Trang developer settings hiện hành hiển thị nhánh mới hơn 5.5: không dùng trường mới làm bằng chứng cho baseline. GalleryBindingsLab, whitelist, graph, chính sách recovery và oracle là thiết kế học tập riêng, chưa có kết quả engine thực thi.
