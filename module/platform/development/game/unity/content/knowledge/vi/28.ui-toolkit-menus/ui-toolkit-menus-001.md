# Dựng màn cài đặt âm lượng và độ phân giải bằng UXML, USS và UIDocument trong Unity

Một game cần menu **Cài đặt** để người chơi giảm âm lượng, đổi độ phân giải và chuyển chế độ cửa sổ. Menu phải nhận chuột, bàn phím hoặc gamepad, lưu lựa chọn sau khi thoát game, đồng thời tránh trường hợp người chơi bấm **Hủy** nhưng âm lượng vẫn bị thay đổi. Với **UI Toolkit**, ta có thể tách **cấu trúc bằng UXML**, **giao diện bằng USS** và **hành vi bằng C# trên UIDocument**.

Bài thuộc chương **Menu với UI Toolkit** của module **GAME_UNITY**: phát triển và phát hành game với scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ tạo một menu chạy được trong game, dùng **AudioMixer** cho âm lượng, **Screen** cho cấu hình hiển thị và **PlayerPrefs** cho thiết lập cục bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của `UXML`, `USS`, `UIDocument` và `PanelSettings` trong UI Toolkit runtime.
2. Dựng một menu gồm **hai Slider âm lượng**, **DropdownField độ phân giải**, **Toggle toàn màn hình**, các nút **Áp dụng**, **Hủy thay đổi** và **Mặc định**.
3. Kết nối UI Toolkit controls với C# qua `rootVisualElement.Q<T>()` và các callback.
4. Đổi âm lượng bằng **AudioMixer exposed parameters** với phép chuyển mức tuyến tính sang decibel.
5. Đọc và chọn độ phân giải bằng `Screen.resolutions`, gọi `Screen.SetResolution` đúng nền tảng.
6. Phân biệt **giá trị đã lưu** với **giá trị đang chỉnh**, tránh lưu nhầm trước khi nhấn Áp dụng.
7. Lưu cấu hình bằng PlayerPrefs, xử lý trường hợp màn hình đã đổi hoặc độ phân giải không được hỗ trợ.
8. Kiểm thử giao diện, focus, layout, input, thay đổi scene và hiệu năng trên bản build.

## 2. Kiến trúc của menu

UI Toolkit dùng một cây `VisualElement` để biểu diễn giao diện. `UIDocument` là cầu nối giữa scene GameObject và cây UI runtime; `PanelSettings` quản lý cấu hình panel; `UXML` mô tả các phần tử; `USS` quy định cách chúng được trình bày.

~~~mermaid
flowchart TD
    A[UXML: cấu trúc] --> D[UIDocument / Visual Tree]
    B[USS: style] --> D
    C[PanelSettings: panel] --> D
    D --> E[SettingsMenuController - MonoBehaviour]
    E --> F[AudioMixer: Master/Music dB]
    E --> G[Screen: resolution / fullscreen]
    E --> H[PlayerPrefs: thiết lập đã lưu]
~~~

**Ba loại dữ liệu cần phân biệt:**

| Loại | Ví dụ | Ai sở hữu? |
| --- | --- | --- |
| **Giá trị giao diện đang chỉnh (draft)** | Slider Music vừa được kéo tới 0,35 | SettingsMenuController |
| **Thiết lập đã chấp nhận (saved)** | Music = 0,70 ở lần Áp dụng gần nhất | SettingsMenuController + PlayerPrefs |
| **Trạng thái hệ thống thực tế** | Mixer đang dùng bao nhiêu dB, `Screen.width` đang là bao nhiêu | AudioMixer và Unity/OS |

Trong bài này, **âm lượng chỉ được áp dụng khi nhấn Áp dụng**, không live-preview. Cách làm này giúp Hủy thay đổi chỉ cần bỏ bản nháp. Nếu sản phẩm muốn nghe trước khi kéo Slider, phải bổ sung **preview + rollback** khi Hủy hoặc đóng menu, không chỉ sửa PlayerPrefs.

## 3. Chuẩn bị scene và asset

Tạo một scene thử như sau:

~~~text
SettingsDemo (Scene)
├── SettingsMenuRoot (GameObject)
│   ├── UIDocument
│   │   ├── Panel Settings: SettingsPanel.asset
│   │   └── Source Asset: SettingsMenu.uxml
│   └── SettingsMenuController
├── EventSystem / Input System UI Module (tùy cấu hình)
└── MusicPlayer (AudioSource → Music AudioMixerGroup)

Assets/UI/
├── SettingsMenu.uxml
├── SettingsMenu.uss
└── SettingsPanel.asset

Assets/Audio/
└── GameAudio.mixer
~~~

Trong Editor:

1. Cài/kiểm tra các package UI Toolkit và Input System phù hợp **phiên bản Unity đang dùng**. Các phiên bản Unity hiện đại có hỗ trợ UI Toolkit runtime, nhưng cấu hình input/gamepad và một số control có thể khác nhau.
2. Tạo **Panel Settings Asset** bằng menu tạo asset UI Toolkit tương ứng, đặt tên `SettingsPanel`.
3. Tạo **UI Document** trên `SettingsMenuRoot`, gán Panel Settings và UXML source.
4. Tạo UXML/USS bằng **UI Builder** hoặc chỉnh file văn bản.
5. Dùng **AudioMixer** riêng cho nhạc và âm lượng tổng; không chỉ gắn Slider với `AudioListener.volume` nếu game cần nhiều nhóm âm thanh.

**Chú ý:** `VisualElement` không phải GameObject. Một Button trong UXML không được gắn MonoBehaviour riêng như một Button uGUI; script bên cạnh `UIDocument` truy vấn và gắn callback cho nó.

## 4. Viết UXML: cấu trúc menu

Tạo `SettingsMenu.uxml` với cấu trúc dưới đây. Tất cả giá trị `name` phải **khớp chính xác** với tên được C# truy vấn.

