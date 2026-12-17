# Tránh xung đột giữa nhập liệu gameplay với giao diện

## 1. Vì sao một thao tác lại kích hoạt cả game lẫn UI?

Trong một trò chơi Unity, cùng một phím, nút tay cầm hoặc cú chạm có thể mang nhiều ý nghĩa. Nhấn chuột trái trên màn hình gameplay có thể là **bắn**, nhưng nhấn chuột trái lên nút **Tiếp tục** phải là thao tác với UI. Khi người chơi mở cửa sổ tạm dừng, các phím di chuyển không nên tiếp tục điều khiển nhân vật; khi đang nhập tên trong ô văn bản, phím cách không nên làm nhân vật nhảy.

Lỗi thường thấy là **hai nơi cùng lắng nghe một input**:

- Người chơi nhấn nút đóng bản đồ trong Canvas, đồng thời nhân vật bắn một viên đạn.
- Dùng tay cầm để điều hướng menu, nhân vật phía sau vẫn di chuyển.
- Nhấn Escape đóng hộp thoại nhưng cũng mở/đóng menu Pause một lần nữa.
- Sau khi trở lại gameplay, nhân vật cứ chạy vì mã vẫn giữ giá trị di chuyển được đọc trước khi mở UI.
- Một lần nhấn nút sinh hai phản ứng vì callback được đăng ký trùng hoặc có hai hệ thống UI cùng xử lý.

Trong module phát triển game bằng Unity, vấn đề này liên quan trực tiếp đến **Input System, MonoBehaviour, Scene, GameObject, Prefab, UI và vòng đời đăng ký sự kiện**. Giải pháp không chỉ là “kiểm tra con trỏ có ở trên UI không”, mà là xác định **ai sở hữu input, ngữ cảnh nào được phép nhận, và khi chuyển ngữ cảnh thì trạng thái gì cần xóa hoặc khôi phục**.

Sau bài học, bạn có thể:

1. Phân biệt Action, Action Map, Input System UI Input Module và EventSystem.
2. Thiết kế chính sách nhận input cho gameplay, HUD, Pause, inventory và ô nhập văn bản.
3. Dùng Action Map để khóa gameplay khi UI modal đang mở nhưng vẫn giữ điều hướng UI hoạt động.
4. Chặn tương tác thế giới bằng chuột khi người chơi nhấn lên HUD, không nhầm với chặn toàn bộ input.
5. Phân công một chủ sở hữu cho lệnh Pause/Cancel, xử lý chuyển focus, thiết bị và vòng đời.
6. Kiểm thử lỗi xung đột bằng bàn phím, chuột, gamepad và các tình huống chuyển Scene.

## 2. Đường đi của sự kiện nhập liệu trong Input System

Với **Input System package** mới của Unity, một sự kiện từ thiết bị không nhất thiết chỉ được một script xử lý. Nhiều `InputAction` có binding trùng nhau vẫn có thể nhận cùng tín hiệu khi chúng đang bật. Action Map nhóm các action để quản lý theo ngữ cảnh, nhưng **không phải cơ chế tự động “tiêu thụ” input cho toàn game**.

```mermaid
flowchart TD
    D[Thiết bị: chuột / bàn phím / tay cầm / chạm] --> A[Input System]
    A --> G[Gameplay Action Map]
    A --> S[System Action Map]
    A --> U[UI Action Map]
    G --> P[Điều khiển nhân vật, bắn, tương tác]
    S --> C[Bộ điều phối Pause / ngữ cảnh]
    U --> M[InputSystemUIInputModule]
    M --> E[EventSystem + GraphicRaycaster]
    E --> W[Button, TMP_InputField, menu]
```

| Thành phần | Chức năng | Điều không nên nhầm |
| --- | --- | --- |
| **Input Action** | Định nghĩa hành động như `Move`, `Fire`, `Pause` hoặc `Submit` cùng các binding | Một action không tự biết nó có nên chạy khi người chơi đang mở UI. |
| **Action Map** | Nhóm action như `Gameplay`, `UI`, `System` để bật/tắt theo ngữ cảnh | Hai map cùng enabled vẫn có thể phản hồi cùng nút. |
| **InputActionAsset** | Asset chứa các Action Map và binding; được tham chiếu trong Inspector | Không phải một lớp quản lý chuyển trạng thái gameplay/UI hoàn chỉnh. |
| **InputSystemUIInputModule** | Chuyển các action UI thành sự kiện con trỏ, điều hướng, Submit, Cancel cho EventSystem | Không tự chặn mọi callback gameplay viết riêng. |
| **EventSystem** | Chuyển sự kiện đến UI đang được chọn/được trỏ tới | Không phải nơi tự vô hiệu hóa các script di chuyển hoặc bắn. |
| **GraphicRaycaster** | Xác định đồ họa UI nhận raycast từ con trỏ | UI bị ẩn về mặt hình ảnh vẫn có thể chặn raycast nếu cấu hình sai. |
| **Bộ điều phối ngữ cảnh input** | Quyết định map nào hoạt động, ai nhận Pause/Cancel, khi nào UI có focus | Đây là logic gameplay của dự án, không tự sinh ra chỉ bằng cách tạo action asset. |

