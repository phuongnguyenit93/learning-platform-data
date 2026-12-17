# Phối hợp input mode, con trỏ và focus giữa gameplay với giao diện

> **Trọng tâm bài học:** Một bảng thông tin đã xuất hiện không có nghĩa bàn phím đang điều khiển bảng đó, và một con trỏ đang nhìn thấy không chứng minh gameplay đã ngừng nhận lệnh. **Nguyên tắc cốt lõi:** Phối hợp đường nhận input, con trỏ và focus bằng một router có chủ sở hữu, rồi kiểm tra riêng quyền sửa trạng thái thay vì dùng một dấu hiệu hiển thị làm bằng chứng cho cả hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt input mode, focus theo người dùng, hit testing, mouse capture và Input Mapping Context.
2. Thiết kế đường mở, đổi chế độ và đóng một Widget mà không để quyền điều khiển bị mắc kẹt trong UI.
3. Đặt focus vào một control có thể tương tác, rồi kiểm tra trạng thái quan sát thay vì suy từ lời gọi setter.
4. Giải thích vì sao UI Only cần đường thoát ở UMG, còn Game And UI vẫn cần cổng nghiệp vụ của gameplay.
5. Dọn đúng Widget và Mapping Context của mình, không reset trạng thái do tính năng khác sở hữu.
6. Viết ma trận kiểm chứng riêng cho chuột, bàn phím, tay cầm và các tình huống mất focus.

## 1. Phạm vi và mô hình cần giữ trong đầu

Bài thuộc chương **Input và camera**, module Unreal Engine với Blueprint và C++. Sản phẩm là quầy bảo tàng ảo có mô hình để xoay và bảng đọc nhãn. Dùng Blueprint và UMG, không thêm plugin UI khác.

**Mốc thiết kế:** UE 5.6, Windows, một local player, Standalone. API mode được đối chiếu tài liệu Epic 5.5; kiểm tra node/pin của engine thực tế khi dựng.

**Bằng chứng:** asset và Blueprint là recipe, chưa được tạo/compile hoặc chạy trong Unreal ở đây. Mọi oracle là kỳ vọng; không có log thiết bị, số đo latency hay kết luận packaged đạt.

Không xây pause World, CommonUI, splitscreen, multiplayer hoặc con trỏ ảo. Tay cầm chỉ khảo sát navigation UI và một trục gameplay.

| Câu hỏi | Nguồn trả lời trong fixture |
| --- | --- |
| Ứng dụng đang ở route nào? | Enum trên Controller |
| UI hay game có cơ hội xử lý? | Input mode |
| Control nào nhận phím? | Focus của local user |
| Chuột trúng đâu, có capture/lock không? | Cây UI và viewport |
| Callback tới rồi có được sửa dữ liệu không? | Guard nghiệp vụ |

Model không có inertia/physics. “Ngừng xoay” chỉ nghĩa router ngừng tích phân góc, không nghĩa simulation toàn World đã pause.

## 2. Hợp đồng của các cơ chế input

### 2.1. Input mode và quyền nghiệp vụ

- **Game Only:** tuyến gameplay khi khám phá quầy.
- **UI Only:** menu đọc nhãn nhận tương tác UI.
- **Game And UI:** UI xét trước; input chưa được xử lý có thể tới Controller.

Lựa chọn cuối không bảo đảm mỗi phím được gửi đầy đủ tới hai nơi, cũng không tự khóa side effect. [Game And UI — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Blueprint/UWidgetBlueprintLibrary/SetInputMode_GameAndUIEx?application_version=5.5)

Epic lưu ý bound Input Events trong Widget không được gọi theo tuyến ấy ở UI Only. Lối thoát của fixture dùng event cây UMG có focus, không chỉ action binding trong Controller/Widget input component. [UI Only — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Blueprint/UWidgetBlueprintLibrary/SetInputMode_UIOnlyEx?application_version=5.5)

### 2.2. Focus theo người dùng

Focus có thể nằm trên Button con, không phải root. Fixture gọi Set User Focus trên Button với đúng owning Controller; đọc lại bằng Has User Focus hoặc Has User Focused Descendants. Đó là API UWidget, khác node Event Reply trùng tên gần giống. Cursor/hover không thay phép đọc này. [UWidget — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Components/UWidget?application_version=5.5)

### 2.3. Chuột và mapping

Visibility quyết định có vẽ cursor; capture liên quan đường nhận chuột; lock giới hạn con trỏ. Focus quyết định đích nhận phím. Ghi riêng cấu hình viewport thay vì đổi hàng loạt settings để chữa Button không focus. [Input Settings — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/input-settings-in-the-unreal-engine-project-settings?application_version=5.6)

Action diễn tả ý định/kiểu giá trị; Mapping Context ghép thiết bị với action theo local player. Fixture giữ một context trong ba route để cô lập routing; sản phẩm đổi context vẫn phải thiết kế focus và Back. [Enhanced Input — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6)

## 3. Sản phẩm mẫu: quầy thông tin GalleryFocusLab

### 3.1. Cảnh và thao tác

Một mô hình gốm ảo đặt trên bệ. Camera đứng yên; A/D hoặc trục trái tay cầm xoay mô hình. E ghi một lượt quan sát gameplay.

- Tab mở bảng **Modal**, dùng UI Only.
- O mở bảng **Overlay**, dùng Game And UI.
- Cả hai bảng hiển thị cùng các nút: Ghi nhãn, Chuyển sang Modal, Chuyển sang Overlay, Đóng.
- Escape hoặc nút Back đã quy định của tay cầm đóng bảng qua UMG.
- Trong cả hai loại bảng, nghiệp vụ gameplay đều bị khóa. Overlay được dùng để cho thấy routing hỗn hợp không đồng nghĩa cho phép xoay mô hình.
- Đóng bảng trở về Exploring, không reset các bộ đếm đã nhận.

“Ghi nhãn” chỉ tăng số nội bộ của bài, không cấp phần thưởng, không lưu file và không gọi dịch vụ bên ngoài.

### 3.2. Các trạng thái

Tạo enum `E_GalleryFocusRoute`:

| Giá trị | Ý nghĩa | Input mode mong muốn | Con trỏ |
| --- | --- | --- | --- |
| Boot | Chưa hoàn tất setup | Chưa nhận lệnh fixture | Không lấy làm kết quả |
| Exploring | Gameplay của quầy đang được phép | Game Only | Ẩn |
| Overlay | Bảng mở, ưu tiên UI | Game And UI | Hiện |
| Modal | Bảng đọc riêng | UI Only | Hiện |
| Ended | Controller đã kết thúc | Không còn quyền điều phối | Không tự phục hồi |

`bTransitioning` là guard tái nhập, không là trạng thái menu thứ tư. `bReady` cho biết fixture đã qua setup; nó không là phép đo focus.

### 3.3. Bộ đếm và identity

Controller giữ:

- `GameMarks`: số lần ý định gameplay được nhận.
- `UiMarks`: số lần Button Ghi nhãn của bảng hiện hành được nhận.
- `SheetSerial`: số tăng mỗi lần tạo một bảng mới; đổi Overlay ↔ Modal không tạo serial mới.
- `OpenCount`, `CloseCount`: số lần commit mở và đóng thành công.
- `RouteRequests`: số yêu cầu hợp lệ về mặt lời gọi đã đi vào router, chỉ để chẩn đoán.
- `YawDegrees`: góc của mô hình, miền −90 đến +90.
- `TurnSample`: trục mới nhất được phép dùng, miền −1 đến +1.
- `ActiveSheet`: reference đúng instance đang thuộc quầy.

Một bảng cũ không được sửa `UiMarks` của lần mở sau. Router kiểm tra **cả instance và serial**, không chỉ so loại Widget.

### 3.4. Bất biến

1. Có nhiều nhất một bảng thuộc router trong viewport.
2. Exploring không có `ActiveSheet`; Overlay/Modal phải có bảng đúng owner và serial.
3. Mọi action gameplay phải qua `CanUseGameplay`.
4. Khi rời Exploring, `TurnSample` được zero chủ động, không đợi Completed/Canceled.
5. Đổi input mode không reset `GameMarks`, `UiMarks` hoặc `YawDegrees`.
6. Widget không tự gọi Set Input Mode; chỉ Controller có quyền ấy.
7. Widget muốn đóng hoặc đổi chế độ phải xuất trình `Self` và serial.
8. Ended từ chối mọi yêu cầu mới và không gọi setter mode để tranh quyền với World kế tiếp.
9. Ngoài ca chủ động làm hỏng cấu hình, không có hệ UI thứ hai sửa mode/focus.
10. Không cướp focus bằng Tick.

### 3.5. Bảng chuyển được nhận

