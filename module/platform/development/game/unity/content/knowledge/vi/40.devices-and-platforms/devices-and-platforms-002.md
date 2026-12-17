# Thích nghi điều khiển cho desktop, mobile và tay cầm

> **Chương:** Thiết bị và nền tảng  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế **hành động gameplay thống nhất** (`Move`, `Aim`, `Attack`, `Pause`) thay vì viết ba bộ luật chơi riêng cho bàn phím–chuột, cảm ứng và tay cầm.
2. Cấu hình **Unity Input System**, Input Actions, Action Maps, bindings, Control Schemes và `PlayerInput` để hỗ trợ nhiều thiết bị.
3. Phân biệt **vị trí con trỏ tuyệt đối**, **hướng analog của stick** và **cử chỉ cảm ứng**, tránh dùng cùng một `Vector2` mà không quan tâm ý nghĩa/đơn vị.
4. Triển khai điều khiển 2D bằng C# và `Rigidbody2D`, giữ thao tác đọc input ngoài logic vật lý, xử lý deadzone, hướng nhìn và nút tấn công.
5. Dựng **joystick/nút ảo trên mobile** mà không làm mất chức năng tay cầm vật lý, có safe area, kích thước nút và bố cục thích ứng.
6. Chuyển giữa Gameplay/UI map, xử lý focus, pause, rút/cắm gamepad, remapping và lưu tùy chọn của người chơi.
7. Kiểm thử những phép biến đổi input bằng NUnit, chạy Play Mode và có checklist thử trực tiếp trên desktop, Android/iOS và gamepad.

## 1. Thích nghi input là thiết kế trải nghiệm, không chỉ thêm binding

Cùng một game hành động top-down có thể cần ba cách tương tác:

| Mục đích | Desktop | Mobile | Tay cầm |
| --- | --- | --- | --- |
| **Di chuyển** | WASD/phím mũi tên | Joystick ảo trái | Left stick hoặc D-pad |
| **Ngắm** | Vị trí con trỏ trong thế giới | Joystick ảo phải, hoặc kéo ngắm tùy thiết kế | Right stick |
| **Tấn công** | Chuột trái/Space | Nút tấn công ảo | Right trigger/nút mặt |
| **Pause** | Escape | Nút Pause trên màn | Start/Menu |
| **Điều hướng UI** | Chuột, Tab, bàn phím | Chạm và vuốt | D-pad/stick + Submit/Cancel |

**Hành động gameplay giống nhau; cách phát tín hiệu khác nhau.** Việc game nhận được `Attack` không được phụ thuộc trực tiếp vào `Input.GetMouseButton(0)` nếu game còn phát hành trên điện thoại và gamepad. Ngược lại, không phải mọi input đều tương đương: mouse position là **tọa độ pixel màn hình**, right stick là **vector điều khiển**, còn chạm có **touch ID, pha và vị trí**.

### Kiến trúc nên hướng tới

```mermaid
flowchart TD
    K[Keyboard & Mouse] --> A[Input Actions]
    M[Touch / On-screen Controls] --> A
    G[Physical Gamepad] --> A
    A --> I[Gameplay Intent: Move / Aim / Attack / Pause]
    I --> P[Player Controller / Gameplay Systems]
    A --> U[UI Input Module / EventSystem]
    P --> R[Physics / Character / Effects]
    U --> V[Menu / HUD / Rebinding]
```

**Ranh giới quan trọng:** game code nên quan tâm “người chơi muốn di chuyển theo hướng nào?” thay vì “có phím W được nhấn không?”. Điều này làm cho kiểm thử, accessibility, rebinding và phát hành đa nền tảng dễ mở rộng hơn.

## 2. Chọn Input System và thiết lập dự án

Unity có API input cũ (`Input.GetAxis`, `Input.GetKey`, `Input.touches`) và package **Input System** (`com.unity.inputsystem`). Bài này dùng **Input System** vì có Input Actions, control schemes, device pairing, on-screen controls và cơ chế rebinding. Trường hợp dự án đang dùng API cũ, cần kế hoạch chuyển đổi rõ thay vì trộn hai cách vô ý.

1. Mở **Window > Package Manager**, cài/kiểm tra **Input System** tương thích với phiên bản Unity.
2. Trong **Project Settings > Player > Active Input Handling** (tên menu có thể khác theo phiên bản), chọn **Input System Package** hoặc **Both** nếu dự án cần tương thích tạm thời. Unity có thể yêu cầu khởi động lại Editor.
3. Tạo Input Actions asset, ví dụ `GameControls.inputactions`, gồm các Action Maps `Gameplay` và `UI`.
4. Gắn `PlayerInput` lên prefab Player và tham chiếu asset đó. Chọn default map `Gameplay`, thiết lập hành vi notification thích hợp với code đang dùng và cấu hình schemes.
5. Nếu game dùng uGUI, đặt `EventSystem` với **InputSystemUIInputModule** để tương tác chuột/touch/gamepad. Không để **StandaloneInputModule** cũ hoạt động song song ngoài chủ đích.

**Các tên và menu UI có thể thay đổi theo Unity/Input System version.** API và cấu hình minh họa cần đối chiếu với package đã cài, đặc biệt khi dùng multiplayer hoặc tùy chọn xử lý Input System events theo dynamic/fixed/manual update.

### Một thiết kế Input Actions cụ thể

| Action map | Action | Action type / Control type | Bindings gợi ý |
| --- | --- | --- | --- |
| `Gameplay` | `Move` | Value / Vector2 | WASD 2D Vector composite, Arrow keys, `<Gamepad>/leftStick`, `<Gamepad>/dpad` |
| `Gameplay` | `AimStick` | Value / Vector2 | `<Gamepad>/rightStick` |
| `Gameplay` | `Point` | Pass Through / Vector2 | `<Mouse>/position` |
| `Gameplay` | `Attack` | Button | `<Mouse>/leftButton`, `<Keyboard>/space`, `<Gamepad>/rightTrigger` |
| `Gameplay` | `Pause` | Button | `<Keyboard>/escape`, `<Gamepad>/start` |
| `UI` | `Navigate` | Value / Vector2 | Gamepad D-pad/stick, keyboard arrows |
| `UI` | `Submit` | Button | Enter, gamepad south button |
| `UI` | `Cancel` | Button | Escape, gamepad east button |
| `UI` | `Point` / `Click` / `ScrollWheel` | Theo UI module | Mouse và touchscreen theo bindings mà `InputSystemUIInputModule` hỗ trợ |

Đối với `Move`, composite WASD gồm `up=W`, `down=S`, `left=A`, `right=D`. Với keyboard diagonal, nên **clamp độ dài vector** để tránh di chuyển nhanh hơn theo đường chéo; với stick analog, giữ nguyên độ lớn dưới 1 để vẫn điều khiển tốc độ mịn.

### Control Schemes là gì?

Control Scheme mô tả các **nhóm thiết bị** mà một người chơi dùng, chẳng hạn:

- `KeyboardMouse`: yêu cầu Keyboard và Mouse.
- `Gamepad`: yêu cầu Gamepad; dùng cả tay cầm Bluetooth/USB khi runtime nhận đúng layout.
- `Touch`: liên quan tới Touchscreen nếu game cần xử lý chạm trực tiếp.

`PlayerInput` hỗ trợ ghép thiết bị với player và có thể chuyển scheme theo thiết bị phát input tùy cấu hình. **Scheme không tự làm giao diện hợp lý**: chọn/hide joystick ảo, hiển thị icon nút và bố trí UI phải có chính sách rõ. Đặc biệt, `OnScreenStick` và `OnScreenButton` có thể tạo **thiết bị Gamepad ảo**; hệ thống có thể báo scheme `Gamepad` ngay cả khi người chơi đang chạm màn hình.

