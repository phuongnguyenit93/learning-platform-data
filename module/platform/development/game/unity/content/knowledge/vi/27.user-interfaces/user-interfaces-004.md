# Xây dựng HUD, menu, inventory và hộp thoại trong Unity

## 1. Một giao diện game cần những phần nào?

Một màn chơi có thể cần **HUD** (HP, đạn, nhiệm vụ) hiển thị liên tục, **Pause Menu** để tạm dừng, **Inventory** để duyệt vật phẩm và **hộp thoại** để trình bày lời NPC. Nếu tất cả script cùng tự bật/tắt panel, đặt `Time.timeScale` và cập nhật Text mỗi frame, dự án dễ gặp lỗi: menu không đóng, UI hiện chồng, vật phẩm hiển thị số lượng cũ hoặc gamepad không chọn được nút.

Trong chương **Giao diện người dùng** của module **GAME_UNITY**, chúng ta xây dựng một hệ thống **giao diện có trạng thái**, gắn với scene/GameObject/prefab nhưng vẫn tách khỏi các quy tắc gameplay viết bằng C# và `MonoBehaviour`. Mục tiêu là người học có thể lắp HUD, menu, lưới inventory và hộp thoại vào một scene hoàn chỉnh, đồng thời kiểm tra khả năng sử dụng và hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

- Chọn giữa **uGUI (Canvas)** và **UI Toolkit**, hiểu Canvas, `RectTransform`, `CanvasScaler`, `EventSystem` và TextMeshPro.
- Tạo layout HUD, menu, inventory và dialogue có anchor, nhóm layout, safe area và thứ tự hiển thị phù hợp.
- Cập nhật HUD theo **sự kiện thay đổi dữ liệu**, không kéo toàn bộ gameplay vào script UI.
- Quản lý **một cửa sổ modal tại một thời điểm**, tạm dừng và khôi phục thời gian game an toàn.
- Hiển thị kho đồ từ **snapshot của gameplay**, nhận sự kiện chọn slot và chuyển lệnh về hệ thống inventory.
- Tạo hội thoại với `ScriptableObject`, nút Next/Skip và hiệu ứng hiện chữ theo **unscaled time**.
- Kiểm tra thao tác bằng chuột, cảm ứng, bàn phím, gamepad, nhiều tỉ lệ màn hình và Unity Profiler.

## 2. Chọn hệ thống UI và phân quyền dữ liệu

### 2.1. uGUI hay UI Toolkit?

| Tiêu chí | **uGUI / Unity UI** | **UI Toolkit** |
| --- | --- | --- |
| Cách dựng layout | `Canvas`, `RectTransform`, `Image`, `Button`, Layout Group | `UIDocument`, UXML, USS, `VisualElement` |
| Giao diện trong thế giới 3D | `World Space Canvas` là workflow phổ biến | Hỗ trợ và giới hạn phụ thuộc phiên bản/runtime workflow |
| HUD, pause, inventory, dialogue | Dễ lắp trực tiếp bằng prefab trong scene | Phù hợp với giao diện dạng danh sách/panel và style tái sử dụng |
| Input/focus | `EventSystem` + Input Module + Selectable | Event handling, focus và panel runtime của UI Toolkit |
| Tối ưu | Cần quan tâm Canvas rebuild, layout, overdraw | Cần quan tâm cấu trúc visual tree, style/layout updates |

Bài tập dùng **uGUI + TextMeshPro** để tạo ví dụ có thể gắn component trực tiếp trong Inspector. Nếu dự án dùng UI Toolkit, nguyên tắc **tách state, điều phối modal, cập nhật theo thay đổi, accessibility và kiểm thử** vẫn áp dụng; không trộn API uGUI `Image.fillAmount` vào `VisualElement`.

### 2.2. Data → Presenter → View

```text
Gameplay models (HP, ammo, item stacks, dialogue rules)
                      │
            thay đổi / phát sự kiện
                      ▼
       UI presenters / screen controller
          ├── HUD presenter
          ├── Inventory panel presenter
          ├── Dialogue presenter
          └── Modal screen controller
                      │
                      ▼
      uGUI Canvas: Image, TMP_Text, Button
                      │
             click / submit / cancel
                      ▼
     Gameplay command / inventory action / dialogue choice
```

**Nguồn sự thật** phải nằm trong gameplay model: UI không tự quyết định HP còn bao nhiêu, một item có dùng được hay không hoặc quest đã hoàn tất chưa. View nhận **dữ liệu để trình bày**; khi người chơi bấm nút, nó gửi **ý định** tới hệ thống sở hữu quy tắc. Cách tách này giúp bạn thay Canvas bằng UI Toolkit hoặc thay giao diện mobile mà không viết lại combat và inventory.

## 3. Dựng Canvas và hierarchy có thể mở rộng

Trong một scene `UiSystemsLab`, tạo Canvas bằng **GameObject → UI → Canvas** và một `EventSystem` (Unity thường tạo tự động khi thêm UI). Cấu trúc tham khảo:

```text
EventSystem                         (InputSystemUIInputModule hoặc module phù hợp)

UIRoot                              (Canvas, CanvasScaler, GraphicRaycaster)
└── SafeArea                         (RectTransform, ScreenSafeArea)
    ├── HUD                          (có thể luôn hiện)
    │   ├── HealthBar                (Image nền + Image Filled)
    │   ├── HealthText               (TextMeshProUGUI)
    │   ├── AmmoText                 (TextMeshProUGUI)
    │   └── InventoryButton          (Button)
    ├── PausePanel                   (CanvasGroup)
    │   ├── DimBackground            (Image)
    │   ├── ResumeButton             (Button)
    │   └── SettingsButton           (Button)
    ├── InventoryPanel               (CanvasGroup)
    │   ├── SlotGrid                 (GridLayoutGroup + các Slot prefab)
    │   ├── CapacityText             (TextMeshProUGUI)
    │   └── CloseButton              (Button)
    └── DialoguePanel                (CanvasGroup)
        ├── SpeakerText              (TextMeshProUGUI)
        ├── BodyText                 (TextMeshProUGUI)
        └── NextButton               (Button)
```

