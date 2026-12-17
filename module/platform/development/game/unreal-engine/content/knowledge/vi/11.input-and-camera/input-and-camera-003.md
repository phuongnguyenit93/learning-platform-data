# Dùng trigger và modifier để diễn đạt thao tác nhấn, giữ và tổ hợp

> **Trọng tâm bài học:** Một phím có giá trị khác không chưa có nghĩa thao tác nghiệp vụ đã được chấp nhận. **Nguyên tắc cốt lõi:** Tách chuỗi biến đổi giá trị, điều kiện kích hoạt và quyền ghi của phiên; cùng một callback Triggered có thể bị nghiệp vụ từ chối mà cấu hình input vẫn đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn đúng nơi đặt quy tắc biến đổi giá trị, quy tắc kích hoạt và quy tắc nghiệp vụ.
2. Cấu hình riêng thao tác nhấn một lần, giữ đủ thời gian và thao tác phụ thuộc một Input Action khác.
3. Dự đoán kết quả của chuỗi modifier bằng cách tính từng bước, thay vì đổi thứ tự cho tới khi cảm giác đúng.
4. Xây dựng một phòng thử Blueprint có context, quyền nhận input và đường dọn rõ ràng.
5. Lập ca thử phân biệt số callback, số thao tác được nhận và số thay đổi thật của sản phẩm.
6. Báo cáo đúng giới hạn: bảng expected không phải log runtime, và một phím thử đạt không chứng minh mọi cấu hình thiết bị đã đạt.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Input và camera**, module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Ta làm quầy trưng bày ảo: bật chú thích, giữ để ghi đã xem, dùng tổ hợp căn chỉnh và xoay hiện vật.

Fixture Blueprint thuần; các khối graph là đặc tả nối node, **không phải văn bản dán vào để tự sinh Blueprint**. Hướng dẫn Epic ghim 5.6, API ghim 5.5; cần đối chiếu editor và compile ở patch/build thực của project.

**Chưa compile, chạy PIE hoặc packaged build.** Mọi expected là kế hoạch, trạng thái ban đầu **NOT RUN**.

Ca nền: một local player Standalone, bàn phím, project không có binding cạnh tranh; không widget giữ focus, không pause/time dilation, không custom trigger/modifier ẩn. Chỉ controller của fixture nghe input. Chưa có gamepad, remapping, SaveGame hoặc replication. Không dùng Clear All Mappings.

## 2. Ba lớp quy tắc và ba loại lỗi

Modifier biến đổi dữ liệu: phím trái cần X âm, phím lên cần Y dương. Trigger đặt điều kiện kích hoạt: một cạnh nhấn, một khoảng giữ hay một action khác đang hoạt động. Mã nghiệp vụ kiểm tra quyền thay đổi: quầy còn mở, đích hợp lệ, bản ghi chưa được nhận.

| Tầng | Đầu vào | Đầu ra | Lỗi cần tìm đúng chỗ |
| --- | --- | --- | --- |
| Modifier | Giá trị thô hoặc từ modifier trước | Giá trị mới | Lên biến thành X âm |
| Trigger | Giá trị đã xử lý và điều kiện liên quan | Trạng thái đánh giá | Giữ ngắn vẫn đủ điều kiện |
| Controller | Event cùng trạng thái phiên | Chấp nhận/từ chối | Quầy đóng vẫn ghi |
| Trình bày | Snapshot được nhận | Text, góc mesh, log | UI tự tăng count dù lệnh lỗi |

Khi H ghi ngay, kiểm tra trigger và chân event trước khi thêm timer ở controller. Khi Up thành (1,0), kiểm tra mapping trước khi đảo trục ở công thức xoay. Khi một Triggered làm count tăng hai, kiểm tra listener và đường commit trước khi tăng ngưỡng giữ.

Mỗi sửa đổi phải có một ca nhỏ chứng minh đúng tầng. Guard chống trùng nghiệp vụ không sửa cấu hình input phát dư, còn modifier đúng không cấp quyền ghi tiến độ.

## 3. Nhấn, giữ và tổ hợp không đồng nghĩa

### 3.1. Pressed là cạnh kích hoạt

Epic mô tả UInputTriggerPressed phát một lần khi giá trị vượt ngưỡng; tiếp tục giữ không phát thêm lần kích hoạt của trigger đó. [Pressed — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerPressed?application_version=5.5)

P vượt ngưỡng tạo một ToggleCaption. Thả rồi nhấn lại tạo yêu cầu mới. Context rebuild và mất focus là ca khác, không mặc định như lần nhấn vật lý ổn định.

Bài chỉ commit ở Triggered. Started biểu thị bắt đầu đánh giá, không được dùng thay điều kiện đã hoàn tất.

### 3.2. Hold cần cả thời hạn lẫn chính sách lặp

UInputTriggerHold có ngưỡng giữ và tùy chọn kích hoạt một lần hoặc tiếp tục khi đã đủ điều kiện. Bài đặt **Hold Time Threshold=0,75**, **Is One Shot=true**. [Hold — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerHold?application_version=5.5)

Ghi cả hai vào hồ sơ. Ngưỡng 0,75 không là lời hứa wall-clock 750 mili giây của một công việc ngoài gameplay. Ca nền dùng khoảng giữ ngắn hoặc dài rõ ràng, không lấy đúng 0,750 làm điểm nghiệm thu ban đầu; ghi điều kiện focus và thời gian của phiên.

### 3.3. One Shot không biến Completed thành Key Up

Completed thuộc chuyển trạng thái đánh giá, không phải tên khác của sự kiện phần cứng nhả phím. Với trigger một lần, không suy người dùng còn giữ hay không từ riêng event này.

Trong fixture, Completed và Canceled chỉ dọn HoldPending. Chúng không cộng, trừ hoặc hủy bản ghi. Muốn hiển thị thời gian giữ tới lúc nhả phải thiết kế và kiểm chứng hợp đồng riêng.

### 3.4. Chorded Action phụ thuộc action đang hoạt động

IA_PrecisionMode dùng Left Shift và Down để duy trì điều kiện khi đầu vào vượt ngưỡng. [Down — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerDown?application_version=5.5)

IA_AlignExhibit dùng R với Chorded Action trỏ tới IA_PrecisionMode. ChordAction phải đang triggering; đây là điều kiện implicit. [Chorded Action — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerChordAction?application_version=5.5)

Không thay nó bằng cờ “đã từng nhấn Shift”. Ca nền giữ Shift trước rồi nhấn R để dễ quan sát; đó không là tuyên bố Chord tự ghi một chuỗi phím có bộ nhớ.

### 3.5. Nhiều trigger không mặc nhiên là AND

Không thêm Pressed cạnh Hold rồi kết luận phải giữ đủ lâu. Quy tắc phối hợp cần đọc theo loại:

- Có explicit: ít nhất một explicit phải thành công.
- Mọi implicit đều phải thành công.
- Blocker thành công chặn kết quả.

Đây là mô hình ở phần Input Triggers của [Enhanced Input UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6). Thứ tự trong danh sách không tự thành combo.

Fixture dùng Hold riêng cho Record, Down cho PrecisionMode, Pressed cùng Chorded Action cho Align. Yêu cầu có cửa sổ thời gian hoặc thứ tự phím khác cần hợp đồng riêng.

## 4. Modifier có thứ tự và có miền tác động

### 4.1. Hoán vị trục khác với đổi dấu

Bài dùng Swizzle YXZ để đưa đầu vào một chiều từ X sang Y. Nó không tự đổi chiều dương thành âm. [Swizzle Axis — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierSwizzleAxis?application_version=5.5)

Negate cho phép đảo các trục được chọn. Với các mapping bàn phím của bài, đặt X=true, Y=false, Z=false khi đầu vào còn ở X. [Negate — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierNegate?application_version=5.5)

Để tạo xuống:

1. Đầu vào phím đang nhấn là (1,0,0) trong phép tính minh họa.
2. Negate X tạo (−1,0,0).
3. Swizzle YXZ tạo (0,−1,0).
4. Action Axis2D đọc (0,−1).

Nếu đổi thứ tự nhưng vẫn chỉ negate X:

1. Swizzle tạo (0,1,0).
2. Negate X không đổi Y.
3. Kết quả là lên, không phải xuống.

Không nhân −1 toàn vector ở controller để che lỗi một mapping.

### 4.2. Scalar không phải một hệ số chung nếu các trục khác nhau

Scalar nhân từng trục theo hệ số được cấu hình. Ta dùng một thí nghiệm riêng để nhìn thấy tác động của thứ tự. [Scalar — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierScalar?application_version=5.5)

Dữ kiện cố định:

- Phím U cho đầu vào (1,0,0).
- Scalar = (0,25; 0,75; 1).
- Swizzle = YXZ.
- Không có modifier nào khác trên action.

**Pipeline A:**

```text
(1,0,0)
  -- Swizzle YXZ --> (0,1,0)
  -- Scalar ------> (0,0.75,0)
  -- Axis2D ------> (0,0.75)
```

**Pipeline B:**

```text
(1,0,0)
  -- Scalar ------> (0.25,0,0)
  -- Swizzle YXZ -> (0,0.25,0)
  -- Axis2D ------> (0,0.25)
```

Cả hai pipeline đều có cùng hai tên modifier. Chỉ nhìn danh sách tên mà không đọc thứ tự sẽ bỏ sót khác biệt gấp ba ở Y.

Kết quả dựa vào scalar không đồng đều và phép chuyển trục cụ thể, không suy ra cho mọi modifier.

### 4.3. Chốt vị trí cấu hình

Trigger rời rạc nằm trên Input Action; modifier trục nằm trên từng mapping. Mảng modifier trên action và mảng trigger trên mapping đều rỗng trong fixture. Đây là cách tổ chức ca, không là luật chung. Khi chẩn đoán, luôn đọc cả hai tầng.

### 4.4. Không đặt commit trong modifier

Fixture không có modifier tăng RecordCount hay mở màn. Giữ đường biến đổi giá trị tách khỏi lệnh sau Triggered và guard phiên.

## 5. Sản phẩm mẫu: quầy GalleryTriggerLab

### 5.1. Những gì người dùng thực hiện

| Thao tác | Phím | Điều kiện input | Thay đổi được phép |
| --- | --- | --- | --- |
| Bật/tắt chú thích | P | Pressed | Toggle một lần |
| Ghi đã xem hiện vật | H | Hold 0,75, One Shot | Nhận tối đa một bản ghi trong một phiên |
| Chế độ căn chỉnh | Left Shift | Down | Điều kiện cho R, không tự commit |
| Căn mesh về gốc | Shift rồi R | Chorded Action + Pressed | Yaw/Pitch về 0, AlignCount tăng |
| Xoay hiện vật | Bốn phím hướng | Giá trị trục | Yaw/Pitch đổi theo thời gian frame |
| Thử thứ tự modifier | U | Mapping A hoặc B độc quyền | Chỉ ghi LastOrderSample |
| Chọn pipeline A/B | F1/F2 | Pressed trong context điều khiển | Đổi context thí nghiệm |
| Mở/đóng quầy | O/C | Pressed trong context điều khiển | Thay trạng thái phiên |
| In snapshot | L | Pressed trong context điều khiển | Chỉ đọc |

Không dùng Escape vì editor có thể dùng nó để kết thúc PIE. Không dùng P làm key pause của một template khác. Project thử là Blank hoặc đã loại hết những binding cạnh tranh được ghi nhận.

### 5.2. Bốn context, hai kiểu quyền sở hữu

- IMC_LabControl: luôn có trong thời hạn controller; priority 10.
- IMC_LabInteraction: chỉ có khi quầy mở; priority 0.
- IMC_OrderA: chỉ có khi quầy mở và mode A; priority 20.
- IMC_OrderB: chỉ có khi quầy mở và mode B; priority 20.

A và B **không được cùng hoạt động**. Priority không được dùng để che việc hai thí nghiệm cùng tồn tại. Việc thay context là một bước của giao thức, không phải thao tác “thêm mãi” cho tới khi U có giá trị.

Chỉ controller này thêm và gỡ bốn context có tên trên. Không hệ khác dùng chung quyền gỡ chúng. Trong sản phẩm lớn, cần thiết kế phối hợp ownership nếu nhiều thành phần cùng yêu cầu một context.

### 5.3. State của quầy khác state của trigger

Quầy có ba trạng thái do các bool biểu đạt:

| Quầy | bLabOpen | bAcceptingInput | Ý nghĩa |
| --- | --- | --- | --- |
| Closed | false | false | Không nhận thao tác hiện vật |
| Arming | true | false | Đã yêu cầu mapping nhưng chờ phím trung lập |
| Ready | true | true | Cho phép xử lý event nghiệp vụ |

Không lấy Ongoing của H làm trạng thái toàn quầy. Quầy vẫn có thể Ready khi người dùng không chạm phím nào.

Mỗi lần mở hợp lệ tăng SessionNumber và tạo bộ dữ liệu mới. Mở lại khi đang mở bị từ chối, không reset count. Đóng lặp an toàn, không tăng session.

### 5.4. Hai bộ đếm giúp tránh một kết luận sai

- HoldFireCount: số lần controller **được phép xử lý** Triggered của IA_RecordDetail trong phiên.
- RecordCount: số bản ghi nghiệp vụ đã được chấp nhận, chỉ 0 hoặc 1.

Lần giữ dài đầu: HoldFireCount tăng, RecordCount thành 1.

Lần giữ dài thứ hai trong cùng phiên: HoldFireCount tăng tiếp, RecordCount vẫn 1 và có nhãn ALREADY_RECORDED.

Như vậy có thể phân biệt input đúng mà nghiệp vụ từ chối trùng, với input tự phát lặp trong cùng một lần giữ. Đừng dùng mỗi RecordCount=1 để chứng minh Is One Shot đã cấu hình đúng: guard nghiệp vụ có thể che số callback dư.

### 5.5. Giới hạn hợp đồng

Chord không là xác thực. Bài không cam kết số frame Ongoing, event khi mất focus/rebuild/pause, hoặc chính sách nhiều phím trục đồng thời. Gamepad, remapping, persistence và replication cần ca riêng.

### 5.6. Luồng input và ranh giới được phép thay đổi

Sơ đồ đặt việc đánh giá action trước cổng nghiệp vụ. Các nhánh terminal chỉ dọn dữ liệu tạm của action tương ứng, không xóa bản ghi đã nhận; đường đóng quầy là lệnh điều khiển riêng, không cần chờ một terminal event.

```mermaid
flowchart TD
    A["Lệnh bàn phím"] --> B["Mapping và chuỗi modifier đúng tầng"]
    B --> C["Đánh giá trigger của action tương tác"]
    C --> D{"Event cho đường tương tác"}
    D -->|Started hoặc Ongoing| E["Chỉ theo dõi phần chờ"]
    D -->|Completed hoặc Canceled| F["Dọn cache liên quan, không undo bản ghi"]
    D -->|Triggered| G{"CanInteract hiện còn đúng"}
    G -->|Không| H["Không tạo side effect nghiệp vụ"]
    G -->|Có| I{"Ý định của action"}
    I -->|Record| J["Tăng HoldFireCount của callback được nhận"]
    J --> K{"Đã có bản ghi"}
    K -->|Có| L["Giữ count, báo ALREADY_RECORDED"]
    K -->|Không| M["Nhận bản ghi, RecordCount thành 1"]
    I -->|Toggle hoặc Align| N["Đổi trình bày đúng ý định"]
    I -->|Trục| O["Lưu vector, Tick tích phân góc"]
    E --> P["Snapshot và trace theo đúng phiên"]
    F --> P
    H --> P
    L --> P
    M --> P
    N --> P
    O --> P
    A -->|Lệnh đóng riêng| Q["CloseLab hoặc EndPlay"]
    Q --> R["Hạ gate, reset cache, gỡ context có trách nhiệm"]
    R --> P
```

HoldFireCount không đếm mọi callback của engine: nó chỉ tăng sau CanInteract trong handler Record. Do đó trace lúc Arming và kết quả lúc Ready phải được đọc riêng. Luồng cũng không biến Add/Remove thành xác nhận rebuild; ARMED là cổng nhận của ứng dụng và vẫn cần ca input thực ở mục 12.

## 6. Danh mục asset và thiết lập editor

### 6.1. Cấu trúc đề xuất

```text
/Game/GalleryTriggerLab/
  Input/Actions/
    IA_ToggleCaption
    IA_RecordDetail
    IA_PrecisionMode
    IA_AlignExhibit
    IA_TurnExhibit
    IA_OrderValue
    IA_OpenLab
    IA_CloseLab
    IA_SelectOrderA
    IA_SelectOrderB
    IA_PrintSnapshot
  Input/Contexts/
    IMC_LabControl
    IMC_LabInteraction
    IMC_OrderA
    IMC_OrderB
  Blueprints/
    BP_TriggerLabController
    BP_TriggerLabStand
    BP_TriggerLabMode
  Maps/
    L_GalleryTriggerLab
```

Mười một Input Action là mười một asset riêng, không phải mười một tên event tùy ý. Trong fixture không có action kế thừa từ template mà bạn chưa mở xem.

### 6.2. Tạo các action