## 3. Phân biệt chuyển động, ngắm và input events

### Vector di chuyển không phải tốc độ cuối cùng

Gamepad stick thường cho vector trong vùng bán kính 1; keyboard composite có thể cho `(1,1)` trước hoặc sau processor tùy binding/config. Ta nên chuẩn hóa theo **chính sách gameplay** chứ không bất ngờ thay analog thành “chạy tối đa mọi lúc”.

\[
\mathbf m=\operatorname{ClampMagnitude}(\mathbf m_\text{raw},1),\qquad
\Delta\mathbf p=\mathbf m\cdot v\cdot\Delta t.
\]

Với `speed=5 units/s`, `dt=0.02s` và input `(0.6,0.8)` có độ dài 1, khoảng di chuyển trong một bước là `0.1 world units`. Với input `(1,1)`, clamping cho độ dài 1 thay vì \(\sqrt2\), ngăn chéo nhanh hơn trục.

### Pointer khác stick

| Input | Dữ liệu | Phép biến đổi đúng hướng |
| --- | --- | --- |
| Chuột | `screenPoint` tính bằng pixel, gốc/phạm vi theo màn hình | `Camera.ScreenToWorldPoint`, trừ vị trí Player, chuẩn hóa |
| Right stick | Hướng analog `Vector2` trong khoảng khoảng `[-1,1]` | Deadzone rồi lấy hướng; giữ magnitude nếu muốn tốc độ ngắm biến thiên |
| Touch trên vùng joystick ảo | Pointer/touch được OnScreenStick chuyển thành control gamepad ảo | Đọc `AimStick` hoặc `Move` Action, **không** dùng trực tiếp pixel chạm làm hướng |
| Chạm trực tiếp để ngắm vào vị trí | `touch.position` cùng touch ID/phase | Tách touch điều khiển khỏi touch UI, camera conversion và gesture ownership |

Không đặt `<Mouse>/position` và `<Gamepad>/rightStick` vào **cùng một action `Aim`** rồi coi giá trị như cùng một hệ tọa độ. Đây là lỗi khiến tay cầm bỗng nhắm theo pixel hàng trăm/hàng nghìn hoặc chuột bị hiểu như vector hướng.

### Button event và button held

- `WasPressedThisFrame()` thích hợp cho **một lần bấm**, ví dụ Pause hoặc bắn từng viên.
- `IsPressed()` thích hợp cho **giữ nút**, ví dụ tự động bắn hoặc chạy, tùy interaction/button press point.
- Input System có **Press, Hold, Tap, MultiTap** và processors khác nhau; chúng tác động thời điểm `performed`/`started`/`canceled`. Nếu đổi từ “bắn từng phát” sang “giữ để bắn”, đó là **thay đổi hợp đồng gameplay**, không chỉ là binding.
- Đọc input để quyết định hành vi trong `Update` hoặc callback input; với physics, lưu **ý định** rồi dùng trong `FixedUpdate` để không mất input ngắn giữa các physics ticks.

## 4. Viết lớp tính toán input thuần để dễ kiểm thử

Tạo **`ControlIntentMath.cs`**. Đây là phần **không phụ thuộc thiết bị vật lý, scene hay PlayerInput**, nên kiểm thử được bằng NUnit Edit Mode.

```csharp
using UnityEngine;

public static class ControlIntentMath
{
    private const float AimThresholdSqr = 0.01f;

    public static Vector2 LimitMove(Vector2 raw)
    {
        return Vector2.ClampMagnitude(raw, 1f);
    }

    // pointerDirection là hướng đã chuyển sang world space,
    // KHÔNG phải screen pixel position.
    public static Vector2 ResolveFacing(
        Vector2 stick, Vector2 pointerDirection,
        Vector2 movement, Vector2 previousFacing,
        bool usePointer)
    {
        if (usePointer && pointerDirection.sqrMagnitude > 0.0001f)
            return pointerDirection.normalized;

        if (stick.sqrMagnitude > AimThresholdSqr)
            return stick.normalized;

        if (movement.sqrMagnitude > AimThresholdSqr)
            return movement.normalized;

        return previousFacing.sqrMagnitude > AimThresholdSqr
            ? previousFacing.normalized : Vector2.right;
    }
}
```

Hàm có một quy tắc tường minh: ưu tiên pointer **chỉ khi caller đang dùng cơ chế pointer**, sau đó ưu tiên stick ngắm, rồi hướng di chuyển, cuối cùng giữ hướng cũ. Đây là **quyết định thiết kế của game ví dụ**, không phải quy tắc bắt buộc cho mọi thể loại. Game bắn súng twin-stick có thể muốn giữ hướng ngắm cuối cùng khi stick về 0, không quay theo hướng di chuyển; chỉ cần thay contract và test một cách có chủ đích.

## 5. C# — một Player Controller dùng nhiều thiết bị

Tạo **`AdaptiveTopDownPlayer.cs`**. Script giả định game 2D nhìn từ trên xuống, có `Rigidbody2D` được cấu hình cho movement và Camera nhìn dọc trục Z. Trên GameObject Player gắn cả `PlayerInput` lẫn `Rigidbody2D`, và dùng asset/mapping từ mục 2.

```csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput), typeof(Rigidbody2D))]
public sealed class AdaptiveTopDownPlayer : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 5f;
    [SerializeField] private Camera worldCamera;

    private PlayerInput playerInput;
    private Rigidbody2D body;
    private InputAction moveAction;
    private InputAction aimStickAction;
    private InputAction pointAction;
    private InputAction attackAction;
    private InputAction pauseAction;

    private Vector2 moveIntent;
    private Vector2 facing = Vector2.right;

    public Vector2 Facing => facing;
    public event Action<Vector2> AttackRequested;
    public event Action PauseRequested;

    private void Awake()
    {
        playerInput = GetComponent<PlayerInput>();
        body = GetComponent<Rigidbody2D>();
        if (worldCamera == null)
            worldCamera = Camera.main;
    }

    private void Start()
    {
        // Đọc từ PlayerInput.actions để dùng đúng asset/copy
        // của player này, đặc biệt quan trọng ở local multiplayer.
        InputActionMap gameplay =
            playerInput.actions.FindActionMap("Gameplay", true);

        moveAction = gameplay.FindAction("Move", true);
        aimStickAction = gameplay.FindAction("AimStick", true);
        pointAction = gameplay.FindAction("Point", true);
        attackAction = gameplay.FindAction("Attack", true);
        pauseAction = gameplay.FindAction("Pause", true);
    }

    private void Update()
    {
        if (moveAction == null ||
            playerInput.currentActionMap == null ||
            playerInput.currentActionMap.name != "Gameplay")
        {
            moveIntent = Vector2.zero;
            return;
        }

        moveIntent = ControlIntentMath.LimitMove(
            moveAction.ReadValue<Vector2>());

        Vector2 stick = aimStickAction.ReadValue<Vector2>();
        Vector2 pointerDirection = Vector2.zero;
        bool keyboardMouse =
            playerInput.currentControlScheme == "KeyboardMouse";

        if (keyboardMouse && worldCamera != null)
        {
            Vector2 pixel = pointAction.ReadValue<Vector2>();
            float depth = Mathf.Abs(
                transform.position.z -
                worldCamera.transform.position.z);

            Vector3 world = worldCamera.ScreenToWorldPoint(
                new Vector3(pixel.x, pixel.y, depth));
            pointerDirection =
                (Vector2)(world - transform.position);
        }

        facing = ControlIntentMath.ResolveFacing(
            stick, pointerDirection, moveIntent, facing,
            keyboardMouse);

        if (attackAction.WasPressedThisFrame())
            AttackRequested?.Invoke(facing);

        if (pauseAction.WasPressedThisFrame())
            PauseRequested?.Invoke();
    }

    private void FixedUpdate()
    {
        // Input được đọc/lưu ở Update, còn di chuyển vật lý
        // thực hiện ở FixedUpdate.
        body.MovePosition(
            body.position +
            moveIntent * (speed * Time.fixedDeltaTime));
    }

    private void OnDisable()
    {
        moveIntent = Vector2.zero;
    }
}
```

