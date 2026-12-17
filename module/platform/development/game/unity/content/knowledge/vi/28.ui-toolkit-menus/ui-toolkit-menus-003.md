# Đăng ký rồi gỡ callback khi bật tắt màn hình để một lần nhấn chỉ lưu một lần

> **Chương:** Menu với UI Toolkit  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm thử hiệu năng trên thiết bị đích.

Bạn mở menu cài đặt, chỉnh âm lượng rồi bấm **Lưu**. Console báo “đã lưu” hai lần. Sau vài lượt mở/đóng, một lần nhấn có thể gây năm lần ghi `PlayerPrefs.Save()`. Dữ liệu nhìn qua vẫn đúng, nhưng game phát âm xác nhận nhiều lần, ghi tệp quá thường xuyên hoặc gửi trùng yêu cầu lên máy chủ.

Lỗi thường không nằm ở nút **Save** mà ở **vòng đời callback**: khi màn hình hiện lại, code đăng ký thêm một listener nhưng không gỡ listener cũ. Với **UI Toolkit**, việc ẩn `VisualElement` bằng `style.display = DisplayStyle.None` cũng **không** kích hoạt `MonoBehaviour.OnDisable()`. Vì vậy, không thể chỉ dựa vào việc màn hình “biến mất” để cho rằng listener đã bị hủy.

Bài này xây dựng menu cài đặt bằng **UIDocument + UXML + USS + C#**, đăng ký callback khi màn hình bắt đầu nhận tương tác và gỡ chính callback ấy khi đóng màn hình. Ví dụ lưu âm lượng và chế độ toàn màn hình vào `PlayerPrefs`, đồng thời đếm số lần gọi lưu để bạn có thể tự chứng minh **một lần nhấn được xử lý đúng một lần**.

## 1. Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt vòng đời của **GameObject/MonoBehaviour**, **UIDocument** và **VisualElement** trong runtime UI Toolkit.
2. Biết vì sao `OnEnable`/`OnDisable` không chạy khi chỉ thay `style.display` trên một panel.
3. Đăng ký và gỡ sự kiện `Button.clicked += handler` / `-= handler` một cách đối xứng.
4. Phân biệt `Button.clicked` với `RegisterCallback<ClickEvent>` và tránh gắn hai cơ chế cho cùng thao tác lưu.
5. Hiểu vì sao hai lambda nhìn giống nhau nhưng không bảo đảm là cùng một delegate để gỡ.
6. Tạo UXML có nút Mở cài đặt, Lưu, Hủy cùng Slider/Toggle; chỉ gắn listener cho nút Lưu khi panel đang mở.
7. Viết một `SettingsMenuController` có cơ chế chống gắn callback trùng, xử lý đóng/mở, đổi scene và thay cây UI.
8. Đảm bảo mọi giá trị trong màn hình được ghi qua **một điểm lưu** và `PlayerPrefs.Save()` chỉ được gọi một lần cho mỗi click được chấp nhận.
9. Kiểm thử bằng bộ đếm, nhiều chu kỳ mở/đóng, disable GameObject, chuyển scene và player build.

## 2. Ba vòng đời dễ bị nhầm trong UI Toolkit

### 2.1. UIDocument tạo cây giao diện

Runtime UI Toolkit thường gồm:

- **UXML:** mô tả cây `VisualElement`, `Button`, `Slider`, `Toggle` và các phần tử giao diện.
- **USS:** định kiểu, kích thước, bố cục và trạng thái hiển thị.
- **Panel Settings:** asset cấu hình panel runtime mà UIDocument dùng để render và nhận input.
- **UIDocument:** component trong scene, tham chiếu UXML (Source Asset) và Panel Settings, cung cấp `rootVisualElement`.
- **MonoBehaviour controller:** tìm phần tử bằng `root.Q<T>("Name")` và quản lý callback, dữ liệu, thời điểm mở/đóng.

Giao diện này khác **uGUI Canvas + Button.onClick**: sự kiện của UI Toolkit gắn với **VisualElement** trong cây của `UIDocument`, không phải một UnityEvent trên Button component ở GameObject riêng.

### 2.2. Bảng vòng đời thực tế

| Thao tác | Điều gì xảy ra? | Có tự gọi `MonoBehaviour.OnDisable` của controller không? |
| --- | --- | --- |
| `gameObject.SetActive(false)` trên GameObject chứa controller | Component ngừng hoạt động; UIDocument trên cùng GameObject cũng ngừng hoạt động. | **Có**, nếu controller đang active. |
| `controller.enabled = false` | Tắt riêng MonoBehaviour; cây UI có thể vẫn hiện nếu UIDocument còn bật. | **Có**. |
| `panel.style.display = DisplayStyle.None` | Ẩn panel trong UI Toolkit; các đối tượng VisualElement vẫn có thể được giữ bởi controller. | **Không**. |
| `panel.style.display = DisplayStyle.Flex` | Hiện lại panel đã ẩn. | **Không**. |
| `panel.RemoveFromHierarchy()` | Tách phần tử khỏi cây UI. | **Không**; callback trên object cũ không tự biến thành đăng ký của object mới. |
| Thay UXML/Source Asset hoặc dựng lại tree | Có thể tạo các Button/VisualElement **mới**. | Không được giả định sẽ có OnDisable của controller. |
| Unload scene chứa controller | GameObject bị hủy theo vòng đời scene. | Thường có OnDisable/OnDestroy, cần gỡ listener và tài nguyên của scene. |

**Điểm quan trọng nhất:** `style.display` chỉ là **thuộc tính hiển thị**, không phải một sự kiện vòng đời của MonoBehaviour. Nếu muốn “chỉ có callback khi panel mở”, bạn phải tự gọi **Bind khi Show** và **Unbind khi Hide**.

### 2.3. Hai cách tổ chức hợp lệ

**Cách A — Tắt cả GameObject:** nếu mỗi màn hình có một UIDocument/GameObject riêng, có thể đăng ký trong `OnEnable` và gỡ trong `OnDisable`. Khi màn hình được bật/tắt bằng `SetActive`, cặp lifecycle chạy theo mong đợi. Tuy nhiên phải đảm bảo UIDocument đã có cây UI tại thời điểm query và xử lý lại nếu tree được tái tạo.

