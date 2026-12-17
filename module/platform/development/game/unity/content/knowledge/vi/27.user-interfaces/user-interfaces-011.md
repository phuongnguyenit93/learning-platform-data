# Kiểm thử trạng thái mở đóng, chuyển màn và nhiều loại nhập liệu

Một giao diện Unity có thể hoạt động đúng khi người chơi bấm chuột nhưng thất bại với gamepad: mở Settings không có nút nào được chọn, bấm Back hai lần đóng cả menu, hoặc nhấn xác nhận liên tiếp khiến hai Scene được tải đồng thời. Khi Pause làm `Time.timeScale = 0`, hiệu ứng đóng hộp thoại cũng có thể đứng yên nếu dùng sai đồng hồ. Đây là những lỗi **trạng thái và luồng nhập liệu**, không chỉ là lỗi bố cục UI.

Bài thuộc chương **Giao diện người dùng** của **GAME_UNITY**, phục vụ phát triển và phát hành trò chơi bằng Unity: tổ chức Scene, GameObject và Prefab, viết C#/MonoBehaviour, phối hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là thiết kế **hợp đồng kiểm thử** cho một UI có mở/đóng, điều hướng qua nhiều màn, modal và nhiều loại nhập liệu; sau đó hiện thực một ví dụ **uGUI** có thể thử bằng chuột, bàn phím, gamepad và touch.

**Phạm vi:** code của bài dùng `UnityEngine.UI`, `EventSystem` và `CanvasGroup` (uGUI). **UI Toolkit** có hệ VisualElement/Panel và cơ chế focus khác; mục kiểm thử áp dụng được về tư duy, nhưng **không sao chép nguyên các MonoBehaviour/uGUI API** sang UI Toolkit.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **đã hiển thị**, **được phép nhận input**, **đang có focus** và **đang chuyển trạng thái**.
- Đặt quy tắc cho các trạng thái **Closed → Opening → Open → Closing** và thao tác bị gọi lặp giữa transition.
- Kiểm thử một **navigation stack**: Home → Settings → Confirm, Back từng lớp và đóng menu ở lớp gốc.
- Khóa click/submit xuống màn phía sau **modal**, kể cả vùng nền mờ ngoài nút hộp thoại.
- Sử dụng `CanvasGroup.alpha`, `interactable`, `blocksRaycasts` và `EventSystem.currentSelectedGameObject` đúng phạm vi.
- Thiết lập `InputSystemUIInputModule` hoặc `StandaloneInputModule` phù hợp **Active Input Handling**, không trộn logic UI với gameplay input.
- Kiểm thử **chuột, phím Tab/arrow/Enter/Escape, gamepad D-pad/stick/A/B và touch** trên thiết bị hỗ trợ.
- Dùng `Time.unscaledDeltaTime` để chuyển màn khi `timeScale = 0` và xác định điểm cần trả lại focus.
- Viết **Play Mode tests** cho thứ tự màn, khóa tương tác modal và Cancel; phân biệt test logic với test nhập liệu thật.
- Lập ma trận kiểm thử giao diện trên nhiều tỷ lệ khung hình, trạng thái ứng dụng, ngôn ngữ và thiết bị đích.

## 2. Mô hình trạng thái: hiển thị không đồng nghĩa tương tác

Một màn hình UI nên có hai trục thông tin:

1. **Vòng đời chuyển trạng thái:** Closed, Opening, Open, Closing.
2. **Vai trò trong stack:** đang trên cùng, nằm dưới modal, đã ẩn để nhường chỗ cho màn khác.

| Trạng thái | Hiển thị | Nhận click/submit | Nhận lệnh điều hướng mới |
| --- | --- | --- | --- |
| **Closed** | Không hiện và không raycast. | Không. | Có thể nhận lệnh Open từ hệ điều phối. |
| **Opening** | Đang fade in. | **Không**, tránh bấm nút chưa hoàn tất hiển thị. | Theo demo: từ chối lệnh lặp cho đến khi xong. |
| **Open** | Hiện đầy đủ. | Chỉ màn **top** có quyền tương tác. | Có thể Push/Back theo luật. |
| **Closing** | Đang fade out. | **Không**, tránh gửi hành động hai lần. | Theo demo: tạm từ chối lệnh mới. |

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Opening: Open
    Opening --> Open: Animation hoàn tất
    Open --> Closing: Back / Close
    Closing --> Closed: Animation hoàn tất
    Open --> Open: Input không đổi trạng thái
```

**Chính sách của ví dụ:** không xếp hàng vô hạn các lệnh khi transition; những lời gọi Push/Back/ReplaceRoot trong thời gian fade **bị bỏ qua**. Đây là một chính sách có thể kiểm thử được. Một game có yêu cầu khác có thể thay bằng “lệnh mới nhất thắng” hoặc queue một lệnh, nhưng phải định nghĩa cách hủy tween cũ, reset focus và tránh áp dụng callback muộn.

### 2.1. Bất biến cần giữ

- **Tối đa một màn hình top có `CanvasGroup.interactable = true`** tại một thời điểm.
- Modal có thể giữ màn phía sau **còn hiển thị** nhưng màn phía sau **không nhận input**.
- Mọi màn đã Closed phải **không block raycasts**, kể cả khi alpha bằng 0.
- Trong Opening/Closing, focus không còn trỏ tới Button của màn vừa ẩn.
- Back từ modal quay về đúng màn trước đó, không tự nhảy về Home.
- Một Cancel/Submit hay click không được tạo **hai lần** cùng một hành động gameplay.
- Sau khi đóng menu, gameplay được trả lại input theo quy tắc Pause/Mode riêng, không để UI âm thầm giữ focus.

**Ba thuộc tính CanvasGroup không thay thế nhau:** `alpha = 0` chỉ làm UI trong suốt; nó **không tự vô hiệu hóa raycast**. `blocksRaycasts = false` bỏ chặn raycast của GraphicRaycaster trong group, nhưng không có nghĩa đã tắt mọi nguồn input từ bàn phím. `interactable = false` ngăn các Selectable tương tác theo quy tắc uGUI; muốn đảm bảo menu thật sự đóng cần **đồng bộ cả ba và trạng thái GameObject**.

## 3. Phân biệt “chuyển màn UI” với “chuyển Scene”

| Thao tác | Thay đổi gì? | Kiểm thử trọng tâm |
| --- | --- | --- |
| **Open Home** | Hiển thị menu gốc. | Focus đầu tiên, mở một lần, không click xuyên. |
| **Push Settings** | Ẩn Home và hiện Settings. | Stack depth, phục hồi Home khi Back. |
| **Push Confirm modal** | Hiện hộp thoại trên Settings; Settings vẫn nhìn thấy nhưng bị khóa. | Nền mờ bắt click, không bấm được nút phía sau. |
| **Back** | Bỏ màn top rồi hiển thị màn trước; nếu top là root thì đóng UI. | LIFO, focus khôi phục, không đóng hai lớp một lúc. |
| **ReplaceRoot Pause** | Thay stack bằng màn Pause. | Không giữ modal cũ, hoạt ảnh dùng thời gian unscaled. |
| **LoadSceneAsync** | Thực sự chuyển dữ liệu Scene và vòng đời GameObject. | Chặn double load, loading state, EventSystem/Canvas ownership và thất bại tải. |

Đừng gọi `SceneManager.LoadScene` mỗi lần mở một tab nhỏ nếu không có lý do. Màn Settings thường là một panel/UIScreen trong cùng Scene UI, còn chuyển từ Main Menu sang Level có thể là thao tác tải Scene thật, cần **trạng thái Loading và một yêu cầu chuyển Scene duy nhất**.

```mermaid
flowchart LR
    H["Home (root)"]
    S["Settings (full screen)"]
    M["Confirm (modal overlay)"]
    P["Pause (root khác)"]
    C["Closed / Gameplay"]
    H -->|"OpenSettings"| S
    S -->|"OpenConfirm"| M
    M -->|"Back"| S
    S -->|"Back"| H
    H -->|"Back"| C
    C -->|"OpenPause"| P
    P -->|"Resume + Close"| C
