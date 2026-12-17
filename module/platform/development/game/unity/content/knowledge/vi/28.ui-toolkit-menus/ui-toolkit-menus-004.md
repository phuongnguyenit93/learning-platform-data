# Chuyển focus giữa các điều khiển bằng tay cầm và trả quyền nhập cho nhân vật khi đóng menu

Trong một trò chơi Unity hỗ trợ tay cầm (*gamepad*), mở menu tạm dừng không chỉ là hiển thị vài nút trên màn hình. Khi người chơi nhấn **Pause**, game phải ngừng nhận lệnh di chuyển/tấn công, chuyển quyền nhập sang hệ thống UI, chọn một phần tử menu có thể thao tác, cho phép dùng D-pad hoặc cần analog để di chuyển focus, rồi trả quyền điều khiển về nhân vật khi menu đóng. Nếu thiếu một bước, người chơi có thể thấy menu nhưng không bấm được gì, nút **Submit** đồng thời gây **Jump**, hoặc đóng menu xong nhân vật không di chuyển nữa.

Bài này thuộc chương **Menu với UI Toolkit** trong module phát triển Unity. Trọng tâm là **runtime UI Toolkit**, `UIDocument`, `VisualElement`, `Button`, sự kiện điều hướng và phối hợp với **Input System / PlayerInput**. Một số chi tiết tích hợp đầu vào của UI Toolkit thay đổi theo phiên bản Unity và Input System package; cần đối chiếu Inspector và tài liệu đúng phiên bản đang phát hành, không giả định cấu hình từ dự án khác tự động hoạt động.

## 1. Phân biệt focus, action map và quyền sở hữu input

Có ba khái niệm khác nhau nhưng liên quan mật thiết:

- **Action map:** nhóm ý định đầu vào, ví dụ `Gameplay/Move`, `Gameplay/Attack`, `Gameplay/Pause`, hoặc `UI/Navigate`, `UI/Submit`, `UI/Cancel`.
- **Focus UI:** phần tử `VisualElement` đang nhận các sự kiện từ bàn phím/tay cầm; ví dụ nút “Tiếp tục” trong một `UIDocument`.
- **Quyền điều khiển:** quy tắc ứng dụng quyết định hệ thống nào được xử lý thao tác người chơi ở thời điểm đó. Việc một action được phát hiện không có nghĩa gameplay luôn được phép thực thi.

Luồng mong muốn:

```text
GAMEPLAY
  Gameplay map active ──> Move / Jump / Attack / Pause
              │
         nhấn Pause
              ▼
MENU
  Vô hiệu hóa hoặc chặn input gameplay
  Bật UI navigation/Submit/Cancel
  Hiện menu, chuyển focus tới "Tiếp tục"
  D-pad / stick ──> đổi phần tử được focus
  Submit ──> kích hoạt nút đang focus
  Cancel / "Tiếp tục" ──> đóng menu
              │
              ▼
GAMEPLAY
  Bỏ focus của menu, ẩn UI
  Khôi phục Gameplay map và input của nhân vật
```

**Focus không đồng nghĩa hover.** Di chuột qua một nút có thể kích hoạt kiểu `:hover`, nhưng gamepad cần có phần tử **đang focus** để `Submit` biết nút nào được kích hoạt. Tương tự, `Time.timeScale = 0` có thể tạm dừng mô phỏng, nhưng **không tự vô hiệu hóa Gameplay action map** và cũng không thay thế cơ chế chuyển focus.

### 1.1. Những lỗi xảy ra nếu chỉ bật/tắt GameObject

| Cách làm thiếu bước | Hiện tượng | Nguyên nhân |
| --- | --- | --- |
| Chỉ hiện `UIDocument` | D-pad không chọn được nút | Chưa cấu hình nguồn Navigate hoặc chưa đặt focus hợp lệ |
| Chỉ đặt `Time.timeScale = 0` | Nhấn Attack vẫn phát callback | Action gameplay chưa bị khóa |
| Chỉ `SwitchCurrentActionMap("UI")` | Menu hiện nhưng Submit không chạy | UI input module chưa liên kết đúng actions/thiết bị hoặc focus bị mất |
| Chỉ ẩn `VisualElement` khi đóng | Nhân vật không di chuyển | Gameplay map chưa được khôi phục |
| Giữ tất cả maps active mặc định | Submit vừa chọn menu vừa nhảy | Nhiều hệ thống cùng nhận một control vật lý |
| Quên giải phóng focus | Mở lại menu focus vào phần tử đã ẩn/disabled | Không quản lý selection/focus theo vòng đời panel |

Một màn menu hoàn chỉnh phải có **người sở hữu chuyển trạng thái**, không dựa vào từng nút tự gọi `SetActive` và bật/tắt input rời rạc.