### 3.1. Canvas Render Mode

| Mode | Tác dụng | Điểm cần lưu ý |
| --- | --- | --- |
| **Screen Space - Overlay** | UI phủ màn hình, không phụ thuộc camera scene | Phù hợp HUD và menu đơn giản; không ẩn UI chỉ bằng Camera Culling Mask |
| **Screen Space - Camera** | Gắn với một camera, có plane distance và tương tác render phù hợp | Gán Render Camera; kiểm tra clipping/sorting |
| **World Space** | UI nằm trong thế giới như bảng tên trên đầu NPC | Kiểm tra khoảng cách, scale, raycaster và camera nhìn thấy |

Với lab này, chọn **Screen Space - Overlay**. `CanvasScaler` chọn **Scale With Screen Size**, **Reference Resolution = 1920 × 1080** và `Match Width Or Height` khởi đầu **0,5**. Đây là **mẫu thử cho landscape**, không phải thiết lập mặc định luôn tốt; ở game mobile portrait thường phải thiết kế bố cục riêng. CanvasScaler điều chỉnh tỉ lệ UI theo kích thước màn hình, **không tự sắp xếp các nút để tránh notch hoặc vùng chạm của ngón tay**.

### 3.2. Anchor, pivot và layout

- Thanh HP thường anchor **top-left**, nút Pause **top-right**, hotbar **bottom-center**.
- Panel modal nên có RectTransform căn giữa và nội dung không vượt safe area.
- `HorizontalLayoutGroup` và `VerticalLayoutGroup` giúp sắp các thành phần theo chiều; `GridLayoutGroup` phù hợp lưới slot.
- `ContentSizeFitter` và Layout Group có thể tranh quyền điều khiển cùng trục nếu gắn không hợp lý. Chỉ để một cơ chế làm chủ kích thước/vị trí trên từng chiều, kiểm tra layout khi nội dung dài.
- Với text bản địa hóa, tránh đặt chiều cao quá sát một dòng tiếng Anh; tiếng Việt có dấu, chữ dài hoặc bản dịch khác có thể làm tràn.

### 3.3. Safe area điện thoại bằng C#

Tạo `ScreenSafeArea.cs` và gắn lên RectTransform `SafeArea`, là **con trực tiếp của vùng root Canvas phủ toàn màn hình**:

```csharp
using UnityEngine;

namespace MiniRunner.UI
{
    [RequireComponent(typeof(RectTransform))]
    public sealed class ScreenSafeArea : MonoBehaviour
    {
        private RectTransform _rect;
        private Rect _lastSafe;
        private Vector2Int _lastScreenSize;

        private void Awake()
        {
            _rect = GetComponent<RectTransform>();
        }

        private void OnEnable()
        {
            Apply();
        }

        private void Update()
        {
            var currentSize = new Vector2Int(
                Screen.width, Screen.height);

            if (Screen.safeArea != _lastSafe ||
                currentSize != _lastScreenSize)
            {
                Apply();
            }
        }

        private void Apply()
        {
            if (_rect == null ||
                Screen.width <= 0 || Screen.height <= 0)
                return;

            Rect safe = Screen.safeArea;
            _rect.anchorMin = new Vector2(
                safe.xMin / Screen.width,
                safe.yMin / Screen.height);
            _rect.anchorMax = new Vector2(
                safe.xMax / Screen.width,
                safe.yMax / Screen.height);
            _rect.offsetMin = Vector2.zero;
            _rect.offsetMax = Vector2.zero;

            _lastSafe = safe;
            _lastScreenSize = new Vector2Int(
                Screen.width, Screen.height);
        }
    }
}
```

Mã giả định parent RectTransform **phủ toàn bộ vùng màn hình** và không bị Layout Group khác điều khiển anchor. `Screen.safeArea` tính theo pixel; quy đổi sang anchor 0–1 để UI nằm trong vùng tránh tai thỏ/notch. Nếu game hỗ trợ nhiều display, render target khác hoặc Canvas không full-screen, cần điều chỉnh cách đổi tọa độ.

## 4. Xây HUD phản ứng theo dữ liệu gameplay

Không nên để HUD đọc `GameObject.Find("Player")` rồi `GetComponent` mỗi frame. Trong ví dụ nhỏ, dùng một nguồn trạng thái phát sự kiện khi HP hoặc ammo đổi. Dự án thật có thể thay nguồn này bằng combat/weapon model hiện có.

### 4.1. HudState.cs — dữ liệu minh họa

```csharp
using System;
using UnityEngine;

namespace MiniRunner.UI
{
    public sealed class HudState : MonoBehaviour
    {
        [SerializeField, Min(1)] private int _maxHealth = 100;
        [SerializeField, Min(1)] private int _magazineSize = 12;

        public int Health { get; private set; }
        public int Ammo { get; private set; }
        public int MaxHealth => Mathf.Max(1, _maxHealth);
        public int MagazineSize => Mathf.Max(1, _magazineSize);

        public event Action Changed;

        private void Awake()
        {
            Health = MaxHealth;
            Ammo = MagazineSize;
        }

        public void ApplyDamage(int amount)
        {
            if (amount <= 0) return;
            SetHealth(Health - amount);
        }

        public void SetHealth(int value)
        {
            int next = Mathf.Clamp(value, 0, MaxHealth);
            if (next == Health) return;
            Health = next;
            Changed?.Invoke();
        }

        public void SetAmmo(int value)
        {
            int next = Mathf.Clamp(value, 0, MagazineSize);
            if (next == Ammo) return;
            Ammo = next;
            Changed?.Invoke();
        }
    }
}
```

`HudState` chỉ là **adapter mô phỏng số liệu** để người học chạy lab; không dùng một nguồn thứ hai để thay thế HP thật đang nằm trong combat controller. Với game thật, một nguồn gameplay duy nhất chịu trách nhiệm tính HP, cooldown và ammo; HUD lắng nghe sự kiện hoặc nhận snapshot từ nguồn đó.

### 4.2. HudPresenter.cs — hiển thị khi có thay đổi

```csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace MiniRunner.UI
{
    public sealed class HudPresenter : MonoBehaviour
    {
        [SerializeField] private HudState _state;
        [SerializeField] private Image _healthFill;
        [SerializeField] private TMP_Text _healthText;
        [SerializeField] private TMP_Text _ammoText;

        private void OnEnable()
        {
            if (_state != null)
            {
                _state.Changed -= Refresh;
                _state.Changed += Refresh;
            }
            Refresh();
        }

        private void Start()
        {
            // Đọc lại sau Awake của mọi component trong scene.
            Refresh();
        }

        private void OnDisable()
        {
            if (_state != null)
                _state.Changed -= Refresh;
        }

        private void Refresh()
        {
            if (_state == null) return;

            if (_healthFill != null)
                _healthFill.fillAmount =
                    (float)_state.Health / _state.MaxHealth;

            if (_healthText != null)
                _healthText.text =
                    $"{_state.Health}/{_state.MaxHealth}";

            if (_ammoText != null)
                _ammoText.text =
                    $"{_state.Ammo}/{_state.MagazineSize}";
        }
    }
}
```

**Thiết lập:** `HealthBar/Fill` là `Image` có **Type = Filled**, Fill Method phù hợp; kéo reference vào Presenter. Nếu Image là `Simple`, thay `fillAmount` có thể không tạo hiệu ứng mong muốn. Khi Player nhận 30 damage từ 100 HP, `HudState.ApplyDamage(30)` phát `Changed` và HUD hiển thị **70/100**, fill **0,7** mà không cần `Update()` để tự poll.

Để thêm thanh stamina, nhiệm vụ hoặc ammo dự trữ, nên mở rộng snapshot/sự kiện gameplay phù hợp thay vì để mỗi Text tự tìm dữ liệu. Khi có nhiều người chơi, mỗi HUD phải được **bind đúng Player**, không dùng singleton toàn cục mà bỏ qua ownership.

## 5. Điều phối menu, inventory và hộp thoại như các màn hình modal

**Modal** là màn hình nhận input ưu tiên, thường làm mờ hoặc chặn tương tác với gameplay bên dưới. Trong lab, ta chọn chính sách đơn giản: **chỉ một trong Pause/Inventory/Dialogue được mở**; mở màn hình bất kỳ sẽ pause gameplay và đóng các modal còn lại. Với game muốn dialogue vẫn chạy realtime, cần định nghĩa chính sách thời gian khác.

### 5.1. Ẩn panel đúng cách

Chỉ đặt `CanvasGroup.alpha = 0` **chưa đủ**: một `Button` không nhìn thấy có thể còn chặn raycast hoặc được gamepad chọn. Khi đóng, phải đổi **cả**:

- `alpha = 0` để không vẽ.
- `interactable = false` để không tương tác qua Selectable trong group.
- `blocksRaycasts = false` để không bắt con trỏ.

Đồng thời quản lý `EventSystem.currentSelectedGameObject`, vì nút của panel đã đóng có thể vẫn là phần tử đang được chọn.

### 5.2. UiScreenController.cs — một nơi duy nhất giữ trạng thái modal

```csharp
using UnityEngine;
using UnityEngine.EventSystems;

namespace MiniRunner.UI
{
    public enum UiScreen
    {
        Gameplay,
        Pause,
        Inventory,
        Dialogue
    }

    public sealed class UiScreenController : MonoBehaviour
    {
        [SerializeField] private CanvasGroup _pausePanel;
        [SerializeField] private CanvasGroup _inventoryPanel;
        [SerializeField] private CanvasGroup _dialoguePanel;
        [SerializeField] private EventSystem _eventSystem;
        [SerializeField] private GameObject _firstPauseButton;
        [SerializeField] private GameObject _firstInventoryButton;
        [SerializeField] private GameObject _firstDialogueButton;

        private UiScreen _screen = UiScreen.Gameplay;
        private bool _ownsPause;
        private float _previousTimeScale = 1f;

        public UiScreen CurrentScreen => _screen;

        private void Awake()
        {
            ApplyVisuals();
        }

        private void OnEnable()
        {
            ApplyVisuals();
        }

        public void OpenPause() => Change(UiScreen.Pause);
        public void OpenInventory() => Change(UiScreen.Inventory);
        public void OpenDialogue() => Change(UiScreen.Dialogue);
        public void CloseCurrent() => Change(UiScreen.Gameplay);

        private void Change(UiScreen next)
        {
            if (_screen == next) return;

            if (_screen == UiScreen.Gameplay &&
                next != UiScreen.Gameplay)
            {
                _previousTimeScale = Time.timeScale;
                _ownsPause = true;
            }

            if (next == UiScreen.Gameplay)
            {
                if (_ownsPause)
                    Time.timeScale = _previousTimeScale;
                _ownsPause = false;
            }
            else
            {
                Time.timeScale = 0f;
            }

            _screen = next;
            ApplyVisuals();
        }

        private void ApplyVisuals()
        {
            Show(_pausePanel, _screen == UiScreen.Pause);
            Show(_inventoryPanel, _screen == UiScreen.Inventory);
            Show(_dialoguePanel, _screen == UiScreen.Dialogue);

            if (_eventSystem == null) return;

            GameObject first = null;
            switch (_screen)
            {
                case UiScreen.Pause:
                    first = _firstPauseButton;
                    break;
                case UiScreen.Inventory:
                    first = _firstInventoryButton;
                    break;
                case UiScreen.Dialogue:
                    first = _firstDialogueButton;
                    break;
            }

            _eventSystem.SetSelectedGameObject(null);
            if (first != null)
                _eventSystem.SetSelectedGameObject(first);
        }

        private static void Show(CanvasGroup panel, bool visible)
        {
            if (panel == null) return;
            panel.alpha = visible ? 1f : 0f;
            panel.interactable = visible;
            panel.blocksRaycasts = visible;
        }

        private void OnDisable()
        {
            if (_ownsPause)
            {
                Time.timeScale = _previousTimeScale;
                _ownsPause = false;
            }
            _screen = UiScreen.Gameplay;
        }
    }
}
```