~~~xml
<ui:UXML xmlns:ui="UnityEngine.UIElements">
    <ui:VisualElement name="settings-root" class="settings-root">
        <ui:VisualElement class="settings-panel">
            <ui:Label text="CÀI ĐẶT" class="settings-title" />

            <ui:Label text="Âm thanh" class="section-title" />
            <ui:Slider
                name="master-slider"
                label="Âm lượng tổng"
                low-value="0"
                high-value="1"
                value="1" />
            <ui:Slider
                name="music-slider"
                label="Âm lượng nhạc"
                low-value="0"
                high-value="1"
                value="0.8" />

            <ui:VisualElement name="display-section">
                <ui:Label text="Hiển thị" class="section-title" />
                <ui:DropdownField
                    name="resolution-dropdown"
                    label="Độ phân giải" />
                <ui:Toggle
                    name="fullscreen-toggle"
                    label="Toàn màn hình không viền" />
            </ui:VisualElement>

            <ui:Label
                name="status-label"
                text=""
                class="status-label" />

            <ui:VisualElement class="button-row">
                <ui:Button
                    name="defaults-button"
                    text="Mặc định" />
                <ui:Button
                    name="cancel-button"
                    text="Hủy thay đổi" />
                <ui:Button
                    name="apply-button"
                    text="Áp dụng" />
            </ui:VisualElement>
        </ui:VisualElement>
    </ui:VisualElement>
</ui:UXML>
~~~

**Vì sao không liệt kê độ phân giải ngay trong UXML?** Danh sách của desktop phụ thuộc **màn hình và chế độ được hệ thống báo cáo**. Controller sẽ đọc `Screen.resolutions` và đưa vào DropdownField lúc chạy. UXML chỉ định giao diện, không hard-code `1920 × 1080` như lựa chọn duy nhất.

## 5. Viết USS: định dạng và bố cục linh hoạt

Tạo `SettingsMenu.uss`:

~~~css
.settings-root {
    flex-grow: 1;
    justify-content: center;
    align-items: center;
    padding-left: 18px;
    padding-right: 18px;
    background-color: rgba(7, 12, 22, 0.85);
}

.settings-panel {
    width: 100%;
    max-width: 520px;
    padding-left: 24px;
    padding-right: 24px;
    padding-top: 20px;
    padding-bottom: 20px;
    background-color: rgb(26, 33, 48);
    border-radius: 12px;
}

.settings-title {
    font-size: 26px;
    -unity-font-style: bold;
    color: rgb(245, 245, 245);
    margin-bottom: 14px;
}

.section-title {
    font-size: 18px;
    color: rgb(210, 225, 245);
    margin-top: 12px;
    margin-bottom: 8px;
}

.status-label {
    color: rgb(240, 220, 155);
    white-space: normal;
    margin-top: 14px;
    margin-bottom: 8px;
    min-height: 28px;
}

.button-row {
    flex-direction: row;
    justify-content: flex-end;
    flex-wrap: wrap;
    margin-top: 12px;
}

.button-row Button {
    min-width: 100px;
    margin-left: 6px;
    margin-top: 6px;
}
~~~

**Gắn USS:** mở UXML trong **UI Builder**, thêm stylesheet `SettingsMenu.uss` vào danh sách StyleSheets của visual tree hoặc dùng workflow UXML stylesheet reference tương ứng. Hai file nằm cùng thư mục **không tự động** có nghĩa stylesheet đã được liên kết.

USS dùng layout dạng Flex và các selector/class tương tự CSS nhưng **không phải mọi thuộc tính CSS của trình duyệt đều có trên mọi Unity UI Toolkit version**. Nếu một property không được hỗ trợ hoặc bị cảnh báo, mở Inspector/Style Debugger của UI Builder và dùng property tương ứng của phiên bản đang chạy.

### Quy tắc responsive quan trọng

- Dùng `width: 100%` cùng `max-width` để panel co theo cửa sổ mà không kéo quá rộng trên desktop.
- Không dựa vào một pixel position cố định cho mọi màn hình.
- Cấu hình **PanelSettings** scaling phù hợp reference resolution; USS không thay thế toàn bộ chính sách DPI/safe area.
- Trên mobile, cần kiểm tra **Screen.safeArea**, orientation và bàn phím ảo; panel full screen không đảm bảo tự tránh mọi cutout.

## 6. Tạo AudioMixer và exposed parameters

Tạo `GameAudio.mixer` với tối thiểu hai nhóm:

~~~text
GameAudio.mixer
└── Master
    └── Music

AudioSource nhạc → Output = Music AudioMixerGroup
SFX AudioSource → Output = Master hoặc nhóm SFX riêng
~~~

Trong Audio Mixer window:

1. Chọn fader **Volume** của nhóm `Master`, thực hiện **Expose to Script**.
2. Đổi tên exposed parameter chính xác thành `MasterVolumeDb`.
3. Làm tương tự cho fader nhóm `Music`, đặt `MusicVolumeDb`.
4. Gán AudioSource phát nhạc vào nhóm **Music**; nếu bỏ qua bước này, chỉnh nhạc có thể không tác động đến AudioSource.
5. Gán asset `GameAudio.mixer` vào field `AudioMixer` của SettingsMenuController.

### Vì sao AudioMixer dùng dB?

Slider hiển thị mức tuyến tính từ 0 đến 1. AudioMixer volume thường dùng đơn vị **decibel**. Công thức biên độ:

\[
dB = 20\log_{10}(v), \qquad 0 < v \le 1.
\]

Một vài giá trị tham khảo:

| Slider | dB xấp xỉ | Ý nghĩa |
| --- | ---: | --- |
| 1,00 | 0 dB | Không suy hao so với mức gốc |
| 0,50 | −6,02 dB | Biên độ một nửa |
| 0,10 | −20 dB | Biên độ một phần mười |
| 0,00 | −80 dB trong ví dụ | Mức gần như im lặng của mixer |

Không thể lấy `log10(0)`, nên ví dụ sẽ chuyển **0 → −80 dB**. Khoảng và cảm nhận độ lớn âm thanh còn phụ thuộc AudioMixer, thiết bị phát và nội dung. Slider tuyến tính theo biên độ **không đồng nghĩa** tuyến tính theo cảm nhận của tai; game có thể dùng một đường cong volume riêng sau khi thử nghiệm.