```

**Pause không do Canvas tự điều khiển.** `Time.timeScale`, khóa gameplay input, AudioMixer snapshot và trạng thái game nên được sở hữu bởi **Pause/GameState coordinator**. UI router chịu trách nhiệm màn hình và focus; khi đóng Pause, coordinator phải **Resume** thật, không chỉ tắt Canvas.

## 4. Các nguồn input và hệ EventSystem

Trong uGUI, các Button, Slider, Toggle, ScrollRect và input field nhận sự kiện qua **EventSystem + Input Module**. Cấu hình module phải phù hợp hệ nhập liệu dự án:

| Dự án | Component UI thường dùng | Nơi kiểm tra |
| --- | --- | --- |
| **Legacy Input Manager** | `EventSystem` + `StandaloneInputModule`. | **Project Settings > Player > Active Input Handling**. |
| **Input System package** | `EventSystem` + `InputSystemUIInputModule`. | **Package Manager > Input System** và Input Actions của module. |
| **Cả hai** | Vẫn cần chủ động chọn đường UI event, tránh module/binding trùng tạo sự kiện không mong muốn. | Inspector EventSystem, modules active và từng Input Action. |
| **UI Toolkit runtime** | Dùng hệ Panel/Focus của UI Toolkit; ở các bản Unity mới có input backend khác và có thể phối hợp EventSystem khi đồng thời dùng uGUI. | Panel Settings, runtime input backend, phiên bản Editor. |

Ví dụ với **InputSystemUIInputModule**, Input Actions UI thường có:

| Action | Thiết bị ví dụ | Sự kiện UI |
| --- | --- | --- |
| **Point** | Mouse position, touch position. | Vị trí pointer. |
| **Left Click** | Mouse left button, touch press. | Pointer down/up/click. |
| **Scroll Wheel** | Mouse wheel hoặc thiết bị tương ứng. | Cuộn ScrollRect. |
| **Move** | Keyboard arrow, gamepad D-pad/stick. | `IMoveHandler` để đổi selected UI. |
| **Submit** | Enter/Space, gamepad buttonSouth (A/Cross tùy tay cầm). | `ISubmitHandler`, ví dụ nhấn Button đang chọn. |
| **Cancel** | Escape/Back, gamepad buttonEast (B/Circle tùy tay cầm). | `ICancelHandler` trên đối tượng đang nhận sự kiện. |

**Điểm cần kiểm:** Actions phải **được gán đúng trên InputSystemUIInputModule và enabled**; chỉ cài package không bảo đảm Move/Submit/Cancel đã có binding. Khi dùng Input System mới, giữ **một EventSystem/module quản lý đúng UI đang hoạt động**, trừ trường hợp **multiplayer local split-screen** có thiết kế sử dụng `MultiplayerEventSystem` riêng.

### 4.1. Input không phải luôn là “click”

- **Pointer** (chuột/touch): nhấn một vị trí cụ thể, yêu cầu raycast đúng Graphic và lớp Canvas.
- **Keyboard/gamepad navigation**: chọn một `Selectable`, đổi focus bằng Move rồi kích hoạt bằng Submit; **không cần con trỏ chuột**.
- **Cancel/Back**: mang ý nghĩa điều hướng, có thể cần ưu tiên đóng modal hoặc hủy thao tác đang nhập thay vì đóng tất cả menu.
- **Touch multi-touch**: nhiều pointer ID và các gesture khác nhau; kéo ScrollRect, vuốt camera và chạm Button cần luật ưu tiên.
- **Đổi thiết bị giữa phiên**: người chơi vừa click chuột, sau đó cầm gamepad; nếu selected UI bị xóa, cần cơ chế phục hồi focus.

**Không dùng `Input.GetMouseButtonDown` riêng cho từng Button** để giả lập mọi thiết bị. Button vốn đã nhận sự kiện từ EventSystem; code điều phối UI chỉ nên xử lý **hành động semantic** như `OpenSettings`, `Back`, `ConfirmDelete`. Logic gameplay cần biết khi nào đang ở UI mode để không đồng thời bắn súng hoặc mở inventory vì cùng một nút.

## 5. Dựng Scene kiểm thử uGUI

### 5.1. Cấu trúc Hierarchy

Tạo Scene `UIStateLab` với cấu trúc:

```text
UIStateLab
├── Canvas                         (Screen Space - Overlay)
│   ├── HomeScreen                 (CanvasGroup, UIScreenView)
│   │   ├── SettingsButton         (Button, UISelectedCancel)
│   │   └── CloseButton            (Button, UISelectedCancel)
│   ├── SettingsScreen             (CanvasGroup, UIScreenView)
│   │   ├── VolumeSlider           (Slider, UISelectedCancel)
│   │   ├── ConfirmButton          (Button, UISelectedCancel)
│   │   └── BackButton             (Button, UISelectedCancel)
│   ├── PauseScreen                (CanvasGroup, UIScreenView)
│   │   ├── ResumeButton           (Button, UISelectedCancel)
│   │   └── SettingsButton         (Button, UISelectedCancel)
│   └── ConfirmScreen              (CanvasGroup, UIScreenView)
│       ├── DimBackground          (Image, Raycast Target = true)
│       ├── YesButton              (Button, UISelectedCancel)
│       └── NoButton               (Button, UISelectedCancel)
├── UIFlowRouter                   (UIFlowRouter)
└── EventSystem                    (EventSystem + một UI Input Module)
```

Tên GameObject trên được dùng cho Play Mode test ở mục 11. Đặt **các UIScreenView ở cùng cấp bên dưới Canvas**, không lồng ConfirmScreen dưới SettingsScreen nếu muốn modal hoạt động độc lập khi stack chuyển root.

### 5.2. Cấu hình Canvas và màn hình

1. Canvas dùng **GraphicRaycaster**; Canvas Scaler = **Scale With Screen Size**, ví dụ Reference Resolution **1920 × 1080** và Match tùy thiết kế.
2. Bốn Screen là RectTransform kéo giãn bốn cạnh Canvas (**anchors stretch**), mỗi Screen có `CanvasGroup` và script `UIScreenView`.
3. Đặt **Home/Settings/Pause** có Image nền và Button/Slider thích hợp; gán **Preferred Selection** là Button đầu tiên cần nhận focus gamepad.
4. Đặt **ConfirmScreen** là màn **Modal = true** với Image dim phủ kín Canvas (**Raycast Target = true**) phía dưới hộp thoại. Confirm phải có thứ tự vẽ **trên** các Screen còn lại.
5. Trên EventSystem, chọn đúng UI Input Module. Với gamepad, kiểm `Selectable.Navigation` (Automatic hoặc Explicit) để không nhảy focus ra nút ẩn.
6. Để `UIFlowRouter` ở một GameObject **không bị tắt** cùng Screen; kéo tham chiếu bốn màn vào Inspector, bật `Open Home At Start`.
7. Gán Button.onClick bằng Inspector: SettingsButton → `OpenSettings()`; ConfirmButton → `OpenConfirm()`; Back/No → `Back()`; CloseButton → `Back()`; nút Pause tương ứng `OpenPause()` hoặc coordinator gameplay.

**Quan trọng:** đừng tự set `CanvasGroup.alpha=0` bằng tay rồi để `blocksRaycasts=true`. Code khởi tạo sẽ đồng bộ các trạng thái. Trong modal, **nền mờ Image phải raycast được**, nếu không click chỗ trống có thể đi xuyên qua UI tới gameplay, dù các Button phía dưới bị khóa.

### 5.3. Kiểm thử giao diện ở các độ phân giải

Mở **Game view**, thử 16:9, 16:10, 4:3, 21:9 và một tỷ lệ dọc. Các điểm cần nhìn:

- Anchor của nút Back có bị ra ngoài màn hoặc đè lên phần cắt camera/notch không?
- Text localization có bị tràn nút, mất nhãn hoặc che focus outline không?
- Modal có phủ **toàn bộ vùng tương tác** của Canvas, kể cả letterbox hoặc safe area?
- Slider/nút có kích thước chạm đủ dùng trên màn hình nhỏ? Font có còn đọc được?
- Focus highlight có nhìn thấy khi dùng gamepad ở chế độ màu/độ tương phản khác nhau?

**Canvas Scaler không tự xử lý safe area của notch/home indicator.** Nếu game chạy trên điện thoại có vùng an toàn, cần một layout container sử dụng `Screen.safeArea`/thiết kế phù hợp và **thử trên thiết bị**.

## 6. Code 1 — `UIScreenView.cs`: trạng thái nhìn thấy và tương tác

Tạo `Assets/Scripts/UI/UIScreenView.cs`:

```csharp
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(CanvasGroup))]
public sealed class UIScreenView : MonoBehaviour
{
    [SerializeField] private bool modal;
    [SerializeField] private Selectable preferredSelection;

