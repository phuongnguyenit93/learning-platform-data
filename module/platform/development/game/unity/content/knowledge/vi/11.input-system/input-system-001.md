# Thiết kế input action và tách hành động khỏi thiết bị vật lý trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một game có thể được chơi bằng bàn phím, tay cầm hoặc màn hình cảm ứng. Nếu script điều khiển nhân vật phụ thuộc trực tiếp vào phím `W` hay nút `A`, việc hỗ trợ thiết bị mới, đổi phím hoặc xây menu sẽ trở nên khó bảo trì.

Bài học thuộc chương **Nhập liệu** này giải thích cách sử dụng **Unity Input System** theo hướng dựa trên **Input Actions**: trò chơi quan tâm người chơi muốn *Di chuyển*, *Nhảy*, *Tương tác* hay *Tạm dừng*, còn hệ input chuyển tín hiệu từ từng thiết bị thành các hành động đó.

Sau bài học, bạn có thể:

1. Phân biệt **thiết bị vật lý**, **control**, **binding**, **input action**, **action map** và **lệnh gameplay**.
2. Tạo asset `.inputactions`, định nghĩa các action `Move`, `Look`, `Jump`, `Pause` và cấu hình keyboard/gamepad.
3. Chọn action type `Button`, `Value`, `Pass Through`; hiểu `started`, `performed`, `canceled`, interactions và processors.
4. Dùng `PlayerInput` để đọc ý định điều khiển, không hard-code phím trong bộ phận di chuyển hoặc chiến đấu.
5. Chuyển action map giữa gameplay và UI, quản lý subscribe/unsubscribe đúng vòng đời `MonoBehaviour`.
6. Thiết kế kiểm thử trên nhiều thiết bị, giải quyết lỗi input lặp, input không nhận, drift, UI không hoạt động và khác biệt giữa Editor với player.

## 1. Tại sao không nên gắn hành vi với phím bấm?

Cách điều khiển trực tiếp kiểu cũ thường gắn code với thiết bị:

```csharp
// Ví dụ Legacy Input Manager: minh họa cách phụ thuộc trực tiếp phím.
// Chỉ chạy khi dự án cho phép Legacy Input.
if (UnityEngine.Input.GetKeyDown(KeyCode.Space))
{
    // Nhảy
}
```

Nếu muốn người chơi nhảy bằng nút dưới của gamepad, nút cảm ứng hoặc phím đã remap, logic này phải được sửa hoặc phải thêm nhiều nhánh kiểm tra. Một script khác có thể kiểm tra cùng nút và gây xử lý trùng.

Kiến trúc dùng Input Actions thay đổi chiều phụ thuộc:

```mermaid
flowchart LR
    K["Keyboard: Space"]
    G["Gamepad: buttonSouth"]
    T["Touch: nút ảo"]
    K --> B["Bindings + Interactions"]
    G --> B
    T --> B
    B --> A["Action: Jump"]
    A --> R["Input adapter / command reader"]
    R --> M["Player motor: thực hiện nhảy"]
```

**Gameplay không cần biết nút nào được ấn**; nó chỉ nhận yêu cầu `Jump`. Khi thay binding, phần điều khiển nhân vật không cần đổi.

| Cách tư duy | Câu hỏi sai phạm vi | Câu hỏi đúng phạm vi |
| --- | --- | --- |
| Input | “Có phải phím Space đang down không?” | “Hành động Jump vừa được kích hoạt chưa?” |
| Gameplay | “Gamepad buttonSouth được bấm?” | “Nhân vật có được phép nhảy lúc này không?” |
| UI | “Escape đã được ấn?” | “Người chơi muốn Pause hay Cancel trong ngữ cảnh hiện tại?” |
| Cài đặt | “Nút A cố định là tương tác” | “Binding Interact của người chơi đang là control nào?” |

**Input action không tự thực hiện gameplay.** Nó chỉ phát tín hiệu hoặc cung cấp giá trị. Các điều kiện như đang trên mặt đất, thiếu năng lượng, đang trong menu hay vũ khí hồi chiêu vẫn thuộc logic gameplay.

## 2. Lựa chọn hệ input và chuẩn bị dự án

Unity có **Legacy Input Manager** và **Input System package** mới hơn. Bài này dùng **Input System package** với các namespace `UnityEngine.InputSystem`. Một số dự án dùng cả hai trong quá trình chuyển đổi, nhưng cần phân biệt cấu hình của chúng.

### Chuẩn bị trong Editor

1. Mở **Window > Package Manager**, tìm và cài package **Input System** nếu dự án chưa có. Tên menu và số phiên bản package có thể khác theo phiên bản Unity Editor.
2. Kiểm tra **Edit > Project Settings > Player > Other Settings > Active Input Handling** (hoặc mục tương ứng theo phiên bản Unity). Chọn **Input System Package (New)** hoặc **Both** nếu cần giữ mã legacy trong giai đoạn chuyển đổi.
3. Khi Unity yêu cầu khởi động lại Editor để áp dụng, hãy làm theo hướng dẫn và kiểm tra Console sau khi quay lại.
4. Nếu scene có UI bằng `EventSystem`, kiểm tra module nhận sự kiện. Với Input System, thông thường dùng **Input System UI Input Module** thay vì chỉ để module legacy nhận input.
5. Nếu mã C# báo không tìm thấy `UnityEngine.InputSystem`, kiểm tra package, biên dịch assembly definition (nếu có) và trạng thái Console, thay vì thêm một script nhập liệu khác để né lỗi.

**Không tự suy luận** rằng mọi Unity version đều có Input System package cài sẵn hoặc cùng menu UI. Hãy ghi lại Unity Editor version và phiên bản package của project khi thực hành.

### Input System không phải “chỉ đổi tên API”

Legacy input thường đọc trực tiếp theo tên trục hoặc phím; Input System cung cấp khái niệm **Actions, Bindings, Action Maps, Devices, Control Schemes, Interactions và Processors**. Bạn có thể dùng polling hoặc callback, nhưng cách tổ chức phù hợp nên được thiết kế theo *ý định* của người chơi.

## 3. Các khối xây dựng của một Input Action

Một luồng input có các lớp:

```text
Thiết bị vật lý
  ├── Keyboard / Mouse
  ├── Gamepad
  ├── Touchscreen
  └── Thiết bị khác
          ↓
Control: /space, /leftStick, /delta, ...
          ↓
Binding: định tuyến control hoặc composite tới action
          ↓
Processor (tùy chọn): xử lý giá trị, deadzone, invert...
Interaction (tùy chọn): nhận diện press, tap, hold...
          ↓
InputAction: Move, Jump, Pause, Look...
          ↓
Input adapter: chuyển sang trạng thái/lệnh game
          ↓
Gameplay / UI: di chuyển, nhảy, mở menu, chọn mục
```