**Nếu Music là nhóm con của Master**, âm lượng Music chịu ảnh hưởng cả fader Master và Music. Đây là chủ ý: giảm Master sẽ giảm toàn bộ game, còn Music chỉ giảm nhạc.

## 7. Độ phân giải và chế độ cửa sổ có tính nền tảng

Trong Unity:

- `Screen.resolutions` cung cấp danh sách những chế độ màn hình hệ thống báo cáo, thường hữu ích trên desktop/fullscreen.
- `Screen.width` và `Screen.height` thể hiện kích thước render/hiển thị hiện tại theo ngữ cảnh runtime.
- `Screen.SetResolution(width, height, FullScreenMode)` gửi yêu cầu đổi độ phân giải và chế độ cửa sổ. Việc áp dụng có thể diễn ra **sau frame hiện tại** và bị hệ điều hành điều chỉnh.
- `FullScreenMode.FullScreenWindow` là chế độ **cửa sổ toàn màn hình không viền**, không tương đương `ExclusiveFullScreen`.
- `Screen.fullScreen`/`Screen.fullScreenMode` phản ánh chế độ hiện tại theo platform.

### Không áp cùng một menu cho mọi thiết bị

| Nền tảng | Chính sách gợi ý |
| --- | --- |
| Windows/macOS/Linux desktop | Cho chọn những kích thước phù hợp; kiểm thử cả windowed/fullscreen |
| Android/iOS | Thường **ẩn Dropdown độ phân giải và Toggle fullscreen**; hệ điều hành quản lý display mode |
| WebGL | Không coi `SetResolution` là API chuyển mode desktop độc lập; phụ thuộc canvas/browser |
| Console/XR | Thiết kế tùy platform SDK, certification và render scale; không sao chép menu desktop |

**Danh sách `Screen.resolutions` có thể chứa nhiều refresh rates cho cùng chiều rộng/chiều cao.** Bài mẫu chỉ chọn **cặp width × height duy nhất**, không cho chỉnh Hz. Nếu game cần refresh rate, phải dùng API tương ứng với Unity version đang dùng và test trên thiết bị cụ thể.

Chọn độ phân giải trong Editor Game view **không tương đương** đổi monitor resolution trong một Player build. Luôn kiểm chứng trên bản build thật.

## 8. Trạng thái đã lưu và bản nháp: mô hình Áp dụng/Hủy

Menu cần hai tập giá trị:

~~~mermaid
stateDiagram-v2
    [*] --> Loaded
    Loaded --> Editing: Di chuyển Slider/Dropdown/Toggle
    Editing --> Editing: Chỉnh thêm
    Editing --> Loaded: Hủy thay đổi
    Editing --> Applying: Áp dụng
    Applying --> Loaded: Lưu lại trạng thái thực tế
    Editing --> Editing: Mặc định - chỉ sửa bản nháp
~~~

| Thao tác | Âm lượng đang phát | PlayerPrefs | Giá trị đang chọn |
| --- | --- | --- | --- |
| Mở menu | Áp dụng giá trị đã lưu từ khi khởi động | Không ghi thêm | Theo giá trị đã lưu |
| Kéo Slider | **Chưa đổi** | Không đổi | Đổi bản nháp |
| Chọn resolution | **Chưa đổi** | Không đổi | Đổi bản nháp |
| Mặc định | **Chưa đổi** | Không đổi | Đặt lại bản nháp |
| Hủy | Giữ giá trị đã lưu | Không đổi | Quay về giá trị đã lưu |
| Áp dụng | Đặt AudioMixer theo bản nháp | Lưu sau áp dụng | Trở thành giá trị đã lưu |

Khi đổi resolution, menu sẽ **đọc lại kích thước thực tế** sau một frame. Nếu hệ điều hành không chấp nhận chính xác yêu cầu, chương trình lưu trạng thái thực được báo cáo và thông báo cho người chơi, tránh liên tục lưu một mode không còn có mặt.

## 9. C# hoàn chỉnh: SettingsMenuController

Tạo file `SettingsMenuController.cs` và gắn vào cùng GameObject với `UIDocument`.

**Giả định:** tên element trong UXML đúng như mục 4, AudioMixer có hai exposed parameters như mục 6, và script là **owner duy nhất** lưu các khóa PlayerPrefs dưới đây. Mã minh họa hướng tới UI Toolkit runtime trên các dòng Unity hiện đại, có điều kiện giới hạn display setting cho mobile/WebGL.

