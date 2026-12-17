# Quản lý sự kiện, focus và điều hướng bằng bàn phím hoặc tay cầm trong Unity

> **Chương:** Giao diện người dùng  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, tích hợp hình ảnh, âm thanh, vật lý, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **EventSystem**, **Input Module**, **Selectable**, **Navigation** và `currentSelectedGameObject` trong UI Unity.
2. Cấu hình một menu **uGUI** điều khiển được bằng chuột, bàn phím và tay cầm; phân biệt đường Input System mới với Input Manager cũ.
3. Thiết kế luồng **Navigate → Select → Submit/Cancel**, tránh nhầm **hover**, **focus**, **click** và **nhập văn bản**.
4. Thiết lập **Automatic/Explicit Navigation**, xử lý nút bị khóa, danh sách động và focus khi mở/đóng panel.
5. Viết C# để chọn nút hợp lệ, khôi phục lựa chọn, nhận Cancel và hiển thị focus indicator mà không kích hoạt hành động hai lần.
6. Kiểm thử giao diện bằng keyboard/gamepad, chuyển giữa pointer và gamepad, tạm dừng game, text input, điều khiển nhiều người chơi và thiết bị đích.

## 1. Focus trong game UI nghĩa là gì?

Trong một game 3D có menu tạm dừng, người chơi dùng chuột có thể **di chuột lên** nút Continue rồi nhấn. Với tay cầm, người chơi không có con trỏ chuột chính: họ dùng **D-pad/analog stick** để chuyển **lựa chọn đang được focus**, sau đó nhấn nút Submit.

Trong hệ **Unity UI (uGUI)** dựa trên `Canvas` và `GameObject`, một EventSystem quản lý object đang được chọn:

```text
Keyboard / Gamepad / Mouse / Touch
                |
                v
         UI Input Module
                |
                v
           EventSystem
                |
        +-------+---------+-----------+
        |                 |           |
      Move              Submit       Cancel
        |                 |           |
   Selectable         Button /     ICancelHandler
   Navigation         custom UI    hoặc screen owner
        |
        v
  currentSelectedGameObject
        |
        v
  OnSelect / OnDeselect / visual feedback
```

**Ba trạng thái dễ bị nhầm:**

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Pointer hover** | Con trỏ đang nằm trên phần tử; nhận pointer enter/exit. | Chuột lướt trên Settings. |
| **Selected / UI focus** | `EventSystem.current.currentSelectedGameObject` trỏ tới phần tử UI. | Tay cầm đang chọn Continue. |
| **Activated / Submit** | Người chơi xác nhận hành động của phần tử. | Nhấn Enter hoặc nút A/Cross để mở Settings. |

**Focus không đồng nghĩa đã nhấn.** Một nút có viền sáng vì được chọn không được tự gọi hành động. Ngược lại, chuột có thể hover một nút trong khi EventSystem vẫn chọn nút khác; giao diện cần có quy tắc phản hồi khi người chơi đổi loại thiết bị đầu vào.

**Phạm vi bài này là uGUI.** Unity còn có **UI Toolkit** với `VisualElement` và cơ chế focus/event propagation riêng. Không sao chép máy móc `EventSystem.SetSelectedGameObject` hoặc `Selectable.navigation` sang UI Toolkit; khi dùng UI Toolkit phải theo tài liệu focus/navigation của hệ đó.

## 2. Những thành phần tạo nên điều hướng UI

| Thành phần | Trách nhiệm | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| **Canvas** | Chứa và vẽ giao diện uGUI. | Có Panel/Button/Text/TMP InputField phù hợp, thứ tự hiển thị đúng. |
| **Graphic Raycaster** | Cho EventSystem xác định phần tử Graphic nhận pointer. | Mouse/touch click hoạt động và không bị lớp UI vô hình chặn. |
| **EventSystem** | Điều phối đối tượng UI hiện được chọn và các sự kiện. | Có EventSystem hoạt động cho giao diện dùng chung. |
| **Input Module** | Chuyển input thành Move, Submit, Cancel, Pointer events. | Đúng module cho hệ input đang bật. |
| **Selectable** | Cơ sở cho Button, Toggle, Slider, Dropdown… | `Interactable` và `Navigation` được thiết lập hợp lý. |
| **Navigation** | Xác định lựa chọn tiếp theo theo hướng lên/xuống/trái/phải. | Không có đường dẫn sang nút ẩn hoặc nút bị vô hiệu. |
| **Event handlers** | Xử lý chọn/bỏ chọn, Submit, Cancel, pointer. | Không đăng ký trùng hoặc gọi cùng hành động hai lần. |

**Một lỗi phổ biến:** prefab Menu mang theo cả EventSystem. Khi chuyển scene hoặc instantiate nhiều menu, nhiều EventSystem có thể cùng hoạt động và tranh trạng thái selection. Với **single-player UI dùng chung**, thông thường dùng **một EventSystem hoạt động**, còn các Canvas/Panel là những màn hình được bật/tắt dưới hệ đó.

## 3. Cấu hình bàn phím và tay cầm

Unity có hai đường nhập liệu gặp nhiều trong dự án:

- **Input System package** với `InputSystemUIInputModule`: nên cân nhắc cho dự án mới dùng Input Actions, nhiều thiết bị và controller.
- **Input Manager cũ** với `StandaloneInputModule`: vẫn gặp ở dự án cũ; cấu hình trục và nút theo hệ cũ.

**Không bật hai module cùng tranh quyền điều khiển một EventSystem** chỉ vì cả hai đã được thêm vào GameObject. Chọn và cấu hình một hướng chính, đồng bộ với **Active Input Handling** và package của dự án. Khi đang di trú, kiểm thử tránh sự kiện được xử lý hai lần.

### 3.1. Input System UI Input Module

Với dự án dùng Input System:

1. Cài/kiểm tra gói **Input System** trong Package Manager, xem **Active Input Handling** trong Project Settings theo yêu cầu phiên bản Unity; khởi động lại Editor nếu Unity yêu cầu.
2. Tạo hoặc dùng **Input Actions Asset** có nhóm hành động dành cho UI, thường đặt tên `UI`.
3. Trên EventSystem, thêm **Input System UI Input Module**, liên kết các action cần thiết hoặc dùng chức năng gán default actions phù hợp phiên bản.
4. Cấu hình `Navigate/Move` là đầu vào Vector2, `Submit` và `Cancel` là button; cấu hình Pointer/Click/Scroll cho chuột và touch nếu game dùng.
5. Đảm bảo **UI actions đang enabled** khi menu được mở. Nếu dùng `PlayerInput` và đổi action map, phải kiểm tra liên kết UI Input Module; việc tắt toàn bộ UI map sẽ làm tay cầm không thể điều hướng.