Giữ tất cả action-level Modifiers rỗng. Cột Trigger là toàn bộ danh sách action-level Triggers:

| Action | Value Type | Triggers |
| --- | --- | --- |
| IA_ToggleCaption | Digital (bool) | Pressed, Actuation Threshold 0,5 |
| IA_RecordDetail | Digital (bool) | Hold, Actuation Threshold 0,5; Hold Time Threshold 0,75; Is One Shot true |
| IA_PrecisionMode | Digital (bool) | Down, Actuation Threshold 0,5 |
| IA_AlignExhibit | Digital (bool) | Pressed 0,5; Chorded Action, ChordAction=IA_PrecisionMode |
| IA_TurnExhibit | Axis2D | Rỗng |
| IA_OrderValue | Axis2D | Rỗng |
| IA_OpenLab | Digital (bool) | Pressed 0,5 |
| IA_CloseLab | Digital (bool) | Pressed 0,5 |
| IA_SelectOrderA | Digital (bool) | Pressed 0,5 |
| IA_SelectOrderB | Digital (bool) | Pressed 0,5 |
| IA_PrintSnapshot | Digital (bool) | Pressed 0,5 |

Trong action Details, giữ Trigger When Paused tắt nếu trường được hiển thị. Không thêm trigger từ một bài thử khác. Không tạo vòng ChordAction: IA_AlignExhibit phụ thuộc IA_PrecisionMode, action chế độ không phụ thuộc ngược.

IA_PrecisionMode cần mapping hoạt động, không cần handler gameplay riêng.

### 6.3. Tạo IMC_LabControl

Mapping dưới đây không thêm trigger hoặc modifier ở tầng mapping:

| Action | Key |
| --- | --- |
| IA_OpenLab | O |
| IA_CloseLab | C |
| IA_SelectOrderA | F1 |
| IA_SelectOrderB | F2 |
| IA_PrintSnapshot | L |

Context này không trùng key với các context còn lại. Vì vậy không cần dùng input consumption làm cơ chế phân tuyến nền.

### 6.4. Tạo IMC_LabInteraction

| Action | Key | Modifiers theo đúng thứ tự |
| --- | --- | --- |
| IA_ToggleCaption | P | Rỗng |
| IA_RecordDetail | H | Rỗng |
| IA_PrecisionMode | Left Shift | Rỗng |
| IA_AlignExhibit | R | Rỗng |
| IA_TurnExhibit | Right Arrow | Rỗng |
| IA_TurnExhibit | Left Arrow | Negate: X=true, Y=false, Z=false |
| IA_TurnExhibit | Up Arrow | Swizzle Input Axis Values: YXZ |
| IA_TurnExhibit | Down Arrow | Negate X only; sau đó Swizzle YXZ |

Tất cả mapping-level Triggers ở context này rỗng. Hai trigger của Align đã nằm trên action.

Thực hiện một phím hướng mỗi lần trong nghiệm thu nền. Bài không suy chính sách cộng gộp hai mapping đồng thời từ kết quả một phím đơn.

### 6.5. Tạo IMC_OrderA và IMC_OrderB

Cả hai chỉ có một mapping IA_OrderValue → U, không mapping-level trigger:

| Context | Modifier 1 | Modifier 2 |
| --- | --- | --- |
| IMC_OrderA | Swizzle YXZ | Scalar X=0,25, Y=0,75, Z=1 |
| IMC_OrderB | Scalar X=0,25, Y=0,75, Z=1 | Swizzle YXZ |

Không nhân thêm hệ số trên IA_OrderValue. Không sao chép cả context rồi quên đổi thứ tự ở B.

Trong fixture, LastOrderSample chỉ là đầu ra chẩn đoán, không làm xoay mesh. Sự khác nhau ở U vì vậy không bị che bởi clamp góc hoặc Delta Seconds.

### 6.6. Project và bản đồ

1. Bật Enhanced Input nếu project chưa bật; khởi động lại editor khi được yêu cầu.
2. Kiểm tra Project Settings về Default Player Input Class và Default Input Component Class phù hợp với Enhanced Input; không suy từ việc plugin đang bật rằng input component của controller chắc chắn đúng.
3. Tạo BP_TriggerLabMode kế thừa GameModeBase, chọn Player Controller Class=BP_TriggerLabController, Default Pawn Class=None.
4. Tạo map L_GalleryTriggerLab, đặt World Settings GameMode Override=BP_TriggerLabMode.
5. Đặt đúng một BP_TriggerLabStand và một đèn đủ thấy mesh.
6. Không đặt PlayerController vào level, không Enable Input trên Stand và không tạo Pawn thứ hai.
7. Compile/lưu các Blueprint và map. Chọn Standalone cho baseline.

Ghi runtime class thực, không chỉ lớp đang chọn trong Project Settings.

## 7. Dựng hai Blueprint và bộ dữ liệu quan sát

### 7.1. BP_TriggerLabStand chỉ trình bày

Tạo Actor Blueprint BP_TriggerLabStand:

- DefaultSceneRoot làm gốc.
- ExhibitMesh là Static Mesh Component con của root, dùng Cube của engine; Mobility=Movable, collision tắt trong fixture.
- Caption là Text Render Component, đặt trên mesh, mặt chữ hướng về phía camera.
- LabCamera là Camera Component con trực tiếp của root, không là con của ExhibitMesh.

Ví dụ vị trí camera tương đối (−500,0,150) cm, rotation Pitch=−15°, Yaw=0°, Roll=0°. Nếu phải điều chỉnh để nhìn rõ chữ, ghi điều chỉnh ấy trong hồ sơ; tọa độ camera không tham gia oracle trigger.

Đặt scale mesh vừa đủ thấy sự đổi hướng. Không gắn simulation physics, không thêm Tick hoặc graph xoay riêng vào Stand.

Tạo hàm **ApplyPresentation** có bốn input:

| Input | Kiểu |
| --- | --- |
| YawDegrees | Float |
| PitchDegrees | Float |
| ShowCaption | Boolean |
| AcceptedRecordCount | Integer |

Thân hàm:

1. Make Rotator: Roll=0, Pitch=PitchDegrees, Yaw=YawDegrees.
2. Set Relative Rotation của ExhibitMesh bằng rotator đó.
3. Format Text: “Hiện vật mẫu · Số bản ghi phiên: {Count}”, Count=AcceptedRecordCount.
4. Set Text cho Caption.
5. Set Visibility của Caption theo ShowCaption.

Hàm chỉ trình bày dữ liệu được truyền. Nó không tăng Count và không hỏi trạng thái phím. Set Relative Rotation không quay root, vì vậy camera không quay theo mesh.

### 7.2. Biến asset trên controller

Tạo BP_TriggerLabController kế thừa PlayerController. Tạo bốn biến Input Mapping Context Object Reference:

- ControlContext=IMC_LabControl.
- InteractionContext=IMC_LabInteraction.
- OrderAContext=IMC_OrderA.
- OrderBContext=IMC_OrderB.

Gán trong Class Defaults, không để None. Không tìm asset bằng chuỗi tên lúc nhận input.

Tạo hai biến object runtime:

- InputSubsystem: Enhanced Input Local Player Subsystem Object Reference.
- Stand: BP_TriggerLabStand Object Reference.

Chỉ controller local sở hữu input ở fixture. Từ Self lấy Enhanced Input Local Player Subsystem của local player của chính controller; không dùng Get Player Controller 0 như một đường tắt để lấy subsystem của người khác.

Nếu phiên bản editor đưa ra node tiện ích nhận PlayerController, truyền Self. Nếu dùng node lấy local-player subsystem, loại subsystem phải là Enhanced Input Local Player Subsystem. Hai cách đều phải resolve về local player của Self, không tạo subsystem thủ công.

### 7.3. Biến state và giá trị ban đầu

| Biến | Kiểu | Ban đầu |
| --- | --- | --- |
| bInitialized | Boolean | false |
| bEnding | Boolean | false |
| bLabOpen | Boolean | false |
| bArming | Boolean | false |
| bAcceptingInput | Boolean | false |
| bOwnControl | Boolean | false |
| bOwnInteraction | Boolean | false |
| bOwnOrderA | Boolean | false |
| bOwnOrderB | Boolean | false |
| SessionNumber | Integer | 0 |
| OrderMode | Name | None |
| bCaptionVisible | Boolean | false |
| bDetailRecorded | Boolean | false |
| bHoldPending | Boolean | false |
| ToggleCount | Integer | 0 |
| HoldFireCount | Integer | 0 |
| RecordCount | Integer | 0 |
| AlignCount | Integer | 0 |
| YawDegrees | Float | 30 |
| PitchDegrees | Float | 10 |
| PanInput | Vector2D | (0,0) |
| OrderInput | Vector2D | (0,0) |
| LastOrderSample | Vector2D | (0,0) |
| LastResult | String | NOT_INITIALIZED |
| LastCloseSnapshot | String | rỗng |
| Trace | Mảng String | rỗng |

