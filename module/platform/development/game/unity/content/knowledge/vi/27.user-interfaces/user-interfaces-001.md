# Lựa chọn uGUI hoặc UI Toolkit theo yêu cầu runtime và công cụ trong Unity

Một game Unity có thể cần HUD hiển thị HP và nhiệm vụ, thanh kỹ năng điều khiển bằng gamepad, inventory kéo thả, giao diện tỉ lệ linh hoạt trên điện thoại và những bảng cấu hình dành riêng cho người thiết kế level. Dù đều tạo được nhiều giao diện như vậy, **uGUI** và **UI Toolkit** có mô hình tổ chức, công cụ authoring, cách xử lý input và giới hạn theo phiên bản khác nhau. Chọn theo thói quen hoặc chỉ dựa trên nhận xét “cái mới nhanh hơn” dễ dẫn tới tốn công migration, UI không nhận input trên build hoặc hệ thống HUD cập nhật quá nặng.

Bài thuộc chương **Giao diện người dùng** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là biết **đặt câu hỏi và kiểm chứng đúng**, không áp một công nghệ duy nhất cho mọi màn hình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt kiến trúc **uGUI (Canvas/GameObject)** và **UI Toolkit (Visual Tree/UXML/USS)**.
2. Chọn hệ UI dựa trên **runtime target, nhu cầu world-space, nhập liệu, layout, animation, công cụ và đội ngũ**.
3. Hiểu vai trò của `Canvas`, `RectTransform`, `CanvasScaler`, `EventSystem` trong uGUI.
4. Hiểu vai trò của `UIDocument`, `PanelSettings`, `VisualElement`, UXML, USS và **UI Builder**.
5. Cân nhắc **phiên bản Unity, package, render pipeline và platform** trước khi cam kết một tính năng runtime.
6. Xây hai HUD đơn giản bằng C# cùng dùng **một gameplay state** để tránh trộn luật chơi với code UI.
7. Lập checklist keyboard/gamepad/touch, safe area, localization, focus và accessibility.
8. Đo CPU/UI rebuild, layout, batches, memory và UI input latency trên bản build thực.
9. Thiết kế migration hoặc phối hợp hai hệ mà không để chúng tranh input hoặc dữ liệu.

## 2. Hai cách tổ chức giao diện

**uGUI** là hệ Unity UI dựa trên GameObject và component, thường nằm dưới một `Canvas`. Các đối tượng như `Image`, `Button`, `ScrollRect` và TextMeshPro UI gắn lên GameObject có `RectTransform`. Layout, animation và prefab được tổ chức gần với workflow GameObject của Unity.

**UI Toolkit** dùng mô hình **retained-mode visual tree** với `VisualElement`, tạo bằng code hoặc **UXML**, định dạng bằng **USS**, và có **UI Builder** để thiết kế. Giao diện runtime thường được hiển thị qua `UIDocument` kết nối với `PanelSettings`.

~~~mermaid
flowchart LR
    A[Gameplay Model] --> B[UI Presenter]
    B --> C{Chọn View}
    C --> D[uGUI: Canvas / GameObject]
    C --> E[UI Toolkit: UIDocument / Visual Tree]
    D --> F[Người chơi]
    E --> F[Người chơi]
~~~

### So sánh nhanh

| Tiêu chí | uGUI | UI Toolkit |
| --- | --- | --- |
| Đơn vị cấu trúc | GameObject, Component, RectTransform | VisualElement trong cây UI |
| Authoring | Scene/Prefab, RectTransform, Inspector | UXML, USS, UI Builder và C# |
| Styling | Material, sprite, Image, component properties | Style sheet, class, selector, USS |
| Layout | Anchors, Layout Groups, Content Size Fitter | Flex-style layout và style properties |
| Runtime entry point | Canvas + GraphicRaycaster + UI components | UIDocument + PanelSettings |
| Input phổ biến | EventSystem, Input Module, Selectable | Panel event system, focus, pointer/key events |
| Tái sử dụng | Prefab và component | UXML templates, USS classes, custom VisualElement |
| Editor tools | Inspector, prefab workflow, custom editor | UI Toolkit mạnh trong Editor windows/inspectors |
| Điểm cần đo | Canvas rebuild, Graphic layout, batching | Style recalculation, layout/repaint, panel content |

**Hai hệ đều có thể phục vụ runtime UI** khi phiên bản và thiết bị hỗ trợ, nhưng không giống nhau ở mọi tính năng. Đặc biệt **3D world-space UI, shader/material, input navigation, UI animation và custom rendering** cần đánh giá theo chính phiên bản dự án.

## 3. Chọn theo loại giao diện thực tế

Hãy tách yêu cầu màn hình thay vì quyết định “cả dự án phải dùng một hệ” ngay lập tức:

| Màn hình/tính năng | Điểm xuất phát đáng thử | Lý do |
| --- | --- | --- |
| HUD cơ bản: HP, đạn, objective, minimap overlay | Cả hai | Cùng có thể cập nhật nhãn/ảnh; đo theo layout và workflow |
| Thanh máu treo trên đầu Enemy trong **3D world-space** | uGUI World Space Canvas là lựa chọn quen thuộc | Gắn vào thế giới, camera, kích thước và occlusion |
| Menu Settings có nhiều lựa chọn, responsive layout | UI Toolkit | UXML/USS, styles/classes, UI Builder, template reuse |
| Inventory dạng ô, drag-drop, tooltip, gamepad | Cả hai; cần prototype | Input, focus, virtualization và accessibility tùy thiết kế |
| Shop/quest log nhiều dòng và phân cấp | UI Toolkit đáng thử | Visual tree, style và công cụ tạo layout |
| UI phong cách animation nặng với Sprite/Animator/Material tùy biến | uGUI thường dễ tích hợp workflow GameObject hiện có | Timeline/Animator/Material/Mask/prefab |
| Editor tool cho level designer | UI Toolkit rất đáng ưu tiên | Hệ công cụ Editor của Unity hỗ trợ tốt UI Toolkit |
| Legacy project đã có hàng trăm uGUI prefabs | Tiếp tục uGUI trừ khi có lợi ích migration cụ thể | Tránh đổi lại input, layout và test không cần thiết |
| Mobile popup/overlay đơn giản | Cả hai | Quyết định bằng safe area, touch, localization, CPU/GPU |
| Console UI với controller navigation phức tạp | Prototype cả hai trên target | Không suy từ hoạt động bằng chuột ở Editor |

**Tình huống world-space:** uGUI có mô hình `Canvas.renderMode = WorldSpace` quen thuộc. Khả năng UI Toolkit hiển thị/tương tác trong world space phụ thuộc **Unity version và giải pháp tích hợp**; không mặc định tài liệu của một phiên bản mới áp dụng được cho phiên bản đang dùng. Với game cần nhiều widget gắn trong môi trường 3D, đây phải là tiêu chí xác minh sớm.

## 4. Kiến trúc uGUI: Canvas, RectTransform và EventSystem

Một HUD uGUI tối thiểu:

~~~text
HUDCanvas (Canvas)
├── CanvasScaler
├── GraphicRaycaster
├── HealthText (TextMeshProUGUI)
├── CoinsText (TextMeshProUGUI)
└── StartButton (Button)
    └── Label (TextMeshProUGUI)

EventSystem
└── Input System UI Input Module hoặc module input tương ứng
~~~

### Các vai trò quan trọng

- **Canvas:** vùng và chế độ render UI. `Screen Space - Overlay` phù hợp HUD phủ toàn màn hình; `Screen Space - Camera` dùng camera được gán; `World Space` cho UI trong thế giới 3D.
- **RectTransform:** anchors, pivots, offsets và size dùng để bố trí UI.
- **CanvasScaler:** chính sách scale theo kích thước màn hình, ví dụ `Scale With Screen Size` có reference resolution.
- **GraphicRaycaster:** cho các UI graphics tham gia raycast khi nhận pointer.
- **EventSystem + Input Module:** điều phối pointer, selection, navigation và submit/cancel. Với **Input System mới**, thường dùng `InputSystemUIInputModule`; hệ Legacy Input sử dụng module phù hợp như `StandaloneInputModule`.
- **Button, Image, ScrollRect, Slider:** UI components có hành vi tích hợp.
- **TextMeshPro:** thường được dùng cho văn bản uGUI, cần package/setup tương ứng.

### Canvas mode ảnh hưởng tới hành vi

| Mode | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Screen Space - Overlay | UI vẽ theo không gian màn hình | Sorting và phối hợp nhiều Canvas |
| Screen Space - Camera | UI phụ thuộc camera được chỉ định | Plane distance, camera/render order |
| World Space | Canvas là đối tượng 3D có kích thước theo đơn vị thế giới | Pixel density, distance scale, raycaster, occlusion |

**Đừng nhầm Canvas với “mọi thứ luôn một draw call”.** Batching của uGUI phụ thuộc hierarchy, material, texture/sprite atlas, masking, sort order và thay đổi geometry. Cập nhật một phần tử trong Canvas rất lớn có thể kéo theo canvas rebuild; chia các vùng có tốc độ thay đổi khác nhau thành những Canvas hợp lý có thể giúp tối ưu, nhưng quá nhiều Canvas cũng có chi phí.

## 5. Kiến trúc UI Toolkit: PanelSettings, UIDocument, UXML, USS

Một ví dụ runtime:

~~~text
UI/
├── Hud.uxml
├── Hud.uss
└── HudPanelSettings.asset

HUDPresenter (GameObject)
├── UIDocument
│   ├── Panel Settings: HudPanelSettings
│   └── Source Asset: Hud.uxml
└── ToolkitHudView (MonoBehaviour)
~~~

Các thành phần:

| Thành phần | Chức năng |
| --- | --- |
| **PanelSettings** | Cấu hình panel runtime: scale, theme/style resources, rendering/event properties theo version |
| **UIDocument** | Đưa UXML source vào panel runtime; quản lý visual tree của document |
| **UXML** | Cấu trúc khai báo element, hierarchy, name và class |
| **USS** | Style rules: color, dimensions, padding, flex layout, positioning… |
| **UI Builder** | Công cụ trực quan tạo/chỉnh UXML và USS |
| **VisualElement** | Node gốc của UI Toolkit, có layout, style, picking và event |
| **Label/Button/ListView** | Các controls để hiển thị văn bản, tương tác hoặc danh sách |
| **Focus/pointer events** | Giao tiếp qua event propagation/callbacks và focus controllers |

### Ví dụ UXML của HUD

~~~xml
<ui:UXML xmlns:ui="UnityEngine.UIElements">
    <ui:VisualElement name="hudRoot" class="hud">
        <ui:Label name="healthLabel" text="HP: --" />
        <ui:Label name="coinsLabel" text="Vật phẩm: --" />
        <ui:Button name="startButton" text="Bắt đầu" />
    </ui:VisualElement>
</ui:UXML>
~~~

### Ví dụ USS tối giản

