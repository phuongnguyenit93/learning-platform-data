# Thiết kế action map theo gameplay, menu và chế độ tương tác

Trong một trò chơi Unity, cùng một nút vật lý có thể có ý nghĩa khác nhau: phím **Space** giúp nhân vật nhảy khi đang chơi, xác nhận một lựa chọn khi ở menu và chuyển câu thoại khi nói chuyện với NPC. Nếu mọi script đọc phím trực tiếp mà không biết **ngữ cảnh**, người chơi có thể vừa chọn nút “Tiếp tục” vừa làm nhân vật nhảy, vừa đóng hội thoại vừa kích hoạt đòn tấn công, hoặc điều khiển nhân vật trong khi menu tạm dừng đang mở.

**Unity Input System** cho phép mô tả ý định của người chơi bằng **Input Action** và nhóm các action thành **Action Map**. Bài này hướng dẫn thiết kế map theo **gameplay**, **menu/UI** và **chế độ tương tác**; nối hành vi với bàn phím, chuột, gamepad và cảm ứng; chuyển map đúng vòng đời `MonoBehaviour`; xử lý UI focus, nhiều thiết bị, lỗi cấu hình và kiểm thử trên thiết bị đích.

Phạm vi bài học là hệ thống **Input System package** hiện đại, không phải chỉ các lệnh `Input.GetKey` của Legacy Input Manager. Tên menu, API và cách đặt action có thể khác một phần giữa các phiên bản Unity/Input System; phải kiểm tra package được cài trong dự án, cấu hình `Active Input Handling` và build thực tế.

## 1. Từ nút vật lý đến ý định gameplay

Trước khi thiết kế action map, phân biệt bốn khái niệm:

- **Device/control:** bàn phím `<Keyboard>/space`, nút gamepad `<Gamepad>/buttonSouth`, chuột `<Mouse>/leftButton` hoặc vị trí `<Pointer>/position`.
- **Binding:** quy tắc nối một control hoặc tổ hợp control tới action, có thể kèm processor hoặc interaction.
- **Input Action:** ý định trừu tượng như `Move`, `Jump`, `Submit`, `Interact`, `NextLine`; cùng action có thể có nhiều binding.
- **Action Map:** một nhóm action được bật/tắt theo **ngữ cảnh sử dụng**, ví dụ `Gameplay`, `UI` và `Dialogue`.

Ví dụ:

```text
Keyboard/WASD ───────────┐
Keyboard/Arrow keys ─────┤
Gamepad/Left Stick ──────┼──► Gameplay/Move [Vector2]
                         │
Keyboard/Space ──────────┼──► Gameplay/Jump [Button]
Gamepad/Button South ────┘

Keyboard/Enter ──────────┐
Gamepad/Button South ────┼──► UI/Submit [Button]
                         │
Keyboard/Space ──────────┼──► Dialogue/NextLine [Button]
Gamepad/Button South ────┘
```

Điều quan trọng là **`Jump` không đồng nghĩa `Space`**. `Jump` là hành động mà game hiểu, còn `Space` chỉ là một trong các cách người chơi kích hoạt nó. Khi chuyển từ `Gameplay` sang `UI`, ta thay **ngữ cảnh action** chứ không cần sửa tất cả script kiểm tra phím.

### 1.1. Vì sao không đọc GetKey ở khắp nơi?

Mẫu code phụ thuộc thiết bị và ngữ cảnh:

```csharp
// Ví dụ Legacy Input, không phải cách thiết kế theo Input System package.
if (Input.GetKeyDown(KeyCode.Space))
{
    Jump();
}
```

Nếu thêm điều khiển gamepad, nút UI, remapping và hội thoại, bạn phải cập nhật nhiều nơi. Còn khi dùng action:

```csharp
// Cú pháp khái niệm với Input System package.
if (jumpAction.WasPressedThisFrame())
{
    Jump();
}
```

`jumpAction` do hệ thống Input Action cung cấp; nó có thể được bind với Space, nút tay cầm hoặc nút cảm ứng. Tuy nhiên, **action phải được enable** và nơi đọc phải có quyền sở hữu rõ. Tách ý định khỏi thiết bị giúp lập trình UI và gameplay linh hoạt, nhưng action map vẫn cần thiết kế tốt để tránh nhiều hành vi được kích hoạt bởi cùng một thao tác vật lý.

## 2. Chọn ranh giới Action Map theo ngữ cảnh

Không có quy định rằng mỗi scene phải có một action map. Một scene có thể mở gameplay, menu pause và hội thoại liên tiếp; ngược lại cùng map `Gameplay` có thể dùng cho nhiều scene. **Map biểu diễn một chế độ đầu vào**, không phải tên file scene hoặc prefab.

### 2.1. Thiết kế nền tảng với ba map

| Map | Mục đích | Ví dụ action | Khi thường bật |
| --- | --- | --- | --- |
| `Gameplay` | Điều khiển nhân vật và hành vi trong game | `Move`, `Look`, `Jump`, `Attack`, `Interact`, `Pause` | Người chơi được phép điều khiển |
| `UI` | Điều hướng menu, pause, inventory, settings | `Navigate`, `Submit`, `Cancel`, `Point`, `Click`, `ScrollWheel` | Menu đang chiếm focus, hoặc các action UI con cần hoạt động |
| `Dialogue` | Tương tác hội thoại/NPC có cấu trúc riêng | `NextLine`, `Choose`, `Back`, `Skip` | Đang hội thoại và đã khóa thao tác chiến đấu |

Đây là **điểm bắt đầu**, không phải cấu trúc bắt buộc. Một game nhập vai có thể thêm `Inspect` để xoay/zoom hiện vật, `BuildMode` để đặt công trình hoặc `Vehicle` để lái xe. Một game rất nhỏ có thể chỉ cần `Gameplay` và `UI`.

Nên tạo map riêng khi đồng thời có những điều kiện:

1. **Ý nghĩa của cùng control thay đổi mạnh** theo chế độ.
2. Một nhóm hành động cần được **enable/disable như một khối**.
3. Có chủ sở hữu rõ và điều kiện vào/thoát chế độ dễ kiểm chứng.
4. Cách xử lý input trong chế độ mới khác đáng kể (ví dụ không cho Move/Attack khi xem hội thoại).

Không nên tạo hàng trăm action map theo từng NPC, từng prefab hoặc mỗi nút UI riêng lẻ. Khi đó cấu hình khó bảo trì, tăng rủi ro map hoạt động chồng chéo và làm phức tạp remapping.

### 2.2. Chế độ tương tác là “context”, không nhất thiết một scene riêng

Giả sử người chơi tiếp cận NPC:

```text
Gameplay (Move / Attack / Interact)
      │
      └─ nhấn Interact khi trong phạm vi NPC
                 ↓
Dialogue (NextLine / Choose / Back)
      │
      └─ kết thúc hoặc nhấn Back
                 ↓
Gameplay (khôi phục Move / Attack / Interact)
```