**Cách B — Giữ UIDocument, chỉ ẩn một panel:** thường dùng với một menu có nhiều màn hình. `MonoBehaviour` vẫn chạy trong khi panel bị ẩn, nên controller phải có `ShowSettings()`/`HideSettings()` **đăng ký và gỡ callback riêng**. Bài thực hành dùng cách B, đồng thời dọn tất cả trong `OnDisable` phòng khi toàn bộ GameObject bị tắt hoặc scene unload.

```mermaid
flowchart TD
    A["UIDocument active"] --> B["Controller bind nút Mở (một lần)"]
    B --> C["SettingsPanel đang ẩn"]
    C --> D["ShowSettings"]
    D --> E["Đăng ký Save / Cancel một lần"]
    E --> F{"Tương tác"}
    F -- "Save" --> G["Ghi các giá trị + PlayerPrefs.Save một lần"]
    F -- "Cancel" --> H["Không ghi dữ liệu"]
    G --> I["HideSettings: gỡ Save / Cancel"]
    H --> I
    I --> C
    B --> J["OnDisable / thay tree"]
    J --> K["Gỡ hết callback đã gắn"]
```

## 3. Vì sao một lần nhấn có thể lưu nhiều lần?

### 3.1. Mẫu sai: đăng ký mỗi lần Show nhưng không gỡ

```csharp
using UnityEngine.UIElements;

// SAI: mỗi lần mở màn hình gắn thêm một listener.
public void ShowSettings()
{
    settingsPanel.style.display = DisplayStyle.Flex;
    saveButton.clicked += OnSaveClicked;
}

public void HideSettings()
{
    settingsPanel.style.display = DisplayStyle.None;
    // Quên: saveButton.clicked -= OnSaveClicked;
}
```

Nếu mở panel năm lần rồi chỉ nhấn nút Lưu một lần, `OnSaveClicked` có thể được gọi năm lần. Đây là **sự nhân bản listener**, không phải lỗi của `PlayerPrefs`.

### 3.2. Mẫu sai khác: hai lambda không đối xứng

```csharp
// Đăng ký:
saveButton.clicked += () => SaveSettings();

// Tưởng là gỡ nhưng là một lambda/delegate mới:
saveButton.clicked -= () => SaveSettings();
```

Đừng dùng một biểu thức lambda **mới** để gỡ một callback lambda đã đăng ký trước đó. Ngay cả khi nội dung trông giống nhau, không nên dựa vào việc chúng được coi là cùng một handler.

Dùng **method group** là cách dễ đọc nhất:

```csharp
saveButton.clicked += OnSaveClicked;

// Khi đóng màn hình / controller ngừng hoạt động:
saveButton.clicked -= OnSaveClicked;
```

Nếu cần closure để mang tham số, **lưu cùng một delegate instance**:

```csharp
using System;

private Action cachedSaveAction;

private void Bind()
{
    if (cachedSaveAction == null)
        cachedSaveAction = () => SaveSettingsForSlot(1);

    saveButton.clicked += cachedSaveAction;
}

private void Unbind()
{
    if (cachedSaveAction != null)
        saveButton.clicked -= cachedSaveAction;
}
```

Ví dụ trên vẫn cần một **cờ đã bind** hoặc thiết kế lifecycle để `Bind` không được gọi lặp lúc đang active. Cache delegate giải quyết **đúng đối tượng để gỡ**, không tự giải quyết việc bạn đăng ký hai lần.

### 3.3. Không đăng ký cùng một hành động qua hai cơ chế

`Button.clicked` được thiết kế cho thao tác click của Button. UI Toolkit cũng có hệ sự kiện tổng quát:

```csharp
saveButton.RegisterCallback<ClickEvent>(OnSaveClickEvent);

// Khi không còn nhận click:
saveButton.UnregisterCallback<ClickEvent>(OnSaveClickEvent);
```

Trong trường hợp bài này, **chỉ dùng `Button.clicked`**. Nếu vừa `clicked += OnSaveClicked`, vừa `RegisterCallback<ClickEvent>` để gọi cùng hàm lưu, một tương tác có thể đi qua hai đường xử lý.

Với `Slider` và `Toggle`, bạn có thể dùng `RegisterValueChangedCallback(handler)` và `UnregisterValueChangedCallback(handler)`. Hãy quyết định **ai sở hữu handler** và gỡ bằng **đúng API đã dùng để đăng ký**.

### 3.4. Guard chỉ là lớp bảo vệ thứ hai

Một biến `bool isSaving` có thể chặn **lưu tái nhập** khi hàm save chưa hoàn tất. Nhưng khi hai listener trùng nhau được gọi **tuần tự** và lần đầu đã hoàn tất, guard có thể trở lại `false` trước lần gọi thứ hai. Do đó:

> **Sửa nguyên nhân bằng vòng đời đăng ký đối xứng.** Đừng chỉ thêm một cờ isSaving rồi để nguyên listener bị gắn nhiều lần.

Để chống **hai cú click riêng biệt** hoặc yêu cầu bất đồng bộ đang chờ, cần chính sách riêng như vô hiệu nút trong lúc lưu, request ID hoặc idempotency key. Đó là vấn đề khác với mục tiêu **một click không kích hoạt nhiều callback**.

## 4. Thiết kế menu cài đặt: một điểm lưu dữ liệu

Scene thực hành có một `UIDocument` cho menu chính, gồm nút **Mở cài đặt** bên ngoài panel và một panel Settings có các điều khiển:

| Thành phần | Name trong UXML | Vai trò |
| --- | --- | --- |
| Button | `OpenSettingsButton` | Hiện màn hình cài đặt. |
| VisualElement | `SettingsPanel` | Nhóm các điều khiển, có thể ẩn/hiện. |
| Slider | `MusicSlider` | Giá trị âm lượng từ 0 đến 1. |
| Toggle | `FullscreenToggle` | Có chọn chế độ toàn màn hình không. |
| Button | `SaveButton` | Ghi dữ liệu khi click được chấp nhận. |
| Button | `CancelButton` | Đóng mà không lưu thay đổi mới. |
| Label | `SaveCountLabel` | Hiển thị số lần đã gọi API Save trong phiên thử. |