~~~css
.hud {
    position: absolute;
    top: 20px;
    left: 20px;
    width: 280px;
    flex-direction: column;
    padding-left: 12px;
    padding-right: 12px;
    padding-top: 8px;
    padding-bottom: 8px;
    background-color: rgba(0, 0, 0, 0.75);
}

.hud Label {
    color: rgb(255, 255, 255);
    margin-bottom: 6px;
}

.hud Button {
    margin-top: 8px;
}
~~~

**Quan trọng:** UXML ở trên là cấu trúc; USS cần được **gắn vào UI Document/UXML hoặc stylesheet list** bằng workflow tương ứng trong UI Builder. Chỉ tạo hai file cạnh nhau không tự khiến mọi style được áp dụng. Với phiên bản Unity cụ thể, hãy kiểm tra **import UXML, USS syntax, PanelSettings và Theme Style Sheet** trong Editor.

### Khác biệt với GameObject

Một `VisualElement` **không phải GameObject** và không có `Transform`, `Rigidbody` hay `MonoBehaviour` của riêng nó. Không gắn script MonoBehaviour trực tiếp lên mỗi Button của UI Toolkit như khi gắn component lên GameObject uGUI; code tương tác với element thông qua `rootVisualElement.Q<T>()` hoặc các phương thức truy vấn/cây UI khác.

## 6. Layout responsive, tỷ lệ màn hình và safe area

Cả hai hệ đều phải giải quyết: màn 16:9, 21:9, điện thoại có tai thỏ, tỉ lệ tablet, font lớn hơn và bản địa hóa có câu dài gấp đôi.

### uGUI

- Thiết lập anchors/pivots hợp lý: góc trên trái cho HUD trạng thái, góc dưới phải cho nút action…
- `CanvasScaler` với `Scale With Screen Size` giúp scale theo reference resolution. Thuộc tính `Match Width Or Height` quyết định mức ưu tiên chiều rộng/chiều cao.
- `HorizontalLayoutGroup`, `VerticalLayoutGroup` và `ContentSizeFitter` hữu ích nhưng có thể tạo vòng cập nhật layout tốn kém nếu dùng lồng ghép thiếu kiểm soát.
- Để áp **Screen.safeArea** cho UI mobile, cần một panel/RectTransform owner biết chuyển tọa độ safe area vào anchors và cập nhật khi orientation/resolution thay đổi.

### UI Toolkit

- Dùng **flex layout**, chiều rộng/chiều cao, margin, padding, flex-grow, justify-content, align-items và USS classes cho các loại layout.
- `PanelSettings` có chính sách scale theo resolution/density; cần kiểm tra đúng lựa chọn của phiên bản.
- USS layout không mặc định tự né mọi **screen cutout/virtual keyboard** trên mỗi nền tảng. Có thể phải tính safe area và áp padding/position cho root visual tree qua C#.
- Text wrapping, overflow, list scrolling và focus navigation cần được test với dữ liệu dài và nhiều ngôn ngữ.

### Quy trình đo layout

1. Chọn **reference layout**: desktop 1920×1080 hoặc mobile 1080×2400 tùy sản phẩm.
2. Chạy ở kích thước nhỏ nhất cần hỗ trợ và một aspect ratio rất rộng.
3. Tăng chiều dài text 1,5–2 lần; không chỉ test chữ ngắn.
4. Kiểm tra safe area, overlay hệ điều hành, bàn phím ảo và orientation switch.
5. Dùng Canvas/Panel Debugger và thiết bị thật để quan sát clipping, hit box và scaling.

**Đừng dùng tọa độ pixel tuyệt đối cho toàn bộ UI** chỉ vì demo trong Editor đúng. Đó là lỗi phổ biến khi chuyển từ PC sang điện thoại hoặc resize cửa sổ.

## 7. Đầu vào: chuột, touch, keyboard và gamepad

### Với uGUI

- `EventSystem` giữ selected object; các `Selectable` hỗ trợ navigation và Submit.
- Khi dùng Input System, bảo đảm module UI có action references phù hợp: `Point`, `Click`, `Navigate`, `Submit`, `Cancel` và các action cần thiết khác theo setup.
- Đừng vô hiệu hóa cả EventSystem/`InputSystemUIInputModule` khi Pause nếu menu cần nhận Resume.
- Với nhiều Canvas, xét sorting order và GraphicRaycaster để tránh click xuyên qua popup.

### Với UI Toolkit

- Visual tree sử dụng **pointer events, keyboard events, focus/blur** và hệ navigation theo khả năng của phiên bản.
- Element có thể nhận/chặn input dựa trên `pickingMode`, visibility/display, enabled state và thứ tự layer của panel.
- Button có event `clicked`; muốn xử lý phím/keyboard theo focus cần xác minh focus navigation của controls trên thiết bị/gamepad.
- Nếu vừa có UI Toolkit vừa uGUI, phải kiểm tra **hai hệ nhận event cùng lúc, focus và sorting**; không giả định dialog trên cùng sẽ tự chặn click ở hệ còn lại.

| Tình huống | Test bắt buộc |
| --- | --- |
| Chuột | Hover, click, double click, click ngoài panel |
| Touch | Chạm, kéo, nhấn giữ, multi-touch nếu có |
| Keyboard | Tab/navigation, Enter/Space, Escape/Back |
| Gamepad | D-pad/analog navigate, submit/cancel, selected state |
| Pause | UI vẫn nhận Resume nhưng gameplay input bị khóa |
| Modal | Popup chặn input của màn dưới, focus được giữ/trả đúng |
| Accessibility | Font đủ lớn, contrast, focus indicator, trạng thái disabled rõ |

