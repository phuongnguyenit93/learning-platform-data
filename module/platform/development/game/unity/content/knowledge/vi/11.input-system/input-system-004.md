# Quản lý binding, interaction và xử lý giá trị đầu vào trong Unity

Trong một trò chơi, thao tác **di chuyển** có thể đến từ WASD trên bàn phím, cần analog của tay cầm hoặc joystick cảm ứng. Thao tác **nhảy** có thể đến từ phím Space hay nút phía dưới của gamepad. Một cú nhấn ngắn có thể là tấn công thường, còn giữ nút đủ lâu có thể là nạp đòn. Nếu mọi script tự hỏi “đã bấm phím nào?” thì khi đổi thiết bị, mở menu, đổi phím hoặc hỗ trợ nhiều người chơi, logic rất dễ trở nên rối.

**Unity Input System** giải quyết vấn đề bằng cách tách **ý định của người chơi** khỏi **thiết bị phát sinh tín hiệu**. Game định nghĩa những hành động như `Move`, `Jump` và `Interact`; các **binding** nối những hành động đó với control của thiết bị; **interaction** xác định cách diễn giải việc nhấn/giữ/thả; **processor** biến đổi giá trị đầu vào trước khi game sử dụng.

Bài học thuộc chương **Nhập liệu** của module **GAME_UNITY**, nơi bạn phát triển trò chơi bằng Unity, tổ chức scene và prefab, lập trình hành vi với C# và `MonoBehaviour`, kết nối vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm ở đây là **quản lý binding, interaction và giá trị đầu vào**, không phải chỉ thay một lệnh đọc phím cũ bằng một lệnh mới.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa `InputActionAsset`, `Action Map`, `InputAction`, `Binding`, `Composite`, `Interaction` và `Processor`.
2. Cấu hình một hành động từ nhiều thiết bị, ví dụ WASD/gamepad cho di chuyển và Space/gamepad cho nhảy.
3. Chọn kiểu action `Value`, `Button` hay `Pass Through` phù hợp với gameplay.
4. Sử dụng các pha `started`, `performed` và `canceled` mà không nhầm một lần callback với một frame.
5. Đọc `Vector2` liên tục, xử lý sự kiện nhấn nút, áp dụng dead zone và quản lý thứ tự Update/FixedUpdate.
6. Chuyển giữa Action Maps gameplay/UI, quản lý vòng đời `Enable`/`Disable`, tránh đăng ký callback trùng.
7. Hỗ trợ đổi phím lúc chạy bằng binding overrides, lưu và khôi phục cấu hình người chơi.
8. Kiểm thử đa thiết bị, mất focus, pause, nhiều người chơi và hiệu năng trên bản build mục tiêu.

## 2. Mô hình tổng quan của Input System

Một cấu hình input theo action có thể được hiểu như sau:

~~~mermaid
flowchart LR
    D[Thiết bị: Keyboard / Gamepad / Touch] --> C[Control: key, button, stick]
    C --> B[Binding hoặc Composite]
    B --> P[Processor: deadzone, scale, invert]
    P --> I[Interaction: press, tap, hold]
    I --> A[InputAction: Move / Jump / Interact]
    A --> G[Gameplay code / UI / Animator / motor]
~~~

Sơ đồ biểu diễn một luồng khái niệm. Trình tự thực tế của processor, composite và interaction có quy tắc riêng theo cấu hình action/binding của Input System; đừng dùng sơ đồ này để suy ra mọi callback sẽ được phát đúng một lần.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| `InputActionAsset` | Tập hợp cấu hình input được lưu dưới dạng asset | `GameControls.inputactions` |
| `InputActionMap` | Nhóm các action có thể bật/tắt cùng nhau | `Gameplay`, `UI`, `Vehicle` |
| `InputAction` | Một ý định hoặc giá trị logic mà code đọc | `Move`, `Jump`, `Look`, `Interact` |
| `Binding` | Đường nối từ một control hoặc nhóm control đến action | `<Keyboard>/space` → `Jump` |
| `Composite` | Kết hợp nhiều control thành một giá trị | WASD → `Vector2` |
| `Interaction` | Diễn giải nhấn, giữ, thả theo điều kiện và thời gian | `Press`, `Tap`, `Hold` |
| `Processor` | Biến đổi giá trị đầu vào theo quy tắc | `Stick Deadzone`, `Scale Vector2` |
| `Control Scheme` | Mô tả nhóm thiết bị/binding phù hợp | `Keyboard&Mouse`, `Gamepad` |

Một action có thể có **nhiều binding**. Ví dụ, cả `<Keyboard>/space` và `<Gamepad>/buttonSouth` cùng kích hoạt action `Jump`. Code gameplay chỉ làm việc với `Jump`, không cần biết nút đến từ đâu trong mọi đường xử lý.

## 3. Chuẩn bị dự án và Input Actions asset

Các ví dụ sử dụng **Input System package** của Unity (namespace `UnityEngine.InputSystem`), không sử dụng API Input Manager cũ như `Input.GetKeyDown` làm đường điều khiển chính. Tên menu và một số chi tiết giao diện có thể khác theo phiên bản Unity.

### Thiết lập

1. Mở **Window → Package Manager**, cài hoặc xác nhận package **Input System** có trong dự án.
2. Trong **Project Settings → Player → Active Input Handling**, chọn **Input System Package** hoặc **Both** nếu còn phần mềm cần cơ chế cũ; Unity có thể yêu cầu khởi động lại Editor.
3. Trong Project, tạo một **Input Actions asset** qua mục Create phù hợp với phiên bản Unity, ví dụ `GameControls.inputactions`.
4. Mở Input Actions Editor và tạo hai Action Maps: `Gameplay` và `UI`.
5. Trong `Gameplay`, tạo action `Move`, `Jump` và `Interact`. Có thể thêm `Look`, `Attack` hoặc `Pause` theo nhu cầu.
6. Lưu asset; nếu dự án sử dụng lớp C# wrapper tự sinh, bật tùy chọn sinh lớp C# trong Inspector và làm theo cấu hình generator của phiên bản hiện tại.

**Lưu ý:** Chọn **Both** có thể phù hợp khi chuyển đổi dự án cũ, nhưng nếu hai hệ cùng xử lý một thao tác, game có thể vô tình kích hoạt logic hai lần. Hãy quy định một đường input chính cho từng tính năng và kiểm thử cả Keyboard, Gamepad và UI.

### Cấu hình hành động đề xuất

