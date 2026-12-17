# Tách giá trị đang chỉnh khỏi giá trị đã lưu để hỗ trợ Áp dụng và Hủy trong Unity UI Toolkit

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, viết C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Menu cài đặt là một phần của hệ gameplay: người chơi cần thử chọn âm lượng, kiểu điều khiển hay tùy chọn hiển thị mà **không vô tình thay đổi cấu hình chính thức** khi chưa xác nhận.

Bài thuộc chương **Menu với UI Toolkit** và giải quyết trực tiếp tình huống: người chơi chỉnh vài trường, bấm **Áp dụng** để chấp nhận hoặc **Hủy** để trở lại các giá trị trước khi mở menu.

Sau bài, bạn có thể:

1. Phân biệt **giá trị đang chỉnh (draft)**, **giá trị đang áp dụng (applied)** và **giá trị đã lưu bền vững (persisted/saved)**.
2. Xác định chính xác ý nghĩa các nút **Áp dụng**, **Hủy**, **Mặc định** và thao tác đóng menu.
3. Thiết kế UXML/USS với `UIDocument`, `Slider`, `Toggle`, `Button` và `Label` cho runtime UI Toolkit.
4. Đưa các thay đổi control vào **bản nháp**, không gọi API gameplay hoặc `PlayerPrefs.Set*` trong mỗi callback.
5. Đồng bộ UI từ dữ liệu bằng `SetValueWithoutNotify`, tránh vòng event không mong muốn.
6. Phát hiện thay đổi chưa áp dụng (dirty state), xác thực dữ liệu và xử lý rollback khi có preview.
7. Lưu đúng lúc, đọc lại cài đặt khi chạy game và quản lý vòng đời đăng ký sự kiện.
8. Kiểm thử các đường mở, sửa, Hủy, Áp dụng, khôi phục mặc định, đổi scene và khởi động lại game.

## 1. Vì sao không ghi thẳng khi người chơi kéo Slider?

Giả sử game có menu âm thanh:

- Âm lượng đang sử dụng: **80%**.
- Người chơi mở menu, kéo thanh trượt xuống **25%**.
- Người chơi nghĩ lại và nhấn **Hủy**.

Nếu callback `Slider` đã gọi `PlayerPrefs.SetFloat` và `AudioListener.volume = 0.25f`, âm lượng trong game và dữ liệu lưu đã bị thay đổi **trước khi Hủy**. Nút Hủy lúc này không thể chỉ đóng panel; nó phải biết giá trị ban đầu để phục hồi, và nhiều cài đặt khác có thể đã bị tác động.

Giải pháp đơn giản hơn cho menu có nút Áp dụng/Hủy là tách:

| Trạng thái | Ý nghĩa | Ai có quyền sửa? |
| --- | --- | --- |
| **Persisted/Saved** | Dữ liệu đã được yêu cầu ghi vào hệ lưu, dùng cho lần mở game sau | Tầng lưu trữ khi xác nhận |
| **Applied/Committed** | Cài đặt **hiện đang có hiệu lực** trong game | Hệ quản lý cài đặt khi Apply hoặc khởi động |
| **Draft/Pending** | Bản sao đang được người chơi chỉnh trong form | Các callback UI |

Ví dụ:

| Thời điểm | Saved | Applied | Draft |
| --- | ---: | ---: | ---: |
| Khởi động game sau khi đọc lưu | 0,80 | 0,80 | — |
| Mở menu | 0,80 | 0,80 | 0,80 |
| Kéo slider xuống 0,25 | 0,80 | 0,80 | **0,25** |
| Bấm Hủy | 0,80 | 0,80 | Bỏ, quay về 0,80 |
| Mở lại, chỉnh 0,40 rồi Áp dụng | **0,40** | **0,40** | 0,40 |

Bảng mô tả **chế độ không preview**: giá trị trong runtime chỉ thay đổi khi Áp dụng. Một số game muốn nghe thử âm lượng khi kéo slider; đó là **chế độ preview có hoàn tác**, được tách riêng ở mục 9.

### Ba bất biến nên giữ

1. **Sửa UI không được tự lưu:** `DraftChanged ≠ PersistedChanged`.
2. **Hủy không thay đổi cấu hình đã áp dụng:** `Cancel ⇒ Applied' = Applied`.
3. **Áp dụng chỉ dùng dữ liệu hợp lệ:** `Validate(Draft) ⇒ Apply(Draft)`; nếu không hợp lệ, thông báo lỗi và giữ menu mở.

Khi **Apply** được thiết kế là “áp dụng và lưu”, quá trình lưu phải có chính sách lỗi riêng: một API lưu cài đặt đơn giản không nhất thiết bảo đảm giao dịch ghi đĩa nguyên tử hoặc có thể xác nhận đã bền vững ngay.

## 2. Một luồng trạng thái rõ ràng cho menu

```mermaid
flowchart TD
    A["Game khởi động"] --> B["Đọc Saved; chuẩn hóa dữ liệu"]
    B --> C["Applied = Saved; áp vào runtime"]
    C --> D["Mở menu: Draft = bản sao Applied"]
    D --> E["Người chơi sửa Slider/Toggle"]
    E --> F["Chỉ cập nhật Draft + Dirty UI"]
    F --> G{"Người chơi chọn gì?"}
    G -->|"Áp dụng"| H["Validate Draft"]
    H -->|"Hợp lệ"| I["Áp runtime; yêu cầu lưu; cập nhật Applied"]
    H -->|"Lỗi"| E
    I --> D
    G -->|"Hủy / Back"| J["Bỏ Draft; giữ Applied; đóng menu"]
    G -->|"Mặc định"| K["Nạp defaults vào Draft, chưa Apply"]
    K --> F
```

**Tách dữ liệu và tương tác** ngay từ đầu giúp xử lý được một số câu hỏi thường khó khi code trực tiếp trong UI:

- Nhấn **Mặc định** có lưu ngay không? **Không** trong thiết kế bài này; chỉ điền giá trị mặc định vào Draft.
- Đóng menu bằng nút **X** khác bấm Hủy không? **Không**: đều bỏ bản nháp trong chế độ không preview.
- Khi người chơi bấm Áp dụng rồi tiếp tục chỉnh mà chưa đóng menu thì sao? **Applied đã là mốc mới**, những thay đổi sau đó vẫn chỉ là Draft.
- Khi Hủy sau lần Áp dụng đầu tiên thì quay về giá trị nào? Quay về **Applied mới nhất**, không phải giá trị khi game khởi động.
- Có cần nút Áp dụng luôn tương tác không? Có thể **vô hiệu hóa khi Draft không khác Applied**, giúp người dùng hiểu trạng thái.

### Một mô hình dữ liệu cho nhiều trường

Thay vì cất ba biến tách rời ở mỗi slider, tạo một cấu trúc cài đặt:

```csharp
[System.Serializable]
public struct GameOptions
{
    public float masterVolume;
    public bool showHints;
}
```