Khi vào `Dialogue`, game có thể dừng di chuyển và tấn công, chuyển camera, bật bảng hội thoại, đồng thời giữ một số input đặc biệt (ví dụ đóng ứng dụng hoặc accessibility) **nếu thiết kế có xử lý riêng**.

Một chế độ tương tác khác như `Inspect` có thể giữ `Look` nhưng không cho `Attack`. Như vậy việc **bật toàn bộ map Gameplay hoặc tắt hoàn toàn Gameplay** không phải lúc nào cũng đủ; có thể cần map riêng, action dùng chung có chủ đích hoặc một policy điều khiển rõ.

### 2.3. Map được bật không có nghĩa hành vi luôn được phép

Có ba lớp quyết định:

- **Input layer:** control vật lý nào được bind, action map nào đang được enable.
- **Context policy:** người chơi đang ở Gameplay, Menu, Dialogue hay Inspect; action này có được xử lý trong ngữ cảnh hiện tại?
- **Gameplay rules:** dù `Jump` được nhận, nhân vật có đang chạm đất, bị choáng hoặc bị khóa điều khiển hay không?

Ví dụ `Jump` nên có thể nhận tín hiệu từ người chơi, nhưng `CharacterMotor` quyết định có nhảy được không. Đừng dùng action map làm cơ chế duy nhất để kiểm tra cooldown, lượng mana hay trạng thái nhân vật.

## 3. Thiết kế action, kiểu dữ liệu và binding

### 3.1. Bộ action Gameplay đề xuất

| Action | Action type | Expected control type | Binding ví dụ | Nơi dùng |
| --- | --- | --- | --- | --- |
| `Move` | Value | Vector2 | WASD/arrow qua 2D Vector composite, gamepad left stick | Bộ điều khiển di chuyển |
| `Look` | Value hoặc Pass Through theo thiết kế | Vector2 | Mouse delta, gamepad right stick | Camera/crosshair |
| `Jump` | Button | Button | Space, gamepad buttonSouth | Gửi yêu cầu nhảy |
| `Attack` | Button | Button | Mouse left, gamepad right trigger | Chiến đấu |
| `Interact` | Button | Button | E, gamepad buttonWest | Mở tương tác gần nhân vật |
| `Pause` | Button | Button | Escape, gamepad start | Vào menu pause |

**Chọn `Value` cho `Move`** vì game cần đọc vector thay đổi theo thời gian. Với action `Button`, code có thể lắng nghe `performed` hoặc dùng `WasPressedThisFrame()` tùy logic. `Pass Through` hữu ích khi muốn nhận từng thay đổi của nhiều nguồn input mà không dùng cùng cơ chế chọn control như một action Value; không nên chọn nó một cách máy móc cho mọi hành động.

Đối với `Move` từ bàn phím, cấu hình **2D Vector composite** gồm `Up=W`, `Down=S`, `Left=A`, `Right=D` (có thể thêm arrow key). Gamepad left stick thường cho vector liên tục. Dùng processor deadzone phù hợp để tránh trôi analog; không tự giả định mọi stick đều trả đúng `Vector2.zero` lúc thả.

### 3.2. Bộ action UI đề xuất

| Action | Kiểu | Binding gợi ý | Đặc điểm |
| --- | --- | --- | --- |
| `Navigate` | Value / Vector2 | Arrow keys, WASD hoặc D-pad/left stick | Di chuyển chọn lựa giữa các control UI |
| `Submit` | Button | Enter, Space, gamepad buttonSouth | Xác nhận nút đang chọn |
| `Cancel` | Button | Escape, gamepad buttonEast | Đóng menu/quay lại |
| `Point` | Pass Through / Vector2 | `<Pointer>/position` | Con trỏ của chuột/touch hay thiết bị pointer tương thích |
| `Click` | Pass Through / Button | `<Pointer>/press` | Nhấn UI bằng pointer |
| `ScrollWheel` | Pass Through / Vector2 | `<Mouse>/scroll` | Cuộn danh sách |

Đây là tên action thường dùng với **`InputSystemUIInputModule`** của UI Toolkit/uGUI tùy mô hình UI, nhưng phải **gán đúng các Input Action Reference trong module**, không chỉ trùng tên. Các trường như `Point`, `Left Click`, `Move`/`Navigate`, `Submit` và `Cancel` phải nối theo giao diện inspector thực tế của Input System package.

Một game chỉ dùng gamepad có thể không cần `Point` hoạt động trong một số menu; game hỗ trợ chuột/cảm ứng phải xem xét pointer/press, multi-touch và focus. Nếu UI do package dựng với asset DefaultInputActions, kiểm tra map/action tương ứng trước khi đổi tên.

### 3.3. Bộ action Dialogue và Inspect

**Dialogue:**

- `NextLine`: Button – Enter, Space hoặc gamepad buttonSouth.
- `Choose`: Button – Submit sau khi người chơi đã điều hướng lựa chọn.
- `Back`: Button – Escape hoặc gamepad buttonEast.
- `Skip`: Button có interaction Hold phù hợp nếu muốn giữ nút để bỏ qua nhiều câu thoại.

**Inspect:**

- `Rotate`: Vector2 – mouse delta khi kéo, gamepad right stick.
- `Zoom`: Axis/Vector2 theo cách xử lý – scroll wheel, gamepad trigger.
- `Confirm`/`Back`: Button – chọn hoặc rời chế độ inspect.

Một map `Dialogue` chỉ có `NextLine` là hợp lý cho hội thoại tuyến tính; nếu có danh sách lựa chọn dạng nút UI, việc **giữ `UI.Navigate`/`UI.Submit` hoạt động cùng map Dialogue** có thể tốt hơn tạo lại toàn bộ navigation. Tuy nhiên, phải tránh để một lần Submit đồng thời kích hoạt cả “chọn đáp án” và “đi tới câu tiếp theo”. Xác định rõ **ai sở hữu focus và action nào được quyền xử lý** khi có nhiều map active.

### 3.4. Interactions và processors không phải Action Map

- **Processor** biến đổi giá trị trước khi game đọc: deadzone của stick, invert hướng, scale nhạy camera.
- **Interaction** mô tả hành vi kích hoạt theo thời gian/kiểu nhấn: Press, Hold, Tap, SlowTap, MultiTap theo tính năng package.
- **Binding groups/control schemes** nối một hoặc nhiều binding với nhóm thiết bị như Keyboard&Mouse, Gamepad.

Ví dụ cùng `Attack` có thể có Tap để đánh nhẹ, Hold để tích lực, nhưng khi cấu hình nhiều interaction trên một action cần kiểm tra thứ tự/phase và cách callback thật hoạt động; không suy từ một cú nhấn rằng `performed` luôn chỉ xuất hiện đúng một lần trong mọi kiểu action.

## 4. Chuẩn bị Input System trong Unity Editor

Quy trình thực hành chung:

1. Trong **Window → Package Manager**, xác nhận package **Input System** được cài và tương thích với phiên bản Unity đang dùng.
2. Trong **Project Settings → Player → Active Input Handling** (đường dẫn UI có thể thay đổi theo phiên bản), chọn **Input System Package** hoặc **Both** nếu dự án đang phải chuyển đổi từ legacy; Editor có thể yêu cầu khởi động lại để áp dụng.
3. Tạo asset **Input Actions** (ví dụ `GameControls.inputactions`) trong Project, mở Input Actions Editor.
4. Thêm các map `Gameplay`, `UI`, `Dialogue`; tạo action với đúng **Action Type**, **Control Type** và binding.
5. Tạo **Control Schemes** như `KeyboardMouse`, `Gamepad`, có thể `Touch` nếu sản phẩm hỗ trợ. Gán binding groups hợp lý; kiểm tra tên device/path trong picker.
6. Thêm `PlayerInput` vào GameObject người chơi, gán asset `GameControls`, đặt **Default Action Map = Gameplay** và chọn cơ chế notification phù hợp.
7. Nếu dùng **uGUI**, tạo `EventSystem` cùng **InputSystemUIInputModule**, gán action UI đúng, tránh để một input được xử lý hai lần do có thêm legacy `StandaloneInputModule`.
8. Bố trí Canvas/menu/dialogue và script điều phối chuyển mode, kiểm tra chọn focus bằng bàn phím/gamepad lẫn chuột.
9. Dùng **Input Debugger** và Console để xem thiết bị nhận được, binding hoạt động và action được trigger.
10. Tạo Development Build trên thiết bị đích và thử phím/gamepad/touch thực tế; không chỉ dựa vào Play Mode của Editor.

**Lưu ý khi dùng Both:** bật cả Input Manager cũ và Input System mới không có nghĩa Unity tự loại bỏ logic xử lý trùng. Nếu một script vẫn đọc `Input.GetKeyDown(KeyCode.Space)` trong khi script khác nhận `Gameplay/Jump`, cùng một lần nhấn có thể bị xử lý hai lần. Cần có kế hoạch chuyển đổi và phân định quyền sở hữu.

### 4.1. Tạo Action Map trong editor theo một thứ tự dễ kiểm tra

Trong `GameControls.inputactions`:

```text
GameControls
├── Gameplay
│   ├── Move         (Value / Vector2)
│   ├── Look         (Value / Vector2)
│   ├── Jump         (Button)
│   ├── Attack       (Button)
│   ├── Interact     (Button)
│   └── Pause        (Button)
├── UI
│   ├── Navigate     (Value / Vector2)
│   ├── Submit       (Button)
│   ├── Cancel       (Button)
│   ├── Point        (Pass Through / Vector2)
│   ├── Click        (Pass Through / Button)
│   └── ScrollWheel  (Pass Through / Vector2)
└── Dialogue
    ├── NextLine     (Button)
    └── Back         (Button)
```

Ví dụ hoạt động của `GameControls` có thể dùng **keyboard/mouse** và **gamepad**; tên action viết trong file C# phải khớp hoàn toàn với tên trong asset. Các action `UI` có thể được module UI của Input System kích hoạt theo quy tắc riêng; khi dùng `PlayerInput`, cần hiểu rằng **`PlayerInput.SwitchCurrentActionMap` chỉ điều phối map hiện hành của PlayerInput**, không nhất thiết tự tắt mọi bản sao hoặc action map mà module UI khác bật độc lập.

### 4.2. Chọn một nơi sở hữu input runtime

Có ba cách thường gặp:

| Cách | Phù hợp khi | Quy tắc cần giữ |
| --- | --- | --- |
| `PlayerInput` | Nhân vật, control schemes, ghép thiết bị, local multiplayer | Lấy action từ `playerInput.actions`; chuyển map qua PlayerInput đang sở hữu |
| C# class được **Generate C# Class** từ Input Actions | Muốn API strongly typed mà không dùng PlayerInput | Tạo một instance controls theo vòng đời và `Enable`/`Disable` rõ ràng |
| `InputActionReference`/asset trực tiếp | Một hệ thống đơn giản hoặc tool đặc biệt | Ai enable/disable action? Có nhiều instance PlayerInput không? |

**Không trộn các mô hình mà không có chủ sở hữu.** Ví dụ: `PlayerInput` đang dùng bản sao runtime của action asset, nhưng một script khác `GameControls new()` rồi tự enable và xử lý cùng nút, có thể khiến hai luồng input chạy song song hoặc UI dùng nhầm instance.

## 5. Vòng đời InputAction và callback

Một `InputAction` chỉ xử lý input theo thiết kế khi đang được enable. Các thao tác thường dùng:

```csharp
action.Enable();      // Cho action lắng nghe input.
action.Disable();     // Ngừng action.
map.Enable();         // Bật các action của map.
map.Disable();        // Tắt map.
```

Trong mô hình không dùng `PlayerInput`, code chủ sở hữu phải bật/tắt map. Trong mô hình có `PlayerInput`, ưu tiên cho `PlayerInput` quản lý map đang active qua `SwitchCurrentActionMap` thay vì cùng lúc tự gọi `Enable`/`Disable` trên nhiều bản action trùng nhau.

### 5.1. performed, started, canceled và polling

```csharp
jumpAction.performed += OnJump;
jumpAction.canceled += OnJumpReleased;

// Khi không còn cần nghe:
jumpAction.performed -= OnJump;
jumpAction.canceled -= OnJumpReleased;
```

Callback nhận `InputAction.CallbackContext`, có thể đọc giá trị phù hợp như `context.ReadValue<Vector2>()` với Move. `started`, `performed`, `canceled` phụ thuộc **action type và interaction**. Với `Button`, `performed` thường biểu diễn việc nhấn đạt điều kiện interaction; với `Value`, có thể nhận callback nhiều lần trong quá trình giá trị thay đổi. **Không mặc định `performed` luôn chỉ xảy ra một lần cho một lần giữ mọi loại input.**

Nếu cần kiểm tra trạng thái liên tục cho di chuyển:

```csharp
Vector2 movement = moveAction.ReadValue<Vector2>();
```

Nếu cần sự kiện một lần theo frame có thể dùng API như `WasPressedThisFrame()`, nhưng phải đọc đúng thời điểm cập nhật của Input System và quan tâm tới action được enable. Đối với xử lý vật lý, nhiều dự án **đọc input trong Update/callback rồi chuyển ý định cho FixedUpdate**, thay vì giả định một button down được nhận đúng trong mọi fixed step.

### 5.2. Đăng ký và hủy đăng ký phải đối xứng

Các lỗi dễ xảy ra:

- `OnEnable` đăng ký thêm callback nhưng `OnDisable` không hủy: mỗi lần bật component có thể tạo handler trùng.
- `OnDestroy` không cleanup: đối tượng scene cũ vẫn có thể được delegate giữ tham chiếu.
- Code dùng lambda trực tiếp khi đăng ký rồi tạo lambda **mới** để hủy; hai delegate khác nhau nên không unsubscribe đúng.
- Đăng ký callback vào **asset gốc** nhưng map được bật là **bản sao private** do `PlayerInput` tạo; callback tưởng như không chạy.
- Module UI enable một số action độc lập; tắt một map từ PlayerInput nhưng UI vẫn phản hồi và gây ra double input.

Nên cache đúng tham chiếu `InputAction` khi khởi tạo, dùng phương thức handler có tên và unsubscribe khỏi **chính action đã subscribe**. Khi đổi scene hoặc người chơi, đừng giữ cached action của một `PlayerInput` cũ đã bị hủy.

## 6. Ví dụ hoàn chỉnh: Gameplay, UI và Dialogue với PlayerInput

Ví dụ này làm việc với asset `GameControls.inputactions` đúng cấu trúc mục 4.1. Gắn script `PlayerInputModeController` vào GameObject có `PlayerInput` đã cấu hình **Default Action Map = Gameplay**. Tạo hai panel `pausePanel` và `dialoguePanel` trong Canvas của scene, gán qua Inspector.

Để minh họa việc nhận input, script dịch chuyển GameObject chủ sở hữu theo mặt phẳng XZ bằng `Transform.Translate`. Trong dự án có `Rigidbody`/CharacterController, hãy **thay phần dịch chuyển demo bằng motor/vật lý phù hợp**; không dịch chuyển Transform trực tiếp để thay thế logic vật lý phức tạp.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
public sealed class PlayerInputModeController : MonoBehaviour
{
    private enum InputMode
    {
        Gameplay,
        Menu,
        Dialogue
    }

    [Header("UI")]
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject dialoguePanel;

    [Header("Demo movement")]
    [SerializeField, Min(0f)] private float moveSpeed = 3f;

    private PlayerInput player;
    private InputActionMap gameplayMap;
    private InputActionMap uiMap;
    private InputActionMap dialogueMap;

    private InputAction move;
    private InputAction pause;
    private InputAction interact;
    private InputAction uiCancel;
    private InputAction dialogueBack;
    private InputAction nextLine;

    private InputMode mode = InputMode.Gameplay;
    private int lastModeChangeFrame = -1;
    private bool initialized;

    private void Awake()
    {
        player = GetComponent<PlayerInput>();
    }

    private void Start()
    {
        // PlayerInput phải được enable trước khi lấy actions;
        // lúc đó nó đã thiết lập instance dùng cho player này.
        if (!player.isActiveAndEnabled)
        {
            Debug.LogError("PlayerInput chưa được kích hoạt.", this);
            enabled = false;
            return;
        }

        // Dùng actions do PlayerInput sở hữu, quan trọng với
        // local multiplayer vì mỗi PlayerInput có thể có bản sao.
        InputActionAsset asset = player.actions;

        if (asset == null)
        {
            Debug.LogError("PlayerInput chưa được gán Actions.", this);
            enabled = false;
            return;
        }

        gameplayMap = asset.FindActionMap("Gameplay", false);
        uiMap = asset.FindActionMap("UI", false);
        dialogueMap = asset.FindActionMap("Dialogue", false);

        if (gameplayMap == null ||
            uiMap == null ||
            dialogueMap == null)
        {
            Debug.LogError("Thiếu action map trong GameControls.", this);
            enabled = false;
            return;
        }

        move = gameplayMap.FindAction("Move", false);
        pause = gameplayMap.FindAction("Pause", false);
        interact = gameplayMap.FindAction("Interact", false);
        uiCancel = uiMap.FindAction("Cancel", false);
        dialogueBack = dialogueMap.FindAction("Back", false);
        nextLine = dialogueMap.FindAction("NextLine", false);

        if (move == null || pause == null || interact == null ||
            uiCancel == null || dialogueBack == null ||
            nextLine == null)
        {
            Debug.LogError("Thiếu action bắt buộc trong GameControls.", this);
            enabled = false;
            return;
        }

        initialized = true;
        SubscribeCallbacks();
        ChangeMode(InputMode.Gameplay);
    }

    private void OnEnable()
    {
        if (!initialized) return;
        SubscribeCallbacks();
    }

    private void SubscribeCallbacks()
    {
        pause.performed += OnPause;
        interact.performed += OnInteract;
        uiCancel.performed += OnBack;
        dialogueBack.performed += OnBack;
        nextLine.performed += OnNextLine;
    }

    private void Update()
    {
        if (!initialized || mode != InputMode.Gameplay)
            return;

        // Demo đơn giản: thay bằng motor/physics cho gameplay thật.
        Vector2 axis = move.ReadValue<Vector2>();
        Vector3 direction = new Vector3(axis.x, 0f, axis.y);

        transform.Translate(
            direction * (moveSpeed * Time.deltaTime),
            Space.World);
    }

    private void OnPause(InputAction.CallbackContext context)
    {
        if (mode == InputMode.Gameplay)
            ChangeMode(InputMode.Menu);
    }

    private void OnInteract(InputAction.CallbackContext context)
    {
        if (mode == InputMode.Gameplay)
            ChangeMode(InputMode.Dialogue);
    }

    private void OnBack(InputAction.CallbackContext context)
    {
        // Một key có thể gắn trên nhiều map được bật cùng frame.
        // Không cho đóng ngay trong frame vừa mở.
        if (Time.frameCount == lastModeChangeFrame)
            return;

        if (mode == InputMode.Menu || mode == InputMode.Dialogue)
            ChangeMode(InputMode.Gameplay);
    }

    private void OnNextLine(InputAction.CallbackContext context)
    {
        if (mode != InputMode.Dialogue)
            return;

        Debug.Log("Tiến tới câu thoại tiếp theo.", this);
        // Thay bằng DialogueController.NextLine() trong game thật.
    }

    // Có thể gọi từ Button.onClick của menu/panel.
    public void ResumeGame()
    {
        if (mode == InputMode.Menu)
            ChangeMode(InputMode.Gameplay);
    }

    public void CloseDialogue()
    {
        if (mode == InputMode.Dialogue)
            ChangeMode(InputMode.Gameplay);
    }

    private void ChangeMode(InputMode next)
    {
        if (!initialized || !player.isActiveAndEnabled)
            return;

        InputActionMap target = gameplayMap;

        if (next == InputMode.Menu)
            target = uiMap;
        else if (next == InputMode.Dialogue)
            target = dialogueMap;

        player.SwitchCurrentActionMap(target.name);

        mode = next;
        lastModeChangeFrame = Time.frameCount;

        if (pausePanel != null)
            pausePanel.SetActive(mode == InputMode.Menu);

        if (dialoguePanel != null)
            dialoguePanel.SetActive(mode == InputMode.Dialogue);
    }