**Accessibility:** khả năng screen reader/assistive technology và semantic support thay đổi theo UI framework, Unity version và platform. Không kết luận “có Button là tự accessible”. Với sản phẩm có yêu cầu accessibility, phải kiểm tra **tính năng và hỗ trợ thực tế trên target**, cân nhắc thiết kế fallback và kiểm thử với người dùng.

## 8. Quy tắc kiến trúc chung: Gameplay State → View

Trước khi so uGUI/UI Toolkit, tách dữ liệu game khỏi UI. Cùng một **gameplay model** cung cấp HP, số vật phẩm và trạng thái Start; uGUI/Toolkit chỉ render dữ liệu đó. Điều này giúp đổi UI mà không sửa luật chơi.

~~~mermaid
flowchart TD
    P[Combat / Pickup / Input] --> S[DemoGameState]
    S --> E[Changed event]
    E --> U[uGUI HUD View]
    E --> T[UI Toolkit HUD View]
    U --> R[UI theo Canvas]
    T --> V[UI theo Visual Tree]
~~~

### DemoGameState.cs

~~~csharp
using System;
using UnityEngine;

public sealed class DemoGameState : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 5;
    [SerializeField, Min(1)] private int requiredCoins = 3;

    public int MaxHealth => maxHealth;
    public int RequiredCoins => requiredCoins;
    public int Health { get; private set; }
    public int Coins { get; private set; }
    public bool Started { get; private set; }

    public event Action Changed;

    private void Awake()
    {
        Health = maxHealth;
        Coins = 0;
        Started = false;
    }

    private void Start()
    {
        // Thông báo snapshot đầu sau giai đoạn Awake của scene.
        Changed?.Invoke();
    }

    public void StartRun()
    {
        if (Started)
            return;

        Started = true;
        Changed?.Invoke();
    }

    public void CollectCoin()
    {
        if (!Started || Health <= 0 ||
            Coins >= requiredCoins)
            return;

        Coins++;
        Changed?.Invoke();
    }

    public void TakeDamage(int amount)
    {
        if (!Started || Health <= 0 || amount <= 0)
            return;

        Health = Mathf.Max(0, Health - amount);
        Changed?.Invoke();
    }
}
~~~

**Mô hình minh họa:** đây không phải bộ GameFlow hoàn chỉnh, nên chưa có Pause, restart và win/lose. Điểm quan trọng: **UI không tự cộng Coins hoặc trừ HP**. Các hệ combat/pickup gọi model; model xác nhận thay đổi và phát event. Các view có thể được enable/disable mà không làm mất trạng thái gameplay.

## 9. Ví dụ uGUI: một HUD đọc cùng gameplay model

Tạo `UguiHudView.cs` trên GameObject trong Canvas. Gán `DemoGameState`, hai TMP text và Button qua Inspector.

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class UguiHudView : MonoBehaviour
{
    [SerializeField] private DemoGameState state;
    [SerializeField] private TMP_Text healthText;
    [SerializeField] private TMP_Text coinsText;
    [SerializeField] private Button startButton;

    private void OnEnable()
    {
        if (state != null)
            state.Changed += Render;

        if (startButton != null)
            startButton.onClick.AddListener(HandleStart);

        Render();
    }

    private void OnDisable()
    {
        if (state != null)
            state.Changed -= Render;

        if (startButton != null)
            startButton.onClick.RemoveListener(HandleStart);
    }

    private void HandleStart()
    {
        if (state != null)
            state.StartRun();
    }

    private void Render()
    {
        if (state == null)
            return;

        if (healthText != null)
            healthText.text =
                $"HP: {state.Health}/{state.MaxHealth}";

        if (coinsText != null)
            coinsText.text =
                $"Vật phẩm: {state.Coins}/{state.RequiredCoins}";

        if (startButton != null)
            startButton.interactable = !state.Started;
    }
}
~~~

**Đặc điểm của phương án này:**

- Các đối tượng UI là GameObject/Components; references được gán trong Inspector.
- Dữ liệu chỉ cập nhật khi model phát `Changed` hoặc view được enable, không dựng lại chuỗi mỗi frame.
- Button gọi action vào model; model giữ logic tránh Start hai lần.
- Event subscribe ở `OnEnable` và unsubscribe ở `OnDisable` để prefab/UI panel bị tắt không giữ listener.
- TextMeshPro cần được import/setup và dùng đúng loại `TextMeshProUGUI` cho Canvas.

### Nếu uGUI thay đổi hierarchy

Khi đổi tên GameObject HUD, serialized references thường vẫn trỏ đúng object nếu chưa bị mất. Khi thay prefab hoặc xóa Text component, phải kiểm tra reference trong Inspector. Không cần gọi `GameObject.Find("HealthText")` mỗi frame; serialized reference dễ kiểm soát hơn.

## 10. Ví dụ UI Toolkit: HUD tương đương qua UIDocument

Tạo `Hud.uxml` và `Hud.uss` theo ví dụ ở mục 5, gán UXML vào `UIDocument`. Script dưới đây đặt trên GameObject chứa UIDocument, sử dụng **cùng DemoGameState**.

### ToolkitHudView.cs

