# Xử lý kết nối hoặc ngắt thiết bị và thay đổi sơ đồ điều khiển trong Unity

## 1. Vấn đề thực tế và mục tiêu

Trong một game phát triển bằng **Unity**, người chơi có thể bắt đầu bằng bàn phím/chuột, cắm tay cầm khi đang chơi, rút tay cầm do hết pin, hoặc đổi từ thiết bị này sang thiết bị khác ở menu Pause. Với game nhiều người chơi cùng máy, mỗi tay cầm còn phải được gán đúng nhân vật. Nếu code chỉ giả định luôn có một `Gamepad.current`, trò chơi dễ giữ hướng di chuyển cũ, hiển thị sai gợi ý phím, chuyển thiết bị của người chơi khác hoặc không cho người chơi tiếp tục khi thiết bị ngắt.

Trong chương **Nhập liệu** của module `GAME_UNITY`, bài này sử dụng **Input System package** mới của Unity (namespace `UnityEngine.InputSystem`), kết hợp `GameObject`, `MonoBehaviour`, giao diện và scene. Nội dung không dùng `Input.GetKeyDown` của **Legacy Input Manager** làm cơ chế xử lý chính.

Sau bài học, bạn có thể:

- Phân biệt **thiết bị nhập liệu**, **input binding**, **control scheme**, **action map** và **thiết bị đã ghép với người chơi**.
- Theo dõi việc thêm, gỡ, ngắt kết nối, kết nối lại và đổi cấu hình thiết bị.
- Nhận sự kiện mất/khôi phục thiết bị của **đúng PlayerInput** và cập nhật lời nhắc điều khiển theo sơ đồ hiện tại.
- Chuyển giữa điều khiển bàn phím/chuột và tay cầm theo yêu cầu, đồng thời phân biệt thao tác này với đổi action map Gameplay/UI.
- Xử lý ngắt thiết bị an toàn đối với di chuyển, menu, pause, local multiplayer và object lifecycle.
- Tạo scene thử nghiệm và ma trận kiểm tra khi kết nối thiết bị thay đổi giữa lúc chơi.

**Phạm vi phiên bản:** Tên API và cách cấu hình dưới đây dùng các thành phần phổ biến của Input System 1.x. Menu trong Editor và một số tùy chọn có thể khác theo phiên bản Unity/package; hãy kiểm tra phiên bản đang dùng trong Package Manager và tài liệu API đi kèm.

## 2. Thiết lập Input System và thiết kế Input Actions Asset

### 2.1. Chuẩn bị dự án

1. Mở **Window → Package Manager** và cài hoặc xác nhận đã có package **Input System**.
2. Trong **Project Settings → Player → Active Input Handling**, chọn **Input System Package (New)** hoặc **Both** nếu dự án cần tương thích với hệ nhập liệu cũ. Một số phiên bản Editor yêu cầu khởi động lại khi thay đổi tùy chọn.
3. Tạo `Input Actions Asset`, ví dụ `PlayerControls.inputactions`, bằng menu Create thích hợp trong Project.
4. Mở trình chỉnh sửa Input Actions, cấu hình action map, action, binding và control scheme.
5. Tạo GameObject `Player`, thêm component `PlayerInput` và gán asset trên vào trường **Actions**.

### 2.2. Ví dụ thiết kế action

| Action map | Action | Kiểu action | Binding bàn phím/chuột | Binding gamepad |
| --- | --- | --- | --- | --- |
| `Gameplay` | `Move` | `Value / Vector2` | Composite `2D Vector` từ W/A/S/D | `<Gamepad>/leftStick` |
| `Gameplay` | `Jump` | `Button` | `<Keyboard>/space` | `<Gamepad>/buttonSouth` |
| `Gameplay` | `Attack` | `Button` | `<Mouse>/leftButton` | `<Gamepad>/rightTrigger` |
| `UI` | `Navigate` | `Value / Vector2` | Phím mũi tên hoặc W/A/S/D | `<Gamepad>/dpad` / stick phù hợp |
| `UI` | `Submit` | `Button` | Enter | `<Gamepad>/buttonSouth` |
| `UI` | `Cancel` | `Button` | Escape | `<Gamepad>/buttonEast` |

Các binding là ví dụ; nếu dùng `InputSystemUIInputModule`, hãy nối **đúng action của UI module** với Input Actions Asset. Đừng mặc định chỉ cần tạo map `UI` là EventSystem sẽ tự sử dụng nó. Cân nhắc hành động `Pause` hoạt động trong cả trạng thái Gameplay và menu, hoặc tạo một tuyến nhập liệu riêng luôn có khả năng mở/đóng menu.

### 2.3. Tạo control scheme

Tạo hai control scheme **có tên chính xác** sau:

- `KeyboardMouse`: yêu cầu `Keyboard` và `Mouse`. Nhóm binding bàn phím/chuột vào scheme này.
- `Gamepad`: yêu cầu `Gamepad`. Nhóm binding tay cầm vào scheme này.

Nếu gameplay thực tế chỉ cần bàn phím, bạn có thể tạo scheme `Keyboard` không yêu cầu Mouse; **đừng khai báo Mouse là thiết bị bắt buộc nếu game không thật sự cần**. Tương tự, trên mobile hoặc XR, cần thiết kế scheme và UI phù hợp với Touchscreen/XR controllers thay vì ép chúng vào scheme Gamepad.

Trên `PlayerInput`, chọn action asset, **Default Action Map = Gameplay**, và một default control scheme nếu cần. Không buộc thiết lập default scheme trỏ tới thiết bị chưa có; Unity cần tìm được các thiết bị đáp ứng yêu cầu của scheme để ghép thành công.

## 3. Năm khái niệm rất dễ bị nhầm