| Trạng thái hiện tại | Yêu cầu | Kết quả |
| --- | --- | --- |
| Exploring | Open Modal hoặc Open Overlay | Tạo đúng một bảng rồi áp route |
| Exploring | Close | False, không tăng CloseCount |
| Overlay | Set Modal từ bảng hiện hành | Cùng instance/serial, đổi route |
| Modal | Set Overlay từ bảng hiện hành | Cùng instance/serial, đổi route |
| Overlay/Modal | Set chính route hiện tại | True nhưng không tăng OpenCount |
| Overlay/Modal | Close từ bảng hiện hành | Gỡ bảng, trở về Exploring |
| Bất kỳ | Yêu cầu từ bảng cũ/sai owner | False, không đổi route |
| Ended | Mọi yêu cầu | False, không setter |

### 3.6. Luồng yêu cầu và quyền commit

Sơ đồ mô tả router đã qua setup. Việc gửi setter không phải ACK của focus/capture; các nhánh UI vẫn cần probe và ca thiết bị riêng. Nhánh recovery là phát hiện bảng bị gỡ, không được đếm như Close đã xác thực.

```mermaid
flowchart TD
    A["Yêu cầu tới router"] --> B{"CanOperate và không transition"}
    B -->|Không| C["Từ chối không commit"]
    B -->|Có| D{"Mở mới hay yêu cầu từ bảng"}
    D -->|Mở| E{"Exploring và target UI hợp lệ"}
    E -->|Không| C
    E -->|Có| F["Thu quyền xoay rồi tạo bảng đúng owner"]
    F --> G{"Init và viewport và focus target đạt"}
    G -->|Không| H["Dọn candidate và giữ Exploring"]
    G -->|Có| I["Commit route và gửi mode cursor focus"]
    I --> J["Tăng Open và hẹn probe chỉ đọc"]
    D -->|Từ bảng| K{"Instance serial owner và session khớp"}
    K -->|Không| C
    K -->|Có| L{"Mark đổi route hay Close"}
    L -->|Mark| M["Tăng UiMarks không tăng GameMarks"]
    L -->|Đổi route| N["Giữ instance và serial rồi áp route"]
    L -->|Close| O["Vô hiệu và gỡ đúng bảng rồi về Exploring"]
    J --> P["Snapshot và chứng cứ theo từng cổng"]
    M --> P
    N --> P
    O --> P
    C --> P
    H --> P
    P -.->|Tick thấy bảng active mất viewport| Q["Recovery riêng không tăng Close"]
    Q --> P
```

Cổng gameplay của mục 6.3 nằm ngoài đường Mark của bảng: kể cả action tới Controller trong Overlay, nó không được tăng GameMarks. Sau EndPlay, CanOperate sai nên các tuyến trên hết quyền; không dùng sơ đồ này để hứa router xử lý mọi UI khác trong project.

### 3.7. Đầu ra bàn giao và nhánh từ chối của ca mẫu

Sản phẩm đầu-cuối gồm các asset ở mục 4.1, ba Blueprint cảnh ở mục 5, Controller và Widget với graph mục 6–12, map đã lưu và hồ sơ B0–B10. Baseline nhận E, mở Modal, ghi UI, đổi Overlay, thử E, ghi UI, trở lại Modal, Back rồi E và một lượt Overlay/Đóng. Đầu ra B10 cần đối chiếu là Game=2, UI=2, Open=2, Close=2, Serial=2, Exploring và không bảng. Yaw không có một số cố định nếu chưa cấp sample cùng thời lượng; dùng ca số học riêng ở mục 13.3. Đây là bộ recipe và oracle cần dựng, không phải asset đã compile hoặc log engine đã thu.

Sáu lựa chọn có đánh đổi được liệt kê ở mục 14.1; ba ranh giới đặc biệt quan trọng khi bàn giao là: giữ một context để cô lập routing nhưng vẫn phải guard gameplay; giữ cùng bảng khi đổi route để không xóa dữ liệu nhưng vẫn cấp serial mới khi tạo bảng mới; đặt focus ban đầu tại Mark để có điểm bắt đầu nhưng không tranh lại focus mỗi Tick. Không dùng một lựa chọn thay cho hai lựa chọn còn lại. Muốn popup nhiều tầng, neutral-to-resume hoặc nhiều local player cần hợp đồng mới cùng ca riêng.

**Ngoại lệ trước và sau side effect:** RequestOpen có thể tăng RouteRequests rồi Create thất bại; InitializeSheet thất bại còn có thể đã cấp SheetSerial. Các nhánh đó chưa tăng OpenCount và chưa gửi mode UI, nhưng không được báo mọi counter bất biến hoặc quay serial lùi. Sau khi gửi setter, true chỉ xác nhận router đã đi hết recipe, không xác nhận bàn phím thực đang ở Button. Với yêu cầu cùng route, true/ALREADY_IN_ROUTE lại là no-op: không tạo bảng, không flush lại và không tăng OpenCount.

**Ngoại lệ khi bỏ quyền:** Close từ bảng đúng tăng CloseCount; bảng bị gỡ ngoài router đi qua RecoveryCount; EndPlay đóng quyền của fixture mà không áp lại mode. Ba đường đều có thể kết thúc việc dùng bảng nhưng không hoán đổi oracle. Trường hợp Exhibit biến mất vẫn phải cho bảng hiện hành đóng được, còn input gameplay sau đó bị guard; không tự spawn một Exhibit để che lỗi cấu hình. Những nhánh này mới là thiết kế của recipe, chưa có bằng chứng đã được kích hoạt trong Unreal.

## 4. Asset, lớp và cấu hình đầu vào

### 4.1. Danh mục cần dựng

Tạo một thư mục thử nghiệm riêng trong Content, ví dụ `/Game/GalleryFocusLab`:

| Asset | Kiểu | Trách nhiệm |
| --- | --- | --- |
| `E_GalleryFocusRoute` | Blueprint Enumeration | Trạng thái route |
| `IA_FocusTurn` | Input Action, Axis1D | Tốc độ xoay theo A/D hoặc stick |
| `IA_FocusGameMark` | Input Action, Digital | Ý định ghi gameplay |
| `IA_FocusOpenModal` | Input Action, Digital | Yêu cầu mở Modal |
| `IA_FocusOpenOverlay` | Input Action, Digital | Yêu cầu mở Overlay |
| `IMC_GalleryFocus` | Input Mapping Context | Chỉ mapping của fixture |
| `BP_FocusExhibit` | Actor | Hiển thị góc xoay |
| `BP_FocusCameraPawn` | Pawn | Camera đứng yên |
| `BP_GalleryFocusController` | PlayerController | Router, counters, action handlers |
| `WBP_GalleryFocusSheet` | UserWidget | Nút, focus, đường thoát UMG |
| `BP_GalleryFocusMode` | GameModeBase | Chọn lớp Controller/Pawn |
| `L_GalleryFocus` | Level | Bệ, model, camera và đường thử |

Không đặt input event lên Exhibit hoặc Level Blueprint. Chỉ Controller nhận các action gameplay; Widget nhận sự kiện UMG của control thuộc nó.

### 4.2. Bốn Input Action

Cấu hình trigger ngay ở **action**, không thêm trigger trùng ở mapping:

| Action | Value Type | Trigger |
| --- | --- | --- |
| IA_FocusTurn | Axis1D | Không thêm trigger tùy biến |
| IA_FocusGameMark | Digital | Pressed, ngưỡng 0,5 |
| IA_FocusOpenModal | Digital | Pressed, ngưỡng 0,5 |
| IA_FocusOpenOverlay | Digital | Pressed, ngưỡng 0,5 |

Dùng chân **Triggered** cho ba action Pressed; không nối đồng thời Started và Triggered vào cùng lệnh. Với trục, Triggered cung cấp sample; Completed và Canceled cùng gọi hàm zero sample.

Pressed của E là ý định gameplay, không phải phím xác nhận UMG. Bấm Enter trên Button không đi vòng qua IA_FocusGameMark để tăng UiMarks.

### 4.3. Mapping Context

| Action | Mapping | Modifier trên mapping |
| --- | --- | --- |
| Turn | A | Negate trục X |
| Turn | D | Không |
| Turn | Gamepad Left X | Dead Zone cho trục, lower 0,2; upper 1 |
| GameMark | E | Không |
| GameMark | Gamepad Face Button Bottom | Không |
| OpenModal | Tab | Không |
| OpenModal | Gamepad Special Right | Không |
| OpenOverlay | O | Không |
| OpenOverlay | Gamepad Special Left | Không |

Cài context với priority 0 trong một project không có context cạnh tranh. Nếu template đã cài context khác, dùng project sạch hoặc vô hiệu đường cài **của template** có chủ đích; không gọi Clear All Mappings trong router này.