~~~csharp
using UnityEngine;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class ToolkitHudView : MonoBehaviour
{
    [SerializeField] private DemoGameState state;

    private UIDocument document;
    private Label healthLabel;
    private Label coinsLabel;
    private Button startButton;

    private void OnEnable()
    {
        document = GetComponent<UIDocument>();
        VisualElement root =
            document != null ? document.rootVisualElement : null;

        if (root == null)
        {
            Debug.LogWarning("UIDocument chưa có Visual Tree.", this);
            return;
        }

        healthLabel = root.Q<Label>("healthLabel");
        coinsLabel = root.Q<Label>("coinsLabel");
        startButton = root.Q<Button>("startButton");

        if (state != null)
            state.Changed += Render;

        if (startButton != null)
            startButton.clicked += HandleStart;

        Render();
    }

    private void OnDisable()
    {
        if (state != null)
            state.Changed -= Render;

        if (startButton != null)
            startButton.clicked -= HandleStart;

        healthLabel = null;
        coinsLabel = null;
        startButton = null;
    }

    private void HandleStart()
    {
        if (state != null)
            state.StartRun();
    }

    private void Render()
    {
        if (state == null)
            return;

        if (healthLabel != null)
            healthLabel.text =
                $"HP: {state.Health}/{state.MaxHealth}";

        if (coinsLabel != null)
            coinsLabel.text =
                $"Vật phẩm: {state.Coins}/{state.RequiredCoins}";

        if (startButton != null)
            startButton.SetEnabled(!state.Started);
    }
}
~~~

**Phân biệt với uGUI:**

- `root.Q<Label>("healthLabel")` tìm element bằng **name trong UXML**. Nếu đổi name, kết quả null; nên thống nhất quy ước tên và có test khi refactor UI.
- UI Toolkit Button có event `clicked`; uGUI Button có `onClick`. Không trộn hai namespace/button types trong cùng script nếu chưa dùng alias.
- `VisualElement` không phải MonoBehaviour. Script view sở hữu event hookup và chỉ dẫn thay đổi visual tree.
- `UIDocument.rootVisualElement` và lifecycle của panel phụ thuộc thứ tự enable/disable, reparent/rebuild của document; ví dụ phù hợp với document đã khởi tạo khi component bật. Nếu source UXML/panel bị thay hoặc panel khởi tạo trễ, phải **bind lại và hủy đăng ký listener cũ** có chủ đích.
- `SetEnabled(false)` ngăn Button hoạt động và đổi pseudo-state theo USS, khác về cấu trúc nhưng đáp ứng cùng ý nghĩa với `interactable = false` của uGUI.

### Một lưu ý về phiên bản

UI Toolkit runtime được hỗ trợ từ các phiên bản Unity hiện đại, nhưng **runtime binding, controls, input navigation, animation, world-space và các API bổ sung** thay đổi theo phiên bản. Hai code sample trên cố tình sử dụng `UIDocument`, `VisualElement.Q` và `Button.clicked` cơ bản để tập trung vào mẫu thiết kế; hãy chạy trong đúng Unity Editor đang sử dụng và sửa cấu hình UXML/PanelSettings theo version.

## 11. So sánh workflow authoring và công cụ

### Làm việc với uGUI

1. Tạo Canvas và các UI GameObjects trong Hierarchy.
2. Cấu hình RectTransform anchors/pivots, CanvasScaler và layout components.
3. Dùng prefab hoặc prefab variants để tái sử dụng panel.
4. Gán component references qua Inspector, kết nối Button events bằng code hoặc UnityEvent.
5. Xem trực tiếp trong Game/Scene view và dùng Play Mode để test.

**Điểm mạnh:** gần với GameObject/prefab, Inspector, Animator/Timeline và cả hệ component của Unity. **Điểm yếu:** style riêng rẽ có thể khó nhất quán; hierarchy lớn và nhiều nested layouts dễ khó bảo trì.

### Làm việc với UI Toolkit

1. Tạo Visual Tree Asset (**UXML**) và Style Sheet (**USS**).
2. Mở **UI Builder**, kéo VisualElements/controls, đặt name/class và styles.
3. Tái sử dụng UXML templates và USS classes cho các panel.
4. Gán UXML vào UIDocument hoặc Editor Window; gán PanelSettings phù hợp.
5. Trong MonoBehaviour, truy vấn elements cần tương tác và register callbacks.

**Điểm mạnh:** tách cấu trúc/style, nhiều pattern tái sử dụng và phù hợp UI Editor tools. **Điểm yếu:** cần học USS/Flex layout và lifecycle event; các khả năng runtime nâng cao có thể khác nhau theo version.

### Nếu đội game và đội công cụ dùng chung thành phần

UI Toolkit giúp tái sử dụng **một phần** cấu trúc/style giữa tool Editor và runtime, nhưng không phải mọi API/data binding, player input hoặc render context đều hoàn toàn giống nhau. Một Editor Window và một in-game menu có lifecycle, performance và input khác nhau; cần test riêng.

## 12. Hiệu năng: Canvas rebuild và Visual Tree layout đều có chi phí

Không thể kết luận “UI Toolkit luôn nhanh hơn uGUI” hoặc ngược lại chỉ từ kiến trúc. Hiệu năng phụ thuộc số element, tần suất thay đổi, masking, texture, text, shader và thiết bị.