### Định nghĩa và ví dụ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Device** | Thiết bị hệ điều hành/Input System nhận diện | Keyboard, Mouse, Gamepad |
| **Control** | Một tín hiệu/phần tử của thiết bị | `<Keyboard>/space`, `<Gamepad>/leftStick` |
| **Binding** | Liên kết control hoặc đường dẫn control vào action | Space và buttonSouth cùng trỏ tới `Jump` |
| **Composite** | Tạo một giá trị từ nhiều control | W/A/S/D thành `Vector2` |
| **Input Action** | Ý định hoặc giá trị ở mức gameplay | `Move`, `Jump`, `Look` |
| **Action Map** | Nhóm actions dùng trong một ngữ cảnh | `Gameplay`, `UI` |
| **Control Scheme** | Tập thiết bị/binding group được thiết kế cho kiểu điều khiển | `Keyboard&Mouse`, `Gamepad` |
| **Interaction** | Định nghĩa cách một tín hiệu kích hoạt action | Press, Tap, Hold |
| **Processor** | Biến đổi giá trị đầu vào | Deadzone, Invert, Normalize |
| **PlayerInput** | Component hỗ trợ action asset, thiết bị của player, map và thông báo input | Một nhân vật/người chơi dùng một bộ actions |

Trong chuỗi trên, control path là **đường dẫn logic tới control** theo quy tắc của Input System, không phải đường dẫn tệp hệ điều hành.

Ví dụ `<Gamepad>/buttonSouth` có nghĩa là **nút ở vị trí phía dưới trong cụm nút mặt**. Ký hiệu trên tay cầm khác nhau theo nhà sản xuất; không nên viết gameplay dựa vào chữ hiển thị “A” hay “Cross” rồi giả định mọi máy giống nhau.

## 4. Chọn Button, Value hay Pass Through

**Action Type** ảnh hưởng đến cách Input System xử lý giá trị và sự kiện:

| Action type | Phù hợp với | Ví dụ | Chú ý |
| --- | --- | --- | --- |
| **Button** | Hành động bật/tắt theo ngưỡng hoặc tương tác nút | `Jump`, `Interact`, `Pause` | `performed` thường phù hợp cho một lần nhấn theo interaction đã chọn |
| **Value** | Giá trị liên tục với một control có ý nghĩa tại thời điểm hiện tại | `Move: Vector2`, `Aim: Vector2` | Có thể đọc `ReadValue<T>()` mỗi frame; phát phase khi giá trị thay đổi |
| **Pass Through** | Dòng input từ binding cần chuyển tiếp mà ít phân xử nguồn | `Look` hoặc một số UI actions | Có hành vi phase khác Value; thường phát `performed` khi có giá trị đầu vào, không nên mặc định có chuỗi started/canceled như Button |

Ví dụ:

- `Move` là **Value / Vector2**: trên keyboard, composite W/A/S/D tạo hướng; trên gamepad, left stick tạo vector trong khoảng gần `[-1,1]` mỗi trục.
- `Jump` là **Button**: Space và buttonSouth cùng kích hoạt một ý định.
- `Look` có thể dùng **Value** hoặc **Pass Through / Vector2** tùy thiết kế: mouse delta và gamepad stick có đơn vị/nhịp cập nhật khác nhau, nên không thể áp dụng chung một hằng số độ nhạy mà không nghĩ đến cách xử lý.
- `Pause` là **Button**: Escape và gamepad Start/Menu được map tới cùng action nếu phù hợp nền tảng.

### Value đọc mỗi frame, Button nhận sự kiện

Với di chuyển, game cần biết hướng **liên tục**, nên thường đọc action value trong `Update` hoặc tích hợp vào hệ vận động thích hợp.

Với nhảy, game cần biết có **một yêu cầu mới**. Nếu gọi `Jump` liên tục khi người chơi giữ nút, có thể nhảy nhiều lần ngoài ý muốn. Một cách tổ chức tốt là nhận `performed` rồi **xếp một lệnh nhảy** để gameplay xử lý đúng một lần, có thể thêm input buffering/coyote time về sau.

**Không chọn Pass Through chỉ vì muốn “nhận nhiều thiết bị”.** Cả Button và Value đều có thể có nhiều bindings. Pass Through là một lựa chọn về cách action xử lý các giá trị/control, không phải công tắc bật đa nền tảng.

## 5. Tạo asset `GameControls.inputactions` từ đầu

### 5.1. Tạo asset

Trong cửa sổ Project, tạo **Input Actions** asset (thường bằng **Assets > Create > Input Actions**), đặt tên `GameControls.inputactions` và mở bằng Input Actions editor. Giao diện các danh sách Maps/Actions/Bindings có thể khác theo phiên bản package.

Tạo **action map `Gameplay`**, rồi khai báo:

| Action | Action Type / Control Type | Binding keyboard/mouse | Binding gamepad |
| --- | --- | --- | --- |
| `Move` | Value / Vector2 | Composite `2D Vector` từ W/A/S/D; có thể thêm một composite Arrow Keys | `<Gamepad>/leftStick` |
| `Look` | Pass Through / Vector2 (ví dụ) | `<Mouse>/delta` | `<Gamepad>/rightStick` |
| `Jump` | Button | `<Keyboard>/space` | `<Gamepad>/buttonSouth` |
| `Interact` | Button | `<Keyboard>/e` | `<Gamepad>/buttonWest` |
| `Pause` | Button | `<Keyboard>/escape` | `<Gamepad>/start` nếu tay cầm/thiết bị hỗ trợ |

Tạo thêm **action map `UI`**:

| Action | Kiểu gợi ý | Binding gợi ý | Mục đích |
| --- | --- | --- | --- |
| `Navigate` | Value / Vector2 | Arrow Keys composite, gamepad dpad hoặc leftStick | Chuyển mục UI |
| `Submit` | Button | Enter, gamepad buttonSouth | Xác nhận lựa chọn |
| `Cancel` | Button | Escape, gamepad buttonEast hoặc Start tùy UX | Đóng menu hoặc trở lại |
| `Point` | Pass Through / Vector2 | Mouse position, pointer phù hợp | Định vị con trỏ UI |
| `Click` | Pass Through / Button | Mouse left button, touch press theo thiết kế | Kích hoạt UI bằng pointer |

Danh sách `UI` là **thiết kế hướng dẫn**: để UI hoạt động, các action references/những action được module UI yêu cầu phải được nối đúng với **Input System UI Input Module**. Không phải cứ đặt tên `Point`/`Click` là `EventSystem` sẽ tự tìm ra chúng. Nếu dùng UI Toolkit hoặc hệ UI khác, cách kết nối input có thể khác.