~~~csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Audio;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class SettingsMenuController : MonoBehaviour
{
    [SerializeField] private AudioMixer audioMixer;

    private const string MasterKey = "settings.master.v1";
    private const string MusicKey = "settings.music.v1";
    private const string WidthKey = "settings.width.v1";
    private const string HeightKey = "settings.height.v1";
    private const string FullscreenKey = "settings.fullscreen.v1";

    private const string MasterParameter = "MasterVolumeDb";
    private const string MusicParameter = "MusicVolumeDb";

    private struct DisplaySize
    {
        public int Width;
        public int Height;
        public string Label => $"{Width} × {Height}";

        public DisplaySize(int width, int height)
        {
            Width = width;
            Height = height;
        }
    }

    private readonly List<DisplaySize> sizes =
        new List<DisplaySize>();

    private Slider masterSlider;
    private Slider musicSlider;
    private DropdownField resolutionDropdown;
    private Toggle fullscreenToggle;
    private VisualElement displaySection;
    private Label statusLabel;
    private Button applyButton;
    private Button cancelButton;
    private Button defaultsButton;

    private bool allowDisplayChange;
    private bool applying;

    private int defaultWidth;
    private int defaultHeight;
    private bool defaultFullscreen;

    private float savedMaster;
    private float savedMusic;
    private int savedWidth;
    private int savedHeight;
    private bool savedFullscreen;

    private float draftMaster;
    private float draftMusic;
    private int draftWidth;
    private int draftHeight;
    private bool draftFullscreen;

    private void Awake()
    {
#if UNITY_WEBGL || UNITY_ANDROID || UNITY_IOS
        allowDisplayChange = false;
#else
        allowDisplayChange = !Application.isMobilePlatform;
#endif

        defaultWidth = Screen.width;
        defaultHeight = Screen.height;
        defaultFullscreen = Screen.fullScreen;

        BuildSizeList();

        savedMaster = Mathf.Clamp01(
            PlayerPrefs.GetFloat(MasterKey, 1f));
        savedMusic = Mathf.Clamp01(
            PlayerPrefs.GetFloat(MusicKey, 0.8f));

        savedWidth = PlayerPrefs.GetInt(
            WidthKey, defaultWidth);
        savedHeight = PlayerPrefs.GetInt(
            HeightKey, defaultHeight);
        savedFullscreen = PlayerPrefs.GetInt(
            FullscreenKey, defaultFullscreen ? 1 : 0) == 1;

        // Màn hình/monitor có thể đã thay từ lần chơi trước.
        if (!HasSize(savedWidth, savedHeight))
        {
            savedWidth = defaultWidth;
            savedHeight = defaultHeight;
        }

        RestoreDraft();
    }

    private void Start()
    {
        // Đặt AudioMixer ở Start thay vì Awake/OnEnable.
        if (!TrySetAudio(savedMaster, savedMusic))
            SetStatus("Chưa cấu hình AudioMixer/exposed parameters.");

        // Chỉ dùng setting desktop khi đã lưu từ phiên trước.
        if (allowDisplayChange &&
            PlayerPrefs.HasKey(WidthKey) &&
            PlayerPrefs.HasKey(HeightKey))
        {
            Screen.SetResolution(
                savedWidth, savedHeight,
                savedFullscreen
                    ? FullScreenMode.FullScreenWindow
                    : FullScreenMode.Windowed);
        }
    }

    private void OnEnable()
    {
        UIDocument document = GetComponent<UIDocument>();
        VisualElement root = document != null
            ? document.rootVisualElement : null;

        if (root == null)
        {
            Debug.LogError("UIDocument chưa có Visual Tree.", this);
            return;
        }

        masterSlider = root.Q<Slider>("master-slider");
        musicSlider = root.Q<Slider>("music-slider");
        resolutionDropdown =
            root.Q<DropdownField>("resolution-dropdown");
        fullscreenToggle = root.Q<Toggle>("fullscreen-toggle");
        displaySection = root.Q<VisualElement>("display-section");
        statusLabel = root.Q<Label>("status-label");

        applyButton = root.Q<Button>("apply-button");
        cancelButton = root.Q<Button>("cancel-button");
        defaultsButton = root.Q<Button>("defaults-button");

        if (masterSlider == null || musicSlider == null ||
            resolutionDropdown == null || fullscreenToggle == null ||
            applyButton == null || cancelButton == null ||
            defaultsButton == null)
        {
            Debug.LogError("Tên element trong UXML không khớp.", this);
            return;
        }

        masterSlider.RegisterValueChangedCallback(OnMasterChanged);
        musicSlider.RegisterValueChangedCallback(OnMusicChanged);
        resolutionDropdown.RegisterValueChangedCallback(OnSizeChanged);
        fullscreenToggle.RegisterValueChangedCallback(OnFullscreenChanged);

        applyButton.clicked += OnApplyClicked;
        cancelButton.clicked += OnCancelClicked;
        defaultsButton.clicked += OnDefaultsClicked;

        RenderDraft();
    }

    private void OnDisable()
    {
        if (applying)
        {
            // Commit đã ghi trước yield; hủy bước xác minh nếu
            // menu bị đóng và mở khóa controls cho lần mở sau.
            StopAllCoroutines();
            applying = false;
            if (applyButton != null) applyButton.SetEnabled(true);
            if (cancelButton != null) cancelButton.SetEnabled(true);
            if (defaultsButton != null) defaultsButton.SetEnabled(true);
            if (masterSlider != null) masterSlider.SetEnabled(true);
            if (musicSlider != null) musicSlider.SetEnabled(true);
            if (resolutionDropdown != null)
                resolutionDropdown.SetEnabled(true);
            if (fullscreenToggle != null)
                fullscreenToggle.SetEnabled(true);
        }

        if (masterSlider != null)
            masterSlider.UnregisterValueChangedCallback(OnMasterChanged);
        if (musicSlider != null)
            musicSlider.UnregisterValueChangedCallback(OnMusicChanged);
        if (resolutionDropdown != null)
            resolutionDropdown.UnregisterValueChangedCallback(OnSizeChanged);
        if (fullscreenToggle != null)
            fullscreenToggle.UnregisterValueChangedCallback(OnFullscreenChanged);

        if (applyButton != null)
            applyButton.clicked -= OnApplyClicked;
        if (cancelButton != null)
            cancelButton.clicked -= OnCancelClicked;
        if (defaultsButton != null)
            defaultsButton.clicked -= OnDefaultsClicked;

        // Bỏ các chỉnh sửa chưa Apply khi đóng menu.
        RestoreDraft();
    }

    private void BuildSizeList()
    {
        sizes.Clear();

        foreach (Resolution resolution in Screen.resolutions)
            AddSize(resolution.width, resolution.height);

        AddSize(Screen.width, Screen.height);

        sizes.Sort((a, b) =>
            a.Width != b.Width
                ? a.Width.CompareTo(b.Width)
                : a.Height.CompareTo(b.Height));
    }

    private void AddSize(int width, int height)
    {
        if (width <= 0 || height <= 0 ||
            HasSize(width, height))
            return;

        sizes.Add(new DisplaySize(width, height));
    }

    private bool HasSize(int width, int height)
    {
        foreach (DisplaySize size in sizes)
        {
            if (size.Width == width && size.Height == height)
                return true;
        }

        return false;
    }

    private void RestoreDraft()
    {
        draftMaster = savedMaster;
        draftMusic = savedMusic;
        draftWidth = savedWidth;
        draftHeight = savedHeight;
        draftFullscreen = savedFullscreen;
    }

    private void RenderDraft()
    {
        if (masterSlider == null || musicSlider == null ||
            resolutionDropdown == null || fullscreenToggle == null)
            return;

        masterSlider.SetValueWithoutNotify(draftMaster);
        musicSlider.SetValueWithoutNotify(draftMusic);

        List<string> labels = new List<string>();
        foreach (DisplaySize size in sizes)
            labels.Add(size.Label);

        resolutionDropdown.choices = labels;

        foreach (DisplaySize size in sizes)
        {
            if (size.Width == draftWidth &&
                size.Height == draftHeight)
            {
                resolutionDropdown.SetValueWithoutNotify(size.Label);
                break;
            }
        }

        fullscreenToggle.SetValueWithoutNotify(draftFullscreen);

        if (displaySection != null)
        {
            displaySection.style.display =
                allowDisplayChange
                    ? DisplayStyle.Flex
                    : DisplayStyle.None;
        }
    }

    private void OnMasterChanged(ChangeEvent<float> evt)
    {
        draftMaster = Mathf.Clamp01(evt.newValue);
    }

    private void OnMusicChanged(ChangeEvent<float> evt)
    {
        draftMusic = Mathf.Clamp01(evt.newValue);
    }

    private void OnSizeChanged(ChangeEvent<string> evt)
    {
        foreach (DisplaySize size in sizes)
        {
            if (size.Label != evt.newValue)
                continue;

            draftWidth = size.Width;
            draftHeight = size.Height;
            break;
        }
    }

    private void OnFullscreenChanged(ChangeEvent<bool> evt)
    {
        draftFullscreen = evt.newValue;
    }

    private void OnDefaultsClicked()
    {
        if (applying)
            return;

        draftMaster = 1f;
        draftMusic = 0.8f;
        draftWidth = defaultWidth;
        draftHeight = defaultHeight;
        draftFullscreen = defaultFullscreen;

        RenderDraft();
        SetStatus("Đã chọn mặc định; nhấn Áp dụng để lưu.");
    }

    private void OnCancelClicked()
    {
        if (applying)
            return;

        RestoreDraft();
        RenderDraft();
        SetStatus("Đã hủy các thay đổi chưa áp dụng.");
    }

    private void OnApplyClicked()
    {
        if (applying)
            return;

        if (!TrySetAudio(draftMaster, draftMusic))
        {
            // Tránh giữ trạng thái âm lượng thay đổi dở.
            TrySetAudio(savedMaster, savedMusic);
            SetStatus("Lỗi AudioMixer. Kiểm tra exposed parameters.");
            return;
        }

        StartCoroutine(ApplyAndSave());
    }

    private IEnumerator ApplyAndSave()
    {
        applying = true;
        applyButton.SetEnabled(false);
        cancelButton.SetEnabled(false);
        defaultsButton.SetEnabled(false);
        masterSlider.SetEnabled(false);
        musicSlider.SetEnabled(false);
        resolutionDropdown.SetEnabled(false);
        fullscreenToggle.SetEnabled(false);

        int requestedWidth = draftWidth;
        int requestedHeight = draftHeight;
        bool requestedFullscreen = draftFullscreen;

        // Commit giá trị ngay trước yield để không mất dữ liệu
        // nếu menu hoặc scene bị đóng trong lúc đổi resolution.
        savedMaster = draftMaster;
        savedMusic = draftMusic;
        PlayerPrefs.SetFloat(MasterKey, savedMaster);
        PlayerPrefs.SetFloat(MusicKey, savedMusic);

        if (allowDisplayChange)
        {
            savedWidth = requestedWidth;
            savedHeight = requestedHeight;
            savedFullscreen = requestedFullscreen;
            PlayerPrefs.SetInt(WidthKey, savedWidth);
            PlayerPrefs.SetInt(HeightKey, savedHeight);
            PlayerPrefs.SetInt(
                FullscreenKey, savedFullscreen ? 1 : 0);

            Screen.SetResolution(
                requestedWidth, requestedHeight,
                requestedFullscreen
                    ? FullScreenMode.FullScreenWindow
                    : FullScreenMode.Windowed);
        }

        PlayerPrefs.Save();

        // SetResolution thường có hiệu lực sau frame hiện tại.
        if (allowDisplayChange)
            yield return new WaitForEndOfFrame();

        bool displayAccepted = true;
        if (allowDisplayChange)
        {
            savedWidth = Screen.width;
            savedHeight = Screen.height;
            savedFullscreen = Screen.fullScreen;

            displayAccepted =
                savedWidth == requestedWidth &&
                savedHeight == requestedHeight &&
                savedFullscreen == requestedFullscreen;

            PlayerPrefs.SetInt(WidthKey, savedWidth);
            PlayerPrefs.SetInt(HeightKey, savedHeight);
            PlayerPrefs.SetInt(
                FullscreenKey, savedFullscreen ? 1 : 0);

            BuildSizeList();
            PlayerPrefs.Save();
        }

        RestoreDraft();
        RenderDraft();

        applying = false;
        applyButton.SetEnabled(true);
        cancelButton.SetEnabled(true);
        defaultsButton.SetEnabled(true);
        masterSlider.SetEnabled(true);
        musicSlider.SetEnabled(true);
        resolutionDropdown.SetEnabled(true);
        fullscreenToggle.SetEnabled(true);

        SetStatus(displayAccepted
            ? "Đã áp dụng và lưu cài đặt."
            : "Âm lượng đã lưu; hệ thống dùng chế độ hiển thị khác yêu cầu.");
    }

    private bool TrySetAudio(float master, float music)
    {
        if (audioMixer == null)
            return false;

        bool masterOk = audioMixer.SetFloat(
            MasterParameter, ToDecibels(master));
        bool musicOk = audioMixer.SetFloat(
            MusicParameter, ToDecibels(music));

        return masterOk && musicOk;
    }

    private static float ToDecibels(float linear)
    {
        if (linear <= 0.0001f)
            return -80f;

        return 20f * Mathf.Log10(Mathf.Clamp01(linear));
    }

    private void SetStatus(string message)
    {
        if (statusLabel != null)
            statusLabel.text = message;
    }
}
~~~