**Quy tắc ownership:**

- Controller sở hữu các listener của những Button được query từ UIDocument.
- `OpenSettingsButton` được bind **một lần** khi controller có cây UI hợp lệ.
- `SaveButton` và `CancelButton` chỉ được bind **khi panel đang mở**.
- Mỗi lần Hide phải gỡ đúng hai listener đó.
- `OnDisable` gỡ mọi listener còn tồn tại, kể cả listener của nút Mở.
- **Không lưu trong `OnDisable`, `HideSettings` hay callback thay đổi Slider.** Chỉ `OnSaveClicked` gọi `PlayerPrefs.Save()`.

Cách này tách biệt **giá trị đang chỉnh trên UI** với **giá trị được xác nhận ghi xuống bộ nhớ lưu**.

## 5. Dựng UXML và USS

### 5.1. Chuẩn bị scene

1. Tạo scene `Assets/Scenes/UiToolkitSettingsLab.unity`.
2. Tạo **Panel Settings Asset** từ menu UI Toolkit phù hợp phiên bản Unity Editor.
3. Tạo `Assets/UI/SettingsMenu.uxml` bằng UI Builder hoặc tệp UXML.
4. Tạo `Assets/UI/SettingsMenu.uss` để đặt bố cục.
5. Tạo GameObject `RuntimeMenu`, gắn **UIDocument**, gán **Panel Settings** và **Source Asset = SettingsMenu.uxml**.
6. Gắn script `SettingsMenuController` ở mục 6 lên **cùng GameObject**.
7. Kiểm tra Game view có hiện nút **Mở cài đặt**; với Input System mới, kiểm tra thiết lập input cho runtime UI Toolkit theo phiên bản dự án.
8. Lưu scene, để `RuntimeMenu` active ban đầu.

Không cần một `Canvas` uGUI để render UIDocument. Nếu dự án kết hợp uGUI và UI Toolkit, phải kiểm tra EventSystem/Input System, thứ tự hiển thị và việc phần tử nào chặn click; đừng thêm nhiều bộ điều phối input chồng nhau theo thói quen.

### 5.2. UXML có tên khớp C#

Tạo nội dung `SettingsMenu.uxml`:

```xml
<ui:UXML xmlns:ui="UnityEngine.UIElements">
    <ui:VisualElement name="MenuRoot"
                      class="menu-root">
        <ui:Button name="OpenSettingsButton"
                   text="Mở cài đặt" />

        <ui:VisualElement name="SettingsPanel"
                          class="settings-panel"
                          style="display: none;">
            <ui:Label text="Cài đặt trò chơi"
                      class="settings-title" />

            <ui:Slider name="MusicSlider"
                       label="Âm lượng"
                       low-value="0"
                       high-value="1"
                       value="0.8" />

            <ui:Toggle name="FullscreenToggle"
                       label="Toàn màn hình" />

            <ui:Button name="SaveButton"
                       text="Lưu" />

            <ui:Button name="CancelButton"
                       text="Hủy" />

            <ui:Label name="SaveCountLabel"
                      text="Số lần gọi Save: 0" />
        </ui:VisualElement>
    </ui:VisualElement>
</ui:UXML>
```

**Điều kiện bắt buộc:** `name` dùng trong UXML phải khớp chính xác những chuỗi truyền vào `root.Q<T>("...")`. Unity không cảnh báo ngay khi bạn đổi `SaveButton` thành `SaveSettingsButton` trong UXML nhưng quên cập nhật code; kết quả query là `null`.

### 5.3. USS tối thiểu

Tạo `SettingsMenu.uss` và gắn làm stylesheet của UXML qua UI Builder hoặc reference USS trong UXML theo workflow version dự án:

```css
.menu-root {
    flex-grow: 1;
    align-items: center;
    justify-content: center;
}

.settings-panel {
    width: 360px;
    padding-left: 20px;
    padding-right: 20px;
    padding-top: 16px;
    padding-bottom: 16px;
    background-color: rgb(35, 42, 55);
}

.settings-title {
    font-size: 22px;
    margin-bottom: 12px;
}
```

USS ở đây chỉ ảnh hưởng bố cục/kiểu chữ. **Việc bật/tắt callback do controller C# quản lý**, không do USS. Nếu font không hỗ trợ dấu tiếng Việt, thêm font/fallback phù hợp UI Toolkit Runtime Text Settings của phiên bản đang dùng.

## 6. Script hoàn chỉnh — SettingsMenuController.cs

Tạo file `Assets/Scripts/SettingsMenuController.cs`:

```csharp
using UnityEngine;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class SettingsMenuController : MonoBehaviour
{
    private const string VolumeKey = "demo.settings.volume";
    private const string FullscreenKey = "demo.settings.fullscreen";

    private UIDocument document;

    private VisualElement settingsPanel;
    private Button openButton;
    private Button saveButton;
    private Button cancelButton;
    private Slider musicSlider;
    private Toggle fullscreenToggle;
    private Label saveCountLabel;

    private bool treeBound;
    private bool panelOpen;
    private bool saving;
    private int saveCallCount;

    private void Awake()
    {
        document = GetComponent<UIDocument>();
    }

    private void OnEnable()
    {
        TryBindTree();
    }

    private void Start()
    {
        // Dự phòng nếu lúc OnEnable UI tree chưa sẵn sàng.
        TryBindTree();
    }

    private void TryBindTree()
    {
        if (treeBound)
            return;

        if (document == null || !document.enabled)
            return;

        VisualElement root = document.rootVisualElement;

        if (root == null)
            return;

        VisualElement panel =
            root.Q<VisualElement>("SettingsPanel");
        Button open = root.Q<Button>("OpenSettingsButton");
        Button save = root.Q<Button>("SaveButton");
        Button cancel = root.Q<Button>("CancelButton");
        Slider volume = root.Q<Slider>("MusicSlider");
        Toggle full = root.Q<Toggle>("FullscreenToggle");
        Label count = root.Q<Label>("SaveCountLabel");

        if (panel == null || open == null ||
            save == null || cancel == null ||
            volume == null || full == null || count == null)
        {
            Debug.LogError(
                "SettingsMenu.uxml thiếu một hoặc nhiều name "
                + "mà controller yêu cầu.", this
            );
            return;
        }

        // Chỉ cache các element thuộc tree hiện hành.
        settingsPanel = panel;
        openButton = open;
        saveButton = save;
        cancelButton = cancel;
        musicSlider = volume;
        fullscreenToggle = full;
        saveCountLabel = count;

        settingsPanel.style.display = DisplayStyle.None;
        saveCountLabel.text =
            "Số lần gọi Save: " + saveCallCount;

        // Mỗi lần bind tree chỉ đăng ký nút Mở một lần.
        openButton.clicked += ShowSettings;
        treeBound = true;
    }

    public void ShowSettings()
    {
        // Guard chặn Show lặp khi panel đang mở.
        if (!treeBound || panelOpen)
            return;

        float volume = Mathf.Clamp01(
            PlayerPrefs.GetFloat(VolumeKey, 0.8f)
        );

        bool full = PlayerPrefs.GetInt(
            FullscreenKey,
            Screen.fullScreen ? 1 : 0
        ) != 0;

        // Đổ dữ liệu vào UI, không phát ChangeEvent.
        musicSlider.SetValueWithoutNotify(volume);
        fullscreenToggle.SetValueWithoutNotify(full);

        settingsPanel.style.display = DisplayStyle.Flex;

        saveButton.clicked += OnSaveClicked;
        cancelButton.clicked += OnCancelClicked;
        panelOpen = true;
    }

    public void HideSettings()
    {
        // Ẩn panel không gọi MonoBehaviour.OnDisable.
        // Vì thế phải chủ động gỡ listener ở đây.
        if (!panelOpen)
            return;

        saveButton.clicked -= OnSaveClicked;
        cancelButton.clicked -= OnCancelClicked;
        panelOpen = false;

        if (settingsPanel != null)
            settingsPanel.style.display = DisplayStyle.None;
    }

    private void OnCancelClicked()
    {
        // Hủy chỉ đóng, không ghi PlayerPrefs.
        HideSettings();
    }

    private void OnSaveClicked()
    {
        if (!treeBound || !panelOpen || saving)
            return;

        saving = true;
        saveButton.SetEnabled(false);

        try
        {
            float volume = Mathf.Clamp01(musicSlider.value);
            bool full = fullscreenToggle.value;

            PlayerPrefs.SetFloat(VolumeKey, volume);
            PlayerPrefs.SetInt(FullscreenKey, full ? 1 : 0);

            // Một điểm gọi lưu, một lần mỗi click được nhận.
            PlayerPrefs.Save();

            // Áp cấu hình sau khi ghi trong ví dụ này.
            AudioListener.volume = volume;
            Screen.fullScreen = full;

            saveCallCount++;
            saveCountLabel.text =
                "Số lần gọi Save: " + saveCallCount;

            Debug.Log(
                "Đã gọi PlayerPrefs.Save. Tổng lần: "
                + saveCallCount,
                this
            );

            HideSettings();
        }
        finally
        {
            saving = false;

            if (saveButton != null)
                saveButton.SetEnabled(true);
        }
    }

    // Dùng khi Source Asset/tree được tạo lại có chủ đích.
    public void RebindCurrentTree()
    {
        UnbindTree();

        if (isActiveAndEnabled)
            TryBindTree();
    }

    private void UnbindTree()
    {
        // Gỡ listener panel trước.
        HideSettings();

        if (treeBound && openButton != null)
            openButton.clicked -= ShowSettings;

        treeBound = false;
        panelOpen = false;

        // Không giữ reference tới VisualElement của tree cũ.
        settingsPanel = null;
        openButton = null;
        saveButton = null;
        cancelButton = null;
        musicSlider = null;
        fullscreenToggle = null;
        saveCountLabel = null;
    }

    private void OnDisable()
    {
        UnbindTree();
    }

    private void OnDestroy()
    {
        // Idempotent: an toàn nếu OnDisable đã chạy.
        UnbindTree();
    }
}
```

### 6.1. Đọc code theo quyền sở hữu listener

Có **hai cấp đăng ký**, không phải một:

| Thời điểm | Listener được đăng ký | Khi nào gỡ |
| --- | --- | --- |
| `TryBindTree` thành công | `openButton.clicked += ShowSettings` | `UnbindTree` khi controller disable/destroy hoặc tree thay. |
| `ShowSettings` lần đầu | `saveButton.clicked += OnSaveClicked` | `HideSettings`. |
| `ShowSettings` lần đầu | `cancelButton.clicked += OnCancelClicked` | `HideSettings`. |
| `OnSaveClicked` | **Không đăng ký callback mới** | Chỉ ghi rồi gọi HideSettings. |

`treeBound` ngăn controller gắn listener nút Mở lại nếu `OnEnable` và `Start` đều gọi `TryBindTree`.

`panelOpen` ngăn `ShowSettings` lặp làm gắn thêm callback Save/Cancel. `HideSettings` trừ listener trước khi đặt panel về trạng thái ẩn, và lần gọi Hide thứ hai không tạo hiệu ứng phụ.

`OnDisable` dọn cả hai cấp. `OnDestroy` là lớp dự phòng **idempotent**: nếu `OnDisable` đã dọn, gọi `UnbindTree` lần nữa không làm gì.

### 6.2. Vì sao dùng cùng một handler method?

Cặp:

```csharp
saveButton.clicked += OnSaveClicked;
saveButton.clicked -= OnSaveClicked;
```

tham chiếu **cùng phương thức trên cùng đối tượng controller**. Đây là lựa chọn dễ bảo trì, dễ đọc và ít lỗi hơn tạo lambda mới trong từng lần mở màn hình.

Nếu muốn truyền tham số (ví dụ chỉ số slot save), có thể dùng một lớp model riêng, cache `Action` hoặc một controller riêng cho mỗi slot. Quan trọng là khi gỡ phải sở hữu **đúng delegate instance**, đồng thời tránh bind lặp.

### 6.3. Tại sao SetValueWithoutNotify có ích?

Khi mở màn hình, controller nạp `MusicSlider` và `FullscreenToggle` từ dữ liệu đã lưu.