    private CanvasGroup group;

    public bool IsModal => modal;

    public GameObject PreferredSelection =>
        preferredSelection != null
            ? preferredSelection.gameObject
            : null;

    private CanvasGroup Group
    {
        get
        {
            if (group == null)
                group = GetComponent<CanvasGroup>();
            return group;
        }
    }

    public float Opacity
    {
        get => Group.alpha;
        set => Group.alpha = Mathf.Clamp01(value);
    }

    public void SetInteractive(bool enabled)
    {
        Group.interactable = enabled;
        Group.blocksRaycasts = enabled;
    }

    public void ShowForTransition()
    {
        gameObject.SetActive(true);
        Opacity = 0f;
        SetInteractive(false);
    }

    public void HideImmediate()
    {
        SetInteractive(false);
        Opacity = 0f;
        gameObject.SetActive(false);
    }
}
```

**Hợp đồng:** `UIScreenView` không quyết định màn nào được mở, không kiểm Input Device, cũng không phát Scene load. Nó chỉ biết một **CanvasGroup** và một phần tử focus ưu tiên. Việc `ShowForTransition` vẫn `SetInteractive(false)` có chủ đích: tránh input lọt vào lúc panel vừa hiện được một phần.

Trong Inspector, tick **Modal** **chỉ** cho `ConfirmScreen`. Màn còn lại là **fullscreen**. Gán đúng `Preferred Selection`; một màn không có nút/tương tác có thể để trống, nhưng cần thiết kế Cancel riêng nếu muốn đóng bằng gamepad khi không có selected object.

## 7. Code 2 — `UIFlowRouter.cs`: chuyển màn, modal và focus

Router dùng stack dạng **Last In, First Out**. Khi mở Settings, Home bị ẩn; khi mở Confirm modal, Settings **vẫn hiển thị nhưng không tương tác**. Mỗi transition khóa input và fade bằng `Time.unscaledDeltaTime`, nên vẫn chạy khi gameplay pause.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public sealed class UIFlowRouter : MonoBehaviour
{
    [Header("Root screens")]
    [SerializeField] private UIScreenView home;
    [SerializeField] private UIScreenView pause;

    [Header("Screens on navigation stack")]
    [SerializeField] private UIScreenView settings;
    [SerializeField] private UIScreenView confirm;

    [Header("Transition")]
    [SerializeField, Min(0f)] private float fadeSeconds = 0.18f;
    [SerializeField] private bool openHomeAtStart = true;

    private readonly List<UIScreenView> stack =
        new List<UIScreenView>();

    private readonly Dictionary<UIScreenView, GameObject> savedFocus =
        new Dictionary<UIScreenView, GameObject>();

    private bool transitioning;

    public bool IsTransitioning => transitioning;
    public int Depth => stack.Count;

    private UIScreenView Top =>
        stack.Count > 0 ? stack[stack.Count - 1] : null;

    public string TopScreenName =>
        Top != null ? Top.name : "(closed)";

    private void Awake()
    {
        // Mỗi Screen View nằm dưới Canvas, router nằm ở GameObject riêng.
        var unique = new HashSet<UIScreenView>();
        foreach (UIScreenView view in AllScreens())
        {
            if (view != null && unique.Add(view))
                view.HideImmediate();
        }
    }

    private IEnumerable<UIScreenView> AllScreens()
    {
        yield return home;
        yield return settings;
        yield return pause;
        yield return confirm;
    }

    private void Start()
    {
        if (openHomeAtStart)
            OpenHome();
    }

    // Các method void để Button.onClick gán qua Inspector.
    public void OpenHome() => ReplaceRoot(home);
    public void OpenPause() => ReplaceRoot(pause);
    public void OpenSettings() => Push(settings);
    public void OpenConfirm() => Push(confirm);

    private void ReplaceRoot(UIScreenView next)
    {
        if (transitioning || next == null)
            return;

        if (stack.Count == 1 && Top == next)
            return;

        UIScreenView previous = Top;

        // Nếu còn các màn dưới modal, đóng ngay những màn đó.
        foreach (UIScreenView view in stack)
        {
            if (view != null && view != previous)
                view.HideImmediate();
        }

        stack.Clear();
        savedFocus.Clear();
        stack.Add(next);

        StartCoroutine(AnimateChange(
            previous == next ? null : previous,
            next, openingModal: false, closingModal: false));
    }

    private void Push(UIScreenView next)
    {
        if (transitioning || next == null ||
            stack.Count == 0 || stack.Contains(next))
            return;

        UIScreenView previous = Top;
        RememberFocus(previous);
        stack.Add(next);

        StartCoroutine(AnimateChange(
            previous, next,
            openingModal: next.IsModal,
            closingModal: false));
    }

    public void Back()
    {
        if (transitioning || stack.Count == 0)
            return;

        UIScreenView previous = Top;
        stack.RemoveAt(stack.Count - 1);
        UIScreenView next = Top;

        StartCoroutine(AnimateChange(
            previous, next,
            openingModal: false,
            closingModal: previous.IsModal && next != null));
    }

    private IEnumerator AnimateChange(
        UIScreenView previous,
        UIScreenView next,
        bool openingModal,
        bool closingModal)
    {
        transitioning = true;

        if (previous != null)
            previous.SetInteractive(false);

        if (EventSystem.current != null)
            EventSystem.current.SetSelectedGameObject(null);

        if (openingModal)
        {
            // Màn phía sau vẫn được vẽ nhưng không thể click.
            next.ShowForTransition();
            yield return Fade(next, 0f, 1f);
        }
        else
        {
            if (previous != null)
            {
                yield return Fade(
                    previous, previous.Opacity, 0f);
                previous.HideImmediate();
            }

            if (next != null && !closingModal)
            {
                next.ShowForTransition();
                yield return Fade(next, 0f, 1f);
            }
            // Khi đóng modal, màn dưới vốn vẫn đang hiển thị.
        }

        if (next != null)
        {
            next.Opacity = 1f;
            next.SetInteractive(true);
        }

        transitioning = false;
        RestoreFocus(next);
    }

    private IEnumerator Fade(
        UIScreenView view, float from, float to)
    {
        view.Opacity = from;

        if (fadeSeconds <= 0f)
        {
            view.Opacity = to;
            yield break;
        }

        float elapsed = 0f;
        while (elapsed < fadeSeconds)
        {
            elapsed += Time.unscaledDeltaTime;
            float t = Mathf.Clamp01(elapsed / fadeSeconds);
            view.Opacity = Mathf.Lerp(from, to, t);
            yield return null;
        }

        view.Opacity = to;
    }

    private void RememberFocus(UIScreenView view)
    {
        if (view == null || EventSystem.current == null)
            return;

        GameObject selected =
            EventSystem.current.currentSelectedGameObject;

        if (selected != null &&
            selected.transform.IsChildOf(view.transform))
        {
            savedFocus[view] = selected;
        }
    }

    private void RestoreFocus(UIScreenView view)
    {
        if (view == null || EventSystem.current == null)
            return;

        GameObject target =
            savedFocus.TryGetValue(view, out GameObject prior)
                ? prior : view.PreferredSelection;

        if (!CanSelect(target))
            target = view.PreferredSelection;

        if (!CanSelect(target))
            return;

        EventSystem.current.SetSelectedGameObject(null);
        EventSystem.current.SetSelectedGameObject(target);
    }

    private static bool CanSelect(GameObject candidate)
    {
        if (candidate == null || !candidate.activeInHierarchy)
            return false;

        Selectable selectable =
            candidate.GetComponent<Selectable>();

        return selectable != null &&
               selectable.IsActive() &&
               selectable.IsInteractable();
    }
}
```