### Đọc thiết kế từ mã

- `Awake` chỉ lấy cấu hình, không gọi `AudioMixer.SetFloat`; cấu hình mixer được áp dụng ở `Start`.
- `OnEnable` truy vấn element và đăng ký callbacks; `OnDisable` hủy callbacks đối xứng để tránh nhân đôi khi mở lại menu.
- `SetValueWithoutNotify` dùng khi render từ model; nếu gán `value` thông thường, callback UI có thể tự sửa bản nháp ngay trong quá trình khởi tạo.
- `Screen.resolutions` được **gộp theo width × height**, tránh lặp cùng một kích thước với nhiều refresh rates.
- `RenderDraft` chỉ đổi UI. **Hủy** và **Mặc định** không tự ghi PlayerPrefs hoặc đổi AudioMixer.
- `Áp dụng` thay audio trước, yêu cầu đổi display, quan sát kích thước thực sau frame và **chỉ lưu lựa chọn đã áp dụng hoặc được hệ thống báo cáo**.
- Các nút bị khóa trong lúc Apply, tránh hai yêu cầu `Screen.SetResolution` đua nhau.
- Nếu menu đóng giữa lúc Apply, ví dụ sẽ hủy bước **xác minh sau frame**, nhưng cài đặt yêu cầu đã được lưu trước đó và controls được mở khóa cho lần mở sau. **Trong game thật**, đưa quy trình Apply sang service sống xuyên scene hoặc giữ panel active tới khi xác minh xong; khi mở lại cần đồng bộ với trạng thái màn hình thật. Không dùng mẫu này như bộ quản lý nhiều monitor đầy đủ.