Một bản đồ binding minh họa:

| Hành động UI | Keyboard | Gamepad | Ý nghĩa |
| --- | --- | --- | --- |
| **Navigate / Move (Vector2)** | Mũi tên hoặc WASD. | D-pad hoặc left stick. | Chuyển giữa Selectable. |
| **Submit (Button)** | Enter hoặc Space. | Nút mặt trước tương ứng **buttonSouth**. | Xác nhận lựa chọn hiện tại. |
| **Cancel (Button)** | Escape/Back. | **buttonEast** theo mapping thiết bị. | Quay về/đóng panel theo luật UI. |
| **Point (Vector2)** | Vị trí chuột. | Không bắt buộc với điều hướng focus. | Định vị pointer. |
| **Click (Button)** | Nút trái chuột. | Touch press nếu có binding phù hợp. | Kích hoạt qua pointer. |
| **Scroll (Vector2)** | Bánh xe chuột. | Theo thiết kế game. | Cuộn ScrollRect. |

**Tên nút vật lý hiển thị khác nhau giữa máy Xbox/PlayStation/Nintendo.** `buttonSouth` mô tả vị trí logic trong Input System, không phải lúc nào nên in chữ **A** lên HUD. Hiển thị glyph theo layout/thiết bị nếu game yêu cầu.

**Input System UI module không tự biết logic Pause của game.** Gameplay có thể có action `Pause` để **mở** menu; khi menu đã mở, `UI/Cancel` dùng để **đóng**. Nếu Escape được liên kết đồng thời với Pause và Cancel và hai action map vẫn kích hoạt cùng frame, menu có thể mở rồi đóng ngay hoặc đóng rồi mở lại. Cần thiết kế **quyền ưu tiên và action map** rõ ràng.

### 3.2. Input Manager cũ

Với `StandaloneInputModule`, các field `Horizontal Axis`, `Vertical Axis`, `Submit Button` và `Cancel Button` phải tương ứng cấu hình **Project Settings > Input Manager**. Ví dụ cũ thường dùng trục Horizontal/Vertical, Submit, Cancel, nhưng **không tự giả định tay cầm đã được bind đúng**. Phải thử trên tay cầm thực và Unity version của project.

Không chuyển project đang chạy ổn định từ hệ input cũ sang mới chỉ để sửa một menu nếu chi phí migration lớn hơn lợi ích; nhưng cũng không nên xây thêm UI mới dựa vào cách binding cũ mà không có kế hoạch điều khiển nhiều thiết bị.

### 3.3. Repeat khi giữ D-pad hoặc analog

Khi giữ hướng xuống, UI thường chuyển qua nhiều nút theo một **độ trễ ban đầu** và **nhịp lặp**. Module UI có các thiết lập tương ứng theo phiên bản (ví dụ Move Repeat Delay/Rate).

Nếu repeat quá nhanh, người chơi có thể bỏ qua nút; nếu quá chậm, menu dài gây khó chịu. D-pad thường là tín hiệu rời rạc; analog stick có deadzone và giá trị liên tục. **Đừng tự viết vòng gọi `Select()` trong `Update()`** cùng lúc module UI cũng đang gửi Move, vì sẽ gây nhảy lựa chọn gấp đôi.

## 4. Thiết kế sơ đồ điều hướng thay vì chỉ đặt nút đẹp

### 4.1. Năm chế độ Navigation cơ bản

Mỗi `Selectable` có thuộc tính **Navigation** (tên mode theo uGUI):

| Mode | Cách hoạt động | Khi dùng |
| --- | --- | --- |
| **None** | Không tự chuyển selection sang phần tử khác theo hướng. | Phần tử chỉ dùng pointer hoặc nhận focus do code điều phối. |
| **Horizontal** | Tìm phần tử theo trục ngang. | Các tab xếp hàng ngang. |
| **Vertical** | Tìm theo trục dọc. | Menu dọc đơn giản. |
| **Automatic** | Unity tìm Selectable lân cận dựa trên vị trí/hình học và điều kiện. | Bố cục đơn giản, ít thay đổi. |
| **Explicit** | Người tạo menu gán **Select On Up/Down/Left/Right**. | Menu bất đối xứng, nhiều cột, popup hoặc UI dùng tay cầm làm chính. |

**Chú ý:** `Horizontal` và `Vertical` là hai mode riêng. Với bảng nút dạng lưới, Automatic có thể hữu ích nhưng phải thử thực tế vì phần tử gần nhất theo hình học **không chắc là tuyến điều hướng mà game designer muốn**.

### 4.2. Ví dụ Pause Menu dọc

```text
     [ Continue ]       <- focus đầu tiên khi mở menu
          ^  |
          |  v
     [ Settings ]
          ^  |
          |  v
      [ Quit ]
```

Với **Explicit**:

| Nút | Select On Up | Select On Down | Submit |
| --- | --- | --- | --- |
| Continue | Quit (nếu chọn vòng lặp) | Settings | Quay lại game. |
| Settings | Continue | Quit | Mở bảng Settings. |
| Quit | Settings | Continue (nếu chọn vòng lặp) | Mở hộp xác nhận, **không thoát ngay** nếu game yêu cầu. |

**Vòng lặp** ở đầu/cuối menu là quyết định UX, không phải yêu cầu của Unity. Nếu menu không vòng lặp, hướng lên từ Continue có thể giữ nguyên Continue; hướng xuống từ Quit giữ nguyên Quit.

### 4.3. Các trạng thái làm đường điều hướng bị đứt

- Nút được đặt `interactable = false` nhưng vẫn nằm trong đường Explicit từ nút khác.
- Menu có nút nằm dưới `CanvasGroup.alpha = 0`: **vẫn có thể được chọn** nếu các cờ tương tác chưa tắt.
- `CanvasGroup.blocksRaycasts = false` giúp bỏ chặn **pointer**, nhưng **không phải** cách đầy đủ để vô hiệu điều hướng bàn phím/tay cầm. Cần xét `interactable` và panel active.
- Khi thay số nút, đường dẫn Explicit vẫn trỏ tới GameObject đã bị destroy hoặc ẩn.
- `ScrollRect` chứa 50 nút; Move đã chọn nút ở dưới nhưng viewport **không tự cuộn** để thấy lựa chọn đó.

**Quy tắc:** khi cấu trúc UI thay đổi, phải **tính lại danh sách Selectable hợp lệ, cập nhật Navigation và đảm bảo selected object còn hiển thị/tương tác được**.

## 5. Thứ tự sự kiện: Move, Select, Submit, Cancel

### 5.1. Dòng sự kiện của một Button