## 2. Chuẩn bị UI Toolkit và Input System trong Editor

### 2.1. Những thành phần cần có

Trong ví dụ, scene `Forest` chứa:

- GameObject `Player` có `PlayerInput` với action asset gồm `Gameplay` và `UI`.
- GameObject `PauseMenuController` chứa `UIDocument` và script điều phối, **không bị disable khi gameplay tạm dừng**.
- `Panel Settings` được gán cho `UIDocument`, cùng một file UXML và USS mô tả menu.
- Cơ chế đưa UI navigation vào runtime UI Toolkit phù hợp phiên bản. Với cấu hình Input System phổ biến, đây là **EventSystem** có `InputSystemUIInputModule` được gán `Navigate/Move`, `Submit`, `Cancel`, pointer/click. Một số nhánh Unity có khác biệt về tích hợp `EventSystem`; cần kiểm tra kết quả Play Mode và tài liệu của phiên bản đó.

Trong **Package Manager**, xác nhận Input System được cài và trong **Project Settings → Player → Active Input Handling** đã bật chế độ phù hợp; Unity có thể yêu cầu restart Editor. Không để `StandaloneInputModule` kiểu legacy và `InputSystemUIInputModule` xử lý đồng thời cùng input nếu không có chủ đích.

### 2.2. Thiết kế Action Map

| Map | Action | Loại/giá trị | Binding ví dụ |
| --- | --- | --- | --- |
| `Gameplay` | `Move` | Value / Vector2 | WASD, gamepad left stick |
| `Gameplay` | `Jump` | Button | Space, gamepad buttonSouth |
| `Gameplay` | `Attack` | Button | Mouse left, gamepad right trigger |
| `Gameplay` | `Pause` | Button | Escape, gamepad start |
| `UI` | `Navigate` | Value / Vector2 | Arrow keys, D-pad, gamepad left stick |
| `UI` | `Submit` | Button | Enter, gamepad buttonSouth |
| `UI` | `Cancel` | Button | Escape, gamepad buttonEast |
| `UI` | `Point`, `Click` | Pointer / Button | Mouse position/press nếu có chuột |

Dùng tên `Gameplay`/`UI` và các action đúng với asset trong ví dụ để code `FindAction` và `SwitchCurrentActionMap` tìm được. `InputSystemUIInputModule` phải tham chiếu **đúng action tương ứng**, không chỉ có các tên giống nhau trong asset.

**Điểm dễ bỏ sót:** `PlayerInput.SwitchCurrentActionMap` quản lý map hiện hành của **PlayerInput đó**; UI input module có thể đang giữ và enable các action hoặc instance action riêng. Chuyển map trong PlayerInput **không đảm bảo** mọi action khác trong ứng dụng đã bị disable. Cần kiểm tra `InputSystemUIInputModule` đang dùng **asset/instance và control scheme nào**, ai enable chúng và chúng có bị trùng với gameplay không. Với local multiplayer, không dùng mặc định một action asset gốc cho mọi player rồi kỳ vọng pairing đúng.

### 2.3. Tạo UXML và USS

Một cấu trúc UXML tối thiểu gồm container menu và hai `Button`:

```xml
<ui:UXML xmlns:ui="UnityEngine.UIElements">
    <ui:VisualElement name="pause-root" class="pause-overlay">
        <ui:Label text="Tạm dừng" class="pause-title" />
        <ui:Button name="resume-button" text="Tiếp tục" />
        <ui:Button name="main-menu-button" text="Về menu chính" />
    </ui:VisualElement>
</ui:UXML>
```

USS minh họa:

```css
.pause-overlay {
    display: none;
    flex-grow: 1;
    align-items: center;
    justify-content: center;
    background-color: rgba(0, 0, 0, 0.75);
}

.pause-title {
    font-size: 28px;
    color: white;
    margin-bottom: 20px;
}

.pause-overlay Button {
    width: 320px;
    height: 56px;
    margin-bottom: 12px;
}

.pause-overlay Button:focus {
    border-left-width: 4px;
    border-right-width: 4px;
    border-top-width: 4px;
    border-bottom-width: 4px;
    border-left-color: yellow;
    border-right-color: yellow;
    border-top-color: yellow;
    border-bottom-color: yellow;
}
```

Gán UXML vào `UIDocument` và USS vào UXML/visual tree theo công cụ UI Builder của project. Các nút `Button` thông thường có thể nhận focus; nếu tạo control tùy biến bằng `VisualElement` hoặc thay đổi thuộc tính của chúng, hãy kiểm tra `focusable`, trạng thái enabled/visible và vùng hiển thị.

Kiểu `:focus` giúp người dùng **thấy ngay đang chọn nút nào**. Không chỉ dựa vào màu sắc: có thể thêm đường viền, thay đổi kích thước nhẹ hoặc biểu tượng để tăng khả năng nhận biết trên TV/gamepad. Khi button bị disabled, style focus có thể không áp dụng như khi nút hoạt động.