    private void OnDisable()
    {
        if (!initialized) return;

        pause.performed -= OnPause;
        interact.performed -= OnInteract;
        uiCancel.performed -= OnBack;
        dialogueBack.performed -= OnBack;
        nextLine.performed -= OnNextLine;
    }
}
```

### 6.1. Đọc đúng trách nhiệm của script

- `PlayerInput` sở hữu input action asset trong phiên chạy; `player.actions` là tập action được component sử dụng. Điều này quan trọng khi nhiều người chơi được ghép với các thiết bị khác nhau.
- `FindActionMap(..., false)` và `FindAction(..., false)` trả về `null` khi không có tên cần tìm; ví dụ kiểm tra lỗi thay vì tiếp tục truy cập.
- `Start` lấy `player.actions` **sau khi `PlayerInput` được enable**, giúp nhận đúng instance runtime rồi đăng ký callback lần đầu. `Awake` chỉ lấy tham chiếu component. Nếu dự án khởi tạo muộn hoặc disable/enable `PlayerInput` bằng code, cần điều phối việc lấy lại actions và mode tại điểm **player thực sự ready**.
- `SubscribeCallbacks` được gọi ở lần khởi tạo đầu trong `Start` và khi component được bật lại trong `OnEnable`; `OnDisable` unsubscribe để tránh listener lặp.
- `ChangeMode` dùng `SwitchCurrentActionMap` thay vì tự enable nhiều map trên cùng instance. Mọi callback còn có **mode guard**, đề phòng action UI được bật độc lập ở nơi khác.
- `lastModeChangeFrame` giảm tình huống cùng một phím `Escape` vừa mở menu vừa kích hoạt `Cancel` trong cùng frame khi UI module đang lắng nghe. Đây là **guard minh họa**; một thiết kế có input buffering, rebinding hoặc nhiều phase cần kiểm tra thêm theo frame/input update.
- Chuyển sang `UI` không tự đặt `Time.timeScale = 0`. Việc pause mô phỏng là **trách nhiệm của game state/pause service**, độc lập với action map đang active.
- Code ví dụ chuyển từ `Gameplay` tới `Dialogue` khi nhận `Interact` mà không kiểm tra NPC; gameplay thật cần **kiểm tra đối tượng đang tương tác**, khoảng cách, điều kiện mở hội thoại và đối tượng nhận event.

**Giới hạn của ví dụ:** với một loading scene hoặc UI nằm trong scene khác, script này không tự chuyển tham chiếu panel sang scene mới. Nếu `PlayerInput` tồn tại qua scene còn panel bị hủy, phải rebind panel/UI theo vòng đời scene. Ngoài ra, nếu `PlayerInput` bị disable rồi được enable lại, dự án cần thiết lập lại mode/map hiện hành ở điểm khởi tạo phù hợp; đừng mặc định mọi thay đổi lifecycle đều đi qua `Start` lần nữa.

### 6.2. Thiết lập UI Input Module để ví dụ hoạt động

Đối với **uGUI**, `InputSystemUIInputModule` trên `EventSystem` nhận các action UI cho Navigate, Submit, Cancel, Point, Click và Scroll. `PlayerInput` có thể có trường **UI Input Module** để liên kết module UI với thiết bị của player; cách dùng cụ thể phụ thuộc cấu trúc UI và package.

Cần thực hiện:

1. Chỉ có hệ thống điều hướng UI thích hợp đang sở hữu sự kiện; tránh đặt thêm module legacy lắng nghe cùng input.
2. Gán các UI Input Action Reference trong `InputSystemUIInputModule` đúng action từ asset, không dựa hoàn toàn vào tên map.
3. Với gamepad/keyboard, chọn một UI control hợp lệ trên `EventSystem` khi panel hiện ra (ví dụ nút `Resume`) qua `EventSystem.current.SetSelectedGameObject(...)` **sau khi panel active**, nếu cấu trúc chỉ có một EventSystem.
4. Khi đóng menu, cân nhắc xóa/chuyển focus và khôi phục trạng thái con trỏ hoặc input gameplay; không để UI giữ nút đã bị vô hiệu hóa làm selection.
5. Kiểm tra thực tế liệu `InputSystemUIInputModule` **có tự bật map UI** ngay cả khi `PlayerInput.currentActionMap` đã chuyển sang Gameplay hay không. Nếu có, dùng mode guard hoặc tổ chức quyền enable của module và các action cho phù hợp.

Nếu UI cần chuột để bấm HUD **ngay trong gameplay**, có thể chủ động giữ map UI/pointer đang hoạt động song song với Gameplay; khi ấy quy tắc focus và event gating phải rõ. **Không cố định “mỗi thời điểm luôn chỉ một map enabled”** nếu thiết kế thực sự cần input pointer của HUD hoặc overlay; ngược lại, cũng không giữ mọi map active mặc định vì rất dễ nhân đôi hành động.

### 6.3. Kết hợp UI button và action callback không gọi hai lần

Một nút `Resume` của uGUI có thể nhận `Submit` từ gamepad do UI module xử lý, rồi `Button.onClick` gọi `ResumeGame()`. Không cần thêm một callback `UI/Submit.performed` trong script điều phối để gọi lại `ResumeGame`, vì có thể **vừa Button.onClick vừa action callback xử lý một lần Submit**.

Quy tắc dễ áp dụng:

- **Điều hướng/Submit/Click UI**: ưu tiên để UI module và component `Button`, `Toggle`, `Slider` sở hữu.
- **Pause/Back/Interact ở cấp game**: script điều phối sở hữu action tương ứng, có policy tránh xử lý trùng với UI Cancel.
- **Gameplay actions**: gửi vào motor, combat controller hoặc interaction system; không đặt logic game trong `Button.onClick` của HUD nếu không có nhu cầu.

## 7. Thiết kế chuyển mode như một state machine

Một map không tự biết khi nào nó nên bật; cần bộ điều phối trạng thái. Bảng chuyển trạng thái gợi ý:

| Trạng thái hiện tại | Tín hiệu | Điều kiện | Trạng thái mới | Tác động |
| --- | --- | --- | --- | --- |
| Gameplay | Pause | Game chưa ở cutscene bắt buộc | Menu | Chặn movement/attack, mở pause UI |
| Gameplay | Interact | Có NPC tương tác hợp lệ | Dialogue | Chặn combat, mở UI và lấy context NPC |
| Menu | Cancel hoặc Resume | Không có modal xác nhận chưa xử lý | Gameplay | Đóng menu, trả focus cho gameplay |
| Dialogue | Back hoặc kết thúc thoại | Dialogue cho phép đóng | Gameplay | Đóng panel, dọn dialogue target |
| Dialogue | NextLine | Còn câu thoại | Dialogue | Tiến câu thoại, không đổi map |
| Menu | Mở Settings | Settings là panel con | UI/Menu | Giữ map UI, đổi focus và stack panel |
| Gameplay | Vào Inspect | Có vật thể inspect | Inspect | Vô hiệu tấn công, bật rotate/zoom |
| Inspect | Back | Không đang lưu thay đổi | Gameplay | Trả camera, bật lại điều khiển |

**Một modal con như Settings không cần action map riêng nếu chỉ sử dụng lại Navigate/Submit/Cancel.** Dùng navigation stack để `Cancel` từ Settings quay về Pause trước, không luôn nhảy thẳng vào Gameplay.

### 7.1. Mode stack cho UI lồng nhau

Ví dụ người chơi đang ở:

```text
Gameplay
   ↓ Pause