```text
Gamepad D-pad xuống
   -> Input Module phát Move
   -> Selectable Navigation tìm phần tử tiếp theo
   -> EventSystem đổi currentSelectedGameObject
   -> OnDeselect (nút cũ), OnSelect (nút mới)

Gamepad Submit
   -> Input Module phát Submit tới selected object
   -> Button xử lý Submit
   -> Button.onClick (nếu button có thể tương tác)

Mouse click
   -> Pointer down/up/click theo UI raycast
   -> Button xử lý click
   -> Button.onClick

Gamepad Cancel
   -> Input Module phát Cancel tới selected object
   -> ICancelHandler trên object hoặc ancestor phù hợp
   -> màn hình quyết định Close/Back
```

Đối với **Button**, hành động gameplay nên đi qua **một đường `Button.onClick`** (Inspector hoặc đăng ký listener). Button vốn xử lý Submit bằng đường sự kiện của nó. Nếu code vừa đăng ký `button.onClick` vừa tự gọi cùng hành động trong `ISubmitHandler.OnSubmit`, người chơi tay cầm có thể bị **kích hoạt hai lần**.

### 5.2. Các interface sự kiện uGUI thường dùng

| Interface | Sự kiện | Cách dùng hợp lý |
| --- | --- | --- |
| `ISelectHandler` | `OnSelect(BaseEventData)` | Hiển thị viền focus, phát âm thanh đổi lựa chọn có giới hạn. |
| `IDeselectHandler` | `OnDeselect(BaseEventData)` | Tắt viền focus cũ hoặc bỏ highlight chuyên biệt. |
| `IMoveHandler` | `OnMove(AxisEventData)` | Dành cho control đặc thù cần xử lý hướng; Button/Selectable đã có logic mặc định. |
| `ISubmitHandler` | `OnSubmit(BaseEventData)` | Custom control cần xác nhận; **không nhân đôi** Button.onClick. |
| `ICancelHandler` | `OnCancel(BaseEventData)` | Back/Close theo ngữ cảnh màn hình. |
| `IPointerEnterHandler` / `IPointerExitHandler` | Pointer hover | Phản hồi chuột/touch-hover phù hợp. |
| `IPointerClickHandler` | Pointer click | Custom control; Button đã xử lý click. |

EventSystem có thể gửi một số sự kiện theo **chuỗi GameObject cha/con** theo cơ chế `ExecuteEvents`; điều kiện để `Cancel` được nhận là **đối tượng selection/đường xử lý đang hợp lệ**. Nếu không có phần tử được chọn, đừng mặc định parent Panel sẽ tự nhận Cancel.

**Không nhầm UnityEvent và interface:** `Button.onClick` là UnityEvent của Button; `OnSelect`/`OnCancel` là callback qua EventSystem. Có thể dùng `EventTrigger` trong Editor, nhưng với logic ổn định cần biết rõ ai sở hữu sự kiện để tránh đăng ký nhiều tầng khó kiểm soát.

## 6. Focus phải được quản lý theo vòng đời màn hình

Một menu hoạt động tốt thường có **quy tắc focus** như sau:

1. **Mở màn hình**: kích hoạt panel, chọn một phần tử **đang visible và interactable**.
2. **Điều hướng**: hướng lên/xuống/trái/phải chỉ đi tới phần tử hợp lệ, có phản hồi rõ.
3. **Chuyển panel**: ghi nhận focus của panel cũ nếu cần, chọn focus mặc định của panel mới.
4. **Đóng panel**: bỏ focus của phần tử sắp bị ẩn; khôi phục lựa chọn cũ **nếu nó vẫn hợp lệ** hoặc chọn fallback.
5. **Thay đổi dữ liệu động**: nếu mục đang chọn bị xóa/vô hiệu, chuyển tới lựa chọn lân cận còn hoạt động.

### 6.1. Vì sao OnEnable chọn nút đôi khi không ổn?

UI có thể vừa được bật, các nút con vừa được tạo từ prefab, Layout Group chưa cập nhật hoặc các component khác cũng đang chọn một object. Nếu gọi `SetSelectedGameObject` quá sớm, selection dễ bị **ghi đè trong cùng lượt mở** hoặc trỏ tới phần tử không hợp lệ.

Với menu thông thường, có thể **defer một frame** sau khi panel active để chọn phần tử đầu tiên. Đây là chiến thuật thuận tiện, **không phải bảo đảm tuyệt đối** với UI được tạo bất đồng bộ lâu hơn một frame. Nếu load dynamic list bằng async/addressables, hãy chờ chính xác **tín hiệu danh sách sẵn sàng** trước khi chọn.

### 6.2. Focus và tạm dừng Time.timeScale

Khi `Time.timeScale = 0`, physics/timer dựa vào scaled time tạm dừng, nhưng UI input vẫn cần hoạt động. Hệ UI EventSystem thường tiếp tục nhận sự kiện trong vòng cập nhật tương ứng; những animation chuyển panel chạy dựa trên **scaled time** có thể bị đứng. Với hiệu ứng menu khi pause, dùng **unscaled time** cho các animation/tween cần chạy.

**Không nên để một component focus âm thầm sở hữu luôn quy tắc pause game.** Game/Pause State manager có thể chịu trách nhiệm `Time.timeScale`, audio snapshot, gameplay action map; UI Focus manager chỉ điều phối selection. Điều đó tránh lỗi mở lại gameplay khi còn một modal dialog khác.

## 7. Dựng Pause Menu bằng uGUI

Hierarchy gợi ý:

```text
Scene
├── EventSystem
│   └── InputSystemUIInputModule (hoặc StandaloneInputModule)
├── UIManager                (MenuFocusController)
└── Canvas
    ├── HUD
    └── PausePanel           (mặc định inactive)
        ├── Title
        ├── ContinueButton   (Button + UIFocusIndicator)
        ├── SettingsButton   (Button + UIFocusIndicator)
        ├── QuitButton       (Button + UIFocusIndicator)
        └── BackHint
        [MenuCancelReceiver gắn trên PausePanel]
```

Thực hiện:

1. Tạo Canvas và panel `PausePanel`; khi vừa vào game, panel nên **inactive**.
2. Tạo ba Button, chọn `Navigation = Explicit`; nối đường lên/xuống đúng sơ đồ phần 4, hoặc dùng **Vertical** cho menu đơn giản.
3. Đảm bảo mỗi Button có `Interactable = true`, không bị CanvasGroup vô hiệu hóa hoặc panel cha đang ẩn khi cần chọn.
4. Tạo EventSystem với đúng UI Input Module và gán Input Actions `Navigate/Submit/Cancel`.
5. Gán hành động cho **Button.onClick**: Continue gọi hàm đóng Pause, Settings mở màn hình mới, Quit mở confirm dialog.
6. Thêm controller focus (phần 8) vào `UIManager` **nằm ngoài** `PausePanel`. Khi tắt panel, script điều phối vẫn còn hoạt động.
7. Thử mở menu bằng keyboard trước; sau đó rút chuột ra và thử **chỉ dùng gamepad** để tìm nút, nhấn Submit, đóng bằng Cancel.