| Action Map | Action | Action Type | Control Type | Binding ví dụ |
| --- | --- | --- | --- | --- |
| `Gameplay` | `Move` | Value | Vector2 | 2D Vector composite WASD, `<Gamepad>/leftStick` |
| `Gameplay` | `Look` | Value hoặc Pass Through tùy thiết kế | Vector2 | `<Mouse>/delta`, `<Gamepad>/rightStick` |
| `Gameplay` | `Jump` | Button | Button | `<Keyboard>/space`, `<Gamepad>/buttonSouth` |
| `Gameplay` | `Interact` | Button | Button | `<Keyboard>/e`, `<Gamepad>/buttonWest` |
| `Gameplay` | `Pause` | Button | Button | `<Keyboard>/escape`, `<Gamepad>/start` |
| `UI` | `Navigate` | Pass Through hoặc Value theo cấu hình UI | Vector2 | WASD, D-pad hoặc left stick |
| `UI` | `Submit` | Button | Button | Enter, gamepad `buttonSouth` |
| `UI` | `Cancel` | Button | Button | Escape, gamepad `buttonEast` |

Đây là **một cấu hình minh họa**, không phải chuẩn bắt buộc. Với UI, nên dùng action asset và thiết lập tương thích với `InputSystemUIInputModule`; không tự đổi tên action của UI module rồi cho rằng EventSystem sẽ tự tìm đúng mà chưa nối reference tương ứng.

## 4. Binding: nối ý định với thiết bị

Một binding có thể trỏ trực tiếp tới một control:

~~~text
<Keyboard>/space         → Jump
<Gamepad>/buttonSouth     → Jump
<Keyboard>/e             → Interact
<Gamepad>/leftStick      → Move
~~~

**Control path** mô tả một loại thiết bị/control mà Input System có thể khớp ở runtime. Người dùng không phải lập trình riêng “Nếu Space thì Jump, nếu buttonSouth thì Jump”; nhiều binding có thể trỏ về cùng action.

### 4.1. Composite 2D Vector: WASD thành Vector2

Trong Input Actions Editor, thêm binding **2D Vector Composite** cho `Move`, rồi gán các part:

| Part | Control |
| --- | --- |
| Up | `<Keyboard>/w` |
| Down | `<Keyboard>/s` |
| Left | `<Keyboard>/a` |
| Right | `<Keyboard>/d` |

Khi chỉ giữ W, giá trị có thể là `(0, 1)`; khi giữ A là `(-1, 0)`. Với composite được cấu hình để chuẩn hóa vector, nhấn W+D có thể cho vector chéo được chuẩn hóa thay vì cộng trực tiếp thành một tốc độ nhanh hơn trên đường chéo.

**Cần phân biệt:** composite có những chế độ tính giá trị khác nhau như digital normalized, digital và analog tùy phiên bản Input System. Đừng mặc định mọi composite luôn có độ dài tối đa bằng 1; kiểm tra thuộc tính **Mode** và quan sát giá trị thật. Nếu game cần thống nhất tốc độ chéo, cũng có thể chủ động giới hạn độ lớn `Vector2` trong mã motor.

### 4.2. Một action, nhiều binding, nhiều thiết bị

Để `Move` hỗ trợ gamepad, thêm binding `<Gamepad>/leftStick` bên cạnh composite WASD. Khi gamepad phát giá trị, code đọc cùng action `Move`. Việc xác định control nào đang cung cấp giá trị khi có nhiều input đồng thời phụ thuộc vào loại action, mức độ tác động (*actuation*) và cấu hình Input System; không nên giả định hệ thống sẽ cộng vector từ mọi thiết bị.

Nếu thiết kế game **hai người chơi**, không chỉ thêm binding cho hai gamepad vào cùng một đối tượng điều khiển chung: cần **ghép thiết bị theo người chơi** và cấp các action instance phù hợp, chẳng hạn qua `PlayerInput` và `PlayerInputManager`.

### 4.3. Binding group và control scheme

Control Scheme giúp mô tả bộ thiết bị cần thiết. Ví dụ:

- `Keyboard&Mouse`: sử dụng bàn phím và chuột.
- `Gamepad`: sử dụng tay cầm.
- `Touch`: dùng các control cảm ứng hoặc UI joystick đã thiết kế.

Binding có thể được gán nhóm (binding groups) để chỉ áp dụng cho scheme phù hợp. `PlayerInput` có thể chọn scheme và ghép thiết bị cho player theo cấu hình. Không nên suy luận thiết bị đang dùng chỉ từ cái tên nút cuối cùng được nhấn nếu game hỗ trợ hotswap, multiplayer hay thiết bị đặc biệt.

## 5. Action Type quyết định cách diễn giải input

Trong Input Actions Editor, ba loại action cơ bản ảnh hưởng đến cách hành động chuyển pha và phát callback:

| Action Type | Mục đích | Đặc điểm điển hình |
| --- | --- | --- |
| **Value** | Giá trị có thể thay đổi liên tục: di chuyển, hướng cần analog | Theo dõi control đang tác động; `performed` có thể phát nhiều lần khi giá trị thay đổi; `canceled` khi không còn tác động theo ngưỡng. |
| **Button** | Một thao tác nhấn/thả: Jump, Interact | Có ngưỡng nhấn, có thể dùng interaction để quyết định khi nào `performed`. |
| **Pass Through** | Truyền sự thay đổi giá trị qua mà ít phân xử giữa nhiều control | Thường phát `performed` cho các thay đổi input mà không đi theo chu trình `started/canceled` thông thường; hữu ích khi muốn nhận nhiều nguồn input độc lập. |

Đừng coi `Pass Through` là “Button nhưng nhanh hơn”, hoặc coi `Value.performed` chỉ phát một lần khi bắt đầu giữ. Thay đổi action type là thay đổi **hợp đồng** giữa Input System và code gameplay.

### Ví dụ: đọc Move và nhận Jump

- Với `Move` là `Value / Vector2`, motor có thể đọc `move.ReadValue<Vector2>()` để xác định hướng ở một thời điểm.
- Với `Jump` là `Button`, logic có thể nghe `jump.performed` để bắt một yêu cầu nhảy khi điều kiện interaction được thỏa.
- Nếu cần biết trạng thái đang giữ nút, có thể đọc `jump.IsPressed()` thay vì coi một callback `performed` là trạng thái duy trì mãi mãi.

**Nguyên tắc:** phân biệt **giá trị đang có**, **sự kiện chuyển pha** và **quy tắc game**. Người chơi bấm Jump không đồng nghĩa nhân vật được phép nhảy; kiểm tra chạm đất, cooldown và trạng thái nhân vật vẫn thuộc logic gameplay.

## 6. Interaction: Press, Tap, Hold và các pha của action

Interaction trả lời câu hỏi “**như thế nào** thì một control được tính là thực hiện action?”. Ví dụ, cùng một nút bắn nhưng nhấn ngắn là tấn công thường, giữ đủ thời gian là nạp đòn.

### 6.1. Các pha thường gặp