Đây là **ví dụ dữ liệu**; mã đầy đủ ở mục 7 đặt cấu trúc tương tự bên trong một controller. Khi dùng `struct` gồm kiểu giá trị đơn giản, phép gán `draft = applied` tạo một bản sao độc lập. Với cấu hình có `List`, `Dictionary`, class con hoặc asset references, phép gán có thể chỉ chia sẻ **tham chiếu**, cần chiến lược deep copy/immutable snapshot ở mục 10.

## 3. Chọn quyền sở hữu cài đặt: UI chỉ là nơi chỉnh

Kiến trúc dễ bảo trì có ba tầng:

```text
[OptionsView / UI Toolkit]
  UXML, USS, Slider, Toggle, Buttons, Label
             │  user intent / edit draft
             ▼
[OptionsController / SettingsService]
  Applied, Draft, Validate, Dirty, Apply, Cancel
             │                 │
             ▼                 ▼
[Runtime Systems]         [Persistence]
  Audio, Controls,           PlayerPrefs /
  Accessibility, HUD         JSON / Cloud...
```

- **View** hiển thị dữ liệu và phát sự kiện tương tác; không tự ghi file lưu.
- **Controller** sở hữu phiên chỉnh sửa: bắt đầu từ bản sao Applied, xử lý Apply/Cancel và tình trạng dirty.
- **Runtime systems** thay đổi âm lượng, điều khiển hoặc hiển thị khi nhận cấu hình đã áp dụng.
- **Persistence** chịu trách nhiệm đọc/ghi dữ liệu cho các phiên chơi sau.

Với game nhỏ, có thể đặt controller và persistence trong **một script** để học rõ luồng. Khi phát triển sản phẩm, nên đưa dữ liệu và cơ chế lưu vào service độc lập để cài đặt được áp dụng ngay **khi game khởi động**, dù người chơi chưa mở menu.

### Định nghĩa hợp đồng từng nút

| Thao tác | Draft | Applied | Persisted | Menu |
| --- | --- | --- | --- | --- |
| **Mở** | Sao chép Applied | Giữ nguyên | Giữ nguyên | Hiện |
| **Sửa control** | Thay đổi | Giữ nguyên | Giữ nguyên | Hiện |
| **Áp dụng** | Chuẩn hóa và đồng bộ | Đổi sang Draft hợp lệ | Yêu cầu lưu bản đã áp dụng | Ở lại |
| **Hủy / Back** | Đặt lại bằng Applied | Giữ nguyên | Giữ nguyên | Đóng |
| **Mặc định** | Đặt về defaults | Giữ nguyên | Giữ nguyên | Hiện |
| **Thoát game khi chưa Apply** | Bỏ | Giữ theo trạng thái hiện tại | Không ghi bản nháp | Thoát theo flow |

**Chính sách của bài:** sau Apply, menu **vẫn mở** để người chơi tiếp tục chỉnh. Nhiều game muốn đóng ngay sau Apply, cũng hợp lệ nếu mô tả rõ. Tránh thay đổi hành vi tùy từng nút mà không thống nhất UX.

## 4. Chuẩn bị UI Toolkit runtime trong scene Unity

Bài sử dụng **UI Toolkit runtime**, không phải `Canvas`, `RectTransform` hay `CanvasGroup` của uGUI.

### Các thành phần cần có

1. Tạo một **Panel Settings asset** phù hợp với project và target platform.
2. Tạo một **UXML Visual Tree Asset** (`OptionsMenu.uxml`) mô tả các control.
3. Tạo một **USS stylesheet** (`OptionsMenu.uss`) định nghĩa layout và trạng thái hình ảnh.
4. Tạo GameObject `OptionsUI`, gắn `UIDocument`, gán Panel Settings và **Source Asset = OptionsMenu.uxml**.
5. Gắn `OptionsMenuController` (mục 7) lên cùng GameObject.
6. Đảm bảo hệ thống **input/navigation của runtime UI Toolkit** đã được cấu hình cho phiên bản Unity và Input System/legacy input mà dự án sử dụng.

Trong một số phiên bản Unity, UI Builder giúp tạo UXML/USS bằng giao diện trực quan; các lựa chọn menu, thuộc tính và hỗ trợ runtime khác nhau giữa các phiên bản. Ở đây dùng các control cơ bản phổ biến: `VisualElement`, `Label`, `Slider`, `Toggle`, `Button`.

### Cấu trúc visual tree dự kiến

```text
UIDocument.rootVisualElement
└── screen-root
    ├── open-options-button         [Button, nằm ngoài menu]
    └── options-panel               [VisualElement, overlay]
        └── options-dialog          [VisualElement]
            ├── title               [Label]
            ├── volume-slider       [Slider float 0..1]
            ├── hints-toggle        [Toggle]
            ├── dirty-label         [Label]
            └── action-row
                ├── defaults-button [Button]
                ├── cancel-button   [Button]
                └── apply-button    [Button]
```

`open-options-button` đứng ngoài `options-panel` để có thể mở lại menu khi panel đã được ẩn bằng `DisplayStyle.None`. Trong game thật, nút mở có thể ở một UXML khác; khi đó chuyển việc gọi `OpenMenu()` sang một UI coordinator, không phải giữ một nút mẫu bằng mọi giá.

## 5. UXML: form cài đặt không chứa logic lưu

Tạo `OptionsMenu.uxml` trong dự án Unity, nội dung minh họa:

```xml
<ui:UXML xmlns:ui="UnityEngine.UIElements">
    <ui:Style src="OptionsMenu.uss" />

    <ui:VisualElement name="screen-root" class="screen-root">
        <ui:Button
            name="open-options-button"
            text="Cài đặt"
            class="open-button" />

        <ui:VisualElement
            name="options-panel"
            class="options-overlay">

            <ui:VisualElement class="options-dialog">
                <ui:Label
                    name="title"
                    text="Cài đặt trò chơi"
                    class="options-title" />

                <ui:Slider
                    name="volume-slider"
                    label="Âm lượng"
                    low-value="0"
                    high-value="1"
                    value="0.8" />

                <ui:Toggle
                    name="hints-toggle"
                    label="Hiển thị gợi ý"
                    value="true" />

                <ui:Label
                    name="dirty-label"
                    text="Không có thay đổi chưa áp dụng" />

                <ui:VisualElement class="action-row">
                    <ui:Button
                        name="defaults-button"
                        text="Mặc định"
                        class="action-button" />
                    <ui:Button
                        name="cancel-button"
                        text="Hủy"
                        class="action-button" />
                    <ui:Button
                        name="apply-button"
                        text="Áp dụng"
                        class="action-button" />
                </ui:VisualElement>
            </ui:VisualElement>
        </ui:VisualElement>
    </ui:VisualElement>
</ui:UXML>
```

**Điểm quan trọng:**

- `name` là định danh được code tìm qua `root.Q<Slider>("volume-slider")`. Sai tên là một lỗi liên kết UI, không phải lỗi `PlayerPrefs`.
- Giá trị `value="0.8"` và `value="true"` trong UXML chỉ là **giá trị thiết kế ban đầu**. Khi chạy, controller sẽ **đọc Applied và đồng bộ lại**; không coi UXML là nơi lưu cấu hình người chơi.
- `low-value` và `high-value` giới hạn khoảng hiển thị của Slider. Cần thêm **validation trong tầng dữ liệu**, vì dữ liệu lưu cũ hoặc nguồn bên ngoài có thể sai.
- UXML chỉ mô tả cấu trúc; không đưa logic “bấm Áp dụng thì Save” vào stylesheet hoặc vị trí đặt Button.