`SetValueWithoutNotify` đặt giá trị mà **không phát sự kiện thay đổi giá trị** cho các callback của UI Toolkit. Điều này quan trọng nếu sau này bạn thêm preview slider hoặc validation, vì thao tác khởi tạo UI không nên bị hiểu nhầm là người chơi tự thay đổi giá trị.

Trong bài, Slider/Toggle **không gọi PlayerPrefs.Save khi thay đổi**. Người chơi được phép chỉnh thử rồi bấm Hủy. Khi bấm Hủy, lần mở tiếp theo đọc lại giá trị đã được xác nhận trước đó.

### 6.4. Vì sao chỉ có một lời gọi PlayerPrefs.Save?

`OnSaveClicked`:

1. Kiểm tra panel đang mở và không có thao tác lưu tái nhập.
2. Đọc cả hai giá trị UI.
3. Gọi `PlayerPrefs.SetFloat` và `PlayerPrefs.SetInt`.
4. Gọi **`PlayerPrefs.Save()` duy nhất một lần** để yêu cầu ghi thay đổi.
5. Áp âm lượng/toàn màn hình, tăng bộ đếm, log và đóng màn hình.

Không gọi `Save()` trong setter của từng control, `HideSettings`, `OnDisable` hoặc `OnDestroy`. Do đó, một click được phát tới một listener hợp lệ thì **chỉ đi qua một điểm lưu**.

`PlayerPrefs.Save()` là lời gọi ghi đồng bộ theo API Unity, không phải một chứng nhận tuyệt đối rằng dữ liệu đã nằm bền vững trên mọi hệ thống tệp trong mọi tình huống. `PlayerPrefs` phù hợp các thiết lập nhỏ; không dùng để cất mật khẩu, dữ liệu nhạy cảm hoặc save game lớn.

**Lưu ý về áp dụng cấu hình:** thay `Screen.fullScreen` có thể cần thời gian hoặc chịu giới hạn nền tảng. Ví dụ không xử lý mọi chế độ cửa sổ/resolution. Nếu sản phẩm cần rollback khi không thể đổi chế độ hiển thị, bổ sung giao diện xác nhận và chính sách khôi phục riêng.

### 6.5. RebindCurrentTree dành cho trường hợp nào?

Nếu UIDocument dùng **Source Asset mới**, hoặc code chủ động dựng lại UI tree, các biến `Button` cũ có thể không còn thuộc panel mới. Gọi `RebindCurrentTree()` sau khi **tree mới đã được tạo hợp lệ** để:

- Unsubscribe khỏi mọi VisualElement cũ còn được cache;
- Xóa reference cũ;
- Query các phần tử của tree mới;
- Đăng ký listener của nút Mở đúng một lần.

Không kỳ vọng việc đổi UXML tự động luôn gây `OnDisable` trên **một MonoBehaviour khác vẫn active**.

Nếu bạn tắt **riêng component UIDocument** mà giữ controller enabled, cũng phải có hợp đồng bật/tắt rõ: tháo listener trước khi tree biến mất và bind lại sau khi UIDocument tạo tree mới. Cách đơn giản nhất trong một menu không cần động là giữ cả hai component trên cùng GameObject và không thay UIDocument riêng lẻ tùy tiện.

## 7. Kết nối UI Toolkit với gameplay đúng phạm vi

Bài thực hành lưu:

- **Âm lượng chung** qua `AudioListener.volume`, từ `0` đến `1`;
- **Toàn màn hình** qua `Screen.fullScreen`;
- Hai khóa demo trong `PlayerPrefs`.

Trong GAME_UNITY, cách áp dụng thực có thể phức tạp hơn:

- Nếu dùng **Audio Mixer**, thường nên lưu giá trị người dùng dạng tuyến tính/normalized, rồi chuyển sang decibel phù hợp trước khi gọi `AudioMixer.SetFloat`. Không đặt trực tiếp giá trị 0–1 vào một tham số dB mà không kiểm tra ý nghĩa.
- Nếu có menu **đồ họa**, việc đổi URP/quality/render scale có thể tốn chi phí. Áp trong lúc người dùng xác nhận, không trong mọi ValueChanged.
- Nếu có **Input System rebinding**, lưu binding overrides theo API Input System, không dùng một khóa PlayerPrefs đơn giản cho toàn bộ key map.
- Nếu UI Toolkit là một màn thuộc **scene gameplay** sẽ được unload, menu cần hủy listener và các tác vụ của nó trước khi scene biến mất; không giữ Button của scene cũ trong một singleton persistent.

Điểm chung là **một service/controller chịu trách nhiệm commit**, còn UI chỉ thu thập lựa chọn.

## 8. Khi thêm ChangeEvent cho live preview

Bạn có thể muốn người chơi kéo Slider và **nghe thay đổi âm lượng ngay**, nhưng chỉ lưu khi bấm Lưu.

Cách đăng ký và gỡ đúng với `Slider`:

```csharp
using UnityEngine.UIElements;

private void OnVolumeChanged(ChangeEvent<float> evt)
{
    // Preview trong RAM, chưa PlayerPrefs.Save().
    AudioListener.volume = evt.newValue;
}

private void RegisterPreview()
{
    musicSlider.RegisterValueChangedCallback(OnVolumeChanged);
}

private void UnregisterPreview()
{
    musicSlider.UnregisterValueChangedCallback(OnVolumeChanged);
}
```

**Ghép vào lifecycle:** gọi `RegisterPreview()` khi `ShowSettings` và `UnregisterPreview()` khi `HideSettings`; dùng thêm guard `panelOpen` hoặc cờ tương ứng để không gọi Register lặp.

Nếu Hủy sau khi đã preview, bạn phải **khôi phục âm lượng trước khi mở** hoặc giá trị đã lưu. Một phương án:

```csharp
private float volumeBeforePreview;

private void BeginPreview()
{
    volumeBeforePreview = AudioListener.volume;
    musicSlider.RegisterValueChangedCallback(OnVolumeChanged);
}

private void CancelPreview()
{
    musicSlider.UnregisterValueChangedCallback(OnVolumeChanged);
    AudioListener.volume = volumeBeforePreview;
}
```

Đây là ví dụ **bổ sung** chứ không nằm trong script mục 6. Nếu áp dụng, phải tích hợp chính sách Cancel/Save vào cùng controller để không khôi phục âm lượng nhầm sau một lần Save thành công.