**Thiết kế đặc biệt cho Settings:** khi vào Settings, nếu có nút Back, focus cần vào một control hợp lệ ở Settings; khi trở về Pause, nên khôi phục **SettingsButton** nếu nó còn tương tác. Đây là điều phối **screen stack**, không phải một nút Return chỉ đơn giản `SetActive(false)` cả Canvas.

## 8. C# quản lý selection khi mở và đóng panel

Tạo file **`MenuFocusController.cs`**, gắn lên `UIManager`. Đây là ví dụ cho **một Pause Panel** trong single-player; một hệ UI nhiều màn hình nên mở rộng thành screen stack nhưng vẫn giữ nguyên nguyên tắc lưu/phục hồi selection.

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public sealed class MenuFocusController : MonoBehaviour
{
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private Selectable preferredSelection;

    private GameObject previousSelection;
    private Coroutine selectRoutine;

    public bool IsOpen { get; private set; }

    public void Open()
    {
        if (IsOpen || pausePanel == null)
            return;

        EventSystem events = EventSystem.current;
        previousSelection =
            events != null ? events.currentSelectedGameObject : null;

        pausePanel.SetActive(true);
        IsOpen = true;

        if (selectRoutine != null)
            StopCoroutine(selectRoutine);

        selectRoutine = StartCoroutine(SelectWhenReady());
    }

    private IEnumerator SelectWhenReady()
    {
        // Nhường UI một frame để các phần tử vừa bật
        // được khởi tạo/đăng ký trước khi cấp focus.
        yield return null;
        selectRoutine = null;

        if (!IsOpen || pausePanel == null
            || !pausePanel.activeInHierarchy)
            yield break;

        Selectable target = preferredSelection;
        if (target == null
            || !target.IsActive()
            || !target.IsInteractable())
        {
            target = null;
            Selectable[] choices =
                pausePanel.GetComponentsInChildren<Selectable>(false);

            foreach (Selectable option in choices)
            {
                if (option != null
                    && option.IsActive()
                    && option.IsInteractable())
                {
                    target = option;
                    break;
                }
            }
        }

        EventSystem events = EventSystem.current;
        if (events == null || target == null)
        {
            Debug.LogWarning(
                "Menu không có EventSystem hoặc nút hợp lệ.", this);
            yield break;
        }

        // Bỏ selection cũ trước khi chọn mới giúp
        // UI cập nhật OnDeselect/OnSelect rõ ràng.
        events.SetSelectedGameObject(null);
        events.SetSelectedGameObject(target.gameObject);
    }

    public void Close()
    {
        if (!IsOpen)
            return;

        IsOpen = false;

        if (selectRoutine != null)
        {
            StopCoroutine(selectRoutine);
            selectRoutine = null;
        }

        EventSystem events = EventSystem.current;
        if (events != null && pausePanel != null)
        {
            GameObject selected = events.currentSelectedGameObject;
            if (selected != null
                && selected.transform.IsChildOf(pausePanel.transform))
                events.SetSelectedGameObject(null);
        }

        if (pausePanel != null)
            pausePanel.SetActive(false);

        // Chỉ khôi phục khi control cũ còn hợp lệ.
        if (events != null && previousSelection != null
            && previousSelection.activeInHierarchy)
        {
            Selectable candidate =
                previousSelection.GetComponent<Selectable>();

            if (candidate != null
                && candidate.IsActive()
                && candidate.IsInteractable())
            {
                events.SetSelectedGameObject(previousSelection);
            }
        }

        previousSelection = null;
    }

    private void OnDisable()
    {
        if (selectRoutine != null)
        {
            StopCoroutine(selectRoutine);
            selectRoutine = null;
        }
    }
}
```

### 8.1. Cách nối với gameplay

Hệ game/pause input gọi `MenuFocusController.Open()` khi người chơi muốn mở menu. **ContinueButton.onClick** trong Inspector gọi `MenuFocusController.Close()`. Không cần thêm script bắt phím Enter trên Button: khi focus ở Continue, UI Input Module chuyển Submit tới Button, Button tự thực hiện `onClick`.

Ví dụ này **không tự chỉnh Time.timeScale, Cursor.lockState hoặc action maps**: chúng thuộc game state/input owner. Khi game unpause, state owner cập nhật gameplay và controller tập trung vào UI selection. Nếu không có HUD Button đã chọn trước lúc mở, `previousSelection` có thể là null; lúc Close, focus null là hợp lệ.

### 8.2. Vì sao cần fallback?

Nếu `preferredSelection` bị vô hiệu do Save chưa có, hoặc màn Settings vừa cập nhật danh sách, việc gán focus vào một nút không tương tác khiến gamepad dường như “chết”. `SelectWhenReady` duyệt Selectable đang hoạt động để tìm nút đầu tiên hợp lệ.

**Giới hạn:** phương thức này chỉ kiểm tra `IsActive/IsInteractable`. Nó không tự biết một control đang **nằm ngoài viewport ScrollRect**, bị UI khác phủ lên hay `CanvasGroup.alpha = 0` trong một thiết kế không chuẩn. Với menu phức tạp, nên có thêm metadata hiển thị/hợp lệ của screen owner.

## 9. Nhận Cancel qua EventSystem, không kiểm tra Escape trong mọi nút

Tạo file **`MenuCancelReceiver.cs`**, gắn lên GameObject `PausePanel` (parent của các Button):

```csharp
using UnityEngine;
using UnityEngine.EventSystems;

