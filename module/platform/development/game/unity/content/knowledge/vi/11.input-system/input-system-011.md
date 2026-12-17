# Cấu hình PlayerInput trong Input System để đổi giữa bàn phím, tay cầm và cảm ứng

> **Chương:** Nhập liệu  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, lập trình hành vi với C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Tạo một asset **Input Actions** có các action `Move`, `Jump`, `Attack`, `Pause` và binding phù hợp bàn phím/chuột, tay cầm và giao diện cảm ứng.
2. Phân biệt **Input Action**, **Action Map**, **Binding**, **Control Scheme**, **Input Device** và **PlayerInput**.
3. Cấu hình component `PlayerInput` để một prefab nhân vật xử lý nhiều thiết bị mà không viết ba bộ mã gameplay riêng.
4. Dùng `OnScreenStick`/`OnScreenButton`, biết rõ cơ chế **giả lập gamepad** và khác biệt với input đọc trực tiếp từ `Touchscreen`.
5. Cập nhật gợi ý nút bấm/UI theo thiết bị, xử lý chuyển scheme, chuyển action map khi pause và tránh xung đột giữa gameplay với UI.
6. Kiểm thử bàn phím, gamepad kết nối/ngắt kết nối, nhiều chạm, thay scene/prefab và player build trên Android/iOS/PC.

## 1. Bài toán: một nhân vật, nhiều cách điều khiển

Giả sử một trò chơi hành động Unity phát hành trên PC và thiết bị di động:

- **Bàn phím và chuột:** WASD di chuyển, Space nhảy, chuột trái tấn công, Esc tạm dừng.
- **Tay cầm:** cần trái di chuyển, nút South (A trên nhiều tay cầm Xbox, Cross trên nhiều tay cầm PlayStation) nhảy, nút vai/trigger tấn công, Start tạm dừng.
- **Cảm ứng:** cần ảo bên trái để di chuyển, nút trên màn hình để nhảy/tấn công, một nút pause riêng.

Một cách triển khai khó bảo trì là cho `PlayerController` đồng thời đọc `Input.GetAxis`, `Input.GetKeyDown`, kiểm tra Gamepad và tự tính touch mỗi frame rồi trộn các kết quả. Khi đổi layout, mở pause, kết nối tay cầm hoặc thêm người chơi thứ hai, logic input và gameplay nhanh chóng gắn chặt vào nhau.

**Input System** giúp tách:

```text
Thiết bị vật lý / ảo
  Keyboard + Mouse    Gamepad vật lý     Touchscreen
         |                  |                 |
         |                  |          UI On-Screen Controls
         |                  |                 |
         |                  +------ Gamepad ảo |
         |                  |                 |
         +------------------+-----------------+
                            |
                  Input Actions + Bindings
                            |
                     PlayerInput
                            |
            C# nhận ý định Move / Jump / Attack
                            |
            Controller / State Machine / Physics
```

Điều quan trọng là **cùng một action `Move`** có thể nhận giá trị `Vector2` từ tổ hợp phím WASD, cần analog vật lý hoặc cần điều khiển ảo. Code di chuyển thường chỉ cần hiểu “đi về hướng nào”, không cần biết người chơi đang dùng ngón tay hay phím.

## 2. Những khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Input Device** | Thiết bị do Input System nhận diện, có thể là phần cứng hoặc giả lập. | `Keyboard`, `Mouse`, `Gamepad`, `Touchscreen`. |
| **Input Control** | Một phần tử có thể tạo giá trị nhập liệu trên thiết bị. | `<Gamepad>/leftStick`, `<Keyboard>/space`. |
| **Input Action** | Ý định/game command không phụ thuộc nút cụ thể. | `Move`, `Jump`, `Pause`. |
| **Binding** | Cách một control kích hoạt action. | `Jump` nhận `<Gamepad>/buttonSouth`. |
| **Composite Binding** | Kết hợp nhiều control thành một giá trị. | 2D Vector WASD cho `Move`. |
| **Action Map** | Nhóm action theo ngữ cảnh sử dụng. | `Gameplay`, `UI`. |
| **Control Scheme** | Tập thiết bị/binding group được thiết kế cho một cách điều khiển. | `KeyboardMouse` hoặc `Gamepad`. |
| **PlayerInput** | Component liên kết một người chơi với actions, map, scheme và thiết bị; hỗ trợ thông báo callback. | `PlayerInput` trên prefab `Player`. |
| **InputSystemUIInputModule** | Bộ kết nối Input System với EventSystem của Unity UI. | Nút Start/Resume, điều hướng menu. |
| **On-Screen Controls** | Component UI gửi giá trị vào control path của một **thiết bị ảo**. | `OnScreenStick` đặt `<Gamepad>/leftStick`. |

**Thiết bị, scheme và cách hiển thị UI không phải một thứ.** Một `Gamepad` trong Input System có thể là gamepad vật lý **hoặc gamepad ảo do On-Screen Controls tạo ra**. Do đó `currentControlScheme == "Gamepad"` không đủ để kết luận rằng người chơi đã gắn tay cầm vật lý.

Một hành động cũng không nhất thiết cần một map riêng theo thiết bị. Cách thiết kế dễ mở rộng là **một map Gameplay**, mỗi action trong map có nhiều binding, rồi control scheme chọn nhóm thiết bị phù hợp.

## 3. Chuẩn bị package và cấu hình project

### 3.1. Cài Input System

1. Mở **Window > Package Manager**.
2. Trong nguồn package của Unity Registry, tìm và cài **Input System** (`com.unity.inputsystem`), nếu dự án chưa có.
3. Mở **Edit > Project Settings > Player > Other Settings > Active Input Handling**. Chọn **Input System Package (New)** hoặc **Both** nếu dự án phải duy trì hệ thống cũ trong giai đoạn chuyển đổi.
4. Khi Unity yêu cầu khởi động lại Editor để áp dụng cấu hình nhập liệu, xác nhận và mở lại project.
5. Kiểm tra **EventSystem** trong scene dùng UI; với Input System mới nên sử dụng `InputSystemUIInputModule`, không để nhiều module xử lý cùng thao tác dẫn đến input kép.

Tên menu có thể hơi khác theo phiên bản Unity. Việc chọn **Both** không có nghĩa Unity tự chống input trùng: nếu cùng một hành động vừa đọc qua API cũ vừa nhận qua Input System, trò chơi có thể thực hiện hai lần. Trong bài này, code gameplay chỉ nhận qua **PlayerInput**.

### 3.2. Tạo Input Actions asset

Trong cửa sổ **Project**, tạo một **Input Actions** asset, ví dụ `GameControls.inputactions`. Mở asset để vào **Input Actions Editor**, tạo:

- **Action Map `Gameplay`**: các action nhân vật.
- **Action Map `UI`**: điều hướng, chọn, hủy và pointer input cho menu.
- **Control Schemes**: `KeyboardMouse` và `Gamepad`; tùy cách triển khai chạm, có thể thêm `Touch` cho các action đọc trực tiếp `Touchscreen`.

Đặt tên action, map và scheme nhất quán; những chuỗi này có thể được code/API sử dụng, vì vậy thay tên sẽ ảnh hưởng cả bindings, callback và các lệnh chuyển map.

## 4. Thiết kế map Gameplay

### 4.1. Bảng action gợi ý