**Lưu ý phiên bản:** cú pháp thuộc tính UXML và cách tham chiếu USS có thể được UI Builder/Unity version ghi hơi khác. Nếu Editor báo lỗi parse, hãy tạo một UXML bằng UI Builder của **phiên bản đang dùng**, đặt cùng các `name` trên rồi giữ nguyên hợp đồng C#.

## 6. USS: panel và hàng nút có bố cục rõ ràng

Tạo `OptionsMenu.uss` để style UI mà không điều khiển trạng thái gameplay:

```css
.screen-root {
    flex-grow: 1;
}

.open-button {
    position: absolute;
    right: 20px;
    top: 20px;
    min-width: 110px;
}

.options-overlay {
    position: absolute;
    left: 0;
    right: 0;
    top: 0;
    bottom: 0;
    justify-content: center;
    align-items: center;
    background-color: rgba(0, 0, 0, 0.65);
}

.options-dialog {
    width: 460px;
    max-width: 95%;
    padding: 20px;
    background-color: rgb(35, 39, 47);
}

.options-title {
    font-size: 23px;
    color: rgb(240, 240, 240);
    margin-bottom: 14px;
}

.action-row {
    flex-direction: row;
    justify-content: flex-end;
    margin-top: 16px;
}

.action-button {
    min-width: 90px;
    margin-left: 8px;
}
```

UI Toolkit sử dụng hệ layout dựa trên **Flexbox/Yoga** theo mức hỗ trợ của phiên bản. Không dùng `RectTransform.anchorMin` hoặc `CanvasScaler` như thể chúng điều khiển trực tiếp UXML. Đối với nhiều độ phân giải, kết hợp `PanelSettings`, flex sizing, giới hạn kích thước và kiểm tra UI thực.

### Accessibility và tương tác

- Nút **Áp dụng** và **Hủy** phải có nhãn dễ hiểu; không chỉ đặt icon dấu ✓/✕ mà không có ý nghĩa rõ.
- Trạng thái disabled của nút Áp dụng cần đủ tương phản; Label trạng thái giúp người chơi biết có thay đổi chưa lưu.
- Nút tập trung bằng keyboard/gamepad cần có kiểu hiển thị focus phù hợp.
- Kiểm thử tiếng Việt có dấu, text dài khi localization và màn hình nhỏ.
- Nếu menu có nhiều trường, đặt các control thành nhóm có tiêu đề, không dồn mọi thứ vào một danh sách quá dài thiếu phân cấp.

## 7. C# hoàn chỉnh: Draft, Applied, Apply và Cancel

Ví dụ dưới đây **không preview**: kéo âm lượng chỉ thay Draft; `AudioListener.volume` thay đổi khi **Áp dụng**. Tùy chọn `Hiển thị gợi ý` được lưu dưới dạng bool; các hệ gameplay có thể đọc `HintsVisible` hoặc subscribe sự kiện `HintsVisibilityChanged` để phản hồi.

Tạo `OptionsMenuController.cs` và gắn lên GameObject có `UIDocument`:

```csharp
using System;
using UnityEngine;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class OptionsMenuController : MonoBehaviour
{
    private const string VolumeKey =
        "game.options.masterVolume.v1";
    private const string HintsKey =
        "game.options.showHints.v1";

    [Serializable]
    private struct Options
    {
        public float volume;
        public bool showHints;
    }

    [SerializeField, Range(0f, 1f)]
    private float defaultVolume = 0.8f;

    [SerializeField]
    private bool defaultHints = true;

    private VisualElement optionsPanel;
    private Slider volumeSlider;
    private Toggle hintsToggle;
    private Label dirtyLabel;
    private Button openButton;
    private Button applyButton;
    private Button cancelButton;
    private Button defaultsButton;

    private Options applied;
    private Options draft;
    private bool callbacksRegistered;

    public static bool HintsVisible { get; private set; } = true;
    public static event Action<bool> HintsVisibilityChanged;

    private void Awake()
    {
        // Cấu hình đã lưu trở thành cấu hình đang áp dụng.
        applied = LoadSaved();
        draft = applied;
        ApplyToRuntime(applied);
    }

    private void OnEnable()
    {
        VisualElement root =
            GetComponent<UIDocument>().rootVisualElement;

        optionsPanel = root.Q<VisualElement>("options-panel");
        volumeSlider = root.Q<Slider>("volume-slider");
        hintsToggle = root.Q<Toggle>("hints-toggle");
        dirtyLabel = root.Q<Label>("dirty-label");

        openButton = root.Q<Button>("open-options-button");
        applyButton = root.Q<Button>("apply-button");
        cancelButton = root.Q<Button>("cancel-button");
        defaultsButton = root.Q<Button>("defaults-button");

        if (optionsPanel == null || volumeSlider == null ||
            hintsToggle == null || dirtyLabel == null ||
            openButton == null || applyButton == null ||
            cancelButton == null || defaultsButton == null)
        {
            Debug.LogError(
                "Options UXML is missing a named element.",
                this);
            enabled = false;
            return;
        }

        volumeSlider.RegisterValueChangedCallback(
            OnVolumeChanged);
        hintsToggle.RegisterValueChangedCallback(
            OnHintsChanged);

        openButton.clicked += OpenMenu;
        applyButton.clicked += OnApplyClicked;
        cancelButton.clicked += OnCancelClicked;
        defaultsButton.clicked += OnDefaultsClicked;

        callbacksRegistered = true;

        // Đặt lại draft sau một lần component được bật lại.
        draft = applied;
        SyncControlsWithoutNotify();
        optionsPanel.style.display = DisplayStyle.None;
        RefreshDirtyState();
    }

    private void OnDisable()
    {
        if (!callbacksRegistered)
            return;

        volumeSlider.UnregisterValueChangedCallback(
            OnVolumeChanged);
        hintsToggle.UnregisterValueChangedCallback(
            OnHintsChanged);

        openButton.clicked -= OpenMenu;
        applyButton.clicked -= OnApplyClicked;
        cancelButton.clicked -= OnCancelClicked;
        defaultsButton.clicked -= OnDefaultsClicked;

        callbacksRegistered = false;
        draft = applied;
    }

    public void OpenMenu()
    {
        if (!callbacksRegistered)
            return;

        // Mỗi lần mở bắt đầu từ cấu hình hiện hành.
        draft = applied;
        SyncControlsWithoutNotify();
        RefreshDirtyState();

        optionsPanel.style.display = DisplayStyle.Flex;
        cancelButton.Focus();
    }

    private void OnVolumeChanged(ChangeEvent<float> evt)
    {
        draft.volume = Mathf.Clamp01(evt.newValue);
        RefreshDirtyState();
    }

    private void OnHintsChanged(ChangeEvent<bool> evt)
    {
        draft.showHints = evt.newValue;
        RefreshDirtyState();
    }

    private void OnApplyClicked()
    {
        if (!IsDirty())
            return;

        Options next = Normalize(draft);

        // Với hai tùy chọn demo, validate là clamp + bool.
        // Setting phức tạp cần kiểm tra khả năng áp dụng thực.
        ApplyToRuntime(next);

        // PlayerPrefs là lưu trữ best-effort; xem mục 8.
        Save(next);

        applied = next;
        draft = next;
        SyncControlsWithoutNotify();
        RefreshDirtyState();

        // Áp dụng xong vẫn ở trong menu.
        cancelButton.Focus();
    }

    private void OnCancelClicked()
    {
        // Không cần rollback runtime: sửa form chưa Apply.
        draft = applied;
        SyncControlsWithoutNotify();
        RefreshDirtyState();

        optionsPanel.style.display = DisplayStyle.None;
        openButton.Focus();
    }

    private void OnDefaultsClicked()
    {
        // Chỉ sửa Draft. Chưa đổi runtime/chưa lưu.
        draft = GetDefaults();
        SyncControlsWithoutNotify();
        RefreshDirtyState();
    }

    private bool IsDirty()
    {
        return Mathf.Abs(draft.volume - applied.volume)
                   > 0.001f
            || draft.showHints != applied.showHints;
    }

    private void RefreshDirtyState()
    {
        bool dirty = IsDirty();
        applyButton.SetEnabled(dirty);
        dirtyLabel.text = dirty
            ? "Có thay đổi chưa áp dụng"
            : "Không có thay đổi chưa áp dụng";
    }

    private void SyncControlsWithoutNotify()
    {
        // Tránh phát ChangeEvent trong lúc nạp lại form.
        volumeSlider.SetValueWithoutNotify(draft.volume);
        hintsToggle.SetValueWithoutNotify(draft.showHints);
    }

    private Options GetDefaults()
    {
        return new Options
        {
            volume = defaultVolume,
            showHints = defaultHints
        };
    }

    private Options Normalize(Options options)
    {
        if (float.IsNaN(options.volume) ||
            float.IsInfinity(options.volume))
        {
            options.volume = defaultVolume;
        }

        options.volume = Mathf.Clamp01(options.volume);
        return options;
    }

    private Options LoadSaved()
    {
        Options defaults = GetDefaults();

        return Normalize(new Options
        {
            volume = PlayerPrefs.GetFloat(
                VolumeKey, defaults.volume),
            showHints = PlayerPrefs.GetInt(
                HintsKey,
                defaults.showHints ? 1 : 0) != 0
        });
    }

    private static void Save(Options options)
    {
        PlayerPrefs.SetFloat(VolumeKey, options.volume);
        PlayerPrefs.SetInt(
            HintsKey, options.showHints ? 1 : 0);
        PlayerPrefs.Save();
    }

    private static void ApplyToRuntime(Options options)
    {
        AudioListener.volume = options.volume;

        if (HintsVisible != options.showHints)
        {
            HintsVisible = options.showHints;
            HintsVisibilityChanged?.Invoke(HintsVisible);
        }
    }
}
```