| Loại chi phí | uGUI cần kiểm tra | UI Toolkit cần kiểm tra |
| --- | --- | --- |
| Cập nhật layout | Canvas rebuild, LayoutRebuilder, nested Layout Groups | Style recalculation, flex layout, geometry events |
| Vẽ lại | UI batching, GraphicRaycaster, mask, texture/material breaks | Panel repaint/update, visual tree/panel rendering |
| Văn bản | TMP geometry, dynamic fonts/atlas, allocations | Label layout/text generation, style changes |
| Danh sách lớn | Nhiều item GameObjects, recycling/pooling, ScrollRect | ListView/collection virtualization khi hỗ trợ |
| Events | EventSystem raycasts, input modules, listeners | Pointer/focus events, callback dispatch |
| Allocation | Instantiate UI prefabs, C# string/closure mỗi frame | Tạo/destroy VisualElements, query/style changes |
| Memory | Prefab/Image/Text components, Canvas textures | Visual tree/styles, panel resources, textures |

### Tối ưu uGUI cơ bản

- Chia **HUD thay đổi liên tục** và **background/menu ít đổi** thành Canvas phù hợp thay vì bắt toàn UI rebuild.
- Tránh thay `RectTransform` hoặc text vô ích mỗi frame.
- Dùng sprite atlas/font assets phù hợp; tránh nhiều material/rendering passes không cần.
- Không lạm dụng nested Layout Groups + Content Size Fitter thay cho layout được thiết kế rõ.
- Profile batching/GraphicRaycaster và số object thực tế trong Player.

### Tối ưu UI Toolkit cơ bản

- Giữ Visual Tree ổn định; **cập nhật giá trị/style cần thiết** thay vì tái dựng cả cây mỗi frame.
- Dùng class/style có ý nghĩa, hạn chế chỉnh hàng nghìn style properties mỗi frame.
- Dùng controls/danh sách hỗ trợ **virtualization** khi có tập dữ liệu dài và phiên bản hỗ trợ.
- Cache các reference `Label`/`Button` lấy từ UXML, không query liên tục trong Update.
- Ghi chú việc thay kích thước element có thể kéo theo layout; thử thay style ảnh hưởng ít vùng nhất.

**Bẫy chung:** cập nhật HP text “5/5” ở mọi frame vì một MonoBehaviour có Update. Cả hai hệ đều nên nhận **event khi HP thay đổi** hoặc kiểm tra điều kiện thực sự thay đổi trước khi render.

## 13. Dùng kết hợp uGUI và UI Toolkit: có thể, nhưng cần biên giới

Một game đang dùng uGUI cho World Space Canvas có thể dùng UI Toolkit cho menu Settings. Đây là chiến lược hợp lệ khi mỗi màn hình có **owner input và vòng đời** rõ.

~~~text
Gameplay World
  ├── Enemy HP Bars (uGUI World Space Canvas)
  └── In-world Interaction Prompt (uGUI hoặc giải pháp 3D phù hợp)

Screen UI
  ├── HUD (chọn một hệ chủ đạo)
  └── Settings/Menu (UI Toolkit)

GameState / Input Context
  ├── Gameplay input enabled?
  └── UI menu focus và modal ownership
~~~

### Những điều phải xác định

1. **Thứ tự render:** uGUI Canvas sorting và UI Toolkit panel sorting/order; điều chỉnh bằng cách phù hợp theo version/render mode.
2. **Pointer routing:** click ở panel trên không được đồng thời kích hoạt Button của Canvas dưới.
3. **Focus/navigation:** mở Settings thì gameplay input khóa; đóng Settings trả focus đúng nơi.
4. **Lifecycle:** menu Toolkit có thể bật/tắt UIDocument; listeners phải được cleanup, references không giữ elements của visual tree đã bị rebuild.
5. **Style/thiết kế:** color palette, icon size, typography và spacing cần thống nhất dù không chia sẻ một style system.
6. **Performance:** hai hệ cùng tồn tại có overhead riêng; đo bằng Player build trước khi mở rộng.

**Không tạo hai UI hiển thị cùng một quyết định với logic riêng** (ví dụ mỗi hệ tự tính HP hoặc tự xử lý Start theo hai cách). Chúng nên cùng tiêu thụ **state/use case** chung; trong sản phẩm, chỉ bật view phù hợp trên từng màn.

## 14. Phiên bản Unity, tính năng runtime và điều kiện phát hành

UI Toolkit thay đổi nhiều qua các dòng Unity. Bảng này **chỉ định hướng đánh giá**, không cam kết tương thích của từng control/tính năng:

| Dòng Unity | Điểm cần chú ý | Việc phải xác nhận |
| --- | --- | --- |
| Các dự án Unity cũ trước khi runtime UI Toolkit trưởng thành | uGUI thường là đường runtime chủ đạo, UI Toolkit tập trung nhiều vào Editor | Có runtime UIDocument/PanelSettings đúng bản không? |
| Unity 2021.x | UI Toolkit runtime bắt đầu được hỗ trợ ở các phiên bản thuộc dòng này | Phiên bản chính xác và những giới hạn runtime |
| Unity 2022.3 LTS | Cả uGUI lẫn UI Toolkit được dùng cho runtime, mỗi hệ có khả năng khác | Input/navigation, panel scaling, supported controls |
| Các phiên bản Unity 6 | UI Toolkit tiếp tục phát triển runtime/data binding và workflows | API mới, world-space, styling/rendering, migration từ version cũ |
| Các bản cập nhật package/editor mới hơn | Tính năng và giới hạn có thể thay đổi | Đọc manual/changelog **đúng phiên bản đang chạy** |

### Checklist tính năng phải xác nhận