### Cách kết nối vào scene

1. Tạo Player có `Rigidbody2D` và `Collider2D` nếu gameplay cần va chạm. Với mô hình di chuyển trực tiếp bằng `MovePosition`, chọn **kinematic** hoặc cấu hình Rigidbody2D phù hợp yêu cầu va chạm và thử thực tế; không vừa tự set Transform vừa MovePosition cho cùng object.
2. Gắn `PlayerInput`, chọn Input Actions asset có map `Gameplay` mặc định. Tên map/action trong asset phải khớp chính xác với string ở code.
3. Gắn `AdaptiveTopDownPlayer`, gán camera orthographic đúng góc 2D. `ScreenToWorldPoint` ví dụ giả định mặt phẳng gameplay là XY và camera nhìn gần vuông góc mặt phẳng ấy; với camera 3D nghiêng, dùng **ray–plane intersection** thay vì suy world point từ depth đơn giản.
4. Một component `WeaponController` khác có thể subscribe `AttackRequested` để tạo projectile/hit; một `PauseController` subscribe `PauseRequested`. **Bài này không tự tạo projectile** để giữ ranh giới input rõ ràng.
5. Mỗi subscriber phải `-=` khi hết vòng đời, ví dụ `OnEnable` đăng ký và `OnDisable` hủy đăng ký, tránh một lần bấm bắn ra nhiều viên sau khi reload scene.

**Tại sao không đọc input ở `FixedUpdate`?** Button press ngắn có thể xảy ra giữa hai physics ticks, đặc biệt khi CPU nặng. Ở đây `WasPressedThisFrame()` được xử lý ngay trong `Update` để phát **event một lần**, còn hướng di chuyển được giữ trong `moveIntent` cho physics loop. Nếu game cần vật lý xác định theo tick hoặc rollback network, hãy dùng bộ đệm input có timestamp/tick riêng thay vì lấy `Time.deltaTime` tùy tiện.

**Lưu ý cho Input System:** ví dụ giả định project xử lý input theo **dynamic update** thông thường; nếu bạn đặt Input System về Fixed Update hoặc Manual Update, hãy đồng bộ thời điểm đọc input theo chính sách đó. `PlayerInput` chịu trách nhiệm bật/tắt action map; script không gọi `Enable()` lặp cho các action thuộc cùng map.

### Ý nghĩa của `currentControlScheme`

Trong code, `KeyboardMouse` quyết định **có dùng pixel chuột để ngắm hay không**. Khi đang dùng tay cầm hay joystick ảo, hướng ngắm đến từ `AimStick`. Cần thử scheme switching thật trên thiết bị: `currentControlScheme` có thể `null`, và scheme phụ thuộc thiết bị paired/sự kiện đang hoạt động. **Không dùng chuỗi `Gamepad` để kết luận thiết bị là tay cầm vật lý** khi game dùng `OnScreenStick` (thiết bị ảo).

## 6. Mobile — joystick, nút ảo và safe area

### Dùng On-Screen Controls đúng mục đích

Unity Input System có `OnScreenStick` và `OnScreenButton` để **mô phỏng input của control path**. Một sơ đồ cho game twin-stick:

| UI mobile | Component | Control Path | Gameplay Action đọc |
| --- | --- | --- | --- |
| Joystick ảo bên trái | `OnScreenStick` | `<Gamepad>/leftStick` | `Gameplay/Move` |
| Joystick ảo bên phải | `OnScreenStick` | `<Gamepad>/rightStick` | `Gameplay/AimStick` |
| Nút bắn | `OnScreenButton` | `<Gamepad>/rightTrigger` | `Gameplay/Attack` |
| Nút Pause | `OnScreenButton` | `<Gamepad>/start` | `Gameplay/Pause` |

On-screen controls có thể tạo một **Gamepad ảo** để đưa giá trị vào hệ Input Actions. Vì vậy, UI mobile có thể dùng chung code `AdaptiveTopDownPlayer` với tay cầm thực. **Không cần** mỗi `OnScreenStick` tự gọi `PlayerController.Move()` trong mỗi frame.

### Cấu hình Canvas và EventSystem

1. Dùng Canvas (`Screen Space - Overlay` hoặc mode phù hợp), `CanvasScaler` với **Scale With Screen Size**, tham chiếu độ phân giải và match phù hợp game.
2. Đặt joystick trái tại vùng ngón cái trái, stick phải/nút Attack tại vùng ngón cái phải; giữ HUD tránh vùng tương tác lớn và góc cạnh màn hình.
3. Bật `EventSystem` với `InputSystemUIInputModule`, bảo đảm Graphic Raycaster và các UI Graphics nhận pointer events.
4. Gắn `OnScreenStick` và `OnScreenButton` vào đúng GameObject UI, điền control paths theo bảng; thử nhiều touch đồng thời: một ngón giữ Move, ngón khác Aim/Attack.
5. Không tự ràng buộc “touch đầu tiên = di chuyển” nếu game có nhiều nút UI khác; để mỗi control nhận/capture pointer ID theo cơ chế component, hoặc tự thiết kế gesture ownership rõ.
6. Với thiết bị có notch, thanh điều hướng và màn hình bo góc, dùng **`Screen.safeArea`**, không đặt nút tại tọa độ pixel tuyệt đối rồi cho rằng mọi màn cùng tỷ lệ.

### C# — một panel tự nằm trong safe area

Gắn **`SafeAreaPanel.cs`** lên `RectTransform` của panel cha chứa cụm điều khiển, với giả định RectTransform cha trực tiếp của nó phủ đúng **toàn bộ màn hình**.

```csharp
using UnityEngine;

[RequireComponent(typeof(RectTransform))]
public sealed class SafeAreaPanel : MonoBehaviour
{
    private RectTransform panel;
    private Rect previousSafeArea;
    private Vector2Int previousSize;

    private void Awake()
    {
        panel = GetComponent<RectTransform>();
        Refresh();
    }

    private void Update()
    {
        if (Screen.safeArea != previousSafeArea ||
            previousSize.x != Screen.width ||
            previousSize.y != Screen.height)
            Refresh();
    }

    private void Refresh()
    {
        int width = Mathf.Max(1, Screen.width);
        int height = Mathf.Max(1, Screen.height);
        Rect safe = Screen.safeArea;

        panel.anchorMin = new Vector2(
            safe.xMin / width, safe.yMin / height);
        panel.anchorMax = new Vector2(
            safe.xMax / width, safe.yMax / height);
        panel.offsetMin = Vector2.zero;
        panel.offsetMax = Vector2.zero;

        previousSafeArea = safe;
        previousSize = new Vector2Int(width, height);
    }
}
```