Pause Menu
   ↓ Settings
Settings
   ↓ Cancel
Pause Menu
   ↓ Cancel
Gameplay
```

Nếu code chỉ viết `Cancel → Gameplay`, nó sẽ đóng cả menu cha khi người chơi muốn quay một cấp. Có thể giữ stack của các panel/ngữ cảnh ở UI coordinator rồi quyết định **trạng thái điều khiển** hiện tại. Map `UI` không cần đổi khi đi từ Pause Menu tới Settings.

Khi cùng một nút vật lý dùng cho `Gameplay/Pause` và `UI/Cancel`, tránh bật hai action mang tác dụng đối nghịch ở đúng cùng một thời điểm mà không có guard. Nếu cần có action `Pause` toàn cục trong mọi mode, hãy định nghĩa cụ thể mode nào được phép xử lý và việc bấm có được đóng menu không.

### 7.2. Pause game không đồng nghĩa disable UI

`Time.timeScale = 0` làm ảnh hưởng scaled time của gameplay nhưng **không phải lệnh tắt Input System**. Khi pause:

- `Gameplay/Move`, `Gameplay/Attack` nên bị disable hoặc bị policy từ chối.
- UI navigation, click, submit/cancel vẫn cần hoạt động.
- Animation UI cần dùng thời gian không bị scale nếu muốn tiếp tục chạy; `Time.unscaledDeltaTime` và cấu hình Animator/coroutine phù hợp.
- Nếu có `FixedUpdate`/physics, state pause cần thống nhất với cách game dừng vật lý. Không lấy `timeScale = 0` làm lý do duy nhất để không bảo vệ gameplay callback.

Nếu gameplay sử dụng bản đồ `UI` để chọn inventory trong overlay mà thế giới vẫn chạy, đây là **chế độ hỗn hợp có chủ đích**. Hãy viết test cho việc một phím vừa thao tác inventory vừa tấn công, và kiểm soát hành động nào được nhận khi focus đang ở UI.

## 8. Thiết bị, Control Schemes, remapping và local multiplayer

### 8.1. Một action, nhiều cách kích hoạt

Ví dụ `Gameplay/Interact` có:

```text
<Keyboard>/e
<Gamepad>/buttonWest
<Touchscreen>/...   (qua nút UI/on-screen control phù hợp)
```

Không cần viết riêng `InteractKeyboard()`, `InteractGamepad()` và `InteractTouch()` nếu tất cả cùng thực hiện một **ý định**. Khi kết nối controller, `PlayerInput` có thể chuyển control scheme theo cách bạn cấu hình, song cần kiểm thử thiết bị và binding thực tế.

Đừng giả định `buttonSouth` luôn có nhãn chữ A hoặc X: layout vật lý của gamepad khác nhau. Giao diện hiển thị hướng dẫn nút nên dựa vào binding/control scheme hiện tại hoặc hệ thống glyph tương ứng với thiết bị.

### 8.2. Rebinding

Remapping là việc cho người chơi đổi binding, ví dụ từ `Interact = E` sang `Interact = F`. Khi thiết kế, cần:

1. Lưu **binding override** ở cấu trúc phù hợp, không sửa trực tiếp asset gốc đã phát hành.
2. Có **chế độ rebinding** chặn gameplay action gây tác dụng ngoài ý muốn trong lúc đang chờ người chơi nhấn phím mới.
3. Kiểm tra xung đột nếu `Interact` và `Reload` có cùng phím trong map Gameplay, hoặc `Submit` và `Cancel` trùng nhau trong map UI.
4. Cho người chơi **khôi phục mặc định**, và có đường thoát ngay cả khi cấu hình Cancel bị hỏng.
5. Lưu override bền vững khi cần, ví dụ dùng các API lưu/khôi phục override dưới dạng JSON do **Input System package và phiên bản hiện tại cung cấp**. Không nhầm JSON của binding override với toàn bộ save game.
6. Kiểm tra trên keyboard layout, gamepad và thiết bị đích; không chỉ test một bàn phím máy phát triển.

Với `PlayerInput` có nhiều người chơi, remapping có thể thuộc **profile người chơi** hoặc từng device, không nên thay asset gốc toàn cục khiến các player bị ảnh hưởng không mong muốn.

### 8.3. Local multiplayer cần phân biệt action asset và instance

Khi dùng nhiều `PlayerInput`, Unity có thể dùng **bản sao riêng của InputActionAsset** cho từng player để ghép thiết bị. Vì vậy trong component của player hãy truy cập `playerInput.actions`, thay vì một tham chiếu tới asset trong project mà không biết instance nào đang active.

Các điều kiện phải xác định:

- Mỗi gamepad thuộc player nào; khi rút controller game có hiện thông báo và tìm device mới không?
- Một bàn phím có được chia cho hai player không? Nếu có, cần cấu hình binding/control schemes riêng.
- UI là **menu chung** do một người điều khiển hay **UI riêng cho mỗi player**? Với nhiều menu độc lập, có thể cần `MultiplayerEventSystem` và UI input module riêng theo player.
- `UI/Cancel` từ player A có được đóng dialog của player B không? Phải có chính sách phân quyền.
- Khi một player bị hủy/unpair, listener, action map, device reference và UI scope phải được cleanup.

**Một map `Gameplay` chung về thiết kế** không có nghĩa tất cả player dùng cùng một **instance state input**. Điều này đặc biệt quan trọng khi xử lý callback và local multiplayer.

### 8.4. Mobile: cảm ứng là một kiểu tương tác cần thiết kế

Trên mobile, người chơi có thể dùng virtual joystick, nút `Jump`/Attack trên HUD hoặc thao tác chạm trực tiếp lên UI. Có thể dùng **On-Screen Controls** hoặc adapter UI để phát action, nhưng phải thiết kế:

- Khu vực cảm ứng và safe area rõ ràng, không chồng nút quan trọng.
- Khi hiện Dialogue/Menu, có khóa virtual joystick và nút Attack không?
- `<Pointer>/press` có bị diễn giải đồng thời là `Gameplay/Attack` khi người chơi chạm một nút UI không?
- Multi-touch có cho phép giữ di chuyển và nhấn Jump cùng lúc không?
- Khi rời scene, những on-screen controls có được disable/unpair đúng không?

Việc cùng dùng một map action trên PC và mobile giúp tái sử dụng gameplay logic, nhưng **không thay thế thiết kế UI cảm ứng và kiểm thử trên thiết bị thật**.

## 9. Hiệu năng và những lỗi hay gặp

### 9.1. Đừng biến action callback thành nơi làm mọi việc

Một callback `Move.performed` có thể được gọi nhiều lần khi vector thay đổi. Không nên dùng callback để:

- Mỗi lần lại gọi `FindObjectOfType`/truy vấn cả scene.
- `Instantiate` hàng trăm prefab khi stick đang giữ.
- Tạo string log mỗi input update trong bản build phát hành.
- Gọi hệ thống lưu file hoặc tải scene từ mọi lần thay đổi input.
- Thực hiện xử lý vật lý phụ thuộc frame ở không đúng bước cập nhật.

Nên tách thành **input intent → gameplay controller/model → hành động trong frame hoặc physics step phù hợp**. Một nút `Attack` được phát một lần qua interaction phù hợp; một vector Move được đọc/lưu rồi bộ điều khiển di chuyển sử dụng theo thời gian.

### 9.2. Bảng lỗi và hướng xử lý

| Hiện tượng | Nguyên nhân có thể có | Cách kiểm tra/sửa |
| --- | --- | --- |
| Bấm Space nhưng không nhảy | Sai binding, map Gameplay đang disable, action chưa enable | Input Debugger, kiểm tra currentActionMap và binding |
| Bấm Escape mở menu rồi menu đóng ngay | `Pause` và `Cancel` cùng nhận input khi map/UI module overlap | State guard, tránh xử lý hai mode trong cùng frame, kiểm tra UI module |
| Dùng gamepad không chọn được nút | `Navigate`/`Submit` chưa gán cho UI module, chưa có selected object | Kiểm tra `InputSystemUIInputModule`, EventSystem, initial focus |
| Click UI đồng thời gây Attack | Gameplay/Attack và UI/Click cùng nhận pointer press | Chuyển mode, gating theo focus hoặc phân quyền con trỏ |
| Chuyển scene, callback chạy nhiều lần | Đăng ký action `performed` nhiều lần không unsubscribe | Kiểm tra OnEnable/OnDisable, owner và instance action |
| Code subscribe nhưng không nhận callback | Subscribe asset gốc, PlayerInput dùng bản sao; hoặc map chưa bật | Lấy action từ `playerInput.actions`, kiểm tra map active |
| Đóng menu nhưng không di chuyển được | Chưa switch lại Gameplay hoặc còn khóa input gameplay | Kiểm tra mode, focus, pause state và map |
| UI có con trỏ nhưng phím Enter không hoạt động | UI module chưa gán Submit hoặc EventSystem không có item được chọn | Gán action Submit và SetSelectedGameObject hợp lý |
| Gamepad analog tự di chuyển nhẹ | Deadzone không phù hợp, thiết bị bị drift | Cấu hình processor deadzone, kiểm tra Input Debugger |
| Chạm trên mobile có lúc không phản hồi | On-screen control, touch pairing hoặc UI blocking sai | Kiểm tra thiết bị thật, safe area và multi-touch |
| Máy A hoạt động, máy B không | Control scheme/device path hoặc phiên bản package khác | Kiểm tra scheme, binding group, build và Input System version |
| Nhấn phím một lần gây hai hành động | Legacy input và Input System cùng được gọi; hai callback owner | Chỉ định rõ đường input chính và gỡ xử lý trùng |

### 9.3. Profiler và mức phản hồi

Input System thường không phải điểm nghẽn lớn nhất của một game, nhưng callback xử lý có thể tạo CPU spike, GC allocation hoặc tăng chi phí UI. Dùng **Unity Profiler** và Input Debugger để phân biệt:

- Chi phí input processing và event dispatch.
- Thời gian code gameplay/UI tiêu thụ sau khi nhận callback.
- GC Alloc do lambda/closure, string, log hoặc tạo collection trong callback.
- Tần suất action Value thay đổi theo chuột/stick, và số listener active.
- Tác động của `Update` vs `FixedUpdate` tới độ trễ điều khiển và physics.

Đo trong **Development Build trên thiết bị đích** khi đánh giá frame time, input latency và cảm ứng. Đừng tối ưu bằng cách thay Input System bằng `GetKey` chỉ vì thấy callback có overhead mà chưa đo phần xử lý thực sự.

## 10. Quy trình kiểm thử cho Gameplay, Menu và Dialogue

Một bộ test có thể lặp lại:

1. **Keyboard:** WASD di chuyển, Space nhảy, E tương tác, Escape mở menu; khi menu mở, không có Move/Attack trong gameplay.
2. **Gamepad:** left stick di chuyển, buttonSouth thực hiện Jump hoặc Submit đúng mode; buttonEast quay lại menu/hội thoại đúng cấp.
3. **Điều hướng UI:** khi bật pause panel, đã có nút được chọn; D-pad/arrow, Submit và Cancel hoạt động cả khi `Time.timeScale = 0`.
4. **Xung đột cùng frame:** nhấn Escape chuyển Gameplay → UI không lập tức quay lại Gameplay; Submit khi chọn button không gọi hành động hai lần.
5. **Dialogue:** nhấn Interact khi có NPC hợp lệ, Move/Attack không tác động; NextLine tiến đúng một câu; Back khôi phục điều khiển.
6. **Modal lồng nhau:** Pause → Settings → Cancel trở lại Pause → Cancel về Gameplay, không đóng tất cả khi chỉ muốn quay một cấp.
7. **Scene lifecycle:** tải lại level, hủy player hoặc panel khi action active; không có callback trùng hoặc `MissingReferenceException`.
8. **Remapping:** đổi Jump/Interact, phát hiện trùng action, lưu và khôi phục binding override qua lần mở ứng dụng.
9. **Rút/cắm gamepad:** player được thông báo và ghép device hợp lệ; UI không bị kẹt ở thiết bị mất kết nối.
10. **Local multiplayer:** mỗi PlayerInput chỉ tác động tới player tương ứng; menu chung và menu riêng tuân thủ quyền sở hữu.
11. **Mobile:** virtual joystick, nút HUD, thao tác chạm menu, đa điểm chạm và safe area hoạt động trên thiết bị đích.
12. **Build/platform:** so sánh Editor và Player thực tế; kiểm tra Input System package/Active Input Handling/Control Schemes đúng cấu hình phát hành.

Khi test một lỗi khó tái hiện, ghi lại **mode hiện tại, currentActionMap, action name, thiết bị/control scheme và frame/time xảy ra event**. Không cần bật log chi tiết mỗi input trong build release; chỉ bật theo điều kiện debug để tránh tăng chi phí và log tràn.

## 11. Bài thực hành: dựng luồng input có ba chế độ

### 11.1. Tình huống

Giả sử bạn đang phát triển game hành động 3D Unity hỗ trợ **bàn phím/chuột** và **gamepad**. Trong scene `Forest` có player, một NPC, một menu pause và một UI thoại. Game có các yêu cầu:

- Khi chơi: WASD/left stick di chuyển, Space/gamepad buttonSouth nhảy, E/gamepad buttonWest nói chuyện, Escape/gamepad start mở menu pause.
- Trong pause menu: điều hướng bằng arrow keys/D-pad, Enter/gamepad buttonSouth xác nhận, Escape/gamepad buttonEast quay lại; **nhân vật không được di chuyển hay tấn công**.
- Trong hội thoại: Enter hoặc gamepad buttonSouth tiến câu thoại; Escape/gamepad buttonEast đóng thoại; **phím Submit không được vô tình làm nhân vật nhảy**.
- Khi vào pause menu, game đặt `Time.timeScale = 0`; UI vẫn phải hoạt động.
- Một menu Settings là màn con của pause menu: nhấn Cancel trong Settings phải về Pause trước, không thoát thẳng vào Gameplay.
- Ở bản mở rộng tương lai, game có thể thêm tay cầm thứ hai và local multiplayer.

**Câu hỏi:**

1. Đề xuất ít nhất ba action map và liệt kê action quan trọng của từng map; chỉ ra action nào dùng `Value/Vector2`, action nào dùng `Button`.
2. Nêu một binding bàn phím và một binding gamepad cho `Gameplay/Move`, `Gameplay/Jump`, `UI/Submit`, `Dialogue/NextLine`.
3. Vẽ hoặc mô tả luồng chuyển trạng thái khi: Gameplay → Pause → Settings → Pause → Gameplay và Gameplay → Dialogue → Gameplay.
4. Giải thích hai cách ngăn lỗi “bấm Escape mở pause rồi đóng pause trong cùng frame”. Vì sao chỉ bật UI map chưa chắc đủ nếu `InputSystemUIInputModule` tự enable action UI?
5. Chỉ ra cách nối `PlayerInput` với `InputSystemUIInputModule` để dùng gamepad điều hướng UI và cách đặt focus ban đầu.
6. Nếu GameObject có `PlayerInputModeController` bị disable rồi enable ba lần, cần xử lý callback `performed` thế nào để không lặp?
7. Khi hỗ trợ hai player, vì sao không nên subscribe vào action của asset gốc trong Project thay vì `playerInput.actions`?
8. Nêu ít nhất bốn test trên thiết bị đích, bao gồm trường hợp pause bằng `Time.timeScale = 0`.

### 11.2. Tự đối chiếu

**Câu 1.** `Gameplay` gồm `Move` (Value/Vector2), `Jump`, `Attack`, `Interact`, `Pause` (Button). `UI` gồm `Navigate` (Value/Vector2), `Submit`, `Cancel` (Button), có thể thêm `Point` (Pass Through/Vector2), `Click` (Pass Through/Button) nếu dùng pointer. `Dialogue` gồm `NextLine`, `Back` (Button). Khi hội thoại có menu lựa chọn, quyết định rõ hệ thống xử lý UI Navigate/Submit cùng map Dialogue hoặc bật map UI với policy phù hợp.

**Câu 2.** Move: WASD 2D Vector composite và gamepad left stick. Jump: Space và buttonSouth. UI Submit: Enter và buttonSouth. Dialogue NextLine: Enter (hoặc Space nếu tránh xung đột theo mode) và buttonSouth. Tên physical button là **control path**, action vẫn giữ tên logic.

**Câu 3.** Pause/Settings có thể dùng cùng map UI, UI coordinator giữ **stack panel** để Cancel quay từng cấp. Gameplay → Dialogue bật Dialogue, chặn movement/attack, rồi khôi phục Gameplay khi đóng thoại. Mỗi chuyển trạng thái thay đổi đúng panel, focus và input mode; không mặc định map gắn chặt với scene.

**Câu 4.** Một cách là đảm bảo chỉ một trong hai action `Pause`/`Cancel` có quyền xử lý theo state, kể cả khi UI module giữ một map active. Cách khác là dùng guard theo `Time.frameCount`/request-transition hoặc chính sách consume/debounce input để không đảo mode ngay trong cùng frame. Cần test trên keyboard và gamepad vì UI module có thể enable action độc lập với PlayerInput.

**Câu 5.** Trên EventSystem thêm `InputSystemUIInputModule`, gán đúng các action UI và control references, liên kết `PlayerInput` với UI input module theo Inspector của phiên bản đang dùng khi cần player-specific UI. Khi panel mở, chọn một control đầu tiên hợp lệ bằng `EventSystem.current.SetSelectedGameObject(...)` hoặc cơ chế focus tương ứng. Không để StandaloneInputModule/logic Submit khác xử lý trùng input.

**Câu 6.** Subscribe `performed += Handler` trong `OnEnable` và unsubscribe đúng `performed -= Handler` trong `OnDisable` trên cùng action instance. Không đăng ký lặp ở cả Awake và OnEnable, không dùng lambda khác để unsubscribe. Nếu PlayerInput bị thay thế, phải cập nhật tham chiếu và listener theo owner mới.

**Câu 7.** Nhiều PlayerInput có thể dùng những **instance action khác nhau** để gán đúng thiết bị. Đăng ký vào asset gốc dễ khiến callback không nhận event từ player tương ứng hoặc nhận nhầm input/ghép thiết bị; `playerInput.actions` là tập action mà PlayerInput hiện tại quản lý.

**Câu 8.** Ví dụ: (a) gamepad D-pad/Submit/Cancel với focus trong pause menu; (b) Escape mở menu không đóng ngay; (c) timeScale bằng 0, UI vẫn điều hướng và đóng menu được; (d) vào Dialogue, Space/buttonSouth không gây Jump; (e) rút controller rồi cắm lại; (f) scene reload ba lần không nhân đôi callback; (g) remap binding và khôi phục sau restart; (h) với mobile, test touch/multi-touch và safe area.

### 11.3. Tiêu chí hoàn thành

- Có thể giải thích sự khác biệt giữa **Input Action, Action Map, Binding, Control Scheme** và trạng thái gameplay.
- Tự thiết kế và cấu hình được các map **Gameplay, UI, Dialogue** cho keyboard/mouse và gamepad.
- Dùng đúng `PlayerInput`, `InputSystemUIInputModule`, action callback và `SwitchCurrentActionMap` mà không tạo input xử lý trùng ngoài ý muốn.
- Quản lý được vòng đời callback, focus, modal UI, pause, scene load/unload và điều kiện tương tác.
- Có hướng mở rộng cho rebinding, mobile/on-screen controls và local multiplayer.
- Kiểm thử được xung đột mode/action, tình huống mất thiết bị và độ phản hồi input trên thiết bị đích.

**Kết quả cần đạt:** người học tổ chức được hệ thống input theo **ý định và ngữ cảnh** thay vì phụ thuộc trực tiếp vào phím, xây dựng các Action Map cho gameplay/menu/hội thoại, thiết lập điều phối mode phù hợp với scene và `MonoBehaviour`, kết nối UI và thiết bị điều khiển, xử lý callback đúng vòng đời, đồng thời tránh các lỗi input trùng, kẹt focus, mất thiết bị và thao tác gameplay ngoài ý muốn trong trò chơi Unity.