Các biến bOwnControl, bOwnInteraction, bOwnOrderA và bOwnOrderB chỉ ghi rằng fixture đã yêu cầu thêm context và có trách nhiệm gỡ. Chúng **không phải API đọc sự thật của input subsystem** và không chứng minh mapping đã rebuild xong.

SessionNumber chỉ tăng theo OpenLab. Không dùng ToggleCount làm mã phiên vì một phiên có thể không nhấn P lần nào.

### 7.4. Hàm AppendTrace và BuildSnapshot

AppendTrace nhận Message kiểu String:

1. Tạo chuỗi có SessionNumber, tên Message và các giá trị quan trọng được truyền.
2. Add vào Trace.
3. Nếu Length > 64, Remove Index 0 một lần.
4. Print String cùng chuỗi, bật Print to Log để lưu bằng chứng.

Không gọi AppendTrace mỗi Tick chỉ để in “Ready”. Log giới hạn 64 dòng chỉ phục vụ quan sát gần nhất, không là kho lịch sử bền.

BuildSnapshot là hàm chỉ đọc, trả String. Nó phải chứa đủ:

```text
Session, Open, Arming, Accepting, Mode,
CaptionVisible, DetailRecorded, ToggleCount,
HoldFireCount, RecordCount, AlignCount,
Yaw, Pitch, PanInput, OrderInput, LastOrderSample, LastResult
```

Sắp thứ tự cố định để so sánh hai snapshot. Có thể dùng Format Text rồi Text To String. Không tăng bất kỳ counter nào trong getter.

IA_PrintSnapshot → Triggered gọi BuildSnapshot rồi AppendTrace với nhãn SNAPSHOT. Việc in snapshot không làm thay đổi trạng thái nghiệp vụ, dù Trace có thêm một dòng.

## 8. Khởi tạo, mở và dọn context có chủ đích

### 8.1. BeginPlay: kiểm tra trước khi nhận input

Nối Event BeginPlay của controller theo trình tự sau:

1. Gọi Parent BeginPlay.
2. Kiểm tra Is Local Controller. False: ghi nhãn NON_LOCAL, không thêm context.
3. Kiểm tra Has Authority cho phạm vi fixture này. False: dừng setup.
4. Kiểm tra cả bốn biến context khác None.
5. Resolve InputSubsystem từ local player của Self và Is Valid.
6. Get All Actors Of Class BP_TriggerLabStand trong World hiện tại.
7. Chỉ nhận khi Length=1 và phần tử đó hợp lệ; gán Stand.
8. Set View Target With Blend về Stand, thời lượng blend=0.
9. Set Input Mode Game Only với Self; Show Mouse Cursor=false.
10. Add Mapping Context ControlContext priority 10; đặt bOwnControl=true.
11. Đặt bInitialized=true, LastResult=INITIALIZED; ApplyPresentation giá trị ban đầu.
12. Gọi OpenLab để tạo phiên đầu.

Is Local Controller cùng Has Authority không tự chứng minh đang Standalone: host listen server cũng có thể thỏa. **Standalone vẫn là điều kiện môi trường phải chọn và ghi lại**, không phải kết luận được suy từ hai bool.

Add Mapping Context là lời gọi cấu hình, không trả một bool thành công để có thể in “input đã chạy”. API Epic mô tả priority cao được xét trước và có thể chặn priority thấp khi consume. [AddMappingContext — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5)

Sau khởi tạo vẫn phải qua cổng input thật.

### 8.2. Hàm AllInteractionKeysReleased

Tạo hàm chỉ đọc trả Boolean. Dùng Is Input Key Down trên Self cho:

```text
P, H, Left Shift, R,
Up Arrow, Down Arrow, Left Arrow, Right Arrow, U
```

Return true khi **tất cả** kết quả đều false.

Đây là guard riêng của phòng thử có key cố định, không phải hệ thống remapping. Nếu key trong context đổi, phải cập nhật guard này cùng hồ sơ. Không mở rộng cách đọc raw key này thành đường thay thế mọi Input Action trong sản phẩm.

Vì sao cần guard? Khi mở quầy hoặc thay pipeline, người dùng có thể đang giữ phím từ trước. Ta yêu cầu một mốc trung lập rõ ràng trước khi chấp nhận thao tác mới. Guard không reset nội bộ mọi trigger của engine; nó chỉ chặn side effect của ứng dụng cho tới khi người dùng thả hết phím liên quan.

Sau log ARMED, người thử mới bắt đầu nhấn phím của ca. Không đưa một cạnh nhấn cùng frame arming vào baseline.

### 8.3. Hàm OpenLab

Đầu vào: không có. Đầu ra: Accepted Boolean và Reason String.

Các guard, theo thứ tự:

1. Nếu bEnding hoặc không bInitialized: false/NOT_READY.
2. Nếu Stand hoặc InputSubsystem không hợp lệ: false/CONTEXT_UNAVAILABLE.
3. Nếu bLabOpen: false/ALREADY_OPEN, không reset dữ liệu.
4. Nếu SessionNumber bằng giới hạn int32: false/SESSION_LIMIT; không wrap.
5. Nếu có dấu ownership interaction/order còn tồn tại ngoài trạng thái Closed: false/OWNERSHIP_INCONSISTENT, dừng ca để kiểm tra graph.

Đường thành công:

```text
SessionNumber += 1
bAcceptingInput = false
bArming = true
bLabOpen = true

CaptionVisible = false
DetailRecorded = false
HoldPending = false
ToggleCount = 0
HoldFireCount = 0
RecordCount = 0
AlignCount = 0
YawDegrees = 30
PitchDegrees = 10
PanInput = (0,0)
OrderInput = (0,0)
LastOrderSample = (0,0)

AddMappingContext(InteractionContext, 0)
bOwnInteraction = true
AddMappingContext(OrderAContext, 20)
bOwnOrderA = true
bOwnOrderB = false
OrderMode = A

LastResult = OPEN_REQUESTED
ApplyPresentation
AppendTrace(OPEN_REQUESTED + BuildSnapshot)
Accepted = true
```

OPEN_REQUESTED chỉ xác nhận ứng dụng đã gửi cấu hình, chưa chứng minh input chạy đúng.

IA_OpenLab → Triggered gọi OpenLab và ghi Reason khi false. Một lần nhấn O lúc đang Ready phải trả ALREADY_OPEN, không làm RecordCount quay về 0.

### 8.4. Event Tick: arming và chuyển input thành góc trình bày

Tick không được bật/tắt chú thích hoặc tăng RecordCount. Nó chỉ xử lý guard và áp dụng input liên tục:

1. Nếu bEnding hoặc không bLabOpen: return.
2. Nếu Stand hoặc InputSubsystem không hợp lệ: gọi CloseLab với TARGET_UNAVAILABLE, return.
3. Nếu bArming:
   - Nếu AllInteractionKeysReleased=false: return.
   - Nếu true: bArming=false, bAcceptingInput=true, LastResult=ARMED; AppendTrace; return.
4. Nếu không bAcceptingInput: return.
5. Nếu Delta Seconds không dương: không tích phân góc.
6. Tính YawNew=Clamp(YawDegrees + PanInput.X × 45 × DeltaSeconds, −90, 90).
7. Tính PitchNew=Clamp(PitchDegrees + PanInput.Y × 30 × DeltaSeconds, −45, 45).
8. Gán hai giá trị, gọi ApplyPresentation.

Dùng Clamp Float thông thường với miền đã nêu. Không dùng Clamp Angle với wrap khác ý định mà giữ nguyên oracle.

45 và 30 có đơn vị độ/giây với đầu vào độ lớn 1. Chúng không là “độ trên mỗi callback”. Không cộng 45 mỗi lần Triggered rồi kết luận hệ số input đúng khi frame rate đổi.

Ca số học tách khỏi input: với Yaw=30, PanInput.X=1, DeltaSeconds=0,2, bước mới là 39°. Với Pitch=10, PanInput.Y=−1, cùng dt, kết quả là 4°. Đây là phép tính, chưa phải góc đã đo ở PIE.

### 8.5. Hàm CloseLab

Đầu vào Reason String. Đường dọn phải hoạt động cả lúc Arming và Ready.