**Phân biệt phiên bản hệ thống:** Unity có Input Manager cũ và Input System mới. Bài này minh họa **Input System package** với `UnityEngine.InputSystem` và `InputSystemUIInputModule`. Nếu dự án dùng Input Manager cũ (`Input.GetKeyDown`, `Input.GetAxis`), việc tắt Action Map **không** ngăn những lời gọi API cũ; phải thống nhất cơ chế nhập liệu hoặc chủ động kiểm soát các mã cũ.

## 3. Xây chính sách ngữ cảnh trước khi viết code

Không có quy tắc rằng UI luôn phải tắt gameplay. Một HUD nhỏ có nút kỹ năng có thể luôn hiển thị trong lúc Player di chuyển. Ngược lại, menu Pause hay màn hình đặt tên thường cần chặn gameplay hoàn toàn.

| Ngữ cảnh | Gameplay map | UI map | System/Pause | Quy tắc hành vi |
| --- | --- | --- | --- | --- |
| **Đang chơi, không mở cửa sổ** | Bật | Bật nếu có HUD tương tác | Bật | Di chuyển/bắn bình thường, nhưng click lên HUD không được bắn vào thế giới. |
| **Pause modal** | **Tắt** | **Bật** | Bật nếu là lệnh điều phối | Điều hướng nút, không di chuyển/bắn; Pause hoặc nút Resume đưa về gameplay. |
| **Inventory modal** | Thường tắt | Bật | Bật theo chính sách | Item có thể chọn/kéo thả, không kích hoạt phím nóng gameplay ngoài ý muốn. |
| **Hội thoại/cutscene** | Tắt hoặc chỉ giữ vài action được phép | Bật nếu có lựa chọn | Theo chính sách | Input dùng cho lựa chọn/tiếp tục, không bắn hoặc nhảy. |
| **Ô nhập chat/tên** | Tắt các action dùng phím chữ, Space/Enter; hoặc khóa toàn gameplay | Bật | Chặn hotkey trùng nếu cần | Phím được ưu tiên cho nhập văn bản. |
| **Trở lại gameplay** | Bật trở lại có kiểm soát | Bật hoặc thu hẹp theo HUD | Bật | Khôi phục focus, bỏ trạng thái di chuyển/click cũ. |

Với dự án lớn, có thể có nhiều lớp trạng thái: Pause, Popup xác nhận, màn hình cài đặt. Khi đó chỉ một cờ `isPaused` không đủ mô tả mọi tình huống; dùng **stack hoặc state machine của input context** để biết lớp giao diện nào đang có quyền ưu tiên. Không bật lại gameplay chỉ vì *một* popup đóng nếu vẫn còn popup khác phía trên.

### Quy tắc “một ý định, một chủ sở hữu”

Giả sử Escape dùng để tạm dừng và nút B trên tay cầm dùng để hủy hộp thoại. Hãy chỉ định rõ:

- `System/Pause` do **InputModeCoordinator** xử lý.
- `UI/Cancel` do **hộp thoại đang được chọn** hoặc một bộ điều phối UI xử lý.
- Nếu cả hai cùng binding Escape, phải chọn một nơi quyết định kết quả, tránh một lần nhấn vừa đóng dialog vừa đổi Pause.
- `UI/Submit` không tự có nghĩa “bắn”: nó dành cho đối tượng UI đang focus. Khi modal mở, Action Map gameplay phải tắt hoặc có gate tương đương.

Đây là chính sách điều hướng, không chỉ là vấn đề cấu hình Inspector.

## 4. Thiết lập Input System và các Action Map

### 4.1. Chuẩn bị project

1. Kiểm tra package **Input System** đã được cài trong Package Manager.
2. Trong **Project Settings > Player > Active Input Handling** (vị trí menu có thể khác theo phiên bản Unity), chọn **Input System Package (New)** hoặc cấu hình tương thích của dự án. Nếu chọn **Both**, rà soát script nào còn đọc input cũ để tránh hai đường xử lý song song.
3. Tạo asset `GameControls.inputactions` trong Project bằng lệnh tạo **Input Actions**.
4. Mở Input Actions Editor và tạo các map theo bảng bên dưới. **Tên map/action phải khớp chính xác** nếu dùng code của phần thực hành.
5. Trong Scene có Canvas tương tác, bảo đảm có **EventSystem** với **InputSystemUIInputModule** và một **GraphicRaycaster** trên Canvas phù hợp. Không giữ đồng thời `StandaloneInputModule` và `InputSystemUIInputModule` hoạt động trên cùng EventSystem.

### 4.2. Một bộ action mẫu

| Action Map | Action (loại) | Binding ví dụ | Ai sử dụng |
| --- | --- | --- | --- |
| `Gameplay` | `Move` (Value / Vector2) | 2D Vector composite WASD, `<Gamepad>/leftStick` | Component điều khiển Player. |
| `Gameplay` | `Fire` (Button) | `<Mouse>/leftButton` | Script bắn/click vào thế giới. |
| `Gameplay` | `Jump` (Button) | `<Keyboard>/space` | Script điều khiển hành vi, nếu game có nhảy. |
| `System` | `Pause` (Button) | `<Keyboard>/escape`, `<Gamepad>/start` | Bộ điều phối ngữ cảnh. |
| `UI` | `Point`, `LeftClick` | Vị trí chuột/touch và nút tương tác con trỏ theo preset UI | InputSystemUIInputModule. |
| `UI` | `Navigate`, `Submit`, `Cancel` | Phím điều hướng, gamepad D-pad, Enter/A, Escape/B theo chính sách | EventSystem và những phần tử UI đang focus. |