### 7.1. Vì sao mã này khóa tương tác đúng lúc?

- **Open màn fullscreen:** màn trước ngừng nhận input → fade out → disable → màn mới fade in → được tương tác → khôi phục focus.
- **Push modal:** màn trước vẫn nhìn thấy nhưng `interactable=false` và `blocksRaycasts=false`; modal fade in, được cấp focus và nhận click. `DimBackground` thuộc modal phải là Graphic raycast target để không click xuyên ra gameplay.
- **Back từ modal:** modal fade out → disable; màn dưới vốn đang hiển thị được khôi phục tương tác và focus.
- **Back từ Settings:** Settings fade out → disable; Home fade in rồi lấy lại Button đã chọn trước đó nếu còn hợp lệ.
- **Back ở root:** stack trống, màn cũ đóng; EventSystem selection được clear để gameplay không giữ nút ẩn.
- **Bấm lặp khi đang chuyển:** các method kiểm `transitioning` và không nhận thêm lệnh. Không tạo thêm Coroutine cạnh tranh cùng CanvasGroup.

**Giới hạn:** demo không có queue lệnh, không hỗ trợ nhiều modal độc lập xếp chồng trên nhiều Canvas và không tự bật/tắt gameplay input hay `Time.timeScale`. Nếu một Scene unload hoặc router GameObject bị disable giữa fade, Coroutine có thể dừng giữa chừng; hệ quản lý Scene cần dừng input, kết thúc/huỷ transition theo chính sách trước khi hủy owner.

### 7.2. Trường hợp focus bị xóa giữa một màn

`InputSystemUIInputModule` có thể xóa selection khi click vào nền trống (tùy **Deselect On Background Click**). Router trong demo khôi phục focus **khi mở/chuyển màn**, không tự phát hiện người chơi vừa chuyển từ chuột sang gamepad **trong cùng một màn không đổi**. Sản phẩm có thể:

1. Không xóa selection khi click nền nếu thiết kế ưu tiên gamepad.
2. Khi nguồn nhập đổi sang navigation và selection rỗng, chọn lại **Preferred Selection** của màn đang mở.
3. Tránh tự cưỡng ép focus mỗi frame, vì hành vi đó gây khó chịu cho pointer và input field.

## 8. Code 3 — `UISelectedCancel.cs`: Escape/B theo đúng màn

Input System UI Module gửi **Cancel** đến **đối tượng đang selected** qua `ICancelHandler`. Để demo hoạt động ổn định khi focus là Button/Slider, ta gắn một component nhỏ **trực tiếp trên từng Selectable** cần phản hồi Cancel. **Không giả định mọi Cancel tự bubble lên Screen root**.

```csharp
using UnityEngine;
using UnityEngine.EventSystems;

public sealed class UISelectedCancel : MonoBehaviour, ICancelHandler
{
    [SerializeField] private UIFlowRouter router;

    public void OnCancel(BaseEventData eventData)
    {
        if (router == null || router.IsTransitioning)
            return;

        router.Back();
        eventData.Use();
    }
}
```

Thêm Component này lên **SettingsButton, BackButton, NoButton, YesButton, VolumeSlider** và những Selectable khác mà bấm Cancel nên quay về màn trước. Gán router trong Inspector. Với **InputField/TMP_InputField**, Escape đôi khi cần **hủy thao tác nhập/IME** trước thay vì đóng cả màn; không gắn cùng luật Back một cách máy móc.

Kết nối actions:

- **Keyboard Escape** và **gamepad buttonEast** → action **UI/Cancel** trên `InputSystemUIInputModule`.
- **Keyboard Enter/Space** và **gamepad buttonSouth** → **UI/Submit**.
- **Arrow/D-pad/stick** → **UI/Move**.
- **Pointer/touch press** → **UI/Point + Click**.

Nếu game chạy Legacy Input Manager, `StandaloneInputModule` có **Submit/Cancel Button** dựa trên input axis/button cũ; xác minh binding thay vì tưởng Input System Actions áp dụng tự động.

**Android Back hoặc nút điều hướng riêng của platform:** kiểm binding và hành vi theo đúng thiết bị. Không mặc định mọi nút Back phần cứng luôn được Unity ánh xạ về Escape. Đồng thời đừng đăng ký **hai callback khác nhau** cho cùng Cancel (ví dụ InputAction performed gọi Back và `ICancelHandler` cũng Back), vì có thể làm menu bị pop hai lớp.

## 9. Thực hành từng bước: kiểm thử stack và modal

Trước khi chạy, kiểm **EventSystem** và **Preferred Selection** đã được gán, các Buttons có callback đúng. Mở **Game view** ở 1920 × 1080, nhấn Play rồi thực hiện các bước:

| Bước | Thao tác | Kết quả phải thấy |
| --- | --- | --- |
| 1 | Play, chờ fade đầu tiên. | `HomeScreen` Open, depth 1, một Button đang selected. |
| 2 | Click Settings hoặc chọn bằng gamepad rồi Submit. | Home fade out, `SettingsScreen` fade in, depth 2. |
| 3 | Bấm Confirm trong Settings. | `ConfirmScreen` xuất hiện **trên** Settings, depth 3, Settings không nhận input. |
| 4 | Click vào vùng tối không có Button. | Không kích hoạt Button phía sau, không gửi gameplay click. |
| 5 | Bấm B/Escape hoặc No. | Confirm đóng, Settings vẫn mở, focus trở lại Selectable hợp lệ. |
| 6 | Bấm B/Escape lần nữa. | Settings đóng, Home mở, depth 1. |
| 7 | Bấm B/Escape ở Home. | Home đóng, depth 0, các Screen không block raycasts. |
| 8 | Gọi OpenPause từ gameplay/test button. | Pause mở làm **root riêng**, không giữ Settings/Confirm cũ. |
| 9 | Trong lúc `Time.timeScale = 0`, mở/đóng Settings. | Fade vẫn hoàn tất nhờ `unscaledDeltaTime`. |
| 10 | Khi fade, nhấn Submit/Back liên tục. | Không có double push/pop, không còn Screen vừa ẩn nhận focus. |

**Đối với thao tác Resume:** trong game thật, nút Resume cần gọi phương thức của **Pause coordinator** để khôi phục `Time.timeScale` và gameplay Input Actions, sau đó đóng UI root Pause qua router. Demo chỉ quản lý UI; **gọi `Back()` trên PauseScreen không tự đổi `Time.timeScale` về 1**.

### 9.1. Kiểm tra sự kiện bị gửi trùng

Đặt một log duy nhất trong handler hành động có side effect (ví dụ `StartGameRequested`). Bấm nút thật nhanh, giữ gamepad Submit, click trong thời gian fade và làm lại sau khi trở về màn.

Trong bản sản phẩm, các hành động **một lần** như mua vật phẩm, xóa save hoặc chuyển Scene phải còn có **guard riêng ở tầng nghiệp vụ**, không chỉ dựa vào `UIFlowRouter.IsTransitioning`. Vì fade có thể đã xong trong khi giao dịch/tải Scene vẫn đang chạy.

### 9.2. Những hành vi cần kiểm đúng về focus

Focus khác hover:

- Chuột rê lên Button làm trạng thái **Highlighted** nhưng chưa chắc Button đó là `currentSelectedGameObject`.
- Gamepad/keyboard Submit kích hoạt **selected Selectable**, không phải ô dưới con trỏ.
- Sau khi back từ Settings, router ưu tiên Button đã được selected ở Home nếu nó còn active/interactable; nếu không, dùng **Preferred Selection**.
- Nếu một Button bị disable sau khi mở menu (ví dụ do chưa đạt điều kiện), cần chuyển focus sang Button hợp lệ. Không để `EventSystem` giữ selected object đã inactive.
- Nếu menu có Slider hoặc Dropdown, Move trái/phải có thể điều chỉnh giá trị thay vì chuyển focus; cần cấu hình navigation và test riêng.

## 10. Ma trận kiểm thử nhiều loại nhập liệu

Không chỉ hỏi “nút có click được không”; một test cần xác định **thiết bị, hành động, trạng thái trước, kết quả sau và side effect**.

| Thiết bị | Thao tác | Kiểm thử tối thiểu | Lỗi thường gặp |
| --- | --- | --- | --- |
| **Mouse** | Click, double click, di chuột, scroll. | Mở/đóng đúng 1 lần; hover không gây hành động; ScrollRect không trượt khi modal chặn. | Double Submit do listener trùng, Graphic raycast target che nút. |
| **Keyboard** | Arrow/Tab (nếu cấu hình), Enter/Space, Escape. | Focus đúng thứ tự, Submit và Back đúng lớp. | Không có selected, Tab không hoạt động theo thiết lập navigation. |
| **Gamepad** | D-pad/stick, A/Cross, B/Circle, giữ nút. | Đi hết các Selectable, không kẹt focus, Submit/Cancel không lặp bất thường. | UI Move binding sai, navigation loop, dead zone/repeat quá nhạy. |
| **Touch** | Tap, double tap, kéo, multi-touch, chạm cạnh màn. | Một tap = một hành động; không click xuyên; vùng chạm đủ lớn; safe area đúng. | Raycast/Canvas scale sai, gameplay nhận cùng touch, drag bị xem là click. |
| **Đổi thiết bị** | Mouse → gamepad, gamepad → touch. | Focus/hover không tranh chấp, có fallback selection khi cần. | Gamepad Submit vô tác dụng vì selection bị xóa. |
| **Mất focus ứng dụng** | Alt-Tab, khóa màn, gamepad disconnect/reconnect. | Không còn nút bị “giữ”, không phát Submit muộn; UI state nhất quán. | Stuck pressed, callback sau disable. |
| **Accessibility** | Scale text, độ tương phản, dùng phím không chuột. | Nội dung đọc được, thứ tự focus có nghĩa, không dựa duy nhất vào màu. | Focus invisible, nhãn/cỡ chữ tràn UI. |

### 10.1. Phân biệt input mô phỏng và thiết bị thật

- **Gọi thẳng `router.OpenSettings()`** kiểm logic router, **không chứng minh Mouse/Gamepad/Touch đã được bind đúng**.
- **`ExecuteEvents.Execute(..., cancelHandler)`** kiểm đường event Cancel và component xử lý, **không mô phỏng toàn bộ Input System từ thiết bị tới module**.
- **Input Test Framework/InputTestFixture** có thể tạo thiết bị ảo và gửi thao tác ở tầng Input System (nếu package/test setup hỗ trợ), nhưng vẫn cần thử trên phần cứng thật, đặc biệt touch, gamepad layout và nút hệ thống.

Để tránh test đánh lừa, hãy phân tầng rõ: **UI flow logic**, **EventSystem routing**, **Input Action bindings**, **thiết bị/hệ điều hành**.

## 11. Play Mode tests: xác minh state và Cancel tự động

Để kiểm thử tự động, cài **Unity Test Framework** và tạo Play Mode Test Assembly. Thêm Scene `UIStateLab` vào **Scene List/Build Settings** sao cho `SceneManager.LoadSceneAsync("UIStateLab")` tìm được. Trong Inspector:

- `UIFlowRouter.Open Home At Start = true`; Screen tên đúng như mục 5.
- Settings/Confirm đều có Preferred Selection hợp lệ.
- `UISelectedCancel` đã gắn lên Button đang được chọn ở Confirm.
- UI fade có thể khác mặc định; test **đợi trạng thái hoàn tất**, không dựa vào một số frame cố định.