### 5.2. Tạo composite W/A/S/D

Trong action `Gameplay/Move`:

1. Thêm binding kiểu **2D Vector composite**.
2. Gán `Up` = `<Keyboard>/w`, `Down` = `<Keyboard>/s`, `Left` = `<Keyboard>/a`, `Right` = `<Keyboard>/d`.
3. Thêm một binding trực tiếp `<Gamepad>/leftStick` vào **cùng action Move**.
4. Nếu muốn hỗ trợ Arrow Keys, thêm composite thứ hai hoặc thiết kế đường binding tương ứng.
5. Chọn chế độ xử lý composite thích hợp (ví dụ chế độ digital normalized nếu muốn đường chéo keyboard có độ dài không vượt 1). Trong motor cũng có thể clamp magnitude để bảo đảm nhất quán.

Với keyboard W+D, vector kỳ vọng hướng chéo phải **không khiến nhân vật chạy nhanh hơn** chỉ vì cộng hai trục. Nếu nhận vector (1,1), chuẩn hóa/clamp về độ dài tối đa 1 trong tầng gameplay hoặc cấu hình composite.

### 5.3. Tách action map theo ngữ cảnh

`Gameplay` chứa hành động chiến đấu/di chuyển. `UI` chứa điều hướng menu. Khi mở pause menu, chuyển sang `UI`; khi quay lại gameplay, trở về `Gameplay`. Như vậy, Enter/Space hoặc nút gamepad không vô tình làm nhân vật nhảy và đồng thời bấm nút menu.

Các action maps **không tự loại trừ nhau trong mọi cách sử dụng**: nếu code chủ động enable cả hai, chúng vẫn có thể phát input. `PlayerInput.SwitchCurrentActionMap` là cách đơn giản để chỉ quản lý current map của player trong ví dụ; còn hệ UI/Input System UI Input Module có thể có bộ actions riêng cần cấu hình phù hợp.

## 6. Binding, control scheme và rebind

### Một action có thể có nhiều binding

`Jump` có thể nhận:

```text
Gameplay/Jump
├── <Keyboard>/space
├── <Gamepad>/buttonSouth
└── [Nút ảo trên màn hình cảm ứng]
```

Khi người chơi dùng thiết bị khác, bộ phận gameplay vẫn nhận cùng một lệnh **Jump**. Bạn không cần tạo `JumpKeyboard` và `JumpGamepad` làm hai action riêng trừ khi thiết kế game thực sự khác nhau theo thiết bị.

### Control scheme mô tả một kiểu bộ thiết bị

Ví dụ:

- `Keyboard&Mouse`: yêu cầu Keyboard, Mouse có thể là thành phần tùy chọn hoặc yêu cầu tùy gameplay.
- `Gamepad`: yêu cầu Gamepad.
- `Touch`: dùng Touchscreen và UI/on-screen controls nếu dự án hỗ trợ.

Control scheme giúp tổ chức **binding groups**, pairing thiết bị và UI gợi ý nút. Với một người chơi, `PlayerInput` có thể tự quản lý scheme phù hợp theo thiết bị; với local multiplayer, phải quản lý pairing chính xác để input của người chơi A không điều khiển người chơi B.

**Quan trọng:** control scheme không tự tạo nút ảo cho mobile. Nếu muốn nút trên màn hình, cần xây UI và/hoặc sử dụng các thành phần on-screen controls của Input System, đặt đường control thích hợp.

### Đổi binding (interactive rebinding)

Trong game có phần Settings, người chơi thường muốn đổi `Jump` từ Space sang J. Input System hỗ trợ **interactive rebinding**, nhưng trước khi triển khai phải xác định:

1. Rebind áp dụng cho **action và binding cụ thể** của control scheme nào?
2. Có chặn control nguy hiểm (ví dụ nút hệ điều hành) và xử lý xung đột với Pause/UI hay không?
3. Có cơ chế **Cancel**, **Reset to Defaults** và hiển thị binding hiện tại không?
4. Khi rebind xong, hệ thống lưu **binding overrides** ở đâu và nạp lại lúc khởi động thế nào?
5. UI gợi ý phím cần đọc **display string của binding**, không hard-code chữ “Space”.

Ví dụ API (minh họa, không phải hệ thống Settings hoàn chỉnh):

```csharp
// Giả sử jumpAction là InputAction đã lấy từ bộ actions của player.
// Ví dụ chỉ cho thấy điểm khởi đầu của một interactive rebind.
jumpAction.PerformInteractiveRebinding()
    .WithControlsExcluding("<Mouse>/position")
    .OnComplete(operation =>
    {
        operation.Dispose();
        // Tại đây cập nhật UI và lưu binding overrides nếu cần.
    })
    .OnCancel(operation =>
    {
        operation.Dispose();
    })
    .Start();
```

Đoạn trên còn thiếu cơ chế chọn đúng binding index, vô hiệu hóa action trong lúc rebind nếu cần, quản lý vòng đời operation, kiểm tra xung đột và ghi/đọc overrides. Trong một màn Settings thực, phải hoàn thiện các bước này; không nên copy rồi coi đó là chức năng rebind production.

## 7. Interaction, processor và các phase của action

### 7.1. `started`, `performed`, `canceled`

Input action có các phase mô tả tiến trình đánh giá input:

| Phase | Ý nghĩa khái quát | Khi nào hữu ích |
| --- | --- | --- |
| `Waiting` | Chưa có interaction đang kích hoạt, action sẵn sàng nhận input | Kiểm tra trạng thái |
| `Started` | Interaction/action bắt đầu nhận một đầu vào có ý nghĩa | Bắt đầu nạp lực, hiển thị trạng thái giữ nút |
| `Performed` | Điều kiện của action/interaction được đáp ứng | Nhảy, bắn, xác nhận UI, cập nhật một giá trị |
| `Canceled` | Interaction bị hủy hoặc đầu vào quay về trạng thái không còn phù hợp | Hủy sạc lực, kết thúc giữ, đưa trạng thái về mặc định |
| `Disabled` | Action chưa được enable | Không xử lý input của action đó |

Đừng giả định **mọi action luôn đi theo đúng chuỗi Started → Performed → Canceled một lần**. `Button`, `Value` và `Pass Through` có hành vi phase khác nhau; tương tác như Tap/Hold cũng làm thay đổi thời điểm `performed`. Hãy quan sát thực tế bằng Input Debugger và log.

### 7.2. Interaction