Ưu tiên bắt đầu từ **preset Default Input Actions** của `InputSystemUIInputModule` nếu phiên bản Unity cung cấp, rồi điều chỉnh binding UI đúng nhu cầu. Các action UI cần đúng kiểu dữ liệu và được gán vào **các ô Point, Left Click, Move/Navigate, Submit, Cancel** của module. Không chỉ tạo tên `UI` mà quên nối action vào Input Module.

Trong ví dụ thực hành, map `UI` do **InputSystemUIInputModule quản lý việc nhận input**; một script khác sẽ bật/tắt riêng `Gameplay` và `System`. Tránh để nhiều Component đồng thời sở hữu việc `Enable`/`Disable` cùng một map, vì chúng có thể tắt action mà nơi khác còn cần.

## 5. Ví dụ chính: quản lý Pause mà UI vẫn điều khiển được

Ta dựng Scene thử gồm:

- GameObject `InputCoordinator` chứa script quản lý ngữ cảnh.
- Player với các action `Gameplay`.
- Canvas có panel `PausePanel` (mặc định ẩn) và nút `ResumeButton`.
- Một EventSystem được cấu hình Input System UI Input Module với action của map `UI`.

**Đây là mô hình quản lý map trực tiếp bằng `InputActionAsset`, không dùng `PlayerInput` trong cùng bản demo.** Nếu project đã có `PlayerInput`, đọc phần 9 trước khi kết hợp để tránh hai đối tượng cùng quản lý action.

### 5.1. Bộ điều phối `InputModeCoordinator.cs`

```csharp
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;

public sealed class InputModeCoordinator : MonoBehaviour
{
    [SerializeField] private InputActionAsset actions;
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject firstPauseButton;

    private InputActionMap gameplayMap;
    private InputActionMap systemMap;
    private InputAction pauseAction;
    private bool ready;

    public bool IsPauseOpen { get; private set; }

    private void Awake()
    {
        if (actions == null)
        {
            Debug.LogError("Chưa gán GameControls.inputactions.", this);
            enabled = false;
            return;
        }

        gameplayMap = actions.FindActionMap("Gameplay", false);
        systemMap = actions.FindActionMap("System", false);
        pauseAction = systemMap?.FindAction("Pause", false);

        if (gameplayMap == null || pauseAction == null)
        {
            Debug.LogError(
                "Thiếu Gameplay hoặc System/Pause trong Input Actions.", this);
            enabled = false;
            return;
        }

        ready = true;
        if (pausePanel != null) pausePanel.SetActive(false);
    }

    private void OnEnable()
    {
        if (!ready) return;

        pauseAction.performed += OnPausePerformed;
        systemMap.Enable();
        gameplayMap.Enable();
    }

    private void OnDisable()
    {
        if (!ready) return;

        pauseAction.performed -= OnPausePerformed;
        gameplayMap.Disable();
        systemMap.Disable();

        IsPauseOpen = false;
        if (pausePanel != null) pausePanel.SetActive(false);
    }

    private void OnPausePerformed(InputAction.CallbackContext context)
    {
        if (IsPauseOpen) ResumeGame();
        else OpenPause();
    }

    public void OpenPause()
    {
        if (!ready || IsPauseOpen) return;

        IsPauseOpen = true;
        gameplayMap.Disable(); // Dừng Move, Fire, Jump.

        if (pausePanel != null) pausePanel.SetActive(true);

        // Chọn nút đầu để gamepad/bàn phím điều hướng ngay.
        if (EventSystem.current != null && firstPauseButton != null)
        {
            EventSystem.current.SetSelectedGameObject(firstPauseButton);
        }
    }

    public void ResumeGame()
    {
        if (!ready || !IsPauseOpen) return;

        if (EventSystem.current != null)
            EventSystem.current.SetSelectedGameObject(null);

        if (pausePanel != null) pausePanel.SetActive(false);

        IsPauseOpen = false;
        gameplayMap.Enable();
    }
}
```

**Ý nghĩa của các dòng quan trọng:**

1. `FindActionMap("Gameplay")` và `FindActionMap("System")` tìm đúng hai map trong asset đã khai báo.
2. `System/Pause` **vẫn bật** khi Pause mở, nên có thể dùng phím Pause để trở lại gameplay. Nếu dùng `Gameplay/Pause` rồi tắt toàn Gameplay, phím đó sẽ mất tác dụng khi đang Pause.
3. `gameplayMap.Disable()` ngăn `Move`, `Fire`, `Jump` trong map đó tiếp tục nhận input; nó không chặn EventSystem vì UI dùng map riêng.
4. `firstPauseButton` giúp người dùng tay cầm/bàn phím có đối tượng được chọn. Khi đóng Pause, ta bỏ selection để các phím điều hướng UI không vô tình tác động vào một nút còn giữ focus.
5. `OnDisable` gỡ callback của bộ điều phối và tắt các map **mà bộ điều phối này sở hữu**. Không thực hiện vậy nếu các map đó được một bộ điều phối khác chia sẻ quyền sở hữu.

### 5.2. Cấu hình Inspector và UI