Tạo `Assets/Tests/PlayMode/UIFlowPlayTests.cs` trong **test assembly** có tham chiếu phù hợp tới code gameplay/UI:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class UIFlowPlayTests
{
    private static IEnumerator OpenLab()
    {
        yield return SceneManager.LoadSceneAsync("UIStateLab");
        yield return null; // Cho Awake/Start hoàn tất.
    }

    private static IEnumerator WaitForIdle(UIFlowRouter router)
    {
        float deadline = Time.realtimeSinceStartup + 5f;

        while (router.IsTransitioning &&
               Time.realtimeSinceStartup < deadline)
        {
            yield return null;
        }

        Assert.IsFalse(
            router.IsTransitioning,
            "UI transition không hoàn tất trong giới hạn test.");
    }

    [UnityTest]
    public IEnumerator Stack_Modal_Cancel_ReturnsToPreviousScreen()
    {
        yield return OpenLab();

        UIFlowRouter router =
            Object.FindObjectOfType<UIFlowRouter>();
        Assert.IsNotNull(router);

        yield return WaitForIdle(router);
        Assert.AreEqual("HomeScreen", router.TopScreenName);

        router.OpenSettings();
        yield return WaitForIdle(router);
        Assert.AreEqual(2, router.Depth);
        Assert.AreEqual("SettingsScreen", router.TopScreenName);

        router.OpenConfirm();
        yield return WaitForIdle(router);
        Assert.AreEqual(3, router.Depth);
        Assert.AreEqual("ConfirmScreen", router.TopScreenName);

        CanvasGroup underlying = GameObject
            .Find("SettingsScreen")
            .GetComponent<CanvasGroup>();

        Assert.IsFalse(underlying.interactable);
        Assert.IsFalse(underlying.blocksRaycasts);

        // Kiểm đường ICancelHandler, không giả làm hardware.
        GameObject selected =
            EventSystem.current.currentSelectedGameObject;
        Assert.IsNotNull(selected);
        Assert.IsNotNull(
            selected.GetComponent<UISelectedCancel>());

        ExecuteEvents.Execute(
            selected,
            new BaseEventData(EventSystem.current),
            ExecuteEvents.cancelHandler);

        yield return WaitForIdle(router);
        Assert.AreEqual(2, router.Depth);
        Assert.AreEqual("SettingsScreen", router.TopScreenName);
    }

    [UnityTest]
    public IEnumerator UI_Fade_Completes_When_TimeScale_Is_Zero()
    {
        yield return OpenLab();

        UIFlowRouter router =
            Object.FindObjectOfType<UIFlowRouter>();
        Assert.IsNotNull(router);

        yield return WaitForIdle(router);
        float originalTimeScale = Time.timeScale;

        try
        {
            Time.timeScale = 0f;
            router.OpenPause();
            yield return WaitForIdle(router);

            Assert.AreEqual(
                "PauseScreen", router.TopScreenName);

            router.OpenSettings();
            yield return WaitForIdle(router);
            Assert.AreEqual("SettingsScreen", router.TopScreenName);

            router.Back();
            yield return WaitForIdle(router);
            Assert.AreEqual("PauseScreen", router.TopScreenName);
        }
        finally
        {
            Time.timeScale = originalTimeScale;
        }
    }
}
```

**Đọc test đúng ý nghĩa:**

- Test thứ nhất kiểm **Home → Settings → modal Confirm → Cancel → Settings**, số lớp stack và khả năng khóa màn dưới modal.
- Test thứ hai chứng minh router dùng **unscaled time** nên transition không bị treo khi game Pause.
- Dùng `WaitForIdle` với deadline **theo realtime** để test không treo vô thời hạn nếu code transition lỗi.
- Test **không** chứng minh nút Back của tay cầm đã bind đúng, cũng không kiểm pixel UI. Phải thực hiện thêm ma trận thủ công và/hoặc Input System test fixtures.
- `Object.FindObjectOfType<T>` vẫn xuất hiện trong nhiều bản Unity, nhưng các bản Unity mới khuyến nghị `FindFirstObjectByType<T>`; đổi API theo Editor đang dùng nếu muốn bỏ cảnh báo obsolete.

**Với dự án có asmdef:** đảm bảo test assembly tham chiếu tới assembly chứa `UIFlowRouter` và `UISelectedCancel`. Không đưa các namespace `NUnit.Framework` hoặc `UnityEngine.TestTools` vào runtime UI script nếu không dùng test assembly.

## 12. Những ca khó: race condition, scene load và trạng thái nền

### 12.1. Spam Submit/Cancel trong transition

Thử bấm **A rồi B rồi A** trong khoảng fade; hoặc click Settings 10 lần thật nhanh. Hợp đồng demo: **lệnh được nhận đầu tiên chạy, các lệnh trong lúc `IsTransitioning` bị bỏ qua**. Sau khi fade xong, chỉ có một màn top và đúng một focus.

Hệ phức tạp có thể yêu cầu Cancel vẫn có ưu tiên cao trong Opening để đóng ngay menu. Nếu thay đổi chính sách, cần xử lý **hủy Coroutine cũ**, trạng thái `CanvasGroup` đang dang dở, undo/stack commit và focus; không chỉ thêm `StopCoroutine` rồi để panel đang alpha = 0,4 nhưng `blocksRaycasts=true`.

### 12.2. Double scene load và callback bất đồng bộ

Ví dụ nút Start Game gọi tải Scene mất một khoảng thời gian. Khi Button đã Submit, **khóa nút và chuyển sang Loading state ở tầng coordinator** ngay lập tức:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

public sealed class StartGameSceneLoader : MonoBehaviour
{
    [SerializeField] private Button startButton;
    [SerializeField] private string sceneName = "Level01";
    private bool loading;

    public void RequestStart()
    {
        if (loading)
            return;

        loading = true;
        if (startButton != null)
            startButton.interactable = false;

        StartCoroutine(LoadScene());
    }

    private IEnumerator LoadScene()
    {
        if (string.IsNullOrWhiteSpace(sceneName) ||
            !Application.CanStreamedLevelBeLoaded(sceneName))
        {
            Debug.LogError(
                "Scene chưa có trong Build Settings/Scene List.");
            loading = false;
            if (startButton != null)
                startButton.interactable = true;
            yield break;
        }

        AsyncOperation operation =
            SceneManager.LoadSceneAsync(sceneName);

        if (operation == null)
        {
            loading = false;
            if (startButton != null)
                startButton.interactable = true;
            yield break;
        }

        while (!operation.isDone)
            yield return null;
        // Scene cũ có thể đã bị unload ở thời điểm hoàn tất.
    }
}
```

**Kết nối:** StartButton.onClick chỉ gọi **một** method `RequestStart`. Với Scene tải qua **Addressables**, cần quản lý handle/`LoadSceneAsync` và `UnloadSceneAsync` theo cách riêng, không thay bừa API. Trong sản phẩm, thêm màn Loading và xử lý thất bại/tải lâu; **đừng để UI báo “đã vào game” trước khi scene thực sự sẵn sàng**.

**Giới hạn ví dụ:** cơ chế lỗi ngoài kiểm tra Scene List, hủy tải hoặc cứu tiến trình khỏi crash cần hệ loading production riêng. Script minh họa **guard chống double request**, không phải một Scene Manager đầy đủ.

### 12.3. Pause, focus ứng dụng và nhiều input maps

Một UI Pause thường cần ba thao tác đồng thời:

1. GameState chuyển sang Paused và quản lý `Time.timeScale` (hoặc tick simulation theo hệ riêng).
2. **Gameplay Action Map** ngừng nhận lệnh bắn/di chuyển không hợp lệ, **UI Action Map** vẫn hoạt động.
3. `UIFlowRouter.OpenPause` hiển thị PauseScreen và chọn Button hợp lệ.