### 4.4. Các lựa chọn Project Settings cần ghi

Bật Enhanced Input; Default Player Input Class và Default Input Component Class dùng các lớp Enhanced Input tương ứng của project.

Trong Viewport Properties:

- Default Viewport Mouse Capture Mode: **Capture During Mouse Down**.
- Default Viewport Mouse Lock Mode: **Do Not Lock**.
- Capture Mouse on Launch: tắt trong ca dùng cửa sổ thử này.
- Không có software cursor hoặc plugin đổi capture tự động.

Khi áp Game And UI, đặt `Mouse Lock Mode=Do Not Lock`, `Hide Cursor During Capture=false`, `Flush Input=true`. Khi áp UI Only, dùng `Do Not Lock`, `Flush Input=true`. Khi về Game Only cũng dùng `Flush Input=true`.

`Flush Input` được dùng như lựa chọn của API, không như lời hứa “mọi phím vật lý đang giữ sẽ bị bỏ cho đến khi nhả”. Chính sách held-input được ghi riêng ở mục 12.

## 5. Dựng cảnh có một nơi ghi transform

### 5.1. BP_FocusExhibit

Components:

```text
DefaultSceneRoot
└── StaticMesh: DisplayMesh
```

Dùng mesh cube hoặc một asset có sẵn, đặt scale cho dễ quan sát. Physics tắt; Mobility của mesh là Movable. Không thêm Timeline hoặc Tick xoay riêng.

Thêm biến `AppliedYaw`, Float, mặc định 0, chỉ đọc bằng getter của bài.

Hàm `ApplyDisplayYaw(NewYaw: Float)`:

1. Clamp NewYaw trong −90 đến +90.
2. Gán AppliedYaw bằng kết quả.
3. `Set Actor Rotation`: Pitch 0, Yaw AppliedYaw, Roll 0, Teleport không cần cho Actor không physics.
4. Không phát event input, không tự tìm Controller, không thay input mode.

Hàm không giả lập inertia. Trong phạm vi fixture, chỉ Controller gọi nó trên game thread.

### 5.2. BP_FocusCameraPawn

Components:

```text
DefaultSceneRoot
└── Camera
```

Pawn không có movement component, không có input event và không Tick. Đặt camera bằng transform của Pawn tại PlayerStart để nhìn bệ. Không dùng Auto Possess đặt trên instance khác.

Đây chỉ là chỗ đặt góc nhìn. Mô hình xoay không được possess; đổi mode UI cũng không thay Pawn hay view target.

### 5.3. BP_GalleryFocusMode và map

Trong BP_GalleryFocusMode:

- Player Controller Class = BP_GalleryFocusController.
- Default Pawn Class = BP_FocusCameraPawn.
- Không thêm logic mở UI trong GameMode.

Trong L_GalleryFocus:

1. Một PlayerStart ở vị trí nhìn được bệ.
2. Một BP_FocusExhibit, không có instance thứ hai.
3. Đèn và sàn tùy ý phục vụ nhìn rõ, không có Actor khác nhận input.
4. World Settings chọn BP_GalleryFocusMode.
5. Lưu map, compile Blueprint trước khi thử.

Controller sẽ kiểm đếm Exhibit một lần lúc setup. Nếu có 0 hoặc 2, nó từ chối nhận gameplay thay vì chọn phần tử đầu một cách ngầm định.

## 6. Controller: dữ liệu và các hàm guard

### 6.1. Biến cần tạo

Tạo các biến trên BP_GalleryFocusController:

| Tên | Kiểu | Mặc định |
| --- | --- | --- |
| Route | E_GalleryFocusRoute | Boot |
| bReady | Boolean | false |
| bTransitioning | Boolean | false |
| bEnded | Boolean | false |
| bOwnContext | Boolean | false |
| ContextSubsystem | Enhanced Input Local Player Subsystem reference | None |
| Exhibit | BP_FocusExhibit reference | None |
| ActiveSheet | WBP_GalleryFocusSheet reference | None |
| SheetClass | WBP_GalleryFocusSheet Class Reference | WBP đã tạo |
| SheetSerial | Integer | 0 |
| OpenCount, CloseCount | Integer | 0 |
| RecoveryCount | Integer | 0 |
| GameMarks, UiMarks | Integer | 0 |
| RouteRequests | Integer | 0 |
| YawDegrees, TurnSample | Float | 0 |
| TurnSpeed | Float | 45 |
| LastResult | String | BOOT |
| bFocusProbePending | Boolean | false |
| FocusProbeSerial | Integer | 0 |

TurnSpeed dùng đơn vị độ/giây khi sample=1. Không nhân tốc độ với dt ở cả action handler lẫn Tick.

Các counter là số nguyên có miền hữu hạn. Với bài thử ngắn không cần chạy tới tràn; guard các thao tác tăng: nếu counter tương ứng đã bằng giá trị Integer tối đa thì trả lỗi `COUNTER_LIMIT`, không wrap. 

### 6.2. CanOperate

Hàm pure `CanOperate() -> Bool` trả true khi:

```text
bReady
AND NOT bEnded
AND Is Local Controller
AND Is Standalone (World Context = Self)
AND NOT Is Split Screen (World Context = Self)
```

Dùng hai node pure `Is Standalone` và `Is Split Screen` với ngữ cảnh Self, không thay bằng Is Server. Epic công bố chúng trong [UKismetSystemLibrary — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary?application_version=5.5).

Guard này không yêu cầu Exhibit còn sống: bảng vẫn cần đóng được nếu mô hình bị gỡ trong lúc thử. Chỉ đường gameplay mới yêu cầu Exhibit hợp lệ.

### 6.3. CanUseGameplay

```text
CanOperate
AND NOT bTransitioning
AND Route == Exploring
AND NOT IsValid(ActiveSheet)
AND IsValid(Exhibit)
```

Mọi đường tăng GameMarks hoặc ghi TurnSample đều qua hàm này. Tick cũng dùng nó, nên cache cũ không có quyền điều khiển khi UI đang mở.

Nếu Exhibit mất, gameplay bị từ chối nhưng router không tự spawn model thay thế. Giữ lỗi và sửa setup ở phiên thử mới.

### 6.4. ValidateSheetSender

Hàm nhận `Sender: WBP_GalleryFocusSheet`, `SenderSerial: Integer`, trả Bool.

True khi:

- CanOperate và không bTransitioning.
- Route đang Overlay hoặc Modal.
- ActiveSheet và Sender đều hợp lệ, **cùng instance**.
- SenderSerial > 0 và bằng SheetSerial.
- Sender đang `Is In Viewport`.
- `Sender.Get Owning Player == Self`.
- Sender cho biết `bSessionActive=true`.

Đừng chỉ cast Sender đúng lớp rồi chấp nhận. Hai instance cùng lớp có thể thuộc hai lần mở khác nhau.

Tất cả hàm Request từ Widget kiểm tra guard này trước khi tác động. Nếu false, trả `STALE_OR_FOREIGN_SHEET`, không tìm một bảng khác để thay thế sender.

### 6.5. Snapshot chẩn đoán

Tạo hàm `BuildRouterSnapshot() -> String`, chỉ đọc:

```text
Route=<enum>
Ready=<0/1> Transition=<0/1> Ended=<0/1>
Serial=<n> SheetValid=<0/1> SheetInViewport=<0/1>
Open=<n> Close=<n> Recovery=<n>
GameMarks=<n> UiMarks=<n> Yaw=<float> Turn=<float>
Result=<LastResult>
```

Nếu có ActiveSheet hợp lệ, thêm:

```text
RootOrChildFocusedForOwner=<0/1>
OwnerMatches=<0/1>
```

Gọi hàm kiểm tra focus của Widget, không dereference reference không hợp lệ. Snapshot không tăng bộ đếm và không áp focus, vì việc đo không được làm thay đổi đối tượng đang đo.



## 7. Khởi tạo router và đăng ký context

### 7.1. Event BeginPlay

Nối thứ tự sau trong Controller:

1. Gọi Parent BeginPlay.
2. bEnded=false, bReady=false, bTransitioning=true, Route=Boot, TurnSample=0.
3. Kiểm tra local, Is Standalone=true và Is Split Screen=false. Không đạt: LastResult=`UNSUPPORTED_SCOPE`, bTransitioning=false, trả về, không cài context/mode.
4. Kiểm tra SheetClass hợp lệ. Không đạt: `MISSING_SHEET_CLASS`, bỏ transition, trả về.
5. Get All Actors Of Class BP_FocusExhibit; yêu cầu Length đúng 1. Không đạt: `EXHIBIT_COUNT`, bỏ transition, trả về.
6. Gán Exhibit; dùng ApplyDisplayYaw(0); YawDegrees=0.
7. Lấy Enhanced Input Local Player Subsystem từ chính Controller/local player này. Thiếu: `NO_LOCAL_INPUT_SUBSYSTEM`, bỏ transition, trả về.
8. Kiểm tra IMC_GalleryFocus chưa được cài theo API Has Mapping Context của subsystem. Đã có: `CONTEXT_ALREADY_APPLIED`, bỏ transition, trả về; không nhận ownership của context do caller khác thêm.
9. Gán ContextSubsystem. Gọi Add Mapping Context(IMC, priority 0). Gán bOwnContext=true.
10. Route=Exploring; áp Game Only theo mục 8.1.
11. bReady=true, bTransitioning=false; LastResult=`READY`.
12. Print snapshot một lần.

Việc đã gửi Add Mapping Context không chứng minh thiết bị đang có focus hoặc mapping đã được quan sát. Baseline đầu vào chỉ được nhận khi runtime debug và ca A0 xác nhận đủ điều kiện.

### 7.2. Giới hạn retry và ownership

Sau bước 9, nhánh lỗi mới phải gỡ đúng context nếu fixture đã nhận ownership. Tick không Add lại; setup thất bại giữ Boot và không nhận gameplay. Sửa defaults rồi mở phiên mới, không hot-rebind hoặc Clear All Input. Các setter routing không trả ACK, nên xác nhận hành vi ở cổng runtime thay vì bịa một bool thành công.

## 8. Áp route: một nơi thay mode, cursor và focus

### 8.1. ApplyRequestedRoute — hàm nội bộ

Tạo hàm `ApplyRequestedRoute()`, chỉ router gọi khi đang transition hoặc trong setup. Hàm không thay Route và không tăng counter.

Nhánh Exploring:

```text
Set Input Mode Game Only
  Player Controller = Self
  Flush Input = true
Set Show Mouse Cursor(false)
Set Focus to Game Viewport
bFocusProbePending = false
```

Set Focus to Game Viewport là helper ở mức viewport, không nhận sender Widget. Bài chỉ có một local player và một router; không mang nguyên recipe này sang nhiều user mà chưa thiết kế scope focus riêng.

Nhánh Overlay:

```text
Target = ActiveSheet.GetPrimaryFocusTarget()
Set Show Mouse Cursor(true)
Set Input Mode Game And UI
  Player Controller = Self
  In Widget to Focus = Target
  Mouse Lock Mode = Do Not Lock
  Hide Cursor During Capture = false
  Flush Input = true
ActiveSheet.FocusPrimaryForOwner()
FocusProbeSerial = SheetSerial
bFocusProbePending = true
```

Nhánh Modal:

```text
Target = ActiveSheet.GetPrimaryFocusTarget()
Set Show Mouse Cursor(true)
Set Input Mode UI Only
  Player Controller = Self
  In Widget to Focus = Target
  Mouse Lock Mode = Do Not Lock
  Flush Input = true
ActiveSheet.FocusPrimaryForOwner()
FocusProbeSerial = SheetSerial
bFocusProbePending = true
```

Boot/Ended không áp mode trong helper. Với hai nhánh UI, caller phải xác nhận bảng, nút focus và owner hợp lệ trước khi gọi; lỗi cấu hình không được xử lý bằng truyền None rồi báo đã focus.

Set Input Mode Game Only có tham số Controller và lựa chọn flush trong API 5.5. Fixture dùng node Blueprint cùng hợp đồng ấy; không có giá trị return để xem như ACK của hệ điều hành. [Set Input Mode Game Only — API Epic 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Blueprint/UWidgetBlueprintLibrary/SetInputMode_GameOnly?application_version=5.5)

### 8.2. Một probe, không phải một vòng cướp focus

Trong Event Tick, trước phần tích phân góc:

- Nếu bFocusProbePending=false, bỏ qua phần này.
- Nếu true, gán false ngay.
- Nếu Route còn Overlay/Modal, ActiveSheet hợp lệ và FocusProbeSerial còn bằng SheetSerial, Print snapshot có focus.
- Không gọi Set User Focus, không Delay rồi retry và không reset Route vì một phép đọc focus false.

Probe ở Tick là một **mốc quan sát sau yêu cầu**, không là bằng chứng “đợi một frame luôn đủ cho mọi Widget”. Nếu focus chưa đúng, giữ kết quả thực và dùng ca F01/F02 để tìm cause. Router không giành lại focus từ Button khác mỗi frame.

## 9. Mở, đổi và đóng bảng theo cùng một router

### 9.1. RequestOpen(TargetRoute) -> Bool

Hàm public nhận TargetRoute, chỉ chấp nhận Overlay hoặc Modal.

Thực hiện theo thứ tự:

1. CanOperate, không transition, Route=Exploring và không ActiveSheet hợp lệ. Sai thì LastResult=`OPEN_NOT_ALLOWED`, trả false.
2. TargetRoute phải là hai giá trị UI. Sai: `INVALID_ROUTE`, false.
3. Kiểm tra khả năng tăng RouteRequests, SheetSerial và OpenCount. Chạm trần: `COUNTER_LIMIT`, false.
4. RouteRequests++; bTransitioning=true; TurnSample=0.
5. `Create Widget`: Class=SheetClass, Owning Player=Self. Return Value không hợp lệ: bTransitioning=false, LastResult=`CREATE_SHEET_FAILED`, false. Route vẫn Exploring.
6. Tăng SheetSerial, lưu Candidate vào ActiveSheet.
7. Candidate gọi `InitializeSheet(Self, SheetSerial)` theo mục 10. Hàm trả false thì xóa ActiveSheet, bỏ transition và trả `SHEET_INIT_REJECTED`. Serial đã cấp không quay lùi.
8. `Add To Viewport` với Target=Candidate, ZOrder=100.
9. Kiểm tra Candidate còn hợp lệ và Is In Viewport. Sai: disable requests của Candidate nếu còn, Remove from Parent, ActiveSheet=None, bỏ transition, báo `SHEET_NOT_IN_VIEWPORT`. Chưa thay input mode.
10. Kiểm tra `GetPrimaryFocusTarget` hợp lệ/enabled. Sai: dọn Candidate như bước 9, trả `INVALID_FOCUS_TARGET`.
11. Gán Route=TargetRoute; ApplyRequestedRoute.
12. OpenCount++; LastResult=`OPENED`; bTransitioning=false.
13. Candidate.RefreshDisplay; Print snapshot; trả true.

Các bước Create Widget, Add to Viewport và Remove from Parent là cách tạo/hiển thị/gỡ Widget trong hướng dẫn Epic. Mẫu giữ reference để quản lý đúng instance, không tạo lại từ class mỗi khi cần đóng. [Creating Widgets — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-widgets-in-unreal-engine?application_version=5.6)

Không ghi một hàm rollback giả cho các setter input mode. Những nhánh trả sớm trước bước 11 chưa đụng mode; sau bước đó ta chỉ có yêu cầu đã gửi và chứng cứ cần thu.

### 9.2. RequestSheetRoute(Sender, SenderSerial, TargetRoute) -> Bool

1. ValidateSheetSender. Không đạt: LastResult=`STALE_OR_FOREIGN_SHEET`, false.
2. TargetRoute chỉ được Overlay/Modal. Sai: `INVALID_ROUTE`, false.
3. Cùng Route hiện tại: `ALREADY_IN_ROUTE`, true. Không reset focus, không tăng serial/open, không flush thêm.
4. Kiểm tra RouteRequests chưa chạm trần; tăng.
5. bTransitioning=true; TurnSample=0.
6. Gán Route=TargetRoute; ApplyRequestedRoute.
7. LastResult=`ROUTE_CHANGED`; bTransitioning=false.
8. ActiveSheet.RefreshDisplay; Print snapshot; true.

Một lần nhấn “Chuyển sang Modal” không được Remove rồi Create bảng khác. Giữ cùng instance làm rõ rằng input routing thay đổi, không phải dữ liệu UI vừa được khởi tạo lại.

### 9.3. RequestSheetMark(Sender, SenderSerial) -> Bool

- ValidateSheetSender; kiểm tra UiMarks chưa chạm trần.
- Tăng UiMarks đúng 1.
- LastResult=`UI_MARK_ACCEPTED`.
- RefreshDisplay của bảng hiện hành; Print snapshot; true.
- Không tăng GameMarks, không điều khiển Exhibit.

Không cho Button tự tăng biến UiMarks rồi báo lại Controller. Controller là nguồn sự thật để một callback sai instance bị chặn trước commit.

### 9.4. RequestSheetClose(Sender, SenderSerial) -> Bool