**Gắn Button On Click trong Inspector:** Resume và Close của Inventory gọi `CloseCurrent`; nút Inventory trên HUD gọi `OpenInventory`; phím Pause được lớp input gọi `OpenPause` hoặc `CloseCurrent` theo mode hiện tại. `UiScreenController` nên có reference `EventSystem` và các nút đầu tiên để gamepad biết điểm bắt đầu điều hướng.

**Giới hạn có chủ đích:** Mẫu quản lý `Time.timeScale` cho **một UI flow duy nhất**. Nếu game còn có slow-motion, cutscene, popup hệ thống hoặc multiplayer thì không để nhiều script cùng “sở hữu” pause: dùng một **PauseService/time-scale owner** với quy tắc quyền ưu tiên rõ ràng. `Time.timeScale = 0` không tự tắt âm thanh, input, mạng hoặc mọi coroutine; các hệ thống phải tuân theo chính sách pause riêng.

## 6. Inventory UI: hiển thị snapshot thay vì tự giữ vật phẩm

Inventory gameplay sở hữu **item ID, stack, maxStack, số ô, trọng lượng và quy tắc sử dụng**. UI chỉ cần một **snapshot trình bày** gồm icon, tên, số lượng và vị trí slot. Không lưu số lượng vật phẩm vào `TextMeshProUGUI.text` rồi dùng chuỗi đó làm nguồn dữ liệu để craft hoặc save.

### 6.1. Dựng SlotGrid

Tạo `SlotGrid` dùng `GridLayoutGroup` (ví dụ **4 cột × 3 hàng**) và tạo prefab `PFB_InventorySlot` gồm:

```text
PFB_InventorySlot                 (Button)
├── Icon                          (Image)
├── NameText                      (TMP_Text)
└── QuantityText                  (TMP_Text)
```

Chọn kích thước ô, khoảng cách, padding và layout phù hợp thiết bị. Với danh sách vật phẩm dài, dùng `ScrollRect` và tái sử dụng/pool các slot view nếu cần. **GridLayoutGroup không tự tạo 12 slot**: bạn cần tạo chúng trong hierarchy, instantiate từ prefab hoặc dùng một cơ chế data binding riêng.

### 6.2. ItemSlotUiData và InventorySlotView.cs

```csharp
using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace MiniRunner.UI
{
    public readonly struct ItemSlotUiData
    {
        public readonly string StableId;
        public readonly string DisplayName;
        public readonly Sprite Icon;
        public readonly int Quantity;

        public ItemSlotUiData(
            string stableId, string displayName,
            Sprite icon, int quantity)
        {
            StableId = stableId;
            DisplayName = displayName;
            Icon = icon;
            Quantity = quantity;
        }

        public bool IsEmpty =>
            string.IsNullOrEmpty(StableId) || Quantity <= 0;
    }

    public sealed class InventorySlotView : MonoBehaviour
    {
        [SerializeField] private Image _icon;
        [SerializeField] private TMP_Text _nameText;
        [SerializeField] private TMP_Text _quantityText;
        [SerializeField] private Button _button;

        private int _slotIndex;
        public event Action<int> Clicked;

        private void Awake()
        {
            if (_button != null)
                _button.onClick.AddListener(OnClicked);
        }

        public void Bind(int index, ItemSlotUiData item)
        {
            _slotIndex = index;
            bool filled = !item.IsEmpty;

            if (_icon != null)
            {
                _icon.sprite = filled ? item.Icon : null;
                _icon.enabled = filled && item.Icon != null;
            }

            if (_nameText != null)
                _nameText.text = filled
                    ? item.DisplayName ?? item.StableId : "";

            if (_quantityText != null)
                _quantityText.text = filled
                    ? $"×{item.Quantity}" : "";

            if (_button != null)
                _button.interactable = filled;
        }

        private void OnClicked()
        {
            Clicked?.Invoke(_slotIndex);
        }

        private void OnDestroy()
        {
            if (_button != null)
                _button.onClick.RemoveListener(OnClicked);
        }
    }
}
```

Với Unity Editor, đặt script MonoBehaviour `InventorySlotView` trong file `InventorySlotView.cs` và khai báo struct dữ liệu cạnh nó như ví dụ. Khi người chơi nhấn slot, script phát **slot index**, không tự trừ item; đó là yêu cầu để presenter/controller gửi tiếp cho gameplay.

### 6.3. InventoryPanelPresenter.cs

```csharp
using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;

namespace MiniRunner.UI
{
    public sealed class InventoryPanelPresenter : MonoBehaviour
    {
        [SerializeField] private InventorySlotView[] _slots;
        [SerializeField] private TMP_Text _capacityText;

        public event Action<int> SlotSelected;

        private void Awake()
        {
            if (_slots == null) return;
            foreach (InventorySlotView slot in _slots)
                if (slot != null)
                    slot.Clicked += OnSlotSelected;
        }

        public void Render(
            IReadOnlyList<ItemSlotUiData> snapshot,
            int usedSlots, int capacity)
        {
            if (_slots == null) return;

            for (int i = 0; i < _slots.Length; i++)
            {
                if (_slots[i] == null) continue;
                ItemSlotUiData item =
                    snapshot != null && i < snapshot.Count
                        ? snapshot[i] : default;
                _slots[i].Bind(i, item);
            }

            if (_capacityText != null)
                _capacityText.text =
                    $"Ô đã dùng: {usedSlots}/{capacity}";
        }

        private void OnSlotSelected(int slotIndex)
        {
            SlotSelected?.Invoke(slotIndex);
        }

        private void OnDestroy()
        {
            if (_slots == null) return;
            foreach (InventorySlotView slot in _slots)
                if (slot != null)
                    slot.Clicked -= OnSlotSelected;
        }
    }
}
```

**Nối với gameplay:** Sau khi hệ thống inventory thay đổi, một adapter lấy snapshot **đúng thứ tự slot**, tra icon/tên bằng catalog rồi gọi `InventoryPanelPresenter.Render(snapshot, usedSlots, capacity)`. Khi `SlotSelected(index)` xảy ra, controller yêu cầu inventory gameplay xử lý “chọn/dùng/chuyển item ở ô index”; gameplay có quyền từ chối vì cooldown, trang bị bị khóa hoặc stack đã thay đổi.