1. Gắn `InputModeCoordinator` vào một GameObject **không nằm bên trong PausePanel** (nếu đặt coordinator trong panel, ẩn panel sẽ vô hiệu hóa chính bộ điều phối).
2. Gán asset `GameControls.inputactions`, panel `PausePanel` và `ResumeButton` vào các trường thích hợp.
3. Trong nút `ResumeButton`, dùng **On Click()** ở Inspector để gọi `InputModeCoordinator.ResumeGame()`. Chỉ gắn một handler cho hành động Resume.
4. EventSystem phải có `InputSystemUIInputModule` được gán UI actions để click, điều hướng, Submit/Cancel hoạt động. Khi PausePanel bật, nút Resume phải vẫn nhận input dù Gameplay đã tắt.
5. Trong bản demo này, **không cài một handler UI/Cancel thứ hai cùng đóng Pause bằng Escape**. Nếu muốn hỗ trợ UI Cancel, hãy định tuyến nó qua một nơi duy nhất và xử lý việc trùng binding với `System/Pause`.

**Quan trọng:** đoạn code chỉ chuyển **quyền nhận input**, chưa tự dừng vật lý, AI, timer hoặc animation. Nếu Pause phải đóng băng thời gian gameplay, một hệ thống Pause riêng có thể điều khiển `Time.timeScale` và khôi phục giá trị khi tiếp tục. `Time.timeScale = 0` không làm Input System hay mọi UI dừng hoạt động, và cũng không giải quyết xung đột phím thay cho Action Map.

### 5.3. Khi Gameplay map bị tắt, Player đọc gì?

Một Component đọc `Move` có thể dùng mẫu sau để không giữ hướng di chuyển cũ:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class DemoTopDownMover : MonoBehaviour
{
    [SerializeField] private InputActionReference moveAction;
    [SerializeField] private float speed = 4f;

    private void Update()
    {
        InputAction action = moveAction != null ? moveAction.action : null;
        Vector2 move = action != null && action.enabled
            ? action.ReadValue<Vector2>()
            : Vector2.zero;

        Vector3 delta = new Vector3(move.x, move.y, 0f);
        transform.position += delta * (speed * Time.deltaTime);
    }
}
```

Mẫu này dành cho **chuyển động demo không qua vật lý**. Nếu Player dùng `Rigidbody2D`, nên đọc/buffer input theo quy tắc phù hợp rồi điều khiển vật lý trong `FixedUpdate`. Khi gameplay bị khóa, cần đặt ý định di chuyển về zero hoặc xử lý `canceled`; không để vận tốc do logic tự lưu từ frame trước tiếp tục làm Player chạy mà không được phép.

Vì đây là mô hình quản lý map trực tiếp, field `moveAction` phải trỏ tới chính asset `GameControls` mà coordinator đang bật/tắt. Không lấy Action Reference của **asset nguồn** rồi giả định nó là bản `InputActionAsset` đã được `PlayerInput` nhân bản cho một người chơi khác.

## 6. HUD vẫn hiển thị khi chơi: chặn click xuyên UI

Tắt toàn bộ `Gameplay` khi mọi UI xuất hiện là quá mức: người chơi vẫn cần di chuyển khi HUD có thanh máu, minimap hoặc nút kỹ năng. Nhưng nếu `Fire` dùng chuột trái và UI `LeftClick` cũng dùng chuột trái, cả hai có thể được kích hoạt khi nhấn vào HUD.

**Action Map không tự giải quyết xung đột này**, vì ở chế độ gameplay bình thường cả `Gameplay` và `UI` đều bật. Ta cần thêm **chính sách cho thao tác con trỏ**: nếu click được dành cho vùng UI có tương tác, không phát cùng click đó cho hành động trên thế giới.

### 6.1. Chặn hành động chuột bằng EventSystem

Với prototype chuột và bàn phím, có thể kiểm tra con trỏ trên UI khi quyết định có thực hiện `Fire` hay không:

```csharp
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;

public sealed class MouseWorldFire : MonoBehaviour
{
    [SerializeField] private InputActionReference fireAction;

    private void LateUpdate()
    {
        InputAction action = fireAction != null ? fireAction.action : null;
        if (action == null || !action.enabled) return;
        if (!action.WasPressedThisFrame()) return;

        // Dành cho con trỏ chuột trong demo một người chơi.
        if (EventSystem.current != null &&
            EventSystem.current.IsPointerOverGameObject())
        {
            return;
        }

        FireAtWorld();
    }