| Interaction | Mô tả | Ví dụ gameplay |
| --- | --- | --- |
| Press | Phát hành động khi đạt ngưỡng nhấn, nhả hoặc cả hai theo cấu hình | Nhảy khi bắt đầu nhấn |
| Tap | Nhấn/nhả trong thời gian quy định | Né nhanh |
| Hold | Giữ đủ thời gian | Sạc lực hoặc tương tác lâu |
| Slow Tap / Multi Tap | Phân biệt nhấn dài/nhấn nhiều lần theo quy tắc | Kỹ năng cần thao tác đặc biệt |

Đối với một nút Jump thông thường, có thể bắt đầu với `Button` và ngưỡng Press mặc định, chỉ dùng Tap/Hold nếu gameplay đòi hỏi. Khi chuyển sang Hold, `performed` có thể xuất hiện **sau thời gian giữ**, không còn là thời điểm bắt đầu nhấn.

**Ví dụ nạp lực:** `started` bắt đầu hiệu ứng nạp, `performed` sau Hold đủ lâu kích hoạt kỹ năng, `canceled` hủy hiệu ứng nếu thả sớm. Nhưng logic cần xử lý từng interaction cụ thể, không chỉ đọc phase mà bỏ qua cấu hình.

### 7.3. Processor

Processor biến đổi **giá trị** nhận từ control, ví dụ:

- `Stick Deadzone`: loại bỏ rung nhẹ quanh tâm của analog stick.
- `Invert`: đảo chiều trục thích hợp.
- `Normalize` hoặc `Scale`: thay đổi độ dài/hệ số của vector.
- `Clamp`: giới hạn giá trị trong khoảng phù hợp.

**Deadzone là vấn đề chất lượng input**, không phải lệnh dừng gameplay. Nếu gamepad lệch nhẹ, tăng deadzone hợp lý có thể chặn nhân vật tự đi; đặt deadzone quá cao sẽ làm mất độ nhạy ở những chuyển động nhỏ.

### 7.4. Mouse delta và stick không cùng đơn vị

Cả `<Mouse>/delta` và `<Gamepad>/rightStick` có thể trả về `Vector2`, nhưng ý nghĩa khác nhau:

- Mouse delta phản ánh **thay đổi vị trí pointer** trong một khoảng cập nhật.
- Stick phản ánh **độ nghiêng/độ lệch điều khiển** tại thời điểm đang đọc.

Khi điều khiển camera, thường phải có nhánh chuyển đổi độ nhạy/đơn vị ở tầng adapter hoặc processor thiết kế riêng cho từng nguồn. Không mặc định cùng công thức `look * sensitivity * Time.deltaTime` phù hợp cả mouse và gamepad; deltaTime thường có vai trò khác trong hai loại tín hiệu.

## 8. `PlayerInput` và vòng đời của Input Actions

`PlayerInput` là component hữu ích khi gắn input với một nhân vật/người chơi. Nó liên kết input action asset, **default action map**, thiết bị/scheme và cơ chế thông báo input.

### Thiết lập `PlayerInput`

1. Tạo GameObject `Player` trong scene.
2. Gắn component **Player Input** (sau khi package đã được cài).
3. Gán asset `GameControls.inputactions` vào field **Actions**.
4. Đặt **Default Action Map = Gameplay**.
5. Đối với ví dụ code ở mục 9, đặt **Behavior/Notification Behavior = Invoke C Sharp Events** để có thể nhận `PlayerInput.onActionTriggered` bằng C#.
6. Nếu game dùng UI, cấu hình riêng `EventSystem` và **Input System UI Input Module** để điều hướng/click không bị mất.
7. Với nhiều `PlayerInput`, dùng bộ actions thuộc **đúng instance** của người chơi; không tùy tiện đọc singleton keyboard/gamepad toàn cục.

Trong ví dụ dưới đây, adapter đọc `playerInput.actions` để lấy action tương ứng với **player hiện tại**. Điều này quan trọng vì `PlayerInput` có thể dùng các bản action asset được quản lý riêng theo người chơi, nhất là trong local multiplayer. Tránh thao tác enable/disable một InputActionAsset gốc dùng chung từ nhiều component khi không xác định ai sở hữu vòng đời action.

### Enable/Disable và event subscription

Nếu dùng input action thủ công, action hoặc map cần được **Enable()** trước khi nhận input và **Disable()** khi owner không còn dùng. Khi đã dùng `PlayerInput`, component này quản lý action map hiện hành theo vòng đời của nó; không nên đồng thời tạo nhiều lớp tự enable/disable cùng action một cách mâu thuẫn.

Nếu đăng ký callback bằng `+=`, cần **hủy đăng ký tương ứng `-=`** khi component bị vô hiệu hóa/hủy theo thiết kế. Đăng ký nhiều lần mà quên hủy có thể khiến một nút nhảy tạo hai lần hành động sau khi đổi scene, disable/enable hoặc tái sử dụng prefab qua object pool.

**Lưu ý về `InputAction.CallbackContext`:** chỉ đọc các giá trị cần thiết bên trong callback. Không giữ nguyên `CallbackContext` để dùng ở frame sau vì dữ liệu sự kiện có vòng đời giới hạn; nếu cần dùng sau, sao chép giá trị đơn giản hoặc đặt một cờ/buffer lệnh.

## 9. Ví dụ hoàn chỉnh: Input adapter tách khỏi Player Motor

Ta xây hai component:

- `PlayerCommandReader`: đọc những action `Gameplay/Move`, `Gameplay/Jump`, `Gameplay/Pause` và `UI/Cancel`; xuất **giá trị/lệnh** cho các hệ khác.
- `PlayerCharacterMotor`: nhận yêu cầu di chuyển/nhảy từ reader rồi điều khiển `CharacterController`, **không biết thiết bị hay phím nào đã tạo yêu cầu**.

Sơ đồ phụ thuộc:

```mermaid
flowchart TD
    Asset["GameControls.inputactions"]
    Asset --> PI["PlayerInput"]
    PI --> Adapter["PlayerCommandReader"]
    Adapter --> Motor["PlayerCharacterMotor"]
    Motor --> CC["CharacterController / Transform"]
    Adapter --> Pause["Pause menu controller"]
    UI["Input System UI Input Module"] --> Buttons["UI Button / EventSystem"]
```

### 9.1. Tạo `PlayerCommandReader.cs`

Đoạn mã dùng `PlayerInput.onActionTriggered`, vì vậy cần đặt **Notification Behavior = Invoke C Sharp Events** trong PlayerInput như đã hướng dẫn.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
public sealed class PlayerCommandReader : MonoBehaviour
{
    private PlayerInput playerInput;