- **World-space runtime UI:** API và cách input/camera raycast, occlusion/quality trên version cụ thể.
- **Input System:** package version, UI action assets, UI input module/panel compatibility và thiết bị.
- **Text:** font, dynamic characters, fallback, CJK, RTL, emoji, font size và clipping.
- **Animation/Transition:** Animator/Timeline, USS transitions, custom mesh/material, lựa chọn theo phong cách art.
- **Data binding:** runtime binding system có trong phiên bản nào và source model được hỗ trợ ra sao.
- **Virtualization:** ListView/TreeView controls và cách recycling items phù hợp với runtime.
- **Localization:** Unity Localization package và cách cập nhật UXML/TMP/TextElement cho bản dịch.
- **Accessibility:** input navigation, focus indication, screen reader/semantics trên target thực.
- **Platform/rendering:** console/mobile/XR, graphics API và render mode có được kiểm chứng bằng build không?

**Nguyên tắc:** kiểm tra **Unity Editor version, package versions và target platform**; đừng sao chép một hướng dẫn UI Toolkit cho Unity 6 vào dự án 2021 rồi cho rằng API, animation hoặc world-space UI tương đương.

## 15. Quy trình chọn công nghệ bằng prototype và tiêu chí

Một quy trình đáng tin:

1. **Liệt kê màn hình:** HUD, menu, inventory, world-space label, editor tools; phân loại theo thời gian hiển thị và độ phức tạp.
2. **Ghi các yêu cầu bắt buộc:** gamepad, touch, world-space, animations, localization, accessibility, render order, thiết bị thấp nhất.
3. **Khoanh phiên bản và tích hợp:** pipeline, input package, design assets và Unity version thực tế.
4. **Làm hai prototype nhỏ** cho một màn hình đại diện, dùng cùng game-state model và số lượng UI elements tương đương.
5. **Kiểm tra workflow:** tốc độ thiết kế UI trong Editor, khả năng reuse, dễ debug, dễ sửa khi thêm ngôn ngữ.
6. **Kiểm tra input:** mouse/touch/gamepad/keyboard, pause, modal, navigation, focus, device rotation.
7. **Đo performance:** CPU layout/rebuild, GC, GPU render, memory và input latency ở build.
8. **Ghi nhận trade-offs và quyết định:** những tính năng không hỗ trợ, chi phí migration, cách fallback, tiêu chí quay lại.

### Bảng quyết định mẫu

| Yêu cầu | Mức quan trọng | uGUI | UI Toolkit | Cách kiểm chứng |
| --- | --- | --- | --- | --- |
| HUD HP/coins nhanh cập nhật | Cao | Đạt khi model event + Canvas | Đạt khi model event + UIDocument | Profiler 100 updates |
| Text đa ngôn ngữ, dễ style nhất quán | Cao | TMP/style prefabs | USS/classes | Đổi ngôn ngữ 2× text length |
| World-space HP trên Enemy | Rất cao | Workflow World Space quen thuộc | Phải xác minh theo version | Build và camera movement |
| Gamepad selection khi Pause | Rất cao | EventSystem navigation | Focus/navigation theo version | Test controller thật |
| Menu Settings nhiều nhóm lựa chọn | Trung bình | Prefab + layout | UI Builder/UXML/USS | Thời gian chỉnh sửa/reuse |
| Shader/particle/3D effect tích hợp UI | Trung bình | Material/Canvas workflow | Cần thử rendering giải pháp cụ thể | Visual QA trên device |
| Editor tool dùng lại style | Trung bình | Dùng UI riêng hoặc IMGUI legacy | UI Toolkit phù hợp Editor | Tạo prototype Editor Window |
| Device FPS và memory | Rất cao | Cần profile | Cần profile | Build trên target yếu nhất |

**Không cộng điểm mù quáng:** nếu một yêu cầu **bắt buộc** như world-space input hay khả năng trên console không được đáp ứng, điểm cao ở styling/authoring không đủ để chọn hệ đó. Đánh giá rủi ro theo tính năng quan trọng nhất và có prototype xác minh.

## 16. Bài thực hành: cùng HUD, hai cách triển khai

**Bối cảnh:** game Unity có Player 5 HP, nhiệm vụ thu 3 vật phẩm và nút Start. Game cần HUD trên desktop và mobile, một menu Settings và thanh HP trên đầu một Enemy trong thế giới 3D. Đội ngũ cần quyết định uGUI hay UI Toolkit cho **HUD + Settings**, còn thanh HP world-space được đánh giá riêng.

### Dữ kiện yêu cầu

| Hạng mục | Điều kiện |
| --- | --- |
| Health | 5/5 ban đầu, cập nhật khi nhận damage |
| Objective | 0/3 → 3/3 khi nhặt vật phẩm |
| Nút Start | Chỉ bắt đầu một lần; disabled sau khi bắt đầu |
| Màn hình | 1920×1080, 1280×720, mobile dọc và landscape phù hợp |
| Input | Chuột, touch và tối thiểu một gamepad |
| Menu Settings | Có thể mở/đóng khi gameplay pause, không kích hoạt gameplay phía dưới |
| World-space UI | HP bar treo trên đầu Enemy, không che nhầm màn HUD |
| Chất lượng | Text đủ rõ, focus nhìn thấy, không mất UI ở safe area |
| Hiệu năng | So tương đương trên cùng Player build/thiết bị |
| Phiên bản | Ghi Editor, packages và graphics API trước khi kết luận |

### Phần A – Hai HUD tương đương