| Pha | Ý nghĩa chung | Sử dụng phù hợp |
| --- | --- | --- |
| `Waiting` | Action chưa có interaction tích cực | Trạng thái chờ ở đầu hoặc sau khi kết thúc |
| `Started` | Một interaction đã bắt đầu theo dõi hành động | Bắt đầu hiệu ứng nạp, hiển thị thanh tiến độ |
| `Performed` | Điều kiện của action/interaction được thỏa | Nhảy, xác nhận, bắn hoặc kích hoạt thao tác |
| `Canceled` | Interaction đang diễn ra bị kết thúc/hủy | Hủy nạp đòn, dọn UI hoặc khôi phục trạng thái |
| `Disabled` | Action chưa được bật | Không nhận input cho gameplay trong map đã tắt |

Callback tương ứng trong C#:

~~~csharp
action.started += OnStarted;
action.performed += OnPerformed;
action.canceled += OnCanceled;
~~~

**Quan trọng:** Không phải mọi action đều đi qua cả ba callback trong mọi lần tương tác. Phụ thuộc vào **Action Type**, interaction nào được áp dụng, ngưỡng press, cách input biến đổi và thao tác tắt action. Ví dụ, action `Pass Through` thường chỉ có `performed` cho các giá trị thay đổi.

### 6.2. Những interaction thường dùng

| Interaction | Cách diễn giải | Tình huống |
| --- | --- | --- |
| **Press** | Kích hoạt khi nhấn, khi thả hoặc theo cả hai phía tùy cấu hình behavior | Jump, bắn, xác nhận |
| **Tap** | Nhấn và thả trong khoảng thời gian ngắn hơn ngưỡng cho phép | Né nhanh, tương tác ngắn |
| **Slow Tap** | Yêu cầu giữ trong khoảng tối thiểu rồi thả theo điều kiện của interaction | Tấn công nặng cần giữ |
| **Hold** | Đạt thời gian giữ tối thiểu trong khi nút vẫn đang nhấn | Nạp năng lượng, mở hộp cần giữ |
| **Multi Tap** | Nhiều lần nhấn/thả trong giới hạn thời gian | Double tap để lướt |

Ví dụ cấu hình một binding `<Keyboard>/f` với `Hold(duration=0.5)` để yêu cầu người chơi giữ phím khoảng 0,5 giây trước khi xác nhận. Trong Input Actions Editor có thể đặt interaction ở **binding** hoặc **action**; phạm vi đó ảnh hưởng đến những control dùng chung quy tắc.

Nếu khai báo nhiều interaction trên cùng action/binding, thứ tự và quy tắc phối hợp giữa chúng ảnh hưởng đến interaction nào được kích hoạt đầu tiên và khi nào nhường quyền. Đừng suy luận rằng `Tap` và `Hold` cùng trên một nút sẽ tự phát hai event hoàn toàn độc lập. Hãy thiết kế bằng state, log phases và thử nhấn ngắn/giữ/thả.

### 6.3. Ví dụ đo các pha của Hold

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class HoldLogger : MonoBehaviour
{
    [SerializeField] private InputActionReference chargeAction;

    private InputAction action;

    private void Awake()
    {
        action = chargeAction != null ? chargeAction.action : null;
    }

    private void OnEnable()
    {
        if (action == null)
            return;

        action.started += OnStarted;
        action.performed += OnPerformed;
        action.canceled += OnCanceled;
        action.Enable();
    }

    private void OnDisable()
    {
        if (action == null)
            return;

        action.started -= OnStarted;
        action.performed -= OnPerformed;
        action.canceled -= OnCanceled;
        action.Disable();
    }

    private void OnStarted(InputAction.CallbackContext context)
    {
        Debug.Log("Bắt đầu giữ nút.", this);
    }

    private void OnPerformed(InputAction.CallbackContext context)
    {
        Debug.Log("Điều kiện Hold đã thỏa.", this);
    }

    private void OnCanceled(InputAction.CallbackContext context)
    {
        Debug.Log("Kết thúc/hủy thao tác giữ.", this);
    }
}
~~~

**Cách thử:** tạo action kiểu `Button`, gán Space và interaction `Hold` với duration phù hợp, kéo action vào `Charge Action`. Bấm rất ngắn, bấm đủ lâu, giữ rồi thả; xem Console để phân biệt các pha. Nếu action cũng được sử dụng bởi `PlayerInput` hoặc manager khác, **không để hai script cùng tự bật/tắt cùng một action theo hai vòng đời khác nhau**; ví dụ này giả định `HoldLogger` là bên duy nhất quản lý việc enable/disable của action ấy.

## 7. Processor: chỉnh giá trị trước khi gameplay sử dụng

Trong khi interaction quyết định *khi nào* một thao tác được xem là thực hiện, **processor** thay đổi *giá trị* mà action nhận.

| Processor | Tác dụng | Ví dụ sử dụng |
| --- | --- | --- |
| **Stick Deadzone** | Loại nhiễu quanh vị trí trung tâm cần analog | Gamepad drift nhẹ khi không chạm cần |
| **Axis Deadzone** | Vùng chết cho giá trị một chiều | Trigger hoặc trục analog |
| **Normalize Vector2** | Chuẩn hóa hướng vector theo quy tắc processor | Tránh thao tác theo độ dài không mong muốn |
| **Scale Vector2** | Nhân giá trị hai trục theo hệ số cấu hình | Điều chỉnh độ nhạy đầu vào |
| **Invert Vector2** | Đảo chiều một hoặc hai trục | Tùy chọn đảo trục nhìn |
| **Clamp** | Giới hạn giá trị trong khoảng được định nghĩa | Chuẩn hóa giá trị trục cho logic |

Một dead zone có thể biến một giá trị cần analog rất nhỏ thành 0, giúp nhân vật không tự di chuyển dù tay cầm đang ở trạng thái nghỉ. Nhưng dead zone quá lớn có thể làm mất khả năng điều khiển tinh tế; cần thử trên nhiều tay cầm thực tế.

### 7.1. Phân biệt processor của binding và logic gameplay

Ví dụ `Move` đọc ra `Vector2(0.6, 0.8)`. Motor có thể dùng vector này để quyết định hướng và tốc độ theo thiết kế. Nếu game không muốn tốc độ lớn hơn 1 theo đường chéo:

~~~csharp
Vector2 direction = moveAction.ReadValue<Vector2>();
direction = Vector2.ClampMagnitude(direction, 1f);
~~~

Đây là giới hạn trong **logic gameplay**, không phải thay thế hoàn toàn processor. Processor xử lý tín hiệu theo cấu hình và có thể phục vụ nhiều consumer; logic gameplay quyết định tốc độ, gia tốc, lực hay điều kiện di chuyển.

### 7.2. Cẩn thận khi áp dụng processor cho Mouse delta