1. ValidateSheetSender; kiểm tra CloseCount/RouteRequests chưa chạm trần.
2. Tăng RouteRequests; bTransitioning=true; TurnSample=0.
3. Lưu OldSheet=ActiveSheet trong biến local của hàm.
4. OldSheet.DisableRequests; ActiveSheet=None; bFocusProbePending=false.
5. Remove from Parent đúng OldSheet.
6. Route=Exploring; ApplyRequestedRoute.
7. CloseCount++; LastResult=`CLOSED`; bTransitioning=false.
8. Print snapshot; true.

Nếu xử lý phím Escape đã gọi Close, event UMG vẫn trả Handled. Đừng trả Unhandled sau khi đã đổi route: cùng một thao tác không cần tiếp tục được hiểu như lệnh khác.

### 9.5. Khi bảng bị gỡ ngoài dự kiến

Trong Tick, nếu CanOperate, không transition, Route đang UI nhưng ActiveSheet không hợp lệ hoặc không còn Is In Viewport, gọi hàm nội bộ `RecoverMissingSheet`:

- bTransitioning=true, TurnSample=0.
- DisableRequests bảng còn hợp lệ, ActiveSheet=None, tắt probe.
- Route=Exploring; ApplyRequestedRoute.
- RecoveryCount++ có guard; LastResult=`RECOVERED_MISSING_SHEET`; bỏ transition.
- Ghi snapshot. Không tăng CloseCount vì đây không phải close được xác thực từ bảng.

Hàm không tự gọi AddToViewport để hồi sinh bảng vừa bị xóa. Ca này dành cho chẩn đoán một side effect ngoài hợp đồng, không là cách hỗ trợ nhiều hệ UI cùng điều khiển.

Nếu RecoveryCount đã ở trần, vẫn ưu tiên dọn quyền của bảng và áp route phục hồi một lần, ghi `RECOVERY_COUNTER_LIMIT`; giữ counter tại trần. Không để giới hạn thống kê ngăn thao tác thoát UI. Phiên bị giới hạn ấy phải dừng nghiệm thu và mở fixture mới.

## 10. Widget: cấu trúc, focus và lối thoát UMG

### 10.1. Cây Widget

Tạo WBP_GalleryFocusSheet, **Is Focusable=true**:

```text
CanvasPanel RootCanvas
└── Border FullScreenHitSurface        [Visible, phủ toàn màn]
    └── Overlay Layout
        ├── Border CardBackground
        │   └── VerticalBox ContentColumn
        │       ├── TextBlock TitleText
        │       ├── TextBlock StatusText
        │       ├── Button BtnMark        "Ghi nhãn"
        │       ├── Button BtnModal       "Chuyển sang Modal"
        │       ├── Button BtnOverlay     "Chuyển sang Overlay"
        │       └── Button BtnClose       "Đóng"
        └── TextBlock HelpText
```

Các Button được đánh dấu Is Variable, Is Focusable=true, enabled. TextBlock không nhận hit test nếu bản engine dùng lựa chọn visibility “không hit-test cho Self”; không đặt toàn bộ root vào trạng thái bỏ qua hit test của cả children.

HelpText:

```text
Chuột: bấm nút.
Bàn phím: Tab/Shift+Tab hoặc hướng điều hướng; Enter/Space theo cấu hình.
Tay cầm: điều hướng UI và nút xác nhận theo cấu hình nền tảng.
Escape / Gamepad Face Button Right: đóng.
```

### 10.2. Dữ liệu và InitializeSheet

Biến trên Widget:

| Biến | Kiểu | Mặc định |
| --- | --- | --- |
| Router | BP_GalleryFocusController reference | None |
| LocalSerial | Integer | 0 |
| bSessionActive | Boolean | false |

`InitializeSheet(InRouter, InSerial) -> Bool`:

- Chỉ nhận khi bSessionActive=false và Router chưa được gán.
- InRouter hợp lệ, InSerial>0.
- Get Owning Player của Widget bằng InRouter.
- Bốn Button và hai TextBlock cần dùng đều hợp lệ.
- Gán Router, LocalSerial, bSessionActive=true; true.

Construct/OnInitialized không tự mở UI, không gọi router và không tăng counter. Khi recipe cần khởi tạo, Controller gọi hàm trên đúng một lần.

`DisableRequests` chỉ đặt bSessionActive=false, không tự gọi router close. Có thể đặt Is Enabled=false cho root để mọi nút ngừng tương tác trước khi gỡ. Destruct cũng đặt false, không set input mode; như vậy callback teardown không tranh quyền với Controller.

### 10.3. Focus target và quan sát

`GetPrimaryFocusTarget -> Widget reference`: trả BtnMark nếu enabled và hợp lệ; nếu không trả None. Không tự chọn ngẫu nhiên nút khác khi cấu hình bị hỏng.

`FocusPrimaryForOwner`:

1. Kiểm tra bSessionActive, Router hợp lệ, owner đúng, Is In Viewport.
2. GetPrimaryFocusTarget khác None.
3. Target gọi **Set User Focus**, Player Controller=Router.
4. Không đổi counters hoặc Route; không nói “focus guaranteed”.

`HasFocusInSheetForOwner -> Bool`:

```text
Router hợp lệ
AND (
  Self.HasUserFocus(Router)
  OR Self.HasUserFocusedDescendants(Router)
)
```

### 10.4. Navigation của bốn nút

Trong Designer, đặt rule Explicit theo thứ tự vòng:

| Button | Down / Next | Up / Previous |
| --- | --- | --- |
| BtnMark | BtnModal | BtnClose |
| BtnModal | BtnOverlay | BtnMark |
| BtnOverlay | BtnClose | BtnModal |
| BtnClose | BtnMark | BtnOverlay |

Left/Right đặt Stop trong fixture một cột. Nếu editor tách Next/Previous với Up/Down thì cấu hình cả hai cặp, không chỉ chọn Auto rồi gọi đó là recipe explicit.

Không vô hiệu BtnModal khi đang Modal hoặc BtnOverlay khi đang Overlay trong baseline. Lệnh cùng route là no-op có kết quả ALREADY_IN_ROUTE; giữ các nút enabled làm vòng navigation không thay theo trạng thái.

### 10.5. RefreshDisplay

Hàm chỉ đọc Router và đặt text:

```text
Title: Gallery Focus — <Route>
Status:
  Serial <n>
  Game <GameMarks> / UI <UiMarks>
  Yaw <YawDegrees>
  Last <LastResult>
```

Nếu Router không còn hợp lệ hoặc bSessionActive=false, hiển thị “Phiên bảng đã kết thúc”, không đọc sâu và không tự tạo Controller.

Không cần polling timer. Controller gọi RefreshDisplay sau các lệnh được nhận và route changes. Khi cần xem yaw sau đóng, đọc Print snapshot của Controller, không giữ Widget cũ ngoài viewport để làm HUD ngầm.

### 10.6. OnClicked của các nút

Mỗi event bắt đầu bằng kiểm tra bSessionActive và Router hợp lệ:

- BtnMark: Router.RequestSheetMark(Self, LocalSerial).
- BtnModal: Router.RequestSheetRoute(Self, LocalSerial, Modal).
- BtnOverlay: Router.RequestSheetRoute(Self, LocalSerial, Overlay).
- BtnClose: Router.RequestSheetClose(Self, LocalSerial).

Không nối OnPressed và OnClicked cùng lệnh. Không bind dispatcher lại trong Tick hoặc Construct nhiều lần. Với event OnClicked đã tạo trực tiếp trên Button trong Graph, không thêm Bind Event tới chính handler đó lần thứ hai.

Nút bấm là một tuyến UI; bàn phím kích hoạt Button đi vào cùng OnClicked. Vì vậy mỗi thao tác được Button kích thực sự chỉ tạo một request của recipe, không cần thêm action “UI Confirm” tăng UiMarks ở nơi khác.

## 11. Phím thoát, mouse reply và callback gameplay

### 11.1. OnPreviewKeyDown của Widget

Override **On Preview Key Down** trong WBP. Dùng InKeyEvent → Get Key, không tạo event keyboard E trên Controller để xử lý thay UMG.

Pseudograph:

```text
Key = InKeyEvent.GetKey()

Nếu Key là Escape hoặc Gamepad Face Button Right:
    Nếu InKeyEvent.IsRepeat:
        Return Handled
    Nếu bSessionActive và Router hợp lệ:
        Router.RequestSheetClose(Self, LocalSerial)
    Return Handled

Return Unhandled
```

Event này được gọi khi Widget hoặc con của nó có focus. Nếu parent xử lý preview thì OnKeyDown không được chuyển tiếp tới control đang focus theo tuyến ấy. Vì vậy recipe chỉ chặn hai phím Back, để Enter, Space và phím navigation cho Button xử lý. [OnPreviewKeyDown — API Epic 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Blueprint/UUserWidget/OnPreviewKeyDown?application_version=5.5)