| Action | Action Type | Control Type | Bàn phím/chuột | Gamepad |
| --- | --- | --- | --- | --- |
| `Move` | Value | Vector2 | Composite **2D Vector**: W/A/S/D; có thể thêm mũi tên. | `<Gamepad>/leftStick` và tùy chọn `<Gamepad>/dpad`. |
| `Jump` | Button | Button | `<Keyboard>/space` | `<Gamepad>/buttonSouth`. |
| `Attack` | Button | Button | `<Mouse>/leftButton` hoặc phím J | `<Gamepad>/rightTrigger` hoặc nút vai được chọn. |
| `Pause` | Button | Button | `<Keyboard>/escape` | `<Gamepad>/start`. |

Những giá trị chỉ là **bộ binding ví dụ**. Thiết kế thực tế phải phù hợp thể loại game, khả năng tiếp cận và quy ước trên nền tảng. Chẳng hạn game 2D có thể dùng giá trị X của `Move`, còn game 3D dùng cả X/Z.

### 4.2. Tạo composite 2D Vector cho WASD

Trong Input Actions Editor:

1. Chọn `Gameplay > Move`, đặt **Action Type = Value**, **Control Type = Vector2**.
2. Thêm **2D Vector Composite**.
3. Điền bốn hướng: `Up = <Keyboard>/w`; `Down = <Keyboard>/s`; `Left = <Keyboard>/a`; `Right = <Keyboard>/d`.
4. Gán composite vào binding group của scheme `KeyboardMouse`.
5. Thêm binding `<Gamepad>/leftStick` và tùy chọn `<Gamepad>/dpad` cho cùng action `Move`, gán vào binding group `Gamepad`.
6. Lưu asset và kiểm tra thao tác thử trong Input Actions Editor hoặc Input Debugger.

Composite tạo giá trị Vector2:

```text
W                -> ( 0, +1)
A                -> (-1,  0)
S                -> ( 0, -1)
D                -> (+1,  0)
W + D            -> (+1, +1) hoặc vector chuẩn hóa
                       tùy chế độ 2D Vector composite
Gamepad leftStick -> giá trị analog liên tục trong vùng hoạt động
```

Đối với bàn phím chéo, **chế độ của composite** quyết định chuẩn hóa hay không. Trong gameplay có thể dùng `Vector2.ClampMagnitude(move, 1f)` để tránh tăng tốc khi nhấn hai hướng cùng lúc. Gamepad analog nên giữ độ lớn dưới 1 để cho phép người chơi di chuyển chậm.

### 4.3. Các pha action: started, performed, canceled

Khi nhận callback, `InputAction.CallbackContext` cho biết action và pha:

- `started`: action bắt đầu tương tác, đặc biệt hữu ích với interaction như Hold.
- `performed`: action được kích hoạt hoặc giá trị thay đổi theo ngữ nghĩa action/interaction.
- `canceled`: action bị hủy/kết thúc, thường là nơi xóa giá trị `Move` khi thả phím/cần.

Đối với **Value/Vector2 `Move`**, xử lý `performed` để đọc `context.ReadValue<Vector2>()` và `canceled` để đưa về zero. Đối với **Button `Jump`**, thường xử lý `performed` như một yêu cầu **nhấn**; không tự giả định mọi action sẽ phát performed đúng một lần trong mọi cấu hình interaction.

```csharp
public void OnMove(UnityEngine.InputSystem.InputAction.CallbackContext context)
{
    if (context.performed)
        move = context.ReadValue<Vector2>();
    else if (context.canceled)
        move = Vector2.zero;
}
```

Đoạn trên chỉ minh họa **method trong một component có field `Vector2 move`**. Ví dụ đầy đủ ở phần 7.

## 5. Control Scheme: nhóm bàn phím/chuột và gamepad

### 5.1. Tạo scheme `KeyboardMouse`

Trong Input Actions Editor, thêm Control Scheme tên **`KeyboardMouse`**:

- **Keyboard**: yêu cầu (*Required*).
- **Mouse**: có thể yêu cầu hoặc để *Optional* tùy game. Với game chỉ di chuyển/nhảy bằng bàn phím, chuột không cần bắt buộc.
- Gán các binding Keyboard và Mouse vào binding group của `KeyboardMouse`.

Đặt tên scheme chính xác để dễ dùng trong code và hiển thị prompt. Nếu Mouse là optional nhưng action `Attack` chỉ bind chuột, người dùng chỉ có Keyboard vẫn có thể ghép scheme nhưng **không thực hiện Attack bằng chuột**; nên có binding phím dự phòng hoặc yêu cầu Mouse cho kiểu chơi đó.

### 5.2. Tạo scheme `Gamepad`

Thêm scheme **`Gamepad`**:

- Thêm một **Gamepad** dạng Required.
- Gán các binding `<Gamepad>/leftStick`, `<Gamepad>/buttonSouth`, trigger và start vào group `Gamepad`.
- Với gameplay menu, nên thêm binding điều hướng phù hợp D-pad/left stick và submit/cancel trong map UI.

Không gắn binding gamepad vào nhóm KeyboardMouse theo thói quen. Nếu một binding không thuộc nhóm scheme đang hoạt động, action có thể không nhận điều khiển đó dù thiết bị vật lý vẫn kết nối.

### 5.3. Có phải tạo control scheme `Touch`?

**Không bắt buộc** nếu bạn dùng `OnScreenStick` và `OnScreenButton` trỏ đến các control path `<Gamepad>/...`. Những component này tạo và điều khiển **gamepad ảo**. Hành động `Move`/`Jump` đi qua chính các binding `Gamepad` đã cấu hình; vì vậy khi người chơi chạm cần ảo, `PlayerInput` có thể đang ở scheme **`Gamepad`**, không phải `Touch`.

Chỉ nên thêm scheme **`Touch`** khi bạn thiết kế action đọc **trực tiếp** từ `<Touchscreen>/...` để xử lý chạm/vuốt/chọn vị trí, hoặc có một tầng chuyển touch gesture thành action khác. Khi đó scheme Touch cần **Touchscreen** và binding group phù hợp.

Đây là chỗ dễ nhầm: **đầu vào vật lý là touch**, nhưng **control mà action nhận có thể là Gamepad ảo**. Không dựa vào tên scheme để quyết định việc ẩn nút cảm ứng trong mọi trường hợp.

## 6. Cấu hình PlayerInput trên prefab nhân vật

Chọn root GameObject `Player` hoặc prefab nhân vật, thêm component **Player Input**. Thiết lập các thuộc tính cơ bản:

| Thuộc tính PlayerInput | Giá trị cho ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Actions** | `GameControls.inputactions` | Asset khai báo action maps và bindings. |
| **Default Map** | `Gameplay` | Map được kích hoạt khi nhân vật bắt đầu nhận input, nếu thiết lập phù hợp. |
| **Default Control Scheme** | Có thể chọn `KeyboardMouse` cho ví dụ PC, hoặc để trống cho cơ chế chọn theo thiết bị. | Scheme ưu tiên ban đầu, không phải cam kết thiết bị luôn có. |
| **Behavior / Notification Behavior** | **Invoke Unity Events** | Kết nối từng action với method nhận `InputAction.CallbackContext` trên component. |
| **UI Input Module** | `InputSystemUIInputModule` nếu dùng PlayerInput điều khiển UI | Kết nối action asset và UI module theo thiết kế. |
| **Never Auto-Switch Control Schemes** | **Tắt** khi muốn một người chơi tự đổi thiết bị | Phù hợp với kịch bản **một** PlayerInput; cần xét multiplayer/virtual devices. |

Với **Invoke Unity Events**, Inspector hiển thị phần **Events** cho các action. Bạn sẽ gắn:

- `Gameplay/Move` → `PlayerActionReceiver.OnMove(InputAction.CallbackContext)`.
- `Gameplay/Jump` → `PlayerActionReceiver.OnJump(InputAction.CallbackContext)`.
- `Gameplay/Attack` → `PlayerActionReceiver.OnAttack(InputAction.CallbackContext)`.
- `Gameplay/Pause` → `PlayerActionReceiver.OnPause(InputAction.CallbackContext)`.

Tùy phiên bản Input System, phần thông báo về **Controls Changed**, **Device Lost** và **Device Regained** cũng được cung cấp theo Notification Behavior. Có thể gắn callback để đổi hint/biểu tượng điều khiển, cập nhật UI và xử lý tay cầm bị rút ra.

### 6.1. Khi nào PlayerInput tự đổi scheme?

Trong kịch bản **chỉ một PlayerInput đang hoạt động**, không khóa auto-switch, Input System có thể tự chọn control scheme phù hợp khi người chơi tương tác với thiết bị khác:

```text
Bấm W                     -> KeyboardMouse
Cầm gamepad, gạt leftStick -> Gamepad
Bấm phím bàn phím          -> KeyboardMouse
```

Đây là **hành vi mong muốn** của ví dụ và cần kiểm chứng với cấu hình cụ thể. Không bảo đảm đúng nếu:

- Bạn bật `neverAutoSwitchControlSchemes`.
- Có nhiều người chơi dùng `PlayerInput` hoặc `PlayerInputManager` và thiết bị đang được **pair** cho từng người.
- Binding group của scheme không trùng với control vừa sử dụng.
- Một **gamepad ảo** từ On-Screen Controls đang tồn tại/cấp input cùng gamepad vật lý.
- Thiết bị bị hệ điều hành từ chối, ngắt giữa lúc chạy, hoặc chưa được Input System nhận diện.

`PlayerInput.currentControlScheme` cung cấp tên scheme đang sử dụng (có thể không có giá trị phù hợp trong một số thời điểm). `PlayerInput.devices` cho biết các thiết bị hiện được pair với player; không coi `Gamepad.current` là gamepad **thuộc người chơi hiện tại** trong game nhiều người.

### 6.2. PlayerInput tạo phạm vi action cho từng player

Khi có nhiều instance `PlayerInput`, Input System có thể sử dụng những **bản action riêng theo player** để lọc thiết bị/pairing. Một script điều khiển nhân vật nên nhận input qua **PlayerInput của chính instance** hoặc action map từ `playerInput.actions`, không cứ dùng asset `GameControls.inputactions` gốc như một nguồn state toàn cục.

Nếu mọi nhân vật đều đọc trực tiếp `Gamepad.current` hoặc cùng một singleton `InputActionAsset`, việc nối nhiều tay cầm vào hai người chơi dễ tạo lỗi “tay cầm 1 điều khiển cả hai nhân vật”. Bài này triển khai **một người chơi**, nhưng nguyên tắc sở hữu input theo instance vẫn cần giữ.

## 7. Ví dụ C# đầy đủ: nhận cùng action từ nhiều thiết bị

Tạo file **`PlayerActionReceiver.cs`** và gắn vào cùng root GameObject với `PlayerInput`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
public sealed class PlayerActionReceiver : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 4f;

    private Vector2 move;
    private bool jumpQueued;
    private bool gameplayEnabled = true;

    // Gắn từ PlayerInput > Events > Gameplay/Move.
    public void OnMove(InputAction.CallbackContext context)
    {
        if (!gameplayEnabled) return;

        if (context.performed)
            move = Vector2.ClampMagnitude(
                context.ReadValue<Vector2>(), 1f);
        else if (context.canceled)
            move = Vector2.zero;
    }

    // Gắn từ PlayerInput > Events > Gameplay/Jump.
    public void OnJump(InputAction.CallbackContext context)
    {
        if (gameplayEnabled && context.performed)
            jumpQueued = true;
    }

    // Gắn từ PlayerInput > Events > Gameplay/Attack.
    public void OnAttack(InputAction.CallbackContext context)
    {
        if (gameplayEnabled && context.performed)
            Debug.Log("Attack requested", this);
    }

    // Gắn từ PlayerInput > Events > Gameplay/Pause.
    public void OnPause(InputAction.CallbackContext context)
    {
        if (context.performed)
            Debug.Log("Pause requested - chuyển cho GameFlow", this);
    }

    private void Update()
    {
        if (!gameplayEnabled) return;

        // Di chuyển demo trên mặt phẳng XZ, không dùng Rigidbody.
        Vector3 direction = new Vector3(move.x, 0f, move.y);
        transform.position += direction * (moveSpeed * Time.deltaTime);

        if (jumpQueued)
        {
            jumpQueued = false;
            Debug.Log("Jump requested - xử lý ở controller/physics", this);
        }
    }

    // GameFlow gọi khi mở pause/menu hoặc khóa điều khiển.
    public void SetGameplayEnabled(bool enabledForGameplay)
    {
        gameplayEnabled = enabledForGameplay;
        if (!gameplayEnabled)
            ClearInput();
    }

    private void OnDisable()
    {
        ClearInput();
    }

    private void ClearInput()
    {
        move = Vector2.zero;
        jumpQueued = false;
    }
}
```

**Để chạy được ví dụ:**

1. Dùng `GameControls.inputactions` có đúng tên map `Gameplay` và các action như phần 4.
2. Gắn `PlayerInput` cùng `PlayerActionReceiver` trên `Player`.
3. Chọn **Invoke Unity Events** trong PlayerInput, mở từng action event và kéo component `PlayerActionReceiver` vào.
4. Chọn đúng method ứng với `InputAction.CallbackContext` trong danh sách Unity Event (không chọn nhầm phiên bản không tham số nếu Editor cung cấp).
5. Nhấn Play: WASD và left stick cùng điều khiển chuyển động; Space/nút South ghi log Jump; phím/nút Attack ghi log Attack.
6. Nếu input không chạy, kiểm tra **Default Map = Gameplay**, Actions asset, binding groups, trạng thái active của PlayerInput và lỗi Console.

Ví dụ **cố ý chưa thực hiện nhảy/tấn công thật**: chúng chỉ phát yêu cầu để phần gameplay/physics xử lý. Điều này ngăn người học nhầm rằng Input System phải chịu trách nhiệm gia tốc, trọng lực hoặc logic sát thương.

Với nhân vật có `Rigidbody`, **không áp dụng trực tiếp đoạn `transform.position += ...`** làm controller physics. Hãy để Input Receiver cung cấp `Vector2` và yêu cầu Jump, còn physics/controller xử lý vận tốc hoặc `MovePosition` trong `FixedUpdate` theo thiết kế. Tương tự, game có state machine Dead/Stunned cần khóa input qua `SetGameplayEnabled(false)` hoặc một lớp state guard thay vì chỉ đọc action ở mọi trạng thái.

### 7.1. Vì sao dùng `performed` và `canceled`?

`Move` là **Value action**. Khi người chơi gạt cần hoặc nhấn phím, `performed` có thể mang Vector2 mới; khi thả hoàn toàn, `canceled` thường đưa giá trị về zero. Nếu quên nhánh canceled, nhân vật có thể tiếp tục chạy sau khi người chơi đã thả thiết bị.

Với `Jump` kiểu **Button**, `performed` phù hợp để tạo **một yêu cầu nhấn**. Nếu muốn giữ nút để nhảy cao hơn, cần xử lý `started`/`canceled` hoặc interaction tương ứng và gắn điều đó với logic nhảy; không chỉ thay Button thành Value mà mong gameplay tự hiểu.

Nếu UI đang mở và map Gameplay bị tắt, sự kiện canceled có thể được phát khi action mất hiệu lực, nhưng hệ thống vẫn nên **xóa trạng thái input rõ ràng** lúc đổi mode. `SetGameplayEnabled(false)` trong ví dụ làm việc này, tránh dựa hoàn toàn vào thứ tự event.

### 7.2. Nếu chọn Send Messages thì method khác nhau

PlayerInput có nhiều **Notification Behavior**. Ví dụ:

| Notification Behavior | Cách nhận sự kiện | Lưu ý |
| --- | --- | --- |
| **Send Messages** | Gửi lời gọi theo tên action, ví dụ `OnMove(InputValue value)`. | Dễ demo nhưng phụ thuộc tên method; **khác chữ ký** Unity Events. |
| **Broadcast Messages** | Tương tự message nhưng gửi xuống các object liên quan trong hierarchy. | Có thể tạo coupling khó theo dõi. |
| **Invoke Unity Events** | Gán từng action tới method nhận `InputAction.CallbackContext` trong Inspector. | Phù hợp hướng dẫn trực quan ở bài này. |
| **Invoke C Sharp Events** | Subscribe event C# của PlayerInput trong code. | Phù hợp hệ thống có vòng đời đăng ký rõ; phải unsubscribe đúng lúc. |

**Không dùng lẫn** `OnMove(InputValue value)` của Send Messages với `OnMove(InputAction.CallbackContext context)` của Invoke Unity Events rồi kỳ vọng cả hai cùng chạy. Chọn một cơ chế nhận và cấu hình nhất quán cho prefab.

## 8. Cảm ứng với On-Screen Controls: dùng lại bindings Gamepad

### 8.1. Cơ chế hoạt động

Unity Input System cung cấp **OnScreenStick** và **OnScreenButton** để một UI element phát input vào **control path** bạn chỉ định. Các component này có thể tạo **thiết bị ảo** theo loại control path, ví dụ:

```text
Ngón tay kéo OnScreenStick
       |
       v