    private InputAction moveAction;
    private InputAction jumpAction;
    private InputAction pauseAction;
    private InputAction cancelAction;

    private bool jumpQueued;
    private bool pauseToggleQueued;

    public Vector2 Move
    {
        get
        {
            if (moveAction == null || !moveAction.enabled)
                return Vector2.zero;

            return moveAction.ReadValue<Vector2>();
        }
    }

    private void Awake()
    {
        playerInput = GetComponent<PlayerInput>();
    }

    private void Start()
    {
        if (playerInput.actions == null)
        {
            Debug.LogError("PlayerInput has no Actions asset.", this);
            enabled = false;
            return;
        }

        InputActionMap gameplay =
            playerInput.actions.FindActionMap("Gameplay", false);
        InputActionMap ui =
            playerInput.actions.FindActionMap("UI", false);

        if (gameplay == null || ui == null)
        {
            Debug.LogError("Missing Gameplay or UI action map.", this);
            enabled = false;
            return;
        }

        moveAction = gameplay.FindAction("Move", false);
        jumpAction = gameplay.FindAction("Jump", false);
        pauseAction = gameplay.FindAction("Pause", false);
        cancelAction = ui.FindAction("Cancel", false);

        if (moveAction == null || jumpAction == null ||
            pauseAction == null || cancelAction == null)
        {
            Debug.LogError("An expected input action is missing.", this);
            enabled = false;
        }
    }

    private void OnEnable()
    {
        playerInput.onActionTriggered += HandleAction;
    }

    private void OnDisable()
    {
        if (playerInput != null)
            playerInput.onActionTriggered -= HandleAction;

        jumpQueued = false;
        pauseToggleQueued = false;
    }

    private void HandleAction(InputAction.CallbackContext context)
    {
        if (context.phase != InputActionPhase.Performed)
            return;

        if (context.action == jumpAction)
        {
            jumpQueued = true;
        }
        else if (context.action == pauseAction ||
                 context.action == cancelAction)
        {
            pauseToggleQueued = true;
        }
    }

    public bool ConsumeJump()
    {
        bool result = jumpQueued;
        jumpQueued = false;
        return result;
    }

    public bool ConsumePauseToggle()
    {
        bool result = pauseToggleQueued;
        pauseToggleQueued = false;
        return result;
    }

    public void SwitchToMenu(bool menuOpen)
    {
        if (playerInput == null || playerInput.actions == null)
            return;

        playerInput.SwitchCurrentActionMap(
            menuOpen ? "UI" : "Gameplay");

        jumpQueued = false;
        pauseToggleQueued = false;
    }
}
```

**Giải thích chi tiết:**

1. `PlayerInput` nhận input và dispatch action; `PlayerCommandReader` không gọi `Keyboard.current.spaceKey` hoặc `Gamepad.current.buttonSouth`.
2. `Move` đọc `Gameplay/Move` liên tục. Khi map Gameplay bị tắt để mở menu, `moveAction.enabled` không còn và reader trả `Vector2.zero`.
3. `Jump` là một yêu cầu nhảy. Callback chỉ đặt cờ `jumpQueued`; gameplay sẽ tiêu thụ qua `ConsumeJump()`. Đây là bước đệm đơn giản để không giữ `CallbackContext` qua frame.
4. `Pause` hoặc `UI/Cancel` đều sinh yêu cầu **đổi trạng thái menu**, nhưng chỉ action map tương ứng đang hoạt động theo flow ở mục 10.
5. `OnEnable/OnDisable` đăng ký và hủy đăng ký event đối xứng. Nhờ vậy, component không bị gọi lặp callback sau nhiều lần enable.
6. `Start` lấy actions từ `playerInput.actions` khi `PlayerInput` đã vào vòng đời hoạt động. Ví dụ giả định một PlayerInput hợp lệ, bật cùng GameObject và Default Action Map là Gameplay; không dùng cách cache này cho code khởi tạo đặc biệt trước khi PlayerInput sẵn sàng.
7. Ví dụ xếp cờ Boolean, nghĩa là hai lần bấm Jump giữa hai lần `ConsumeJump` có thể được gộp thành một. Với trò chơi cần đếm chính xác thao tác nhanh, hãy dùng bộ đếm hoặc hàng đợi lệnh có timestamp và giới hạn phù hợp.

### 9.2. Tạo `PlayerCharacterMotor.cs`

Ví dụ sử dụng `CharacterController` để minh họa di chuyển và nhảy. Đây không phải thiết kế vật lý Rigidbody; nếu game dùng Rigidbody, chuyển việc tiêu thụ lệnh sang bước cập nhật vật lý phù hợp và có cơ chế buffer input.

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
[RequireComponent(typeof(PlayerCommandReader))]
public sealed class PlayerCharacterMotor : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 5f;
    [SerializeField, Min(0f)] private float jumpHeight = 1.5f;
    [SerializeField] private float gravity = -20f;

    private CharacterController controller;
    private PlayerCommandReader commands;
    private float verticalSpeed;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
        commands = GetComponent<PlayerCommandReader>();
    }

    private void Update()
    {
        if (commands == null || !commands.enabled ||
            Time.timeScale <= 0f)
            return;

        Vector2 input = Vector2.ClampMagnitude(commands.Move, 1f);

        Vector3 planar =
            transform.right * input.x +
            transform.forward * input.y;

        if (controller.isGrounded && verticalSpeed < 0f)
            verticalSpeed = -2f;

        bool wantsJump = commands.ConsumeJump();

        if (wantsJump && controller.isGrounded &&
            gravity < 0f && jumpHeight > 0f)
        {
            verticalSpeed = Mathf.Sqrt(
                jumpHeight * -2f * gravity);
        }

        verticalSpeed += gravity * Time.deltaTime;

        Vector3 velocity =
            planar * moveSpeed +
            Vector3.up * verticalSpeed;

        controller.Move(velocity * Time.deltaTime);
    }
}
```

**Ý nghĩa phần tách lớp:**

- Motor chỉ nhìn thấy `Vector2 Move` và cờ `ConsumeJump()`, không đọc phím.
- `Vector2.ClampMagnitude` ngăn chạy chéo nhanh hơn do cộng hai trục.
- `CharacterController.isGrounded` phản ánh trạng thái va chạm từ bước `Move` trước. Logic nhảy minh họa đơn giản, chưa có **coyote time, jump buffering, dốc, platform di động, camera-relative movement** hay collision edge cases.
- Khi menu mở, `Time.timeScale = 0` trong ví dụ tiếp theo; motor bỏ qua xử lý di chuyển.
- Với game góc nhìn thứ ba, motor thường nhận hướng theo camera thay vì `transform.forward/right`; đó là tầng điều khiển chuyển động, **không phải lý do để đổi binding input**.