Đây là lý do chọn preview trong ca nhỏ không có ô soạn thảo: cần cùng một lối Back dù focus ở Button nào. Nếu thêm EditableText, popup con hoặc hộp xác nhận, phải định nghĩa thứ tự Back mới; không sao chép nguyên parent handler để cướp Escape khỏi mọi thành phần.

Escape có thể là lệnh của editor khi thử PIE. Ca nền của bài dùng cửa sổ Standalone, không dùng việc editor dừng PIE làm bằng chứng Widget đã đóng đúng.

### 11.2. Click vào nền bảng

Override On Mouse Button Down ở UserWidget, trả Handled cho sự kiện tới được root của bảng đang active. Nền FullScreenHitSurface phải Visible và phủ vùng khảo sát.

Button con vẫn nhận OnClicked theo đường của control ấy. Handler nền không gọi Mark/Close và không tăng UiMarks. Click nền chỉ là tương tác UI không có nghiệp vụ.

Một hệ khác tự polling chuột ngoài đường reply có thể có chính sách riêng. Vì thế việc root trả Handled không thay guard gameplay của router. Trong fixture không có input consumer thứ hai hoặc world click handler.

Không bật Enable Click Events của PlayerController chỉ để chữa Button UMG. Actor click và Button trong cây UI là hai tuyến cần chẩn đoán riêng.

### 11.3. Action xoay mô hình

Trong Controller, thêm event của IA_FocusTurn.

Chân Triggered:

1. Nếu NOT CanUseGameplay: TurnSample=0, trả về.
2. Lấy giá trị Float đúng action Axis1D.
3. Clamp trong −1 đến +1, gán TurnSample.
4. Không gọi ApplyDisplayYaw ở đây.

Chân Completed và Canceled: TurnSample=0, không tăng counter.

Trong Tick, sau phần probe/recovery:

```text
Nếu CanUseGameplay:
    YawDegrees = Clamp(
        YawDegrees + TurnSample * TurnSpeed * DeltaSeconds,
        -90, +90
    )
    Exhibit.ApplyDisplayYaw(YawDegrees)
Ngược lại:
    TurnSample = 0
```

Không lấy Mouse X làm trục ở ca này, nên không có phép đổi giữa mouse delta với stick rate. Sau 0,5 giây với sample +1, tốc độ 45 độ/giây và góc đầu 0, oracle số học là +22,5 độ nếu chưa clamp. Đây là phép tính của model, không là log thời gian từ thiết bị.

### 11.4. Action ghi và mở bảng

IA_FocusGameMark → Triggered:

- CanUseGameplay false: LastResult=`GAMEPLAY_BLOCKED`; không tăng GameMarks.
- Nếu true và counter còn chỗ: GameMarks++; LastResult=`GAME_MARK_ACCEPTED`; Print snapshot.
- Không tạo Widget, không đổi focus.

IA_FocusOpenModal → Triggered: gọi RequestOpen(Modal).

IA_FocusOpenOverlay → Triggered: gọi RequestOpen(Overlay).

Không nối IA_Open vào thao tác đóng. Lối Back của UI thuộc cây UMG, tránh giả định Tab action của Controller vẫn chạy ở UI Only.

Trong Overlay, một action không được UI xử lý có thể đi tới Controller rồi bị CanUseGameplay từ chối. Khi báo cáo, viết “GameMarks không tăng theo hợp đồng” thay vì “engine không hề gửi callback”. Hai mệnh đề đó khác nhau.

## 12. Held input, mất focus và kết thúc vòng đời

### 12.1. Chính sách phím đang giữ

Fixture **không hứa phải nhả toàn bộ phím rồi gameplay mới nhận lại**. Nó zero TurnSample khi đổi route và dùng flush theo API. Sau khi trở lại Exploring, một sample Triggered mới của phím/stick còn đang giữ được phép cập nhật trục.

Đây là chính sách phù hợp một mô hình trưng bày không có thao tác nguy hiểm. Không dùng nó nguyên trạng cho lệnh có chi phí, xác nhận mua hoặc hành động không thể thu hồi.

Baseline yêu cầu thả trục và E trước khi đóng bảng. Ca held-input riêng ghi:

- Sample/counter trước mở.
- Sample trong UI.
- Cách đóng, phím nào vẫn được giữ.
- Callback và sample thực sau khi về gameplay.
- Mức hành vi đã quan sát trên đúng engine/thiết bị.

Nếu sản phẩm yêu cầu neutral-to-resume, cần thêm trạng thái chờ, cơ chế theo dõi đúng nguồn input và ca keyboard/gamepad riêng. Không dựa vào Is Input Key Down đã cache ở một tuyến vừa bị UI Only chặn để tự tuyên bố biết trạng thái vật lý toàn bộ thiết bị.

### 12.2. Mất focus của cửa sổ không phải Route change

Alt+Tab đổi cửa sổ active, không tự đổi Route. Fixture không polling rồi kéo focus về. Khi trở lại, ghi focus/capture trước khi thử; nếu phải click viewport, đó là bước khôi phục cửa sổ, không là Mark. Không suy từ một key-up chưa quan sát rằng toàn bộ state thiết bị đã được reset.

### 12.3. EndPlay

Controller Event EndPlay:

1. bEnded=true trước mọi cleanup; bReady=false; bTransitioning=true; Route=Ended.
2. TurnSample=0; bFocusProbePending=false.
3. Nếu ActiveSheet hợp lệ: DisableRequests, Remove from Parent.
4. ActiveSheet=None.
5. Nếu bOwnContext và ContextSubsystem còn hợp lệ: Remove Mapping Context đúng IMC_GalleryFocus.
6. bOwnContext=false; ContextSubsystem=None; Exhibit=None.
7. Gọi Parent EndPlay theo cấu trúc event của Blueprint.
8. Không ApplyRequestedRoute, không Set Focus to Game Viewport để giành quyền của World/menu kế tiếp.

Ended là kết thúc ownership của fixture. Nó không có nghĩa Widget UObject đã bị GC, nhưng các lời gọi của Widget cũ không còn qua guard.

Do không có timer hoặc dispatcher tự bind trong recipe, không cần Unbind All của một publisher dùng chung. Điều cần dọn là reference bảng, context do mình thêm và quyền nhận của router.

## 13. Đi hết baseline và đối chiếu từng cổng

### 13.1. Điều kiện bắt đầu

Mỗi ca nền mở một phiên Standalone mới:

- Đúng map và runtime Controller/Mode/Pawn.
- Một Exhibit, camera nhìn rõ, không AI hoặc input driver khác.
- Không phím/stick nào đang giữ.
- Context của fixture được cài đúng một lần.
- bReady=true, Route=Exploring, serial/open/close/counters đều 0.
- Có thể đọc snapshot qua Print String/output log.

Nếu B0 chưa đúng thì chưa có ca input hợp lệ. Đừng đổi expected counter để hợp thức hóa state của phiên cũ.

### 13.2. Baseline B0–B10

Tách các thao tác bằng cách nhả phím/nút đầy đủ. Không yêu cầu độ dài frame cố định.

| Mốc | Thao tác | Oracle sau thao tác |
| --- | --- | --- |
| B0 | Setup xong | Exploring, không bảng, Game=0/UI=0, Open=0/Close=0 |
| B1 | Nhấn E một lần | Game=1, UI=0 |
| B2 | Nhấn Tab mở Modal | Serial=1, Open=1, Close=0; cursor hiện |
| B3 | Xác nhận BtnMark một lần bằng bàn phím sau khi có focus | Game=1, UI=1 |
| B4 | Bấm BtnOverlay | Cùng bảng/Serial=1, Route=Overlay; Open vẫn 1 |
| B5 | Nhấn E ngoài phím xác nhận UMG | Game vẫn 1; không kết luận số callback thô |
| B6 | Click BtnMark một lần | UI=2, Game=1 |
| B7 | Chọn BtnModal | Modal, cùng serial/counters |
| B8 | Escape một lần | Exploring, không bảng, Close=1; cursor ẩn |
| B9 | Nhấn E một lần sau khi nhả Escape/E | Game=2, UI=2 |
| B10 | O mở Overlay rồi nút Đóng | Serial=2, Open=2, Close=2; Game=2/UI=2 |

B3 không được thực hiện bằng cách gọi OnClicked thủ công rồi báo keyboard đã đạt. Cần quan sát focus BtnMark và một thao tác thiết bị thực.

B5 không ấn Enter hoặc gamepad confirm, vì đó có thể là kích hoạt Button. Phím E ở baseline không được map thành navigation/xác nhận UI riêng của project.

### 13.3. Ca số học độc lập