**Giới hạn có chủ đích:** ví dụ không cho chọn refresh rate riêng, không hỗ trợ nhiều monitor, Exclusive Fullscreen, HDR mode hoặc window sizing tự do. Đây là những quyết định cần policy/UI và kiểm thử platform riêng, không nên mặc định bổ sung bằng cách đặt giá trị tùy tiện.

## 10. Kiểm tra dữ liệu và lỗi cấu hình

| Hiện tượng | Khả năng cao | Cách xác minh |
| --- | --- | --- |
| Slider hoạt động nhưng âm lượng không đổi sau Apply | AudioSource không route vào Mixer hoặc exposed name sai | Kiểm tra Output Group, `MasterVolumeDb`/`MusicVolumeDb` |
| Cả SFX và Music thay đổi khi kéo Music | Music được route vào Master thay vì Music subgroup, hoặc cấu hình Mixer sai | Kiểm tra AudioMixerGroup routing |
| UI không hiển thị | UIDocument thiếu PanelSettings/UXML, root bị ẩn, USS sai | Kiểm tra UIDocument, UI Builder, Panel Debugger |
| Click nút không chạy | Tên UXML và `Q<>()` không khớp, panel/input chưa nhận event | Kiểm tra Console và input setup |
| Mở lại menu callback chạy hai lần | Quên Unregister hoặc gắn callback nhiều lần | Kiểm tra lifecycle OnEnable/OnDisable |
| Dropdown rỗng trên một platform | `Screen.resolutions` không có danh sách desktop | Fallback current size, ẩn setting nếu không phù hợp |
| Fullscreen nhìn không đổi độ phân giải | Borderless fullscreen do OS quyết định kích thước hiển thị | Kiểm tra Screen.width/height/mode sau frame |
| Resolution trong Editor không như kỳ vọng | Game view không phải Player desktop | Kiểm tra trong standalone build |
| Restart game mất lựa chọn | Không lưu PlayerPrefs hoặc script khác ghi đè | Kiểm tra Save, key names và Start initialization |
| Chuyển scene khiến âm lượng trở về mặc định | Scene khác chỉnh AudioMixer hoặc settings owner mất lifecycle | Cần một SettingsService/AudioService sở hữu chung |
| Mobile không có lựa chọn resolution | Được ẩn theo policy bài học | Đây là thiết kế có chủ đích, không phải lỗi |
| Menu bị cắt ở màn hẹp | USS padding/width, PanelSettings scaling, safe area | Test resolution, scale, localization |

### Cách debug theo lớp

1. **Visual tree:** có đúng `UIDocument`, UXML, USS và tên element không?
2. **Callback:** nhấn nút có gọi `OnApplyClicked` không?
3. **Model:** giá trị draft và saved có đúng không?
4. **Audio:** `AudioMixer.SetFloat` trả true và AudioSource route đúng group không?
5. **Display:** build platform có hỗ trợ mode được yêu cầu không; Screen thực tế sau frame là gì?
6. **Persistence:** PlayerPrefs có được ghi sau Apply và load ở Start lần tiếp theo không?

## 11. Audio Mixer, PlayerPrefs và vòng đời giữa các scene

Ở demo một scene, SettingsMenuController vừa làm view vừa điều khiển hệ thống. Với game có Main Menu, Gameplay và nhiều scene, nên **tách dữ liệu settings thành một service**:

~~~text
SettingsMenuView (UI Toolkit, có thể hủy khi đóng)
            |
            v
SettingsService (owner xuyên scene)
            |
            +-- AudioMixer configuration
            +-- Display configuration
            +-- PlayerPrefs persistence
~~~

**Tại sao cần tách?** AudioMixer có thể dùng xuyên scene; đổi sang gameplay không nên làm volume về mặc định do một AudioManager mới `Awake` đặt giá trị cũ. Dịch vụ settings có một nguồn sự thật, xử lý những thay đổi từ keyboard shortcut hoặc màn hình tùy chọn khác, và menu chỉ là adapter.

PlayerPrefs thích hợp cho **thiết lập nhỏ, không nhạy cảm** như slider volume hay window mode. Không dùng PlayerPrefs để lưu mật khẩu, token hoặc dữ liệu cần chống sửa. Với cloud save hoặc profile nhiều người dùng, cần tầng lưu dữ liệu khác, có version schema và cơ chế đồng bộ.

**Quy tắc sở hữu:** chỉ một service được phép quyết định âm lượng cuối cùng của AudioMixer. Nếu cùng lúc dùng `AudioListener.volume`, Mixer fader và hai AudioManager khác nhau, rất khó biết điều gì đang thực sự kiểm soát sound.

## 12. Focus, input và menu tạm dừng