Bạn có thể thay `PlayerCharacterMotor` bằng một motor dùng Rigidbody hoặc NavMesh mà vẫn giữ cùng interface lệnh từ input reader.

## 10. Chuyển Gameplay ↔ UI khi mở Pause Menu

Chúng ta muốn:

- Đang chơi: `Gameplay` active, `Move` và `Jump` hoạt động, `Pause` mở menu.
- Menu đang mở: `UI` active, input di chuyển/nhảy không điều khiển nhân vật; `Cancel` đóng menu.
- Khi đóng menu: trở lại `Gameplay`, không còn lệnh Jump/Pause bị giữ từ lúc chuyển map.

### Một Pause Menu controller đơn giản

Tạo `SimplePauseMenu.cs`, gắn cùng GameObject với `PlayerCommandReader`. Trong scene, tạo một GameObject/Panel `PausePanel` và gán vào field `menuRoot`; panel này có thể đặt inactive ban đầu.

```csharp
using UnityEngine;

[RequireComponent(typeof(PlayerCommandReader))]
public sealed class SimplePauseMenu : MonoBehaviour
{
    [SerializeField] private GameObject menuRoot;

    private PlayerCommandReader commands;
    private bool isPaused;

    private void Awake()
    {
        commands = GetComponent<PlayerCommandReader>();
        if (menuRoot != null)
            menuRoot.SetActive(false);
    }

    private void Update()
    {
        if (commands == null ||
            !commands.ConsumePauseToggle())
            return;

        SetPaused(!isPaused);
    }

    private void SetPaused(bool paused)
    {
        isPaused = paused;
        commands.SwitchToMenu(paused);

        if (menuRoot != null)
            menuRoot.SetActive(paused);

        Time.timeScale = paused ? 0f : 1f;
    }

    private void OnDisable()
    {
        if (isPaused)
        {
            Time.timeScale = 1f;
            isPaused = false;

            if (menuRoot != null)
                menuRoot.SetActive(false);
        }
    }
}
```

Ví dụ trên phù hợp với **một người chơi**, `Time.timeScale` mặc định 1 và một bộ điều khiển Pause. Trong game lớn, `Time.timeScale` có thể được hệ thống slow motion, cutscene hoặc multiplayer quản lý, nên không nên đặt trực tiếp từ nhiều script. Khi disable/destroy player hoặc chuyển scene, cần quy tắc quản lý pause/input state để không để `Time.timeScale` ở 0 hoặc map `UI` còn active ngoài ý muốn.

**Bổ sung nếu dùng Button trong PausePanel:** gắn **Input System UI Input Module** trong `EventSystem`, nối những UI actions đúng với module và bảo đảm UI navigation/click vẫn được xử lý khi `Time.timeScale = 0`. Một nút “Resume” có thể gọi phương thức public có trách nhiệm đóng menu; trong script này `SetPaused` là private, vì vậy nếu muốn bấm bằng Button cần thêm một method public `Resume()` gọi `SetPaused(false)` với quy tắc không bị gọi lặp.

### Lưu ý về thiết bị và local multiplayer

Nếu có **nhiều PlayerInput**, việc pause bằng `Time.timeScale` sẽ ảnh hưởng toàn bộ scene, không chỉ một người chơi. Local multiplayer cần quyết định ai được phép mở menu, sự kiện UI thuộc player nào và các action sets có bị trộn thiết bị không. Với UI riêng từng player, xem xét kiến trúc `MultiplayerEventSystem` và liên kết UI module theo cấu hình hỗ trợ của Input System.

## 11. Mở rộng sang touch, camera và nhiều thiết bị

### Touch/mobile

Với màn hình cảm ứng, có hai hướng phổ biến:

1. **On-screen controls** (ví dụ On-Screen Stick, On-Screen Button) mô phỏng control path để cùng action `Move`/`Jump` dùng được không cần viết lại motor.
2. **UI touch gesture** tự diễn giải thao tác như swipe, drag, pinch và phát lệnh ở tầng adapter.

Nếu bạn đặt một nút On-Screen Button đại diện cho `<Gamepad>/buttonSouth`, đó là một cơ chế đưa input vào hệ thống action; không có nghĩa điện thoại đã có tay cầm vật lý. Phải kiểm tra UI layout, vùng chạm, nhiều ngón tay, kích thước màn hình và các edge case khi chạm đồng thời.

### Mouse và camera

`Look` có thể lấy dữ liệu từ `<Mouse>/delta` hoặc right stick. Để thiết kế hệ camera ổn định:

- Tách `Look` khỏi `Move` vì một cái là ý định quan sát, một cái là ý định di chuyển.
- Định nghĩa độ nhạy riêng cho mouse và stick theo ý nghĩa đơn vị.
- Xem xét cursor lock/visibility khi vào hoặc rời gameplay và các vấn đề focus của cửa sổ.
- Nếu gameplay chạy theo frame hoặc fixed timestep, chọn nơi xử lý look không làm mất input delta hay nhân đôi tác dụng.
- Với Input System, có thể dùng processors và các binding khác nhau cho nhiều loại thiết bị; không nên ép một đường toán học nếu dữ liệu khác bản chất.

### Thiết bị gamepad bị rút hoặc kết nối lại

Một người dùng có thể rút gamepad, chuyển sang keyboard hoặc cắm gamepad khác giữa trận. Thiết kế dựa trên action và `PlayerInput` giúp xử lý việc chuyển thiết bị ở tầng Input System/PlayerInput, nhưng game vẫn cần UX rõ ràng cho **thiết bị bị mất**, **control scheme thay đổi** và **người chơi nào sở hữu thiết bị nào**.

Đừng dựa vào `Gamepad.current` để điều khiển mọi người chơi trong local multiplayer. `current` không phải đảm bảo thiết bị được pair đúng người chơi cụ thể.

## 12. Đo và kiểm thử Input Actions

### Những ca tối thiểu cần chạy