<Gamepad>/leftStick trên Gamepad ảo
       |
       v
Gameplay/Move (Vector2)
       |
       v
PlayerInput -> PlayerActionReceiver.OnMove
```

Không phải viết một script khác gọi `MoveTouch` để di chuyển nhân vật; Input Actions chuyển thành cùng action `Move` như trên PC.

### 8.2. Tạo UI cảm ứng

1. Tạo **Canvas** cho HUD/touch overlay; thêm **EventSystem** với `InputSystemUIInputModule` nếu scene chưa có.
2. Tạo Image UI `VirtualStick` ở góc dưới trái. Thêm **On-Screen Stick**.
3. Đặt **Control Path = <Gamepad>/leftStick**. Căn kích thước, vùng kéo và tâm cần điều khiển; xem các thiết lập movement range/behavior theo bản package.
4. Tạo Button/Image UI `TouchJump` ở góc dưới phải. Thêm **On-Screen Button**, đặt **Control Path = <Gamepad>/buttonSouth**.
5. Tạo `TouchAttack` với **On-Screen Button**, đặt **<Gamepad>/rightTrigger** nếu action Attack đã bind trigger.
6. Tạo `TouchPause`; có thể dùng **On-Screen Button** gán `<Gamepad>/start` hoặc dùng `Button.onClick` gọi trực tiếp yêu cầu Pause của GameFlow. **Chọn một đường xử lý** để không pause hai lần khi bấm một nút.
7. Kiểm tra các binding trong map `Gameplay` có đúng `Gamepad` scheme và nhận giá trị từ những control path đó.
8. Chạy trên thiết bị thật để kiểm tra kích cỡ nút, vùng chạm, khả năng giữ cần ảo đồng thời nhấn Jump/Attack và bố cục khi đổi hướng màn hình.

Lưu ý: UI **Button** bình thường và **OnScreenButton** không đồng nghĩa nhau. UI Button phát `onClick` để thực hiện một hành động UI, còn OnScreenButton gửi **giá trị control** xuống Input System. Với một nút gameplay, dùng OnScreenButton giúp tái sử dụng binding. Với nút thuộc UI như Restart/Settings, `Button.onClick` thường rõ ràng hơn.

### 8.3. Touch vẫn cần UI input để nhận pointer

On-Screen Controls được tương tác thông qua UI pointer events. Vì thế scene cần EventSystem/InputSystemUIInputModule được cấu hình để nhận touch/pointer. Nếu nút ảo có hình nhưng không phát input:

- Kiểm tra `EventSystem` đang active, dùng đúng UI Input Module.
- Kiểm tra Canvas có `GraphicRaycaster` nếu dùng UGUI.
- Kiểm tra Image/graphic ở vùng nhận pointer có **Raycast Target** phù hợp, không bị panel khác chặn.
- Kiểm tra control path `<Gamepad>/...` đã điền, map Gameplay đang hoạt động.
- Kiểm tra action binding group `Gamepad` có chọn đúng nút/cần tương ứng.
- Kiểm tra `PlayerInput` có pair với gamepad ảo đúng cách, nhất là khi cùng có gamepad vật lý.

Nếu dùng `OnScreenStick` mà cảm giác kéo bị giật hoặc pointer bị UI module thay đổi khi gamepad ảo kích hoạt, xem tùy chọn **Use Isolated Input Actions** trong phiên bản package có hỗ trợ và kiểm tra cách UI module xử lý pointer. Không coi đó là tùy chọn luôn tồn tại hoặc là cách sửa mọi lỗi cảm ứng.

### 8.4. Gamepad ảo không giống gamepad vật lý

Khi On-Screen Controls gắn control path `<Gamepad>/...`, hệ thống có thể khởi tạo một **Gamepad ảo**. Điều này có hai hệ quả:

1. Scheme được PlayerInput chọn có thể là **Gamepad** dù người chơi đang chạm màn hình. Không dùng `currentControlScheme == "Gamepad"` để tự động ẩn toàn bộ touch HUD.
2. Khi người chơi đồng thời cắm **tay cầm vật lý**, dự án có thể có nhiều `Gamepad` (một thật, một ảo). Việc pair thiết bị, tự đổi scheme và chọn nguồn input cần kiểm tra ở build thực tế; trong game multiplayer có thể cần chính sách ghép thiết bị riêng.

Một chính sách UI dễ hiểu là: **mặc định hiển thị touch HUD khi người chơi sử dụng chế độ cảm ứng theo tùy chọn của game**, cho phép ẩn khi họ chuyển sang tay cầm vật lý; đừng cố suy ra loại thiết bị từ tên `Gamepad` scheme. Việc phát hiện tay cầm vật lý cần xét danh sách device, loại/nguồn device và quá trình pairing của dự án, không chỉ `Gamepad.current != null`.

### 8.5. Khi nào cần scheme Touch riêng?

Nếu trò chơi dùng thao tác chạm trực tiếp như “chạm vào bản đồ để đến vị trí”, “vuốt để ngắm” hoặc “pinch để zoom”, bạn có thể thiết kế action với `<Touchscreen>/primaryTouch/press`, `<Touchscreen>/primaryTouch/position` hoặc hệ gesture riêng (ví dụ với **EnhancedTouch** khi cần xử lý nhiều ngón tay có danh tính/vòng đời riêng).

Khi đó:

- Tạo scheme `Touch` với thiết bị yêu cầu là **Touchscreen**.
- Thêm các binding trực tiếp Touchscreen vào đúng action và binding group Touch.
- Phân biệt **position** (tọa độ màn hình), **delta** (độ dịch chuyển), **press** (trạng thái nhấn); không dùng `primaryTouch/position` làm vector Move (-1..1) nếu không qua bước chuẩn hóa/điều khiển.
- Với pinch/multitouch, quan tâm finger ID, UI hit-test, hủy touch và gesture có thể dùng đồng thời với cần ảo.

Thiết kế Touch trực tiếp và thiết kế **touch → gamepad ảo** là **hai kiến trúc khác nhau**. Có thể kết hợp trong game nhưng phải quản lý nguồn ưu tiên, map và UI để không xử lý một cú chạm hai lần.

## 9. Thay biểu tượng nút theo thiết bị đang sử dụng

Game có thể hiển thị “Nhấn Space để nhảy” khi dùng bàn phím, rồi “Nhấn A/X để nhảy” khi dùng tay cầm. Nên dựa vào sự kiện thay đổi scheme/device thay vì kiểm tra mọi frame.

Tạo file **`ControlHintPresenter.cs`**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

public sealed class ControlHintPresenter : MonoBehaviour
{
    [SerializeField] private PlayerInput playerInput;
    [SerializeField] private Text jumpHint;
    [SerializeField] private string keyboardScheme = "KeyboardMouse";
    [SerializeField] private string gamepadScheme = "Gamepad";

    private void Start()
    {
        RefreshHint();
    }

    // Nếu PlayerInput dùng Invoke Unity Events, kết nối
    // Controls Changed event với method này trong Inspector.
    public void OnControlsChanged(PlayerInput changedPlayer)
    {
        if (changedPlayer == playerInput)
            RefreshHint();
    }

    public void RefreshHint()
    {
        if (playerInput == null || jumpHint == null)
            return;

        string scheme = playerInput.currentControlScheme;

        if (scheme == keyboardScheme)
            jumpHint.text = "Space: Nhảy";
        else if (scheme == gamepadScheme)
            jumpHint.text = "Nút South: Nhảy";
        else
            jumpHint.text = "Nhảy";
    }
}
```