`<Mouse>/delta` thường biểu diễn **mức thay đổi** vị trí chuột giữa các lần cập nhật input, không giống vector cần analog đã được giới hạn trong khoảng -1..1. Không nên áp dụng dead zone/normalize giống hệt gamepad stick rồi cho rằng cảm giác nhìn sẽ đúng.

Nếu `Look` nhận cả mouse delta lẫn right stick, bạn có thể dùng các **binding hoặc processor riêng** và logic motor phù hợp với loại tín hiệu. Đừng tùy tiện nhân `Time.deltaTime` vào mouse delta rồi nhân lần nữa ở nơi khác; cách chuyển đổi input thành góc nhìn phải thống nhất và được thử theo FPS.

## 8. Đọc InputAction bằng C#: polling và callback

Input System hỗ trợ hai cách đọc thường gặp:

1. **Polling:** đọc giá trị hiện tại bằng `ReadValue<T>()` hoặc kiểm tra trạng thái với `IsPressed()`.
2. **Callback:** đăng ký `started`/`performed`/`canceled`, xử lý ngay khi action chuyển pha theo thiết lập.

Chọn theo bản chất dữ liệu: di chuyển analog thường được đọc lặp lại, còn nhấn Jump/Interact thường được chuyển thành **một yêu cầu hành động**.

### 8.1. Ví dụ kết hợp Move và Interact

Trong asset `GameControls.inputactions`, cấu hình:

- `Gameplay/Move`: `Value`, `Vector2`, có WASD composite và gamepad leftStick.
- `Gameplay/Interact`: `Button`, có E và gamepad buttonWest.

Gắn script sau lên Player có `Rigidbody2D`:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class PlayerActionMotor2D : MonoBehaviour
{
    [SerializeField] private InputActionAsset controls;
    [SerializeField, Min(0f)] private float moveSpeed = 4f;

    private InputActionMap gameplay;
    private InputAction moveAction;
    private InputAction interactAction;
    private Rigidbody2D body;
    private Vector2 moveDirection;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();

        if (controls == null)
        {
            Debug.LogError("Chưa gán InputActionAsset.", this);
            enabled = false;
            return;
        }

        gameplay = controls.FindActionMap("Gameplay", false);
        moveAction = gameplay?.FindAction("Move", false);
        interactAction = gameplay?.FindAction("Interact", false);

        if (gameplay == null ||
            moveAction == null ||
            interactAction == null)
        {
            Debug.LogError("Thiếu Gameplay/Move hoặc Interact.", this);
            enabled = false;
        }
    }

    private void OnEnable()
    {
        if (gameplay == null || interactAction == null)
            return;

        interactAction.performed += HandleInteract;
        gameplay.Enable();
    }

    private void Update()
    {
        if (moveAction == null)
            return;

        moveDirection = Vector2.ClampMagnitude(
            moveAction.ReadValue<Vector2>(), 1f);
    }

    private void FixedUpdate()
    {
        if (body == null)
            return;

        body.MovePosition(
            body.position + moveDirection * moveSpeed * Time.fixedDeltaTime);
    }

    private void HandleInteract(InputAction.CallbackContext context)
    {
        Debug.Log("Người chơi yêu cầu tương tác.", this);
        // Hệ tương tác kiểm tra mục tiêu và khoảng cách tại đây.
    }

    private void OnDisable()
    {
        if (interactAction != null)
            interactAction.performed -= HandleInteract;

        gameplay?.Disable();
        moveDirection = Vector2.zero;
    }
}
~~~

**Thiết lập để thử:** tạo Player có `Rigidbody2D` 2D dạng **Kinematic** cho mẫu motor di chuyển bằng `MovePosition` và collider thích hợp, gắn script, kéo `GameControls` vào trường `Controls`. Đảm bảo scene có camera nhìn thấy Player, rồi di chuyển bằng WASD/gamepad. Với game platformer có gravity, va chạm và nhảy, cần thay motor đơn giản này bằng logic di chuyển vật lý phù hợp, không xem đây là mã platformer hoàn chỉnh.

### Tại sao đọc ở Update và sử dụng trong FixedUpdate?

Input System có chế độ cập nhật riêng (Dynamic/Fixed/Manual tùy cấu hình). Với nhiều game, đọc input và chuyển thành **trạng thái mong muốn** trong `Update`, rồi áp dụng lực hoặc di chuyển vật lý trong `FixedUpdate` là một lựa chọn dễ hiểu.

`FixedUpdate` có thể chạy nhiều lần hoặc không chạy trong một frame. Nếu chỉ bắt “vừa nhấn Jump” bằng một kiểm tra ngắn trong `FixedUpdate`, bạn có thể bỏ lỡ một thao tác xảy ra giữa các bước vật lý. Đối với nút có tính thời điểm, hãy dùng callback `performed` để **ghi yêu cầu nhảy**, rồi xử lý yêu cầu trong motor vật lý theo luật game.

### 8.2. Chú ý quyền sở hữu Action Map

Script trên chủ động gọi `gameplay.Enable()` và `gameplay.Disable()`; vì vậy nó **giả định là chủ sở hữu vòng đời của Gameplay map**. Nếu `PlayerInput` hoặc nhiều script khác cùng quản lý một `InputActionMap`, việc một script disable map có thể tắt input của các hệ còn lại.

Trong game lớn, nên để **một input coordinator/PlayerInput** điều khiển bật/tắt map; các consumer khác chỉ đăng ký callback hoặc đọc giá trị trong thời gian map được chủ sở hữu bật. Tham chiếu đến cùng `InputActionAsset` không tự cấp cho từng script một bản copy riêng.

## 9. Dùng callback để không bỏ lỡ thao tác ngắn

Ví dụ game platformer cần xếp hàng một lệnh Jump để thực hiện trong bước vật lý:

~~~csharp
// Đây là các thành phần cần đưa vào một MonoBehaviour sở hữu
// hoặc được chủ sở hữu của Jump action cấp callback.
private bool jumpQueued;

private void OnJumpPerformed(InputAction.CallbackContext context)
{
    jumpQueued = true;
}

private void FixedUpdate()
{
    if (!jumpQueued)
        return;

    jumpQueued = false;

    // Kiểm tra điều kiện game (đang đứng đất, không bị khóa, ...)
    // trước khi áp dụng lực hoặc vận tốc nhảy lên Rigidbody2D.
}
~~~

Đây là **đoạn mã rút gọn**, không phải file script độc lập. Khi dùng, phải đăng ký `jumpAction.performed += OnJumpPerformed` và hủy trong vòng đời tương ứng. Nếu Action `Jump` được cấu hình với `Hold`, callback `performed` mang nghĩa “đã giữ đủ lâu”, không còn nghĩa “vừa bắt đầu nhấn”. Thiết kế interaction quyết định chính xác **khi nào** yêu cầu được phát.