### Kiểm tra các bước chạy

Giả sử `PlayerPrefs` đã có volume **0,80** và `showHints=true`:

1. Khi GameObject active, `Awake` đọc lưu → `applied=(0,80,true)`; áp âm lượng thật vào `AudioListener.volume`.
2. `OnEnable` liên kết UI controls và ẩn menu. Không có callback `ChangeEvent` được tạo do `SetValueWithoutNotify`.
3. Nhấn **Cài đặt** → `draft=applied`; menu hiển thị slider ở 0,80.
4. Kéo slider về **0,20**, tắt Toggle → `draft=(0,20,false)`. `applied` và `PlayerPrefs` vẫn như cũ.
5. Nhấn **Hủy** → bỏ draft; lần mở sau slider/toggle trở lại `(0,80,true)`.
6. Mở lại, chọn `(0,40,false)` rồi **Áp dụng** → `AudioListener.volume=0,40`, `HintsVisible=false`, yêu cầu lưu hai khóa PlayerPrefs.
7. Kéo slider tiếp về `0,60` rồi Hủy → giá trị cuối áp dụng vẫn **0,40**, không quay về 0,80.

### Giải thích các điểm kỹ thuật quan trọng

- **`SetValueWithoutNotify`:** khi hiển thị dữ liệu cũ, reset form hoặc nạp defaults, không tạo `ChangeEvent` chỉ vì code gán value. Đây là lớp bảo vệ tránh callback ghi ngược vào draft hoặc tạo chuỗi refresh.
- **`RegisterValueChangedCallback` / `UnregisterValueChangedCallback`:** đăng ký và hủy đăng ký đối xứng khi component active/disable. Nếu không, một lần tương tác có thể bị xử lý nhiều lần sau khi bật lại UI.
- **`Button.clicked`:** dùng các phương thức có tên để unsubscribe dễ dàng, thay vì anonymous lambda không giữ reference khi cần hủy.
- **`IsDirty`:** so giá trị draft và applied với tolerance nhỏ cho float; không so với mặc định, vì mặc định có thể khác cấu hình đang áp dụng.
- **`AudioListener.volume`:** điều khiển tổng âm lượng đơn giản cho demo. Game có nhiều nhóm Music/SFX/Voice thường dùng **AudioMixer groups** và cơ chế riêng; không đưa tất cả slider vào một giá trị chung.
- **`HintsVisible`:** biến runtime minh họa. Hệ HUD/gợi ý có thể đọc property lúc khởi tạo và subscribe `HintsVisibilityChanged` để cập nhật. Không nên bắt mọi UI widget truy vấn static mỗi frame.
- **Chỉ một chủ sở hữu:** script minh họa giả định một controller cài đặt được khởi tạo khi game bắt đầu và tồn tại đủ lâu để nạp dữ liệu. Không đặt cùng script này trên nhiều scene/menu để chúng cạnh tranh giá trị `AudioListener.volume`.

### Giới hạn cần nhận biết

Mẫu code **không phải hệ lưu giao dịch**. `PlayerPrefs.Save` không cung cấp kết quả thành công/rollback theo từng field; gọi API không chứng minh dữ liệu đã bền vững trong mọi tình huống mất điện, hết dung lượng hoặc giới hạn nền tảng. Để xử lý những cài đặt quan trọng/phức tạp, cần tầng lưu trữ có báo lỗi và cơ chế xử lý lỗi riêng.

Cũng cần thiết kế cách các thành phần nhận cấu hình lúc start: hệ gameplay nào subscribe sau khi `Awake` chạy phải **đọc giá trị hiện tại** chứ không chỉ chờ event đã phát trước đó. Trong dự án lớn, nên đưa `LoadSaved/ApplyToRuntime` vào bootstrap/service khởi tạo trước scene gameplay.

## 8. Saved, Applied và thời điểm lưu: không trộn trách nhiệm

Một menu thường có ba nhóm thao tác:

| Loại thao tác | Tác động runtime | Tác động lưu trữ | Ví dụ |
| --- | --- | --- | --- |
| **Edit** | Không, trong chế độ draft | Không | Kéo âm lượng |
| **Apply** | Có, sau validation | Yêu cầu ghi cấu hình | Bấm Áp dụng |
| **Cancel** | Không thay đổi Applied | Không | Bấm Hủy |
| **Preview** (nếu có) | Tạm thời | Không | Nghe thử nhạc khi kéo slider |
| **Restore Defaults** | Chưa, cho đến khi Apply | Chưa, cho đến khi Apply | Bấm Mặc định |

### Vì sao không ghi PlayerPrefs trên từng ChangeEvent?

- Slider có thể phát nhiều sự kiện khi người chơi kéo.
- Ghi nhiều lần gây thao tác lưu không cần thiết, đôi khi có chi phí I/O.
- Đóng menu không thể hiểu là Hủy nếu dữ liệu lưu đã đổi.
- Sẽ khó phục hồi khi người chơi thử nhiều tùy chọn liên quan nhau.
- Nếu game có cloud sync, việc tự đẩy lên máy chủ mỗi thay đổi UI sẽ tạo thêm xung đột.

**Tập trung lưu ở Apply** giúp một lần xác nhận mang ý nghĩa rõ.

### PlayerPrefs dùng khi nào?

`PlayerPrefs` phù hợp để minh họa hoặc lưu **thiết lập nhỏ** như bool, int, float, string trên nền tảng Unity hỗ trợ. Nó **không mã hóa** dữ liệu, không phải nơi lưu thông tin bí mật, và không cung cấp giao dịch nguyên tử nhiều khóa.

Các vấn đề cần hoạch định trong game thật:

1. **Key versioning:** `game.options.masterVolume.v1` cho phép thay đổi schema sau này.
2. **Validation lúc load:** giá trị ngoài khoảng, NaN, phiên bản cũ hoặc giá trị không còn hợp lệ.
3. **Default policy:** chỉ dùng mặc định khi không có lưu hoặc khi người chơi chọn nút Mặc định rồi Apply.
4. **Error handling:** API phải báo kết quả nếu muốn hứa với người chơi rằng lưu thành công.
5. **Persistence lifecycle:** khi nào sync/cloud/file flush, tránh gọi Save liên tục mỗi frame.
6. **Migration:** cấu hình chất lượng hoặc input bindings cũ có thể không còn hợp lệ sau update.

Với cấu hình phức tạp (keybindings, danh sách thiết bị, đồ họa có confirm), một data model và persistence service riêng, có version/migration, là lựa chọn phù hợp hơn việc tăng số khóa PlayerPrefs rải rác trong menu.

## 9. Khi muốn Preview: phải có snapshot và rollback

Nhiều game cho phép người chơi **nghe thử âm lượng** khi kéo slider, dù chưa Apply. Khi đó quy tắc “edit không thay runtime” cần được thay bằng **giao thức preview rõ ràng**:

```text
Open:
  previewBaseline = Copy(Applied)
  Draft = Copy(Applied)

Change:
  Draft = new values
  ApplyTemporaryPreview(Draft)
  // KHÔNG Save và KHÔNG đổi Applied

Apply:
  Validate(Draft)
  ApplyRuntime(Draft)
  Persist(Draft)
  Applied = Copy(Draft)
  previewBaseline = Copy(Applied)

Cancel / Back:
  ApplyRuntime(previewBaseline)
  Draft = Copy(Applied)
  Close
```

### Tại sao snapshot quan trọng?

Giả sử âm lượng chính thức là 0,80. Người chơi kéo 0,30 → 0,50 → 0,20 và bấm Hủy. Không được phục hồi thành 0,50 (giá trị vừa sửa trước đó); phải phục hồi **0,80**, tức mốc Applied khi bắt đầu phiên chỉnh.

Nếu người chơi **Apply 0,50**, rồi tiếp tục kéo xuống 0,20 và bấm Hủy, mốc mới là **0,50**. Sau mỗi Apply thành công, baseline phải được cập nhật.

### Hai policy hay gặp

- **Deferred Apply (mẫu chính):** chỉ thay runtime khi Apply. Dễ nhất để đảm bảo Cancel đúng.
- **Live Preview + Rollback:** cho hiệu ứng nghe/nhìn thử tức thời. Cần snapshot, hủy preview đang chạy và phục hồi mọi hệ liên quan.

**Không áp dụng preview đồng loạt cho mọi setting.** Đổi độ phân giải, chế độ fullscreen hoặc graphics API có thể làm mất tín hiệu hình ảnh/khả năng điều khiển, nên thường cần một dialog **“Giữ thay đổi?”** với timeout và cơ chế tự khôi phục nếu người chơi không xác nhận.

## 10. Snapshot và sao chép sâu khi cài đặt trở nên phức tạp

Dùng `struct` chứa hai kiểu giá trị đơn giản giúp `draft = applied` tạo bản sao độc lập. Nhưng một model lớn có thể có:

```csharp
[System.Serializable]
public sealed class InputOptions
{
    public System.Collections.Generic.List<string> keyBindings;
}

[System.Serializable]
public sealed class ComplexOptions
{
    public float volume;
    public InputOptions input;
}
```

Nếu làm:

```csharp
ComplexOptions draft = applied;
draft.input.keyBindings[0] = "Space";
```

thì **cả draft và applied cùng trỏ đến một object**, và thao tác sửa bản nháp có thể sửa luôn dữ liệu đang áp dụng. Ngay cả:

```csharp
ComplexOptions draft = new ComplexOptions
{
    volume = applied.volume,
    input = applied.input
};
```

cũng chỉ copy **tham chiếu `input`**, không deep copy list bên trong.

### Các cách tổ chức an toàn

- **Immutable snapshot:** mỗi lần sửa tạo cấu trúc giá trị mới; không cho nơi khác sửa trực tiếp dữ liệu applied.
- **Deep copy có chủ đích:** sao chép danh sách và object con thật sự thuộc quyền sở hữu của snapshot.
- **DTO riêng cho UI:** form dùng các giá trị đơn giản như int/float/bool/string; mapping sang cấu hình runtime khi Apply.
- **Settings transaction:** tạo transaction với bản nháp, validate và commit qua một service; menu không tự sửa asset/shared objects.

**Không dùng cách copy qua JSON cho mọi dữ liệu một cách vô điều kiện:** có thể mất reference, polymorphism hoặc trường không được serialize. Phải hiểu chính sách serialize và quyền sở hữu dữ liệu trong dự án.

### Dirty detection cho model lớn

Với một DTO có hàng chục trường, viết `Equals` hoặc comparator theo **ý nghĩa dữ liệu**, không dựa trên reference equality:

- Float: dùng tolerance thích hợp với độ chính xác thực và slider step.
- Danh sách keybindings: so từng action và binding, không chỉ số phần tử.
- Texture/asset references: so ID/định danh có ý nghĩa.
- Cấu hình không có thay đổi khi người chơi kéo rồi đưa slider về đúng giá trị Applied: **Apply phải trở lại disabled**.

## 11. Validation, thay đổi phụ thuộc nhau và lỗi Apply

Cấu hình âm lượng 0..1 đơn giản, nhưng menu đồ họa và điều khiển có những giới hạn:

| Setting | Cần kiểm tra gì trước Apply? | Nếu không hợp lệ |
| --- | --- | --- |
| Master Volume | Giá trị hữu hạn và trong 0..1 | Clamp hoặc hiển thị cảnh báo |
| Display Resolution | Độ phân giải có trong danh sách hỗ trợ, refresh rate phù hợp | Không đổi màn hình; hướng dẫn chọn lại |
| Fullscreen Mode | Nền tảng/OS hỗ trợ chế độ mong muốn | Có fallback/revert |
| Graphics Quality | Quality level còn tồn tại trong bản build | Chọn lựa chọn được hỗ trợ |
| Input Binding | Trùng phím, phím bắt buộc bị bỏ, thiết bị thiếu | Báo xung đột, không commit |
| Language | Có bộ font và localization cho ngôn ngữ đó | Giữ ngôn ngữ cũ, thông báo |
| Accessibility | Tương phản, kích thước chữ và UI có thể sử dụng | Kiểm tra preview hoặc giới hạn hợp lý |

### Validation nên diễn ra trước side effect

Với nhiều setting, nên áp theo thứ tự:

1. **Normalize** dữ liệu draft (ví dụ clamp volume).
2. **Validate toàn bộ** và trả lỗi theo trường để UI đánh dấu.
3. **Kiểm tra khả năng runtime** (ví dụ resolution/device).
4. **Apply** qua service trong một trình tự có khả năng rollback khi cần.
5. **Persist** bản cấu hình đã được chấp nhận.
6. **Cập nhật Applied**, đồng bộ form và Dirty.

Mã mẫu ở mục 7 áp hai setting đơn giản và dùng PlayerPrefs best-effort; chưa cung cấp transaction rollback khi hệ điều hành từ chối một setting hiển thị. **Không ngoại suy mẫu Apply đơn giản thành bảo đảm nguyên tử cho mọi API đồ họa và tài nguyên**.

### Lỗi lưu cần có trạng thái riêng

Trong một ứng dụng dùng file/đám mây, Save có thể thất bại sau khi runtime đã Apply. Khi đó:

- **Applied:** đã có hiệu lực trong phiên chơi này.
- **Saved:** vẫn là giá trị bền vững trước đó.
- UI nên báo “đã áp dụng nhưng chưa lưu được” và cho **Thử lưu lại**.
- Hủy thao tác lưu đang chờ/async save phải được giải thích, tránh ghi bản draft cũ sau khi menu đã đổi.

`PlayerPrefs.Save()` là API `void` không báo kết quả success theo yêu cầu này; vì vậy demo chỉ mô tả “yêu cầu lưu”, không hứa UI luôn xác nhận ghi bền vững.

## 12. Vòng đời UI Toolkit và tránh callback nhân đôi

Một menu có thể được đóng/mở hàng chục lần, chuyển scene hoặc tạo lại `UIDocument`. Hệ event cần có vòng đời rõ:

| Vòng đời | Công việc |
| --- | --- |
| `Awake` hoặc bootstrap | Đọc saved và áp cấu hình runtime |
| `OnEnable` của controller | Query named VisualElements và đăng ký callback |
| `OpenMenu` | Draft = copy Applied, đồng bộ UI, hiện panel |
| `ChangeEvent` | Chỉnh Draft, tính Dirty |
| `Apply` | Validate, áp runtime, lưu, cập nhật mốc Applied |
| `Cancel` | Bỏ Draft, ẩn panel |
| `OnDisable` | Unregister callbacks, bỏ draft không áp dụng |

### Lỗi callback trùng

Nếu mỗi lần mở menu đều gọi:

```csharp
volumeSlider.RegisterValueChangedCallback(OnVolumeChanged);
```

mà không có bước unregister tương ứng, một lần kéo có thể chạy callback nhiều lần. Mẫu chính đăng ký **một lần trong OnEnable**, không đăng ký lại trong `OpenMenu`. Các lệnh `UnregisterValueChangedCallback` và hủy `Button.clicked` thực hiện đối xứng khi disable.

### Lỗi khi nạp dữ liệu vào control

Đoạn code:

```csharp
volumeSlider.value = applied.volume;
```

có thể phát `ChangeEvent` khi giá trị thay đổi, khiến code đang xử lý sự kiện sửa nháp dù thực chất chỉ đang khởi tạo form. Sử dụng:

```csharp
volumeSlider.SetValueWithoutNotify(applied.volume);
```

khi cập nhật từ model vào view, và **chỉ dùng callback của người dùng** để ghi Draft. Đây là thói quen quan trọng trong UI Toolkit, kể cả khi hệ dùng data binding ở những phiên bản mới.

### Khi UIDocument được tạo lại

`VisualElement` thuộc visual tree của một `UIDocument` cụ thể. Nếu document/asset/scene được dựng lại, các reference cũ có thể không còn hợp lệ. Khi tái khởi tạo document:

1. Hủy subscriptions trên elements cũ.
2. Query lại từ `rootVisualElement` mới.
3. Đồng bộ Applied/Draft theo policy.
4. Đăng ký callback trên elements mới.
5. Không lưu reference VisualElement trong static singleton vượt quá lifetime của panel nếu không có cơ chế cập nhật.

## 13. Điều hướng, đóng bằng Back và đồng bộ với trạng thái game

Một thiết kế Apply/Cancel chưa hoàn tất nếu chỉ xử lý click chuột.

### Nhiều đường đóng menu phải nhất quán

| Hành động | Policy đề xuất |
| --- | --- |
| Nút **Hủy** | Bỏ Draft và đóng |
| Nút **X** góc trên | Cùng hành vi với Hủy |
| Phím **Escape/Back** | Cùng hành vi với Hủy, trừ khi đang ở dialog xác nhận khác |
| Chuyển scene | Hủy phiên nháp hoặc hỏi xác nhận nếu có thay đổi |
| Mất focus app | Không tự Apply; giữ/bỏ draft theo UX đã công bố |
| Thoát game | Không tự ghi Draft chưa Apply |
| Mở menu từ một nơi khác | Dùng cùng SettingsService và luật tranh chấp |

Trong code, nên cho mọi đường **Back/Close** gọi một handler `Cancel` chung. Nếu UI toolkit Input System có action **Cancel** riêng, hãy nối event/action đó đến handler tương ứng theo version và input scheme dự án. Không giả định `Button.clicked` tự xử lý phím Escape.

### Focus và accessibility

Khi menu hiện:

- Đưa keyboard/gamepad focus vào một control có ý nghĩa.
- Khi đóng, trả focus về nút đã mở hoặc thành phần phù hợp trong màn trước.
- Có thể yêu cầu thao tác xác nhận rời menu nếu Dirty, nhưng phải **khác** với việc âm thầm Apply.
- Đảm bảo Label/trạng thái Dirty được trình bày rõ; trạng thái disabled có tương phản và xử lý focus hợp lý.
- Kiểm tra UI Toolkit runtime navigation và input provider của Unity version đang dùng; hệ `EventSystem` của uGUI không tự đồng nhất với mọi thiết lập UI Toolkit runtime.

### Khi cấu hình thay đổi từ bên ngoài menu