1. Đặt bAcceptingInput=false **trước mọi lời gọi gỡ context**.
2. Đặt bArming=false, bLabOpen=false.
3. Đặt bHoldPending=false, PanInput=(0,0), OrderInput=(0,0).
4. Nếu InputSubsystem hợp lệ, gỡ từng context mà bOwnInteraction/bOwnOrderA/bOwnOrderB đang nhận trách nhiệm.
5. Đặt ba cờ ownership tương ứng false.
6. OrderMode=None; LastResult=CLOSED kèm Reason.
7. Áp dụng presentation nếu Stand còn hợp lệ; không reset các counter.
8. LastCloseSnapshot=BuildSnapshot, AppendTrace(CLOSED + LastCloseSnapshot).

Không chờ Canceled hay Completed của IA_RecordDetail mới dọn HoldPending. Việc bỏ mapping hoặc kết thúc actor có thể làm chuỗi callback khác ca nhả phím thông thường.

IA_CloseLab → Triggered gọi CloseLab(USER_CLOSE). ControlContext không bị gỡ ở đây, nên O và L vẫn có đường hoạt động. Đóng lặp không tăng session, không tạo thêm context, không xóa bằng chứng của count đã nhận.

Nếu người dùng muốn đóng là xóa progress ngay, đó là chính sách khác. Bài giữ count của phiên vừa đóng để có thể chứng minh không có lệnh trễ tiếp tục ghi.

### 8.6. EndPlay: dọn đúng những gì controller đã thêm

Event EndPlay:

- bEnding=true.
- CloseLab(END_PLAY).
- Nếu InputSubsystem hợp lệ và bOwnControl=true, Remove Mapping Context ControlContext.
- bOwnControl=false; bInitialized=false.
- Bỏ tham chiếu Stand/InputSubsystem sau các thao tác dọn.
- Gọi Parent EndPlay.

Không gọi Clear All Mappings. Không hủy Stand vì controller không tạo nó và không sở hữu vòng đời Actor đó.

Nếu nhiều hệ cùng thêm context này, cần cơ chế phối hợp ownership; bOwn không phải reference counting.

## 9. Nối event cho nhấn, giữ và tổ hợp

### 9.1. Guard chung của các handler tương tác

Mỗi handler có thể thay đổi state hiện vật phải kiểm tra:

```text
bInitialized
AND NOT bEnding
AND bLabOpen
AND bAcceptingInput
AND IsValid(Stand)
AND IsValid(InputSubsystem)
```

Gọi tập điều kiện ấy là CanInteract. Nếu false, không tăng counter nghiệp vụ và không đổi presentation.

Guard là hợp đồng ứng dụng. Nó không thay thử trigger. Việc một callback bị guard chặn trong lúc Arming là bình thường, nhưng nếu nó bị chặn cả khi ca đã Ready thì phải tìm nguyên nhân và chưa thể nhận ca input đạt.

Mỗi action chỉ có một event node trong controller của fixture. Không thêm event trùng trong Stand.

### 9.2. IA_ToggleCaption

Nối chân Triggered:

1. CanInteract? Không thì return.
2. bCaptionVisible = NOT bCaptionVisible.
3. ToggleCount += 1.
4. LastResult=CAPTION_TOGGLED.
5. ApplyPresentation.
6. AppendTrace với ToggleCount và trạng thái caption.

Không nối lệnh toggle vào Tick, Ongoing, Started hoặc Completed.

Nghiệm thu: trong phiên mới, nhấn P rồi giữ đủ lâu để quan sát, ToggleCount vẫn 1. Thả rồi nhấn lại thì thành 2, caption về false. Không ép số giây giữ P thành yêu cầu của Pressed.

### 9.3. IA_RecordDetail: tách đang đánh giá, được kích hoạt và được ghi

Chân Started:

- Nếu CanInteract: bHoldPending=true, LastResult=HOLD_EVALUATING, AppendTrace.
- Không tăng RecordCount.

Chân Ongoing:

- Không thực hiện commit.
- Có thể chỉ giữ bHoldPending=true khi CanInteract và chưa ghi nhận; không in mỗi frame.
- Không cộng DeltaSeconds ở đây để tự xây lại một timer thứ hai.

Chân Triggered:

```text
if NOT CanInteract:
    return

HoldFireCount += 1
bHoldPending = false

if bDetailRecorded:
    LastResult = ALREADY_RECORDED
else:
    bDetailRecorded = true
    RecordCount = 1
    LastResult = DETAIL_RECORDED

ApplyPresentation
AppendTrace(BuildSnapshot)
```

Chân Canceled và Completed:

- bHoldPending=false.
- Không sửa bDetailRecorded và RecordCount.
- Có thể AppendTrace với đúng tên event để khảo sát, nhưng không dùng số terminal event làm oracle duy nhất.

Một lần Canceled sau khi H được thả sớm không phải lỗi sản phẩm. Đó là nhánh input không đủ điều kiện; RecordCount phải giữ 0.

Nếu sau ghi nhận, một terminal event xuất hiện khi H còn đang giữ, không đổi RecordCount về 0 để “đồng bộ UI”. Chính sách bài là ghi nhận đã được chấp nhận; trạng thái đang giữ không phải quyền tồn tại của bản ghi.

### 9.4. IA_AlignExhibit

Chỉ nối Triggered vào lệnh:

1. CanInteract? Không thì return.
2. YawDegrees=0, PitchDegrees=0.
3. AlignCount += 1.
4. LastResult=EXHIBIT_ALIGNED.
5. ApplyPresentation và AppendTrace.

Không tự đọc Is Input Key Down(Left Shift) để thay Chorded Action trong handler này. Điều cần nghiệm thu ở đây là cấu hình trigger đã thể hiện điều kiện phụ thuộc action.

Raw key chỉ xuất hiện trong guard arming đã mô tả. Trộn thêm một cổng Shift trong Align có thể che việc ChordAction đang trỏ sai asset, làm bài thử không kiểm tra đúng điều muốn học.

Không gắn handler tăng AlignCount cho IA_PrecisionMode. Một mình Shift không căn chỉnh.

### 9.5. Chord không tự thực hiện thứ tự thời gian

Ca nền thả hết phím, giữ Shift, nhấn/giữ/thả R rồi thả Shift; kỳ vọng một Align của lần nhấn R ấy.

R đã giữ trước Shift, hai phím xuống cùng frame hoặc context thêm khi đang giữ là ca mở rộng. Nếu đặc tả cần Shift trước R trong một cửa sổ thời gian, phải có state machine/token và đường hủy riêng, không hứa điều đó từ Chord.

## 10. Xử lý trục và thí nghiệm đổi thứ tự

### 10.1. IA_TurnExhibit

Chân Triggered:

- CanInteract? False thì return.
- Đọc Action Value theo Axis2D, không ép sang Bool.
- Break Vector2D, clamp mỗi thành phần về [−1,1] cho miền của fixture.
- Gán PanInput bằng vector ấy.

Completed và Canceled:

- Gán PanInput=(0,0).
- Không sửa Yaw/Pitch đang có.

Khi CloseLab xảy ra, PanInput cũng được reset chủ động. Không dựa duy nhất vào terminal event để mesh ngừng nhận lệnh cũ.

Bài chỉ kỳ vọng dấu trục khi nhấn đơn: Right (1,0), Left (−1,0), Up (0,1), Down (0,−1). Khi nhả, PanInput phải về 0 theo đường dọn phù hợp; góc giữ giá trị đã đạt chứ không bật về gốc.

Việc clamp trong handler là giới hạn đầu vào của ứng dụng, không sửa lỗi modifier sai trục. Nếu Up thành X=1, clamp vẫn giữ sai; phải sửa mapping.

### 10.2. IA_OrderValue

Chân Triggered:

1. CanInteract? False thì return.
2. Đọc vector Axis2D V.
3. OrderInput=V.
4. Nếu V gần 0: không ghi LastOrderSample mới.
5. Nếu V khác sample cũ theo dung sai 0,001, AppendTrace ORDER_SAMPLE với Mode và V.
6. LastOrderSample=V cho sample khác 0.

Completed/Canceled chỉ gán OrderInput=0, **không xóa LastOrderSample**.

Vì vậy sau khi thả U:

- OrderInput=0.
- LastOrderSample vẫn giữ giá trị gần nhất để người thử nhấn L so sánh.

Không nhìn OrderInput=0 sau nhả rồi kết luận Scalar không hoạt động. Hai biến cố ý trả lời hai câu hỏi khác nhau.

### 10.3. Hàm SelectOrderMode

Input NewMode kiểu Name, chỉ chấp nhận A hoặc B.

Các guard:

- bLabOpen, bAcceptingInput, không bEnding, subsystem/stand hợp lệ.
- AllInteractionKeysReleased=true.
- NewMode hợp lệ.
- Nếu đã ở đúng mode: trả true/UNCHANGED, không rebuild không cần thiết.

Thay đổi:

```text
bAcceptingInput = false
bArming = true
PanInput = (0,0)
OrderInput = (0,0)
LastOrderSample = (0,0)
bHoldPending = false

Remove OrderAContext nếu bOwnOrderA
Remove OrderBContext nếu bOwnOrderB
bOwnOrderA = false
bOwnOrderB = false

nếu NewMode=A:
    Add OrderAContext priority 20
    bOwnOrderA = true
nếu NewMode=B:
    Add OrderBContext priority 20
    bOwnOrderB = true

OrderMode = NewMode
LastResult = ORDER_MODE_REQUESTED
AppendTrace
```

IA_SelectOrderA/B Triggered gọi hàm với A/B. Chờ ARMED rồi mới nhấn U. Thử đổi F2 khi U còn giữ phải bị từ chối trước khi gỡ context; fixture không tạo một phép đổi giữa gesture rồi coi đó là ca thứ tự modifier đơn thuần.

Việc Remove/Add không tự chuyển quyền giữ tiến độ. SessionNumber, bDetailRecorded và RecordCount không bị reset khi đổi mode.

### 10.4. Lượng hóa một đầu ra trước khi quan sát hình

Trong mode A, U đơn cho LastOrderSample gần (0;0,75). Trong mode B, gần (0;0,25). Dung sai 0,001 được dùng cho so sánh float ở sample chứ không khẳng định mọi thiết bị analog đều có đầu vào 1.

IA_OrderValue không nối mesh; sample độc lập với DeltaSeconds và clamp góc.

### 10.5. Priority không chữa lỗi ownership

Giữ A/B cùng lúc làm phép thử phụ thuộc phân xử mapping. Fixture yêu cầu đúng một pipeline; sửa ownership thay vì đổi expected theo mapping đang thắng.

## 11. Tích hợp và đi hết một vòng sử dụng

Compile/lưu asset rồi chạy Standalone. Controller phải có Tick bật; map dùng đúng mode; camera không nằm dưới mesh; chỉ một event commit mỗi action. Không gọi OpenLab lần nữa từ Level Blueprint.

Vòng baseline: chờ ARMED → thử P hai gesture → H ngắn rồi hai gesture dài → R đơn rồi Shift/R → từng phím hướng → U trong A → thả phím, F2, ARMED, U trong B → C → O và ARMED cho phiên mới.

Sau đúng hai lần P và hai lần H dài được nhận trong cùng phiên: ToggleCount=2, CaptionVisible=false, HoldFireCount=2, RecordCount=1. Lần H ngắn không cộng vào HoldFireCount. Close giữ số để đọc; Open hợp lệ kế tiếp mới reset. Không gộp dữ liệu hai SessionNumber.

Góc phụ thuộc khoảng giữ, nên nghiệm thu trục và góc ở ca riêng. Các bước trên là hướng dẫn cần thực hiện, chưa có kết quả compile/runtime.

## 12. Ma trận nghiệm thu và hồ sơ bằng chứng

Mỗi ca bắt đầu từ setup được ghi rõ. “Phiên mới” nghĩa OpenLab tạo SessionNumber mới và đã ARMED, không phải chỉ nhấn L.

| Ca | Setup và thao tác | Expected phải đối chiếu | Hiện có |
| --- | --- | --- | --- |
| T01 | Phiên mới, không phím | Count 0; mode A; Ready; góc 30/10 | NOT RUN |
| T02 | P một lần rồi giữ | ToggleCount tăng 1, không đổi liên tục | NOT RUN |
| T03 | Hai lần P có nhả giữa | Count 2; caption trở lại false | NOT RUN |
| T04 | H ngắn, thí dụ khoảng 0,2 giây trong điều kiện ổn định | RecordCount=0, HoldFireCount=0 | NOT RUN |
| T05 | H dài, thí dụ khoảng 1,2 giây, giữ thêm | HoldFireCount=1, RecordCount=1 | NOT RUN |
| T06 | Từ T05, thả H rồi giữ dài lần nữa | HoldFireCount=2, RecordCount=1, ALREADY_RECORDED | NOT RUN |
| T07 | Góc ban đầu, R đơn | AlignCount=0, không reset góc | NOT RUN |
| T08 | Shift trước, một lần nhấn R | AlignCount=1, góc 0/0 | NOT RUN |
| T09 | Từng phím hướng, không chồng | Vector lần lượt đúng dấu; nhả về 0 | NOT RUN |
| T10 | A, U rồi nhả | OrderInput=0; LastOrderSample gần (0;0,75) | NOT RUN |
| T11 | F2 khi phím trung lập, đợi ARMED, U rồi nhả | Mode B, sample gần (0;0,25) | NOT RUN |
| T12 | Giữ U rồi nhấn F1/F2 để đổi sang mode khác | Từ chối trước gỡ context; mode cũ giữ | NOT RUN |
| T13 | H đang đánh giá thì C | Closed, pending false, không commit sau đóng | NOT RUN |
| T14 | Đang xoay bằng phím hướng thì C | PanInput=0, góc không tiếp tục do input cũ | NOT RUN |
| T15 | Giữ H khi O mở lại | Arming cho tới khi thả hết; không nhận bản ghi cũ | NOT RUN |
| T16 | Nhấn O khi đang Ready | ALREADY_OPEN, SessionNumber/count không reset | NOT RUN |
| T17 | Không có Stand hoặc có hai Stand | Dừng setup trước nhận interaction | NOT RUN |
| T18 | Đóng và mở lại bình thường | SessionNumber tăng một; dữ liệu mới đúng mặc định | NOT RUN |

T13 không đòi engine phát đúng một Canceled. Nó đòi cleanup ứng dụng đúng và không có side effect sau khi gate đã đóng.

T15 kiểm tra quyền nhận input qua ranh giới phiên. Nó không nhận “mọi trigger đã reset nội bộ” chỉ từ việc count còn 0.

Với một lượt chạy thật, giữ hồ sơ:

```json
{
  "case": "T10",
  "enginePatchBuild": null,
  "launchModeObserved": null,
  "map": "L_GalleryTriggerLab",
  "modeExpected": "A",
  "input": "U nhấn đơn rồi nhả, sau ARMED",
  "expectedLastOrderSample": [0.0, 0.75],
  "tolerance": 0.001,
  "observedSnapshot": null,
  "status": "NOT RUN",
  "firstDifference": null
}
```

Null là chưa có quan sát, không phải kết quả 0. Khi thử, điền raw log và sự khác biệt đầu tiên; không chép expected sang observed.

Có thể dùng công cụ debug Enhanced Input của editor để kiểm tra context/action đang được áp dụng, nhưng ảnh debug không thay trace nghiệp vụ. Nếu thiếu focus, chạy sai controller hoặc chọn sai map, chưa có ca hợp lệ cho trigger. Giữ lỗi setup riêng với thất bại của thuật toán.

### 12.1. Cổng chứng cứ của đúng bộ Blueprint

Ghi engine patch/build, launch mode, runtime Controller/InputComponent, asset path và SessionNumber của từng lượt. Các cổng dưới đây hiện đều **NOT RUN**. Blueprint compile thành công, một trace giả định hay tính đúng hai vector không thay thế quan sát của các cổng còn lại.

| Cổng | Bằng chứng cần thu trong môi trường thực | Hiện có |
| --- | --- | --- |
| Tích hợp | Compile của ba Blueprint, map đã lưu, mười một IA và bốn IMC đúng bảng, lớp runtime đúng | NOT RUN |
| Nhấn và giữ | T02–T06 với thao tác nhả giữa các gesture; giữ cả HoldFireCount và RecordCount theo phiên | NOT RUN |
| Điều kiện chord | T07/T08 độc lập, đúng action Down và ChordAction; không thêm raw-key guard để che cấu hình sai | NOT RUN |
| Giá trị và thứ tự | T09–T11 có sample trước/sau nhả, A/B độc quyền; tách phép tính trên giấy khỏi sample engine | NOT RUN |
| Đổi chế độ và đóng | T12–T16 với bool/reason, gate, cache và count thực trước/sau; không đòi số terminal event cố định | NOT RUN |
| Lifecycle | T17/T18 và EndPlay, không có listener thứ hai, không dùng instance controller của phiên cũ | NOT RUN |

Compile chưa đạt thì lưu lỗi đầu tiên và dừng trước runtime. Không có focus hoặc thiếu Stand thì chưa tạo ca input hợp lệ; không tăng threshold hoặc sửa expected để làm count trông đúng. Nếu không tạo được khoảng đang giữ trước Close/mở lại, giữ ca tương ứng là chưa thực hiện. Đổi một trigger, modifier hoặc đường graph thì lưu cấu hình mới và chạy lại đúng ca; không ghép log của asset cũ với ảnh cấu hình mới để nhận đạt.