Ví dụ một kho 12 ô có **7 gỗ ở ô 0** và **3 đá ở ô 1**: UI vẽ hai biểu tượng và quantity, còn 10 ô trống. Khi nhặt thêm 2 gỗ, gameplay sửa stack thành 9 rồi phát sự kiện; Presenter render lại **9**, không dùng `quantityText.text` làm số liệu để tính toán. Nếu giao diện được ẩn bằng `CanvasGroup`, nó vẫn có thể nhận snapshot mới; khi mở lại phải hiển thị dữ liệu hiện thời.

**Một chi tiết của gamepad:** Trong mẫu, slot rỗng bị đặt `Button.interactable = false`; EventSystem thường không chọn được nút này. Nếu muốn người chơi điều hướng qua cả ô rỗng để di chuyển item, giữ Button tương tác và phân biệt **selected slot** với **item action**. Đây là lựa chọn về UX, không phải quy tắc inventory.

## 7. Hộp thoại: dữ liệu hội thoại và điều khiển tốc độ đọc

Hộp thoại có ít nhất ba trách nhiệm:

- **Dữ liệu:** ai nói, câu nói nào, portrait và điều kiện nhiệm vụ (nếu có).
- **Điều phối:** câu hiện tại, Next/Skip, kết thúc/nhánh lựa chọn và sự kiện quest.
- **Hiển thị:** tên nhân vật, text, animation xuất hiện và trạng thái nút.

Đừng dùng chuỗi text trên màn hình làm “trạng thái nhiệm vụ”; ở game nhiều ngôn ngữ, một câu hội thoại có thể thay đổi mà **stable dialogue ID/quest key** vẫn phải giữ nguyên.

### 7.1. DialogueDefinition.cs — ScriptableObject tạo nội dung

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.UI
{
    [Serializable]
    public sealed class DialogueLine
    {
        public string speaker;
        [TextArea(2, 5)] public string text;
    }

    [CreateAssetMenu(
        menuName = "MiniRunner/UI/Dialogue Definition")]
    public sealed class DialogueDefinition : ScriptableObject
    {
        [SerializeField] private DialogueLine[] _lines;

        public IReadOnlyList<DialogueLine> Lines => _lines;
    }
}
```

Tạo asset `DLG_VillageGuard.asset` có ba câu. Đây là mẫu **hội thoại tuyến tính**; trong production, nên dùng key localization, lựa chọn hội thoại/branch và điều kiện quest thay vì nối các câu tiếng Việt trực tiếp vào code.

### 7.2. DialoguePresenter.cs — hiện chữ theo unscaled time

```csharp
using System.Collections;
using TMPro;
using UnityEngine;

namespace MiniRunner.UI
{
    public sealed class DialoguePresenter : MonoBehaviour
    {
        [SerializeField] private UiScreenController _screens;
        [SerializeField] private TMP_Text _speakerText;
        [SerializeField] private TMP_Text _bodyText;
        [SerializeField, Min(1f)]
        private float _charactersPerSecond = 35f;

        private DialogueDefinition _conversation;
        private int _lineIndex;
        private Coroutine _typing;
        private bool _isOpen;

        public void Begin(DialogueDefinition conversation)
        {
            if (conversation == null ||
                conversation.Lines == null ||
                conversation.Lines.Count == 0 ||
                _screens == null ||
                _speakerText == null || _bodyText == null)
            {
                Debug.LogWarning(
                    "Thiếu dialogue data hoặc UI reference.", this);
                return;
            }

            StopTyping();
            _conversation = conversation;
            _lineIndex = 0;
            _isOpen = true;
            _screens.OpenDialogue();
            ShowLine();
        }

        public void Next()
        {
            if (!_isOpen) return;

            if (_typing != null)
            {
                // Bấm khi đang gõ: hiện toàn bộ dòng hiện tại.
                StopTyping();
                _bodyText.maxVisibleCharacters = int.MaxValue;
                return;
            }

            _lineIndex++;
            if (_lineIndex >= _conversation.Lines.Count)
            {
                End();
                return;
            }
            ShowLine();
        }

        private void ShowLine()
        {
            DialogueLine line = _conversation.Lines[_lineIndex];
            _speakerText.text =
                line != null ? line.speaker ?? "" : "";
            _bodyText.text =
                line != null ? line.text ?? "" : "";
            _bodyText.maxVisibleCharacters = 0;
            _bodyText.ForceMeshUpdate();

            int total = _bodyText.textInfo.characterCount;
            if (total > 0)
                _typing = StartCoroutine(Reveal(total));
        }

        private IEnumerator Reveal(int total)
        {
            float progress = 0f;
            while (progress < total)
            {
                progress +=
                    _charactersPerSecond * Time.unscaledDeltaTime;
                _bodyText.maxVisibleCharacters =
                    Mathf.Min(total, Mathf.FloorToInt(progress));
                yield return null;
            }

            _bodyText.maxVisibleCharacters = int.MaxValue;
            _typing = null;
        }

        private void StopTyping()
        {
            if (_typing == null) return;
            StopCoroutine(_typing);
            _typing = null;
        }

        public void End()
        {
            if (!_isOpen) return;
            StopTyping();
            _isOpen = false;
            _conversation = null;
            if (_screens != null &&
                _screens.CurrentScreen == UiScreen.Dialogue)
                _screens.CloseCurrent();
        }