| Mã kiểm thử | Thiết lập / thao tác | Kết quả mong đợi |
| --- | --- | --- |
| IA-01 | `Gameplay` active, bấm W | `Move.y` dương, motor di chuyển tiến theo hướng cấu hình |
| IA-02 | Bấm W+D | Vector di chuyển chéo được clamp/normalize, không tăng tốc ngoài ý muốn |
| IA-03 | Dùng gamepad leftStick | Vẫn điều khiển `Move`, không phải đổi script motor |
| IA-04 | Bấm Space hoặc gamepad buttonSouth | `Jump` phát một yêu cầu khi nhấn theo cấu hình; motor xét grounded |
| IA-05 | Giữ nút Jump | Không bị nhảy liên tục chỉ vì mỗi frame đều đọc trạng thái giữ nút |
| IA-06 | Bấm Escape khi chơi | Chuyển sang `UI`, menu mở, di chuyển/nhảy không xử lý |
| IA-07 | Bấm `UI/Cancel` | Menu đóng, quay lại map `Gameplay` |
| IA-08 | Enable/disable PlayerCommandReader nhiều lần | Không có callback trùng vì subscribe/unsubscribe sai |
| IA-09 | Gamepad stick bị trôi nhẹ | Deadzone xử lý theo mức thiết kế; không tự di chuyển khi thả |
| IA-10 | Bấm nút UI bằng mouse | Input System UI Input Module xử lý đúng Point/Click |
| IA-11 | Đổi binding Jump từ Space sang phím khác (nếu có Settings) | Motor không thay đổi, action vẫn phát đúng |
| IA-12 | Rút/cắm lại gamepad | Không điều khiển nhầm player, UX báo thiết bị phù hợp |
| IA-13 | Chuyển scene hoặc disable prefab Player | Không còn callback của listener bị hủy, state lệnh được dọn |
| IA-14 | Chạy player build trên thiết bị đích | Input hoạt động với điều khiển thực tế, không lệch UI/focus |

### Cách kiểm tra dữ liệu đầu vào

Unity có **Input Debugger** (thường trong menu **Window > Analysis > Input Debugger** khi package được cài) để quan sát thiết bị và tín hiệu; cũng có thể xem action trong Input Actions editor và log tạm thời khi học. Đối với log callback, chỉ in khi cần:

```csharp
private void LogAction(InputAction.CallbackContext context)
{
    Debug.Log(
        context.action.actionMap.name + "/" +
        context.action.name +
        " phase=" + context.phase);
}
```

Đây là phương thức hỗ trợ debug có thể gọi từ callback; không tự được Unity gọi nếu bạn không đăng ký nó. Tránh log `performed` của `Look` hoặc `Move` trên mọi thay đổi trong build thực tế: lượng log dày tạo overhead và khiến việc đo frame time sai lệch.

### Các chỉ số có ý nghĩa

Input System không phải thường xuyên là nút cổ chai chính, nhưng vẫn cần kiểm tra:

- **Input latency:** thời gian từ hành động vật lý tới phản hồi trên màn hình; phụ thuộc polling, input update mode, game loop, rendering và thiết bị.
- **Tính ổn định:** không mất nút nhấn ngắn, không kích hoạt lặp khi chuyển map.
- **Memory/GC:** không tạo đối tượng mới hoặc đăng ký delegate lặp vô hạn khi input thay đổi.
- **FPS/tải gameplay:** ảnh hưởng của xử lý camera, di chuyển, vật lý, UI và âm thanh khi input liên tục.
- **Khả năng tiếp cận:** đổi phím, độ nhạy, deadzone, hỗ trợ người thuận tay trái và tùy chọn giữ/nhấn.

Với Rigidbody physics, sự kiện input nhận ở pha input update có thể không trùng nhịp `FixedUpdate`. Hãy buffer ý định như `jumpQueued` rồi tiêu thụ ở bước simulation phù hợp; không chỉ đọc `wasPressedThisFrame` trong `FixedUpdate` và mặc định không bao giờ mất input.

## 13. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Khả năng gây lỗi | Cách tìm và xử lý |
| --- | --- | --- |
| Namespace `UnityEngine.InputSystem` không tồn tại | Package chưa được cài, cấu hình asmdef thiếu tham chiếu | Kiểm tra Package Manager, Console và assembly references |
| Action không phát khi bấm phím | Action/map chưa enable, binding sai, control scheme không phù hợp | Xem PlayerInput, currentActionMap, Input Debugger và binding |
| Code đọc `Move` luôn bằng (0,0) | Gameplay map đang disabled, action không phải Vector2 hoặc thiết bị không được pair | Kiểm tra action type/control type, map và `PlayerInput.actions` |
| Một lần nhảy tạo hai hành động | Callback đăng ký nhiều lần, input được xử lý ở hai nơi, interaction cấu hình sai | Hủy đăng ký đối xứng, gom command qua một adapter |
| Nhân vật vẫn đi khi Pause Menu mở | Gameplay map còn active hoặc motor chưa dừng cập nhật | Switch map đúng, quản lý timeScale/logic gameplay |
| UI hiển thị nhưng không click được | Thiếu `EventSystem`, UI module sai hoặc UI actions chưa kết nối | Cấu hình Input System UI Input Module và UI raycasting |
| Gamepad điều khiển nhầm người | Đọc `Gamepad.current` thay vì thiết bị pair của `PlayerInput` | Dùng actions thuộc PlayerInput đúng người chơi |
| Stick thả tay nhưng nhân vật vẫn di chuyển | Noise/deadzone không phù hợp, input cache không reset | Cấu hình deadzone, xử lý `canceled` hoặc đọc giá trị hiện tại |
| Tốc độ camera giữa mouse và gamepad khác thường | Mouse delta/stick bị xử lý như cùng đơn vị | Dùng đường chuyển đổi/độ nhạy theo thiết bị |
| Input hoạt động Editor nhưng không hoạt động player | Cài đặt handling khác, target/platform, input focus hoặc UI setup | Kiểm tra Player Settings, player log và thiết bị đích |
| Phím rebind xong nhưng khởi động lại bị mất | Không lưu/khôi phục binding overrides | Lưu trạng thái rebind với cơ chế save phù hợp |
| Action bị disable ngoài ý muốn | Nhiều script cùng sở hữu lifecycle của một action asset | Quy định một owner rõ ràng, tránh enable/disable chồng chéo |
| Touch button không điều khiển được | On-screen control path không khớp binding hoặc UI raycast bị cản | Kiểm tra control path, Canvas/EventSystem và nhiều ngón tay |
| Nhấn rất nhanh giữa các FixedUpdate bị bỏ lỡ | Chỉ polling một thời điểm, không buffer sự kiện | Nhận performed và xếp lệnh/buffer để simulation tiêu thụ |
| Input bị đơ sau chuyển scene | Reader/PlayerInput cũ bị destroy, UI giữ reference cũ | Khởi tạo lại references theo scene, quản lý persistent owner |

**Nguyên tắc gỡ lỗi:** xem lần lượt **device có tín hiệu không → binding có khớp không → map/action có enabled không → event/value có được reader nhận không → gameplay có chấp nhận lệnh không**. Đừng sửa movement code trước khi biết lỗi nằm ở tầng input hay tầng gameplay.

## 14. Thực hành tổng hợp: điều khiển một nhân vật bằng nhiều thiết bị