## 3. Cơ chế focus của UI Toolkit

UI Toolkit quản lý focus theo **panel**. Ở runtime, `UIDocument.rootVisualElement` là điểm truy cập cây giao diện; một `Button` được truy vấn theo tên bằng `root.Q<Button>("resume-button")`.

Các thao tác cần biết:

```csharp
using UnityEngine.UIElements;

// focusable thường là true đối với Button; tùy control phải kiểm tra.
resumeButton.Focus();

// Khi đóng menu, có thể bỏ focus trước khi ẩn.
resumeButton.Blur();

// Chỉ một VisualElement trong panel có keyboard focus tại một thời điểm.
var focused = root.focusController?.focusedElement;
```

`Focus()` chỉ có hiệu lực có ý nghĩa khi phần tử đủ điều kiện và đã thuộc **panel đang hoạt động**. Nếu gọi khi container đang `display: none`, `UIDocument` chưa attach hoặc nút đã disabled, focus có thể không được chuyển như mong đợi. Vì vậy, trình tự mở menu nên là **hiện panel → đợi cây UI sẵn sàng theo vòng đời → focus nút mặc định**.

### 3.1. Điều hướng tự động và điều hướng có chủ đích

UI Toolkit hỗ trợ sự kiện điều hướng, gồm:

- `NavigationMoveEvent`: yêu cầu di chuyển focus theo hướng khi người chơi dùng D-pad/analog/keyboard tương ứng.
- `NavigationSubmitEvent`: hành động xác nhận vào phần tử được focus.
- `NavigationCancelEvent`: hành động quay lại/hủy trong ngữ cảnh UI.

Với menu có vài nút xếp thẳng hàng, cơ chế điều hướng mặc định có thể đủ. Tuy nhiên, bố cục phức tạp, animation thay đổi layout hoặc phần tử không focusable có thể dẫn tới thứ tự chọn không như thiết kế. Khi ấy **điều phối một danh sách các control hợp lệ** giúp bảo đảm `Up`/`Down` chọn đúng nút.

Không nên dùng `tabIndex` như lời bảo đảm tuyệt đối cho thứ tự D-pad trong mọi phiên bản và bố cục. Thứ tự Tab/keyboard, điều hướng theo hình học và điều hướng tùy chỉnh có thể khác nhau; hãy **thử thật bằng gamepad**. Nếu can thiệp `NavigationMoveEvent`, phải tránh để cả xử lý tùy chỉnh và mặc định cùng chuyển focus hai lần.

## 4. Ví dụ hoàn chỉnh: mở Pause, đổi focus, đóng và trả input

Mẫu dưới đây cho **một người chơi, một menu tạm dừng**. Giả sử có scene `MainMenu` được thêm vào **Scene List/Build Settings** của bản build. Hai `Button` từ UXML được gắn sự kiện `clicked`; nút `Cancel` đến từ UI navigation đóng menu.