        private void OnDisable()
        {
            End();
        }
    }
}
```

**Cách nối:** `NextButton.onClick` gọi `DialoguePresenter.Next`. Khi tương tác NPC **được gameplay xác nhận hợp lệ** (đúng cự ly, chưa combat, đúng quest), gameplay gọi `Begin(dialogueDefinition)`. Mẫu hiện toàn bộ câu nếu người chơi nhấn Next trong lúc chữ đang xuất hiện; nhấn lần nữa mới chuyển câu. Sau câu cuối, dialogue đóng và `UiScreenController` khôi phục tốc độ game trước khi modal mở.

**Tại sao dùng `TMP_Text.maxVisibleCharacters`?** Nó ẩn/hiện ký tự đã được layout mà không phải gán liên tục `text.Substring(0,n)` mỗi frame; tránh lỗi cắt ngang rich-text markup như `<color>...`. Tuy vậy, các ngôn ngữ có ký tự tổ hợp, emoji nhiều code point, RTL và font fallback cần **kiểm thử bản địa hóa thật**; không mặc định mọi grapheme đều hiển thị hoàn hảo theo một tốc độ.

Trong demo `Time.timeScale = 0` khi thoại mở, nên dùng **`Time.unscaledDeltaTime`** để chữ vẫn chạy. Nếu hiệu ứng typewriter làm chậm việc đọc hoặc gây khó chịu, thêm nút **Show Full Text** và lựa chọn **Instant Text** trong Settings. Với hội thoại có lựa chọn, nút Choice phải gửi **choice ID** cho game logic, không chỉ thay nội dung màn hình.

## 8. Input và focus: chuột, cảm ứng, bàn phím, gamepad

Một giao diện dùng được bằng chuột chưa chắc điều khiển được bằng gamepad. Phải có **EventSystem** và **Input Module** tương ứng với cấu hình Input System của project:

- **Input System mới:** dùng `InputSystemUIInputModule`, ánh xạ các action điều hướng, Submit, Cancel và Point/Click phù hợp thiết bị.
- **Legacy Input Manager:** có thể dùng `StandaloneInputModule` ở dự án cũ.
- Không để hai UI Input Module cùng tranh quyền xử lý sự kiện trên một `EventSystem` chỉ vì vừa cài package mới.

**Focus/select:** Khi mở Pause, gọi `SetSelectedGameObject` với nút Resume. Khi đóng, xóa lựa chọn của panel ẩn; khi mở Inventory, chọn nút đầu phù hợp. `Button Navigation` có thể để Automatic trong layout đơn giản, nhưng lưới slot phức tạp thường cần **Explicit Navigation** để tránh focus nhảy bất ngờ.

**Cancel/Back:** Tầng điều phối input quyết định hành động:

| Trạng thái | Nút Cancel/Back | Thao tác pointer |
| --- | --- | --- |
| Gameplay | Mở Pause | Tương tác gameplay theo input map |
| Pause | Resume | Click Resume/Settings |
| Inventory | Đóng kho | Click slot/chọn hành động/Close |
| Dialogue | Theo thiết kế: skip, đóng hoặc không cho hủy lúc bắt buộc | Click Next/Choice |

Nếu modal đã mở, gameplay action map nên được tắt hoặc chặn theo state; **`Time.timeScale = 0` không tự chặn input**. Nếu có con trỏ bị khóa trong FPS, mở UI cần thả cursor và đặt lại chính sách cursor lock khi đóng; trên gamepad, không bắt người chơi dùng chuột mới chọn được nút.

## 9. Layout theo màn hình, chữ và accessibility

### 9.1. Ba mức thử màn hình

| Màn hình | Rủi ro | Kiểm tra |
| --- | --- | --- |
| **16:9 landscape** | Bố cục baseline | Khoảng cách HUD, số cột inventory, nút Pause |
| **21:9 ultrawide** | HUD dồn sát hai cạnh rất xa | Anchor top-left/top-right, khoảng trống center |
| **9:16 portrait / mobile** | Inventory 4 cột quá rộng, text thoại tràn, ngón tay che nút | Layout dọc, kích thước chạm, safe area |

`CanvasScaler` giúp scale UI nhưng **không tạo responsive layout tự động** khi đổi orientation. Khi cần, có thể dùng layout riêng cho portrait/landscape hoặc một controller đổi số cột/grid và bố cục dựa trên chiều rộng có thể sử dụng.

### 9.2. Thông tin không chỉ dựa vào màu

- Thanh HP vừa có **fill**, vừa có số `70/100`; khi HP thấp, thêm icon/hình/pulse vừa phải thay vì chỉ đổi xanh thành đỏ.
- Ô inventory có icon, số lượng và tên/tooltip; vật phẩm hiếm không chỉ khác nhau ở hue.
- Nút disabled cần trạng thái không tương tác và lý do nếu hành động quan trọng bị khóa.
- Dialogue phải có font size đọc được, tương phản trên nền sáng/tối và chức năng hiện ngay toàn bộ dòng.
- Có lựa chọn giảm animation mạnh/flash, giữ tương tác bằng keyboard/gamepad và không để UI decor bắt raycast.

Với nội dung người chơi nhập vào, xem xét escape/sanitize rich text, giới hạn độ dài và layout; không hiển thị dữ liệu bên ngoài chưa kiểm soát như markup đáng tin cậy.

## 10. Hiệu năng UI: chỉ cập nhật khi cần

| Vấn đề | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| Canvas rebuild liên tục | Đổi text, Layout Group/RectTransform quá thường xuyên | Cập nhật khi dữ liệu thay đổi; tách Canvas động khỏi nền tĩnh khi hữu ích |
| Nhiều slot inventory gây lag | Tạo/hủy ô mỗi lần mở, quá nhiều layout calculations | Tái sử dụng slot view; cân nhắc pooling/virtualization |
| GC tăng khi HP đổi liên tục | Format string/new object mỗi frame | Không poll mỗi frame; gộp các thay đổi nếu cần |
| Text bị layout sai khi đổi ngôn ngữ | Fixed size quá chật, font fallback thiếu | Test localization, auto sizing trong giới hạn hợp lý |
| Input chạm qua panel ẩn | Chỉ đặt alpha 0 nhưng blocksRaycasts vẫn true | Cập nhật cả alpha/interactable/blocksRaycasts |
| UI luôn vẽ trên game dù đang ẩn | Renderer/Canvas còn active hoặc group alpha vẫn khiến chi phí khác tồn tại | Profile và cân nhắc deactivate panel nếu không cần update ngầm |
| Text/dialogue đứng im khi pause | Typewriter dùng `Time.deltaTime` với timeScale 0 | Dùng `Time.unscaledDeltaTime` cho UI cần tiếp tục |
| Nút không nhận gamepad | Chưa có EventSystem/Input Module hoặc không có selected button | Kiểm tra Submit/Cancel/navigation và focus |

**Không tối ưu mù:** Với một HUD gồm 3 Text và 1 thanh HP, tách 10 Canvas thường không hợp lý. Chỉ tách vùng có tần suất cập nhật/độ phức tạp khác nhau khi **Profiler xác nhận** nó có ích. Đo `CPU Usage`, `UI` và Frame Debugger trong Play Mode, sau đó so sánh bản build trên thiết bị đích.

Một quy tắc hữu ích cho `LayoutGroup`: thay nội dung nhiều ô liên tiếp, rồi để hệ thống layout thực hiện cập nhật vào pha thích hợp; hạn chế gọi `Canvas.ForceUpdateCanvases()` hoặc rebuild layout thủ công lặp trong vòng lặp slot nếu không thật sự cần.

## 11. Lắp hoàn chỉnh một luồng gameplay

**Scene thực hành:** MiniRunner Arena có Player với **100 HP**, một súng **12 viên/băng**, một inventory **12 ô**, NPC gác làng có **3 câu thoại**. Game dùng uGUI, TextMeshPro và Input System mới.

Thực hiện theo trình tự:

1. **Tạo Canvas:** `UIRoot` Screen Space - Overlay, CanvasScaler Scale With Screen Size 1920 × 1080; `SafeArea` có `ScreenSafeArea`; thêm EventSystem đúng Input Module.
2. **Tạo HUD:** HealthBar Image Filled và hai TMP_Text. Gắn `HudState` vào GameObject Player test, gắn `HudPresenter` vào HUD và kéo các reference.
3. **Tạo ba panel:** PausePanel, InventoryPanel, DialoguePanel. Mỗi panel có `CanvasGroup`; gắn `UiScreenController` lên UI root và gán nút chọn đầu tiên.
4. **Tạo lưới inventory:** 12 prefab slot trong `GridLayoutGroup`, gắn `InventorySlotView` và `InventoryPanelPresenter`. Tạo snapshot kiểm thử gồm gỗ ×7, đá ×3 và 10 ô trống; kiểm tra icon/số lượng.
5. **Nối inventory thật:** Thay snapshot test bằng adapter nghe sự kiện từ inventory gameplay; UI phát `SlotSelected(index)` và gameplay xác minh mọi thao tác dùng/chuyển.
6. **Tạo thoại:** asset `DLG_VillageGuard` với 3 dòng. Gắn `DialoguePresenter`, nối nút Next; chỉ gọi Begin khi hệ tương tác NPC cho phép.
7. **Nối nút:** HUD Inventory → OpenInventory; inventory Close và Pause Resume → CloseCurrent; dialogue Next → Next. Nút Pause từ Input Action gọi OpenPause/CloseCurrent theo trạng thái.
8. **Test pause:** Bắt đầu từ `Time.timeScale = 1`, mở Inventory rồi thoại, đóng modal. Xác nhận gameplay dừng đúng lúc, UI tiếp tục xử lý input và tốc độ được khôi phục.
9. **Test layout:** 16:9, 21:9 và 9:16; quan sát notch, tên item dài, cột slot, thanh HP và vị trí nút.
10. **Đo Profiler:** Thử thay HP 100 lần, render lại inventory 100 lần so với chỉ cập nhật khi có event; xác nhận không có Canvas rebuild hoặc GC tăng không cần thiết.

### Ma trận kiểm thử PlayMode

| Ca | Bước thử | Kết quả mong đợi |
| --- | --- | --- |
| A | Player từ 100 HP nhận 30 damage | HUD hiển thị **70/100**, thanh fill **0,7** |
| B | Đổi ammo từ 12 xuống 5 | TMP_Text hiển thị **5/12** |
| C | Mở Pause | Panel Pause visible, Inventory/Dialogue ẩn, game paused |
| D | Từ Gameplay mở Inventory, đóng bằng Cancel | Trả về Gameplay, thời gian khôi phục |
| E | Mở Dialogue và nhấn Next khi chữ chưa hiện hết | Hiện hết câu hiện tại trước, nhấn tiếp mới sang câu mới |
| F | Hộp thoại 3 câu đến kết thúc | Đóng panel, trả về mode Gameplay của demo |
| G | Thay một stack 7 gỗ thành 9 gỗ | UI cập nhật snapshot, không sửa số liệu từ TMP_Text |
| H | Nhấn slot rỗng | Không gọi hành động dùng vật phẩm trong mẫu |
| I | Mở menu bằng gamepad | Có nút được chọn và điều hướng/Submit hợp lệ |
| J | CanvasGroup.alpha = 0, nhưng blocksRaycasts = true (thử lỗi) | Phát hiện input bị chặn; sửa đồng bộ cả 3 thuộc tính |
| K | Xoay điện thoại landscape → portrait | SafeArea và layout không che nút thiết yếu |
| L | Đóng UI root khi pause | `OnDisable` khôi phục timeScale đã lưu |
| M | Thử scene reload nhiều lần | Không nhân đôi listener hoặc tồn dư modal/panel |
| N | Text dài và localization | Không cắt chữ, giữ vùng click và focus hợp lý |

## 12. Bài tập số và tình huống thiết kế

**Đề bài 1 — HUD:** Player có **120 HP tối đa**, sau hai lần nhận damage **15** và **35**. Tính HP còn lại và `Image.fillAmount`. Nếu HUD hiển thị `70/120` nhưng model trả `80`, đâu là nguồn dữ liệu cần kiểm tra trước?

**Đề bài 2 — Inventory:** Kho có **3 hàng × 4 cột**, đang có gỗ ×7 ở ô 0, đá ×3 ở ô 1 và kiếm ×1 ở ô 6. Bao nhiêu slot đang dùng, bao nhiêu slot trống? Nếu giao diện chọn ô 6 và người chơi nhấn “Use”, UI có được tự trừ một kiếm không?

**Đề bài 3 — UI khi pause:** Player đang trong slow-motion `Time.timeScale = 0,5`. Mở Inventory (policy pause về 0) rồi đóng. Nếu code cứ khôi phục `Time.timeScale = 1`, điều gì sai? Đoạn `UiScreenController` khôi phục thành giá trị nào?

**Đề bài 4 — Typewriter:** Hộp thoại có **70 ký tự TMP đếm được**, tốc độ **35 ký tự/giây**. Thời gian lý tưởng để hiện hết là bao lâu? Nếu `Time.timeScale = 0`, cần dùng delta time nào?

**Đề bài 5 — Safe area:** Màn hình **1080 × 2400 px** có vùng an toàn `Rect(x=0, y=100, width=1080, height=2200)`. Tính `anchorMin.y` và `anchorMax.y` xấp xỉ cho `ScreenSafeArea`.

### Tự đối chiếu

- **HUD:** `120 - 15 - 35 = 70`; fill `70/120 ≈ 0,5833`. Nếu model trả 80 còn UI hiện 70, kiểm tra **thời điểm snapshot/event, bind và Refresh**; không sửa text để “chữa” trạng thái sai.
- **Inventory:** `3 × 4 = 12` slot; 3 slot đang dùng, **9 slot trống**. UI chỉ gửi yêu cầu dùng item ở slot 6; gameplay kiểm tra vật phẩm, cooldown, quyền sử dụng và cập nhật model.
- **Pause:** Lưu tốc độ trước modal là **0,5**, khôi phục lại **0,5**, không ép về 1. Nếu nhiều hệ thống quản lý timeScale, cần PauseService thống nhất.
- **Typewriter:** `70 / 35 = 2` giây lý tưởng nếu không bị bấm skip và không có pause của presentation; dùng **unscaledDeltaTime** để chữ tiếp tục hiện khi timeScale bằng 0.
- **Safe area:** `anchorMin.y = 100/2400 ≈ 0,0417`; `anchorMax.y = (100+2200)/2400 ≈ 0,9583`. Với safe area phủ trọn chiều ngang, X chạy từ **0 đến 1**.

## 13. Lỗi thường gặp và phương án sửa

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| HUD chỉ đúng khi mở scene lần đầu | Presenter không subscribe hoặc bind sai vòng đời | Đăng ký `Changed` trong OnEnable, gỡ trong OnDisable, Refresh ban đầu |
| Hai menu cùng xuất hiện | Các panel tự bật/tắt không qua state chung | Một UiScreenController điều phối modal |
| Game đứng mãi sau khi đóng menu | Quên khôi phục timeScale hoặc UI root bị disable bất ngờ | Ghi tốc độ cũ, cleanup trong OnDisable, kiểm tra pause owner |
| Button vô hình chặn chạm | Chỉ đặt CanvasGroup.alpha = 0 | Đồng bộ interactable và blocksRaycasts |
| Nút không nhận gamepad | Thiếu InputSystemUIInputModule, action map UI hoặc selected button | Kiểm tra EventSystem, navigation và focus |
| Hộp thoại ngừng viết chữ khi pause | Dùng `Time.deltaTime` | Dùng `Time.unscaledDeltaTime` cho presentation |
| Chữ hiện từng phần làm hỏng rich text | Dùng substring cắt qua tag | TMP maxVisibleCharacters, test font/localization |
| Inventory mất icon sau scene change | Presenter giữ reference asset/UI đã unload hoặc không bind model mới | Thiết lập ownership/catalog và rebind khi đổi scene |
| Inventory hiện số lượng cũ | View làm nguồn dữ liệu hoặc không render khi model đổi | Luồng model → snapshot → presenter, có event rõ |
| UI bị cắt trên điện thoại | Chỉ dùng CanvasScaler, không safe area/bố cục dọc | Screen.safeArea, anchor và test aspect |
| Layout giật, GC cao | Thay Text/layout mỗi frame, instantiate slot liên tục | Cập nhật theo event, reuse/pool view, profile Canvas rebuild |
| Một popup đóng nhưng vẫn còn listener | Không unsubscribe các sự kiện trên model/button | Ghép subscribe/unsubscribe theo vòng đời owner |
| Text dịch sang tiếng khác bị tràn | Cột/nút đặt fixed size theo một ngôn ngữ | Localization testing, wrapping, responsive layouts |

## 14. Tổng kết và tài liệu Unity

Một giao diện Unity dễ mở rộng nên tuân theo bốn nguyên tắc:

1. **Dữ liệu thuộc gameplay:** HUD, inventory và thoại chỉ hiển thị kết quả hay gửi lệnh; không tự tính HP/stack/quest từ text đang render.
2. **Một điều phối modal:** Pause, Inventory và Dialogue có trạng thái, input focus, visibility và chính sách thời gian rõ ràng.
3. **Responsive từ hierarchy:** CanvasScaler, anchor, layout group, safe area và text phù hợp nhiều thiết bị, không trông chờ scale tự giải quyết mọi bố cục.
4. **Tối ưu theo thay đổi:** subscribe sự kiện, giảm cập nhật canvas không cần thiết, kiểm tra pointer/gamepad và đo hiệu năng trong build.

### Tài liệu Unity chính thức

- [Unity Manual — Canvas](https://docs.unity3d.com/Manual/class-Canvas.html)
- [Unity Manual — Canvas Scaler](https://docs.unity3d.com/Manual/script-CanvasScaler.html)
- [Unity Manual — Designing UI for Multiple Resolutions](https://docs.unity3d.com/Manual/HOWTO-UIMultiResolution.html)
- [Unity Scripting API — CanvasGroup](https://docs.unity3d.com/ScriptReference/CanvasGroup.html)
- [Unity Scripting API — Screen.safeArea](https://docs.unity3d.com/ScriptReference/Screen-safeArea.html)
- [Unity Manual — Input System UI Support](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/UISupport.html)
- [Unity Scripting API — EventSystem.SetSelectedGameObject](https://docs.unity3d.com/ScriptReference/EventSystems.EventSystem.SetSelectedGameObject.html)
- [Unity TextMeshPro — TMP_Text.maxVisibleCharacters](https://docs.unity3d.com/Packages/com.unity.textmeshpro@3.0/api/TMPro.TMP_Text.html)
- [Unity Manual — UI Toolkit runtime UI](https://docs.unity3d.com/Manual/UIE-get-started-with-runtime-ui.html)
- [Unity Manual — UI optimization](https://docs.unity3d.com/Manual/UIE-performance.html)