public sealed class MenuCancelReceiver :
    MonoBehaviour, ICancelHandler
{
    [SerializeField] private MenuFocusController menu;

    public void OnCancel(BaseEventData eventData)
    {
        if (menu == null || !menu.IsOpen)
            return;

        menu.Close();
        eventData.Use();
    }
}
```

Với uGUI thông dụng, Cancel được gửi tới **đối tượng đang được chọn** và có thể đi lên ancestor có handler phù hợp. Khi một Button con không xử lý Cancel, `MenuCancelReceiver` trên parent có thể nhận và đóng menu.

**Hai điều kiện phải thử thực tế:**

1. Menu cần có **một selected object hợp lệ**. Nếu `currentSelectedGameObject = null`, không được mặc định Cancel sẽ tới PausePanel.
2. Một control con đặc biệt (ví dụ dropdown hoặc input field) có thể **tự xử lý Cancel** để thoát trạng thái của nó; parent không nhất thiết nên đóng cả menu ngay.

Nếu UI có nhiều **modal dialogs** (Pause → Settings → Confirm Quit), Cancel nên được screen stack xử lý theo thứ tự **modal trên cùng → màn con → màn cha**, không gọi Close Pause từ mọi panel. Đồng thời xử lý việc Gameplay Pause và UI Cancel có binding trùng nhau để tránh mở/đóng cùng lượt.

### 9.1. Vì sao không tự thêm OnSubmit cho Continue?

`Button` đã có cơ chế Submit. Nếu thêm component `ISubmitHandler` vào cùng object và trong đó gọi `Continue()`, trong khi `Button.onClick` cũng gọi `Continue()`, sẽ có nguy cơ **hai nơi cùng xử lý một xác nhận**. Cách ổn định: **đăng ký hành động một lần qua Button.onClick**, còn những handler custom chỉ phục vụ control không có hành vi submit tích hợp.

## 10. Tạo focus indicator và phản hồi thống nhất

Button có **Transition** như Color Tint, Sprite Swap hoặc Animation để hiển thị Normal/Highlighted/Pressed/Selected/Disabled. Với tay cầm, **Selected** phải đủ rõ khi **không có chuột**.

Một cách bổ sung là đặt một GameObject con `FocusRing` (Image viền ngoài nút) và bật/tắt theo selection. Tạo **`UIFocusIndicator.cs`**:

```csharp
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

[RequireComponent(typeof(Selectable))]
public sealed class UIFocusIndicator : MonoBehaviour,
    ISelectHandler, IDeselectHandler
{
    [SerializeField] private GameObject focusRing;

    public void OnSelect(BaseEventData eventData)
    {
        if (focusRing != null)
            focusRing.SetActive(true);
    }

    public void OnDeselect(BaseEventData eventData)
    {
        if (focusRing != null)
            focusRing.SetActive(false);
    }

    private void OnEnable()
    {
        // Đảm bảo khi object được tái sử dụng,
        // viền phản ánh đúng selection thực.
        EventSystem events = EventSystem.current;
        bool selected = events != null
            && events.currentSelectedGameObject == gameObject;

        if (focusRing != null)
            focusRing.SetActive(selected);
    }

    private void OnDisable()
    {
        if (focusRing != null)
            focusRing.SetActive(false);
    }
}
```

**Cách dùng:** mỗi Button có một Image viền con (không cần Raycast Target), kéo vào `focusRing`. Mở menu bằng gamepad và xem viền di chuyển đúng. Nếu Ring Image tự chặn pointer, bỏ chọn **Raycast Target** để không tạo một lớp nhận click không chủ đích.

Đối với khả năng tiếp cận, đừng dùng **chỉ đổi màu** để biểu diễn focus. Có thể kết hợp viền, thay độ dày/kích thước, label hoặc âm thanh điều hướng. Nếu có sound feedback, phát khi **selection thực sự đổi**, không phát liên tục trong `Update()`.

### 10.1. Hover và Selected đồng thời

Một nút có thể ở trạng thái **Hovered** bởi pointer trong khi một nút khác đang **Selected** bằng gamepad. Khi người dùng chuyển từ chuột sang gamepad:

- Có thể hiển thị cả hover và focus, nhưng phải rõ cái nào sẽ nhận **Submit**.
- Hoặc UI manager xác định **thiết bị đang hoạt động gần nhất** và giảm phản hồi hover khi đang điều khiển bằng gamepad.
- Không tự gọi hành động khi pointer chỉ đi qua; lựa chọn và kích hoạt là hai bước riêng.

Đối với gamepad không có pointer, focus indicator phải vẫn hoạt động độc lập với hover.

## 11. Menu động: bật/tắt nút cần nối lại Navigation

Ví dụ màn chọn màn chơi tải dữ liệu từ save: có thể có 12 nút, nhưng các màn chưa mở khóa phải bị disable hoặc ẩn. Nếu Explicit Navigation vẫn dẫn tới một nút không thể tương tác, D-pad có thể **bị kẹt** ở nút trước đó.

Tạo file **`VerticalMenuNavigation.cs`**. Đây là bản dành cho **một cột nút**; với menu lưới, thiết kế đồ thị trái/phải/lên/xuống riêng.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public sealed class VerticalMenuNavigation : MonoBehaviour
{
    [SerializeField] private Selectable[] orderedItems;
    [SerializeField] private bool wrapAround = true;

    [ContextMenu("Rebuild Vertical Navigation")]
    public void Rebuild()
    {
        var valid = new List<Selectable>();

        foreach (Selectable item in orderedItems)
        {
            if (item != null && item.IsActive()
                && item.IsInteractable())
                valid.Add(item);
        }

        for (int i = 0; i < valid.Count; i++)
        {
            Selectable item = valid[i];
            Navigation nav = item.navigation;
            nav.mode = Navigation.Mode.Explicit;

            int up = i - 1;
            int down = i + 1;

            if (wrapAround && valid.Count > 1)
            {
                if (up < 0) up = valid.Count - 1;
                if (down >= valid.Count) down = 0;
            }

            nav.selectOnUp = up >= 0 && up < valid.Count
                ? valid[up] : null;
            nav.selectOnDown = down >= 0 && down < valid.Count
                ? valid[down] : null;
            nav.selectOnLeft = null;
            nav.selectOnRight = null;

            item.navigation = nav;
        }
    }
}
```

**Cách dùng:** gán danh sách Button/Selectable theo thứ tự từ trên xuống dưới; gọi `Rebuild()` **sau khi** cập nhật `interactable`, instantiate/destroy nút hoặc thay danh sách. Không gọi Rebuild mỗi frame nếu menu ít thay đổi.

**Một giới hạn phải xử lý ở hệ lớn:** `Rebuild` không tự đổi `currentSelectedGameObject`. Nếu người chơi đang chọn nút vừa bị khóa, screen owner cần chọn **một phần tử trong `valid`** hoặc fallback của màn hình; không để selection bám vào object disabled. Với `ScrollRect`, còn phải cuộn viewport để nút được chọn **hiển thị thật sự**, không chỉ có đường Navigation hợp lệ.

## 12. Text input, modal và các control đặc biệt

### 12.1. TMP_InputField không hoạt động như Button đơn giản

Khi người chơi nhập tên nhân vật bằng `TMP_InputField`:

- **Selection** của input field và **caret/editing focus** có thể có logic riêng.
- Enter/Submit có thể kết thúc chỉnh sửa hoặc xuống dòng theo cấu hình field, **không nhất thiết nên mở scene** như Submit trên Button.
- Shortcut gameplay như `WASD`, `Space`, `Escape` có thể trùng với nội dung đang nhập hoặc action của UI.
- Gamepad có thể cần **bàn phím ảo của nền tảng**; không tự giả định mọi thiết bị có physical keyboard.