Không dùng số yaw từ thao tác người thật rồi gọi đó là thời lượng đúng 0,5 giây. Trong harness logic có thể cấp sample và tổng dt đã biết:

| Input mô hình | Kết quả kỳ vọng |
| --- | --- |
| Yaw 0, sample +1, tổng dt=0,5 giây | +22,5 độ |
| Yaw 80, sample +1, tổng dt=1 giây | +90 độ vì clamp |
| Yaw −80, sample −1, tổng dt=1 giây | −90 độ |
| Yaw 30, rời Exploring | TurnSample trở 0, yaw giữ 30 |
| Đang Modal, gọi guard gameplay trực tiếp | Không nhận sample/mark |

Harness này kiểm tra phép tích phân/guard, không kiểm tra Enhanced Input, focus hoặc capture chuột.

### 13.4. Các ca độc lập cần thêm

| ID | Dữ kiện riêng | Điều cần đối chiếu |
| --- | --- | --- |
| F01 | BtnMark không focusable do cấu hình sai | Không nhận ca keyboard; lỗi target/focus có bằng chứng |
| F02 | Focus đang ở BtnClose | Probe không tự kéo về Mark; Back vẫn đóng qua parent |
| F03 | Overlay, click nền ngoài card | Không tăng UiMarks/GameMarks; không tự đóng |
| F04 | Modal, tìm action Tab của Controller | Không dùng việc action không chạy làm lỗi đường đóng |
| F05 | D-pad tới từng Button | Focus đọc đúng thứ tự; xác nhận chỉ kích một lệnh |
| F06 | Hai lần open liên tiếp không close | Một bảng, OpenCount chỉ tăng một |
| F07 | Yêu cầu đổi đúng route hiện tại | True/ALREADY_IN_ROUTE, không tạo serial mới |
| F08 | Giữ reference bảng 1, đóng rồi mở bảng 2; gửi request từ bảng 1 | False; route/counters bảng 2 không bị sửa |
| F09 | Remove from Parent ngoài router khi bảng active | RecoveryCount tăng một, Exploring; không hồi sinh bảng |
| F10 | Không có Exhibit hoặc có hai ngay setup | bReady=false; không “chọn đại” |
| F11 | Exhibit bị gỡ khi bảng đang mở | Bảng vẫn có đường Close; gameplay bị guard khi trở lại |
| F12 | Cursor hiện nhưng focus bị chuyển ra control ngoài fixture | Không suy cursor là focus; chưa nhận ca keyboard đạt |
| F13 | EndPlay khi Modal | Bảng bị vô hiệu/gỡ, context riêng được dọn, không setter tranh World mới |
| F14 | Held input qua close | Ghi callback/sample thực theo chính sách mục 12.1, không đòi flush chặn tới key-up |
| F15 | Đổi active window rồi trở lại | Ghi tách focus cửa sổ với focus Widget; không tự cướp focus |
| F16 | Cài context của feature khác cùng local player | Cleanup fixture không dùng Clear All Mappings |

F08 là lời gọi logic tới reference cũ còn hợp lệ, không ép GC hoặc đọc địa chỉ đã hủy. Nếu reference đã không hợp lệ, bỏ lời gọi và ghi điều kiện ca chưa còn; không dereference để “thử stale”.

### 13.5. Hồ sơ bằng chứng

Các cổng hiện tại đều **NOT RUN**:

```text
Engine patch/build: chưa có
Target / configuration: chưa có
Map / runtime Controller: chưa có
Device / connection: chưa có

G1 Blueprint compile và asset setup: NOT RUN
G2 Baseline B0–B10: NOT RUN
G3 Keyboard focus/navigation/Back: NOT RUN
G4 Mouse hit testing/cursor/capture: NOT RUN
G5 Gamepad navigation/confirm/Back: NOT RUN
G6 Refusal, stale sender và external remove: NOT RUN
G7 EndPlay/context ownership: NOT RUN
```

Khi thực hành, điền quan sát bên cạnh oracle, giữ snapshot/log của bước lệch đầu tiên. Nếu compile chưa đạt, dừng các cổng runtime. Nếu focus không đúng, giữ kết quả thất bại thay vì bấm chuột vào Button rồi báo keyboard đã thành công.

Một lần chạy Standalone không chứng minh fullscreen, packaged, accessibility toàn bộ hoặc splitscreen. Mỗi cấu hình cần hồ sơ riêng.

### 13.6. Cổng dừng và cách nhận kết quả

Gắn hồ sơ với engine patch/build, runtime Controller/LocalPlayer, map, asset defaults và đúng lượt B/F; giữ serial thực để không ghép bảng của hai phiên. Bảy cổng ở mục 13.5 đều NOT RUN tại thời điểm biên soạn. Compile đạt chỉ mở đường cho thử runtime, không tự nhận sáu cổng sau.

- Focus không đúng ở B3: ghi control đang focus và thao tác thật trước khi sửa; việc click BtnMark sau đó không chứng minh bàn phím của B3 đã đạt.
- Overlay không tăng GameMarks ở B5: nhận kết quả guard; muốn kết luận action không tới Controller cần trace riêng, không suy từ counter.
- Một lần đóng bằng Escape: giữ đường UMG cùng CloseCount/serial; editor dừng PIE không được nhận là Close thành công.
- F08 cần đúng reference cũ còn hợp lệ; nếu điều kiện không còn, ghi chưa thực hiện thay vì dereference một đích không hợp lệ. F09 cần external remove thực, không thay bằng lời gọi close bình thường.
- Held input, Alt+Tab và gamepad có điều kiện khác nhau. Một probe focus sau mở không thay chứng cứ cửa sổ active hoặc mouse capture, và flush không thay thiết kế neutral-to-resume.

Khi một bước lệch, giữ snapshot đầu tiên lệch và các bước sau là chưa thử; không reset counters rồi chỉ chụp Exploring cuối cùng để nhận toàn baseline. Không thêm Delay, vòng SetUserFocus hoặc Remove All Widgets để làm phiếu trông đạt. Đó là thay đổi hợp đồng cần đánh giá riêng, không phải cách ghi nhận kết quả của recipe hiện tại.

## 14. Lỗi thường gặp và cách sửa

### 14.1. Những lựa chọn có đánh đổi

- **Một router:** Widget chỉ xin thay đổi; Controller phải xác thực sender, không để Destruct tự khôi phục mode.
- **Một context:** cô lập mapping với routing; guard và zero cache vẫn bắt buộc.
- **Focus đầu vào Mark:** có điểm bắt đầu; đổi route cố ý không giữ control cuối.
- **Không pause World:** tách input khỏi simulation; sản phẩm cần pause phải thiết kế ownership riêng.
- **Không cướp focus trong Tick:** giữ navigation; lỗi focus phải được quan sát.
- **Instance cùng serial:** chặn bảng cũ; popup nhiều tầng cần stack riêng.

### 14.2. Ma trận triệu chứng, nguyên nhân và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách sửa trong fixture |
| --- | --- | --- |
| Cursor hiện nhưng Enter không kích nút | Chưa có focus vào control đúng user | Đọc HasUserFocus sau Add; rà enabled/focusable/owner |
| Modal không đóng bằng action Tab | Đường gameplay không được nhận như cũ trong UI Only | Dùng Back UMG hoặc BtnClose, không phụ thuộc Controller toggle |
| Overlay mở mà model vẫn xoay | Cache trục hoặc đường ghi khác còn hoạt động | Zero sample khi rời Exploring, guard cả Tick |
| E tăng GameMarks khi bảng mở | Guard thiếu hoặc đặt sau commit | Đặt CanUseGameplay trước thay đổi |
| Bấm Down luôn nhảy về Mark | Set User Focus được gọi lại mỗi Tick | Chỉ thiết lập lúc mở/đổi route; Tick chỉ quan sát |
| Đóng bảng làm feature khác mất phím | Clear All Mappings hoặc gỡ nhầm context | Chỉ Remove IMC mà fixture nhận ownership |
| Bảng cũ vẫn ghi nhãn | Chỉ kiểm tra đúng lớp hoặc đúng serial | Kiểm tra cả active instance, serial, owner và viewport |
| Gỡ Widget ngoài router gây kẹt UI | Không có đường phát hiện ownership mất | RecoverMissingSheet có giới hạn, ghi RecoveryCount |
| Thêm ô nhập chữ làm Escape khó hiểu | Parent preview chặn phím của child vô điều kiện | Thiết kế ưu tiên Back mới, không mở rộng blanket handler |
| Trở lại game còn input đang giữ | Chính sách held-input chưa được định nghĩa | Đối chiếu mục 12.1; đừng gán cam kết key-up cho flush |