Một cờ bool có thể gộp nhiều lần bấm rất nhanh thành một yêu cầu. Với game cần xử lý từng lần nhấn, có thể dùng bộ đếm hoặc hàng đợi sự kiện có giới hạn, hoặc buffer theo thời gian. Đừng tạo unbounded queue chỉ vì người chơi bấm rất nhiều trong vài frame.

### Input buffering và coyote time

Game platformer thường cho phép nhấn Jump hơi sớm trước khi chạm đất (input buffer) hoặc hơi muộn sau khi rời mép nền (coyote time). Cả hai là **quy tắc gameplay**, không phải interaction tự động của Input System.

- Input System ghi nhận **người chơi đã bấm** khi nào.
- Motor/character controller quyết định **lệnh đó còn hợp lệ trong bao lâu**.
- Hệ vật lý quyết định nhân vật có đáp ứng điều kiện nhảy ở bước FixedUpdate hiện tại hay không.

Có thể lưu timestamp bằng đồng hồ phù hợp, sau đó kiểm tra khoảng thời gian buffer trong motor. Hãy phân biệt thời gian game chịu ảnh hưởng của `Time.timeScale` và thời gian thực từ Input System nếu gameplay có pause hoặc slow motion.

## 10. Quản lý Action Maps: Gameplay, UI và Pause

Khi mở menu tạm dừng, người chơi thường không muốn nhân vật vẫn chạy nếu bấm các phím điều hướng UI. Tách action theo map giúp xác định **bối cảnh tương tác**:

~~~text
Gameplay đang hoạt động:
  Gameplay / Move, Jump, Interact, Pause

Mở Pause Menu:
  Tắt Gameplay hoặc khóa motor
  Bật UI / Navigate, Submit, Cancel

Đóng Pause Menu:
  Tắt UI menu nếu không còn dùng
  Bật Gameplay trở lại
~~~

Nếu dùng `PlayerInput`, có thể chuyển current action map:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
public sealed class InputContextSwitcher : MonoBehaviour
{
    private PlayerInput playerInput;

    private void Awake()
    {
        playerInput = GetComponent<PlayerInput>();
    }

    public void EnterGameplay()
    {
        playerInput.SwitchCurrentActionMap("Gameplay");
    }

    public void EnterMenu()
    {
        playerInput.SwitchCurrentActionMap("UI");
    }
}
~~~

Mẫu này giả định `PlayerInput` đã được cấu hình với action asset có hai map đúng tên, và **PlayerInput là bên quản lý** trạng thái các action map. Không chạy đồng thời với script khác tự gọi Enable/Disable trên cùng map mà không có kế hoạch phối hợp.

### UI cần InputSystemUIInputModule

Đối với UI dựa trên Unity UI/EventSystem, scene thường cần `EventSystem` sử dụng `InputSystemUIInputModule` và những action reference được gán đúng cho Navigate, Submit, Cancel, Point, Click, Scroll... tùy nhu cầu. Chuyển `PlayerInput` sang map `UI` **không bảo đảm** tự động chuyển toàn bộ module UI theo đó trong mọi cấu hình.

Với nhiều người chơi, hãy xem xét `MultiplayerEventSystem` và cách nối UI module riêng cho từng người nếu muốn các menu độc lập. Tránh có nhiều EventSystem quản lý cùng một Canvas mà không có thiết kế rõ.

### Pause và timeScale

`Time.timeScale = 0f` không tự Disable action map. Input System có thể vẫn tiếp tục nhận sự kiện input khi game pause; đây là điều cần thiết để người chơi bấm Cancel và thoát menu, nhưng cũng có thể khiến action gameplay không mong muốn vẫn phát callback.

Hãy xử lý pause bằng **trạng thái điều khiển**: bật map UI, tắt hoặc khóa Gameplay, đồng thời xử lý scaled/unscaled time cho animation UI và các coroutine. Không chỉ dựa vào việc `Time.timeScale=0f` để chặn mọi thao tác.

## 11. Đổi binding lúc chạy: interactive rebinding

Người chơi thường mong có thể đổi `Jump` từ Space sang một phím khác mà không sửa prefab hoặc script. Unity Input System hỗ trợ **binding override**: thay đường control đang sử dụng ở runtime mà không sửa định nghĩa binding gốc trong asset.

### 11.1. Binding index không phải action index

Ví dụ action `Move` có một composite 2D Vector gồm root và các part Up/Down/Left/Right; từng part có **binding index** riêng trong danh sách `action.bindings`. Muốn đổi phím W thành phím khác, phải chọn **index của part Up**, không chọn composite root.

Với `Jump`, một action có binding Keyboard và Gamepad: khi đổi binding Keyboard, không nên ghi override lên binding Gamepad. Cần xác định đúng binding dựa trên nhóm/control đã cấu hình và hiển thị tên binding cho người chơi.

### 11.2. Ví dụ thực hiện rebind một binding

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class JumpRebindMenu : MonoBehaviour
{
    [SerializeField] private InputActionReference jumpReference;
    [SerializeField, Min(0)] private int bindingIndex = 0;

    private InputActionRebindingExtensions.RebindingOperation operation;

    public void BeginRebind()
    {
        InputAction action =
            jumpReference != null ? jumpReference.action : null;

        if (action == null || operation != null)
            return;

        if (bindingIndex < 0 || bindingIndex >= action.bindings.Count ||
            action.bindings[bindingIndex].isComposite)
        {
            Debug.LogError("Binding index không hợp lệ.", this);
            return;
        }

        // Menu phải chuyển ra khỏi gameplay và disable action
        // cần rebind trước khi gọi phương thức này.
        if (action.enabled)
        {
            Debug.LogWarning(
                "Hãy Disable Jump action trước khi rebind.", this);
            return;
        }

        operation = action.PerformInteractiveRebinding(bindingIndex)
            .WithCancelingThrough("<Keyboard>/escape")
            .OnComplete(op => FinishRebind(op, true))
            .OnCancel(op => FinishRebind(op, false))
            .Start();
    }

    private void FinishRebind(
        InputActionRebindingExtensions.RebindingOperation op,
        bool completed)
    {
        if (operation != op)
            return;

        op.Dispose();
        operation = null;

        if (completed)
            Debug.Log("Đã gán binding override.", this);
        else
            Debug.Log("Đã hủy thao tác đổi binding.", this);
    }

    private void OnDisable()
    {
        if (operation != null)
            operation.Cancel(); // OnCancel gọi FinishRebind.
    }
}
~~~

**Cách thử:** trong UI cài đặt, người chơi chọn đổi Jump (Keyboard). Hệ thống điều phối chuyển sang menu và **disable Gameplay/Jump** trước, gọi `BeginRebind()`, hiển thị “Nhấn phím mới”; khi hoàn thành, hiển thị tên binding mới và bật lại map gameplay theo quy tắc chủ sở hữu.