## 13. Quyết định thiết kế và những đánh đổi

| Quyết định | Lý do | Đánh đổi |
| --- | --- | --- |
| Controller nghe, Stand trình bày | Một đường commit | Controller phải ngừng khi mất đích |
| ControlContext sống lâu hơn quầy | Đóng vẫn dùng O/L | Gỡ riêng ở EndPlay |
| A/B độc quyền | Đo một pipeline | Thả phím và arming khi đổi |
| Tách HoldFireCount/RecordCount | Không che callback dư bằng chống trùng | Phải đọc cả hai |
| Arming qua trung lập | Không nhận gesture cũ | Guard gắn với key cố định |
| Giữ snapshot khi đóng | Quan sát được lệnh trễ | Không gộp với phiên mới |

Nếu mất Stand, đóng và dọn, không tự spawn đích thay. Nếu subsystem hết hiệu lực, vẫn dọn state ứng dụng nhưng không báo đã xác nhận gỡ context qua reference ấy. Không gọi lại instance controller đã EndPlay.

Add/Remove không thành transaction được xác nhận chỉ vì có bOwn. Chưa chạy các cổng input thì vẫn NOT RUN.

### 13.1. Bàn giao ca đầu-cuối và các nhánh từ chối

Bộ sản phẩm của ca là mười một Input Action, bốn Mapping Context, ba Blueprint cùng map và các graph mục 6–10, kèm hồ sơ T01–T18. Blueprint là artifact người học phải dựng theo recipe, chưa được sinh hay compile sẵn từ các khối text. Baseline dùng đúng hai gesture P, một H ngắn và hai H dài trong cùng phiên Ready: ToggleCount=2, caption=false, HoldFireCount=2, RecordCount=1. Phải lưu snapshot này **trước** O mở phiên mới; một ảnh sau reset không chứng minh baseline cũ.

Sáu lựa chọn trong bảng trên có các đánh đổi khác nhau: một nơi commit không tự sửa trigger sai; ControlContext còn sống tạo lối mở lại nhưng cần cleanup riêng; A/B độc quyền làm phép tính có thể đối chiếu nhưng không mô phỏng nhiều mapping đồng thời. Hai bộ đếm phơi bày callback dư thay vì che bằng chống trùng. Arming tránh nhận gesture cũ trong phạm vi key cố định, còn snapshot giữ khi đóng hỗ trợ quan sát nhưng không tạo lịch sử bền. Thay một cơ chế phải rà lại oracle liên quan, không chỉ đổi text hiển thị.

**Từ chối trước đổi khác với dọn sau mất ngữ cảnh:** Open khi đang mở trả ALREADY_OPEN trước reset; SelectOrderMode khi U còn giữ từ chối trước Remove/Add, giữ mode hiện hành. Ngược lại, Stand hoặc subsystem hết hiệu lực khi đang hoạt động làm Tick gọi CloseLab: gate và cache phải hạ ngay, dù không còn khả năng xác nhận gỡ context qua subsystem cũ. Không báo rollback, không tự tạo Stand/subsystem để che lỗi setup và không suy từ bOwn=false rằng engine đã hoàn tất rebuild.

Đóng giữa Hold không xóa bản ghi đã nhận nhưng phải vô hiệu phần chờ; mở hợp lệ kế tiếp mới tăng SessionNumber và reset count. Một false của Open, ALREADY_RECORDED của Record và Closed do mất đích là ba kết quả khác nghĩa. Giữ reason cùng snapshot của lời gọi hiện tại; không retry mù để cuối cùng có ảnh giống expected. Những đường này là hợp đồng của recipe, chưa có chứng cứ chúng đã được thực thi trong Unreal.

## 14. Lỗi thường gặp và cách sửa

| Triệu chứng hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa ở fixture |
| --- | --- | --- |
| Caption nhấp nháy khi giữ P | Action chưa có Pressed hoặc commit ở Tick/Triggered lặp | Kiểm tra asset thật và chỉ một event commit |
| H ghi ngay khi nhấn | Dùng Started hoặc thêm explicit Pressed cạnh Hold | Chỉ Hold cho Record; commit tại Triggered |
| H ghi nhiều callback sau ngưỡng | Is One Shot sai hoặc có listener trùng | Xem HoldFireCount, không chỉ RecordCount |
| Thả H sớm vẫn tăng record | Commit ở Canceled/Completed | Hai nhánh terminal chỉ dọn pending |
| Record biến mất khi vẫn giữ H | Hiểu Completed là undo thao tác | Giữ bản ghi đã nhận; tách state đánh giá |
| Shift một lần rồi mọi R sau đều qua | Cờ Shift vĩnh viễn thay action state | Dùng ChordAction đang triggering |
| Chỉ giữ Shift nhưng không chord được | Mode action dùng Pressed nên không duy trì điều kiện như yêu cầu | Dùng Down cho PrecisionMode theo bảng |
| Lên làm quay ngang | Thiếu Swizzle hoặc đọc sai kiểu | Kiểm tra vector trước tích phân |
| Xuống lại thành lên | Negate X đặt sau khi dữ liệu đã sang Y | Negate X trước Swizzle hoặc thiết kế lại trục có chứng cứ |
| A và B cùng cho 0,75 | B chưa đổi thứ tự, có modifier action-level hoặc cả hai context hoạt động | Rà cả asset và ownership, không sửa expected |
| Nhả U rồi thấy 0 và báo lỗi | Đang đọc OrderInput thay sample lưu | So LastOrderSample, giữ nghĩa hai biến |
| Đóng quầy mà mesh còn xoay | PanInput cache chưa reset, đợi terminal event | Reset chủ động trước gỡ context |
| Mở lại khi H đang giữ thì ghi ngoài ý định | Không có cổng nhận gesture mới | Arming, thả phím, đợi ARMED rồi nhấn lại |
| Tính một góc mỗi callback | Không nhân thời gian frame ở bước liên tục | Lưu vector và tích phân trong Tick |
| Đóng quầy làm input hệ khác mất | Gọi Clear All Mappings | Gỡ đúng các context do fixture nhận trách nhiệm |
| O reset count giữa phiên | OpenLab không từ chối ALREADY_OPEN | Guard trước mọi reset |
| Một dòng PASS dù chưa compile | Expected bị biến thành bằng chứng | Giữ NOT RUN và cổng compile/runtime riêng |

Không sửa mọi tầng cùng lúc. Chọn một ca nhỏ, giữ raw snapshot, sửa đúng cấu hình hoặc graph liên quan rồi chạy lại ca đó trong một phiên mới.

## 15. Bài thực hành độc lập

### Bài 1. Tính hai chuỗi modifier

Một key đơn tạo (1,0,0). Scalar là (0,4;0,8;1), Swizzle là YXZ.

1. Tính output của Swizzle rồi Scalar.
2. Tính output của Scalar rồi Swizzle.
3. Giải thích vì sao không thể nhận hai pipeline tương đương từ tên modifier.

Không dùng dữ kiện 0,25/0,75 của ca mẫu thay cho dữ kiện mới.

### Bài 2. Tìm lỗi giữ phím

Một action Bool có hai explicit trigger Pressed và Hold 1 giây. Handler Triggered đặt RecordCount=1. Người viết báo: “Đã thêm Hold nên không thể ghi trước 1 giây”.

Chỉ ra lỗi lập luận, đề xuất cấu hình phù hợp và nêu hai biến cần ghi để phân biệt callback dư với bản ghi trùng.

### Bài 3. Phân loại một trace giả định

Đây là dữ liệu bài tập, không phải log engine đã chạy:

```text
Session 5: ARMED
H: Started
H: Ongoing
H: Canceled
Snapshot: HoldFireCount=0 RecordCount=0
H: Started
H: Triggered
Snapshot: HoldFireCount=1 RecordCount=1
H: Completed
Snapshot: HoldFireCount=1 RecordCount=1
```

Những kết luận nào được hỗ trợ? Có thể kết luận thời điểm Completed là lúc nhả H, hay mọi thiết bị đều đã đạt không? Giải thích.

### Bài 4. Chọn ranh giới context

Một phiên đang Ready, mode A, RecordCount=1. Người dùng thả mọi phím, chọn B, chờ ARMED rồi nhấn U.

Nêu những trường phải đổi, những trường phải giữ và sample dự kiến. Sau đó giải thích vì sao context priority không nên thay đường gỡ A trong fixture này.

### Bài 5. Đóng khi còn chuyển động

PanInput=(1,0), Yaw=44°, phiên đang Ready. CloseLab được gọi.

Nêu thứ tự dọn, giá trị ứng dụng cần có ngay sau hàm và điều không thể suy ra từ việc engine không phát Canceled. Không khẳng định mọi Tick toàn World dừng.