1. Tạo `DemoGameState`, gắn lên `GameState` trong scene; các nút/hit/pickup chỉ gọi API model.
2. Tạo uGUI Canvas với HealthText, CoinsText, StartButton và `UguiHudView`. Thiết lập `CanvasScaler`, anchors và EventSystem.
3. Tạo `Hud.uxml`, `Hud.uss`, `PanelSettings`, `UIDocument` và `ToolkitHudView`. Đảm bảo UXML element names khớp code.
4. Chạy **mỗi view một lần** với cùng model. Đừng để cả hai cùng bắt pointer khi benchmark input nếu không chủ đích.
5. Gửi một lần `TakeDamage(2)` và hai lần `CollectCoin()` sau Start; đối chiếu cả hai HUD hiển thị **HP 3/5, vật phẩm 2/3**.
6. Gửi thêm Start; đảm bảo không khởi chạy lại lượt hoặc tạo event lặp.
7. Disable/enable view, kiểm tra listeners được tháo/gắn lại đúng và UI lấy snapshot state mới.

### Phần B – Thiết kế thực tế

8. Thêm menu Settings có ba lựa chọn giả định: âm lượng, quality, language. Prototype theo hai cách và so workflow styling/tái sử dụng.
9. Khi mở Settings, khóa gameplay input, giữ UI input; điều hướng bằng chuột, touch và gamepad. Khi đóng, trả focus/input đúng chính sách.
10. Tạo HP bar trên Enemy di chuyển trong 3D. Trước tiên dùng **uGUI World Space Canvas**; nếu cân nhắc UI Toolkit, chỉ thử khi version thật có giải pháp world-space đáp ứng yêu cầu.
11. Kiểm tra resolution/safe area, tăng text độ dài 2×, đổi orientation, thử font thay thế và popup modal.
12. Profile số UI elements, layout/rebuild, allocations và memory trên Player build; đo cảnh UI tĩnh và cảnh thay đổi liên tục.
13. Ghi một **decision record** gồm công nghệ được chọn cho HUD, Settings và World-space UI, kèm lý do, kết quả test và fallback.

### Tự đối chiếu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Start ở Ready | Gameplay model bắt đầu một lần, Button bị disable |
| Damage(2) | HP hiển thị 3/5 ở cả hai view |
| Nhặt 2 vật phẩm | UI hiển thị 2/3, luật ở model |
| Tắt view rồi bật lại | View cập nhật dữ liệu hiện tại, không double subscribe |
| Resize | Các phần tử quan trọng không bị cắt |
| Language dài 2× | Text còn đọc được hoặc có scroll/layout hợp lý |
| Gamepad ở Settings | Focus/submit/cancel hoạt động, Player không tự di chuyển |
| Modal phủ lên HUD | Click không xuyên xuống lớp dưới |
| Enemy ở world-space | HP bar đúng vị trí/camera, không chiếm màn hình bất hợp lý |
| Benchmark | Có dữ liệu CPU/GPU/GC/memory theo cùng số elements |
| Build mobile/desktop | UI/input/render đúng trên thiết bị đích |

**Kết quả mong đợi là một quyết định có căn cứ**, không phải bắt buộc mọi người chọn cùng framework. Nếu uGUI đáp ứng tốt world-space và UI Toolkit giảm thời gian tạo menu Settings, **kết hợp hai hệ có thể hợp lý** khi kiểm soát được input/focus/sorting và vòng đời.

## 17. Câu hỏi ôn tập

1. Vì sao uGUI dựa trên GameObject còn UI Toolkit dựa trên Visual Tree tạo ra khác biệt workflow?
2. `CanvasScaler` khác `PanelSettings` ở cách cấu hình và phạm vi áp dụng như thế nào?
3. `RectTransform`/Layout Groups và USS Flex layout có những loại chi phí cập nhật nào?
4. Khi cần thanh HP trong không gian 3D, vì sao uGUI World Space Canvas thường là điểm xuất phát an toàn?
5. `UIDocument` làm nhiệm vụ gì, và vì sao `VisualElement` không phải MonoBehaviour?
6. `UXML` và `USS` khác nhau như cấu trúc và style ra sao?
7. UI Builder có lợi ích gì khi team cần tái sử dụng giao diện giữa nhiều menu?
8. `Button.onClick` của uGUI và `Button.clicked` của UI Toolkit được gắn/hủy theo lifecycle thế nào?
9. Vì sao không để UI trực tiếp cộng coins hoặc quyết định Game Over?
10. Khi dùng cả uGUI và UI Toolkit, input, focus và sorting có thể xung đột như thế nào?
11. Vì sao cùng một HUD trong Editor chạy tốt vẫn có thể lỗi ở mobile/gamepad?
12. Điều gì khiến UI Toolkit data binding/world-space của bản Unity mới không thể mặc định áp dụng cho project Unity cũ?
13. Lý do nào khiến nhiều lần thay text/layout tăng CPU dù game không có physics nặng?
14. Những dữ liệu benchmark nào cần có để chọn UI framework thay vì nghe nhận xét chung?
15. Khi nào nên giữ uGUI legacy thay vì migration sang UI Toolkit?
16. Accessibility và localization cần được kiểm tra ra sao trên mỗi target platform?

**Kết luận:** uGUI và UI Toolkit đều hữu ích nhưng có trọng tâm khác nhau. uGUI gắn với **Canvas, GameObject, prefab và world-space workflow**, trong khi UI Toolkit mạnh ở **visual tree, UXML/USS, UI Builder và tái sử dụng cấu trúc/style**, đặc biệt với menu và công cụ Editor. Chọn theo **yêu cầu bắt buộc, phiên bản Unity, loại UI, input, thiết bị và số đo**, giữ logic gameplay độc lập để có thể đổi view, và chỉ kết hợp hai hệ khi có chính sách ownership cho focus, sorting, performance và lifecycle.