Khi nhập văn bản, hãy ưu tiên cơ chế focus/editing của TMP và **chặn những shortcut gameplay không phù hợp**. Khi thoát input field, khôi phục selection về control hợp lệ trong form (ví dụ nút Save/Back), thay vì ép luôn về nút đầu của menu Pause.

### 12.2. Dropdown, Slider và ScrollRect

| Control | Hành vi focus cần thử |
| --- | --- |
| **Toggle** | Submit thay trạng thái; indicator vẫn chỉ ra đang chọn Toggle. |
| **Slider** | Trái/phải thường chỉnh giá trị; nếu Navigation Explicit nối trái/phải sang nút khác, có thể xung đột thao tác Slider. |
| **Dropdown** | Submit mở danh sách; Cancel có thể đóng dropdown trước khi đóng cả màn hình. |
| **ScrollRect** | Selection có thể chuyển tới nút khuất dưới viewport; cần auto-scroll theo nút được chọn. |
| **TMP_InputField** | Focus để nhập/chỉnh sửa, xử lý Enter/Escape và bàn phím ảo phù hợp. |

**Ưu tiên nhiệm vụ hiện tại của control.** Trong một Settings screen, khi Slider đang được chọn, trái/phải nên thay volume theo UX đã định; không bắt nó nhảy qua cột khác trong lúc người dùng muốn chỉnh.

### 12.3. Modal trên cùng có quyền nhận Cancel trước

Giả sử người chơi ở Pause → Settings → Confirm Reset. Cancel một lần nên **đóng Confirm Reset**, không đóng cả Pause. Tạo một quy tắc screen stack:

```text
Pause
  -> Settings
       -> Confirm Reset (modal trên cùng)

Cancel #1: đóng Confirm Reset, focus về nút Reset.
Cancel #2: đóng Settings, focus về SettingsButton.
Cancel #3: đóng Pause, quay lại game.
```

Hệ mẫu `MenuCancelReceiver` chỉ minh họa **một panel**. Khi nhiều màn hình chồng nhau, đưa quyền Cancel về **một screen stack owner**, có thể dùng event routing tới panel hiện tại; đừng đăng ký Escape ở từng menu rồi để chúng cùng đóng trong một frame.

## 13. Đa người chơi, cảm ứng và accessibility

### 13.1. Local multiplayer không dùng chung selection một cách vô ý

Trong single-player UI, một EventSystem chung là đủ cho nhiều màn hình. Với **local multiplayer mỗi người có màn hình riêng** (split-screen), hai tay cầm có thể cần selection **độc lập**. Unity Input System có `MultiplayerEventSystem` và thiết lập `PlayerInput`/UI module tương ứng theo phiên bản, giúp khoanh vùng UI thuộc người chơi nào.

**Không thêm một EventSystem bình thường cho mỗi prefab Player** và mong mỗi người tự có focus riêng. Với multiplayer, thiết kế đúng **device pairing, player root, UI Input Module và giới hạn vùng UI**, test hai tay cầm cùng lúc. Điều khiển shared lobby hay menu tạm dừng toàn game có thể lại cần **một UI owner chung**; chọn theo yêu cầu sản phẩm.

### 13.2. Touch và pointer

Trên Android, người dùng thường chạm trực tiếp Button; không phải lúc nào cần selected focus nổi bật như tay cầm. Tuy nhiên nếu game hỗ trợ tay cầm Bluetooth hoặc bàn phím ngoài, **menu vẫn phải điều hướng được** khi không có touch.

Đảm bảo Graphic Raycaster, input bindings cho touch/pointer, UI scale/Canvas Scaler và vùng nhấn đủ lớn theo thiết kế. **Pointer hover** trên màn cảm ứng không tương đương trạng thái focus bền vững; không phụ thuộc `OnPointerEnter` để mở đường điều hướng bằng gamepad.

### 13.3. Gợi ý accessibility

- Viền focus có độ tương phản tốt, không chỉ dựa vào sắc đỏ/xanh.
- Thứ tự điều hướng phản ánh **thứ tự đọc và thứ tự sử dụng**.
- Không đặt control thiết yếu ngoài màn hình mà không có tự cuộn/cách tìm.
- Có thể tùy chỉnh key bindings nếu phạm vi game cho phép.
- Âm thanh/hiệu ứng khi chọn không gây spam do D-pad repeat.
- Hỗ trợ trạng thái **Disabled** dễ hiểu; hiển thị lý do không thể kích hoạt, không để người dùng tưởng input hỏng.
- Những thao tác nguy hiểm như Quit/Delete Save nên có bước xác nhận phù hợp.

## 14. Kiểm thử chức năng và hiệu năng

### 14.1. Ma trận kiểm thử

| Kịch bản | Thao tác | Tiêu chí đạt |
| --- | --- | --- |
| **Mở menu bằng keyboard** | Gameplay Pause → mở PausePanel. | Continue được chọn và có viền rõ, không tự kích hoạt. |
| **Điều hướng keyboard** | ↑/↓, Enter, Escape. | Đúng đồ thị nút, mỗi Enter một hành động, Cancel đóng đúng lớp. |
| **Gamepad D-pad** | Chỉ dùng D-pad + buttonSouth/buttonEast. | Có thể hoàn thành menu mà không cần chuột. |
| **Gamepad analog** | Giữ stick, nhả stick, rung nhẹ quanh deadzone. | Repeat vừa phải, không nhảy nhiều nút bất ngờ. |
| **Nút disabled** | Khóa Settings rồi điều hướng. | Không mắc kẹt ở Settings; selection chuyển tới control hợp lệ. |
| **Chuyển mouse → gamepad** | Hover Quit, rồi D-pad chọn Continue. | Focus rõ, Submit tác động nút đang selected. |
| **Thay panel** | Pause → Settings → Back. | Trở về SettingsButton nếu vẫn hợp lệ. |
| **Modal Cancel** | Mở Confirm Quit rồi nhấn Escape/B. | Đóng modal trên cùng, không thoát game. |
| **Input field** | Gõ tên, Enter/Escape, chuyển sang Save. | Không kích hoạt shortcut gameplay sai lúc đang nhập. |
| **Pause time scale = 0** | Dùng gamepad khi gameplay đã pause. | UI vẫn xử lý, chuyển panel/animation dùng đúng time source. |
| **ScrollRect dài** | Chọn item 30 bằng D-pad. | Item được focus và nằm trong vùng nhìn thấy. |
| **Scene reload** | Đổi scene rồi trở lại menu. | Không có EventSystem trùng, focus có thể khởi tạo lại. |
| **Android + tay cầm Bluetooth** | Điều khiển menu trên thiết bị đích. | Binding/glyph và navigation đúng; touch vẫn dùng được. |
| **Hai người chơi** | Hai controller thao tác hai panel (nếu có). | Selection không điều khiển nhầm UI người khác. |