Menu settings thường mở khi gameplay đang pause. **Pause thế giới** không đồng nghĩa **tắt UI input**:

- Giữ UI input hoạt động để Slider/Dropdown/Buttons nhận pointer, gamepad navigation và Submit/Cancel.
- Tắt hoặc chuyển action map của **gameplay controls** riêng, không vô hiệu hóa toàn bộ input system.
- Khi menu xuất hiện, đặt focus vào một control hợp lý (ví dụ nút Áp dụng hoặc Slider đầu tiên) theo **API focus của phiên bản**.
- Khi đóng, trả focus về màn hình trước, không để D-pad vô tình điều khiển Player.
- Nếu có uGUI Canvas cùng lúc, kiểm tra **sorting, focus và pointer routing** để click không xuyên qua menu.
- Với `Time.timeScale = 0`, UI Toolkit events vẫn cần được xử lý, nhưng coroutine/animation liên quan đến **scaled time** cần chọn cách cập nhật phù hợp. Ví dụ Apply chờ `WaitForEndOfFrame`, không dùng `WaitForSeconds` đang bị pause.

### Những input cần thử

| Input | Kiểm tra |
| --- | --- |
| Mouse | Click, kéo Slider, mở Dropdown, click ngoài |
| Touch | Chạm Slider, cuộn danh sách, nút đủ lớn |
| Keyboard | Tab, Enter/Space, Escape, focus indicator |
| Gamepad | D-pad/analog navigation, Submit/Cancel, Slider step |
| Pause | Gameplay dừng nhưng menu tiếp tục nhận input |
| Modal | Dropdown phủ nội dung khác mà không kích hoạt gameplay |

Sự hỗ trợ navigation, gamepad và accessibility **có thể khác theo Unity version và Input System setup**. Test trong Player build với thiết bị thật; không suy từ việc click chuột trong Editor mà menu sẽ chạy đúng trên console.

## 13. Hiệu năng và trải nghiệm khi thay cấu hình

Menu thường chỉ có vài controls nên chi phí thấp, nhưng vẫn có các điểm cần lưu ý:

- **Không tái dựng Visual Tree mỗi frame**; tạo cấu trúc qua UIDocument rồi cache `Slider`, `DropdownField`, `Button`.
- Không gọi `root.Q<T>()` liên tục trong Update hoặc render lại mọi text khi không có thay đổi.
- `Screen.SetResolution` có thể khiến swapchain/render target và layout phải cấu hình lại; không gọi trong mỗi `ChangeEvent` khi người chơi chỉ di chuyển Dropdown.
- `PlayerPrefs.Save` chỉ thực hiện khi Apply; không ghi đĩa theo từng nấc kéo Slider.
- Với thay đổi resolution, UI có thể tạm mất focus hoặc bị scale; kiểm tra layout sau khi hệ thống áp dụng.
- Thay audio fader khi người chơi bấm Apply không cần tái tạo AudioSource.
- Tối ưu cảm nhận: trạng thái nút Apply, thông báo lỗi và fallback rõ ràng quan trọng hơn vi chỉnh vài microsecond ở màn chỉ có một panel.

**Đo trên build** nếu dự án có menu nhiều style/animation hoặc màn 4K/mobile: xem UI Toolkit panel update, layout, GPU render, GC allocation và frame spike khi thay resolution. Đừng coi một con số FPS trong Editor là chứng cứ duy nhất.

## 14. Những giới hạn cần thiết kế thêm khi làm sản phẩm

Ví dụ trên cố tình tập trung vào **UXML + USS + UIDocument + AudioMixer + Screen**. Một sản phẩm thương mại có thể cần:

- **Áp dụng rồi xác nhận trong 10–15 giây:** nếu độ phân giải khiến màn hình khó đọc, tự quay về mode trước. Cần countdown theo unscaled time và rollback nếu không có xác nhận.
- **Đổi màn hình/monitor:** làm mới danh sách resolution khi người dùng chuyển display, không chỉ khi Awake.
- **Refresh rate, VSync và target FPS:** cấu hình riêng, tránh trộn `Application.targetFrameRate` và `QualitySettings.vSyncCount` thiếu chính sách.
- **Âm lượng SFX/Voice:** thêm AudioMixer subgroups và sliders với tên exposed parameter riêng.
- **Live-preview audio:** áp tạm thời khi kéo và **restore snapshot** khi Cancel/Close/scene unload.
- **Localization:** text qua localization tables, font dự phòng cho tiếng Việt và các ngôn ngữ khác; không hard-code mọi nhãn khi phát hành đa ngôn ngữ.
- **Safe area/accessibility:** hiển thị thông tin khi resize, điều hướng bằng keyboard/gamepad, focus rõ, cỡ chữ/contrast và hỗ trợ của platform.
- **Multi-user profiles/cloud settings:** cấu hình cho từng user, versioning và xử lý conflict thay vì một bộ PlayerPrefs toàn ứng dụng.

Các tính năng này nên được bổ sung khi có **yêu cầu rõ và test case cụ thể**, không tự tạo một framework settings quá lớn cho menu đầu tiên.

## 15. Bài thực hành: menu Settings có Áp dụng/Hủy đúng nghĩa

**Bối cảnh:** game Unity có một màn Main Menu, một scene Gameplay với AudioSource nhạc nền và hệ UI Toolkit runtime. Bạn cần một menu thiết lập **âm lượng tổng**, **âm lượng nhạc**, **độ phân giải** và **toàn màn hình**.

### Dữ kiện

| Hạng mục | Yêu cầu |
| --- | --- |
| Master volume | Slider 0–1, mặc định 1 |
| Music volume | Slider 0–1, mặc định 0,8 |
| AudioMixer params | `MasterVolumeDb`, `MusicVolumeDb` |
| Resolution | Danh sách width × height không trùng, lấy từ `Screen.resolutions` |
| Fullscreen | Toggle borderless fullscreen trên desktop |
| Hủy | Không đổi âm lượng thật, không ghi PlayerPrefs |
| Mặc định | Chỉ đưa bản nháp về 1 và 0,8 cùng display ban đầu |
| Áp dụng | Áp mixer/display, lưu vào PlayerPrefs |
| Mobile/WebGL | Không cho điều khiển display mode desktop |
| Build | Kiểm tra desktop và thiết bị đích khác nếu có |