**Lưu ý:** Đây là mẫu xử lý một binding index xác định. Trong dự án thật, cần dùng danh sách binding được kiểm soát, chọn đúng group `Keyboard&Mouse`, tránh gán các control không mong muốn (ví dụ chuột cho thao tác chỉ dùng phím), xử lý xung đột giữa Jump và Interact, hỗ trợ cancel bằng tay cầm, và khóa UI tránh bấm nhiều lần khi đang rebind.

Nếu rebind một part của composite WASD, chọn đúng index của part tương ứng. Khi người dùng kết thúc, hiển thị binding bằng API hiển thị của Input System như `GetBindingDisplayString(bindingIndex)` thay vì tự cắt chuỗi `effectivePath`.

### 11.3. Tại sao operation phải Dispose?

`PerformInteractiveRebinding` tạo một đối tượng operation có tài nguyên quản lý. Sau `OnComplete` hoặc `OnCancel`, cần `Dispose` operation và bỏ reference. Không giữ operation còn lắng nghe input sau khi menu đã đóng, và không gọi rebind mới chồng lên rebind cũ.

**Binding override** chỉ đổi cấu hình đang áp dụng trong runtime. Nó không tự ghi cấu hình mới vào file asset gốc, và có thể mất sau khi đóng game nếu không lưu.

## 12. Lưu và khôi phục binding overrides

Input System cung cấp API để xuất các override thành JSON rồi nhập lại. Với cấu hình nhỏ của một người chơi, có thể lưu JSON vào `PlayerPrefs` để minh họa. Trong sản phẩm có nhiều profile, tài khoản hoặc yêu cầu đồng bộ, hãy dùng tầng lưu trữ riêng.

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class BindingPreferences : MonoBehaviour
{
    [SerializeField] private InputActionAsset actions;

    private const string PreferencesKey = "Game.Input.BindingOverrides";

    public void Save()
    {
        if (actions == null)
            return;

        string json = actions.SaveBindingOverridesAsJson();
        PlayerPrefs.SetString(PreferencesKey, json);
        PlayerPrefs.Save();
    }

    public void Load()
    {
        if (actions == null ||
            !PlayerPrefs.HasKey(PreferencesKey))
            return;

        string json = PlayerPrefs.GetString(PreferencesKey);
        if (!string.IsNullOrWhiteSpace(json))
            actions.LoadBindingOverridesFromJson(json);
    }

    public void RestoreDefaults()
    {
        if (actions == null)
            return;

        actions.RemoveAllBindingOverrides();
        PlayerPrefs.DeleteKey(PreferencesKey);
        PlayerPrefs.Save();
    }
}
~~~

**Thứ tự sử dụng:** tạo hoặc lấy đúng action asset của người chơi, **Load override trước khi gameplay nhận input**, sau đó mới bật action maps; khi người chơi hoàn tất rebind, gọi `Save`. Để khôi phục mặc định, gọi `RestoreDefaults` rồi cập nhật văn bản nút binding trong UI.

### Vấn đề cần quyết định trong sản phẩm

- Nếu game cho nhiều người chơi trên cùng máy, mỗi người cần **profile/key** hoặc action instance riêng; không để hai người ghi đè một cài đặt toàn cục ngoài ý muốn.
- Nếu cấu hình action asset thay đổi giữa các bản phát hành, một số override lưu trước có thể không còn khớp; cần kiểm tra và có đường khôi phục mặc định.
- Nếu dùng `PlayerInput`, nó có thể sử dụng các bản sao riêng của action asset cho từng player. Cần Save/Load trên **đúng instance asset** được player đó sử dụng, không mặc định sửa một asset dùng chung sẽ cập nhật tất cả player.
- `PlayerPrefs` phù hợp với tùy chọn đơn giản nhưng không phải nơi lưu thông tin bí mật. Nếu cần cloud sync hoặc nhiều thiết bị, hãy thiết kế tầng lưu hồ sơ phù hợp.

## 13. Xử lý đa thiết bị, hotswap và nhiều người chơi

Một trò chơi chỉ có một người chơi có thể đọc chung các action đã bật từ Keyboard và Gamepad. Nhưng với hai người, phải xác định thiết bị nào thuộc về người nào.

### PlayerInput và PlayerInputManager

`PlayerInput` giúp liên kết action asset với một đối tượng player, quản lý action maps và những thiết bị/control schemes liên quan. `PlayerInputManager` hỗ trợ tình huống người chơi tham gia, rời và tạo player instance theo cấu hình multiplayer.

Ba điều quan trọng:

1. **Đừng dùng một biến static `MoveInput` cho mọi player.** Mỗi player cần dữ liệu input riêng.
2. **Đừng đọc một `InputActionReference` từ asset toàn cục rồi mặc định nó là action instance của player thứ hai.** Khi `PlayerInput` tạo/điều khiển action instance riêng, hãy sử dụng action tương ứng của `playerInput.actions` cho player đó.
3. **Phân biệt hotswap với multiplayer.** Một người chơi chuyển từ bàn phím sang gamepad là thay thiết bị điều khiển; hai gamepad điều khiển hai nhân vật cần pairing và vòng đời player riêng.

### Thiết bị không phải lúc nào cũng có giá trị giống nhau

- **Keyboard:** nhiều nút nhị phân; 2D Vector Composite có thể tạo hướng.
- **Gamepad:** cần analog có độ lệch nhỏ; cần dead zone và cân nhắc độ nhạy.
- **Mouse:** delta theo chuyển động, khác dữ liệu normalized stick.
- **Touch:** nhiều ngón tay, gesture hoặc on-screen controls; cần phân biệt tương tác gameplay với nút UI.

Unity hỗ trợ `OnScreenStick` và `OnScreenButton` trong Input System cho một số kiểu điều khiển cảm ứng. Chúng cần được kết nối với control path/action phù hợp và kiểm thử với UI thật; không nên coi một màn hình cảm ứng là một gamepad vật lý trong mọi trường hợp.

## 14. Input và vòng đời scene, prefab, MonoBehaviour

Input callbacks là một nguồn **sự kiện**, vì vậy phải quản lý quyền sở hữu tương tự event gameplay và các tài nguyên khác.

### OnEnable / OnDisable

Một quy tắc hữu ích:

~~~text
Awake:
  Cache reference, kiểm tra action map/action cần thiết

OnEnable:
  Đăng ký callback
  Enable action/map nếu component này thực sự là owner

Update/FixedUpdate:
  Đọc hoặc áp dụng input theo thiết kế

OnDisable:
  Hủy callback
  Disable action/map nếu đúng owner
  Reset trạng thái input đã cache nếu cần