### 14.2. Kiểm tra hiệu năng

Một menu đơn giản ít khi là bottleneck chính, nhưng UI có thể tốn CPU/GPU khi:

- Instantiate/destroy hàng trăm phần tử mỗi frame hoặc đăng ký listener liên tục.
- Layout Group và Content Size Fitter bị đánh dấu dirty thường xuyên.
- Canvas rất lớn bị **rebuild** chỉ vì một giá trị HUD nhỏ đổi liên tục.
- Nhiều Image trong suốt chồng nhau gây overdraw.
- Script focus gọi `FindObjectOfType`/`GetComponentsInChildren`/`Debug.Log` mỗi `Update()`.
- Animation transition và audio/particle trang trí làm tăng chi phí khi đang pause.

Dùng **Profiler**, UI Profiler/Canvas metrics theo phiên bản, Frame Debugger và player build để đánh giá. Không chốt UX chỉ dựa trên FPS: một menu chạy 120 FPS nhưng gamepad không chọn được nút vẫn là **lỗi chức năng nghiêm trọng**.

## 15. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Bàn phím/giữ D-pad không chọn được nút | Thiếu EventSystem/module hoặc UI Navigate action disabled. | Kiểm tra EventSystem, Input Module, action asset, enabled maps. |
| Chuột click được nhưng gamepad không | Chưa gán selection đầu hoặc Submit/Navigate binding sai. | Chọn first Button khi mở, test Submit và Move bindings. |
| Nhấn Enter gọi hành động hai lần | Button.onClick và handler Submit/custom listener cùng gọi. | Chỉ để một owner xử lý hành động; kiểm tra duplicate listeners. |
| Escape mở rồi đóng menu ngay | Pause và Cancel cùng nghe một phím trong cùng frame. | Gate gameplay actions hoặc chuyển UI/gameplay input context rõ. |
| Focus rơi vào nút vô hình | CanvasGroup alpha 0 nhưng vẫn interactable, panel chưa deactivate. | Sửa trạng thái tương tác/selection theo screen. |
| Nút disabled làm D-pad bị kẹt | Explicit Navigation vẫn trỏ vào nút không tương tác. | Rebuild graph, chọn fallback hợp lệ. |
| Mở menu không có viền focus | Selected null, focus quá sớm hoặc ring chưa gán. | Defer focus, kiểm tra `currentSelectedGameObject` và indicator. |
| Focus bị nhảy khi mở | Hai script cùng SetSelectedGameObject hoặc layout/dynamic list thay đổi sau khi chọn. | Một screen owner quản lý focus, chọn sau khi content ready. |
| Cancel không được nhận ở Panel | Không có selected object hoặc control con tự xử lý Cancel. | Kiểm tra event route, selected target và modal priority. |
| Scroll menu đến nút khuất mà không nhìn thấy | Navigation đổi selected nhưng không scroll viewport. | Auto-scroll để RectTransform được chọn nằm trong vùng nhìn. |
| D-pad điều chỉnh Slider sai | Explicit navigation bắt luôn Left/Right thay vì để Slider nhận Move. | Phân định trục điều chỉnh value và trục đổi control. |
| Text InputField bị mất ký tự/đóng menu | Shortcut gameplay được xử lý khi đang nhập. | Chặn action gameplay, tách editing/Cancel đúng mức. |
| Đổi scene làm UI mất/chập input | EventSystem duplicate hoặc UI module tham chiếu action asset cũ. | Quy hoạch persistent EventSystem và làm sạch scene lifecycle. |
| Hover một nút nhưng Submit kích hoạt nút khác | Hover và selected là hai trạng thái khác nhau. | Chỉ báo rõ selected; chọn logic đồng bộ pointer/gamepad nếu cần. |
| Button click trên touch không nhận | Raycast Target/GraphicRaycaster hoặc lớp trong suốt chặn. | Kiểm tra Canvas Raycaster, blocksRaycasts, sort order và pointer actions. |
| Gamepad không điều khiển UI ở Android build | Binding/paired device/quality/active action map sai. | Log thiết bị và UI action state, thử trên player build. |

## 16. Bài thực hành: Pause, Settings và Confirm Quit

**Bối cảnh giả định:** Game Unity 3D `ArenaDemo` có HUD và ba màn hình UI:

- **PausePanel:** Continue, Settings, Quit.
- **SettingsPanel:** Music Volume (Slider), Sound (Toggle), Back.
- **ConfirmQuitPanel:** Confirm, Cancel.

Game dùng **uGUI**, Input System package với `InputSystemUIInputModule`, hỗ trợ **keyboard + gamepad** trên PC và **touch + gamepad Bluetooth** trên Android. Khi vào Pause, gameplay dừng bằng state manager; UI vẫn nhận input. PausePanel mặc định inactive. Player dùng **một tay cầm**, không yêu cầu local multiplayer ở bài thực hành chính.

**Các quy tắc UX:**

1. Khi mở Pause, focus **Continue**.
2. ↑/↓ di chuyển theo thứ tự Continue → Settings → Quit; bài thực hành chọn **wrap-around** ở hai đầu.
3. Submit trên Settings mở SettingsPanel và focus **Music Volume**; hướng trái/phải điều chỉnh Slider, xuống chuyển sang Sound, Back.
4. Cancel ở Settings quay về Pause và focus **SettingsButton**.
5. Submit Quit mở ConfirmQuitPanel, focus **Cancel** để tránh xác nhận thoát ngoài ý muốn. Cancel ở ConfirmQuit chỉ đóng popup và quay lại QuitButton.
6. Nếu Settings bị khóa (`interactable=false`), điều hướng từ Continue tới Quit mà không mắc kẹt.
7. Khi Pause mở, gameplay action gây bắn/nhảy không được phát sinh ngoài ý muốn do cùng nút Submit.

### Yêu cầu

1. Vẽ **Hierarchy Canvas/EventSystem/UIManager** và cho biết component nào nên sở hữu Cancel, focus, gameplay pause và Button.onClick.
2. Viết bảng **Navigate/Submit/Cancel** cho keyboard và gamepad; nêu rủi ro khi Escape vừa mở Pause vừa làm Cancel.
3. Thiết kế đồ thị **Explicit Navigation** khi Settings hoạt động; xác định đường đi sau khi Settings bị khóa.
4. Giải thích vì sao chọn `currentSelectedGameObject` **không đồng nghĩa** gọi `Button.onClick`; vì sao không nên tự gọi hành động trong cả Button.onClick lẫn ISubmitHandler.
5. Dựa trên `MenuFocusController`, mô tả cách mở/đóng và khôi phục selection khi chuyển Pause → Settings → ConfirmQuit và quay về theo Cancel.
6. Với `CanvasGroup.alpha = 0` nhưng `interactable = true`, nút có thể còn được điều hướng không? Thay đổi cờ/trạng thái gì để panel thực sự không nhận điều hướng và pointer?
7. Đề xuất **tám test** gồm keyboard, gamepad, disabled button, input field/slider, chuyển pointer↔gamepad, modal Cancel, pause timescale, Android build và không trùng EventSystem.