Đoạn này **không phải thuật toán bố cục mọi loại UI**: nó ánh xạ safe area vào anchors khi parent thật sự full-screen. Nếu panel đang nằm dưới một `RectTransform` đã bị thu nhỏ, dịch chuyển hoặc thay scale, cần chuyển vùng pixel sang tọa độ local của parent hoặc tổ chức lại hierarchy. Cần thử khi xoay màn, đổi độ phân giải, split-screen và khi bàn phím ảo xuất hiện.

### Giữ joystick ảo khi Gamepad scheme có thể là thiết bị ảo

Một lỗi phổ biến: khi `PlayerInput.currentControlScheme == "Gamepad"` thì tự `SetActive(false)` toàn bộ mobile controls, trong khi **chính OnScreenStick vừa tạo Gamepad ảo**. Kết quả là joystick chớp tắt hoặc người chơi mất điều khiển ngay sau lần chạm đầu tiên.

Nên coi **có/không hiển thị touch overlay** là **tùy chọn giao diện** phụ thuộc nền tảng, sở thích và chính sách dùng tay cầm vật lý, không đơn thuần là chuỗi scheme. Mẫu tối giản:

```csharp
using UnityEngine;

public sealed class TouchOverlayVisibility : MonoBehaviour
{
    [SerializeField] private GameObject touchOverlay;
    [SerializeField] private bool previewMobileInEditor;

    private bool userWantsTouch = true;

    private void Start() => Refresh();

    // Gắn vào nút tùy chọn "Hiển thị nút cảm ứng".
    public void SetTouchControlsVisible(bool visible)
    {
        userWantsTouch = visible;
        Refresh();
    }

    private void Refresh()
    {
        if (touchOverlay == null)
            return;

        bool mobileContext =
            Application.isMobilePlatform || previewMobileInEditor;
        bool shouldShow = mobileContext && userWantsTouch;

        if (touchOverlay.activeSelf != shouldShow)
            touchOverlay.SetActive(shouldShow);
    }
}
```

Ví dụ mặc định luôn hiển thị nút ảo trên mobile cho đến khi người chơi chủ động tắt; **không tự ẩn theo Gamepad scheme**. Game production có thể tự ẩn khi **phát hiện gamepad vật lý thực sự** và người chơi chọn chế độ tay cầm, nhưng phải phân biệt thiết bị ảo do OnScreen Controls tạo ra. Không chỉ kiểm tra `Gamepad.current != null` vì đó có thể là thiết bị ảo.

Khi bật/tắt on-screen overlay, các component on-screen có thể tạo/hủy thiết bị mô phỏng và `PlayerInput` có thể thay device pairing. Cần thử thao tác **rút/cắm tay cầm trong lúc đang chạm**, giữ phím, chuyển scene và quay lại. Với split-screen/multiplayer, thiết bị ảo và UI từng player cần được ghép đúng người điều khiển, không để hai player nhận cùng một touch.

## 7. Điều hướng menu, focus và Pause trên ba nền tảng

**Gameplay map** và **UI map** có trách nhiệm khác nhau. Khi menu Pause mở, nút South của gamepad nên là **Submit** thay vì đồng thời gây `Attack`; stick có thể điều hướng menu thay vì di chuyển Player.

```mermaid
stateDiagram-v2
    [*] --> Gameplay
    Gameplay --> PausedUI: Pause / Start
    PausedUI --> Gameplay: Resume / Cancel
    Gameplay: Gameplay Action Map
    PausedUI: UI Action Map + EventSystem focus
```

### C# — chuyển map và quản lý trạng thái Pause

Gắn **`PauseMenuCoordinator.cs`** lên **một GameObject quản lý luôn active**, không gắn lên chính panel bị ẩn. Đăng ký event `PauseRequested` từ `AdaptiveTopDownPlayer`, gán `PlayerInput`, `pausePanel` và nút mặc định được chọn trong Inspector.

```csharp
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;

public sealed class PauseMenuCoordinator : MonoBehaviour
{
    [SerializeField] private AdaptiveTopDownPlayer player;
    [SerializeField] private PlayerInput playerInput;
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject firstSelectedButton;

    private InputAction cancelAction;
    private bool paused;
    private float previousTimeScale = 1f;
    private int openedAtFrame = -1;

    private void Start()
    {
        cancelAction =
            playerInput.actions.FindAction("UI/Cancel", true);

        if (pausePanel != null)
            pausePanel.SetActive(false);
    }

    private void OnEnable()
    {
        if (player != null)
            player.PauseRequested += ShowPause;
    }

    private void OnDisable()
    {
        if (player != null)
            player.PauseRequested -= ShowPause;

        if (paused)
            Resume();
    }

    private void Update()
    {
        if (paused && Time.frameCount > openedAtFrame &&
            cancelAction != null &&
            cancelAction.WasPressedThisFrame())
            Resume();
    }

    private void ShowPause()
    {
        if (paused) return;

        paused = true;
        openedAtFrame = Time.frameCount;
        previousTimeScale = Time.timeScale;
        Time.timeScale = 0f;

        if (pausePanel != null)
            pausePanel.SetActive(true);
        playerInput.SwitchCurrentActionMap("UI");

        if (EventSystem.current != null &&
            firstSelectedButton != null)
            EventSystem.current.SetSelectedGameObject(
                firstSelectedButton);
    }

    // Có thể gắn vào Button.onClick của nút Resume.
    public void Resume()
    {
        if (!paused) return;

        paused = false;
        Time.timeScale = previousTimeScale;
        if (pausePanel != null)
            pausePanel.SetActive(false);

        playerInput.SwitchCurrentActionMap("Gameplay");
    }
}
```

Đây là **pause controller tối giản cho một player**. `Time.timeScale = 0` dừng bước thời gian gameplay/physics theo thiết kế thường gặp nhưng **không tự tắt UI Update**, âm thanh, unscaled-time animations hay mọi tác vụ async. Với game có nhiều hệ cùng kiểm soát Pause hoặc slow motion, nên có **một Pause Service sở hữu timeScale**, tránh các manager thay giá trị lẫn nhau.

**Hai điều kiện quan trọng cho menu:**

1. `InputSystemUIInputModule` phải tham chiếu các UI Actions hợp lệ, hoạt động với thiết bị được pair và nhận cả pointer/touch, navigation, Submit/Cancel. Khi dùng `PlayerInput` và nhiều player, cấu hình **UI module và EventSystem riêng** theo thiết kế multiplayer; không giả định một EventSystem global là đủ cho split-screen.
2. Khi menu mở, cần đặt **focus** vào một button hợp lệ để gamepad/keyboard có điểm bắt đầu điều hướng. Sau khi chuyển map về Gameplay, nên dọn focus hoặc đưa focus về phần UI cần thiết. Nếu dùng `Cancel` và Button back cùng xử lý Resume, tránh xử lý **hai lần** do một input event.

Ngoài gamepad, hỗ trợ **hover/click bằng chuột** và **tap bằng touch** trên menu; không dùng `Pointer` screen coordinates để thay thế cơ chế `Navigate`. UI phải có các trạng thái selected/highlight rõ ràng, đặc biệt khi một người vừa điều khiển chuột rồi chuyển sang tay cầm.

## 8. Rebinding và lưu tùy chọn theo người chơi

Cho phép người chơi đổi `Attack` sang phím khác nhưng không thay đổi ý nghĩa gameplay. **Không ghi trực tiếp lại `.inputactions` asset trong build**; hãy lưu **binding overrides** vào một kho thiết lập người dùng.

Ví dụ dưới đây chỉ rebind **binding keyboard Space** của `Gameplay/Attack`, không sửa chuột hoặc gamepad. Các control khác nên có UI rebind riêng, quy tắc phát hiện conflict và tùy chọn reset.