### Các bước thực hiện

1. Tạo `SettingsPanel.asset`, `SettingsMenu.uxml`, `SettingsMenu.uss` và liên kết chính xác.
2. Tạo `GameAudio.mixer` với Master/Music, expose hai Volume faders bằng đúng tên.
3. Gán AudioSource nhạc vào Music AudioMixerGroup; chạy thử nhạc để nghe thay đổi thực.
4. Tạo UIDocument và SettingsMenuController, gán AudioMixer trong Inspector.
5. Mở menu, chỉnh Master=0,5 và Music=0,25 nhưng **nhấn Hủy**. Xác nhận âm lượng vẫn như trước và khi mở lại sliders trở về giá trị đã lưu.
6. Chỉnh lại Master=0,5, Music=0,25 rồi **Áp dụng**. Xác nhận Master xấp xỉ −6,02 dB và Music xấp xỉ −12,04 dB; nếu Music là subgroup của Master, nhạc chịu cả hai mức suy hao.
7. Chọn một resolution hợp lệ trên desktop, bấm Áp dụng, đợi frame tiếp theo và kiểm tra kích thước thực tế được Unity báo cáo.
8. Đóng và mở lại game. Xác nhận hai slider lấy đúng PlayerPrefs và Mixer được thiết lập ở Start.
9. Chỉnh bản nháp rồi bấm **Mặc định**; trước khi Apply, PlayerPrefs vẫn chưa thay. Bấm Hủy để xác nhận giữ giá trị đã lưu.
10. Thử cửa sổ rất hẹp, 16:9 và 21:9; xem USS panel có bị cắt text/nút không.
11. Chạy ở mobile/WebGL nếu có build target; xác nhận phần Display được ẩn và audio vẫn hoạt động.
12. Thử keyboard/gamepad và mở menu khi gameplay pause; focus/menu không làm Player vô tình di chuyển.

### Bảng tự đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| UIDocument khởi tạo | Menu hiển thị với USS đúng |
| Di chuyển slider nhưng chưa Apply | AudioMixer chưa thay đổi |
| Hủy sau khi chỉnh | Sliders trở về saved, PlayerPrefs không đổi |
| Apply Master=0,5 | Exposed parameter xấp xỉ −6 dB |
| Apply Music=0,25 | Exposed parameter xấp xỉ −12 dB |
| Mixer Music subgroup | Master và Music cùng tác động đúng nhóm |
| Chọn resolution | Dropdown không có mục trùng width × height |
| Apply desktop | Screen phản ánh mode được hỗ trợ hoặc báo điều chỉnh |
| Restart game | Cấu hình đã lưu được đọc lại |
| Mặc định rồi Hủy | Không ghi nhầm giá trị mặc định |
| Mobile/WebGL | Ẩn điều khiển resolution/fullscreen desktop |
| Đóng/mở menu nhiều lần | Không gọi Apply hai lần do callback trùng |
| Pause + gamepad | Menu nhận input; gameplay bị khóa |
| Bản build | Không có Missing Reference, lỗi Mixer hoặc màn hình trống |

**Tiêu chí thành công:** một người dùng có thể chỉnh, áp dụng, hủy và mở lại menu mà **giao diện, âm thanh thực, chế độ hiển thị và dữ liệu lưu luôn nhất quán**. Những trường hợp platform từ chối resolution phải có thông báo, không được coi là đã áp dụng thành công chỉ vì `SetResolution` không ném exception.

## 16. Câu hỏi ôn tập

1. `UIDocument`, `PanelSettings`, UXML và USS giữ những vai trò nào?
2. Vì sao cần dùng `rootVisualElement.Q<T>()` thay vì `GetComponent<Button>()` để tìm UI Toolkit Button?
3. Tại sao tên `name` trong UXML phải khớp chuỗi được truy vấn bằng C#?
4. `SetValueWithoutNotify` khác gán `value` trực tiếp khi khởi tạo menu ở điểm nào?
5. Vì sao AudioMixer SetFloat cần giá trị dB thay vì Slider 0–1 và phải xử lý Slider bằng 0?
6. Khi Music nằm dưới Master trong AudioMixer, điều gì xảy ra nếu cả hai Slider cùng giảm?
7. Vì sao cần hai tập **draft** và **saved** cho menu có nút Hủy?
8. Tại sao không gọi `Screen.SetResolution` trong mỗi sự kiện Dropdown thay đổi?
9. Vì sao danh sách `Screen.resolutions` có thể có những cặp width × height lặp lại?
10. Điều gì khác nhau giữa FullScreenWindow và ExclusiveFullScreen?
11. Vì sao phải thử đổi độ phân giải ở standalone Player build thay vì chỉ ở Editor Game view?
12. Tại sao nên ẩn tùy chọn resolution/fullscreen desktop trên mobile/WebGL?
13. Những trường hợp nào đòi hỏi rollback sau khi áp dụng resolution?
14. Vì sao PlayerPrefs không phù hợp để lưu token hoặc mật khẩu?
15. Nếu Settings menu tắt trước khi coroutine Apply hoàn thành, phải xử lý lifecycle thế nào?
16. Khi dùng menu UI Toolkit lúc gameplay pause, cần giữ hệ input nào còn hoạt động?
17. Những chỉ số nào cần đo nếu menu trở nên nặng do layout, nhiều styles hoặc resize liên tục?

**Kết luận:** Một màn cài đặt Unity UI Toolkit tốt bắt đầu bằng **UXML cho cấu trúc, USS cho style, UIDocument/PanelSettings cho runtime và một controller sở hữu trạng thái bản nháp/đã lưu**. AudioMixer cung cấp âm lượng theo nhóm, Screen cung cấp khả năng điều khiển hiển thị tùy nền tảng và PlayerPrefs giữ cấu hình nhỏ giữa các lần chạy. Giữ các thao tác Áp dụng, Hủy và Mặc định nhất quán, kiểm tra input/layout sau resize và xác minh trên Player build trước khi phát hành.