Đây là ví dụ **UGUI Text** để không phụ thuộc TextMeshPro; dự án dùng TMP có thể thay `Text` bằng `TMP_Text` và import namespace phù hợp. Trong bản production, không nên hard-code mọi nhãn nút, vì người chơi có thể **rebind** phím hoặc tay cầm có layout khác. Khi đó hãy lấy chuỗi display của binding phù hợp từ API như `InputAction.GetBindingDisplayString`, xét binding group/current device và cập nhật khi binding thay đổi.

**Lưu ý về touch:** Nếu game dùng On-Screen Controls giả lập gamepad, nhánh `gamepadScheme` sẽ hiển thị “Nút South: Nhảy” dù người chơi đang nhìn nút cảm ứng. Vì vậy UI nên có một biến **presentation mode** (Touch HUD, physical controller, KeyboardMouse) do hệ thống giao diện/thiết bị xác định, thay vì luôn dùng `currentControlScheme` để suy ra môi trường nhập liệu. Ví dụ trên chủ đích chỉ minh họa cách nghe scheme change cho keyboard/gamepad.

## 10. Chuyển Action Map khi mở menu và pause

Trong gameplay, người chơi cần `Move`/`Jump`/`Attack`. Khi mở Pause/Settings, menu cần `Navigate`/`Submit`/`Cancel`; nhân vật không được tiếp tục chạy do cần trái vẫn bị giữ.

Một thiết kế phổ biến:

```text
GamePhase.Playing
    PlayerInput.currentActionMap = Gameplay
    Move / Jump / Attack hoạt động
    |
    | Pause request
    v
GamePhase.Paused
    PlayerInput.currentActionMap = UI
    UI Navigate / Submit / Cancel hoạt động
    Move / Jump / Attack bị vô hiệu
    |
    | Resume button / UI Cancel request
    v
GamePhase.Playing
    PlayerInput.currentActionMap = Gameplay
```

### 10.1. Tạo map UI

Trong `GameControls.inputactions` tạo các action cơ bản cho **UI** theo cấu hình UI Input System đang dùng:

| UI action | Input thường dùng |
| --- | --- |
| `Navigate` (Vector2) | Gamepad D-pad/leftStick, các phím điều hướng. |
| `Submit` (Button) | Gamepad South, Enter hoặc Space khi đang focus UI. |
| `Cancel` (Button) | Gamepad East/Back, Esc tùy quy ước. |
| `Point` (Vector2) | Mouse position, Touchscreen position. |
| `Click` (Button) | Mouse leftButton, Touchscreen press. |
| `ScrollWheel` (Vector2) | Mouse scroll và thiết bị hỗ trợ tương ứng. |

Để UGUI hoạt động, `EventSystem` cần `InputSystemUIInputModule` có các tham chiếu action UI phù hợp. Có thể dùng bộ UI actions mặc định của module hoặc tự tạo actions, nhưng **phải đảm bảo các action mà module cần vẫn được enable trong những trạng thái UI thực sự sử dụng**. `PlayerInput` có property **UI Input Module** giúp liên kết module với action asset của player theo cấu hình.

Không giả định chỉ tạo map tên `UI` là UI module tự động nhận mọi binding. Hãy mở component và kiểm tra mục actions của module, EventSystem, Canvas, GraphicRaycaster, navigation/selectable trên các Button.

### 10.2. Ví dụ chuyển map

Tạo file **`InputMapSwitcher.cs`** và đặt trên GameObject điều phối input đã có reference tới PlayerInput và gameplay receiver:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class InputMapSwitcher : MonoBehaviour
{
    [SerializeField] private PlayerInput playerInput;
    [SerializeField] private PlayerActionReceiver receiver;

    public void EnterPause()
    {
        if (playerInput == null || receiver == null)
            return;

        if (playerInput.currentActionMap == null
            || playerInput.currentActionMap.name != "Gameplay")
            return;

        receiver.SetGameplayEnabled(false);
        playerInput.SwitchCurrentActionMap("UI");
    }

    public void ExitPause()
    {
        if (playerInput == null || receiver == null)
            return;

        if (playerInput.currentActionMap == null
            || playerInput.currentActionMap.name != "UI")
            return;

        playerInput.SwitchCurrentActionMap("Gameplay");
        receiver.SetGameplayEnabled(true);
    }
}
```

**Đây là adapter minh họa việc đổi map**, không phải game flow hoàn chỉnh. Một hệ thống thật nên gọi `EnterPause/ExitPause` khi state machine của vòng chơi thực sự chuyển `Playing ↔ Paused`, không để các nút UI tự thay đổi nhiều flag không đồng bộ. Lệnh chuyển map phải đi cùng việc hiển thị panel và quản lý `Time.timeScale` nếu game có pause simulation.

**Bẫy hay gặp:** `Pause` chỉ nằm trong map `Gameplay`. Sau khi chuyển sang `UI`, nhấn Esc/gamepad Start sẽ không gọi `Gameplay/Pause` nữa. Nếu muốn dùng cùng nút để **Resume**, phải có action tương ứng trong `UI` (ví dụ `Cancel`/`Resume`), hoặc action riêng **luôn được enable** ngoài hai map. Với nút UGUI Resume, `Button.onClick` có thể gọi game flow rồi game flow gọi `ExitPause`.

**Bẫy thứ hai:** `InputSystemUIInputModule` có thể vẫn cần nhận pointer/touch để vận hành On-Screen Controls khi gameplay đang hoạt động. Vì vậy không tắt cả UI module khi bật Gameplay map chỉ để “tránh điều hướng menu”; thay vào đó khóa những UI action như Submit/Navigate trên panel không hoạt động, quản lý focus và bảo đảm touch pointer cho nút ảo còn được xử lý.

## 11. Chuyển control scheme tường minh khi cần

Tự động đổi scheme tiện cho game một người. Khi cần **menu chọn thiết bị**, ghép tay cầm vào một player cụ thể hoặc kiểm soát rõ nguồn nhập, có thể đổi scheme bằng API PlayerInput:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class DeviceSchemeSelector : MonoBehaviour
{
    [SerializeField] private PlayerInput playerInput;

    public bool UseGamepad()
    {
        if (playerInput == null || Gamepad.current == null)
            return false;

        return playerInput.SwitchCurrentControlScheme(
            "Gamepad", Gamepad.current);
    }

    public bool UseKeyboardMouse()
    {
        if (playerInput == null || Keyboard.current == null)
            return false;

        // Scheme của ví dụ có Mouse optional.
        if (Mouse.current != null)
        {
            return playerInput.SwitchCurrentControlScheme(
                "KeyboardMouse", Keyboard.current, Mouse.current);
        }

        return playerInput.SwitchCurrentControlScheme(
            "KeyboardMouse", Keyboard.current);
    }
}
```