Ví dụ người chơi mở menu, trong lúc đó hệ game tải một profile mới hoặc cloud sync áp cấu hình khác. Nếu menu vẫn giữ một Draft được tạo từ Applied cũ, nút Áp dụng có thể **ghi đè thay đổi từ nguồn khác**.

Có ba policy hợp lệ:

1. **Exclusive editor:** chỉ một menu/service có quyền sửa tại một thời điểm; nguồn khác chờ.
2. **Version conflict:** mỗi snapshot có version; nếu Applied thay đổi khi Draft còn đang mở, báo xung đột và yêu cầu tải lại/merge.
3. **Selective merge:** chỉ commit những trường người chơi thực sự đổi, không ghi đè những trường khác vừa được cập nhật từ server.

Mẫu một-controller ở mục 7 chọn **exclusive owner đơn giản**, không xử lý cloud conflict. Với game có account sync hoặc nhiều màn hình cài đặt, không dùng nó nguyên trạng mà không có cơ chế ownership/version.

## 14. Hiệu năng: form phải nhẹ khi người chơi kéo Slider

Mẫu ở mục 7 chỉ đổi Draft và Label/Apply enabled mỗi khi người chơi thao tác. Cách này có một số lợi ích:

- Không gọi `PlayerPrefs.Save` liên tục khi kéo Slider.
- Không kích hoạt nhiều lần việc đổi resolution, quality level hoặc thiết lập audio phức tạp.
- Không phải dựng lại toàn bộ visual tree khi chỉ một giá trị đổi.
- Tránh thay đổi runtime trong lúc đang sửa nếu policy là deferred Apply.

Tuy nhiên, UI vẫn có thể tốn CPU/GPU vì layout, style recalculation, text, overdraw, texture hoặc quá nhiều callback. Khi có nút thắt:

1. Dùng **Unity Profiler**/UI Toolkit Debugger và công cụ render phù hợp bản Editor.
2. Kiểm tra có callback nào gây vòng cập nhật model ↔ view không.
3. Chỉ thay Label khi trạng thái Dirty thực sự đổi nếu profiler chỉ ra cần; không phải vấn đề lớn với vài control.
4. Không query toàn bộ visual tree bằng `Q<>()` mỗi frame; truy vấn và cache khi document được tạo.
5. Không tạo/hủy `UIDocument` và UXML tree mỗi khi mở/đóng nếu không có lý do.
6. Khi menu ẩn, không cần tiếp tục thực hiện logic preview nặng.
7. Kiểm tra trên **player build** của thiết bị đích; Editor có overhead và khác biệt input/rendering.

**Không tối ưu bằng cách bỏ validation hoặc rollback.** Menu chạy nhanh nhưng lưu sai trạng thái khó khắc phục hơn một vài microsecond callback.

## 15. Ma trận kiểm thử Apply/Cancel có thể tái hiện

Tạo scene `OptionsMenuLab` có một `UIDocument`, `OptionsMenuController` và một nguồn âm thanh để nghe kết quả Apply. Đặt volume đã lưu ban đầu 0,80, Show Hints = true. Nếu đang dùng dữ liệu lưu thật, kiểm thử trên một profile/test build riêng để không xóa cài đặt của người dùng.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| UT-01 | Khởi động với saved (0,80, true) | Applied và runtime khớp; menu mở hiển thị đúng |
| UT-02 | Mở menu không sửa gì | Apply disabled; Dirty false |
| UT-03 | Kéo volume 0,80 → 0,25 | Draft đổi; runtime và saved chưa đổi |
| UT-04 | Nhấn Hủy rồi mở lại | Volume trở lại 0,80; Toggle như cũ |
| UT-05 | Kéo 0,40, tắt hints rồi Áp dụng | Applied/runtime đổi; có yêu cầu lưu đúng cả hai giá trị |
| UT-06 | Sau Apply 0,40, kéo 0,60 rồi Hủy | Applied vẫn 0,40; không quay về 0,80 |
| UT-07 | Sửa rồi kéo Slider về đúng Applied | Dirty trở lại false |
| UT-08 | Nhấn Mặc định | Chỉ Draft đổi; saved/runtime không đổi trước Apply |
| UT-09 | Nhấn Mặc định rồi Hủy | Trở lại Applied trước đó |
| UT-10 | Nhấn Mặc định rồi Áp dụng | Defaults thành Applied và được yêu cầu lưu |
| UT-11 | Disable/Enable menu component nhiều lần | Không có callback trùng; form đồng bộ |
| UT-12 | Tắt panel bằng Back/Escape | Chính sách như Hủy, không lén lưu |
| UT-13 | Đóng rồi mở menu 20 lần | Không cộng dồn listeners hoặc thay đổi state |
| UT-14 | Thoát và mở lại game sau Apply | Cấu hình đọc từ lưu tương ứng trong điều kiện lưu thành công |
| UT-15 | Dữ liệu saved có volume ngoài [0,1] | Normalize/clamp trước khi áp dụng |
| UT-16 | Thay đổi preview rồi Hủy (biến thể nâng cao) | Runtime phục hồi đúng previewBaseline |
| UT-17 | Xảy ra lỗi runtime apply/persist trong hệ nâng cao | Không báo “lưu thành công” sai; có đường retry/rollback |
| UT-18 | Có external settings update khi menu đang mở | Xử lý theo policy ownership/version/merge đã chọn |
| UT-19 | Gamepad/keyboard/touch | Navigation, focus, Apply/Cancel hoạt động |
| UT-20 | Build trên thiết bị đích | UI, input, âm lượng, persistence và hiệu năng đúng |

Các ca UT-16–UT-18 đòi phiên bản nâng cao có preview, lưu có báo lỗi hoặc nhiều nguồn thay đổi; **không gán PASS** cho demo chỉ vì menu đơn giản không triển khai những tính năng đó.

### Tình huống debug thường gặp

| Biểu hiện | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Nhấn Hủy nhưng âm lượng vẫn đổi | Callback đã sửa runtime khi chưa Apply | Tách Draft hoặc bổ sung preview rollback |
| Nhấn Hủy nhưng sau khởi động lại vẫn thấy giá trị mới | Callback đã ghi `PlayerPrefs` khi kéo | Chỉ lưu ở Apply |
| Mỗi lần kéo chạy nhiều callback | Đăng ký lại mỗi lần mở/không unsubscribe | Đăng ký OnEnable, hủy OnDisable |
| Mở lại menu thấy giá trị cũ dù Apply trước đó | Form đang dùng default/UXML value thay vì Applied | Sync từ model |
| Áp dụng không bao giờ disabled | So theo defaults hoặc comparator sai | So Draft với Applied |
| Bấm Mặc định là đổi cả game ngay | Defaults ghi vào runtime/saved | Defaults chỉ đổi Draft |
| Sau Hủy, Toggle UI và model không khớp | Gán value làm phát event hoặc bỏ qua đồng bộ | `SetValueWithoutNotify` + Refresh |
| Cài đặt không áp khi game vừa mở | Chỉ tải saved trong menu, menu chưa khởi tạo | Bootstrap SettingsService trước gameplay |
| Menu đóng nhưng không nhận Esc/Back | Không nối action Cancel/Back vào handler | Điều phối input theo UI Toolkit version |
| Một nơi Apply ghi đè nơi khác | Hai chủ sở hữu/cấu hình thay đổi ngoài menu | Exclusive owner/version/merge |
| Lưu xong nhưng mất sau crash/hết dung lượng | Persistence không có transaction/error contract | Dùng store có xác nhận/rollback khi cần |
| Volume hiển thị 80 nhưng runtime là 0,8 | Trộn thang 0..100 với 0..1 | Chuẩn hóa thang và nhãn đơn vị |