Tạo `PauseMenuFocusController.cs`:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class PauseMenuFocusController : MonoBehaviour
{
    [SerializeField] private PlayerInput playerInput;
    [SerializeField] private bool pauseSimulation = true;

    private UIDocument document;
    private VisualElement pauseRoot;
    private Button resumeButton;
    private Button mainMenuButton;
    private InputAction pauseAction;

    private bool initialized;
    private bool subscribed;
    private bool isOpen;
    private float previousTimeScale = 1f;
    private int focusedIndex;
    private Coroutine pendingFocus;

    private void Awake()
    {
        document = GetComponent<UIDocument>();
    }

    private void Start()
    {
        if (playerInput == null || document == null ||
            !playerInput.isActiveAndEnabled)
        {
            Debug.LogError(
                "Thiếu PlayerInput/UIDocument hoặc PlayerInput chưa active.",
                this);
            enabled = false;
            return;
        }

        var asset = playerInput.actions;

        if (asset == null ||
            asset.FindActionMap("Gameplay", false) == null ||
            asset.FindActionMap("UI", false) == null)
        {
            Debug.LogError("Thiếu Gameplay hoặc UI action map.", this);
            enabled = false;
            return;
        }

        pauseAction = asset.FindAction("Gameplay/Pause", false);
        var root = document.rootVisualElement;

        if (root == null || pauseAction == null)
        {
            Debug.LogError("Thiếu UI root hoặc Gameplay/Pause.", this);
            enabled = false;
            return;
        }

        pauseRoot = root.Q<VisualElement>("pause-root");
        resumeButton = pauseRoot?.Q<Button>("resume-button");
        mainMenuButton = pauseRoot?.Q<Button>("main-menu-button");

        if (pauseRoot == null ||
            resumeButton == null || mainMenuButton == null)
        {
            Debug.LogError("Thiếu phần tử trong UXML PauseMenu.", this);
            enabled = false;
            return;
        }

        // Trình điều phối sở hữu callback, không thêm lại mỗi frame.
        resumeButton.clicked += ResumeGameplay;
        mainMenuButton.clicked += ReturnToMainMenu;

        pauseRoot.RegisterCallback<NavigationMoveEvent>(OnMove);
        pauseRoot.RegisterCallback<NavigationCancelEvent>(OnCancel);
        pauseRoot.RegisterCallback<FocusInEvent>(OnFocusIn);

        pauseRoot.style.display = DisplayStyle.None;

        initialized = true;
        SubscribeGameplayPause();
    }

    private void OnEnable()
    {
        // Lần đầu Start() sẽ đăng ký; sau re-enable thì nối lại.
        if (initialized)
            SubscribeGameplayPause();
    }

    private void SubscribeGameplayPause()
    {
        if (subscribed || pauseAction == null)
            return;

        pauseAction.performed += OnPause;
        subscribed = true;
    }

    private void UnsubscribeGameplayPause()
    {
        if (!subscribed || pauseAction == null)
            return;

        pauseAction.performed -= OnPause;
        subscribed = false;
    }

    private void OnPause(InputAction.CallbackContext context)
    {
        if (!isOpen)
            OpenMenu();
    }

    public void OpenMenu()
    {
        if (!initialized || isOpen ||
            playerInput == null || !playerInput.isActiveAndEnabled)
            return;

        isOpen = true;
        focusedIndex = 0;

        // Giao input cho UI trước khi thao tác menu.
        playerInput.SwitchCurrentActionMap("UI");
        pauseRoot.style.display = DisplayStyle.Flex;

        if (pauseSimulation)
        {
            previousTimeScale = Time.timeScale;
            Time.timeScale = 0f;
        }

        // Sau khi hiện UI, đợi một frame để panel/layout sẵn sàng.
        pendingFocus = StartCoroutine(FocusNextFrame());
    }

    private IEnumerator FocusNextFrame()
    {
        yield return null; // Không phụ thuộc Time.timeScale.

        pendingFocus = null;

        if (isOpen && pauseRoot != null &&
            pauseRoot.panel != null &&
            resumeButton != null &&
            resumeButton.enabledInHierarchy)
        {
            resumeButton.Focus();
        }
    }

    private void OnMove(NavigationMoveEvent evt)
    {
        if (!isOpen) return;

        int step = 0;

        if (evt.direction == NavigationMoveEvent.Direction.Down)
            step = 1;
        else if (evt.direction == NavigationMoveEvent.Direction.Up)
            step = -1;

        // Minh họa menu dọc: Up/Down chọn vòng giữa hai nút.
        if (step == 0) return;

        focusedIndex = (focusedIndex + step + 2) % 2;

        if (focusedIndex == 0)
            resumeButton.Focus();
        else
            mainMenuButton.Focus();

        // Ngăn thuật toán mặc định di chuyển thêm lần nữa.
        evt.PreventDefault();
        evt.StopPropagation();
    }

    private void OnFocusIn(FocusInEvent evt)
    {
        // Đồng bộ index khi focus đổi qua chuột hoặc từ code khác.
        if (ReferenceEquals(evt.target, resumeButton))
            focusedIndex = 0;
        else if (ReferenceEquals(evt.target, mainMenuButton))
            focusedIndex = 1;
    }

    private void OnCancel(NavigationCancelEvent evt)
    {
        if (!isOpen) return;

        ResumeGameplay();
        evt.PreventDefault();
        evt.StopPropagation();
    }

    public void ResumeGameplay()
    {
        if (!isOpen) return;

        isOpen = false;

        if (pendingFocus != null)
        {
            StopCoroutine(pendingFocus);
            pendingFocus = null;
        }

        // Không để nút ẩn tiếp tục giữ focus trong panel.
        resumeButton?.Blur();
        mainMenuButton?.Blur();
        pauseRoot.style.display = DisplayStyle.None;

        // Trả quyền nhập trước khi nhân vật tiếp tục điều khiển.
        if (playerInput != null && playerInput.isActiveAndEnabled)
            playerInput.SwitchCurrentActionMap("Gameplay");

        if (pauseSimulation)
            Time.timeScale = previousTimeScale;
    }

    private void ReturnToMainMenu()
    {
        if (!isOpen) return;

        ResumeGameplay();

        if (!Application.CanStreamedLevelBeLoaded("MainMenu"))
        {
            Debug.LogError("Scene MainMenu không có trong bản build.", this);
            return;
        }

        // Demo đơn giản; game lớn nên dùng loading coordinator.
        SceneManager.LoadScene("MainMenu");
    }

    private void OnDisable()
    {
        UnsubscribeGameplayPause();

        // Không để game kẹt pause nếu controller bị disable.
        if (isOpen)
            ResumeGameplay();
    }

    private void OnDestroy()
    {
        if (resumeButton != null)
            resumeButton.clicked -= ResumeGameplay;

        if (mainMenuButton != null)
            mainMenuButton.clicked -= ReturnToMainMenu;

        if (pauseRoot != null)
        {
            pauseRoot.UnregisterCallback<NavigationMoveEvent>(OnMove);
            pauseRoot.UnregisterCallback<NavigationCancelEvent>(OnCancel);
            pauseRoot.UnregisterCallback<FocusInEvent>(OnFocusIn);
        }
    }
}
```

### 4.1. Thiết lập để chạy mẫu

1. Trong asset Input Actions, tạo `Gameplay/Pause`, map `UI` với `Navigate`, `Submit`, `Cancel`. Gán cả keyboard và gamepad.
2. Gắn `PlayerInput` vào player, đặt `Default Action Map = Gameplay` và gán asset đúng. Với scene có nhiều player, đảm bảo script menu tham chiếu đúng `PlayerInput`.
3. Thêm `UIDocument` và script `PauseMenuFocusController` vào GameObject luôn active trong scene. Gán `Panel Settings`, UXML, USS và `PlayerInput` trong Inspector.
4. Trong hệ thống nhận UI input của phiên bản đang dùng, cấu hình `Navigate`, `Submit`, `Cancel` để phát các sự kiện navigation cho UI Toolkit. Kiểm tra việc `InputSystemUIInputModule` dùng action instance/control scheme phù hợp với player.
5. Khi nhấn Pause, script chuyển `PlayerInput.currentActionMap` sang `UI`, hiển thị `pause-root` rồi gọi `Focus()` cho nút Tiếp tục ở frame kế tiếp.
6. Thử D-pad lên/xuống; focus đi qua hai nút và có viền nổi bật. Nhấn Submit để kích hoạt `Button.clicked`; nhấn Cancel để đóng menu. Kiểm tra sau khi đóng, `Gameplay/Move` và `Jump` hoạt động lại.

**Ví dụ là một cách điều phối đơn giản**, không mặc định chữa mọi cấu hình UI module của Unity. Nếu game sử dụng nhiều map đồng thời, Input System package khác phiên bản hoặc UI Toolkit dùng nguồn input khác, cần xác định **đúng một đường xử lý Pause/Cancel/Submit** theo cấu trúc dự án.

### 4.2. Lý do của các thao tác trong code

- **Lấy action từ `playerInput.actions`:** giúp sử dụng instance được `PlayerInput` quản lý thay vì tùy tiện đăng ký vào asset gốc. Điều này đặc biệt quan trọng với nhiều `PlayerInput`.
- **Lấy action sau khi `PlayerInput` active:** tránh sự cố thứ tự `Awake` giữa các GameObject. Nếu project enable `PlayerInput` muộn, chuyển phần khởi tạo sang một sự kiện bootstrap/ready riêng.
- **`NavigationMoveEvent` xử lý Up/Down:** bảo đảm thứ tự focus cho menu dọc chỉ hai nút. Vì ví dụ đã `PreventDefault()`, không để điều hướng mặc định tiếp tục chọn thêm một nút.
- **`FocusInEvent` giữ `focusedIndex` đồng bộ:** nếu người dùng chọn nút bằng chuột hoặc code khác thay focus, lần D-pad kế tiếp vẫn đi đúng hướng.
- **`NavigationCancelEvent` đóng menu:** không đăng ký thêm callback `UI/Cancel.performed` gọi cùng hành động, vì có thể phát đóng menu hai lần từ một lần bấm.
- **`Button.clicked` là nguồn kích hoạt nút:** không cần thêm callback `UI/Submit.performed` để gọi `ResumeGameplay`, tránh xử lý Submit trùng với UI Toolkit.
- **`OnDisable`/ `OnDestroy` có cleanup:** hủy đăng ký gameplay action, tháo handler UI và trả `Time.timeScale` về trước khi object mất quyền điều phối.
- **`UIDocument` không bị disable để “khóa gameplay”:** controller còn phải tiếp nhận Cancel/Submit khi menu mở. Chỉ chuyển map/điều kiện gameplay và ẩn/hiện panel.

Ví dụ sử dụng `Time.timeScale` vì đây là pause của trò chơi đơn giản. Nếu dự án có cutscene, mạng, hệ thống pause nhiều nguồn hoặc thời gian chờ unscaled, nên để **PauseService** sở hữu trạng thái pause, không cho nhiều UI cùng lưu và khôi phục `Time.timeScale` theo các giá trị cũ khác nhau.

### 4.3. Trả input cho nhân vật cần làm cả hai việc

Việc gọi `playerInput.SwitchCurrentActionMap("Gameplay")` là quan trọng nhưng chưa đủ nếu nơi xử lý nhân vật còn có flag `canMove = false`, `inputLocked = true` hoặc hệ thống modal khác đang giữ quyền điều khiển. Khi đóng menu, cần **khôi phục đúng trạng thái khóa input mà menu đã sở hữu**, không tự ý mở tất cả khóa do những hệ thống khác (cutscene, stun, dialogue) đặt.

Một cách tổ chức tổng quát là gameplay nhận `MovementIntent` từ lớp input, còn `InputGate` quyết định có truyền xuống motor hay không. Khi menu mở, gate có lý do khóa `Menu`; khi menu đóng, chỉ bỏ lý do `Menu`. Nếu còn lý do `Cutscene`, nhân vật vẫn không điều khiển cho tới khi cutscene hoàn tất. Điều này tránh UI vô tình phá vỡ logic gameplay.

Cũng nên kiểm tra **input đang được giữ**: người chơi giữ buttonSouth để Submit, menu đóng và Gameplay map vừa bật; nếu `Jump` cũng bind vào buttonSouth, tùy interaction và cấu hình map, một yêu cầu nhảy có thể được phát ở thời điểm không mong muốn. Có thể cho phép lệnh gameplay trở lại sau khi nút Submit được thả, hoặc dùng cơ chế consume/guard trong gameplay controller. Không dựa duy nhất vào việc chờ một frame nếu yêu cầu là **phải nhả nút trước khi input được nhận lại**.

## 5. Các trường hợp focus khó và cách xử lý

### 5.1. Focus không xuất hiện khi mới mở

Lần lượt kiểm tra:

1. `UIDocument` có đang enabled và được gán `Panel Settings` không?
2. `pause-root` đã chuyển từ `DisplayStyle.None` sang `Flex` chưa?
3. `resume-button` có thực sự được tạo trong visual tree và `enabledInHierarchy` không?
4. Phần tử đã được attach vào `panel` chưa? `Focus()` có chạy trước khi cây UI sẵn sàng không?
5. Gamepad có phát `Navigate`/ `Submit` tới UI module/panel không?
6. Một script khác có gọi `Focus()`, disable nút hoặc đổi document ngay sau đó không?

Nên debug bằng `root.focusController?.focusedElement` và log tên của nút được chọn trong Development Build. **Không để debug log trong callback mỗi frame ở bản phát hành.**

### 5.2. Thứ tự D-pad bị lệch

Nếu UI có nhiều cột, một thuật toán “tăng index khi Down” không còn phù hợp. Có ba hướng:

- Dùng **điều hướng mặc định** dựa trên bố cục nếu kết quả nhất quán.
- Thiết kế **navigation graph**: mỗi control định nghĩa phần tử kế tiếp theo Up/Down/Left/Right.
- Dùng **danh sách focusable theo từng panel** và chuyển bằng logic riêng; khi panel con mở thì thay danh sách, không để focus chạy vào nút của panel đã ẩn.

Trong mọi phương án, filter các phần tử **disabled/hidden** trước khi chuyển focus. Với danh sách item động, đừng giữ tham chiếu tới row đã recycle/destroy; cập nhật focus khi UI tái dựng list.

### 5.3. Menu có Settings hoặc Confirm dialog lồng nhau

```text
Gameplay
   ↓ Pause