Tạo **`KeyboardAttackRebinder.cs`**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class KeyboardAttackRebinder : MonoBehaviour
{
    private const string PrefKey = "Controls.Bindings.V1";

    [SerializeField] private PlayerInput playerInput;
    private InputActionRebindingExtensions.RebindingOperation operation;
    private InputAction attackAction;

    private void Start()
    {
        attackAction =
            playerInput.actions.FindAction("Gameplay/Attack", true);

        string saved = PlayerPrefs.GetString(PrefKey, "");
        if (!string.IsNullOrEmpty(saved))
        {
            // File của game có thể đổi Action IDs/bindings khi update:
            // production nên có chiến lược version/migration.
            playerInput.actions.LoadBindingOverridesFromJson(saved);
        }
    }

    public void BeginKeyboardAttackRebind()
    {
        if (operation != null || attackAction == null)
            return;

        int bindingIndex = -1;
        for (int i = 0; i < attackAction.bindings.Count; i++)
        {
            // Truy theo đường binding gốc, không theo effectivePath
            // đã được override.
            if (attackAction.bindings[i].path == "<Keyboard>/space")
            {
                bindingIndex = i;
                break;
            }
        }

        if (bindingIndex < 0)
        {
            Debug.LogWarning("Không có binding Space để đổi.");
            return;
        }

        attackAction.Disable(); // Không bắn trong khi gán phím.
        operation = attackAction.PerformInteractiveRebinding(bindingIndex)
            .WithExpectedControlType("Button")
            .WithControlsExcluding("<Mouse>")
            .WithControlsExcluding("<Gamepad>")
            .WithCancelingThrough("<Keyboard>/escape")
            .OnComplete(op => Finish(true))
            .OnCancel(op => Finish(false));
        operation.Start();
    }

    private void Finish(bool save)
    {
        if (operation == null)
            return;

        operation.Dispose();
        operation = null;

        if (save)
        {
            string json =
                playerInput.actions.SaveBindingOverridesAsJson();
            PlayerPrefs.SetString(PrefKey, json);
            PlayerPrefs.Save();
        }

        // Chỉ bật lại Attack nếu Gameplay hiện là map được dùng.
        if (playerInput.currentActionMap != null &&
            playerInput.currentActionMap.name == "Gameplay")
            attackAction.Enable();
    }

    private void OnDisable()
    {
        if (operation != null)
            operation.Cancel(); // OnCancel gọi Finish để Dispose.
    }
}
```

### Những giới hạn của ví dụ rebind

- Giao diện rebind phải **hiện thông báo “Nhấn phím muốn gán”**, có nút Cancel/Reset và xử lý phím trùng với Move/UI/Pause. Không âm thầm dùng phím Escape để vừa Cancel rebind vừa Pause.
- Ví dụ tìm đúng binding gốc `<Keyboard>/space`. Nếu asset được thiết kế khác, cần tìm binding theo **ID, binding groups và UI selection** thay vì hard-code đường dẫn đó.
- `PlayerPrefs` phù hợp một JSON tùy chọn nhỏ, **không phải hệ lưu dữ liệu nhạy cảm**. Trong game có nhiều local players/profiles, dùng khóa riêng theo player và input action asset tương ứng.
- Khi thiết kế màn rebind, nên chuyển sang map UI hoặc chặn gameplay trong lúc chờ, rồi khôi phục map/binding được bật. Đoạn mẫu chỉ disable `Attack`; nếu người chơi vẫn có thể di chuyển trong khi gán phím, hãy chủ động chọn đó là hành vi mong muốn hay không.
- Hỗ trợ nhiều device/binding overrides qua **schema version của settings**; khi đổi tên action hoặc thay Action IDs sau bản cập nhật, cần thử load overrides cũ, tránh mất khả năng điều khiển.

## 9. Thiết kế trải nghiệm thích ứng và tránh xung đột thiết bị

Thích nghi đúng không chỉ là “nhấn nút được”. Trên mỗi nền tảng, người chơi phải **nhìn thấy cách điều khiển, sử dụng được trong tình huống khó và phục hồi khi đổi thiết bị**.

| Bối cảnh | Yêu cầu thiết kế | Lỗi dễ mắc |
| --- | --- | --- |
| **Desktop — keyboard/mouse** | Di chuyển bằng các phím người chơi quen dùng; chuột ngắm bằng tọa độ world; có nút rebind và xử lý cửa sổ mất focus. | Tọa độ mouse pixel bị đọc thành aim direction; phím tắt gameplay vẫn hoạt động khi đang nhập text vào UI. |
| **Desktop — gamepad kết nối** | D-pad/stick điều hướng được menu, nút Submit/Cancel có highlight, gameplay hiển thị glyph tương ứng. | Có gamepad nhưng không có selected UI element nên không thể chọn Resume. |
| **Mobile — hai ngón** | Joystick di chuyển và nút tấn công/ngắm hoạt động đồng thời; vùng chạm đủ lớn, tránh góc notch và thanh điều hướng. | Một touch ID điều khiển cả joystick lẫn camera hoặc thao tác bắn bị UI ăn mất. |
| **Mobile — gamepad Bluetooth** | Người chơi có thể dùng tay cầm thật và tùy chọn ẩn/hiện overlay. | Ẩn overlay chỉ vì `currentControlScheme == "Gamepad"` dù đó là gamepad ảo từ OnScreenStick. |
| **Đổi thiết bị giữa trận** | Chuyển prompt/icon, focus UI và lựa chọn điều khiển mà không reset gameplay. | Tay cầm rút ra làm nhân vật giữ hướng di chuyển mãi hoặc người chơi mắc kẹt ở menu. |
| **Local multiplayer** | Thiết bị được pair đúng player, input events và UI focus theo player. | Tất cả prefab Player đọc cùng `Keyboard.current`/`Gamepad.current`. |

### Deadzone và stick drift

Gamepad analog có thể báo các giá trị nhỏ ngay khi người chơi không chạm. Cấu hình processor **Stick Deadzone** cho `<Gamepad>/leftStick` và `<Gamepad>/rightStick` trong Input Actions; chỉnh min/max theo thiết kế. Ví dụ một stick báo `(0.02, -0.01)` không nên khiến nhân vật tự đi liên tục nếu vùng chết đã được đặt lớn hơn độ lệch đó.

**Đừng ép analog về `normalized` khi di chuyển** nếu muốn stick đẩy nhẹ thì đi chậm: `ControlIntentMath.LimitMove` chỉ giới hạn độ lớn **tối đa 1**, không biến `(0.3,0)` thành `(1,0)`. Với aiming, lựa chọn hướng `normalized` trong ví dụ là chủ đích. Tốc độ quay hay mức aim assist có thể được tinh chỉnh riêng.

### Cập nhật prompt/icon điều khiển

Một hệ thống hướng dẫn có thể hiển thị:

- Desktop: “Nhấn **E**”, “Chuột trái để tấn công”.
- Gamepad: “Nhấn **South button**”, “Right Trigger để tấn công”, glyph theo loại tay cầm được hỗ trợ.
- Touch: icon nút Attack bên phải, không hiển thị “Nhấn E”.

Đừng hard-code “A” cho mọi gamepad: ký hiệu và vị trí nút có thể khác giữa thiết bị. Khi người chơi **rebind**, prompt nên đọc **binding thực tế** (ví dụ `GetBindingDisplayString`) thay vì giữ ký tự cũ. Khi control scheme/device thay đổi, cập nhật prompt một lần qua sự kiện phù hợp, không kiểm tra hàng trăm UI Text trong `Update`.

### Khả năng tiếp cận và hiệu năng

- Cho phép đổi vị trí/kích thước/độ trong suốt joystick hoặc nút ảo; hỗ trợ bố cục **thuận tay trái**, tay nhỏ, màn hình nhỏ và người có hạn chế vận động.
- Có tùy chọn **giữ nút** so với **bật/tắt (toggle)** cho các hành động phù hợp, hỗ trợ rebind tránh tổ hợp phím khó.
- Phản hồi nhấn nút phải rõ cả khi tắt rung. Haptics/rùng tay cầm là tùy chọn và có thể không được hỗ trợ; không dùng rung làm tín hiệu duy nhất để hiểu game.
- Tránh làm `FindObjectOfType`, `GetComponent`, cấp phát chuỗi log hoặc tính raycast quá đắt cho mọi touch ở mỗi frame. Đo trên điện thoại yếu và kiểm tra UI Canvas rebuild/raycast nếu overlay có nhiều thành phần.
- Khi app mất focus, đổi orientation hoặc bị hệ điều hành đưa xuống nền, xử lý input/cursor/pause theo thiết kế. Những callback như `OnApplicationPause` **cần thử trên thiết bị**, không suy đầy đủ từ Play Mode trong Editor.

## 10. Kiểm thử input ở cấp thuật toán và cấp Unity

### Edit Mode — test những phép biến đổi độc lập với thiết bị

Tạo **`ControlIntentMathTests.cs`** trong một NUnit Edit Mode test assembly tham chiếu runtime assembly:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class ControlIntentMathTests
{
    [Test]
    public void DiagonalKeyboardVector_DoesNotMoveFaster()
    {
        Vector2 result =
            ControlIntentMath.LimitMove(new Vector2(1f, 1f));

        Assert.That(result.magnitude,
            Is.EqualTo(1f).Within(0.00001f));
        Assert.That(result.x, Is.EqualTo(result.y)
            .Within(0.00001f));
    }

    [Test]
    public void AnalogInput_PreservesPartialMagnitude()
    {
        Vector2 result =
            ControlIntentMath.LimitMove(new Vector2(0.3f, 0.4f));

        Assert.That(result.magnitude,
            Is.EqualTo(0.5f).Within(0.00001f));
    }

    [Test]
    public void PointerAim_UsesWorldDirection_NotPixels()
    {
        Vector2 result = ControlIntentMath.ResolveFacing(
            stick: Vector2.up,
            pointerDirection: new Vector2(3f, 4f),
            movement: Vector2.left,
            previousFacing: Vector2.down,
            usePointer: true);

        Assert.That(result.x, Is.EqualTo(0.6f)
            .Within(0.00001f));
        Assert.That(result.y, Is.EqualTo(0.8f)
            .Within(0.00001f));
    }

    [Test]
    public void GamepadAim_IgnoresPointerPixelCoordinates()
    {
        Vector2 result = ControlIntentMath.ResolveFacing(
            stick: Vector2.up,
            pointerDirection: new Vector2(1900f, 800f),
            movement: Vector2.right,
            previousFacing: Vector2.down,
            usePointer: false);

        Assert.AreEqual(Vector2.up, result);
    }

    [Test]
    public void NeutralStick_FallsBackToMovementThenPrevious()
    {
        Vector2 moving = ControlIntentMath.ResolveFacing(
            Vector2.zero, Vector2.zero, Vector2.left,
            Vector2.down, false);
        Assert.AreEqual(Vector2.left, moving);

        Vector2 idle = ControlIntentMath.ResolveFacing(
            Vector2.zero, Vector2.zero, Vector2.zero,
            Vector2.down, false);
        Assert.AreEqual(Vector2.down, idle);
    }
}
```