Khi Resume, thực hiện chiều ngược lại theo **một coordinator**. Nếu UI bị đóng nhưng Gameplay Map vẫn disable, game trông như bị treo; nếu Gameplay Map được enable trước khi modal đóng, một nút Submit/Cancel có thể kích hoạt hai hành động.

**Alt-Tab / mất focus / controller disconnect:** kiểm input pressed state, các sự kiện pointer up và việc tự động pause theo policy của game. Không giả định luôn nhận đủ chuỗi PointerDown → PointerUp khi ứng dụng mất focus hoặc thiết bị bị ngắt.

### 12.4. Listener lifetime và sự kiện lặp

Khi đăng ký bằng code:

```csharp
private void OnEnable()
{
    button.onClick.AddListener(HandleClick);
}

private void OnDisable()
{
    button.onClick.RemoveListener(HandleClick);
}
```

Đoạn này minh họa **cặp đăng ký/hủy tương xứng** trong một Component có `button` đã được gán và `HandleClick` hợp lệ. **Không** đồng thời gán cùng handler trong **Button.onClick Inspector** *và* `AddListener` nếu bạn chỉ muốn gọi một lần. Với Input Actions hoặc `SceneManager.sceneLoaded`, tuân thủ cùng nguyên tắc unsubscribe.

## 13. Bảng chẩn đoán lỗi và quy trình điều tra

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra / sửa |
| --- | --- | --- |
| Menu ẩn nhưng vẫn chặn gameplay click. | `alpha = 0` nhưng `blocksRaycasts = true` hoặc có Graphic raycast target khác. | Kiểm CanvasGroup, Image và GraphicRaycaster; disable Screen khi đóng. |
| Gamepad mở Settings nhưng không thể di chuyển focus. | Preferred Selection trống, UI/Move chưa bind, Navigation = None hoặc EventSystem sai. | Kiểm currentSelected, module Actions và Selectable.Navigation. |
| Bấm B ở Confirm đóng cả Settings. | Cancel được xử lý từ hai nguồn hoặc pop hai lần. | Chỉ một đường Cancel; guard transition; log từng Back. |
| Click ngoài modal vẫn tác động gameplay. | DimBackground không raycast hoặc gameplay input không bị khóa khi UI modal. | Image full screen Raycast Target, input routing theo trạng thái UI. |
| Chuột click được nhưng touch không click. | Point/Click chưa bind Touchscreen, Input Handling/package sai. | Kiểm InputSystemUIInputModule và thử thiết bị thật. |
| Keyboard Enter kích hai nút. | Hai EventSystem/modules, listener trùng hoặc selected object sai. | Kiểm Hierarchy và callbacks; log UI events. |
| PauseScreen đứng ở alpha 0,4. | Fade dùng `Time.deltaTime` khi `timeScale=0`. | Dùng `unscaledDeltaTime`/`WaitForSecondsRealtime` cho UI Pause. |
| Back về Home mà focus vẫn ở SettingsButton đã ẩn. | Không xóa/khôi phục selection đúng thời điểm. | Clear trước fade, RestoreFocus khi màn mới tương tác. |
| Modal có focus nhưng Slider phía sau vẫn thay đổi. | Event/Actions xử lý trực tiếp từ gameplay, không theo top screen; hoặc CanvasGroup bị bypass. | Kiểm input routing và Selectable phía sau. |
| Gamepad Move nhảy sang nút ngoài màn. | Navigation Explicit tham chiếu đối tượng inactive hoặc layout đổi. | Chỉnh Navigation links, test mọi trạng thái disable. |
| Nhấn Start Game hai lần tải hai Scene. | Không có state `loading`/guard ở coordinator. | Khóa hành động trước khi bắt đầu async load. |
| UI hoạt động trên 16:9 nhưng vỡ ở điện thoại. | Anchor/Canvas Scaler/safe area chưa kiểm. | Thử aspect ratio, text scaling, notch và thiết bị thật. |
| Đổi ngôn ngữ làm Button Back biến mất. | Text dài hơn/RTL hoặc layout cố định. | Flexible layout, Content Size Fitter khi phù hợp, localization test. |
| Test tự động pass nhưng tay cầm vẫn lỗi. | Test gọi thẳng router, chưa kiểm InputAction binding/hardware. | Thêm Input Test Fixture và manual device matrix. |
| Sau Scene load có hai EventSystem. | Prefab/UI manager cũ `DontDestroyOnLoad` và Scene mới tự tạo EventSystem khác. | Quy hoạch ownership UI/EventSystem qua Scene. |

**Thứ tự debug:** **Input Device → Action Binding/Input Module → EventSystem → Raycast/Navigation → UI router state → CanvasGroup/focus → nghiệp vụ/Scene loader**. Nếu gọi thẳng `OpenSettings` thành công nhưng gamepad không mở được Settings, hãy ưu tiên kiểm **đường input**, không sửa Coroutine fade.

## 14. Bài tập tự kiểm tra

Hãy tự giải các ca độc lập trước khi đọc phần đối chiếu.

### Bài 1 — Alpha và raycast

Một màn `InventoryScreen` đã đặt `CanvasGroup.alpha = 0` nhưng người chơi không thể click vào gameplay phía sau. Vì sao? Nêu những thuộc tính và trạng thái cần đồng bộ khi thật sự đóng UI.

### Bài 2 — Stack và Back

Router bắt đầu với Home (depth 1), mở Settings rồi mở Confirm modal (depth 3). Người chơi bấm Escape hai lần, với điều kiện mỗi lần chờ fade xong. Màn nào đang top sau từng lần?

### Bài 3 — Pause

Game đặt `Time.timeScale = 0` rồi dùng `Time.deltaTime` để lerp alpha của PauseScreen. Điều gì xảy ra? Nên dùng đồng hồ nào để UI vẫn chuyển trạng thái?

### Bài 4 — Gamepad selection

Home có 3 Button, người chơi mở từ chuột nên `currentSelectedGameObject = null`. Sau đó người chơi bấm D-pad. Vì sao có thể không di chuyển selection? Nên thiết kế fallback focus như thế nào?

### Bài 5 — Hộp thoại nền mờ

Confirm modal hiện trên Settings; người chơi chạm vào vùng nền tối không chứa nút. Ứng dụng vẫn thay đổi VolumeSlider phía sau. Hãy chỉ ra ít nhất ba nơi kiểm tra.

### Bài 6 — Cancel double action

Bạn gán Escape cho một InputAction performed gọi `router.Back()` và cũng có `ICancelHandler` trên Button đang selected. Người chơi chỉ bấm Escape một lần nhưng hai màn đóng. Nêu cách sửa theo nguyên tắc nguồn xử lý có thẩm quyền.

### Bài 7 — Tính giới hạn thời gian

UI fade dài **0,18 giây realtime**. Trong lúc Pause, `Time.timeScale = 0`. Nếu dùng `unscaledDeltaTime`, hiệu ứng nên mất bao nhiêu thời gian thật? Có cần gọi `FixedUpdate` để chạy UI fade không?

### Bài 8 — Test và thiết bị

Một test `router.OpenSettings()` rồi kiểm `TopScreenName == "SettingsScreen"`. Test đạt có chứng minh gamepad A và touch tap đã hoạt động không? Cần thêm những tầng kiểm thử nào?