**Không đồng nhất ValueChanged với Save.** Người chơi kéo slider có thể phát nhiều sự kiện; gọi `PlayerPrefs.Save` trong mỗi sự kiện sẽ làm sai thiết kế “bấm Lưu mới ghi một lần”.

## 9. Giao diện mở/đóng nhiều lần và quản lý trạng thái

### 9.1. Thử bằng chu kỳ Show/Hide

Giả sử người chơi thực hiện:

```text
Show → Cancel
Show → Cancel
Show → Cancel
Show → Save (một click)
```

Kỳ vọng sau chu kỳ:

- Nút Open có **một listener** vì bind cây UI chỉ một lần;
- Mỗi lần Show, Save/Cancel có **một listener mỗi nút**;
- Mỗi lần Hide, Save/Cancel bị gỡ;
- Một click Save cuối cùng tăng `saveCallCount` **đúng 1**.

Nếu menu được mở lại, một click Save kế tiếp tăng tổng thành **2**, vì đó là **hai lần nhấn có chủ đích**. Mục tiêu bài không phải “chỉ cho Save một lần trong suốt phiên game”, mà là **mỗi lần nhấn hợp lệ chỉ chạy handler một lần**.

### 9.2. Tắt GameObject giữa lúc màn hình đang mở

Trường hợp:

```csharp
runtimeMenuGameObject.SetActive(false);
```

Khi controller bị disable, `OnDisable` gọi `UnbindTree`:

1. Gỡ Save/Cancel nếu màn hình đang mở;
2. Gỡ OpenButton;
3. Bỏ reference tới cây VisualElement cũ.

Sau khi bật lại GameObject, `OnEnable` gọi `TryBindTree` để query và đăng ký listener mới. `Start` chỉ là fallback khi tree chưa sẵn trong OnEnable; `treeBound` ngăn bind trùng nếu cả hai cùng chạy.

**Đừng tin rằng cây UI vẫn là đúng object cũ** sau khi UIDocument tắt rồi bật. Hãy query từ `rootVisualElement` hiện hành và coi mỗi lần bind là một owner/lifetime rõ ràng.

### 9.3. Scene transition và singleton

Menu scene cũ bị unload; một service âm thanh hoặc game state có thể sống qua các scene. Cần phân biệt:

- Callback **Button.clicked** thuộc cây UI scene hiện tại;
- Event service như `SettingsChanged` thuộc nơi phát sự kiện, có thể là singleton persistent;
- Scene component phải **unsubscribe khỏi cả hai nguồn** khi không còn tồn tại.

Nếu controller vừa đăng ký Button vừa đăng ký event của service:

```csharp
private void OnEnable()
{
    settingsService.Changed += OnSettingsChanged;
}

private void OnDisable()
{
    settingsService.Changed -= OnSettingsChanged;
}
```

Đây là **mẫu minh họa** cho event C# của service tự thiết kế, không phải code bổ sung trực tiếp vào `SettingsMenuController`. Chỉ dùng khi `settingsService` đã được gán và vòng đời của nó rõ ràng. Nếu service bị đổi instance, phải unsubscribe từ instance cũ trước khi gắn instance mới.

## 10. Kiểm thử “một click — một save”

### 10.1. Ma trận kiểm thử

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Mở lần đầu** | Bấm Open Settings. | Panel hiện; Save/Cancel mỗi nút có một callback. |
| **T2 — Lưu lần đầu** | Chỉnh Slider rồi bấm Save một lần. | Console in một dòng “Đã gọi PlayerPrefs.Save”; bộ đếm +1; panel đóng. |
| **T3 — Đóng/mở nhiều lần** | Mở rồi Cancel 10 lần, lần 11 bấm Save một lần. | Chỉ **một** log Save mới, không tăng 11 lần. |
| **T4 — Show lặp** | Gọi `ShowSettings()` hai lần trong khi panel đang mở. | `panelOpen` chặn bind trùng. |
| **T5 — Hide lặp** | Gọi `HideSettings()` hai lần. | Không ném exception, không gỡ nhầm listener ngoài panel. |
| **T6 — Hủy** | Đổi giá trị UI, bấm Cancel. | Không gọi `PlayerPrefs.Save`; lần mở sau hiện giá trị đã lưu. |
| **T7 — Disable controller** | Tắt `SettingsMenuController.enabled` khi panel mở. | Listener được gỡ; không có Save callback bị giữ lại từ controller. |
| **T8 — Tắt GameObject** | `SetActive(false)` rồi bật lại 5 lượt. | Chỉ một listener trên nút Open mới; bấm Save một lần tăng bộ đếm 1. |
| **T9 — UXML name sai** | Đổi `SaveButton` trong UXML nhưng không đổi code. | Console báo thiếu element; không đăng ký một phần cây sai. |
| **T10 — Rebind** | Tạo lại Source Asset/tree, gọi `RebindCurrentTree()` khi đã sẵn. | Không listener trên tree cũ; tree mới hoạt động đúng. |
| **T11 — Scene unload** | Chuyển sang scene khác khi menu đang mở. | Scene controller hủy đăng ký; không callback chạm UI đã bị hủy. |
| **T12 — Player build** | Chạy trên thiết bị đích; mở/lưu/hủy bằng input có thật. | UI nhận click, dữ liệu lưu/đọc đúng; không tăng số lần gọi khi re-enable. |

### 10.2. Đếm ở đâu để tránh tự đánh lừa?

Đặt `Debug.Log` **ngay sau đúng lời gọi `PlayerPrefs.Save()`**, như script mục 6. Nếu log ở `OnEnable` hoặc `ShowSettings`, log đó chỉ chứng minh màn hình đã được mở, **không đo số lần lưu**.

Trong Play Mode:

1. Xóa Console và bật **Collapse = Off** để nhìn từng log.
2. Mở/đóng bằng Cancel nhiều lần, sau đó Save đúng một lần.
3. Ghi số dòng Save mới phát sinh.
4. Thử phát click ở vị trí nút một lần, không nhấn đúp.
5. Đóng/mở lại và thử tiếp; mỗi click mới thêm một log.
6. Nếu vẫn có nhiều log, tạm đặt breakpoint ở `OnSaveClicked` và xem call stack, hoặc kiểm tra có **hai UIDocument/controller** cùng mở và đang nhận input không.