| Khái niệm | Giải thích | Ví dụ |
| --- | --- | --- |
| **InputDevice** | Một thiết bị mà Input System nhận diện | `Keyboard.current`, `Mouse.current`, `Gamepad.all[0]` |
| **Binding** | Đường nối từ control cụ thể tới action | `<Keyboard>/space` → Jump |
| **Control scheme** | Tập binding và yêu cầu về loại thiết bị cho một kiểu điều khiển | `KeyboardMouse` hoặc `Gamepad` |
| **Action map** | Nhóm hành động phục vụ một ngữ cảnh ứng dụng | `Gameplay`, `UI`, `Vehicle` |
| **Device pairing / InputUser** | Quan hệ thiết bị được gán cho một người chơi | Gamepad A điều khiển Player 1, Gamepad B điều khiển Player 2 |

**Đổi control scheme** là đổi thiết bị/binding đang dùng: từ bàn phím sang gamepad. **Đổi action map** là đổi ngữ cảnh hành động: từ chạy/nhảy sang điều hướng menu. Có thể thay scheme mà vẫn ở map Gameplay, hoặc mở map UI trong khi vẫn dùng cùng gamepad.

`PlayerInput.currentControlScheme` trả tên scheme đang dùng (hoặc `null` nếu không có scheme đang được xác định); `PlayerInput.currentActionMap` cho biết map đang được component quản lý; `PlayerInput.devices` là những thiết bị đang ghép với **người chơi đó**, không phải tất cả thiết bị cắm vào máy.

Ví dụ:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class InputStateLog : MonoBehaviour
{
    [SerializeField] private PlayerInput _player;

    [ContextMenu("Log Player Input State")]
    private void PrintState()
    {
        if (_player == null)
        {
            Debug.LogWarning("Chưa gán PlayerInput.", this);
            return;
        }

        string scheme = _player.currentControlScheme ?? "(none)";
        string map = _player.currentActionMap != null
            ? _player.currentActionMap.name : "(none)";

        Debug.Log("Scheme=" + scheme +
                  ", Map=" + map +
                  ", Paired device count=" + _player.devices.Count, this);
    }
}
```

Tại một thời điểm hệ thống có thể thấy **hai gamepad** trong `Gamepad.all` nhưng Player 1 chỉ được ghép một gamepad. Vì thế việc một thiết bị có mặt trong Input System chưa đủ chứng minh thiết bị đó là của nhân vật cần điều khiển.

## 4. Tự động chuyển sơ đồ: khi nào Unity thực hiện?

Với cấu hình **một PlayerInput** và không bật cơ chế người chơi mới tham gia (joining), `PlayerInput` thường có thể **tự đổi control scheme** khi người chơi sử dụng thiết bị khác, với các điều kiện:

1. Input Actions Asset có khai báo control scheme phù hợp.
2. Các yêu cầu thiết bị của scheme được đáp ứng (ví dụ `KeyboardMouse` cần cả Keyboard lẫn Mouse nếu chúng được đánh dấu required).
3. `PlayerInput.neverAutoSwitchControlSchemes` không được đặt `true`.
4. Hệ thống nhận **hoạt động nhập liệu đủ điều kiện** từ thiết bị mới, không phải chỉ thấy thiết bị vừa cắm.

**Cắm gamepad chưa chắc đổi ngay scheme.** Sau khi cắm, nếu người chơi vẫn dùng bàn phím, scheme có thể giữ nguyên. Khi người chơi tác động stick hoặc nút trên gamepad hợp lệ, PlayerInput mới thử chuyển. Chuyển đổi cũng có thể thất bại nếu thiếu thiết bị required hoặc binding của scheme không tương thích.

Khi **nhiều PlayerInput cùng hoạt động** hoặc cơ chế join từ `PlayerInputManager` đang bật, tính năng tự chuyển qua sử dụng thiết bị chưa ghép sẽ bị hạn chế/tắt để tránh nhầm thiết bị giữa người chơi. Lúc đó cần một luồng **join/pair/reassign** riêng.

| Tình huống | Điều cần làm |
| --- | --- |
| Game đơn người chơi, cho phép đổi thiết bị tự nhiên | Khai báo control schemes, giữ auto-switch và theo dõi sự kiện `onControlsChanged` |
| Game đơn người chơi, người chơi chọn thiết bị trong Settings | Có thể đặt `neverAutoSwitchControlSchemes = true`, gọi chuyển scheme thủ công |
| Local multiplayer, mỗi người một tay cầm | Dùng `PlayerInputManager` hoặc API ghép thiết bị rõ ràng, không lấy bừa `Gamepad.current` |
| Người chơi chuyển Gameplay ↔ UI | Chuyển action map, **không cần đổi control scheme** |
| Đổi bố cục bàn phím hoặc rebind nút | Cập nhật prompt/phím hiển thị; không mặc định đó là đổi loại thiết bị |

## 5. Theo dõi thay đổi thiết bị ở mức toàn hệ thống

`InputSystem.onDeviceChange` nhận cặp tham số `(InputDevice device, InputDeviceChange change)` khi thiết bị xuất hiện, bị gỡ, thay đổi cấu hình hoặc trạng thái khác. Nó là **sự kiện toàn hệ thống**, hữu ích cho diagnostics và menu quản lý thiết bị.

### 5.1. Các loại thay đổi cần biết

| `InputDeviceChange` | Ý nghĩa thực tế |
| --- | --- |
| `Added` | Thiết bị được thêm vào danh sách đang quản lý |
| `Removed` | Thiết bị bị gỡ khỏi danh sách; có thể do unplug hoặc code chủ động remove |
| `Disconnected` | Input System ghi nhận thiết bị bị ngắt và có thể giữ thông tin để tái nhận diện |
| `Reconnected` | Thiết bị trước đó bị ngắt được phát hiện lại và tái sử dụng theo cơ chế Input System |
| `ConfigurationChanged` | Cấu hình thiết bị thay đổi, ví dụ layout bàn phím hoặc gán thiết bị của OS |
| `Disabled` / `Enabled` | Một thiết bị bị vô hiệu hóa/kích hoạt lại |
| `UsageChanged` | Nhãn usage của thiết bị thay đổi, có thể gặp ở XR và các hệ thống đặc thù |

Một lần rút/cắm có thể tạo **nhiều notification** như `Removed` và `Disconnected` hoặc `Added` và `Reconnected`; không xây logic gameplay dựa vào giả định một thao tác vật lý tương ứng đúng một event. Tùy nền tảng, driver, kết nối Bluetooth và package version, một thiết bị được cắm lại có thể trông giống thiết bị mới, không phải cùng ID.

### 5.2. Script theo dõi diagnostic

Tạo file `DeviceChangeLogger.cs`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

namespace MiniRunner.Input
{
    public sealed class DeviceChangeLogger : MonoBehaviour
    {
        private void OnEnable()
        {
            InputSystem.onDeviceChange += HandleDeviceChange;
        }

        private void OnDisable()
        {
            InputSystem.onDeviceChange -= HandleDeviceChange;
        }

        private void HandleDeviceChange(
            InputDevice device, InputDeviceChange change)
        {
            switch (change)
            {
                case InputDeviceChange.Added:
                case InputDeviceChange.Removed:
                case InputDeviceChange.Disconnected:
                case InputDeviceChange.Reconnected:
                case InputDeviceChange.ConfigurationChanged:
                    Debug.Log(
                        "Device: " + device.displayName +
                        " | Change: " + change, this);
                    break;
            }
        }
    }
}
```