Ví dụ dùng `Gamepad.current` để minh họa lựa chọn thủ công trong game **một người**. Với nhiều người, phải chọn **đúng InputDevice thuộc người chơi được gán**, không dùng `Gamepad.current` toàn cục. Nếu On-Screen Controls đang tạo gamepad ảo, Gamepad.current có thể không phải tay cầm vật lý bạn muốn chọn.

Khi gọi `SwitchCurrentControlScheme`, tên scheme và tập device phải **tương thích** với cấu hình Control Schemes trong Input Actions asset. Method có thể trả `false` nếu không ghép được scheme yêu cầu. Đừng chuyển sang scheme không có thiết bị phù hợp rồi mong `Move` vẫn hoạt động.

**Không nên tự switch khi mọi giá trị input thay đổi:** điều này có thể khiến UI gợi ý nút nhảy liên tục giữa keyboard/gamepad nếu hai thiết bị cùng phát noise. Với game đơn, chọn auto-switch và điều chỉnh trải nghiệm; với game nhiều người, dùng pairing/thiết bị cố định hoặc cơ chế lựa chọn rõ.

## 12. Cách chọn hiển thị touch HUD

Khi phát hành Android/iOS, giao diện điều khiển ảo thường được bật theo chính sách nền tảng hoặc tùy chọn người chơi, rồi có thể bị ẩn nếu người chơi muốn dùng gamepad vật lý. Một ví dụ tối giản:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class TouchHudVisibility : MonoBehaviour
{
    [SerializeField] private GameObject touchControlsRoot;
    [SerializeField] private bool enableTouchUiInEditor;

    private void Start()
    {
        Refresh();
    }

    public void Refresh()
    {
        if (touchControlsRoot == null)
            return;

        bool deviceHasTouchscreen = Touchscreen.current != null;
        bool platformWantsTouch = Application.isMobilePlatform
            || enableTouchUiInEditor;

        touchControlsRoot.SetActive(
            platformWantsTouch && deviceHasTouchscreen);
    }
}
```

Đây là **chính sách khởi đầu theo nền tảng**, không phải nhận diện chính xác phương thức điều khiển hiện tại. Trên một số thiết bị có màn hình cảm ứng, người chơi vẫn có thể muốn dùng tay cầm hoặc bàn phím. Khi có setting “Touch Controls: On/Off/Auto”, game cần tôn trọng lựa chọn đó; có thể gọi `Refresh` sau thay đổi thiết bị/cấu hình.

Không dùng một check duy nhất `Gamepad.current != null` để ẩn touch HUD: gamepad ảo do chính các `OnScreenControls` tạo ra cũng có thể làm check đó thành `true`. Với hỗ trợ gamepad vật lý phức tạp, cần thiết kế chính sách dựa trên danh tính/nguồn device và player pairing; dùng Input Debugger để quan sát danh sách device thực tế.

### 12.1. Nhiều ngón tay và vùng chạm

Trong game di động, người chơi thường giữ một ngón trên OnScreenStick và dùng ngón khác nhấn Jump/Attack. Khi test cần:

- Hai thao tác cùng lúc có gửi đúng Move và Jump không?
- Kéo stick ra khỏi vùng gốc có được giới hạn/nhả đúng không?
- Chạm vào UI button có vô tình kích hoạt camera look hoặc attack lần thứ hai không?
- Vùng nút có đủ lớn trên thiết bị nhỏ, không chồng các vùng UI nhận pointer?
- Khi ứng dụng mất focus, nhận cuộc gọi hoặc chuyển orientation, các input held có được nhả/reset không?
- Canvas có xử lý safe area/notch, thay đổi độ phân giải và tỷ lệ màn hình?

Không nên dùng một thao tác chạm duy nhất để đồng thời chạy hai đường code (ví dụ `Button.onClick` gọi Jump và `OnScreenButton` cũng kích hoạt `Gameplay/Jump`); lựa chọn một luồng cho một ý định gameplay.

## 13. Device Lost, Regained và nhiều người chơi

### 13.1. Khi tay cầm bị rút ra giữa trận

PlayerInput cung cấp cơ chế theo dõi thiết bị được pair bị mất và kết nối lại. Với game một người, nên quyết định:

1. Dừng chuyển động đang giữ bằng cách **xóa cache `move`/jump** nếu input không còn hợp lệ.
2. Hiển thị thông báo “Controller disconnected” nếu game đang đòi tay cầm.
3. Cho phép người chơi chuyển sang bàn phím hoặc touch nếu nền tảng và binding hỗ trợ.
4. Khi thiết bị trở lại, cập nhật prompt đúng scheme và khôi phục gameplay theo state machine, không tự unpause nếu người chơi đang trong menu.

Với Invoke Unity Events, liên kết các thông báo Device Lost/Regained/Controls Changed mà package cung cấp tới một controller có trách nhiệm xử lý. Nếu dùng Invoke C Sharp Events, đăng ký/unsubscribe đúng vòng đời, không để event callback tới prefab đã bị hủy hoặc trả pool.

### 13.2. Multiplayer khác auto-switch một người

Trong local multiplayer, `PlayerInputManager` có thể tạo nhiều `PlayerInput` và ghép thiết bị riêng cho từng người. Khi có nhiều player, không thể mặc định mỗi người sẽ tự đổi giữa mọi Keyboard/Gamepad có mặt theo logic **một người**. Nếu không có quy tắc pairing, một thao tác gamepad có thể điều khiển sai nhân vật hoặc bị bỏ qua.

Các điểm cần thiết kế:

- Player nào sở hữu keyboard, mouse, gamepad hay nhóm touch UI?
- Có cho một keyboard điều khiển hai người không? Nếu có, binding/group phải tách rõ.
- Có cho một người dùng On-Screen Gamepad và người khác dùng tay cầm vật lý cùng lúc không? Hai device cùng loại cần pairing tường minh.
- UI Input Module của người chơi nào nhận Submit/Cancel và focus nào?
- Khi player disconnect/rejoin, action instances, UI và session cũ được xử lý ra sao?

Bài này là cấu hình **một PlayerInput**, không tự suy ra pairing multiplayer từ `Gamepad.current` hoặc tên control scheme.

## 14. Troubleshooting: nhập liệu không đổi như mong đợi

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và khắc phục |
| --- | --- | --- |
| WASD không làm nhân vật chạy | Default Map không phải Gameplay; composite thiếu binding hoặc đặt sai group. | Kiểm tra `PlayerInput.Actions`, `Default Map` và 2D Vector composite, binding `KeyboardMouse`. |
| Gamepad có kết nối nhưng không điều khiển | Scheme Gamepad chưa match; controller đang pair với player khác; action thiếu binding. | Mở Input Debugger và Inspector `PlayerInput.currentControlScheme/devices`; kiểm tra binding group. |
| Chuyển từ gamepad về keyboard không được | Tắt auto-switch, nhiều PlayerInput hoặc manual pairing cố định. | Kiểm tra `neverAutoSwitchControlSchemes`, số player active và thiết bị pair. |
| Nhân vật chạy mãi sau khi thả nút | Không xử lý `canceled` hoặc quên reset input khi disable/map change. | Xóa `move` khi canceled, OnDisable, pause và đổi scene. |
| Touch stick nhìn thấy nhưng Move = 0 | Thiếu OnScreenStick control path hoặc UI pointer không đến; Gamepad scheme/binding sai. | Kiểm tra `<Gamepad>/leftStick`, EventSystem/InputSystemUIInputModule và Input Debugger. |
| Chạm Jump làm UI Submit hoặc callback hai lần | Đồng thời `Button.onClick` và `OnScreenButton`, hoặc map UI còn nhận Submit. | Chọn một luồng gameplay; quản lý UI map, focus và navigation. |
| Trên mobile luôn hiện prompt gamepad | On-Screen Controls tạo Gamepad ảo. | UI prompt dùng presentation mode/tùy chọn touch, không chỉ currentControlScheme. |
| Gamepad vật lý khiến touch HUD biến mất | Code ẩn HUD chỉ vì `Gamepad.current != null`, kể cả gamepad ảo. | Phân biệt device thật/ảo và thiết kế chính sách UI. |
| Khi mở pause, Esc không Resume | Map Gameplay bị tắt, Pause action không ở map UI. | Thêm UI Cancel/Resume hoặc action luôn enable; kiểm tra UI module. |
| Hai player cùng phản hồi một gamepad | Code dùng action asset toàn cục hoặc `Gamepad.current` thay vì per-player. | Đọc từ PlayerInput instance và device pairing của từng player. |
| UI Button không nhận chạm | Sai EventSystem/Input Module, thiếu GraphicRaycaster hoặc raycast bị chặn. | Kiểm tra UGUI, Canvas, action Point/Click và các graphic phủ lên. |
| Có cảnh báo/trùng input giữa hệ cũ và mới | Cả Input Manager cũ và Input System cùng xử lý command. | Chọn luồng nhập liệu chính; loại bỏ lệnh đọc đôi. |
| Nhấn nút liên tục gây nhiều lệnh Jump | Cấu hình interaction/phases hoặc code không có guard state. | Chỉ phát yêu cầu ở pha phù hợp; controller kiểm tra trạng thái/cooldown. |
| Gamepad chạy Editor nhưng không chạy trên thiết bị đích | Hỗ trợ thiết bị, pairing, OS permission hoặc layout khác. | Test trên build đích và kiểm tra log/device detection thực tế. |

## 15. Quy trình kiểm thử từ Editor đến thiết bị thật

### 15.1. Ma trận thiết bị và ngữ cảnh

| Kịch bản | Thao tác | Kết quả cần kiểm tra |
| --- | --- | --- |
| Keyboard cơ bản | WASD, Space, Attack, Esc | `Move` nhận Vector2; Jump/Attack/Pause phát một yêu cầu đúng. |
| Gamepad vật lý | Gạt stick, D-pad, South/trigger/Start | Cùng gameplay action với keyboard, không cần code di chuyển riêng. |
| Chuyển thiết bị | Đang đi bằng keyboard rồi gạt stick gamepad; quay lại bấm W | Scheme/device hoạt động đúng theo chính sách, không mắc input held. |
| Gamepad disconnect | Rút tay cầm khi đang giữ stick | Không tiếp tục chạy vô hạn; có đường fallback hoặc thông báo. |
| Touch trên điện thoại | Kéo stick ảo, nhấn Jump bằng ngón khác | Hai đầu vào hoạt động đồng thời, không đụng nhầm UI. |
| Touch và gamepad vật lý | Cắm gamepad khi touch HUD đang hiển thị | Không nhầm gamepad ảo/vật lý, chính sách UI và pairing rõ ràng. |
| Pause và Resume | Giữ Move rồi mở menu; dùng Resume/Cancel | Nhân vật đứng yên, UI hoạt động, resume không giữ Vector2 cũ. |
| Scene reload | Đổi scene khi một nút còn giữ | Không còn callback tới component đã hủy, PlayerInput mới được khởi tạo đúng. |
| Touch safe area | Đổi orientation, máy có tai thỏ/cạnh bo | Các nút ảo không nằm ngoài vùng chạm hay bị che. |
| Nút rebind | Đổi Jump sang phím khác theo giao diện thiết kế | Nhận binding mới và cập nhật prompt đúng. |
| Player build | Chạy Android/iOS/PC trên thiết bị mục tiêu | Không có lỗi chỉ xảy ra ở build, input latency và FPS đạt mục tiêu. |

### 15.2. Sử dụng Input Debugger và Profiler

Unity có **Input Debugger** (thường ở **Window > Analysis > Input Debugger**) để xem các thiết bị mà Input System phát hiện, trạng thái control và sự kiện input. Khi On-Screen Controls hoạt động, dùng nó để quan sát thiết bị ảo thay vì suy luận từ tên scheme.

Dùng **Unity Profiler** khi:

- Nút touch phản hồi chậm nhưng input event đã được gửi đúng: có thể main thread, UI hoặc physics đang quá tải.
- Một UI Canvas quá phức tạp gây layout rebuild khi ngón tay kéo stick.
- Nhiều `MonoBehaviour.Update` đọc input/truy cập gameplay làm tăng CPU.
- Game spawn nhiều prefab/Animator khi người chơi nhấn nút, gây frame spike bị nhầm là input delay.

Tách **độ trễ phát hiện input** khỏi **độ trễ hiển thị kết quả**: một action có thể được Input System nhận đúng trong frame nhưng hệ thống physics, animation, rendering hoặc kết nối mạng khiến phản hồi tới người chơi xuất hiện muộn. Khi game nhắm 60 FPS, ngân sách trung bình của toàn frame khoảng 16,67 ms; phải đo trên thiết bị đích, không suy ra độ trễ từ Editor.

### 15.3. Checklist trước khi quyết định lỗi nằm ở input

1. **Device:** Input Debugger có thấy phím/gamepad/touch và giá trị control thay đổi không?
2. **Binding:** action và control path có đúng, đúng group của scheme hiện tại không?
3. **PlayerInput:** đúng Actions asset, Default Map, component enabled, device pairing?
4. **Notification:** method đúng chữ ký và Notification Behavior, event đã nối?
5. **Gameplay:** controller có bị khóa bởi pause, Dead/Stunned, cooldown hay UI focus không?
6. **UI/Physics/Render:** callback đã nhận nhưng hiệu ứng trễ vì frame time hoặc vòng physics?

Đi từ thiết bị → action → PlayerInput → gameplay → hình ảnh để tránh sửa nhầm material, animation hoặc code di chuyển khi lỗi thực tế chỉ là binding group.

## 16. Bài thực hành: cùng một prefab điều khiển trên PC và Android

**Bối cảnh giả định:** Một game Unity hành động 3D có một `Player` prefab. Game muốn chạy trên **PC bằng keyboard/mouse và gamepad**, trên **Android bằng touch hoặc tay cầm Bluetooth**. Nhân vật đi bằng Vector2 trên mặt phẳng XZ, nhảy khi nhấn nút, tấn công bằng nút riêng. UI có Ready, Gameplay HUD và Pause panel. Game cần một layout cảm ứng có cần ảo và ba nút Jump/Attack/Pause. Người chơi có thể mở Pause khi đang giữ Move.

**Yêu cầu:**

1. Thiết kế `GameControls.inputactions` với `Gameplay` và `UI`, xác định type/control type cho `Move`/`Jump`/`Attack`/`Pause`, ít nhất hai control schemes.
2. Nêu toàn bộ binding tối thiểu cho WASD, Space, chuột trái; left stick, buttonSouth, rightTrigger, start; đồng thời cho các On-Screen Controls.
3. Cấu hình `PlayerInput` trên prefab, chọn Notification Behavior và giải thích chữ ký của callback phù hợp.
4. Giải thích **vì sao OnScreenStick với `<Gamepad>/leftStick` không bắt buộc cần scheme `Touch`**, và khi nào phải dùng Touchscreen binding riêng.
5. Thiết kế đường Pause/Resume sao cho khi map Gameplay tắt vẫn có nút Resume/Cancel, không để nhân vật giữ giá trị Move cũ.
6. Đề xuất chính sách hiển thị nút cảm ứng khi kết nối gamepad Bluetooth; không dùng `Gamepad.current != null` như bằng chứng duy nhất có tay cầm vật lý.
7. Lập ít nhất **sáu test** trong đó có đa điểm chạm, hotplug gamepad, pause khi giữ stick, chạy trên Android, scene reload và UI focus.

### Gợi ý tự đối chiếu (chỉ đọc sau khi làm)

**(1)–(2)** `Move` là Value/Vector2, WASD 2D composite, gamepad leftStick; `Jump`, `Attack`, `Pause` là Button với các binding tương ứng. Scheme `KeyboardMouse` có Keyboard và Mouse theo chính sách; scheme `Gamepad` có Gamepad. Có thể thêm `Touch` nếu xây action đọc trực tiếp Touchscreen; không bắt buộc với On-Screen Controls giả lập Gamepad.

**(3)** `PlayerInput.Actions = GameControls`; `Default Map = Gameplay`; `Invoke Unity Events` gắn tới `OnMove(InputAction.CallbackContext)`, `OnJump(...)`... Nếu chọn Send Messages thì chữ ký thường là `InputValue`, không dùng lẫn.

**(4)** OnScreenStick/OnScreenButton phát vào `<Gamepad>/leftStick`, `<Gamepad>/buttonSouth`, `<Gamepad>/rightTrigger`, có thể trỏ cùng binding group Gamepad. Touch scheme riêng dành cho gesture hoặc touch actions đọc `Touchscreen` trực tiếp.

**(5)** GameFlow khóa movement, xóa cache `move`, chuyển `Gameplay → UI`; Resume từ `UI/Cancel` hoặc UI Button; trở lại Gameplay chỉ khi game phase đã Playing. UI Input Module vẫn cần hỗ trợ touch pointer trong những tình huống cần nhận nút ảo.

**(6)** Touch HUD hiển thị theo device thật và tùy chọn người chơi; không tự ẩn chỉ vì có Gamepad ảo. Khi gamepad vật lý kết nối, game có thể hỏi người chơi hoặc chuyển presentation mode, đồng thời kiểm tra pairing và nguồn input.

**(7)** Test keyboard, gamepad, chuyển qua lại, rút tay cầm khi giữ stick, multi-touch cần ảo + jump, pause/resume khi giữ di chuyển, kết nối Bluetooth khi touch HUD đang hiện, scene reload, Android build và kiểm tra Profiler. Điều kiện đạt là không input trùng, không mất điều khiển, không bắt sai thiết bị, UI và gameplay phản hồi đúng.

## 17. Checklist triển khai PlayerInput đa nền tảng

- [ ] Package **Input System** và **Active Input Handling** đã được cấu hình phù hợp; không đọc trùng qua hai hệ cũ/mới.
- [ ] Input Actions asset có map Gameplay/UI, action type và control type chính xác.
- [ ] `Move` có 2D Vector WASD và binding leftStick; Jump/Attack/Pause có đường cho keyboard/gamepad.
- [ ] Binding groups và Control Schemes được đặt tên rõ, đúng thiết bị yêu cầu/optional.
- [ ] `PlayerInput` trỏ đúng Actions asset, Default Map và Notification Behavior.
- [ ] C# callback đúng chữ ký cho kiểu notification; nhận `performed/canceled` và reset input phù hợp.
- [ ] Input Receiver chỉ chuyển **ý định điều khiển**; physics, animation và gameplay state nằm ở component/hệ thống phù hợp.
- [ ] OnScreenStick/Button có control path đúng `<Gamepad>/...`; UI có EventSystem/InputSystemUIInputModule và raycast hoạt động.
- [ ] Đã hiểu touch UI giả lập Gamepad **không đồng nghĩa** scheme Touch; gamepad ảo/vật lý được phân biệt khi cần.
- [ ] Có chính sách hiển thị touch HUD phù hợp nền tảng, thiết bị thực và lựa chọn của người chơi.
- [ ] Map UI có Submit/Cancel/Navigate/pointer input; pause/resume không khiến Gameplay giữ input cũ.
- [ ] Đã kiểm tra Device Lost/Regained, scheme change, pairing và trường hợp nhiều PlayerInput nếu hỗ trợ multiplayer.
- [ ] Nhãn nút bấm có thể cập nhật khi control scheme/binding thực sự thay đổi; không hard-code prompt cho mọi tay cầm.
- [ ] Đã thử multi-touch, safe area, orientation, scene reload, hotplug gamepad và player build trên thiết bị đích.
- [ ] Khi input cảm giác trễ, đã dùng Input Debugger/Profiler để tách vấn đề input khỏi CPU, physics, UI và rendering.

**Ghi nhớ:** `PlayerInput` giúp một nhân vật tiếp nhận các **ý định gameplay thống nhất** từ nhiều thiết bị thông qua Input Actions, binding và control scheme. Với cảm ứng, cần chọn rõ giữa **điều khiển ảo giả lập Gamepad** và **xử lý Touchscreen trực tiếp**; đừng coi tên scheme là bằng chứng về thiết bị vật lý. Khi tách input khỏi gameplay, quản lý UI/action maps và kiểm chứng device pairing trên nền tảng thật, cùng một prefab có thể phục vụ PC, tay cầm và di động mà không nhân ba logic điều khiển.

## Tài liệu tham khảo

- [Unity Input System Manual — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/PlayerInput.html): Actions, default map, notification behavior, pairing và control scheme.
- [Unity Input System Manual — Actions](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Actions.html): action maps, phases, enabling/disabling và callback.
- [Unity Input System Manual — Bindings](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/ActionBindings.html): composite 2D Vector, binding groups và control schemes.
- [Unity Input System Manual — On-Screen Controls](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/OnScreen.html): OnScreenStick, OnScreenButton và thiết bị ảo.
- [Unity Input System Manual — UI Support](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/UISupport.html): InputSystemUIInputModule và UI action bindings.
- [Unity Input System Manual — Touch](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Touch.html): Touchscreen, EnhancedTouch và touch input.
- [Unity Input System Manual — Devices](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Devices.html): phát hiện và thay đổi thiết bị.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): phân tích frame time, UI, physics và CPU trên thiết bị mục tiêu.

> Tên menu và chi tiết `PlayerInput`, On-Screen Controls, control scheme và InputSystemUIInputModule có thể thay đổi theo phiên bản Unity/Input System package. Bài này dùng quy ước phổ biến của Input System 1.x; khi triển khai thực tế hãy đối chiếu tài liệu đúng phiên bản package đã cài và kiểm thử trên player build của PC/Android/iOS đang hỗ trợ.