**Bối cảnh:** bạn làm một scene 3D `InputLab` với player có `CharacterController`. Game hỗ trợ keyboard và gamepad; người chơi có thể đi, nhảy và mở menu tạm dừng. Cùng một script motor phải hoạt động với hai thiết bị mà không thêm nhánh `Keyboard.current` hay `Gamepad.current` trong motor.

### Dữ kiện cấu hình

| Thành phần | Giá trị |
| --- | --- |
| Action asset | `GameControls.inputactions` |
| Action map mặc định | `Gameplay` |
| `Move` | Value/Vector2, WASD composite và gamepad leftStick |
| `Jump` | Button, Space và gamepad buttonSouth |
| `Pause` | Button, Escape và gamepad Start |
| `UI/Cancel` | Button, Escape và nút gamepad phù hợp |
| Player movement | `moveSpeed = 5` world units/giây |
| Jump | `jumpHeight = 1.5`, `gravity = -20` |
| PlayerInput Notification Behavior | `Invoke C Sharp Events` |
| Scene | `InputLab`, có mặt sàn/collider và player |

### Các bước thực hiện

1. Cài package Input System, cấu hình Active Input Handling và kiểm tra Console.
2. Tạo `GameControls.inputactions` với hai maps và các bindings như mục 5; lưu asset.
3. Tạo `Player` gồm `CharacterController`, `PlayerInput`, `PlayerCommandReader` và `PlayerCharacterMotor`. Đảm bảo capsule/CharacterController không bắt đầu xuyên sàn.
4. Trong `PlayerInput`, gán Actions, Default Action Map và Notification Behavior như bảng.
5. Tạo `PausePanel` và `SimplePauseMenu`. Kiểm tra `EventSystem` nếu menu có nút click/submit.
6. Chạy Play Mode, dùng WASD và Space; xác nhận nhân vật di chuyển/nhảy.
7. Gắn gamepad, dùng left stick và buttonSouth; xác nhận cùng logic motor hoạt động mà không sửa code.
8. Bấm Escape/Start để mở menu. Xác nhận input di chuyển dừng, `UI/Cancel` đóng menu; nếu có Button, cấu hình đúng UI module.
9. Thử disable/enable `PlayerCommandReader`, chuyển scene rồi quay lại nếu có; đảm bảo không có callback lặp hoặc `Time.timeScale` bị kẹt.
10. Tạo player build cho target thực tế (Windows, Android, console hoặc thiết bị khác được dự án hỗ trợ), kiểm tra lại control scheme, UI và input focus.

### Tự đối chiếu

**Câu 1. Tại sao một `Jump` action có thể nhận cả Space lẫn buttonSouth?**

Vì action biểu diễn **ý định nhảy**, còn bindings ánh xạ nhiều control vật lý đến cùng một hành động. `PlayerCharacterMotor` không biết thiết bị nào gửi lệnh.

**Câu 2. Vì sao `Move` là Value/Vector2 thay vì Button?**

Di chuyển cần giá trị hướng liên tục (hai trục, gồm cả độ nghiêng stick). Button chỉ diễn đạt trạng thái/tương tác nhấn và không tự biểu diễn hướng hai chiều.

**Câu 3. Khi nhấn W+D, làm sao tránh chạy chéo nhanh hơn?**

Chọn chế độ normalized của composite phù hợp hoặc giới hạn vector bằng `Vector2.ClampMagnitude(move, 1f)` trong motor; mô hình minh họa đã clamp.

**Câu 4. Vì sao chuyển sang UI map khi mở menu?**

Để `Move`/`Jump` trong gameplay không đồng thời xử lý phím được dùng điều khiển menu; hệ UI nhận input trong ngữ cảnh phù hợp. Cần cấu hình UI module riêng nếu dùng pointer/navigation.

**Câu 5. Nếu gamepad bị rút, có nên dùng `Gamepad.current` làm nguồn chung cho mọi player?**

Không. `current` không đại diện chắc chắn cho thiết bị đã pair của từng người chơi. `PlayerInput` và control schemes giúp quản lý thiết bị theo player, cần xử lý UX khi mất/kết nối lại.

**Câu 6. Vì sao không lưu `InputAction.CallbackContext` vào field để dùng ở frame sau?**

Vì context phụ thuộc vòng đời callback. Hãy đọc giá trị trong callback và sao chép sang command/state riêng; ví dụ dùng `jumpQueued` để lưu yêu cầu nhảy.

**Câu 7. Vì sao một lệnh Jump có thể phát nhưng nhân vật không nhảy?**

Đó có thể là hành vi hợp lệ: motor kiểm tra `controller.isGrounded`, trọng lực và jumpHeight. Input xác định ý định, gameplay quyết định hành động có được thực hiện hay không.

**Câu 8. Tại sao UI có thể không click được dù `UI/Cancel` đã hoạt động?**

`UI/Cancel` mới chỉ là một action trong asset. `EventSystem` và `Input System UI Input Module` vẫn cần được cấu hình để kết nối `Point`, `Click` và các UI actions liên quan.

## 15. Ghi nhớ

Khi thiết kế nhập liệu cho một trò chơi Unity, tự hỏi:

1. **Ý định của người chơi là gì?** Tạo action có tên theo nghĩa gameplay: `Move`, `Jump`, `Interact`, `Pause`.
2. **Thiết bị nào có thể gửi ý định đó?** Thêm bindings cho keyboard, gamepad, touch và control schemes phù hợp.
3. **Dữ liệu action là nút hay giá trị?** Chọn `Button`, `Value` hoặc `Pass Through` theo nhu cầu.
4. **Khi nào ý định được kích hoạt?** Xem interactions, processors và phase, không đoán theo tên action.
5. **Ai sở hữu vòng đời input?** Quản lý action maps, `PlayerInput`, subscribe/unsubscribe và đổi ngữ cảnh gameplay/UI.
6. **Ai thực hiện gameplay?** Motor, combat, camera và UI nhận command/value; không đọc thiết bị vật lý trực tiếp ở nhiều nơi.
7. **Đã kiểm chứng trên thiết bị thật chưa?** Test keyboard/gamepad/touch, UI focus, rebind, pause, nhiều player và player build.

**Input Action là hợp đồng giữa thiết bị và ý định; adapter chuyển ý định thành lệnh; gameplay quyết định cách thực thi.** Kiến trúc này giúp dự án **GAME_UNITY** mở rộng sang nhiều thiết bị, hỗ trợ tùy chỉnh điều khiển và giữ code `MonoBehaviour`, vật lý, UI, camera và âm thanh độc lập với cách người chơi bấm nút.