Script dùng `OnEnable/OnDisable` để không để lại subscription sau khi GameObject bị tắt hoặc scene bị gỡ. Đây là logger dành cho phát triển; không in log cho mọi event trạng thái thiết bị hoặc mọi frame trong bản phát hành.

**Quan trọng:** Khi logger thấy một Gamepad bị `Removed`, chưa đủ căn cứ để khóa gameplay **mọi người chơi**. Phải biết thiết bị bị mất có được ghép với PlayerInput đang xét hay không. Việc đó phù hợp hơn với sự kiện ở cấp người chơi.

## 6. Xử lý mất/khôi phục thiết bị ở mức PlayerInput

### 6.1. Ba sự kiện theo đúng người chơi

`PlayerInput` hỗ trợ:

- `onDeviceLost`: thiết bị đang ghép với người chơi trở nên không khả dụng. Thường được dùng để mở cảnh báo “Controller disconnected”, tạm khóa điều khiển của người đó và xóa input đang giữ.
- `onDeviceRegained`: người chơi đã lấy lại thiết bị bị mất hoặc thiết bị tương đương theo cơ chế pairing. Có thể đóng cảnh báo sau khi kiểm tra trạng thái đầu vào hợp lệ.
- `onControlsChanged`: tập thiết bị/binding đang dùng thay đổi; có thể do đổi scheme, ghép thiết bị mới, rebind hoặc thay đổi layout bàn phím. Dùng để cập nhật gợi ý nút và thông tin thiết bị.

Các **C# event** trên chỉ được phát khi `PlayerInput.notificationBehavior` được đặt thành **Invoke C Sharp Events** (`PlayerNotifications.InvokeCSharpEvents`). Nếu chọn **Invoke Unity Events**, hãy nối các UnityEvent tương ứng trong Inspector; nếu chọn **Send Messages**, hãy dùng đúng callback message của chế độ đó. Không cấu hình một chế độ nhưng chờ callback của chế độ khác tự chạy.

### 6.2. Script hiển thị trạng thái người chơi