OnDestroy:
  Dọn tài nguyên và đăng ký còn sót thuộc quyền sở hữu
~~~

Nếu dùng pooled player prefab, khi object được `SetActive(false)`, `OnDisable` thường hủy subscription; lúc lấy lại từ pool, cấu hình player, gán thiết bị/mục tiêu mới nếu cần, rồi bật object và đăng ký lại. Không để callbacks của lượt sử dụng cũ điều khiển player mới.

### Scene transition

Trong lúc chuyển scene, gameplay input có thể bị khóa để tránh người chơi nhấn Interact nhiều lần trong khi đối tượng đang unload. Một scene-transition coordinator nên quyết định khi nào tắt map gameplay và khi nào map của scene mới được bật.

Nếu input manager được giữ bằng `DontDestroyOnLoad`, nó **không được giữ tham chiếu trực tiếp đến Player/HUD/Camera đã bị hủy** rồi tiếp tục gọi callback. Input manager lâu dài nên cấp tín hiệu hoặc state cho consumer của scene mới; các consumer tự nối/hủy theo vòng đời của chúng.

### Input System update modes

Trong **Project Settings → Input System Package**, có cấu hình chế độ cập nhật input tùy phiên bản Unity, thường liên quan đến Dynamic Update, Fixed Update hoặc Manual Update. Việc chọn mode ảnh hưởng đến thời điểm xử lý sự kiện và đọc giá trị so với `Update` và `FixedUpdate`.

Với game dùng physics, không nên chuyển bừa toàn bộ Input System sang Fixed Update chỉ để “đồng bộ” rồi mặc định mọi nút nhấn đều được nhận đúng như ý. Hãy thử event ngắn, FPS thấp, frame dài và fixed timestep thay đổi. Nếu dùng manual update, hệ thống sở hữu vòng lặp phải gọi cập nhật Input System đúng lúc; không phải chế độ mặc định cho game thông thường.

## 15. Kiểm thử và xử lý sự cố

Input System có thể gặp lỗi dù mã motor đúng, bởi nguyên nhân nằm ở binding, action map, interaction hoặc UI module.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Bấm WASD nhưng Move luôn bằng 0 | Sai action map, binding composite hoặc map chưa Enable | Kiểm tra Inspector, tên map/action, log `ReadValue<Vector2>()` |
| Gamepad drift dù không chạm cần | Thiếu dead zone hoặc ngưỡng chưa phù hợp | Xem giá trị analog bằng Input Debugger và chỉnh processor |
| Nhấn Jump nhưng không kích hoạt | Action Type/interaction đặt sai, callback chỉ nghe `performed` | Log `started/performed/canceled` và thử cả nhấn/thả |
| Giữ nút lâu mới bắn dù muốn bắn ngay | Cấu hình `Hold` hoặc `Slow Tap` không phù hợp | Đổi interaction theo luật game |
| Event Interact chạy hai lần | Đăng ký callback trùng, xử lý cả UI và gameplay, hoặc hai hệ input | Kiểm tra `+=`/`-=`, Action Maps và quyền sở hữu |
| Pause nhưng Player vẫn di chuyển | Gameplay map vẫn enabled, chỉ đặt `timeScale=0` | Tắt map hoặc khóa motor theo trạng thái gameplay |
| UI không điều hướng bằng gamepad | `InputSystemUIInputModule` chưa nối đúng actions hoặc scheme | Kiểm tra EventSystem, Navigate/Submit/Cancel và device pairing |
| Đổi Jump khiến Move mất phím | Rebind sai binding index hoặc không xét composite part | Xem danh sách bindings, display string và group |
| Binding đổi xong bị mất khi mở lại game | Chưa lưu/khôi phục JSON overrides | Gọi Save/Load đúng thời điểm và trên đúng action asset |
| Một gamepad điều khiển cả hai nhân vật | Hai player dùng chung action hoặc thiết bị chưa được ghép riêng | Kiểm tra `PlayerInput`, scheme và user pairing |
| Player đổi scene nhưng callback gọi vào object đã destroy | Subscription của InputManager lâu dài chưa được dọn | Hủy callback trong OnDisable, scene-local binding |
| Một lần nhấn rất ngắn bị mất khi FPS thấp | Dùng polling không phù hợp với action type hoặc lịch update | Dùng callback, buffer và thử dưới tải CPU thực |
| Điều khiển chuột nhanh/chậm bất thường giữa máy | Trộn mouse delta với stick, áp processor/timeScale không thống nhất | Tách công thức xử lý và đo ở nhiều FPS/thiết bị |

### Quy trình kiểm thử có hệ thống

1. **Kiểm tra asset:** Action Map tồn tại, action có đúng type, binding path, composite part và interaction.
2. **Kiểm tra trạng thái:** map/action có enabled không? GameObject và component host có active không?
3. **Kiểm tra input thô:** dùng **Input Debugger** hoặc công cụ tương đương để xác nhận thiết bị và control đang phát giá trị.
4. **Kiểm tra action:** log `ReadValue<T>()` và các phase callbacks; phân biệt lỗi binding với lỗi gameplay.
5. **Kiểm tra luồng game:** pause, chuyển menu, bị hạ gục, respawn, reload scene và đổi scheme.
6. **Kiểm tra rebind:** gán phím mới, hủy bằng Escape, khôi phục mặc định, đóng/mở lại ứng dụng.
7. **Kiểm tra thiết bị đích:** chạy bản build trên máy/tay cầm hoặc điện thoại được hỗ trợ; Editor chưa đủ để xác nhận.

### Đo hiệu năng

Input System thông thường không phải nút thắt chính của game, nhưng vẫn có thể phát sinh chi phí nếu code:

- Tạo lại `InputAction` hoặc kích hoạt lại action map trong mỗi `Update`.
- Đăng ký thêm callback mỗi lần mở menu mà không hủy, dẫn đến xử lý lặp.
- Liên tục gọi `FindAction` hoặc tìm GameObject thay vì cache dependency khi khởi tạo.
- Phân tích JSON binding overrides quá thường xuyên thay vì khi người chơi thay đổi cài đặt.
- Làm công việc nặng trực tiếp trong callback input, ví dụ khởi tạo nhiều prefab hoặc tải nội dung đồng bộ.

Dùng Unity Profiler, Input Debugger và kiểm thử frame time trong tình huống thật. Nếu callback cần spawn hiệu ứng lớn, có thể đưa yêu cầu vào hệ gameplay/factory để xử lý theo vòng đời và ngân sách thời gian phù hợp.

## 16. Bài thực hành: điều khiển nhân vật và đổi phím

**Bối cảnh:** tạo một game Unity 2D với Player có `Rigidbody2D`, một vật phẩm có thể tương tác, một popup tạm dừng và trang Settings cho phép đổi phím Jump. Game cần hỗ trợ Keyboard và Gamepad.