Chẩn đoán theo thứ tự: **đúng phiên → đúng owner → đúng cây/hit test → đúng focus → đúng route → đúng guard → đúng side effect**. Không cùng lúc đổi mode, trigger và màu nút rồi mất khả năng xác định thay đổi nào thực sự sửa lỗi.

## 15. Bài thực hành độc lập

### Bài 1. Đọc ba loại bằng chứng

Một người gửi ảnh cursor đang nằm trên BtnMark, log Route=Modal và ảnh focus đang ở BtnClose. Họ kết luận “Enter sẽ ghi nhãn”. Kết luận thiếu gì? Nêu thao tác kiểm chứng đúng mà không tự sửa focus trước khi đo.

### Bài 2. Tính counters

Bắt đầu phiên mới. E một lần; mở Overlay; click Ghi nhãn hai lần; chuyển Modal; yêu cầu lại Modal; đóng; mở Modal mới rồi đóng. Cho biết GameMarks, UiMarks, OpenCount, CloseCount và SheetSerial cuối. Không có lỗi setup và mọi thao tác thiết bị đều được nhận đúng một lần.

### Bài 3. Trục cũ trong menu

Yaw=30, TurnSample=1. Router chuyển Exploring sang Overlay và một callback gameplay cũ tới muộn. Theo recipe, chỗ nào chặn việc tiếp tục xoay? Vì sao chỉ gỡ context hoặc chờ Completed chưa đủ lập luận?

### Bài 4. Bảng của lần mở trước

Giữ reference còn hợp lệ của bảng serial 1. Sau khi nó đóng, bảng serial 2 đang Modal. Gọi RequestSheetMark từ bảng 1. Liệt kê ít nhất ba điều kiện khiến yêu cầu bị từ chối và nêu dữ kiện nào phải giữ nguyên.

### Bài 5. Một bản sửa focus quá mạnh

Đề xuất: “Trong Tick, nếu không BtnMark.HasUserFocus thì gọi Set User Focus vào Mark; EndPlay luôn Set Game Only cho chắc”. Hãy phản biện cả hai nửa và thay bằng giải pháp đúng phạm vi.

### Bài 6. Held input và báo cáo quá mức

Một ca close giữ D trên bàn phím; model bắt đầu quay sau khi về Exploring. Tester gọi đó là lỗi vì Flush Input=true. Hãy phân loại theo hợp đồng bài và nêu thêm yêu cầu cần thiết nếu sản phẩm muốn bắt buộc neutral-to-resume.

## 16. Câu hỏi tự kiểm tra

1. Input mode và Mapping Context trả lời cùng một câu hỏi không?
2. Game And UI có tự khóa nghiệp vụ gameplay khi UI mở không?
3. Cursor visibility có đo capture hoặc focus không?
4. Vì sao UI Only không nên phụ thuộc một bound Input Event làm lối thoát duy nhất?
5. Vì sao parent không Handled mọi phím trong OnPreviewKeyDown?
6. Request cùng route có phải một lần mở mới không?
7. Bool true của setter/request có chứng minh focus còn đúng sau Alt+Tab không?
8. Vì sao Tick của gameplay cũng phải qua guard dù action handler đã có?
9. Remove from Parent có đồng nghĩa UObject của Widget đã bị thu hồi không?
10. Một ca keyboard đạt có thay được ca gamepad hoặc packaged không?

## 17. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Cursor/Route không chọn Button cho Enter. Đọc focus theo owner và thao tác thật; focus ở Close có thể đóng, không ghi nhãn. Không tự focus Mark rồi báo đó là trạng thái gốc.

**Bài 2.** Game=1, UI=2, Open=2, Close=2, Serial=2. Đổi route hoặc yêu cầu cùng route không tạo bảng mới; lần mở sau close mới cấp serial 2.

**Bài 3.** Router zero sample trước setter; callback bị CanUseGameplay chặn; Tick cũng kiểm tra guard. Mapping và terminal event chưa quan sát không tự dọn cache đã lưu.

**Bài 4.** Khác active instance, sai serial, không viewport hoặc session inactive đều chặn trước commit. Route/counters commit của bảng 2 giữ nguyên; LastResult vẫn có thể ghi lỗi.

**Bài 5.** Focus trong Tick phá navigation. EndPlay không sở hữu World tiếp theo. Chỉ thiết lập focus lúc mở/đổi route; kết thúc thì vô hiệu và gỡ tài nguyên riêng, không áp mode toàn cục.

**Bài 6.** Sample mới sau close phù hợp chính sách mục 12.1. Neutral-to-resume cần trạng thái arming và nguồn quan sát thiết bị hợp lệ, với ca keyboard/gamepad riêng; không gán cam kết key-up cho flush.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không: mapping ghép thiết bị/action, mode định hướng cơ hội xử lý UI/game.
2. Không: input chưa được UI xử lý có thể tới Controller; guard vẫn cần.
3. Không: visibility, capture, lock và focus là các trục riêng.
4. Binding gameplay không có hợp đồng như cũ ở UI Only; dùng Back UMG và BtnClose.
5. Child cần navigation/confirm; parent chỉ chặn Back trong phạm vi ca.
6. Không: giữ instance/serial, trả ALREADY_IN_ROUTE, không flush lại.
7. Không: yêu cầu router không chứng nhận focus sau đổi cửa sổ.
8. Cache có thể sống qua đổi route; guard nơi Tick bảo vệ mỗi lần ghi góc.
9. Không: gỡ khỏi cây hiển thị khác thu hồi bộ nhớ; quyền dùng phải kết thúc ngay.
10. Không: thiết bị và môi trường khác cần chứng cứ riêng, không suy rộng.

</details>

## 18. Checklist nghiệm thu

- [ ] Xác nhận đúng một local Controller ở Standalone, đúng map và một Exhibit.
- [ ] Chỉ một router thay input mode/cursor/focus, không có Level Blueprint cạnh tranh.
- [ ] Tạo Widget với Owning Player cụ thể; giữ đúng instance để đóng.
- [ ] UI route giữ active instance/serial/owner và có lối Back không phụ thuộc action gameplay.
- [ ] Kiểm tra focus ở Button và theo đúng user, không suy từ hover.
- [ ] Đối chiếu đủ keyboard, mouse và gamepad, không dùng một thiết bị thay các cổng còn lại.
- [ ] Zero sample khi rời gameplay; guard cả action handler lẫn nơi Tick ghi góc.
- [ ] Không reset counters khi chỉ đổi route hoặc đóng bảng.
- [ ] Phân biệt no-op, close có xác thực và external-remove recovery.
- [ ] Không Clear All Mappings, Remove All Widgets hoặc focus mọi Tick.
- [ ] Ghi riêng held-input policy, window focus và capture/lock settings.
- [ ] EndPlay chấm dứt quyền nhận trước cleanup, không tranh mode của World kế tiếp.
- [ ] Giữ NOT RUN cho ca chưa làm và FAIL cùng bước lệch đầu tiên.
- [ ] Không tuyên bố compile/runtime/packaged đạt chỉ từ việc đọc recipe.

## 19. Tài liệu tham khảo chính thức

1. [Creating Widgets — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-widgets-in-unreal-engine?application_version=5.6): tạo, thêm/gỡ và giữ Widget.
2. [UI Only — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Blueprint/UWidgetBlueprintLibrary/SetInputMode_UIOnlyEx?application_version=5.5): routing UI và giới hạn bound input.
3. [Game And UI — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Blueprint/UWidgetBlueprintLibrary/SetInputMode_GameAndUIEx?application_version=5.5): UI trước, Controller sau input chưa xử lý.
4. [UWidget — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Components/UWidget?application_version=5.5): focus theo user và navigation.
5. [OnPreviewKeyDown — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/UMG/Blueprint/UUserWidget/OnPreviewKeyDown?application_version=5.5): preview trước child.

6. [Game Only — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/Blueprint/UWidgetBlueprintLibrary/SetInputMode_GameOnly?application_version=5.5): Controller và lựa chọn flush; hàm trả void, không cung cấp xác nhận focus thực.
7. [Input Settings — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/input-settings-in-the-unreal-engine-project-settings?application_version=5.6): capture, lock, capture-on-launch và lớp input mặc định.
8. [Enhanced Input — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6): Input Action và Mapping Context theo local player, không thay chính sách focus UMG.
9. [UKismetSystemLibrary — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary?application_version=5.5): tra IsStandalone và IsSplitScreen với world context của fixture.

Các nguồn đã được ghim rõ 5.5 hoặc 5.6. Đối chiếu node/pin với engine thực tế; API 5.5 không chứng nhận recipe nhắm 5.6 đã build. GalleryFocusLab, graph điều phối, oracle và bài tập là thiết kế học tập, chưa phải kết quả runtime.