Tạo `PlayerDeviceStatus.cs`. Ví dụ dùng `UnityEngine.UI.Text` (uGUI) và một GameObject panel; nếu game dùng TextMeshPro/UI Toolkit thì chỉ thay lớp view.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace MiniRunner.Input
{
    public sealed class PlayerDeviceStatus : MonoBehaviour
    {
        [SerializeField] private PlayerInput _player;
        [SerializeField] private Text _schemeLabel;
        [SerializeField] private GameObject _lostDevicePanel;

        private bool _deviceLost;

        private void OnEnable()
        {
            if (_player == null)
            {
                Debug.LogError("Thiếu PlayerInput.", this);
                enabled = false;
                return;
            }

            _player.onDeviceLost += HandleDeviceLost;
            _player.onDeviceRegained += HandleDeviceRegained;
            _player.onControlsChanged += HandleControlsChanged;

            RefreshView();
        }

        private void OnDisable()
        {
            if (_player == null)
            {
                return;
            }

            _player.onDeviceLost -= HandleDeviceLost;
            _player.onDeviceRegained -= HandleDeviceRegained;
            _player.onControlsChanged -= HandleControlsChanged;
        }

        private void HandleDeviceLost(PlayerInput player)
        {
            _deviceLost = true;
            Debug.LogWarning(
                "Player " + player.playerIndex + " mất thiết bị.", this);
            RefreshView();
        }

        private void HandleDeviceRegained(PlayerInput player)
        {
            _deviceLost = false;
            Debug.Log(
                "Player " + player.playerIndex + " đã nhận lại thiết bị.", this);
            RefreshView();
        }

        private void HandleControlsChanged(PlayerInput player)
        {
            // Không giả định mọi lần thay đổi controls đều là đổi scheme.
            Debug.Log(
                "Controls changed, scheme=" +
                (player.currentControlScheme ?? "(none)"), this);
            RefreshView();
        }

        private void RefreshView()
        {
            if (_player == null)
            {
                return;
            }

            string scheme = _player.currentControlScheme ?? "(none)";

            if (_schemeLabel != null)
            {
                _schemeLabel.text = "Input: " + scheme;
            }

            if (_lostDevicePanel != null)
            {
                _lostDevicePanel.SetActive(_deviceLost);
            }
        }
    }
}
```

**Cấu hình trong Inspector:** đặt **PlayerInput → Behavior = Invoke C Sharp Events**, gắn `PlayerDeviceStatus` vào GameObject **vẫn hoạt động khi cần hiển thị cảnh báo**, kéo reference `PlayerInput`, Text và panel vào các field. Panel không được là parent chứa chính script theo dõi, vì nếu panel bị `SetActive(false)` thì script có thể ngừng nhận sự kiện.

Đoạn mẫu giữ cảnh báo cho đến khi sự kiện **DeviceRegained** xuất hiện. Trong game thật, có thể cho người chơi **chọn một control scheme khác còn khả dụng**. Khi việc chuyển sang thiết bị thay thế đã thành công, controller/menu phải có quy tắc rõ để xác nhận đã phục hồi và đóng cảnh báo; chỉ nhận `onControlsChanged` chưa chắc chứng tỏ mọi yêu cầu thiết bị đã được đáp ứng.

## 7. Chuyển control scheme thủ công

Khi trò chơi cần người chơi chọn “Use Gamepad” hoặc “Use Keyboard & Mouse” trong Settings, `PlayerInput.SwitchCurrentControlScheme` là API thích hợp.

### 7.1. Script ví dụ cho game một người chơi

Tạo file `ControlSchemeSelector.cs`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

namespace MiniRunner.Input
{
    public sealed class ControlSchemeSelector : MonoBehaviour
    {
        [SerializeField] private PlayerInput _player;

        public void UseGamepad()
        {
            if (_player == null || Gamepad.current == null)
            {
                Debug.LogWarning("Chưa có PlayerInput hoặc gamepad.", this);
                return;
            }

            // Tên phải khớp control scheme trong Input Actions Asset.
            _player.SwitchCurrentControlScheme(
                "Gamepad", Gamepad.current);
        }

        public void UseKeyboardMouse()
        {
            if (_player == null ||
                Keyboard.current == null ||
                Mouse.current == null)
            {
                Debug.LogWarning(
                    "Cần Keyboard và Mouse cho KeyboardMouse scheme.", this);
                return;
            }

            _player.SwitchCurrentControlScheme(
                "KeyboardMouse", Keyboard.current, Mouse.current);
        }
    }
}
```

Nếu nhóm dùng tên `Keyboard&Mouse` thay vì `KeyboardMouse`, hãy sửa **chuỗi truyền vào** trùng với tên trong asset. Khi gọi overload có **tên scheme**, Unity dùng tập thiết bị được truyền cho scheme đó và thay đổi pairing phù hợp; tham số không phải chỉ là tên hiển thị UI.

**Giới hạn quan trọng:** Script này được thiết kế cho **một PlayerInput**. `Gamepad.current` là thiết bị “current” toàn hệ thống, **không phải tay cầm được xác nhận thuộc Player 1**. Trong local multiplayer, lấy thiết bị đã pair cho từng người, dùng `PlayerInputManager` hoặc hệ thống chọn thiết bị để tránh cướp tay cầm của người khác. Không gọi scheme mới bằng một gamepad đang thuộc người chơi khác nếu gameplay không cho phép chia sẻ.

Để cưỡng bức người chơi phải bấm chọn trong Settings, có thể bật `_player.neverAutoSwitchControlSchemes = true` tại khâu thiết lập. Nếu muốn ưu tiên tự động chuyển theo hoạt động thiết bị ở game một người chơi, để thuộc tính này là `false` và chỉ dùng selector khi có yêu cầu cụ thể.

### 7.2. Action map không phải control scheme

Để tắt input gameplay trong menu, dùng:

```csharp
// PlayerInput vẫn giữ KeyboardMouse hoặc Gamepad hiện tại.
playerInput.SwitchCurrentActionMap("UI");

// Khi đóng menu và muốn nhận lại lệnh di chuyển.
playerInput.SwitchCurrentActionMap("Gameplay");
```

`SwitchCurrentActionMap` chuyển tập action đang được `PlayerInput` quản lý. Nó **không đổi bộ thiết bị**, không tạo scheme mới và không bảo đảm EventSystem đang dùng đúng UI actions. Nếu project dùng `InputSystemUIInputModule`, phải cấu hình module và cân nhắc cách chia action giữa UI/gameplay, đặc biệt khi có nhiều PlayerInput.

Để **tắt toàn bộ input của một PlayerInput**, có `DeactivateInput()` và `ActivateInput()`; đừng nhầm với việc tắt GameObject chứa PlayerInput. Khi cần cho người chơi điều hướng menu sau khi mất tay cầm, tránh vô hiệu hóa luôn tuyến input duy nhất dẫn tới nút chọn thiết bị/Resume.

## 8. Xử lý an toàn khi thiết bị ngắt giữa lúc gameplay

### 8.1. Tránh giữ lại input cũ

Một bug thường thấy: người chơi giữ stick sang phải, rồi gamepad mất kết nối. Script điều khiển lưu `Vector2(1,0)` từ callback `performed` nhưng không nhận được `canceled` như kỳ vọng, khiến nhân vật tiếp tục đi sang phải.

Có thể áp dụng ba lớp bảo vệ:

1. Khi nhận `onDeviceLost`, **xóa cache input** (`move = Vector2.zero`, bỏ trạng thái nút đang giữ).
2. Ngăn nhận lệnh gameplay mới cho người chơi bị ảnh hưởng cho tới khi khôi phục hoặc chuyển thiết bị thành công.
3. Nếu code đọc input bằng polling, sử dụng `InputAction.ReadValue<Vector2>()` từ **actions thuộc PlayerInput của người đó**, và kiểm tra action map/device lifecycle; không trộn `Gamepad.current` toàn hệ thống vào logic điều khiển riêng.

### 8.2. Ví dụ adapter di chuyển xóa input khi mất thiết bị

Tạo file `PlayerMoveInput.cs`. Ví dụ chỉ lưu vector đầu vào cho hệ thống chuyển động; bản thân adapter không điều khiển Rigidbody, tránh trộn trách nhiệm vật lý với xử lý mất thiết bị.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

namespace MiniRunner.Input
{
    public sealed class PlayerMoveInput : MonoBehaviour
    {
        [SerializeField] private PlayerInput _player;

        private InputAction _moveAction;
        private Vector2 _move;
        private bool _blockedByDeviceLoss;

        public Vector2 Move => _blockedByDeviceLoss
            ? Vector2.zero : _move;

        private void OnEnable()
        {
            if (_player == null || _player.actions == null)
            {
                Debug.LogError("Thiếu PlayerInput/Input Actions.", this);
                enabled = false;
                return;
            }

            _moveAction = _player.actions.FindAction(
                "Gameplay/Move", throwIfNotFound: false);

            if (_moveAction == null)
            {
                Debug.LogError("Không có Gameplay/Move.", this);
                enabled = false;
                return;
            }

            _moveAction.performed += HandleMove;
            _moveAction.canceled += HandleMoveCanceled;
            _player.onDeviceLost += HandleDeviceLost;
            _player.onDeviceRegained += HandleDeviceRegained;
        }

        private void OnDisable()
        {
            if (_moveAction != null)
            {
                _moveAction.performed -= HandleMove;
                _moveAction.canceled -= HandleMoveCanceled;
            }

            if (_player != null)
            {
                _player.onDeviceLost -= HandleDeviceLost;
                _player.onDeviceRegained -= HandleDeviceRegained;
            }

            _move = Vector2.zero;
        }

        private void HandleMove(InputAction.CallbackContext context)
        {
            if (!_blockedByDeviceLoss)
            {
                _move = context.ReadValue<Vector2>();
            }
        }

        private void HandleMoveCanceled(InputAction.CallbackContext context)
        {
            _move = Vector2.zero;
        }

        private void HandleDeviceLost(PlayerInput player)
        {
            _blockedByDeviceLoss = true;
            _move = Vector2.zero;
        }

        private void HandleDeviceRegained(PlayerInput player)
        {
            _blockedByDeviceLoss = false;
            _move = Vector2.zero;
        }

        // Chỉ gọi sau khi người chơi chủ động chọn lại thiết bị
        // và hệ điều phối đã xác nhận control scheme hợp lệ.
        public void ConfirmAlternativeDevice()
        {
            _blockedByDeviceLoss = false;
            _move = Vector2.zero;
        }
    }
}
```

Script di chuyển thực có thể đọc `moveInput.Move` trong `Update` hoặc `FixedUpdate` theo chính sách, rồi áp dụng vận tốc/`Rigidbody2D.MovePosition` tại nơi phù hợp. Đối với game 3D, dùng adapter dịch vụ đầu vào tương tự nhưng đổi hệ thống physics.

**Điểm chủ ý:** Nếu người chơi mất gamepad và chuyển hẳn sang KeyboardMouse qua menu, không phải lúc nào cũng có `onDeviceRegained` của gamepad cũ. Sau khi luồng chọn device đã hoàn thành và xác nhận pairing mới, gọi `ConfirmAlternativeDevice()` của adapter. Không gọi hàm này chỉ vì thấy một notification toàn hệ thống `Added`.

### 8.3. Mở bảng cảnh báo mà không làm mất đường quay lại

Mẫu UX có thể gồm:

- Thông báo “Tay cầm của Player 1 đã ngắt”.
- Nút “Kết nối lại” để tiếp tục quan sát event `onDeviceRegained`.
- Với game một người: nút “Dùng bàn phím/chuột” gọi `UseKeyboardMouse`, sau khi thành công mới xác nhận fallback.
- Với game nhiều người: yêu cầu người chơi đó bấm nút trên thiết bị chưa ghép hoặc quay lại màn hình gán tay cầm.

Nếu game cho pause toàn bộ khi tay cầm bị mất, nhớ giữ hệ nhập liệu cho menu hoạt động. `Time.timeScale = 0` chỉ dừng scaled gameplay; callback UI vẫn phải đi qua action map và module giao diện còn active. Nếu đang multiplayer, pause toàn bộ trận vì **một** người mất gamepad có thể không hợp lý; cân nhắc dừng riêng nhân vật, chế độ chờ join hoặc bỏ phiếu pause.

## 9. Gợi ý phím và thông tin hiển thị theo sơ đồ điều khiển

Khi `onControlsChanged` được gọi, UI nên làm mới các biểu tượng hoặc tên phím. Cách đơn giản trong game mẫu:

```csharp
// Đặt trong callback xử lý PlayerInput onControlsChanged.
string scheme = player.currentControlScheme;