    private void FireAtWorld()
    {
        Debug.Log("Bắn vào thế giới (không click xuyên HUD).", this);
        // Sau này mới thêm Instantiate đạn, âm thanh và va chạm.
    }
}
```

Ở đây `Fire` chỉ binding `<Mouse>/leftButton`. Đặt việc quyết định trong `LateUpdate` giúp EventSystem có cơ hội xử lý trạng thái UI trong `Update` của frame hiện tại trước khi kiểm tra vùng con trỏ. Đừng coi thứ tự này là một hợp đồng thay thế mọi kiểm thử: khi nhiều hệ thống xử lý input hoặc logic phát đạn tại callback `performed` sớm hơn, sự kiện UI có thể chưa cập nhật và việc kiểm tra sẽ thấy trạng thái **frame trước**.

**Không dùng nguyên đoạn trên làm giải pháp tổng quát cho touch và gamepad:** với nhiều touch, cần phân biệt đúng pointer/touch ID mà UI module quản lý; với gamepad, thao tác `Submit` có thể điều khiển một nút đang focus mà không liên quan vị trí chuột. Mỗi thiết bị cần chính sách focus và ưu tiên riêng. Không chặn lệnh gamepad `Fire` chỉ vì con trỏ chuột đang nằm trên một nút.

### 6.2. Vì sao UI nhìn thấy nhưng vẫn “click xuyên”?

Một UI graphic chỉ cản raycast khi các thành phần phù hợp được cấu hình:

| Cấu hình | Ảnh hưởng |
| --- | --- |
| `GraphicRaycaster` trên Canvas | Cho phép EventSystem tìm UI theo vị trí con trỏ. |
| `Graphic.raycastTarget` trên Image/Text | Quyết định Graphic đó có nhận raycast hay không. |
| `CanvasGroup.blocksRaycasts` | Quyết định cả nhóm có chặn raycast đồ họa hay không. |
| `CanvasGroup.interactable` | Điều khiển khả năng tương tác của các phần tử UI con theo quy tắc của UI. |
| `CanvasGroup.alpha` | Chỉ thay đổi độ trong suốt; **alpha = 0 không tự đồng nghĩa tắt raycast**. |
| `GameObject.SetActive(false)` trên panel | Vô hiệu hóa những Component trong nhánh UI đó và khả năng nhận tương tác tương ứng. |

Nếu một lớp phủ chỉ dùng để trang trí, có thể tắt `Raycast Target` của hình hoặc `blocksRaycasts` để không chặn input vô ích. Nếu đó là hộp thoại modal, lớp nền thường **cần chặn** click xuống các UI khác; đồng thời gameplay map cũng cần bị khóa để không nhận nút theo đường riêng.

Phân biệt **UI raycast** (`GraphicRaycaster`/EventSystem) với **raycast vật lý vào thế giới** (`Physics.Raycast`/`Physics2D.Raycast`). Chặn vật lý khi con trỏ ở trên UI là trách nhiệm của code quyết định tương tác thế giới; `GraphicRaycaster` không tự chặn một `Physics2D.Raycast` do script gameplay gọi.

## 7. Focus, Submit, Cancel và nhập văn bản

### Focus với bàn phím và gamepad

Khi mở Pause bằng tay cầm, UI cần một phần tử được chọn. `EventSystem.SetSelectedGameObject` giúp đặt selection; thuộc tính **Navigation** của `Selectable` (ví dụ Button) cần được cấu hình để các phím điều hướng chuyển giữa nút hợp lý.

Khi đóng modal, nếu vẫn giữ focus vào nút ẩn, phím Enter/A có thể gây tác dụng ngoài dự kiến hoặc không có phản hồi. Hãy đóng popup, xóa/chuyển selection phù hợp rồi mới khôi phục gameplay. Với nhiều popup, khôi phục selection về menu **ngay dưới** chứ không luôn đặt `null`.

### Escape và Cancel không được xử lý hai lần

Ví dụ cùng một Escape được binding vào `System/Pause` và `UI/Cancel`. Nếu một đoạn code Pause toggle còn một `ICancelHandler` đóng dialog, hai logic có thể cùng chạy trong một lần nhấn. Cách tránh:

1. Chọn **một chủ sở hữu** cho lệnh Back/Escape trong ngữ cảnh hiện tại.
2. Nếu đang có dialog, ưu tiên dialog; nếu không có dialog nhưng Pause đang mở, đóng Pause; nếu không, mở Pause.
3. Hoặc dùng binding độc lập cho `System/Pause` và `UI/Cancel` khi ngữ cảnh yêu cầu, sau đó thay đổi enable policy có kiểm soát.
4. Ghi lại bảng trạng thái và kiểm thử đường đi một phím → một chuyển trạng thái, thay vì lắp nhiều callback và hy vọng Unity tự quyết định thứ tự đúng.

Không mặc định `performed` của hai InputAction khác nhau sẽ có cơ chế “đã xử lý thì action kia không chạy”. Input System không cung cấp ngữ nghĩa tiêu thụ toàn cục như vậy chỉ bằng việc hai action nằm ở hai map.

### Ô nhập văn bản

Khi `TMP_InputField` có focus, người chơi cần gõ chữ, Space, Enter, Backspace và phím mũi tên để sửa văn bản. Gameplay shortcuts dùng cùng những phím đó nên tắt tạm hoặc được một **input gate** chặn. Chỉ kiểm tra `EventSystem.current.IsPointerOverGameObject()` là **không đủ**: người dùng có thể chọn input field bằng bàn phím, rồi nhập khi con trỏ ở ngoài UI.

Khi đóng ô nhập, xác định có nên trả focus về HUD/menu hay gameplay; đồng thời xóa những input được buffer nếu thời gian nhấn đã thuộc về phiên nhập văn bản.

## 8. Chuyển ngữ cảnh an toàn và vòng đời

### Trạng thái input giữ lại sau khi khóa

Giả sử `Move` có giá trị `(1, 0)` do nhấn phím D. UI bật lên, gameplay map bị tắt, nhưng script di chuyển vẫn sử dụng biến `cachedMove` đã lưu từ trước. Nhân vật có thể tiếp tục tiến sang phải dù input bị khóa.

Một mẫu xử lý khi dùng callback:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class CachedMoveReader : MonoBehaviour
{
    [SerializeField] private InputActionReference moveAction;

    public Vector2 Move { get; private set; }

    private void OnEnable()
    {
        InputAction action = moveAction != null ? moveAction.action : null;
        if (action == null) return;

        action.performed += OnMove;
        action.canceled += OnMoveCanceled;
        Move = Vector2.zero;
    }

    private void OnDisable()
    {
        InputAction action = moveAction != null ? moveAction.action : null;
        if (action != null)
        {
            action.performed -= OnMove;
            action.canceled -= OnMoveCanceled;
        }

        Move = Vector2.zero;
    }

    private void OnMove(InputAction.CallbackContext context)
    {
        Move = context.ReadValue<Vector2>();
    }

    private void OnMoveCanceled(InputAction.CallbackContext context)
    {
        Move = Vector2.zero;
    }

    // Nếu map bị khóa ngoài vòng đời Component, nơi điều phối
    // cũng có thể yêu cầu dọn trạng thái tường minh.
    public void ClearCachedInput() => Move = Vector2.zero;
}
```

