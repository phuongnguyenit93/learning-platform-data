# Quản lý màn hình, tỉ lệ, safe area và thay đổi định hướng

## Mục tiêu học tập

Một HUD Unity đặt nút **Pause** ở góc trên bên phải trông đúng trên màn hình Game view 1920×1080 nhưng bị camera trước che trên điện thoại tai thỏ; thanh máu biến mất khi người chơi xoay ngang; cửa sổ inventory bị cắt trên máy tính bảng hoặc Android chia đôi màn hình. Sửa bằng cách cộng cứng “40 px từ mép trên” chỉ giải quyết một thiết bị và có thể tạo lỗi ở thiết bị khác.

Bài thuộc chương **Thiết bị và nền tảng** của module **GAME_UNITY**: phát triển và phát hành game bằng Unity, tổ chức scene/GameObject/prefab, viết C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **phân biệt độ phân giải, tỉ lệ màn hình, vùng an toàn và định hướng**, rồi thiết kế UI/camera thích nghi có thể kiểm thử.

Sau bài học, bạn có thể:

1. Phân biệt **screen size, aspect ratio, reference resolution, pixels, Canvas units, DPI** và **safe area**.
2. Cấu hình **Canvas Scaler, RectTransform anchors, layout groups** cho nhiều kích cỡ màn hình.
3. Dùng `Screen.safeArea` để giữ HUD và vùng chạm khỏi notch, Dynamic Island/camera cutout và cạnh bị che.
4. Quản lý **portrait, landscape, autorotation** và phản ứng với thay đổi kích thước cửa sổ.
5. Hiểu tác động của tỉ lệ lên **Camera.orthographicSize, Camera.aspect, FOV và bố cục gameplay**.
6. Viết mã C# để áp dụng Safe Area, đổi bố cục khi màn hình thay dạng và giữ camera 2D đủ vùng nhìn.
7. Kiểm tra UI trên **Device Simulator và Player thực** ở Android/iOS/desktop, kể cả split-screen, resizable windows và màn hình lạ.
8. Tránh các lỗi layout rebuild, touch mapping, keyboard che input và nhầm độ phân giải render với kích thước UI.

> **Tư duy chính:** một màn hình có thể đổi **kích thước, tỉ lệ, vùng được sử dụng an toàn và định hướng** độc lập với nhau. Hãy thích ứng theo **kích thước vùng hiển thị thực** thay vì chỉ nhận diện “đây là điện thoại Android” hay hardcode từng model máy.

---

## 1. Bốn khái niệm dễ bị trộn lẫn

| Khái niệm | Nguồn Unity | Ý nghĩa |
| --- | --- | --- |
| **Kích thước cửa sổ Player** | `Screen.width`, `Screen.height` | Chiều rộng/cao vùng Player hiện tại theo pixel Unity báo cáo. |
| **Aspect ratio** | `Screen.width / (float)Screen.height` | Tỉ số rộng/cao, **không có đơn vị**. |
| **Độ phân giải thiết kế UI** | `CanvasScaler.referenceResolution` | Mốc để tính scale/bố cục UI, **không bắt thiết bị chạy đúng độ phân giải đó**. |
| **Safe area** | `Screen.safeArea` | Hình chữ nhật pixel bên trong cửa sổ Player tránh vùng có thể không nhìn/chạm được an toàn. |
| **Cutout** | `Screen.cutouts` nếu được platform hỗ trợ | Các vùng cắt thực tế, có thể không bao hết đặc điểm hình dạng phức tạp. |
| **Định hướng logic** | `Screen.orientation` | Portrait/Landscape và chế độ tự xoay của **ứng dụng**, khác với tư thế cảm biến. |
| **DPI** | `Screen.dpi` | Độ dày pixel vật lý do thiết bị báo; có thể 0/không tin cậy ở một số platform. |
| **Độ phân giải render nội bộ** | Dynamic Resolution/Render Scale tùy pipeline | Số pixel GPU render scene; không nhất thiết bằng kích thước UI hoặc pixel vật lý của panel. |

**Không suy từ 1080×2400 rằng UI có đúng 1.080 “đơn vị RectTransform” theo chiều ngang.** Khi dùng `Canvas Scaler`, local size của UI được quy đổi theo scale factor. Ngược lại, `Screen.safeArea` được báo trong **tọa độ pixel của cửa sổ Player**, cần chuyển đổi trước khi gán vào anchors.

### 1.1. Tỉ lệ của một số màn hình minh họa

| Màn hình ví dụ | Aspect ratio | Cảm nhận UI |
| --- | ---: | --- |
| 1920×1080 landscape | \(1920/1080\approx1{,}778\) | 16:9, mốc thiết kế game PC phổ biến. |
| 2400×1080 landscape | \(2400/1080\approx2{,}222\) | Rộng hơn 16:9; vị trí HUD ở cạnh dễ chạm mép. |
| 1080×2400 portrait | \(1080/2400=0{,}45\) | Hẹp và cao, cần bố cục khác landscape. |
| 2048×1536 landscape | \(2048/1536\approx1{,}333\) | 4:3, ít không gian ngang hơn 16:9. |
| 1280×720 cửa sổ desktop | \(1280/720\approx1{,}778\) | Tỉ lệ 16:9 nhưng kích thước pixel nhỏ hơn. |

Các độ phân giải chỉ là **bộ dữ liệu để luyện thiết kế**. Máy thật có thể có kích thước hiển thị logic khác tấm nền vật lý vì status/navigation bar, window mode, OS scaling hoặc cấu hình Player.

## 2. Chọn chiến lược: layout co giãn hay giữ cố định khung hình?

### 2.1. Định nghĩa rõ thứ có thể thay đổi

Một game mobile thường chia thành ba lớp:

~~~text
Canvas (full screen)
├── BackgroundLayer          ← Có thể phủ kín cả vùng cutout
├── SafeAreaRoot             ← Nằm trong Screen.safeArea
│   ├── TopHud               ← HP, Score, Pause
│   ├── LeftControls         ← Joystick/interaction
│   ├── RightActions         ← Attack, Dodge
│   └── Panels               ← Inventory, settings, dialog
└── FullScreenTransitions    ← Fade/blur phủ toàn Player khi cần

World Camera
└── Gameplay world           ← Frame theo Camera.aspect / luật gameplay
~~~

- **Background/decorative effects** có thể chảy qua cả vùng notch nếu không ảnh hưởng đọc/chạm.
- **Nút, chữ, thanh máu, ô nhập liệu và nội dung tương tác** phải được căn trong vùng an toàn, còn cần **padding nội bộ** đủ lớn để dễ chạm.
- **Camera world** có thể hiển thị full screen (show more) hoặc letterbox/pillarbox theo thiết kế; đừng tùy tiện cắt map.
- **UI modal lớn** cần giới hạn theo khung có thể đọc, xử lý scroll và bàn phím, không chỉ scale toàn panel xuống một cỡ rất bé.

### 2.2. Ba chiến lược màn hình