### Dữ kiện và yêu cầu

- `Gameplay/Move` là `Value Vector2`; WASD qua 2D Vector composite, gamepad qua left stick.
- `Gameplay/Jump` là `Button`; mặc định Space và `buttonSouth`.
- `Gameplay/Interact` là `Button`; E và `buttonWest`.
- `Gameplay/Pause` là `Button`; Escape và gamepad Start.
- `UI` có các action điều hướng, Submit và Cancel phù hợp với `InputSystemUIInputModule`.
- Khi mở Pause Menu, Player **không được tiếp tục di chuyển** do điều hướng UI.
- Khi đổi binding của Jump trên Keyboard, binding của Gamepad **không bị thay**.
- Cấu hình rebind phải được khôi phục sau khi đóng/mở lại game.
- Không xử lý một lần Interact thành hai lần chỉ vì listener bị đăng ký lặp.

### Các bước triển khai

1. **Tạo Input Actions asset:** thiết lập `Gameplay` và `UI` theo bảng ở mục 3, thêm control schemes cho Keyboard&Mouse và Gamepad nếu dự án dùng `PlayerInput`.
2. **Thử Move:** gắn `PlayerActionMotor2D` ở mục 8 hoặc xây một motor phù hợp, cho Player di chuyển bằng WASD và left stick. Quan sát độ lớn vector khi đi chéo.
3. **Thử interaction:** tạo một action `Charge` kiểu Button với Hold trong 0,5 giây, dùng `HoldLogger` để ghi `started/performed/canceled` khi nhấn ngắn, giữ đủ và thả.
4. **Thử processor:** điều chỉnh Stick Deadzone trên gamepad; ghi lại giá trị `Move` khi không chạm cần và khi đẩy nhẹ.
5. **Thử Pause:** dùng `PlayerInput` và `InputContextSwitcher` hoặc một input coordinator duy nhất; bảo đảm map UI và InputSystemUIInputModule hoạt động mà gameplay không nhận Move.
6. **Thêm Settings:** tạo nút “Change Jump” gọi `JumpRebindMenu.BeginRebind()` khi Gameplay/Jump đã disabled. Chọn binding index đúng cho Keyboard; thông báo khi rebind xong.
7. **Lưu cài đặt:** dùng `BindingPreferences.Save` khi hoàn tất rebind; gọi `Load` trước khi gameplay bật map. Thoát và mở lại bản build để xác nhận override được giữ.
8. **Thử các tình huống lỗi:** bấm nhanh liên tục, bật/tắt Player, reload scene, dùng hai thiết bị, rút/kết nối lại gamepad, hủy rebind bằng Escape.
9. **Kiểm thử bản build:** thử trực tiếp trên thiết bị đích, theo dõi log, độ trễ điều khiển và FPS khi game đang tải hoặc spawn nhiều object.

### Bảng ghi nhận

| Phép thử | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- |
| Giữ W, D | Move ra hướng chéo; motor không đi nhanh bất thường | … |
| Đẩy nhẹ left stick | Deadzone xử lý nhiễu, chuyển động hợp lý | … |
| Nhấn Space | `Jump.performed` theo cấu hình Button/Press | … |
| Giữ Charge đủ 0,5 giây | `Hold.performed` sau thời gian yêu cầu | … |
| Nhấn Charge rất ngắn | Không kích hoạt kết quả Hold | … |
| Bấm E | Một yêu cầu Interact, không nhân đôi callback | … |
| Mở Pause Menu | Move không điều khiển Player, UI vẫn điều hướng | … |
| Đổi Jump Keyboard | Binding mới hoạt động, gamepad vẫn dùng buttonSouth | … |
| Hủy rebind | Binding cũ được giữ; operation dọn sạch | … |
| Đóng/mở game | Binding override khôi phục từ cấu hình đã lưu | … |
| Đổi thiết bị | Game nhận đúng control theo scheme đang dùng | … |
| Chạy trên thiết bị đích | Input và UI hoạt động đúng như thiết kế | … |

### Tự đối chiếu

Một bài làm đạt yêu cầu khi các script gameplay **không cần kiểm tra từng phím vật lý**, việc điều khiển vẫn đúng trên Keyboard và Gamepad, pha action phù hợp với interaction, giá trị analog được xử lý rõ ràng, và vòng đời action map/callback không tạo lỗi khi mở menu hay đổi scene. Cấu hình phím của người chơi phải được lưu/khôi phục có chủ đích, không sửa nhầm binding của thiết bị khác.

## 17. Câu hỏi ôn tập

1. Một action `Jump` có hai binding Keyboard và Gamepad. Ưu điểm của cấu trúc đó so với hai script `GetKeyDown` riêng là gì?
2. Composite `2D Vector` cần những part nào để biến WASD thành `Vector2`? Vì sao chuyển động chéo có thể cần normalize?
3. `Value`, `Button` và `Pass Through` khác nhau thế nào? Vì sao không nên dùng `performed` của mọi action với cùng một giả định?
4. Khi đặt `Hold(duration=0.5)` lên Jump, `performed` còn có nghĩa là “vừa bấm xuống” không?
5. Interaction và Processor khác nhau thế nào? Một Stick Deadzone giải quyết vấn đề gì?
6. Tại sao nên đọc hướng di chuyển trong Update rồi áp dụng chuyển động vật lý trong FixedUpdate, đồng thời buffer các sự kiện nút nhấn?
7. Ai nên sở hữu `Enable/Disable` của action maps nếu đã sử dụng `PlayerInput`? Điều gì có thể xảy ra khi hai script cùng quản lý một map?
8. Khi mở Pause Menu và đặt `Time.timeScale = 0`, game có tự dừng mọi action Gameplay không?
9. Rebind part Up của WASD composite có giống rebind composite root không? Vì sao binding index quan trọng?
10. Binding override được tạo lúc chạy có tự lưu vào asset không? Cần làm gì để giữ cấu hình khi người chơi mở lại game?
11. Khi hai người chơi sử dụng hai gamepad, tại sao không nên cho cả hai cùng đọc một action instance toàn cục?
12. Nếu input callback còn đăng ký sau khi scene bị unload, lỗi nào có thể xuất hiện và cần dọn ở callback vòng đời nào?

**Nguyên tắc ghi nhớ:** Hãy định nghĩa **ý định điều khiển** qua InputAction, dùng binding để ánh xạ thiết bị, interaction để quyết định điều kiện kích hoạt, processor để chuẩn hóa tín hiệu, rồi để logic game quyết định hành vi. Quản lý người sở hữu Action Map và vòng đời callback tường minh; kiểm thử các tình huống thiết bị, menu, rebinding và bản build thực tế trước khi phát hành.