Một **click phát ra hai sự kiện từ hai Input Modules** hoặc **hai nút nằm chồng lên nhau** là vấn đề khác với cùng Button chứa listener trùng. Bài này giải quyết nguyên nhân listener, nhưng test thực tế vẫn cần kiểm tra event routing khi dự án trộn uGUI và UI Toolkit.

### 10.3. Thử dữ liệu đã lưu

Ở lần chạy sau, mở lại màn hình và quan sát `MusicSlider`/`FullscreenToggle`. Chúng được đặt từ `PlayerPrefs.GetFloat/GetInt` thay vì từ giá trị cũ còn trên UI.

Để test có kết quả lặp lại, có thể đặt giá trị xác định bằng menu trước mỗi test. Không tùy tiện gọi `PlayerPrefs.DeleteAll()` trong game thật; nó xóa các thiết lập PlayerPrefs khác của ứng dụng.

## 11. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Một click Save ghi 2–10 lần sau nhiều lượt mở | Show đăng ký `clicked +=` lặp nhưng Hide không `-=`. | Bind khi Show một lần và Unbind trong Hide; dùng `panelOpen`. |
| `OnDisable` không chạy khi đóng menu | Chỉ thay `style.display` trên VisualElement. | Gọi `HideSettings` để tự gỡ callback; không trông vào MonoBehaviour lifecycle. |
| Đã viết `-= () => Save()` mà vẫn bị gọi nhiều lần | Lambda gỡ khác delegate đã đăng ký. | Method group hoặc cache chính delegate instance. |
| Save bị gọi hai đường cùng lúc | Dùng cả `Button.clicked` và `RegisterCallback<ClickEvent>` cho cùng thao tác. | Chọn một đường sự kiện, chỉ có một điểm commit. |
| Không tìm thấy `SaveButton` | Tên trong UXML khác chuỗi `Q<Button>` hoặc tree chưa sẵn. | Kiểm tra Name, UIDocument Source Asset, query trong OnEnable/Start phù hợp. |
| Sau đổi UXML, button mới không hoạt động | Controller giữ Button từ tree cũ. | Unbind tree cũ rồi query/bind tree mới qua `RebindCurrentTree`. |
| Tắt UIDocument nhưng controller vẫn nhận reference cũ | Chỉ disable UIDocument, không disable controller cùng GO. | Quy định chung lifecycle và rebind sau khi tree mới được tạo. |
| Bấm Hủy nhưng âm lượng đã đổi | Có live preview, không restore giá trị cũ. | Lưu snapshot trước preview; Cancel phải khôi phục. |
| Kéo Slider làm Save nhiều lần | Lưu trong `ChangeEvent<float>`. | Chỉ preview ở ChangeEvent; commit trong SaveButton. |
| PlayerPrefs không có giá trị sau lần chạy | Không gán đúng key, Save chưa được gọi, logic ghi sai hoặc đặc thù platform. | Log dữ liệu trước/đúng điểm Save và đọc lại qua cùng key. |
| UI menu không nhận click trong bản build | Panel Settings, input backend, focus hoặc event routing chưa cấu hình đúng. | Kiểm tra UIDocument và Input System/runtime UI theo platform. |
| Dữ liệu đúng nhưng log Save xuất hiện hai lần ngay từ lần đầu | Có hai controller/UIDocument, hai nút chồng hoặc bind trùng từ `OnEnable` và `Start`. | Kiểm tra Hierarchy, guard `treeBound` và listener ownership. |
| Sau đổi scene callback còn chạm object đã Destroy | Scene component không unsubscribe event của service persistent. | Gỡ event trong OnDisable/OnDestroy tương ứng. |
| Game giật khi người chơi chỉnh Slider | Gọi `PlayerPrefs.Save()` nhiều lần trong ValueChanged. | Gộp ghi ở nút Save; không flush mỗi bước kéo. |

## 12. Quy tắc thiết kế cho menu thực tế

### 12.1. Một listener phải có một owner

Khi review code, đặt câu hỏi:

- Ai đăng ký handler?
- Đăng ký lúc nào?
- Nó tồn tại đến khi nào?
- Gỡ bằng **cùng delegate, cùng element** ở đâu?
- Nếu element được tạo lại, làm sao handler cũ được dọn?
- Có cơ chế bảo đảm `Bind` không chạy hai lần khi cùng màn hình còn mở không?

Nếu không trả lời được câu “ai gỡ?”, callback đó có nguy cơ sống quá vòng đời của màn hình.

### 12.2. Tách thu thập, preview và commit

| Pha | Ví dụ | Có nên `PlayerPrefs.Save()`? |
| --- | --- | --- |
| **Initialize UI** | Đọc giá trị đã lưu và đặt Slider/Toggle. | **Không**. |
| **Edit** | Người chơi kéo Slider, bật Toggle. | **Không**. |
| **Preview** | Nghe thử âm lượng mới. | **Không**. |
| **Cancel** | Bỏ thay đổi và khôi phục preview nếu có. | **Không**. |
| **Commit** | Người chơi bấm Save hợp lệ. | **Có, một lần cho toàn bộ nhóm thiết lập**. |
| **Hide/Unload** | Đóng màn hình, dọn callbacks. | **Không**. |

Nếu game thiết kế **autosave** thay vì nút Save, bạn vẫn cần cùng nguyên tắc vòng đời: debounce/coalesce các thay đổi, xử lý yêu cầu bất đồng bộ và tránh đăng ký listener nhiều lần. Không dùng ví dụ SaveButton này để kết luận mọi menu đều phải có nút xác nhận.

### 12.3. Hiệu năng và mở rộng

Trong ví dụ nhỏ, mỗi click chỉ lưu hai giá trị. Trong game lớn:

- Chuyển việc lưu phức tạp sang **SettingsService** nhận snapshot, có lỗi/rollback rõ ràng.
- Nếu ghi file JSON hoặc gọi API mạng bất đồng bộ, vô hiệu nút khi đang lưu, có **request ID/cancellation** và chỉ cập nhật UI còn sống.
- Đừng giữ một static event trỏ tới màn hình scene cũ sau khi đổi scene.
- Hạn chế cập nhật USS style hoặc toàn bộ visual tree mỗi frame; dùng event-driven state thay vì polling UI vô ích.
- Với nhiều màn hình, xây một **Screen Router** quyết định màn nào hiện, nhưng mỗi màn vẫn chịu trách nhiệm đăng ký/hủy listener của chính mình.
- Kiểm thử trên **player build** vì input, UI font, resolution, quality và chi phí lưu trên thiết bị đích có thể khác Editor.

## 13. Bài tập tự luyện

### Bài 1 — Đếm callback

Mỗi lần mở panel, code thêm `saveButton.clicked += OnSaveClicked`; khi đóng không gỡ. Người chơi mở/đóng ba lượt mà chưa lưu, lần thứ tư mở và bấm Save đúng một lần. Có thể có bao nhiêu lời gọi `OnSaveClicked`? Vì sao?

### Bài 2 — Chọn lifecycle đúng

Một UI Toolkit menu có **UIDocument luôn active**, khi đóng chỉ chạy `settingsPanel.style.display = DisplayStyle.None`. Bạn đăng ký callback trong `OnEnable` và gỡ trong `OnDisable`. Đã đủ cho chính sách “chỉ gắn Save khi panel hiện” chưa? Cần bổ sung hàm nào?

### Bài 3 — Sửa lambda

Code:

```csharp
saveButton.clicked += () => SaveSlot(2);
saveButton.clicked -= () => SaveSlot(2);
```

Viết lại theo một cách có thể gỡ callback đúng khi đóng màn hình. Nêu thêm điều kiện để tránh gắn callback hai lần nếu mở màn hình lặp.

### Bài 4 — Khi UI tree được tạo lại

Một menu thay UXML Source Asset khi đổi ngôn ngữ. Nút `SaveButton` mới hiện lên nhưng controller đang giữ reference tới nút cũ. Nêu trình tự an toàn để khôi phục đăng ký và làm sao kiểm tra không có listener cũ còn được dùng.

### Bài 5 — Kéo Slider và Save

Người chơi kéo Slider qua 20 giá trị, sau đó bấm Save một lần. Với quy tắc mục 12.2, bạn kỳ vọng bao nhiêu lần `PlayerPrefs.Save()`? Nếu muốn live preview âm lượng nhưng bấm Cancel thì phải bổ sung điều gì?

### Gợi ý tự đối chiếu

**Bài 1:** lần mở thứ tư sẽ có **bốn** listener cùng handler nếu mỗi Show đều thêm và không gỡ, nên một click có thể gọi `OnSaveClicked` **bốn lần**.

**Bài 2:** **Chưa đủ**. Đổi `style.display` không kích hoạt `MonoBehaviour.OnDisable`. Thêm `ShowSettings` để bind và `HideSettings` để unbind; `OnDisable` vẫn dùng để dọn toàn bộ khi GameObject thực sự tắt.

**Bài 3:** dùng `saveButton.clicked += OnSaveSlot2` và `-= OnSaveSlot2`, trong đó `OnSaveSlot2` là method gọi `SaveSlot(2)`; hoặc cache một `Action` lambda và dùng đúng instance đó cho cả += và -=. Thêm cờ/guard chỉ bind một lần cho mỗi lượt mở.

**Bài 4:** unsubscribe các Button của tree cũ, bỏ reference, để UIDocument dựng tree mới xong rồi query lại `rootVisualElement` và bind một lần. Chạy test Save sau 5 lần đổi UXML, mỗi click chỉ phát một log. Nếu tài liệu UI cũ còn được cache bởi controller/service, phải dọn reference tương ứng.

**Bài 5:** **một lần Save**, không phải 20 hay 21. Live preview phải dùng ChangeEvent chỉ cập nhật trạng thái nghe thử; Cancel khôi phục snapshot trước preview và gỡ callback preview.

## 14. Checklist hoàn thành

- [ ] Phân biệt `UIDocument`, `VisualElement` và `MonoBehaviour`; biết rõ `style.display` không gọi `OnDisable`.
- [ ] UXML có Name khớp truy vấn `Q<T>` và Panel Settings được gán đúng.
- [ ] Nút Mở được bind đúng một lần cho vòng đời cây UI.
- [ ] Nút Save/Cancel được bind đúng một lần khi panel Show và gỡ khi Hide.
- [ ] Mỗi `+=` có `-=` tương ứng trên **cùng element và handler**.
- [ ] Không gỡ lambda bằng một biểu thức lambda khác.
- [ ] Không vừa dùng `Button.clicked` vừa xử lý `ClickEvent` cho cùng hành động lưu.
- [ ] Có guard chống gọi Show/Bind lặp và có dọn listener khi controller disable/destroy.
- [ ] Nếu thay UXML hoặc UIDocument tree, đã unsubscribe khỏi tree cũ rồi rebind trên tree mới.
- [ ] Khởi tạo UI dùng `SetValueWithoutNotify` nếu cần tránh sự kiện giá trị thay đổi giả.
- [ ] Slider/Toggle chỉ thay giá trị tạm/preview; `PlayerPrefs.Save()` nằm trong một commit handler.
- [ ] Có chính sách Cancel phù hợp, bao gồm restore nếu đã live preview.
- [ ] Đã thử 10–20 lượt Show/Hide và xác minh một click Save chỉ tăng bộ đếm **1**.
- [ ] Đã thử disable GameObject, chuyển scene, Input System và player build trên thiết bị đích.

**Kết luận:** để một lần nhấn chỉ lưu một lần, không chỉ kiểm tra `Button.clicked` mà phải quản lý **vòng đời đăng ký callback**. Với UI Toolkit, ẩn một `VisualElement` không đồng nghĩa tắt MonoBehaviour; hãy bind khi màn hình được phép tương tác, unbind bằng đúng handler khi màn hình đóng, dọn thêm khi UIDocument/controller mất hiệu lực và tập trung mọi thao tác ghi vào **một điểm commit**. Cách tổ chức này giúp menu GAME_UNITY ổn định qua nhiều lượt mở/đóng, chuyển scene và thay đổi giao diện, đồng thời tránh ghi dữ liệu thừa trên thiết bị đích.