### Bài 6. Yêu cầu tổ hợp có thứ tự

Nhóm sản phẩm đổi yêu cầu: Shift phải đi xuống trước R ít nhất 0,2 giây, R phải đi xuống trong 0,5 giây tiếp theo, mất focus phải hủy chuỗi.

Chỉ ra vì sao cấu hình Chord của bài chưa đủ. Vẽ state machine bằng chữ, chỉ cần trạng thái và điều kiện hủy; không cần viết custom trigger hoặc triển khai hệ input mới.

## 16. Câu hỏi tự kiểm tra

1. Modifier có nên tăng RecordCount không? Vì sao?
2. Triggered của một action không có nghĩa gì về quyền nghiệp vụ của quầy?
3. Vì sao PrecisionMode dùng Down thay vì Pressed?
4. Có hai explicit trigger thì có mặc nhiên phải thỏa cả hai không?
5. Hold One Shot có thay được guard chống ghi trùng qua nhiều gesture không?
6. Vì sao không suy Completed luôn là Key Up?
7. Tại sao CloseLab reset PanInput trước khi trông chờ terminal callback?
8. LastOrderSample khác OrderInput ở điểm nào sau nhả U?
9. bOwnOrderA=true chứng minh điều gì, và không chứng minh điều gì?
10. Một ca T10 đạt có chứng minh T11, packaged build và gamepad đạt không?

## 17. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Pipeline thứ nhất chuyển X=1 sang Y=1 rồi nhân hệ số Y=0,8, nên X=0, Y=0,8, Z=0. Pipeline thứ hai: X=0,4 rồi chuyển sang Y=0,4. Output Axis2D lần lượt (0;0,8) và (0;0,4). Hệ số tác động lên trục khác nhau tại thời điểm nhân, nên thứ tự là một phần của hợp đồng.

**Bài 2.** Hai explicit không tự thành AND. Cạnh Pressed có thể đủ cho nhánh explicit trước khi Hold hoàn thành. Dùng Hold một mình với ngưỡng và One Shot đúng mục tiêu; commit chỉ ở Triggered và sau guard phiên. Ghi HoldFireCount cùng RecordCount để không dùng chống trùng nghiệp vụ che callback dư. Cần chạy ca giữ ngắn và giữ dài, không nhận chỉ từ việc đọc ô cấu hình.

**Bài 3.** Trace giả định cho thấy một gesture bị hủy không ghi, gesture sau có một Triggered và bản ghi vẫn còn sau terminal event. Nó không chứa dữ liệu key-up hay mốc thời gian vật lý, không chứng minh mọi thiết bị. Completed không đủ xác định thời điểm nhả. Đây chỉ là bài đọc trace, không chứng cứ fixture thật đã chạy.

**Bài 4.** OrderMode đổi B, ownership A bỏ/B nhận, OrderInput và sample được dọn rồi sample mới gần (0;0,25). SessionNumber, RecordCount=1 và bDetailRecorded giữ nguyên. Arming/accepting qua cổng chuyển. Giữ cả hai context làm phép thử phụ thuộc phân xử consume/priority thay vì chỉ một pipeline; trái đặc tả dù giá trị tình cờ đúng.

**Bài 5.** Chặn quyền nhận trước, hạ trạng thái mở/arming, reset pending và vector, gỡ từng context có trách nhiệm rồi lưu snapshot. PanInput=0, quầy Closed, góc vẫn 44° nếu không có thao tác khác; counter không tự reset. Không có Canceled không chứng minh cleanup đã thất bại, vì state ứng dụng phải được dọn chủ động. Không suy World ngừng mô phỏng hay Actor khác ngừng Tick.

**Bài 6.** Cần trạng thái Idle → ShiftHeldWaiting → WindowOpen → Accepted, với các đường Hủy về Idle. Lưu mốc hoặc token cho thế hệ; Shift thả sớm, R trước cửa sổ, quá hạn, focus mất hay context đóng đều vô hiệu chuỗi theo đặc tả đã chọn. Chord chỉ diễn đạt phụ thuộc action đang triggering, chưa cung cấp đầy đủ thứ tự và hai khoảng thời gian. Chi tiết R sai có hủy ngay hay không cần chốt thêm, không tự bịa.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không trong thiết kế này. Biến đổi giá trị phải tách khỏi commit, vì quá trình đánh giá input không phải giao dịch gameplay.
2. Nó không nói quầy đang mở, đích hợp lệ hay bản ghi chưa có. CanInteract và chính sách chống trùng vẫn cần.
3. Mode cần duy trì trạng thái đủ điều kiện khi đang giữ; một cạnh nhấn duy nhất không biểu đạt đúng nhu cầu ấy.
4. Không. Phải đọc loại explicit/implicit/blocker và cách phối hợp; thứ tự trong danh sách không tự là chuỗi thao tác.
5. Không. Người dùng có thể thả và tạo gesture mới; RecordCount vẫn cần chính sách một bản ghi mỗi session.
6. Event mô tả chuyển trạng thái đánh giá. Trigger một lần, rebuild hoặc ranh giới input có thể làm cách hiểu theo phím vật lý sai.
7. Cache ứng dụng phải ngừng có hiệu lực dù chuỗi event bị thay đổi khi gỡ mapping hoặc kết thúc actor.
8. OrderInput là input hiện tại, về 0; sample là giá trị khác 0 gần nhất để kiểm tra pipeline.
9. Nó ghi trách nhiệm gỡ sau một yêu cầu thêm của fixture; không xác nhận rebuild, focus, trigger hay quan sát runtime đã đạt.
10. Không. B là pipeline khác, packaged là cấu hình khác, gamepad là thiết bị/mapping khác. Mỗi cổng cần bằng chứng tương ứng.

</details>

## 18. Checklist nghiệm thu

- [ ] Ghi phiên bản engine, launch mode, map và controller class thực.
- [ ] Mở từng action và từng mapping để kiểm tra đúng tầng cấu hình.
- [ ] Xác nhận Hold có ngưỡng cùng One Shot đúng, không thêm Pressed cạnh nó.
- [ ] ChordAction trỏ đúng PrecisionMode; action chế độ dùng Down.
- [ ] Chỉ một listener có quyền commit mỗi lệnh.
- [ ] Tính riêng chuỗi modifier của Down, A và B trước khi thử.
- [ ] Không có hai context Order cùng hoạt động theo sổ ownership của fixture.
- [ ] Sau ARMED mới bắt đầu baseline; không dùng gesture cũ của phiên trước.
- [ ] So cả HoldFireCount và RecordCount qua ít nhất hai gesture.
- [ ] Đóng quầy chủ động reset các vector/pending và chỉ gỡ context mình quản lý.
- [ ] Giữ raw snapshot theo session; không cộng nhiều phiên vào oracle một phiên.
- [ ] Không dùng ảnh camera hoặc một dòng PASS thay kết quả từng cổng.
- [ ] Đánh NOT RUN cho ca chưa thực hiện, kể cả khi source/graph có guard.
- [ ] Chỉ kết luận trong phạm vi bàn phím Standalone đã ghi; mở rộng cần ca riêng.

## 19. Tài liệu tham khảo chính thức

Các link API dưới đây ghim 5.5, hướng dẫn tổng quan ghim 5.6. Chúng giải thích hợp đồng engine, không chứng nhận Blueprint GalleryTriggerLab đã compile hoặc chạy. Mọi tên asset, số liệu, graph, oracle và bài tập của quầy là thiết kế học tập riêng.

1. [Enhanced Input — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6): khái niệm action/context, event đánh giá và phối hợp loại trigger.
2. [Input Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/input-overview-in-unreal-engine): thứ tự tiền xử lý và vị trí modifier trước trigger; trang không ghim phiên bản hiện hiển thị UE 5.9, cần đối chiếu phiên bản project; không coi đó là chứng nhận fixture đã chạy trên 5.9.
3. [UInputTriggerPressed — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerPressed?application_version=5.5): quy tắc một lần vượt ngưỡng.
4. [UInputTriggerHold — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerHold?application_version=5.5): ngưỡng giữ và lựa chọn one-shot.
5. [UInputTriggerDown — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerDown?application_version=5.5): điều kiện duy trì theo actuation.
6. [UInputTriggerChordAction — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerChordAction?application_version=5.5): action phụ thuộc và loại implicit.
7. [UInputModifierSwizzleAxis — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierSwizzleAxis?application_version=5.5): đổi vị trí trục.
8. [UInputModifierNegate — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierNegate?application_version=5.5): đảo dấu theo trục.
9. [UInputModifierScalar — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierScalar?application_version=5.5): hệ số từng trục.
10. [AddMappingContext — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5): thêm context, priority và phạm vi consume.