| Chiến lược | Khi hợp lý | Đánh đổi |
| --- | --- | --- |
| **Expand/reflow UI** | HUD, menu, game đa nền tảng; layout có anchor và chia nhóm. | Cần test nhiều breakpoint và bảng điều khiển chạm. |
| **Fixed aspect gameplay + bars** | Game cần khung hình chuẩn, camera cạnh tranh hoặc pixel art có luật render cố định. | Xuất hiện letterbox/pillarbox; UI/cursor phải map đúng viewport. |
| **Adaptive camera + safe-area HUD** | Platformer/ARPG/2D với nhiều màn hình, muốn tận dụng không gian. | Phải quyết định vùng nhìn thêm ở màn hình rộng và giới hạn nhìn khi portrait. |

**Không có chiến lược duy nhất đúng.** Nếu game đối kháng online, mở rộng góc nhìn ở màn hình siêu rộng có thể tạo lợi thế. Với puzzle/strategy, cho thấy nhiều thế giới hơn có thể hợp lý. Cần ghi chính sách **được thấy thêm, giữ nguyên FOV hay thêm viền** từ đầu.

## 3. Canvas Scaler và RectTransform anchors

### 3.1. Cấu hình uGUI thông dụng

Trong **Canvas** của scene:

1. Chọn `Render Mode = Screen Space - Overlay` để bắt đầu; hoặc `Screen Space - Camera` với camera được gán đúng.
2. Thêm/kiểm `Canvas Scaler`.
3. Đặt `UI Scale Mode = Scale With Screen Size`.
4. Chọn **Reference Resolution** theo thiết kế, chẳng hạn **1080×1920** cho game portrait hoặc **1920×1080** cho landscape.
5. `Screen Match Mode = Match Width Or Height`, điều chỉnh `Match` theo điều gì cần ổn định.
6. Dùng `RectTransform` **anchors/pivot**, `Horizontal/Vertical Layout Group` hoặc `Content Size Fitter` có chủ đích.

### 3.2. Match Width Or Height

| Giá trị Match | Thiên về | Ví dụ |
| --- | --- | --- |
| **0 (Width)** | Kích thước thiết kế theo tỉ lệ chiều rộng. | HUD portrait muốn giữ tỷ lệ nút dựa vào bề ngang. |
| **1 (Height)** | Tính scale theo chiều cao. | Giao diện landscape theo chiều cao cố định. |
| **0,5** | Pha trộn hai tỉ lệ (Unity dùng nội suy log). | Điểm khởi đầu để kiểm thử, không phải “tốt cho mọi máy”. |

**Canvas Scaler không tự đảm bảo mọi UI nằm trong safe area.** Một nút anchor ở góc phải trên Canvas full screen vẫn có thể bị notch che. Cần thêm **SafeAreaRoot** hoặc vùng nội dung riêng.

### 3.3. Anchors khác với pixel offset

- `anchorMin=(0,1)` và `anchorMax=(0,1)`: neo theo góc trên trái của parent.
- `anchorMin=(0,0)` và `anchorMax=(1,1)`, offset bằng 0: stretch phủ toàn parent.
- `pivot` xác định tâm tính vị trí/scale của RectTransform, **không phải** điểm neo vào màn hình.
- `anchoredPosition` là vị trí tương đối với hệ anchor, không dùng trực tiếp thay `Screen.safeArea.position` (pixel) khi Canvas đang scale.

Một chiến lược tốt là đặt **SafeAreaRoot** stretch toàn màn hình bằng anchors động; **các nút con** neo theo các cạnh của SafeAreaRoot với padding theo Canvas units. Khi xoay màn hình, nút con tự đi theo mà không cần viết lại mọi `anchoredPosition`.