if (scheme == "Gamepad")
{
    // Ví dụ hiển thị "A / Cross / South button" tùy nền tảng.
}
else if (scheme == "KeyboardMouse")
{
    // Ví dụ hiển thị "Space" để nhảy.
}
```

Trong sản phẩm thật, tránh hardcode “A” cho mọi gamepad: nhãn phím trên các loại tay cầm và nền tảng có thể khác nhau. `InputAction.GetBindingDisplayString(...)` có thể lấy tên binding đã được đổi lại, nhưng cần chọn **binding phù hợp control scheme hiện tại** và biểu tượng theo loại thiết bị. Với rebinding, có thể lưu/đọc binding overrides bằng API của Input Actions (ví dụ `SaveBindingOverridesAsJson` và `LoadBindingOverridesFromJson`) theo cơ chế lưu hồ sơ người chơi.

Sự kiện `onControlsChanged` có thể xảy ra khi **keyboard layout thay đổi** hoặc người chơi **rebind phím**, dù tên `currentControlScheme` vẫn như cũ. Vì vậy **không chỉ cập nhật prompt khi chuỗi scheme đổi**.

Ngoài UI gợi ý, xem xét:

- **Rung tay cầm (haptics):** dừng hoặc reset haptics khi thiết bị mất hoặc khi chuyển sang input khác; không giả định lệnh rung còn gửi được qua thiết bị đã ngắt.
- **Accessibility:** tránh yêu cầu một nút hoặc thiết bị duy nhất nếu game cho phép lựa chọn/rebind.
- **Localization:** lời nhắc thiết bị được dịch; tên key/binding lấy từ API khi có thể.
- **Touch/mobile:** nút ảo có thể được gắn qua On-screen Controls, song cảm ứng không mặc định tương đương Gamepad vật lý ở mọi sơ đồ.
- **UI focus:** khi scheme đổi từ chuột sang gamepad, cần kiểm tra đối tượng đang được EventSystem chọn để navigation không bị “mất tiêu điểm”.

## 10. Multiplayer: quyền sở hữu và ghép thiết bị

`PlayerInput` gắn với một `InputUser`, giúp mỗi người có tập thiết bị/binding riêng. `PlayerInputManager` hỗ trợ workflow nhiều người cùng máy như join bằng nút, tạo player từ prefab và cấu hình split-screen khi cần.

### 10.1. Ví dụ trách nhiệm theo player

```text
Input System (thiết bị hiện có)
├── Gamepad 1 ──paired──→ PlayerInput P1 ──→ Character P1
├── Gamepad 2 ──paired──→ PlayerInput P2 ──→ Character P2
└── Keyboard / Mouse (chưa ghép hoặc thuộc player được chọn)
```

Nếu Gamepad 2 rút ra:

1. Logger `InputSystem.onDeviceChange` có thể thấy sự kiện toàn hệ thống.
2. `PlayerInput P2` phát `onDeviceLost` nếu mất thiết bị đã ghép.
3. Adapter điều khiển của P2 xóa vector đang giữ; bảng thông báo chỉ xuất hiện ở vùng UI của P2.
4. P1 vẫn tiếp tục bằng Gamepad 1; không tự chuyển P1 sang Gamepad 2 hoặc bàn phím nếu không có policy.
5. Khi gamepad được ghép lại hoặc P2 chọn thiết bị thay thế, khôi phục riêng P2.

**Không dùng `Gamepad.current` làm tiêu chí xác định “thiết bị của player hiện tại”** trong game nhiều người. Thiết bị vừa được dùng có thể trở thành “current” mà không phải của P1. Hãy dùng danh sách `playerInput.devices` hoặc luồng pairing đã cấu hình. Với `InputUser.onChange`, bạn có thể theo dõi trực tiếp `DeviceLost`, `DeviceRegained` và `ControlSchemeChanged` ở cấp user khi cần logic sâu hơn; vẫn phải lọc đúng InputUser.

### 10.2. Những quyết định cần ghi rõ trong thiết kế

| Quyết định | Gợi ý policy |
| --- | --- |
| Một gamepad mất giữa trận co-op | Chỉ khóa hành động của player bị ảnh hưởng hoặc hiển thị lựa chọn pause chung |
| Người chơi cắm lại gamepad cùng loại | Xác nhận ghép đúng user, không dựa vào device ID tuyệt đối |
| Người chơi muốn đổi từ gamepad sang bàn phím | Có bước chọn và xác nhận, tránh cướp thiết bị đã thuộc người khác |
| Hai người chơi muốn dùng chung keyboard | Thiết kế binding và pairing chủ động; không giả định PlayerInput tự chia một bàn phím |
| Không đủ gamepad khi mở local multiplayer | Thông báo thiếu thiết bị, chờ join hoặc giảm số người chơi theo luật game |
| Scene Gameplay bị gỡ | Hủy event subscription, quyết định PlayerInput sống cùng nhân vật hay manager persistent |

Thiết bị nhận diện sau reconnect có thể không giữ cùng `deviceId` trong mọi nền tảng/trường hợp. Đừng dùng `deviceId` làm mã định danh tài khoản hoặc dữ liệu lưu lâu dài. Hồ sơ người chơi (profile, binding overrides, settings) nên được gắn với **người chơi**, không gắn cứng vào một instance gamepad.

## 11. Kiểm thử kết nối thiết bị trong Unity Editor

### 11.1. Setup scene nhỏ

1. Tạo `InputDeviceDemo.unity` và một `Player` có `PlayerInput` tham chiếu `PlayerControls.inputactions`.
2. Trong asset, có hai control scheme `KeyboardMouse` và `Gamepad` như mục 2.3; Default Action Map là `Gameplay`.
3. Chọn **Behavior = Invoke C Sharp Events** trong PlayerInput.
4. Gắn `PlayerDeviceStatus` ở một object UI còn active. Tạo một `Text` hiển thị scheme và panel `Disconnected` trong Canvas, gán chúng vào field tương ứng.
5. Tạo `InputDiagnostics`, gắn `DeviceChangeLogger`. Nếu muốn điều khiển thủ công, thêm `ControlSchemeSelector` với hai Button nối vào `UseKeyboardMouse` và `UseGamepad`.
6. Gắn `PlayerMoveInput` lên Player, gán PlayerInput. Tạo một script di chuyển nhỏ đọc `Move` để quan sát đầu vào bằng bàn phím hoặc tay cầm.
7. Mở **Window → Analysis → Input Debugger** (đường dẫn có thể khác ở một số phiên bản package) để quan sát thiết bị trong Input System.

### 11.2. Ma trận kiểm thử tối thiểu

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| A | Chạy game bằng KeyboardMouse | PlayerInput có scheme phù hợp, gợi ý keyboard/mouse, Move hoạt động |
| B | Cắm gamepad nhưng **không chạm nút** | Có event thiết bị mới; **chưa chắc** đổi control scheme |
| C | Dùng stick/nút gamepad khi auto-switch đang bật | PlayerInput thử chọn scheme Gamepad nếu đủ điều kiện; `onControlsChanged` cập nhật UI |
| D | Rút gamepad đang dùng | `onDeviceLost` của PlayerInput tương ứng; input cache trở 0; panel cảnh báo hiện |
| E | Cắm lại gamepad | `onDeviceRegained` nếu hệ thống ghép lại thành công; panel đóng và nhân vật có thể điều khiển tiếp |
| F | Khi gamepad chưa quay lại, chọn KeyboardMouse thủ công | Chuyển scheme và ghép thiết bị thành công; điều phối xác nhận fallback và xóa trạng thái blocked |
| G | Mở Pause và đổi `Gameplay` → `UI` | Thiết bị/scheme có thể giữ nguyên, action map mới điều khiển menu |
| H | Đổi layout bàn phím hoặc rebind Jump | Prompt làm mới dù scheme có thể không đổi |
| I | Hai PlayerInput với hai tay cầm, ngắt tay cầm P2 | Chỉ P2 mất điều khiển; P1 không bị đổi pairing |
| J | Tắt GameObject chứa listener/đổi scene | Không còn đăng ký event toàn cục từ listener đã tắt; không lặp callback khi bật lại |

Để mô phỏng một số thiết bị trong Editor, Input Debugger có chức năng theo dõi/quản lý device; Unity Test Framework và `InputTestFixture` trong các test assembly phù hợp có thể tạo thiết bị giả để gửi input. Không dùng lệnh `InputSystem.RemoveDevice` để “giả vờ người chơi rút dây” trong production; thao tác remove bằng code và sự kiện mất kết nối thật **không nhất thiết có cùng chuỗi notification**. Những kịch bản Bluetooth, controller của console, chia sẻ thiết bị và app mất focus cần thử trên phần cứng thật.

### 11.3. Tự động hóa kiểm tra vừa đủ

Trong **EditMode/InputTestFixture** có thể kiểm tra binding Move và Jump khi tạo Keyboard/Gamepad giả. **PlayMode test** thích hợp cho `PlayerInput`, UI prompt, prefab/scene lifecycle và việc xóa input cũ. Khi viết test, cần:

- Dọn thiết bị thử sau mỗi test (fixture của Input System hỗ trợ cách ly state).
- Không giả định thứ tự global device event giống hệt mọi nền tảng.
- Kiểm tra hành vi **cuối cùng** (input bằng 0 sau lost, scheme đúng, UI khôi phục, không nhận input của player khác), không chỉ đếm số event.
- Không để test chỉnh control scheme hoặc binding overrides của session khác rồi quên restore.

## 12. Bài thực hành: xử lý hot-plug và chuyển sơ đồ điều khiển

**Tình huống:** `MiniRunner` cho một người chơi điều khiển nhân vật bằng bàn phím/chuột hoặc gamepad. Gameplay có Move (WASD hoặc left stick), Jump (Space hoặc buttonSouth) và menu Pause. Người chơi có thể đổi thiết bị ở bất kỳ thời điểm nào; hệ thống phải ngăn nhân vật “trôi” khi gamepad bị rút. Sau đó dự án sẽ mở rộng thành co-op hai người dùng hai tay cầm.

**Yêu cầu:**

1. Cấu hình Input Actions Asset với hai control scheme `KeyboardMouse` và `Gamepad`, hai action map `Gameplay` và `UI`, đảm bảo binding/phần thiết bị required phù hợp.
2. Dùng `PlayerInput`, `DeviceChangeLogger` và `PlayerDeviceStatus` để ghi các event toàn hệ thống và sự kiện người chơi. Hiển thị scheme hiện tại trên HUD.
3. Mở auto-switch trong chế độ một người; kiểm tra khi cắm gamepad mà chưa bấm, rồi khi dùng stick gamepad. Giải thích vì sao hai tình huống có thể khác nhau.
4. Khi đang giữ hướng sang phải bằng gamepad, rút thiết bị. Sử dụng `PlayerMoveInput` để xóa cache vector và chặn di chuyển; mở panel cảnh báo.
5. Cắm lại tay cầm và xác nhận mất/có lại thiết bị. Nếu không thể cắm lại, dùng nút chọn `KeyboardMouse`, xác nhận pairing và phục hồi điều khiển theo policy.
6. Trong menu Pause, chuyển action map sang `UI` nhưng giữ control scheme phù hợp; quay lại `Gameplay` khi Resume.
7. Thêm P2 và gamepad thứ hai qua quy trình pairing có chủ đích. Ngắt gamepad của P2, bảo đảm P1 vẫn chơi được.
8. Thử đổi layout bàn phím hoặc rebind Jump rồi cập nhật prompt; không hardcode toàn bộ nhãn phím ở các loại controller.

**Tự đối chiếu sau khi làm:**

- Scheme hiện tại phản ánh tập thiết bị/binding được `PlayerInput` chọn, không phụ thuộc đơn thuần vào `Gamepad.current`.
- Event `InputSystem.onDeviceChange` có thể báo Added/Removed/Disconnected/Reconnected ở cấp hệ thống, còn `onDeviceLost/onDeviceRegained` xác định **PlayerInput có thiết bị bị ảnh hưởng**.
- Khi mất thiết bị, `Move` được đặt về `Vector2.zero` và chặn nhận lệnh cũ; không để nhân vật tiếp tục di chuyển vì cache input.
- Nếu chuyển fallback sang KeyboardMouse, phải kiểm tra có đủ Keyboard/Mouse và scheme chuyển thành công; có thể cần **xác nhận phục hồi riêng** thay vì trông chờ DeviceRegained của gamepad cũ.
- `SwitchCurrentControlScheme` và `SwitchCurrentActionMap` là hai việc khác nhau: một việc quyết định thiết bị/binding, việc kia quyết định nhóm hành động.
- Trong co-op, chỉ nhân vật P2 bị ảnh hưởng khi thiết bị **đang ghép với P2** bị ngắt; không tự động chuyển pairing sang P1.

**Câu hỏi mở:** Nếu một game chỉ dùng Keyboard mà control scheme lại bắt buộc có Mouse, điều gì xảy ra trên thiết bị không có chuột? Nếu `onControlsChanged` gọi mà `currentControlScheme` không đổi, UI còn điều gì cần cập nhật? Khi người chơi rút tay cầm giữa lúc giữ nút tấn công, những state nào ngoài `Move` phải được reset?

## 13. Những lỗi thường gặp và hướng khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Cắm gamepad nhưng scheme không đổi | Chưa có input thực, thiếu scheme hoặc thiếu thiết bị required | Kiểm tra Control Schemes, binding groups và bấm nút/stick trên gamepad |
| `onControlsChanged` không được gọi | PlayerInput không ở `InvokeCSharpEvents` hoặc listener chưa đăng ký đúng lifetime | Chọn Behavior phù hợp, subscribe trong `OnEnable` và unsubscribe trong `OnDisable` |
| Rút gamepad nhưng nhân vật vẫn chạy | Cache vector/nút đang giữ không được reset | Xóa cache khi `onDeviceLost`, chặn gameplay cho tới khi phục hồi |
| Rút controller P2 nhưng P1 cũng bị khóa | Dùng sự kiện toàn hệ thống để pause mọi player | Xử lý theo từng `PlayerInput`, lọc device pairing |
| Bấm UseGamepad nhưng P1 lấy tay cầm P2 | Dùng `Gamepad.current` trong local multiplayer | Dùng `PlayerInputManager` hoặc ghép thiết bị theo quyền sở hữu rõ |
| Chuyển sang UI nhưng gamepad không điều hướng menu | Thiếu UI bindings/`InputSystemUIInputModule` hoặc action map chưa active | Kiểm tra EventSystem, module UI và action references |
| Gợi ý nút không đổi sau rebind | Chỉ update khi scheme đổi | Xử lý `onControlsChanged` và lấy binding display string phù hợp |
| Lúc reconnect controller có ID khác | Driver/OS hoặc Input System tái nhận diện thiết bị | Không lưu `deviceId` như định danh người chơi bất biến |
| Popup disconnected không bao giờ đóng sau fallback | Chỉ đóng trong `onDeviceRegained`, fallback không phát event ấy | Thêm luồng xác nhận thiết bị thay thế thành công |
| Listener bị gọi nhiều lần sau khi đổi scene | Quên unsubscribe event static `InputSystem.onDeviceChange` | Ghép đúng `OnEnable/OnDisable`, kiểm tra lifetime manager |
| Test trong Editor pass nhưng gamepad Bluetooth không ổn định | Nền tảng/driver/phần cứng phát event khác nhau | Thử hot-plug trên build/thiết bị thật và xử lý bằng state thay vì số event |
| Input System báo missing layout/binding | Package hoặc Actions Asset chưa cấu hình đúng | Kiểm tra Package Manager, Console, Control Scheme, action path và PlayerInput.Actions |

## 14. Ghi nhớ

Trong Unity Input System, **thiết bị xuất hiện trong hệ thống không đồng nghĩa thiết bị đó đã được ghép với người chơi**, và **đổi control scheme không đồng nghĩa đổi action map**. Dùng `InputSystem.onDeviceChange` để quan sát thay đổi toàn hệ thống, dùng `PlayerInput.onDeviceLost` / `onDeviceRegained` để xử lý mất/khôi phục thiết bị của từng player, và dùng `onControlsChanged` để cập nhật cách hiển thị điều khiển. Khi hot-plug xảy ra, phải xóa input đang giữ, kiểm soát quyền ghép thiết bị, giữ một đường thao tác menu hoạt động và kiểm thử trên phần cứng đích.

### Tài liệu Unity chính thức

- [Input System manual — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/manual/PlayerInput.html)
- [Input System manual — Action Assets and Control Schemes](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/manual/ActionAssets.html)
- [Input System manual — PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/manual/PlayerInputManager.html)
- [Input System API — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/api/UnityEngine.InputSystem.PlayerInput.html)
- [Input System API — InputDeviceChange](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/api/UnityEngine.InputSystem.InputDeviceChange.html)
- [Input System API — InputSystem](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/api/UnityEngine.InputSystem.InputSystem.html)
- [Input System API — InputUser](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/api/UnityEngine.InputSystem.Users.InputUser.html)
- [Input System manual — Testing](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/manual/Testing.html)