**Phạm vi test:** `LimitMove` và `ResolveFacing` giữ ý nghĩa vector khi đổi thiết bị. Chúng **không** chứng minh `<Gamepad>/leftStick` đã được bind đúng, camera được chọn đúng, input thật tới PlayerInput hoặc UI focus hoạt động. Các phần đó cần test tích hợp và thử thiết bị.

### Play Mode — kiểm tra chuyển Action Map

Tạo **`InputMapPlayModeTests.cs`** trong Play Mode test assembly có reference tới Input System. Test tạo một Input Actions asset **trong bộ nhớ**, nên không cần load scene hay tệp `.inputactions` khác.

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.TestTools;

public sealed class InputMapPlayModeTests
{
    private GameObject root;
    private InputActionAsset asset;

    [UnityTearDown]
    public IEnumerator Cleanup()
    {
        if (root != null)
            Object.Destroy(root);
        root = null;

        yield return null;
        if (asset != null)
            Object.Destroy(asset);
    }

    [UnityTest]
    public IEnumerator SwitchingToUI_DisablesGameplayAction()
    {
        asset = ScriptableObject.CreateInstance<InputActionAsset>();

        var gameplay = new InputActionMap("Gameplay");
        gameplay.AddAction(
            "Move", InputActionType.Value,
            expectedControlType: "Vector2")
            .AddBinding("<Gamepad>/leftStick");

        var ui = new InputActionMap("UI");
        ui.AddAction("Cancel", InputActionType.Button)
            .AddBinding("<Gamepad>/buttonEast");

        asset.AddActionMap(gameplay);
        asset.AddActionMap(ui);

        root = new GameObject("PlayerInput_Test");
        root.SetActive(false);
        var input = root.AddComponent<PlayerInput>();
        input.actions = asset;
        input.defaultActionMap = "Gameplay";
        root.SetActive(true);

        yield return null;
        input.SwitchCurrentActionMap("Gameplay");
        Assert.IsTrue(input.actions.FindAction(
            "Gameplay/Move", true).enabled);

        input.SwitchCurrentActionMap("UI");
        Assert.IsFalse(input.actions.FindAction(
            "Gameplay/Move", true).enabled);
        Assert.IsTrue(input.actions.FindAction(
            "UI/Cancel", true).enabled);
    }
}
```

Test này kiểm tra **trạng thái map/action**: Gameplay phải ngừng nhận `Move` khi UI map được kích hoạt. Đây không phải phép đo gamepad vật lý và không kiểm tra toàn bộ cấu hình `InputSystemUIInputModule`. Với Input System package/PlayerInput nhiều phiên bản, kiểm tra các thông báo thiết bị paired và default action map trong Test Runner; nếu dùng asset clone của `PlayerInput`, mọi assert phải đọc **`input.actions`**, không đọc nhầm asset gốc.

### Khi nào cần Play Mode test giả lập thiết bị?

Để kiểm tra input events thực sự từ keyboard/gamepad/touch trong tự động hóa, có thể dùng **Input System test utilities / InputTestFixture** theo package/test assembly tương thích, tạo thiết bị giả và phát event có kiểm soát. Đây là một tầng test riêng với test setup và xử lý device pairing; không dùng `Keyboard.current` của máy chạy CI làm nguồn tín hiệu chắc chắn. Sau test mô phỏng vẫn phải thử **tương tác hai ngón, Bluetooth reconnect, orientation, safe area và menu** trên thiết bị thật.

## 11. Bài thực hành: một game top-down chạy trên ba cách điều khiển

**Tình huống:** bạn có một game Unity 2D, nhân vật đi bằng `Rigidbody2D`, ngắm và bắn đạn, mở Pause Menu. Game sẽ được chạy trên PC, Android/iOS và một tay cầm Bluetooth. Nhiệm vụ là dùng **một hệ Gameplay Actions** để ba cách nhập liệu có cùng hành vi, nhưng giữ giao diện phù hợp thiết bị.

### Dữ kiện chung

| Thuộc tính | Giá trị |
| --- | --- |
| Gameplay move speed | **5 world units/giây** |
| Physics fixed step minh họa | **0,02 giây** (để tính tay, không dùng để suy FPS render) |
| Gameplay Actions | `Move`, `AimStick`, `Point`, `Attack`, `Pause` |
| UI Actions | `Navigate`, `Submit`, `Cancel`, `Point`, `Click` |
| Keyboard move | `WASD`/arrow keys |
| Mouse aim/attack | Pointer world direction, click trái |
| Gamepad | Left stick, right stick, right trigger, Start |
| Mobile touch | Hai OnScreenStick, OnScreenButton Attack/Pause |
| Input architecture | `PlayerInput` + `AdaptiveTopDownPlayer` + `PauseMenuCoordinator` |
| UI | `InputSystemUIInputModule`, selected button, safe area |

### Phần A — Dựng input một lần

1. Cài Input System, tạo `GameControls.inputactions` với hai maps `Gameplay`/`UI` và bindings ở mục 2. Đặt control scheme `KeyboardMouse`, `Gamepad`; nếu có touch actions riêng, tổ chức thêm `Touch` theo thiết kế.
2. Gắn `PlayerInput` lên Player, chọn default map `Gameplay`, đặt `Rigidbody2D` và `AdaptiveTopDownPlayer`. Gán Camera 2D orthographic.
3. Tạo component `WeaponController` nhận `AttackRequested(Vector2)` để xác minh hướng bắn. Chẳng hạn cho nó lưu/hiển thị `lastShotDirection`, **không cần** spawn hàng nghìn đạn trong ca kiểm thử input.
4. Tạo Pause panel với `PauseMenuCoordinator`, hai nút Resume/Settings, focus mặc định ở Resume; gán `InputSystemUIInputModule`.
5. Tạo touch overlay với hai OnScreenStick và nút Attack/Pause, gắn `SafeAreaPanel`/`TouchOverlayVisibility`. Giữ menu tương tác cả bằng click, tap và gamepad navigation.
6. Chạy Edit Mode tests, Play Mode test rồi kiểm tra thật trên từng thiết bị; nếu thiếu gamepad vật lý, đánh dấu **chưa kiểm chứng** chứ không suy từ việc giả lập thành PASS.

### Phần B — Ba ca tính toán **độc lập**

**Ca 1 — Desktop dùng phím chéo:** người chơi giữ `W+D`, tức move raw `(1,1)` trước clamping. Với `speed=5`, `dt=0.02`, hãy tính vector sau clamp, độ dài dịch chuyển và hai thành phần x/y trong một physics step.

**Ca 2 — Gamepad analog:** left stick `(0.3, 0.4)`, độ dài `0.5`; right stick `(0,1)` để ngắm lên trên, bất kể con trỏ chuột đang ở đâu. Với cùng tốc độ và `dt`, hãy tính dịch chuyển. Giải thích vì sao không normalized movement về vector unit length trong ca này.

**Ca 3 — Mouse pointer:** giả sử đã dùng Camera đổi screen pixel sang world direction `(3,4)`. Hướng bắn phải là vector unit `(0.6,0.8)`. Ca này không lấy trực tiếp pixel `(1900,800)` làm hướng ngắm và **không cộng dồn** movement với ca 1 hoặc ca 2.

### Phần C — Kiểm tra vòng đời điều khiển và UI

1. **Desktop:** đi bằng WASD, ngắm bằng mouse; mở Pause bằng Escape. Trong menu, gameplay không được tiếp tục bắn/di chuyển; Resume trả map về `Gameplay`.
2. **Gamepad:** dùng left/right stick và trigger, Start để Pause; điều hướng menu bằng D-pad, chọn Resume bằng Submit, quay lại bằng Cancel. Focus phải hiển thị rõ ngay khi menu mở.
3. **Touch:** giữ đồng thời hai ngón trên các stick, bắn bằng nút ảo; thử chuyển orientation và kiểm tra nút nằm trong safe area.
4. **Touch có Gamepad ảo:** sau một lần chạm, nếu `currentControlScheme` báo `Gamepad`, overlay vẫn phải hiện theo tùy chọn mobile, không biến mất.
5. **Gamepad Bluetooth trên mobile:** ghép/rút tay cầm, dùng lựa chọn ẩn/hiện overlay; nếu rút giữa trận, người chơi phải có đường phục hồi input hoặc Pause an toàn.
6. **Rebind:** đổi keyboard `Attack` từ Space sang phím phù hợp (ví dụ `J`), thoát và mở lại game, kiểm tra binding override được load. Chuột và gamepad vẫn dùng binding của chúng.
7. **Accessibility:** thử bố cục tay trái, vùng chạm lớn, giảm/tắt rung, chỉ dùng bàn phím ở menu và kiểm tra text prompt thay đổi theo thiết bị/binding.

### Bảng tự đối chiếu

| Ca độc lập | Kết quả đúng |
| --- | --- |
| Raw keyboard `(1,1)` sau `LimitMove` | Xấp xỉ **`(0.7071, 0.7071)`**, độ dài bằng 1 |
| Desktop diagonal: `5 × 0.02 × unitMove` | Dịch chuyển xấp xỉ **`(0.07071, 0.07071)`**, độ dài **0.1 unit** |
| Analog left stick `(0.3,0.4)` | Giữ độ dài **0.5**, không biến thành 1 |
| Analog movement trong `0.02 s` | Dịch chuyển **`(0.03, 0.04)`**, độ dài **0.05 unit** |
| Gamepad aim `(0,1)` khi mouse ở `(1900,800)` | **`(0,1)`**, vì không ưu tiên pointer trong Gamepad scheme |
| Mouse world aim direction `(3,4)` | Hướng chuẩn hóa **`(0.6,0.8)`** |
| Game mở Pause | `UI` map được bật; `Gameplay/Move` không còn hoạt động; selected button hợp lệ |
| Nút ảo tạo Gamepad ảo | **Không** coi `currentControlScheme == "Gamepad"` là dấu hiệu chắc chắn của tay cầm vật lý |
| Chuyển touch ↔ gamepad vật lý | Game có điều khiển thay thế rõ; không bị stuck input hoặc mất focus |
| Rebind Attack trên Keyboard | Lưu override của binding keyboard, **không** vô ý thay trigger gamepad |

**Các con số ở bảng là kết quả tính tay từ dữ kiện, không phải số đo độ trễ thiết bị.** Vị trí world của mouse phụ thuộc Camera; bài chỉ đưa direction sau phép đổi để phép tính đủ xác định. Kết quả test phần mềm và trải nghiệm vật lý trên thiết bị là hai mức xác minh khác nhau.

### Checklist nghiệm thu theo nền tảng

| Tình huống | Desktop | Mobile Touch | Gamepad |
| --- | --- | --- | --- |
| Move + Aim + Attack đồng thời | WASD + mouse + click | Hai touch + nút bắn | Left/right stick + trigger |
| Pause và Resume | Escape/keyboard + mouse | Nút Pause ảo + tap | Start + Cancel/Submit |
| Focus menu/điều hướng | Keyboard/Tab hoặc mouse | Tap đúng vùng nút | D-pad/stick, focus hiển thị |
| Rebind hoặc layout option | Đổi phím và lưu | Đổi kích thước/vị trí overlay | Đổi nút và hiển thị glyph phù hợp |
| Mất thiết bị / đổi context | Mất focus cửa sổ | Xoay máy, app nền, safe area | Bluetooth disconnect/reconnect |
| Thiết bị đích | Windows/macOS/Linux theo build | Android/iOS thật | Tay cầm USB/Bluetooth được hỗ trợ |

**Đánh dấu PASS/FAIL/CHƯA THỬ cho từng ô** dựa trên lần chạy thật. Không đánh dấu Android/iOS đã đạt chỉ vì dùng chế độ Device Simulator trong Editor.

## 12. Lỗi thường gặp và cách gỡ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| Keyboard/Mouse không điều khiển Player | Input System chưa active, sai Action Map/binding, `PlayerInput` chưa pair thiết bị. | Kiểm tra Package Manager, Active Input Handling, `currentActionMap` và Input Debugger. |
| WASD đi chéo nhanh hơn | Vector `(1,1)` bị dùng trực tiếp với speed. | Clamp độ dài movement về tối đa 1, giữ analog nhỏ hơn 1. |
| Gamepad stick tự di chuyển khi không chạm | Analog drift/noise. | Đặt deadzone processor và thử nhiều tay cầm thật. |
| Right stick làm nhân vật ngắm về tọa độ pixel bất thường | Trộn stick direction với `<Mouse>/position`. | Hai actions `AimStick` và `Point`, chuyển pointer sang world direction. |
| Chuột ngắm lệch khi camera nghiêng | `ScreenToWorldPoint` dùng depth đơn giản cho mặt phẳng không phù hợp. | Ray từ camera cắt gameplay plane, kiểm tra Camera/Canvas. |
| Một lần bấm gây hai lần Attack | Cùng input được xử lý ở callback và `Update`, hoặc hai listener. | Một nguồn hành động, `WasPressedThisFrame`/interaction phù hợp và unsubscribe event. |
| Đang mở menu vẫn di chuyển | Gameplay/UI maps cùng bật không chủ đích hoặc code đọc input toàn cục. | `SwitchCurrentActionMap("UI")` và chặn movement theo context. |
| Gamepad không chọn được Resume | EventSystem không có focus, UI module/bindings sai. | `SetSelectedGameObject`, UI Navigate/Submit/Cancel và pairing. |
| Touch stick biến mất sau lần kéo đầu | OnScreenStick tạo Gamepad ảo, UI bị ẩn vì scheme `Gamepad`. | Tách chính sách overlay khỏi scheme string; hỗ trợ tắt/hiện có chủ đích. |
| Hai ngón chạm nhưng chỉ một nút hoạt động | Gesture ownership/pointer ID hoặc OnScreen controls cấu hình sai. | Thử multi-touch thực, UI raycast và chế độ isolated actions nếu package hỗ trợ. |
| Nút bị khuất dưới notch | Anchors pixel cố định, bỏ qua safe area. | `Screen.safeArea`, CanvasScaler và thử orientation/resolution. |
| Rút gamepad khiến Player tiếp tục đi | Input state không được reset khi mất pairing/device. | Xử lý device change, cập nhật intent, cung cấp fallback/Pause. |
| Rebind làm mất nút Pause hoặc hai action trùng | Không kiểm tra conflict/context; override lưu/khôi phục không đúng. | Conflict detection, Cancel/Reset, hiển thị effective binding, version settings. |
| UI bấm được bằng chuột nhưng gamepad không | Chỉ có pointer click, thiếu Navigate/Submit hoặc focus. | Thử navigation riêng, dùng InputSystemUIInputModule. |
| Mobile giật khi dùng overlay | Quá nhiều UI raycasts/layout rebuild, update strings mỗi frame. | Profiler UI/CPU, Canvas phân vùng hợp lý và giới hạn allocation. |
| Editor ổn nhưng máy thật lỗi | Input layout, touch, orientation, OS pause, graphics/performance khác. | Build trên target, kiểm tra với thiết bị thật và ghi phiên bản/config. |

## 13. Câu hỏi tự kiểm tra

1. Vì sao Input Actions giúp một game hỗ trợ desktop/mobile/gamepad tốt hơn việc gọi `Input.GetKey` tại mọi script?
2. `Control Scheme` khác `Action Map` ở trách nhiệm nào?
3. Vì sao mouse position và right-stick vector không nên coi là cùng một loại dữ liệu aim?
4. Với input `(1,1)`, vì sao phải giới hạn độ dài movement? Khi analog magnitude 0.5 thì sao?
5. `WasPressedThisFrame()` khác `IsPressed()` về ý nghĩa gameplay thế nào?
6. Tại sao movement physics nên áp trong `FixedUpdate` nhưng sự kiện button ngắn nên được thu nhận ở `Update` hoặc input callback?
7. OnScreenStick `<Gamepad>/leftStick` có thể khiến control scheme đổi thành gì? Từ đó có nên ẩn overlay ngay không?
8. Vì sao `Gamepad.current` không đủ để khẳng định có một tay cầm **vật lý**?
9. Khi mở Pause, vì sao phải chuyển map và thiết lập selected button cho UI?
10. Khi dùng InputSystemUIInputModule, vì sao không nên để StandaloneInputModule cũ cùng xử lý input một cách vô ý?
11. Điều gì xảy ra nếu callback event của Player không được hủy đăng ký khi reload scene?
12. Tại sao rebinding nên lưu override thay vì sửa thẳng asset `.inputactions` trong player build?
13. `Screen.safeArea` giúp những thiết bị nào và còn cần thử gì khi đổi orientation?
14. Vì sao test NUnit cho `ResolveFacing` không thay thế được kiểm thử multi-touch và Bluetooth gamepad?

**Gợi ý đáp án:** (1) Tách input device khỏi hành động gameplay. (2) Scheme nhóm thiết bị, map nhóm ngữ cảnh hành động. (3) Pixel tuyệt đối khác direction analog. (4) Tránh tăng tốc đường chéo, giữ analog nhỏ hơn 1 để đi chậm. (5) Một lần nhấn so với giữ nút. (6) PlayerLoop input và physics ticks khác nhịp. (7) Có thể là `Gamepad` ảo, không nên tự ẩn. (8) On-screen controls mô phỏng Gamepad. (9) Tránh gameplay nhận input menu và để gamepad có focus. (10) Có thể xử lý input hai lần. (11) Phát event trùng hoặc gọi object đã hủy. (12) Lưu cấu hình theo người dùng và không phụ thuộc khả năng ghi asset. (13) Notch/thanh điều hướng/màn hình bo góc; thử nhiều độ phân giải và xoay. (14) Hành vi phần cứng/touch ID/OS khác test thuần.

## Kết luận

Thích nghi điều khiển Unity cho **desktop, mobile và tay cầm** bắt đầu bằng việc tách **ý định gameplay** khỏi tín hiệu thiết bị. Một bộ `Input Actions` cùng các map `Gameplay`/`UI`, `PlayerInput` và những bindings đúng ngữ nghĩa cho phép nhân vật di chuyển, ngắm, tấn công, Pause bằng bàn phím–chuột, stick vật lý hoặc joystick ảo mà không nhân ba logic gameplay. Nhưng thành công còn phụ thuộc trải nghiệm: **deadzone, focus menu, safe area, multi-touch, rút/cắm gamepad, prompt theo binding và khả năng rebind**. Hãy kiểm thử phép tính input bằng NUnit, xác nhận map/lifecycle trong Play Mode, rồi thử tương tác thật trên từng thiết bị đích. Khi đó game giữ hành vi nhất quán nhưng vẫn tôn trọng cách cầm, nhìn và thao tác riêng của người chơi trên từng nền tảng.