Nguồn: [Unity 6 Learn — Screen size and anchors](https://learn.unity.com/tutorial/manage-screen-size-and-anchors?version=6.0), [Canvas Scaler documentation](https://docs.unity3d.com/6000.0/Documentation/Manual/script-CanvasScaler.html).

## 4. Safe area: không phải toàn bộ màn hình đều an toàn cho UI

### 4.1. Screen.safeArea đo từ đâu?

Theo Unity, `Screen.safeArea` là `Rect` **theo pixel của cửa sổ Player**, với gốc **(0,0) ở góc dưới trái**. Một màn hình có notch, các phần cắt hoặc overscan có thể trả về hình chữ nhật nhỏ hơn toàn bộ cửa sổ.

Ở một số cấu hình Android, nếu **Render outside safe area** bị tắt, Unity có thể thu hẹp chính cửa sổ Player để tránh notch. Khi đó `Screen.safeArea` lại bằng toàn bộ `(0,0,Screen.width,Screen.height)` vì vùng nguy hiểm **nằm ngoài** cửa sổ Player. Không tự kết luận thiết bị đó không có notch.

Với Android 15+ và các chính sách edge-to-edge, hệ điều hành có thể yêu cầu app dùng không gian dưới hệ thống bars khác các phiên bản trước. Cần test đúng OS/API level, chế độ fullscreen và Player settings. Với iOS, test notch/Dynamic Island, home indicator và cả hai hướng landscape.

### 4.2. Ví dụ tính tọa độ minh họa

Một màn hình **portrait 1080×2400** trả:

~~~text
Screen.width   = 1080 px
Screen.height  = 2400 px
Screen.safeArea = Rect(x=0, y=80, width=1080, height=2230)
~~~

Có nghĩa:

- Mép dưới an toàn nằm ở **y=80**.
- Mép trên an toàn là **80+2230=2310**, còn **90 px** phía trên nằm ngoài safe rect.
- Vùng dành cho UI quan trọng là chiều cao **2230 px** chứ không phải 2400 px.

Chuyển sang anchors chuẩn hóa:

\[
anchorMin=\left(\frac{x_{\min}}{W}, \frac{y_{\min}}{H}\right),\quad
anchorMax=\left(\frac{x_{\max}}{W}, \frac{y_{\max}}{H}\right).
\]

Do đó:

\[
anchorMin=(0,\ 80/2400)\approx(0,\ 0{,}03333),
\]

\[
anchorMax=(1080/1080,\ 2310/2400)=(1,\ 0{,}9625).
\]

**Lưu ý:** đây là *tọa độ anchor trong Canvas root full screen*, không phải cộng/trừ 80 vào `anchoredPosition` của từng Button.

Một ví dụ **landscape 2400×1080** có safeArea `Rect(90,0,2220,1080)`:

- Mép trái/right đều chừa **90 px**.
- `anchorMin.x = 90/2400 = 0,0375`.
- `anchorMax.x = 2310/2400 = 0,9625`.

Các giá trị chỉ phục vụ **bài toán tính**, không đại diện một mẫu máy cụ thể.

### 4.3. Safe area không giống mọi vùng bị che

| Nguyên nhân | Cách xử lý |
| --- | --- |
| Notch, camera cutout, home indicator | Dùng `Screen.safeArea`; kiểm `Screen.cutouts` nếu layout cần phức tạp hơn. |
| Status/navigation bar | Kiểm Player fullscreen, OS và cách Android/iOS quản lý cửa sổ. |
| Bàn phím ảo mở khi nhập text | **Không mặc định safeArea phản ánh bàn phím**; dùng TMP InputField/UI Toolkit keyboard handling, scroll/viewport và API keyboard được hỗ trợ. |
| Foldable hinge/vùng gập | SafeArea hình chữ nhật có thể không diễn tả hết vùng bị chia; cần thiết kế vùng nội dung và API platform phù hợp. |
| TV overscan | `Screen.safeArea` có thể phản ánh; cần test trên phần cứng hoặc chế độ mô phỏng. |
| Nút sát mép khó chạm | Safe area không bảo đảm kích thước mục tiêu chạm; thêm padding và kiểm ergonomics riêng. |

**UI Toolkit khác uGUI ở gốc tọa độ**: tọa độ UI Toolkit thường tính từ **góc trên trái**. Khi chuyển `Screen.safeArea` sang `Rect` tọa độ top-left, dùng:

\[
y_{\text{top}}=H-safeArea.yMax,
\]

không copy `safeArea.y` trực tiếp mà không đổi hệ. Code mẫu dưới đây thiết kế cho **uGUI RectTransform**.

Nguồn: [Screen.safeArea](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen-safeArea.html), [Screen.cutouts](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen-cutouts.html), [Android Render outside safe area](https://docs.unity3d.com/6000.0/Documentation/Manual/class-PlayerSettingsAndroid.html).

## 5. C# mẫu hoàn chỉnh: SafeAreaPanelFitter

Tạo một GameObject UI trống tên `SafeAreaRoot`, là con trực tiếp của Canvas full screen, không có `LayoutGroup` quản lý chính RectTransform của nó. Gắn `SafeAreaPanelFitter.cs` vào object này. Toàn bộ HUD/button/panel nằm **bên trong SafeAreaRoot**; background nằm **ngoài** để có thể vẽ sát các mép màn hình.

~~~text
Canvas (Screen Space - Overlay)
├── BackgroundFullScreen (stretch toàn Canvas)
├── SafeAreaRoot [SafeAreaPanelFitter] (trống, RectTransform)
│   ├── TopHUD
│   ├── Joystick
│   ├── ActionButtons
│   └── PausePanel
└── FadeOverlay (stretch toàn Canvas)
~~~

### SafeAreaPanelFitter.cs

~~~csharp
using UnityEngine;

[DisallowMultipleComponent]
[RequireComponent(typeof(RectTransform))]
public sealed class SafeAreaPanelFitter : MonoBehaviour
{
    private RectTransform areaRoot;
    private int lastWidth = -1;
    private int lastHeight = -1;
    private Rect lastSafe;

    private void Awake()
    {
        areaRoot = GetComponent<RectTransform>();
    }

    private void OnEnable()
    {
        if (areaRoot == null)
            areaRoot = GetComponent<RectTransform>();

        ApplyIfChanged(force: true);
    }

    private void LateUpdate()
    {
        // Poll nhẹ để hỗ trợ cả orientation lẫn resize,
        // split-screen và safe-area change không đổi size.
        ApplyIfChanged(force: false);
    }

    private void ApplyIfChanged(bool force)
    {
        int width = Screen.width;
        int height = Screen.height;
        Rect safe = Screen.safeArea;

        if (width <= 0 || height <= 0 ||
            safe.width <= 0f || safe.height <= 0f)
            return;

        if (!force &&
            width == lastWidth &&
            height == lastHeight &&
            NearlyEqual(safe, lastSafe))
        {
            return;
        }

        // Screen.safeArea dùng pixel, root Canvas full-screen.
        // Clamp để chống dữ liệu biên không hợp lệ.
        Vector2 anchorMin = new Vector2(
            Mathf.Clamp01(safe.xMin / width),
            Mathf.Clamp01(safe.yMin / height));

        Vector2 anchorMax = new Vector2(
            Mathf.Clamp01(safe.xMax / width),
            Mathf.Clamp01(safe.yMax / height));

        if (anchorMax.x <= anchorMin.x ||
            anchorMax.y <= anchorMin.y)
            return;

        areaRoot.anchorMin = anchorMin;
        areaRoot.anchorMax = anchorMax;

        // Root dành riêng cho safe-area, không đặt padding
        // thủ công lên chính root: padding nằm ở UI con.
        areaRoot.offsetMin = Vector2.zero;
        areaRoot.offsetMax = Vector2.zero;

        lastWidth = width;
        lastHeight = height;
        lastSafe = safe;
    }

    private static bool NearlyEqual(Rect a, Rect b)
    {
        const float epsilon = 0.01f;

        return Mathf.Abs(a.x - b.x) < epsilon &&
               Mathf.Abs(a.y - b.y) < epsilon &&
               Mathf.Abs(a.width - b.width) < epsilon &&
               Mathf.Abs(a.height - b.height) < epsilon;
    }
}
~~~

### Giải thích code

1. `Screen.safeArea` được chuyển thành **anchorMin/anchorMax chuẩn hóa theo `Screen.width/height`**. Cách này làm việc được với Canvas Scaler `Scale With Screen Size` vì anchors là tỷ lệ, không phải số pixel local.
2. `ApplyIfChanged` chỉ ghi `RectTransform` khi screen dimensions/safe area thay đổi hoặc script được enable lần đầu. **Không rebuild layout mỗi frame vô ích**.
3. `LateUpdate` được dùng để phản ứng với các giá trị cập nhật sau logic thường; trên một số máy, orientation transition có thể mất **vài frame** để ổn định. Khi đó root theo dõi đến khi giá trị cuối cùng đúng.
4. Padding cho nút, chữ, vùng tương tác vẫn phải đặt ở **con** của SafeAreaRoot. SafeArea không tự tạo khoảng cách chạm/đọc hợp lý.
5. Script giả định RectTransform của SafeAreaRoot nằm dưới **Canvas full-screen của display chính**, không có parent đã bị crop/zoom, offset hay scale ngoài ý muốn.
6. Nếu Canvas phụ là **World Space**, render vào `RenderTexture`, hiển thị trên display thứ hai hoặc dùng camera viewport không full-screen, công thức `safe/W,H` không trực tiếp đúng cho root đó. Khi ấy phải chuyển đổi tọa độ theo canvas/camera/display.
7. Không gắn script lên nhiều panel con rồi mỗi panel tự thu hẹp thêm một lần. **Chỉ áp safe-area một lần ở boundary**.
8. Unity có thể cung cấp safeArea bằng toàn vùng Player window trên Android nếu OS/PlayerSettings đã thu hẹp cửa sổ để né cutout; đây không phải bug của code.

### Kiểm tra nhanh

Trong Editor, thay Game view giữa 1080×1920, 1080×2400 và 1920×1080. Ở **Device Simulator**, thử một profile có notch và xoay thiết bị. Trong Inspector, xem `SafeAreaRoot.anchorMin/anchorMax` tương ứng; UI quan trọng phải giữ được trong vùng nhìn thấy.

**Không coi Device Simulator thay cho build thực:** OS cutout policies, status/navigation bar, touch area và DPI có thể khác simulation.

## 6. Quản lý orientation: khác với resize hay cảm biến

### 6.1. Default Orientation và Allowed Orientations

Ở **Edit > Project Settings > Player > Resolution and Presentation**, tùy platform/Unity version:

- Chọn **Default Orientation**: `Portrait`, `Landscape Left/Right` hoặc `Auto Rotation`.
- Nếu Auto Rotation, chỉ cho phép **những hướng game thực sự hỗ trợ**.
- UI, Camera và Input phải được test ở mọi hướng được cho phép.
- Android, iOS và thiết bị desktop hỗ trợ orientation ở mức khác nhau; `Screen.orientation` chủ yếu có ý nghĩa trên mobile.

**Ví dụ:** game portrait puzzle chỉ nên hỗ trợ Portrait nếu UI đã thiết kế duy nhất cho portrait; đừng bật Landscape vô tình. Game đa hướng có thể cho phép cả hai landscape và portrait nhưng cần **hai bố cục hợp lệ**, không chỉ xoay ảnh HUD.

### 6.2. C# minh họa chính sách autorotation

~~~csharp
using UnityEngine;

public sealed class MobileOrientationPolicy : MonoBehaviour
{
    private void Awake()
    {
#if UNITY_ANDROID || UNITY_IOS
        // Demo cho game cho phép Portrait và hai Landscape.
        Screen.autorotateToPortrait = true;
        Screen.autorotateToPortraitUpsideDown = false;
        Screen.autorotateToLandscapeLeft = true;
        Screen.autorotateToLandscapeRight = true;

        // Bật sau khi đã cấu hình ít nhất một hướng.
        Screen.orientation = ScreenOrientation.AutoRotation;
#endif
    }

    public void LockPortrait()
    {
#if UNITY_ANDROID || UNITY_IOS
        Screen.orientation = ScreenOrientation.Portrait;
#endif
    }

    public void RestoreAutoRotation()
    {
#if UNITY_ANDROID || UNITY_IOS
        Screen.orientation = ScreenOrientation.AutoRotation;
#endif
    }
}
~~~

**Cảnh báo:**

- Chỉ dùng một component làm chủ policy; tránh scene A ép Portrait trong khi scene B lại chạy một script cố gắng ép Landscape mỗi `Update`.
- Việc gán `Screen.orientation` có thể được OS áp dụng **bất đồng bộ**. Không giả định `Screen.width/height` và `Screen.safeArea` đổi trong cùng dòng C# ngay sau setter.
- Cần cho phép ít nhất **một** hướng trong các thuộc tính `autorotateTo...` nếu chọn `AutoRotation`.
- `Input.deviceOrientation` là dữ liệu cảm biến: có thể báo FaceUp/FaceDown/Unknown và **không đồng nghĩa** với orientation logic của ứng dụng.
- Thay đổi logical orientation có thể làm tọa độ touch đổi hệ; nên đọc input từ **Input System/EventSystem** thay vì giữ tọa độ màn hình cũ.
- Màn hình desktop resizable hoặc Android multi-window có thể đổi W/H dù `Screen.orientation` không phát sinh callback riêng; **dựa vào kích thước và safe area để layout lại** đáng tin hơn chỉ bắt orientation enum.

Nguồn: [Screen.orientation — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen-orientation.html), [ScreenOrientation.AutoRotation](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/ScreenOrientation.AutoRotation.html).

## 7. C# mẫu: responsive HUD giữa portrait và landscape

Sau khi SafeAreaRoot đã được đặt đúng, các nhóm điều khiển có thể cần **đổi hẳn bố cục**, không chỉ giữ nguyên anchors khi màn hình xoay. Ví dụ joystick ở góc trái và nút hành động phải trong landscape, nhưng chia hai hàng thấp hơn trong portrait.

Đặt hai `RectTransform` con của SafeAreaRoot, **không** gắn LayoutGroup điều khiển anchor trực tiếp của chúng. Bên trong mỗi nhóm vẫn có thể dùng `HorizontalLayoutGroup`/`VerticalLayoutGroup` để bố trí nút.

### ResponsiveHudLayout.cs

~~~csharp
using UnityEngine;

public sealed class ResponsiveHudLayout : MonoBehaviour
{
    [SerializeField] private RectTransform movementGroup;
    [SerializeField] private RectTransform actionGroup;

    // Mốc ví dụ: màn hình cao hơn rộng -> portrait.
    private bool initialized;
    private bool wasPortrait;

    private void OnEnable()
    {
        initialized = false;
        ApplyLayoutIfNeeded();
    }

    private void LateUpdate()
    {
        ApplyLayoutIfNeeded();
    }

    private void ApplyLayoutIfNeeded()
    {
        if (movementGroup == null || actionGroup == null ||
            Screen.width <= 0 || Screen.height <= 0)
            return;

        bool portrait = Screen.width < Screen.height;

        if (initialized && portrait == wasPortrait)
            return;

        initialized = true;
        wasPortrait = portrait;

        if (portrait)
        {
            // Hai nhóm nằm gọn trong vùng safe-area,
            // mỗi nhóm được stretch trong một ô riêng.
            SetRegion(movementGroup,
                new Vector2(0.05f, 0.05f),
                new Vector2(0.45f, 0.34f));

            SetRegion(actionGroup,
                new Vector2(0.55f, 0.05f),
                new Vector2(0.95f, 0.34f));
        }
        else
        {
            SetRegion(movementGroup,
                new Vector2(0.03f, 0.08f),
                new Vector2(0.32f, 0.48f));

            SetRegion(actionGroup,
                new Vector2(0.68f, 0.08f),
                new Vector2(0.97f, 0.48f));
        }
    }

    private static void SetRegion(
        RectTransform region, Vector2 min, Vector2 max)
    {
        region.anchorMin = min;
        region.anchorMax = max;
        region.offsetMin = Vector2.zero;
        region.offsetMax = Vector2.zero;
    }
}
~~~

### Thiết kế tốt hơn việc đọc nếu W<H

- Portrait/landscape chỉ là **breakpoint đơn giản của bài lab**. Với một cửa sổ gần vuông, tablet có bàn phím, desktop window hẹp, hãy đánh giá `SafeAreaRoot.rect.width/height` theo **Canvas units** và thiết kế breakpoint theo nội dung thực.
- Layout như trên không tự bảo đảm **nút đủ lớn cho ngón tay**; cần min sizes, padding và chiều cao cảm ứng tối thiểu theo guideline iOS/Android.
- Các nhóm/controls cần tương thích **EventSystem/Input System**, không chỉ nhìn đẹp.
- Nếu `Screen.width/height` đổi nhưng vẫn nằm trong cùng nhóm Portrait/Landscape, RectTransform anchors sẽ tiếp tục co theo SafeAreaRoot; không cần set lại mỗi frame.
- Nếu có font/ngôn ngữ dài, panel inventory cần **scroll/line wrapping** và kiểm layout overflow; một breakpoint không đủ cho mọi văn bản.

**Không hardcode position từng Button trong Update** nếu `LayoutGroup`/anchors đã xử lý được. Việc viết RectTransform lặp gây layout rebuild và làm rối nguồn điều khiển.

## 8. Camera gameplay chịu tác động của aspect ratio

### 8.1. Camera 2D Orthographic

Với camera orthographic, `Camera.orthographicSize` biểu diễn **nửa chiều cao vùng nhìn** theo world units.

\[
H_{\text{world}}=2\times orthographicSize
\]

\[
W_{\text{world}}=H_{\text{world}}\times aspect
\]

Giả sử `orthographicSize=5`:

| Aspect | Vùng nhìn cao | Vùng nhìn rộng |
| --- | ---: | ---: |
| **16:9 = 1,7778** | 10 units | ≈17,78 units |
| **20:9 = 2,2222** | 10 units | ≈22,22 units |
| **4:3 = 1,3333** | 10 units | ≈13,33 units |
| **Portrait = 0,45** | 10 units | 4,5 units |

Nếu game thiết kế cần thấy **ít nhất 8 world units theo chiều rộng**, một camera Portrait aspect 0,45 cần:

\[
orthographicSize\geq\frac{8}{2\times0{,}45}
\approx8{,}89.
\]

Khi đó chiều cao nhìn ≈17,78 world units. Có thể thấy nhiều hơn theo trục dọc và game cần điều chỉnh camera bounds. **Không tự động zoom ra** nếu điều đó làm lộ vùng ngoài map, mất tính công bằng PvP hoặc lộ asset chưa được dựng.

### 8.2. C# mẫu: bảo đảm vùng nhìn tối thiểu cho game 2D

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class OrthographicCameraFraming : MonoBehaviour
{
    [SerializeField, Min(0.1f)]
    private float minWorldWidth = 8f;

    [SerializeField, Min(0.1f)]
    private float minWorldHeight = 10f;

    private Camera worldCamera;
    private float lastAspect = -1f;

    private void Awake()
    {
        worldCamera = GetComponent<Camera>();
    }

    private void OnEnable()
    {
        lastAspect = -1f;
        RefreshIfNeeded();
    }

    private void LateUpdate()
    {
        RefreshIfNeeded();
    }

    private void RefreshIfNeeded()
    {
        if (worldCamera == null || !worldCamera.orthographic)
            return;

        float aspect = worldCamera.aspect;
        if (aspect <= 0.0001f)
            return;

        if (Mathf.Abs(aspect - lastAspect) < 0.0001f)
            return;

        lastAspect = aspect;

        float halfHeightForHeight = minWorldHeight * 0.5f;
        float halfHeightForWidth =
            minWorldWidth / (2f * aspect);

        worldCamera.orthographicSize = Mathf.Max(
            halfHeightForHeight, halfHeightForWidth);
    }
}
~~~

**Giới hạn:**

- Script chỉ thiết lập **framing theo tối thiểu W/H**, không xử lý camera follow, Cinemachine, camera bounds, gameplay occlusion hoặc fairness.
- Nếu `Camera.rect` đang letterbox hoặc dùng render target, `Camera.aspect` phải phản ánh **viewport thực mà camera render**; kiểm với pipeline cụ thể.
- Nếu Cinemachine/virtual camera hoặc animation điều khiển lens size, cần **một owner duy nhất** cho lens, tránh hai script liên tục ghi đè.
- Khi aspect không đổi nhưng game thay minWorldWidth/minWorldHeight tại runtime, cần cung cấp lệnh **force refresh**; mẫu này chỉ theo dõi aspect.
- Với camera 3D perspective, đừng dùng công thức orthographic trên. Horizontal FOV liên hệ vertical FOV và aspect theo \(\theta_h=2\arctan(\tan(\theta_v/2)\cdot aspect)\). Tăng/giảm aspect có thể thay FOV ngang và số đối tượng được thấy.

### 8.3. Letterboxing đúng cách

Khi muốn giữ aspect gameplay là **16:9** trên màn 20:9:

- Camera gameplay render vào viewport ở giữa và có hai dải bên; phần còn lại dùng background/letterbox.
- UI nên được đặt trong vùng tương tác được chọn, không mặc định lấy `Screen.safeArea` full screen rồi đặt nút trên dải đen.
- Input touch/raycast dùng đúng **camera.pixelRect** và coordinate mapping; nhấn ở vùng không chứa world không nên chọn đối tượng gameplay.
- Khi dùng nhiều camera hoặc camera stacking, phải kiểm thứ tự render, viewport và event camera.

Tránh thay đổi `Screen.SetResolution` trên mobile để ép về 16:9. Resolution scaling/dynamic resolution phục vụ **ngân sách GPU**, còn bố cục UI/camera phải theo **cửa sổ Player hiện có**.

## 9. Điều chỉnh UI khi xoay: sự kiện nào cần quan sát?

### 9.1. Một vòng đổi định hướng có thể diễn ra nhiều bước

~~~text
Người dùng xoay thiết bị
  → OS quyết định orientation được phép
  → Unity cập nhật Screen.orientation và/hoặc kích thước cửa sổ
  → Screen.width/height thay đổi
  → Screen.safeArea / cutouts có thể thay đổi
  → CanvasScaler/RectTransforms được tính lại
  → UI layout, Camera, Touch mapping cần ổn định
~~~

Không bảo đảm mọi bước xảy ra **trong cùng frame** trên tất cả platform. Chính vì thế `SafeAreaPanelFitter` kiểm cả `Screen.width`, `Screen.height` và `Screen.safeArea`, không chỉ `Screen.orientation`.

### 9.2. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `Screen.orientation = LandscapeLeft` trong `Update`. | Đánh nhau với autorotation, tiêu hao và UX khó chịu. | Chỉ đặt policy lúc khởi tạo/scene chuyển mode. |
| Chỉ kiểm `Input.deviceOrientation`. | FaceUp/FaceDown/Unknown, tư thế máy khác orientation ứng dụng. | Dùng kích thước thực cho layout, sensor cho cơ chế game riêng. |
| Cache `Screen.width` một lần trong `Awake`. | Window resize/rotation không cập nhật UI. | Theo dõi W/H và safe area khi cần. |
| Gắn safe-area fitter lên Canvas, Background và mọi Button. | Nhiều lớp thu hẹp, HUD quá nhỏ. | Chỉ một SafeAreaRoot boundary. |
| Gán `anchoredPosition` bằng pixel `safeArea.y`. | Sai khi CanvasScaler scale và đổi hướng. | Chuyển safe rect thành normalized anchors. |
| Ghi offset/anchors mỗi frame dù không đổi. | Canvas/layout rebuild lặp, tốn CPU. | Dirty check trước khi thay đổi. |
| Giữ tọa độ touch cũ sau rotate. | Pointer lệch, joystick/drag văng vị trí. | Hủy/đặt lại active gestures hợp lý, map theo EventSystem. |
| Bỏ qua virtual keyboard. | Input field và nút Submit bị che. | Scroll/keyboard-aware viewport, test từng OS. |
| Tin vào DPI cứng. | Nút quá nhỏ/lớn trên máy report DPI sai. | Test kích cỡ chạm thực và fallback. |
| Chỉ test iPhone notch portrait. | Landscape safe-area và gesture edge sai. | Test cả hai landscape, Android edge-to-edge. |

### 9.3. Pause/resume và keyboard

Trên mobile, app có thể bị pause khi bật app switcher, rotation lock, permission dialog hoặc cuộc gọi. Dùng `OnApplicationPause`/`OnApplicationFocus` để xử lý gameplay/network lifecycle **khi cần**, nhưng không giả định chúng là callback riêng đáng tin cho **mọi lần orientation thay đổi**.

Bàn phím có thể che phần dưới màn mà `Screen.safeArea` không đổi. Input field dài nên dùng `ScrollRect`, scroll-to-focused-field hoặc API keyboard được hỗ trợ; kiểm với **keyboard thật trên thiết bị** và không tự ép `Screen.orientation` mỗi lần focus text.

## 10. Khác biệt Android, iOS, desktop và thiết bị đặc biệt

| Platform | Tình huống | Cần kiểm |
| --- | --- | --- |
| **Android phone** | Notch/camera hole, navigation bar/gestures, fullscreen, Android 15 edge-to-edge. | Player Settings render outside safe area, `Screen.safeArea` và UI ở mép khi xoay. |
| **iPhone/iPad** | Notch/Dynamic Island, home indicator, Split View/multitasking tùy thiết bị. | Safe inset trên portrait/hai landscape, ứng xử khi app window đổi kích thước. |
| **Android tablet/foldable** | Multi-window, fold/unfold, aspect rất lạ. | Responsive reflow, không chỉ breakpoint W<H, hinge và touch. |
| **Windows/macOS/Linux** | User resize, 4:3, ultrawide, high-DPI scaling, multi-display. | CanvasScaler, camera FOV, windowed/fullscreen, UI minimum size. |
| **TV/console** | Overscan, khoảng cách nhìn xa, gamepad focus. | Safe area/overscan, font size, navigation và input focus. |
| **WebGL/mobile browser** | Viewport/fullscreen/browser bars và giới hạn orientation. | Test trình duyệt thực, orientation support theo browser; không tin mọi API mobile native. |

### Android Render outside safe area

Trong Android Player Settings có mục **Render outside safe area**, nhưng cách OS áp dụng thay đổi theo API level. Khi app render **edge-to-edge**, nền có thể phủ tới notch/system bars; vùng chứa controls vẫn phải tôn trọng safe area. Khi Player window đã bị co để tránh cutout, `Screen.safeArea` có thể bằng toàn màn Player.

**Đừng hardcode giả định “Android 15 luôn có safeArea giảm chính xác 80 px”** hoặc “tắt Render outside safe area sẽ luôn sinh black bars”: cần kiểm đúng Unity/Android version, target SDK, OS navigation mode và màn hình thật.

### Device Simulator

Unity **Device Simulator** giúp giả lập một số màn, safe area/orientation/touch để kiểm layout sớm. Nó **không mô phỏng đầy đủ** GPU performance, OS bar behaviors, multitasking, DPI thực, foldable hinge và network conditions. Vì vậy cần chạy **Player build trên thiết bị đích** trước khi chốt.

Nguồn: [Device Simulator](https://docs.unity3d.com/Packages/com.unity.device-simulator@3.1/manual/index.html), [Android Player settings — Unity 6](https://docs.unity3d.com/6000.0/Documentation/Manual/class-PlayerSettingsAndroid.html).

## 11. Hiệu năng, khả năng sử dụng và accessibility

### 11.1. Tránh layout rebuild không cần thiết

- Nếu `Screen.safeArea` không đổi, **không set lại** anchors/offsets mỗi `Update`.
- Không gọi `LayoutRebuilder.ForceRebuildLayoutImmediate` hoặc `Canvas.ForceUpdateCanvases` vô điều kiện theo frame; chỉ khi có lý do và hiểu chi phí.
- Các `LayoutGroup`, `ContentSizeFitter` và custom safe area script đặt chồng trên **cùng RectTransform** có thể tạo vòng cập nhật layout khó đoán.
- Nếu HUD có nội dung cập nhật mỗi frame, tách Canvas động khỏi Canvas menu tĩnh **khi Profiler cho thấy ích lợi**.
- Orientation change có thể tạo layout/font rebuild tạm; kiểm spike ở **CPU Usage/UI Profiler**, nhưng đừng chốt FPS trong khi Device Simulator/editor đang có overhead khác Player.

### 11.2. Nút to trên màn hình nhỏ không phải lỗi tỉ lệ đơn thuần

- **Touch targets:** kích thước phải đủ dùng với ngón tay, kể cả mép màn; tham khảo guideline của hệ điều hành theo **points/dp**, không quy đổi trực tiếp “48 physical pixels” cho mọi máy.
- **Accessibility:** font size, độ tương phản, screen reader/focus khi khả dụng, nút gamepad và text scale theo cài đặt app.
- **Localisation:** tiếng Việt, tiếng Đức hoặc tiếng Nhật có độ dài/line breaks khác nhau; không fix một layout chỉ vì nội dung tiếng Anh vừa khít.
- **DPI/physical size:** `Screen.dpi` có thể 0/không chính xác; `Constant Physical Size` chỉ hợp khi có fallback và test thiết bị phù hợp.
- **Safe area + internal padding:** safe area xác định **vùng không bị che**, không đảm bảo joystick ở mép đó đã thoải mái chạm.

### 11.3. Input coordinate spaces

| Input/UI | Lưu ý khi screen đổi |
| --- | --- |
| uGUI/EventSystem | Cần đúng `Canvas`/GraphicRaycaster, event camera nếu Screen Space Camera. |
| `RectTransformUtility.ScreenPointToLocalPointInRectangle` | Với Overlay thường camera = null; với Camera/World Space truyền camera đúng. |
| Input System touch/pointer | Đọc vị trí hiện tại theo screen, reset drag state khi cần; đừng giữ pixel của hướng trước. |
| Camera raycast vào world | Kiểm `Camera.pixelRect`, camera stacking và các dải letterbox/pillarbox. |
| Virtual joystick | Layout mới phải không “teleport” joystick đang drag; có policy cancel/recenter. |

## 12. Phương pháp kiểm thử có thể tái hiện

### 12.1. Định nghĩa bộ màn hình

| Test case | Kích thước cửa sổ | SafeArea giả định | Mục tiêu |
| --- | --- | --- | --- |
| **S1** | 1920×1080 landscape | Toàn màn | HUD desktop 16:9. |
| **S2** | 2400×1080 landscape | Rect(90,0,2220,1080) | Controls tránh mép hai bên. |
| **S3** | 1080×2400 portrait | Rect(0,80,1080,2230) | Notch/home bottom, chuyển bố cục. |
| **S4** | 2048×1536 tablet | SafeArea theo thiết bị | Không tràn panel trên 4:3. |
| **S5** | 800×600 cửa sổ PC | Toàn màn | Font/nút không bị quá bé. |
| **S6** | Cửa sổ gần vuông (1000×1000) | Tùy OS | Breakpoint layout và modal vẫn dùng được. |

**SafeArea S2/S3 là dữ kiện bài tập**, không được giả vờ là kết quả một model iPhone/Android cụ thể. Khi đo thật hãy ghi **Screen.width/height và Screen.safeArea trả về từ Player**, kèm ảnh.

### 12.2. Ma trận QA

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| **D01** | 1920×1080, full safe area. | SafeAreaRoot phủ full, UI đúng anchors. |
| **D02** | 1080×2400, safe rect S3. | AnchorMin.y≈0,03333; AnchorMax.y=0,9625. |
| **D03** | 2400×1080, safe rect S2. | AnchorMin.x=0,0375; AnchorMax.x=0,9625. |
| **D04** | Xoay Portrait→Landscape→Portrait. | UI reflow, không kẹt bố cục cũ. |
| **D05** | AutoRotation với các hướng bị cấm. | OS chỉ chọn hướng được cấu hình, test Player. |
| **D06** | Android render outside safe area ON/OFF (khi có ý nghĩa). | Đọc safe rect theo cửa sổ Player, không ép double inset. |
| **D07** | iPhone có notch và home indicator. | Pause/HP/nút không bị che ở các orientation hỗ trợ. |
| **D08** | Tablet 4:3 và desktop ultrawide. | Camera/HUD theo luật aspect đã định. |
| **D09** | Resize cửa sổ desktop hoặc Android multi-window. | Layout cập nhật dù không có orientation event. |
| **D10** | UI có hai panel, mode portrait/landscape. | Không đè nhau, min touch targets đạt thiết kế. |
| **D11** | Bật bàn phím ảo và focus input cuối form. | Input/Submit có thể thấy hoặc scroll đến được. |
| **D12** | Touch drag joystick trong lúc xoay. | Không gửi input lệch tọa độ hoặc stuck drag. |
| **D13** | SafeArea thay đổi mà W/H không đổi. | SafeAreaRoot vẫn cập nhật. |
| **D14** | Canvas Scaler Match=0/0,5/1. | Hiểu khác biệt kích thước và không nhầm safe area. |
| **D15** | Orthographic Camera 0,45 aspect. | Tính đủ chiều rộng world hoặc ghi policy khác. |
| **D16** | 3D Camera/letterbox. | FOV/viewport và camera raycast đúng vùng. |
| **D17** | UI Toolkit thay uGUI. | Tọa độ top-left được chuyển đúng, không dùng code RectTransform. |
| **D18** | Mở/đóng menu trong khi xoay liên tục. | Không exception, layout không bị ghi đè bởi nhiều chủ. |
| **D19** | Device Simulator vs Player thật. | Khác biệt được ghi, không gọi preview là hardware pass. |
| **D20** | Đo CPU/GPU/UI rebuild trên target build. | Không có rebuild liên tục khi màn hình đứng yên; FPS theo budget. |

**Chỉ gắn PASS khi test đã được chạy.** Nếu chưa có iPhone thật, foldable hoặc keyboard tương ứng, ghi `BLOCKED`/`NOT APPLICABLE` thay vì suy diễn từ Game view.

### 12.3. Logging phục vụ debug, không spam

Một log một lần khi đổi layout có thể ghi:

~~~csharp
// Chỉ dùng khi thực sự chuyển layout hoặc điều tra lỗi.
Debug.Log(
    $"Screen={Screen.width}x{Screen.height}, " +
    $"Orientation={Screen.orientation}, " +
    $"SafeArea={Screen.safeArea}");
~~~

Tránh log **mỗi frame** vì Console/logging có thể tạo CPU/GC overhead. Không ghi thông tin người dùng hoặc mã nhận dạng nhạy cảm vào bản log chia sẻ.

## 13. Bài thực hành: HUD đa màn hình cho game hành động

### Bối cảnh

Game Unity 6 `SCN_MobileArena` có:

- Một Canvas uGUI, `Canvas Scaler = Scale With Screen Size`, **Reference Resolution = 1080×1920**, `Match = 0,5` để khởi đầu.
- Một `BackgroundFullScreen` nằm ngoài SafeAreaRoot.
- `SafeAreaRoot` gắn `SafeAreaPanelFitter` chứa **TopHUD, MovementGroup, ActionGroup và PausePanel**.
- `ResponsiveHudLayout` gán vào object quản lý hai nhóm điều khiển.
- Một camera orthographic của thế giới 2D, ban đầu `orthographicSize=5`; game muốn thấy ít nhất **8 world units chiều rộng** và **10 world units chiều cao** nếu không bị map bounds giới hạn.
- Hai screen test quan trọng: **S2 2400×1080** có safeArea `(90,0,2220,1080)` và **S3 1080×2400** có safeArea `(0,80,1080,2230)`.
- Android và iOS nếu có thiết bị; target **60 FPS** với ngân sách lý thuyết **16,67 ms/frame**.
- Cho phép Portrait và LandscapeLeft/Right trong ví dụ `MobileOrientationPolicy`; chưa có số liệu thực đo.

### Nhiệm vụ

1. Dựng hierarchy Canvas/Background/SafeAreaRoot/UI groups đúng trách nhiệm; không đặt Background bên trong SafeAreaRoot.
2. Cấu hình Canvas Scaler và anchors cho TopHUD, Pause, joystick, actions.
3. Tính `anchorMin/anchorMax` cho S2 và S3 bằng công thức; chép giá trị ra giấy trước khi nhìn Inspector.
4. Gắn `SafeAreaPanelFitter`, test trong Device Simulator nếu có, rồi so với tính toán; không tự nhận giá trị mô phỏng là báo cáo từ thiết bị thật.
5. Gắn `ResponsiveHudLayout`, xoay 3 lần liên tiếp; kiểm UI không bị trùng nhóm/nút.
6. Gắn `MobileOrientationPolicy` và xác minh hướng bị cấm không được OS chọn trong Player trên thiết bị hỗ trợ.
7. Với aspect 16:9, 20:9 và portrait 0,45, tính chiều rộng world khi orthoSize=5. Sau đó bật `OrthographicCameraFraming` với minWidth=8/minHeight=10 và tính orthoSize mới cho portrait.
8. Thử một thiết kế **fixed gameplay viewport 16:9** để so với adaptive camera; kiểm touch mapping ở vùng letterbox.
9. Bật bàn phím ảo trên màn settings và kiểm nút Submit/input field có thể sử dụng.
10. Thử 800×600 desktop, 2048×1536 tablet và cửa sổ gần vuông; rà soát font, localization, layout overflow và gamepad focus.
11. Thử Android Render outside safe area khi platform/OS có hỗ trợ khác biệt; lưu ảnh và safe rect thực.
12. Profile UI rebuild trong 60 giây màn hình đứng yên và trong lúc xoay. Không để script ghi `anchorMin/offset` liên tục gây spike.
13. Ghi PASS/FAIL/BLOCKED cho **D01–D20**, với Unity version, device/OS, Screen.width/height, safe area, orientation, frame time và screenshot.

### Tự đối chiếu

- S3 `Rect(0,80,1080,2230)` → **anchorMin=(0;0,03333), anchorMax=(1;0,9625)**.
- S2 `Rect(90,0,2220,1080)` → **anchorMin=(0,0375;0), anchorMax=(0,9625;1)**.
- Camera orthoSize=5 trên 16:9 cho world width ≈**17,78**, trên 20:9 ≈**22,22**, trên aspect 0,45 cho world width **4,5**.
- Để thấy minWorldWidth=8 ở aspect 0,45, cần half-height ≈**8,89**, lớn hơn minHeight/2=5; do đó orthoSize≈8,89 trong ví dụ.
- `Screen.safeArea` tính từ **dưới trái**, còn UI Toolkit thường tính từ **trên trái**, không copy y trực tiếp.
- Canvas Scaler giúp scale nhưng **không tự tránh notch**; SafeAreaRoot quản lý vùng tương tác.
- `Input.deviceOrientation` khác logical `Screen.orientation`; layout nên theo kích thước cửa sổ hiện tại.
- Android có thể trả safeArea toàn vùng Player khi window đã né notch; đây là case hợp lệ, không nên inset thêm.
- **Device Simulator là bước sàng lọc**, Player thật mới xác nhận behavior OS và performance.

## 14. Checklist trước khi phát hành nhiều nền tảng

- [ ] Mô tả rõ chính sách aspect gameplay: expand, reflow hay cố định viewport.
- [ ] CanvasScaler/reference resolution/Match có lý do, đã test nhiều tỉ lệ.
- [ ] RectTransform anchors/pivot đúng, không căn cứng từng model điện thoại.
- [ ] Background có thể phủ toàn màn; UI quan trọng nằm trong SafeAreaRoot.
- [ ] Safe area pixel được chuyển thành normalized anchors theo Screen.width/height.
- [ ] Không áp safe-area hai lần hoặc dùng cùng thuật toán cho UI Toolkit mà không đổi tọa độ.
- [ ] SafeAreaRoot chỉ thay layout khi Screen size hoặc safeArea thay đổi.
- [ ] Đã kiểm portrait, hai landscape, autorotation và màn hình gần vuông.
- [ ] Có thử window resize, Android multi-window và thay đổi OS bar khi hỗ trợ.
- [ ] Camera 2D/3D, FOV/orthoSize và camera viewport có luật rõ.
- [ ] Touch/joystick/EventSystem/raycast không lỗi sau orientation transition.
- [ ] Keyboard không che input quan trọng; modal có scroll/resize policy.
- [ ] Text dài, localization, accessibility và gamepad focus được kiểm.
- [ ] Không tin DPI 100%; touch targets có min size phù hợp thiết bị.
- [ ] Device Simulator đã hỗ trợ sàng lọc nhưng không thay test thiết bị thật.
- [ ] UI rebuild/camera overhead được đo trên Player, không dựa chỉ Game view.
- [ ] Không khẳng định QA PASS ở thiết bị chưa kiểm và không dùng dữ liệu minh họa làm benchmark.

## 15. Kết luận và tài liệu tham khảo

**Quản lý màn hình trong Unity là thiết kế lại không gian sử dụng, không phải chỉ đổi resolution.** `CanvasScaler` và `RectTransform` giúp UI scale/neo theo bố cục, `Screen.safeArea` giới hạn vùng có thể đặt nội dung tương tác, còn `Screen.orientation` quyết định chính sách xoay logic trên mobile. Camera gameplay phải tự quyết **hiển thị thêm, zoom ra hay giữ khung chuẩn**, và Input/UI phải đồng bộ với kích thước cửa sổ sau xoay. Một kết quả tốt phải đúng trên **màn hình có notch, tablet, cửa sổ resizable và thiết bị thật**, đồng thời không gây layout rebuild vô ích.

**Tài liệu Unity chính thức và học liệu:**

1. [Screen.safeArea — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen-safeArea.html): đơn vị pixel, gốc dưới trái, safe area theo Player window và Android.
2. [Screen.cutouts — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen-cutouts.html): vùng bị display cutout.
3. [Screen — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen.html): Width, Height, DPI, Orientation, SetResolution.
4. [Screen.orientation — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen-orientation.html): logical orientation và touch coordinates.
5. [ScreenOrientation.AutoRotation — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/ScreenOrientation.AutoRotation.html): allowed orientations.
6. [Unity Learn: Manage screen size and anchors](https://learn.unity.com/tutorial/manage-screen-size-and-anchors?version=6.0): Canvas Scaler/RectTransform anchors.
7. [Canvas Scaler — Unity 6 Manual](https://docs.unity3d.com/6000.0/Documentation/Manual/script-CanvasScaler.html): scaling modes, reference resolution, Match.
8. [RectTransform](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/RectTransform.html): anchors, pivot và offsets.
9. [Camera.orthographicSize](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Camera-orthographicSize.html) và [Camera.aspect](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Camera-aspect.html): framing theo aspect.
10. [Android Player Settings — Unity 6](https://docs.unity3d.com/6000.0/Documentation/Manual/class-PlayerSettingsAndroid.html): Resolution & Presentation, notch, Render outside safe area và phiên bản OS.
11. [Device Simulator package manual](https://docs.unity3d.com/Packages/com.unity.device-simulator@3.1/manual/index.html): screen profiles, simulated safe area/orientation.
12. [UI layout and resolution](https://docs.unity3d.com/6000.0/Documentation/Manual/HOWTO-UIMultiResolution.html): anchors/CanvasScaler.
13. [Unity Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html): CPU/GPU/UI profiling và layout rebuild.
14. [RectTransformUtility.ScreenPointToLocalPointInRectangle](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/RectTransformUtility.ScreenPointToLocalPointInRectangle.html): mapping pointer positions into UI coordinates.

> **Phạm vi:** các ví dụ dùng Unity 6 và uGUI (`Canvas`/`RectTransform`), giả định Canvas full-screen của display chính. Với UI Toolkit, render textures, split display, foldable hinge hoặc camera viewport riêng cần chuyển đổi tọa độ/layout tương ứng. Các safe rect, độ phân giải và con số camera là **dữ liệu giả định để luyện thiết kế**, không phải báo cáo đo trên thiết bị thực. Bốn script chưa được biên dịch/chạy trong Unity Player ở bước soạn tài liệu; Content QA chuyên sâu thuộc STEP 6.