Pause Menu ── chọn Settings ──► Settings
     ▲                            │
     └────────── Cancel ──────────┘
     │
     └── Cancel từ Pause ──► Gameplay
```

Nếu dùng `Cancel` luôn gọi `ResumeGameplay()`, người chơi trong Settings sẽ bị đưa thẳng về gameplay. Cần một **stack/ngữ cảnh menu**, ví dụ `MenuPage.Pause`, `MenuPage.Settings`, `MenuPage.ConfirmExit`, trong đó Cancel chỉ quay về trang trước. Mỗi lần đổi trang phải lưu/khôi phục **focus phù hợp** (nút đã mở trang con hoặc nút mặc định của trang cha).

Không bắt buộc mỗi panel con có một action map riêng nếu tất cả dùng lại `UI.Navigate/Submit/Cancel`; lúc này **menu page và focus** mới là thứ cần thay, còn gameplay vẫn bị khóa.

### 5.4. Tranh chấp giữa chuột và tay cầm

Người chơi có thể đưa chuột tới một nút, sau đó nhấn D-pad. Chuột tạo hover nhưng không nhất thiết đổi focus; một menu tốt cần chính sách rõ:

- **Thiết bị điều khiển cuối cùng**: cập nhật highlight theo gamepad/keyboard hoặc pointer sao cho không xuất hiện hai “nút đang chọn” gây hiểu nhầm.
- **Focus khi hover/click** nếu muốn chuột và gamepad chia sẻ một selection, nhưng tránh thay focus liên tục theo chuyển động pointer không chủ đích.
- **Khôi phục focus khi gamepad hoạt động lại**: nếu focus rỗng, đặt lên nút mặc định hoặc nút hợp lệ gần nhất.

Một `Button.clicked` không nhất thiết chứng tỏ click đến từ gamepad; nó có thể do chuột, phím Submit hoặc lời gọi code. Nếu cần biết nguồn thiết bị để hiện glyph, hãy lấy từ Input System/control scheme, không suy từ `clicked` một cách cứng nhắc.

### 5.5. Nhiều người chơi và nhiều UIDocument

Ví dụ ở mục 4 dành cho **một người chơi**. Với local multiplayer, một `EventSystem`/UI module dùng chung có thể nhận input từ nhiều gamepad. Cần quyết định menu thuộc:

- **Toàn bộ trận đấu:** có một người sở hữu menu chung; input của player khác bị khóa hoặc có chính sách đồng điều khiển rõ.
- **Từng người chơi:** mỗi player có UI scope, focus và action instance riêng; có thể cần cách định tuyến sự kiện và panel riêng theo giải pháp UI/runtime package hỗ trợ.

Không giả định chỉ vì hai `PlayerInput` có control schemes riêng mà `UIDocument` tự phân biệt focus của hai tay cầm. **Focus là trạng thái theo panel**; một panel chung không mặc định có một keyboard focus độc lập cho mỗi player. Nếu yêu cầu split-screen và UI độc lập, phải thiết kế panel/định tuyến input/focus phù hợp và thử thật.

## 6. Kiểm thử hành vi và hiệu năng trên thiết bị đích

| Tình huống kiểm thử | Kết quả mong muốn |
| --- | --- |
| Mở pause bằng Escape hoặc gamepad Start | Game khóa gameplay, hiện menu, focus ở “Tiếp tục” |
| D-pad lên/xuống nhiều lần | Focus luân chuyển giữa nút hợp lệ, không mất focus |
| Nhấn gamepad buttonSouth/Enter | Kích hoạt **đúng một** Button.clicked của nút được focus |
| Nhấn gamepad buttonEast/Escape | Menu đóng, Gameplay map trở lại, input nhân vật hợp lệ |
| Giữ Submit khi đóng menu | Không phát Jump/Attack ngoài ý muốn theo chính sách input gate |
| Pause khi `Time.timeScale = 0` | D-pad, Submit, Cancel và animation UI dùng unscaled time vẫn hoạt động |
| Disable/Destroy controller khi pause | Time scale và quyền điều khiển không bị kẹt; không có callback trùng |
| Chuyển tới MainMenu | Scene nằm trong bản build; thao tác vào scene theo đúng vòng đời |
| Quay lại scene nhiều lần | Không còn event handler cũ hoặc focus trỏ đến panel đã hủy |
| Dùng chuột rồi đổi sang gamepad | Focus/hover thể hiện nhất quán, không chọn nhầm nút |
| Đổi kích thước, tỉ lệ màn hình, TV | Nút không ra ngoài vùng hiển thị và chỉ báo focus đủ rõ |
| Tháo/cắm lại gamepad | Có phương án ghép lại thiết bị hoặc hiển thị hướng dẫn hợp lệ |

Dùng **Input Debugger** để kiểm tra control/gamepad thực sự phát tín hiệu, **UI Toolkit Debugger** (nếu phiên bản hỗ trợ runtime panel) để xem cây visual/focus, và **Profiler** khi nghi ngờ callback hoặc tái dựng UI gây tốn CPU/GC. Theo dõi frame time và khả năng nhận input trên build PC/console/mobile tương ứng, không chỉ Play Mode Editor.

**Khả năng tiếp cận:** nút đang focus phải có chỉ báo đủ tương phản, kích thước dễ đọc khi chơi trên TV, âm thanh xác nhận nếu phù hợp, và không yêu cầu người chơi phải sử dụng chuột để thoát menu. Với game dùng màn hình cảm ứng, cần thêm luồng pointer/touch, nhưng vẫn nên giữ cấu trúc action/menu state rõ ràng.

## 7. Bài thực hành: sửa pause menu bị kẹt focus

### 7.1. Bối cảnh

Một game Unity 3D có scene `Forest`, nhân vật dùng `PlayerInput` với hai map `Gameplay` và `UI`. Pause menu là một `UIDocument` chứa ba nút theo chiều dọc: **Tiếp tục**, **Cài đặt**, **Về menu**. Khi bấm gamepad Start, script chỉ hiện `pause-root` và đặt `Time.timeScale = 0`. Trong thử nghiệm, D-pad không chuyển nút; nhấn buttonSouth đôi khi làm nhân vật nhảy; khi menu đóng, nhân vật không di chuyển được. Phần Settings là trang con phải quay về Pause trước khi rời menu.

**Yêu cầu:**

1. Chỉ ra ba sai sót thiết kế tương ứng với ba hiện tượng trên, phân biệt input map với focus.
2. Viết thứ tự các bước đúng khi mở Pause từ Gameplay, và khi đóng Pause về Gameplay. Nêu vị trí cần gọi `Focus()`.
3. Đề xuất phương án D-pad Up/Down cho ba `Button` theo thứ tự, kể cả khi `Settings` có thể disabled.
4. Nếu Enter hoặc buttonSouth đang được giữ khi người chơi chọn “Tiếp tục”, làm sao tránh `Gameplay/Jump` được kích hoạt ngay khi đóng menu?
5. Vì sao `Cancel` ở Settings không nên gọi thẳng `ResumeGameplay()`?
6. Đề xuất ít nhất bốn test trên build đích, có xét scene unload, `Time.timeScale=0` và thay đổi từ chuột sang gamepad.

### 7.2. Tự đối chiếu

**Câu 1.** Hiện menu không đủ: cần **UI Navigate/Submit/Cancel** được kết nối đúng nguồn, `PlayerInput` chuyển sang `UI` hoặc gameplay được gate có chủ đích, và một nút **được focus**. ButtonSouth gây Jump vì gameplay vẫn nhận action hoặc lớp gate không chặn. Đóng menu không di chuyển vì chưa trả map `Gameplay` hoặc còn flag khóa input.

**Câu 2.** Mở: kiểm tra state → chuyển quyền input sang UI → hiện `VisualElement` → chờ phần tử được attach/layout sẵn sàng → `resumeButton.Focus()` → cho D-pad/Submit/Cancel điều khiển. Đóng: bỏ focus của menu → ẩn panel → chuyển về `Gameplay` → khôi phục time scale và bỏ đúng khóa mà menu sở hữu; nếu còn khóa cutscene, không tự mở nó.

**Câu 3.** Có thể dùng navigation graph hoặc danh sách nút focusable gồm Tiếp tục, Cài đặt, Về menu. Nếu Cài đặt disabled thì bỏ nó khi tính nút tiếp theo; D-pad Down từ Tiếp tục sẽ tới Về menu, không thử focus control disabled rồi coi như thao tác xong. Nếu xử lý `NavigationMoveEvent` thủ công, `PreventDefault()` để tránh di chuyển hai lần.

**Câu 4.** Dùng cơ chế input gate/consume hoặc chờ nút đang giữ được thả trước khi cho `Jump` nhận lệnh mới; một delay một frame không bảo đảm nút đã được thả. Kiểm tra lại behavior tương tác Press/initial state của phiên bản Input System trong dự án.

**Câu 5.** `Settings` là menu con. Cancel phải đưa về **Pause** và focus lại nút Cài đặt; Cancel ở Pause mới đóng menu để trả quyền cho gameplay. Có thể dùng stack `Pause → Settings` và quy tắc quay lại từng cấp.

**Câu 6.** Kiểm thử: mở Pause ở `Time.timeScale=0` vẫn di chuyển focus; nhấn Submit không gây Jump; giữ Submit khi resume không gây action gameplay ngoài ý muốn; unload scene lúc menu mở không giữ pause state; đổi chuột/gamepad vẫn có focus hợp lệ; disable nút Settings được bỏ qua; sau nhiều lần vào scene không đăng ký event trùng.

### 7.3. Tiêu chí hoàn thành

- Phân biệt được **action map**, **focus trong UI Toolkit** và **quyền nhập** của gameplay.
- Cấu hình được runtime `UIDocument`/UXML/USS cùng UI navigation cho gamepad theo phiên bản Unity đang dùng.
- Chủ động chọn focus ban đầu và chuyển focus đúng giữa các `Button`, không dựa vào hover của chuột.
- Khi đóng menu, khôi phục input gameplay, thời gian và focus mà không tạo double action.
- Quản lý đúng `OnEnable`/`OnDisable` và các callback UI; xử lý menu con, thiết bị khác nhau và scene unload.
- Kiểm thử được trên thiết bị đích với tay cầm thật, UI focus, pause và hiệu năng phù hợp.

**Kết quả cần đạt:** người học có thể thiết kế một pause menu bằng Unity UI Toolkit cho phép điều hướng, Submit và Cancel bằng tay cầm; biết đặt và chuyển focus giữa các điều khiển; phân tách map UI khỏi gameplay; trả quyền nhập cho nhân vật một cách an toàn khi đóng menu và xác minh không có input trùng, focus bị mất hoặc trạng thái pause bị kẹt.