### Gợi ý tự đối chiếu

- EventSystem + Input System UI Input Module xử lý Navigate/Submit/Cancel; Button tự kích hoạt `onClick` khi Submit hợp lệ. **Screen owner** giữ stack; game state manager quản lý pause/time scale, không đặt tất cả vào mỗi Button.
- Với menu dọc có wrap, Continue ↓ Settings ↓ Quit ↓ Continue; khi Settings disabled, đồ thị cần được **rebuild** thành Continue ↔ Quit. Nếu selected đang là Settings, screen owner chuyển sang phần tử hợp lệ.
- `CanvasGroup.alpha=0` chỉ làm panel trong suốt; muốn vô hiệu tương tác cần xét `interactable=false`, `blocksRaycasts=false`, selected object và cách active của panel. Khi màn không dùng nữa, có thể `SetActive(false)` theo lifecycle.
- Cancel theo stack: đóng **ConfirmQuit**, rồi **Settings**, cuối cùng mới **Pause**. Khi đóng ConfirmQuit, focus về QuitButton; khi đóng Settings, focus về SettingsButton.
- `Time.timeScale=0` không được làm UI Input Module hoặc menu animation unscaled bị ngừng; gameplay actions phải được gate.
- Test đạt khi cả keyboard/gamepad có thể hoàn thành menu **không dùng chuột**, mỗi Submit chỉ kích hoạt một lần, focus luôn hợp lệ và không còn double input sau scene reload.

## 17. Checklist trước khi phát hành giao diện dùng tay cầm

- [ ] Có EventSystem/Input Module đúng với Input System hoặc Input Manager của dự án, không tranh nhau xử lý cùng UI.
- [ ] UI actions Navigate, Submit, Cancel được bind và **enabled** khi menu mở.
- [ ] Menu mới mở luôn có một lựa chọn đầu hợp lệ; nếu content async, chọn **sau khi sẵn sàng**.
- [ ] Focus indicator nổi bật, không chỉ dựa vào hover hoặc màu.
- [ ] Selectable Navigation có thứ tự đúng; Explicit graph được kiểm tra ở đầu/cuối, nhiều cột và nút disabled.
- [ ] Khi panel ẩn, disabled hoặc chuyển screen, selection cũ được xóa/khôi phục hợp lý.
- [ ] Một hành động Button chỉ có **một owner**, không tự gọi trùng với Submit mặc định.
- [ ] Cancel được xử lý theo **modal/screen stack**, không mở/đóng nhiều panel trong cùng frame.
- [ ] Input field, Slider, Dropdown và ScrollRect được kiểm tra bằng gamepad, không chỉ Button.
- [ ] Layout động và danh sách dài cập nhật navigation/auto-scroll; selection không trỏ vào object đã destroy.
- [ ] Mouse hover, touch press và gamepad selected không gây phản hồi gây hiểu nhầm.
- [ ] Gameplay Pause/Jump/Fire và UI Submit/Cancel có quy tắc quyền ưu tiên rõ.
- [ ] Nếu có local multiplayer, device pairing và vùng UI của từng người dùng đúng cấu hình.
- [ ] Đã thử trên PC keyboard/gamepad và Android touch/Bluetooth gamepad nếu là platform phát hành.
- [ ] Đã kiểm tra Canvas rebuild, EventSystem lifecycle, memory/CPU/UI overdraw trên player build.

**Ghi nhớ:** Trong uGUI, **EventSystem** giữ phần tử được chọn, **Input Module** chuyển input thành Move/Submit/Cancel, **Navigation** quyết định đi đâu, còn **Button.onClick** mới thực hiện hành động. Giao diện bàn phím/tay cầm đáng tin cần focus rõ khi mở màn, đường đi không mắc nút disabled, Cancel theo cấp màn hình và không xử lý Submit hai lần. Thử bằng **tay cầm thật và player build** là phần bắt buộc của kiểm chứng, không chỉ kéo chuột trong Unity Editor.

## Tài liệu tham khảo chính thức

- [Unity Manual — Event System](https://docs.unity3d.com/Manual/EventSystem.html): hệ thống sự kiện của uGUI, Input Module và Raycaster.
- [Unity Scripting API — EventSystem](https://docs.unity3d.com/ScriptReference/EventSystems.EventSystem.html): `currentSelectedGameObject` và `SetSelectedGameObject`.
- [Unity Scripting API — Selectable](https://docs.unity3d.com/ScriptReference/UI.Selectable.html): tương tác, Navigation và trạng thái selection.
- [Unity Scripting API — Navigation](https://docs.unity3d.com/ScriptReference/UI.Navigation.html): các chế độ Automatic, Vertical, Horizontal, Explicit.
- [Unity Scripting API — Button.onClick](https://docs.unity3d.com/ScriptReference/UI.Button-onClick.html): một nơi đăng ký hành động nút.
- [Unity Scripting API — ISelectHandler](https://docs.unity3d.com/ScriptReference/EventSystems.ISelectHandler.html): sự kiện được chọn.
- [Unity Scripting API — ICancelHandler](https://docs.unity3d.com/ScriptReference/EventSystems.ICancelHandler.html): sự kiện quay lại/hủy.
- [Unity Input System — UI Support](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/UISupport.html): `InputSystemUIInputModule`, action bindings và hỗ trợ UI.
- [Unity Input System — Multiplayer UI](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/UISupport.html#multiplayer-uis): các lưu ý MultiPlayerEventSystem/PlayerInput theo package.
- [Unity Manual — Canvas Group](https://docs.unity3d.com/Manual/class-CanvasGroup.html): alpha, interactable và blocksRaycasts.
- [Unity TextMesh Pro — TMP Input Field](https://docs.unity3d.com/Packages/com.unity.textmeshpro@3.0/manual/script-TMP_InputField.html): editing focus và input field.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): hiệu năng CPU/GPU/UI trong player build.

> Tên field của Input System UI Input Module, cấu hình action maps và hành vi một số control có thể thay đổi theo Unity Editor/Input System package. Khi áp dụng vào dự án thật, tra **tài liệu đúng phiên bản Editor/package**, kiểm thử với keyboard/gamepad/touch đang hỗ trợ và đánh giá trong player build trên thiết bị mục tiêu.