### Bài 9 — Chuyển Scene

StartButton có fade UI 0,18 giây nhưng việc load Level mất nhiều hơn. Sau khi fade xong, người chơi lại Submit và mở thêm một lượt load. Trạng thái guard nên đặt tại đâu?

### Bài 10 — Navigation khi localize

Game đổi từ tiếng Việt sang một ngôn ngữ có từ dài hơn, làm một Button bị disable để tránh tràn layout. Focus trước đó vẫn trỏ vào Button cũ. Kiểm thử nào cần bổ sung?

### Tự đối chiếu

1. **Bài 1:** Alpha 0 chỉ làm trong suốt; phải tắt `interactable`, `blocksRaycasts` và thường disable GameObject khi Closed, đồng thời clear focus.
2. **Bài 2:** Confirm → **Settings** sau Escape đầu; Settings → **Home** sau Escape thứ hai. Mỗi Back pop **một** lớp.
3. **Bài 3:** `deltaTime = 0` nên fade đứng yên; dùng `Time.unscaledDeltaTime` hoặc thời gian realtime.
4. **Bài 4:** Move cần một selected target và Navigation đúng. Khi vào UI mode hoặc nhận navigation đầu tiên mà selection rỗng, chọn Preferred Selection hợp lệ; tránh ép focus mỗi frame.
5. **Bài 5:** Kiểm CanvasGroup của Settings có `interactable=false/blocksRaycasts=false`, DimBackground có Image Raycast Target phủ kín màn, và gameplay/UI input router không nhận thao tác xuống dưới modal.
6. **Bài 6:** Chọn **một** đường Cancel vào router, ví dụ UI module gửi `ICancelHandler`; bỏ callback performed gọi Back song song. Giữ guard transition.
7. **Bài 7:** Khoảng **0,18 giây thời gian thực** nếu frame được cập nhật bình thường. UI fade chạy bằng Coroutine/Update và `unscaledDeltaTime`, không cần FixedUpdate.
8. **Bài 8:** Không. Cần kiểm InputAction bindings, EventSystem routing, mô phỏng bằng Input System test fixtures và kiểm thủ công trên gamepad/touch thật.
9. **Bài 9:** Guard ở **Scene/GameState loading coordinator**, đặt `loading=true` và disable Submit **ngay khi yêu cầu được nhận**, không chỉ trong Coroutine fade của UI.
10. **Bài 10:** Kiểm focus fallback khi selected inactive, layout theo ngôn ngữ, navigation links/scroll-to-selection và xem còn đường thao tác bằng gamepad/keyboard không.

## 15. Checklist trước khi phát hành giao diện

- [ ] Mỗi màn có các trạng thái Closed/Opening/Open/Closing và luật chuyển trạng thái rõ ràng.
- [ ] Tại một thời điểm chỉ một màn top được tương tác; modal giữ màn dưới hiển thị nhưng khóa input.
- [ ] `CanvasGroup.alpha`, `interactable`, `blocksRaycasts` và `gameObject.activeSelf` được đồng bộ khi mở/đóng.
- [ ] Fade UI dùng unscaled time khi có Pause; thao tác spam trong transition được giải quyết theo chính sách nhất quán.
- [ ] Stack Back theo LIFO; mở root mới không để lại modal cũ hay focus trỏ vào màn đã đóng.
- [ ] Từng màn có Preferred Selection hợp lệ; Navigation links không trỏ tới control ẩn/disable.
- [ ] InputSystemUIInputModule/StandaloneInputModule và Player Active Input Handling được cấu hình khớp; tránh EventSystem/input callback trùng.
- [ ] Chuột, bàn phím, gamepad, touch và chuyển đổi thiết bị đã thử cả Submit/Cancel/Move/drag.
- [ ] Khi modal mở, gameplay input và UI màn dưới không nhận pointer/cancel/submit sai phạm vi.
- [ ] Các input field/text entry có luật Escape riêng và không vô tình đóng cả menu khi đang nhập IME.
- [ ] UI Pause không chỉ đóng Canvas mà còn Resume đúng gameplay, Audio/Input modes theo coordinator.
- [ ] Mọi hành động bất đồng bộ (loading, mua, xóa save) có guard idempotency ở tầng nghiệp vụ.
- [ ] Listener/Actions được unsubscribe cân xứng, không giữ callback về Screen bị hủy khi đổi Scene.
- [ ] Có Play Mode tests cho stack, modal, focus và timeScale; test mô phỏng không bị xem là thay thế kiểm thiết bị thật.
- [ ] UI đã được thử ở nhiều aspect ratio, safe area, text scaling/localization và nhiều controller layouts.
- [ ] CPU/GC/layout rebuild và raycast UI được đo khi nhiều màn thay đổi trên build thiết bị đích.

## 16. Tài liệu tham khảo và kết luận

Tài liệu Unity chính thức nên đối chiếu theo đúng Editor/package version của dự án:

- [Unity Scripting API — CanvasGroup](https://docs.unity3d.com/ScriptReference/CanvasGroup.html): `alpha`, `interactable` và `blocksRaycasts`.
- [Unity Manual — Canvas Group](https://docs.unity3d.com/Manual/class-CanvasGroup.html): điều khiển nhóm phần tử UI.
- [Unity Input System — InputSystemUIInputModule](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/api/UnityEngine.InputSystem.UI.InputSystemUIInputModule.html): Point, Click, Move, Submit, Cancel và xử lý nhiều pointer.
- [Unity Input System — UI support](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.4/manual/UISupport.html): binding và thiết lập EventSystem.
- [Unity Scripting API — ICancelHandler](https://docs.unity3d.com/ScriptReference/EventSystems.ICancelHandler.html): xử lý UI Cancel trên đối tượng nhận event.
- [Unity Manual — Unity Test Runner / Play Mode tests](https://docs.unity3d.com/Manual/PlaymodeTestFramework.html): `UnityTest` và IEnumerator.
- [Unity Scripting API — Time.unscaledDeltaTime](https://docs.unity3d.com/ScriptReference/Time-unscaledDeltaTime.html): cập nhật UI độc lập timeScale.
- [Unity Manual — UI Toolkit runtime event system](https://docs.unity3d.com/2022.3/Documentation/Manual/UIE-Runtime-Event-System.html): khác biệt và phối hợp UI Toolkit/uGUI.

**Ghi nhớ:** kiểm thử UI cần kiểm **trạng thái, interactivity, focus và nguồn nhập liệu**, không chỉ nhìn một màn có hiện lên hay không. `CanvasGroup` đảm bảo phần nhìn thấy và raycast; `EventSystem/Input Module` đưa pointer/Move/Submit/Cancel tới Selectable; **UI router** quyết định màn top và thứ tự Back; **GameState/Scene coordinator** sở hữu các hành động Pause, giao dịch và tải Scene.

Trong GAME_UNITY, quy trình đáng tin cậy là **định nghĩa trạng thái → dựng đường nhập liệu semantic → mở/đóng theo một chủ sở hữu → kiểm Play Mode → thử chuột/bàn phím/gamepad/touch → đo trên build thiết bị đích**. Một giao diện tốt không chỉ đẹp ở màn Home mà còn **không nhận input sai, không mất focus, không chuyển màn hai lần** trong những tình huống người chơi thực tế.