Khi một action đang diễn ra bị `Disable`, Input System có thể phát pha `canceled` để thông báo hủy action. Tuy nhiên, đừng đặt tính đúng đắn vào giả định mọi đường ngắt input đều tạo chính xác callback mong muốn: reset cache khi đóng Scene, đổi Player hoặc đổi ngữ cảnh vẫn là biện pháp rõ ràng. Trong ví dụ `DemoTopDownMover` ở phần 5, việc đọc `Vector2.zero` khi action disabled đã tránh giữ giá trị cũ.

### Tránh sự kiện chuột “lọt” qua lúc vừa đóng UI

Một nút `Resume` có thể được nhấn bằng chuột trái, và `Gameplay/Fire` cũng được binding vào chuột trái. Nếu gameplay được bật lại **ngay trong quá trình xử lý cùng lượt nhấn/thả**, có thể nảy sinh sự kiện không mong muốn tùy cách đọc input và thứ tự cập nhật.

Cách phòng vệ theo nhu cầu:

- Chỉ nhận `Fire` sau một **lần nhấn mới**, không dùng trạng thái đang giữ từ menu cũ.
- Nếu thiết kế có rủi ro, hoãn khôi phục nhận input đến frame sau hoặc yêu cầu nút đang giữ phải được thả.
- Dùng một **generation ID** hoặc cờ mở khóa rõ ràng để bỏ các sự kiện thuộc ngữ cảnh trước.
- Kiểm tra cả chuột, touch và gamepad vì thời điểm `Submit`/`Click` có thể khác nhau.

Không tự chọn thời gian khóa cứng vài giây khi không có lý do; đó có thể khiến game kém phản hồi. Mục tiêu là loại bỏ **cùng một thao tác vật lý bị hiểu ở hai ngữ cảnh**, không phải làm input chậm đi.

### Vòng đời MonoBehaviour và chuyển Scene

Listener của action và EventSystem phải được quản lý theo vòng đời:

- Đăng ký bằng `+=` ở `OnEnable` và gỡ đúng callback bằng `-=` ở `OnDisable` nếu chỉ cần nghe khi Component active.
- Không gọi `Enable`/`Disable` map tùy tiện từ mọi subscriber. Có một **chủ sở hữu map**, subscriber chỉ lắng nghe hoặc đọc dữ liệu.
- Khi Scene UI bị unload, hủy subscription, xóa selection của GameObject bị hủy và bind lại khi tải Scene/UI mới.
- Khi có manager `DontDestroyOnLoad`, xác định EventSystem có sống xuyên Scene không; tránh tạo hai EventSystem hoặc hai UI input module cùng xử lý.
- Nếu dùng `Time.timeScale = 0` để Pause, khôi phục chính sách thời gian khi rời gameplay; chỉ tắt gameplay map **không** làm animation, physics hoặc âm thanh tự dừng.

## 9. Khi dự án dùng `PlayerInput` thay vì quản lý map trực tiếp