## 16. Bài tập tổng hợp: menu âm lượng và gợi ý

**Bối cảnh:** bạn xây menu tạm dừng cho một game Unity bằng **UI Toolkit runtime**. Player đang sử dụng **volume = 0,70**, **showHints = true**; các giá trị này cũng là dữ liệu được lưu ở lần áp dụng gần nhất. Mỗi khi mở menu, controller tạo Draft từ Applied. Menu có Slider âm lượng từ 0 đến 1, Toggle hiển thị gợi ý và các nút **Mặc định**, **Hủy**, **Áp dụng**.

Chính sách của bài tập: **deferred Apply** (không preview), mặc định `volume = 0,80` và `showHints = true`; nhấn Áp dụng giữ menu mở.

### Đề bài

1. Vẽ ba trạng thái Saved, Applied, Draft và các mũi tên tương ứng khi Open, Edit, Apply và Cancel.
2. Tạo UXML/USS như mục 5–6; gắn `UIDocument` và Panel Settings vào scene.
3. Tạo controller như mục 7; thay default volume theo đề bài, bảo đảm tất cả control được query đúng `name`.
4. Mở menu: kéo volume từ **0,70 → 0,30** và tắt showHints. Ghi ba trạng thái trước khi bấm nút.
5. Bấm **Hủy**, mở lại và kiểm tra hai control.
6. Lặp lại việc chỉnh `(0,30,false)` nhưng bấm **Áp dụng**. Kiểm tra runtime và dữ liệu lưu được yêu cầu ghi.
7. Tiếp tục kéo volume về **0,50** nhưng bấm **Hủy**. Kiểm tra Applied còn 0,30 hay trở về 0,70.
8. Bấm **Mặc định** rồi **Hủy**, sau đó làm lại và bấm **Áp dụng**; so hai kết quả.
9. Đổi code cố ý dùng `volumeSlider.value = applied.volume` khi Sync, quan sát callback; sửa bằng `SetValueWithoutNotify`.
10. Tắt/bật GameObject UI nhiều lần, kiểm tra không có subscription nhân đôi.
11. Thiết kế thêm tùy chọn **độ phân giải màn hình** với confirm timeout; nêu vì sao không được xử lý y hệt volume.
12. Kiểm thử UT-01 đến UT-20 trên môi trường phù hợp; ghi rõ ca nào N/A do demo chưa triển khai tính năng nâng cao.

### Đáp án tự đối chiếu

**A. Sau khi kéo volume 0,70 → 0,30 và tắt hints, nhưng chưa Áp dụng:**

| Trạng thái | Volume | Show Hints |
| --- | ---: | --- |
| Saved | 0,70 | true |
| Applied | 0,70 | true |
| **Draft** | **0,30** | **false** |

Âm lượng thực trong game vẫn **0,70** vì đang dùng deferred Apply.

**B. Nhấn Hủy lúc đó, lần mở tiếp theo:**

Draft lấy lại Applied = `(0,70,true)`; saved và runtime không bị ảnh hưởng.

**C. Nếu Áp dụng (0,30,false), sau đó chỉnh tiếp 0,50 rồi Hủy:**

Mốc Applied mới nhất là **(0,30,false)**. Hủy bỏ 0,50 và đưa Draft về 0,30. Không quay lại 0,70.

**D. Bấm Mặc định trong menu khi Applied=(0,30,false) thì sao?**

Draft trở thành `(0,80,true)` nhưng Applied/Saved vẫn ở `(0,30,false)`. Hủy bỏ defaults; Áp dụng mới chấp nhận defaults.

**E. Vì sao cần `SetValueWithoutNotify`?**

Để cập nhật visual controls từ dữ liệu **mà không tạo ChangeEvent như một thao tác sửa của người chơi**. Callback chỉ ghi Draft khi có edit thực sự.

**F. Vì sao không lưu `ComplexOptions draft = applied` với hai biến kiểu class?**

Vì đó là **copy tham chiếu**, không phải copy dữ liệu. Sửa object con của Draft sẽ sửa luôn Applied. Dùng snapshot bất biến, DTO giá trị hoặc deep copy.

**G. Tại sao chọn “không preview” là hợp lý cho bài cơ bản?**

Vì giao thức Hủy đơn giản và đáng tin: Draft chưa từng tác động runtime. Với preview âm lượng/độ sáng, cần lưu snapshot và hoàn tác toàn bộ side effects.

**H. Tại sao thay resolution cần dialog xác nhận?**

Vì việc đổi resolution/fullscreen có thể khiến màn hình mất khả năng hiển thị đúng hoặc người chơi không thể thao tác. Cần thời gian xác nhận, tự khôi phục nếu không xác nhận và chỉ lưu lựa chọn khi thành công.

## 17. Ghi nhớ

- **Draft** chỉ là bản sao để chỉnh; **Applied** đang có hiệu lực; **Saved/Persisted** là dữ liệu lưu qua các phiên chơi.
- **Mở menu:** tạo Draft từ Applied; không nạp giá trị mặc định từ UXML như thể đó là cấu hình cuối của người chơi.
- **Áp dụng:** chuẩn hóa/validate, áp runtime, yêu cầu lưu và cập nhật mốc Applied theo policy.
- **Hủy/Back:** bỏ Draft và đóng; nếu có preview, phải rollback về snapshot đúng.
- **Mặc định:** thay Draft trước, không lưu/áp ngay.
- **`SetValueWithoutNotify`:** cập nhật control từ model mà không phát sự kiện sửa ngược.
- **Event lifecycle:** đăng ký callback khi UI được gắn, hủy khi UI bị tháo; tránh listener nhân đôi.
- **State ownership:** chỉ một service nên quyết định cấu hình đang áp dụng; menu là form, không phải nơi lưu global state dài hạn.
- **Validation và persistence:** các setting phức tạp cần xử lý thất bại, confirm timeout, migration hoặc version conflict.
- **Kiểm thử thực tế:** mở/đóng, Apply/Cancel, restart, input keyboard/touch/gamepad và player build trên thiết bị đích.

Câu hỏi quan trọng nhất là: **“Nếu người chơi sửa rồi bấm Hủy, có bất kỳ thay đổi nào đã lọt từ form sang game hoặc dữ liệu lưu không?”** Khi trả lời chắc chắn được bằng mô hình **Draft → Validate → Apply/Save**, menu **UI Toolkit** trong **GAME_UNITY** sẽ có hành vi dự đoán được, dễ kiểm thử và có thể mở rộng sang âm thanh, đồ họa, điều khiển và khả năng truy cập.