`PlayerInput` là Component của Input System giúp quản lý hành động và ghép thiết bị với người chơi. Nó có các chế độ gửi thông báo input (ví dụ Send Messages, Unity Events, C# Events) và API như `SwitchCurrentActionMap`.

**Không trộn hai mô hình sở hữu** nếu chưa kiểm soát được ranh giới:

| Mô hình | Ai sở hữu Gameplay actions? | Ai nối UI? |
| --- | --- | --- |
| Bài demo phần 5 | `InputModeCoordinator` bật/tắt map từ một `InputActionAsset` được gán trong Inspector | `InputSystemUIInputModule` dùng UI actions riêng trong cùng cấu hình; không có `PlayerInput`. |
| Game dùng `PlayerInput` | `PlayerInput` và lớp điều phối gọi API của **đúng PlayerInput instance** | InputSystemUIInputModule có thể được nối với `PlayerInput.uiInputModule` theo cấu hình dự án. |
| Multiplayer local | Mỗi `PlayerInput` có người chơi/bộ thiết bị và bản actions thích hợp | Có thể dùng `MultiplayerEventSystem` và input module cho từng người chơi, không dựa vào một `EventSystem.current` toàn cục. |

Điểm dễ nhầm: `PlayerInput` có thể sử dụng **bản sao** `InputActionAsset` cho người chơi. Vì vậy, một `InputActionReference.action` trỏ vào asset gốc từ Project không nhất thiết chính là action đang được `PlayerInput` của người chơi đó bật/tắt. Khi dùng `PlayerInput`, lấy action từ `playerInput.actions` của đúng player và áp dụng chính sách chuyển map với một chủ sở hữu rõ ràng.

`SwitchCurrentActionMap("Gameplay")` là một công cụ hữu ích, nhưng **không tự thay thế chính sách UI module**: cần xem map UI nào được InputSystemUIInputModule dùng và ai duy trì những action để nút/menu luôn nhận input. Không mặc định “Switch sang UI” sẽ hoạt động đúng khi UI actions chưa được gán hoặc khi chúng thuộc một bản asset khác. Kiểm thử trên cấu hình `PlayerInput` đang sử dụng.

Nếu một game dùng cùng một nút tay cầm cho nhiều người chơi, cần xét **thiết bị đang ghép với người nào**. Một EventSystem duy nhất nhận tất cả tay cầm có thể làm cả hai người điều khiển chung một menu, trừ khi UI được tổ chức để hỗ trợ điều đó. Với split-screen, nên xác định phạm vi canvas, EventSystem, input module, PlayerInput và focus cho từng người chơi.

## 10. Chẩn đoán lỗi xung đột thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xác minh |
| --- | --- | --- |
| Bấm Button UI đồng thời nhân vật bắn | `Fire` và `UI/LeftClick` cùng enabled; world click không kiểm tra UI | Dùng pointer UI gate cho chuột hoặc chặn gameplay khi mở modal. |
| Pause đã mở mà nhân vật vẫn đi | Gameplay map chưa Disable, code cũ vẫn đọc `Input.GetAxis` hoặc cachedMove chưa reset | Kiểm tra quyền sở hữu map, code Input Manager cũ, reset movement buffer. |
| Pause bật nhưng không thể chọn nút bằng gamepad | UI map chưa được module nhận, EventSystem thiếu input module, selection rỗng | Kiểm tra UI actions, InputSystemUIInputModule, nút đầu được chọn và Navigation. |
| Bấm Escape làm mở/đóng menu liên tiếp | Hai handler cùng xử lý Pause/Cancel hoặc cùng lắng nghe một binding | Quy về một owner; kiểm tra callbacks và UI Cancel policy. |
| Bấm Resume rồi đạn xuất hiện | Gameplay được bật lại trong cùng lần click | Chặn input của ngữ cảnh cũ, yêu cầu press mới hoặc hoãn enable theo frame. |
| Nút trên panel ẩn vẫn chặn chuột | `CanvasGroup.alpha = 0` nhưng `blocksRaycasts` vẫn bật | Tắt raycast đúng nhóm hoặc disable GameObject khi ẩn modal. |
| Nhấn Enter trong ô chat làm kích hoạt gameplay | Gameplay action có binding Enter/Space và không nhận biết trạng thái text field | Chuyển input context khi bắt đầu/kết thúc nhập text. |
| Một lần nhấn gây hai callback giống hệt | Đăng ký `performed +=` nhiều lần; không gỡ ở `OnDisable` | Đếm listener, dùng cặp OnEnable/OnDisable đối xứng. |
| Sau khi đổi Scene UI không nhận lệnh | EventSystem/UI input module bị dỡ, selection trỏ tới đối tượng cũ | Tái tạo/bind UI, bảo đảm đúng một owner và cập nhật focus. |
| InputActionReference không phản hồi khi có PlayerInput | Đang tham chiếu asset nguồn khác bản actions của PlayerInput | Lấy action từ `PlayerInput.actions` đúng instance. |
| Touch trên điện thoại vẫn kích hoạt thế giới | Chỉ dùng kiểm tra pointer chuột, không xét touch ID cụ thể | Dùng chính sách pointer của thiết bị, test nhiều ngón và UI module. |
| Hai tay cầm cùng điều khiển một HUD | Thiết bị/UI module không được chia theo PlayerInput | Xem ghép thiết bị, MultiplayerEventSystem và phạm vi focus. |

## 11. Quy trình kiểm thử trong Unity Editor và build

Chuẩn bị Scene với Player có `DemoTopDownMover`, một Button HUD cố định, panel Pause và `InputModeCoordinator`. Khi đã thực hiện `Fire`, chỉ log “bắn” là đủ để phát hiện xung đột; chưa cần tạo đạn hoặc tích hợp vật lý.

| Ca kiểm thử | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Gameplay bình thường | Giữ WASD, click vào vùng trống | Player di chuyển; Fire chạy một lần cho một lần nhấn. |
| Click lên HUD | Đưa chuột lên Button HUD rồi click | Button hoạt động, **không phát Fire** vào thế giới. |
| Mở Pause | Nhấn Escape khi gameplay | `Gameplay` disabled, PausePanel hiện, UI còn nhận con trỏ/gamepad. |
| Giữ phím khi Pause | Giữ D rồi mở Pause | Player không tiếp tục di chuyển vì input/cache được khóa hoặc xóa. |
| Điều hướng UI bằng tay cầm | D-pad/leftStick theo binding UI, Submit trên Resume | Selection chuyển đúng và nút Resume hoạt động. |
| Thoát Pause bằng phím | Nhấn Pause lần nữa | Panel đóng một lần, gameplay được bật đúng một lần. |
| Click Resume | Click nút khi Pause đang hiện | Không sinh một viên đạn ngoài ý muốn trong cùng thao tác. |
| Ô nhập văn bản | Focus TMP_InputField, gõ chữ và Space/Enter | Chỉ thao tác nhập liệu/ý định UI được xử lý theo chính sách. |
| Bật/tắt nhiều lần | Lặp Pause → Resume 5–10 lần | Không tích lũy callback, không mất UI input. |
| Chuyển Scene | Rời gameplay trong lúc UI đang mở | Không còn listener/selection cũ; Scene mới nhận input đúng. |
| Cảm ứng | Chạm Button, chạm thế giới bằng các ngón khác nhau | Mỗi touch được phân loại theo pointer/tính năng dự án, không click xuyên. |
| Build thiết bị đích | Chạy cùng luồng trên Windows/mobile/gamepad thực tế | Binding, focus, kích thước hit target và hiệu năng hoạt động như thiết kế. |

### Gợi ý quan sát và đo

- Đặt log tạm khi `OpenPause`, `ResumeGame` và `FireAtWorld` chạy; kiểm tra **một thao tác vật lý chỉ phát một ý định cần thiết**.
- Trong **Input Debugger** (nếu có trong phiên bản package đang dùng), quan sát thiết bị, action và thay đổi trạng thái khi gặp lỗi. Phân biệt thiết bị gửi sự kiện đúng với việc code xử lý sai ngữ cảnh.
- Kiểm tra **EventSystem.current.currentSelectedGameObject** khi UI gamepad không điều hướng; xem selected element có còn active không.
- Dùng Profiler khi nghi ngờ script liên tục polling hoặc tạo callback không cần thiết; đừng gọi `FindObjectOfType` hoặc tìm toàn bộ UI mỗi frame chỉ để biết có modal đang mở.
- Kiểm chứng trên thiết bị đích: touch, độ trễ và đường input UI có thể khác so với chuột trong Editor. Không kết luận chỉ bằng một lần Play trong Editor.

## 12. Bài tập vận dụng: inventory, Pause và gamepad

Một game Unity 2D có các input sau:

- `Gameplay/Move`: WASD và gamepad left stick.
- `Gameplay/Fire`: chuột trái và gamepad nút hành động.
- `Gameplay/OpenInventory`: phím I.
- `System/Pause`: Escape và gamepad Start.
- `UI`: Point/LeftClick, Navigate, Submit, Cancel.
- HUD có Button mở Inventory; Inventory có các ô chọn vật phẩm và nút Close; Pause có Resume và Settings.

**Yêu cầu:**

1. Lập bảng những map nào được bật ở bốn trạng thái: gameplay thường, Inventory, Pause và Settings mở trên Pause.
2. Đề xuất một bộ điều phối có **stack modal** hoặc state machine để đóng Settings không vô tình bật lại gameplay khi Pause còn mở.
3. Giải thích cách ngăn chuột trái vừa click ô vật phẩm vừa bắn; với gamepad, giải thích cách ưu tiên Submit cho UI khi Inventory hiện.
4. Chỉ ra cách khôi phục focus về đúng Button khi đóng Settings, rồi xóa focus khi Resume về gameplay.
5. Xử lý trường hợp người chơi giữ phím di chuyển trước khi mở Inventory, và click Resume bằng chuột trái khi Fire dùng cùng nút.
6. Xây ít nhất sáu ca kiểm thử với kết quả mong đợi, có trường hợp chuyển Scene khi đang mở popup.

### Tự đối chiếu cách giải

Một lời giải tốt có chính sách như sau: khi gameplay bình thường, Gameplay và UI (cho HUD) hoạt động, lệnh bắn bằng chuột được chặn trên vùng UI; khi Inventory/Pause/Settings modal mở, các action gameplay không được xử lý, UI vẫn hoạt động và được focus; lệnh Pause/Cancel có **một nơi điều phối**; khi Settings đóng còn Pause, gameplay **chưa** được bật lại; khi modal cuối cùng đóng, xóa input cache, xử lý thao tác vừa dùng để đóng UI, rồi mới khôi phục gameplay. Nếu dùng PlayerInput, mọi action cần lấy từ đúng người chơi, không dùng lẫn asset nguồn.

Điểm cốt lõi không phải chọn duy nhất một kỹ thuật (Action Map, raycast UI hay cờ trạng thái), mà là **kết hợp chúng theo phạm vi phù hợp**. Action Map giải quyết quyền hoạt động của một nhóm hành động; UI raycast giải quyết click trên HUD; focus giải quyết bàn phím/gamepad; state machine giải quyết các lớp modal; vòng đời bảo đảm listener không còn sau khi Scene bị dỡ.

## 13. Tổng kết

Tránh xung đột giữa gameplay và giao diện trong Unity bắt đầu từ một nguyên tắc: **một thao tác vật lý phải có ý nghĩa rõ ràng trong ngữ cảnh hiện tại**. `InputSystemUIInputModule` và EventSystem xử lý tương tác UI, nhưng không tự dừng mọi Action gameplay. Bộ điều phối nên sở hữu việc bật/tắt map, phân quyền Pause/Cancel và thay đổi focus; code gameplay phải tôn trọng map/ngữ cảnh, xóa giá trị input đã lưu và không xử lý click xuyên HUD.

Với game có nhiều Scene, Prefab, UI modal, tay cầm và cảm ứng, hãy kiểm tra thêm quyền sở hữu listener, bản `PlayerInput.actions` đúng người chơi, raycast UI và chuyển trạng thái bất đồng bộ. Khi các quy tắc này được kiểm thử bằng cả Editor lẫn build trên thiết bị đích, input sẽ nhất quán hơn và gameplay sẽ không vô tình phản ứng với những thao tác dành cho giao diện.
