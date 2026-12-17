# Sử dụng anchor, layout và scaling cho nhiều độ phân giải trong Unity

Một HUD được thiết kế ở độ phân giải **1920 × 1080** có thể trông cân đối trên PC nhưng bị lệch khi chạy trên màn hình **2400 × 1080**, máy tính bảng **1024 × 768** hoặc điện thoại dựng dọc **1080 × 1920**. Thanh máu vốn sát góc trái có thể trôi vào giữa; nút Pause bị che bởi vùng camera khuyết; hai cột vật phẩm chồng nhau khi màn hình hẹp. Những lỗi này thường liên quan đến cách dùng **RectTransform anchors, layout và Canvas Scaler**, không chỉ là kích thước ảnh nguồn.

Bài thuộc chương **Giao diện người dùng** của **GAME_UNITY**. Trong quy trình phát triển và phát hành game bằng Unity, việc tổ chức Scene, prefab, C#/MonoBehaviour, hình ảnh, camera và tối ưu trên thiết bị đích đều liên quan đến UI. Bài dùng **uGUI** (`Canvas`, `RectTransform`, `Layout Group`, `Canvas Scaler`); **UI Toolkit** có hệ layout riêng và không dùng RectTransform như ví dụ này.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **anchor min/max, pivot, anchoredPosition, sizeDelta và offsets** của RectTransform.
2. Chọn anchor cho HUD bám góc, thanh trải ngang, hộp thoại ở giữa và nền phủ màn hình.
3. Sắp xếp nội dung bằng `HorizontalLayoutGroup`, `VerticalLayoutGroup`, `GridLayoutGroup`, `LayoutElement` và `ScrollRect`.
4. Thiết lập Canvas Scaler **Scale With Screen Size**, hiểu Reference Resolution và **Match Width Or Height**.
5. Dùng `Screen.safeArea` để giữ nội dung quan trọng tránh tai thỏ, góc bo và vùng hệ thống.
6. Phân biệt **scale giao diện** với **thay bố cục** khi tỷ lệ khung hình thay đổi.
7. Viết C# cập nhật Safe Area khi xoay máy, kiểm thử công thức chuẩn hóa và kiểm tra trên nhiều thiết bị.

## 2. Ba cơ chế phối hợp, không thay thế nhau

| Cơ chế | Giải quyết vấn đề | Ví dụ |
| --- | --- | --- |
| **Anchor + Pivot của RectTransform** | UI bám vào đâu khi vùng cha đổi kích thước? | Nút Pause bám góc trên phải. |
| **Layout Group / Layout Element** | Các phần tử con được xếp và cấp chỗ như thế nào? | Ba nút Resume/Settings/Exit xếp dọc. |
| **Canvas Scaler** | Đơn vị UI được scale ra pixel màn hình theo quy tắc nào? | HUD thu nhỏ đồng đều ở 1280 × 720 so với 1920 × 1080. |

~~~text
Canvas (Screen Space - Overlay)
├── CanvasScaler (Scale With Screen Size, 1920x1080)
├── FullBleedBackground       [stretch toàn màn]
└── SafeAreaContent           [stretch trong Screen.safeArea]
    ├── TopBar                [stretch ngang phía trên]
    │   ├── HealthGroup       [bám trái, layout icon + số]
    │   └── PauseButton       [bám phải]
    ├── ObjectivePanel        [panel có scroll khi cần]
    └── BottomActionRow       [bám đáy, layout nút]
~~~

**Nguyên tắc:** Canvas Scaler **không** sửa anchor sai; Layout Group **không** tự tránh vùng camera khuyết; Safe Area **không** biến một menu hai cột thành một cột khi màn hình đổi sang portrait. Mỗi cơ chế có trách nhiệm riêng.

## 3. RectTransform: tọa độ tương đối thay vì pixel cố định

Phần tử uGUI dùng `RectTransform` để biểu diễn vị trí/kích thước hình chữ nhật tương đối với vùng parent.

### 3.1. Anchor min/max và pivot

- **`anchorMin` và `anchorMax`** là hai điểm chuẩn hóa, thông thường từ **0 đến 1**, theo hình chữ nhật của parent. `(0,0)` là góc dưới trái, `(1,1)` là góc trên phải.
- Khi **min = max**, phần tử bám vào một điểm xác định trong parent, ví dụ góc trên trái `(0,1)`.
- Khi **min khác max**, phần tử có thể **stretch** theo kích thước parent trên một hoặc hai trục.
- **`pivot`** là điểm chuẩn hóa **trong chính phần tử** làm mốc đặt vị trí, xoay và đổi kích thước.
- **`anchoredPosition`** là vị trí pivot tương đối với điểm tham chiếu của anchors; nó **không** phải pixel màn hình hay tọa độ world.

| Thành phần | anchorMin / anchorMax | pivot | Kết quả |
| --- | --- | --- | --- |
| Icon trên trái | `(0,1) / (0,1)` | `(0,1)` | Bám trái trên. |
| Pause trên phải | `(1,1) / (1,1)` | `(1,1)` | Bám phải trên. |
| Popup giữa | `(0.5,0.5) / (0.5,0.5)` | `(0.5,0.5)` | Giữ tâm theo parent. |
| TopBar trải ngang | `(0,1) / (1,1)` | `(0.5,1)` | Rộng theo parent, cao cố định trong hệ UI. |
| Overlay phủ parent | `(0,0) / (1,1)` | `(0.5,0.5)` | Stretch hai trục, có thể chừa lề bằng offset. |

### 3.2. Anchored position, sizeDelta và offsets

Ví dụ một nút **Pause** rộng **120**, cao **64** đơn vị UI, cách mép trên/phải **24**:

~~~text
anchorMin = (1, 1)
anchorMax = (1, 1)
pivot     = (1, 1)
sizeDelta = (120, 64)
anchoredPosition = (-24, -24)
~~~

Khi parent rộng hơn, nút vẫn cách **mép phải 24 đơn vị UI** và **mép trên 24 đơn vị UI**.

Với **TopBar** trải ngang, chiều rộng co giãn theo parent:

~~~text
anchorMin = (0, 1)
anchorMax = (1, 1)
pivot = (0.5, 1)
offsetMin.x = +24      [lề trái]
offsetMax.x = -24      [lề phải]
anchoredPosition.y = -16
sizeDelta.y = 80
~~~

Khi anchors trải theo một trục, Inspector thường hiện **Left/Right** hoặc **Top/Bottom** thay vì Pos/Width ở trục đó. `offsetMax.x` **âm** nghĩa là mép phải được kéo vào trong. Không nhập `+24` cho cả hai offsets rồi giả định có lề đều ở hai phía.

Với overlay phủ toàn parent, đặt anchors `(0,0)` đến `(1,1)` và `offsetMin = offsetMax = (0,0)`. Nếu overlay chỉ phủ **SafeAreaContent**, parent đó phải được giới hạn vào Safe Area trước.

### 3.3. Chọn anchor trong Editor

1. Chọn UI trong Hierarchy; mở **RectTransform > Anchor Presets**.
2. Chọn preset bám góc/giữa/stretch phù hợp; nhìn anchor handles trong Scene View.
3. Kiểm tra lại **pivot, anchoredPosition, size/offset** sau khi chọn preset: thao tác với phím modifier trong Editor có thể đồng thời đổi position/pivot.
4. Đổi tỷ lệ màn hình trong Game View, kiểm tra cả **RectTransform của parent**. Con bám đúng parent nhưng parent có fixed size sai vẫn làm cả nhóm lệch.

Không nên để **mọi phần tử bám (0.5, 0.5)**. Cách này có thể giống thiết kế ở 1920 × 1080 nhưng khiến HUD ở mép màn trôi vào giữa khi tỷ lệ khung hình đổi.

## 4. Canvas, Camera và tọa độ màn hình

| Canvas Render Mode | Khi thường dùng | Lưu ý |
| --- | --- | --- |
| **Screen Space - Overlay** | HUD, menu phủ màn hình. | Không cần camera để hiển thị; cơ chế overlay riêng. |
| **Screen Space - Camera** | UI phối hợp với camera cụ thể. | Cần Render Camera phù hợp, xem plane distance/viewport. |
| **World Space** | Tên trên đầu NPC, màn hình bên trong thế giới 3D. | Kích thước còn phụ thuộc Transform, camera và khoảng cách. |

Trong **Screen Space - Overlay**, đơn vị layout không mặc nhiên bằng pixel thật khi Canvas Scaler đang scale. Để đưa điểm chuột/cảm ứng từ screen space vào tọa độ local của một UI panel, có thể dùng `RectTransformUtility.ScreenPointToLocalPointInRectangle` với camera tương ứng hệ Canvas; đối với Overlay, camera thường truyền **null**.

Đừng dùng `Camera.ScreenToWorldPoint` rồi gán kết quả trực tiếp vào `anchoredPosition` như thể cả hai cùng hệ tọa độ. Nếu UI sai vị trí do camera hoặc viewport, sửa mapping trước khi chỉnh anchors.

## 5. Canvas Scaler cho nhiều độ phân giải

Với Canvas Screen Space, một điểm xuất phát phổ biến:

~~~text
UI Scale Mode        = Scale With Screen Size
Reference Resolution = 1920 x 1080
Screen Match Mode    = Match Width Or Height
Match                 = 0.5
~~~

### 5.1. Ba UI Scale Mode

| Chế độ | Nguyên tắc | Rủi ro |
| --- | --- | --- |
| **Constant Pixel Size** | Quy mô UI theo scale factor/pixel. | Có thể quá nhỏ hoặc lớn giữa các thiết bị. |
| **Scale With Screen Size** | Tính scale từ màn hình và **Reference Resolution**. | Không tự sửa layout khi tỷ lệ màn hình thay đổi. |
| **Constant Physical Size** | Tính quy mô theo DPI/đơn vị vật lý được chọn. | `Screen.dpi` có thể thiếu/sai; cần fallback và thử trên thiết bị. |

Với **World Space Canvas**, không áp nguyên công thức scaling của Screen Space. Các thuộc tính như **Dynamic Pixels Per Unit** và **Reference Pixels Per Unit** có vai trò riêng.

### 5.2. Reference Resolution không khóa tỷ lệ màn hình

Reference `1920 × 1080` là **mốc tính scale**, không buộc mọi màn hình về 16:9. Với `Match Width` (Match = 0):

| Độ phân giải thật | Tỷ lệ chiều rộng | Phần tử rộng 300 đơn vị UI thành |
| --- | ---: | ---: |
| 1920 × 1080 | 1,000 | 300 pixel |
| 1280 × 720 | 0,667 | 200 pixel |
| 2400 × 1080 | 1,250 | 375 pixel |

Ví dụ giả định Canvas phủ cả màn hình, không có viewport/scale bổ sung. **Vị trí cuối** còn tùy anchors, parent và layout.

### 5.3. Match Width Or Height

Gọi `s_w = screenWidth/referenceWidth` và `s_h = screenHeight/referenceHeight`:

- **Match = 0:** scale ưu tiên theo chiều rộng.
- **Match = 1:** scale ưu tiên theo chiều cao.
- **Match = 0.5:** nội suy theo logarit, gần bằng **trung bình nhân** hai tỷ lệ; không phải trung bình cộng.

Với màn hình `2400 × 1080` và reference `1920 × 1080`:

\[
s_w=2400/1920=1.25,\qquad s_h=1080/1080=1
\]

\[
s_{0.5}=\sqrt{s_ws_h}=\sqrt{1.25}\approx1.118
\]

Icon rộng 300 đơn vị UI sẽ rộng khoảng **335 pixel** khi Match = 0.5, thay vì 375 pixel ở Match Width hay 300 pixel ở Match Height. Hãy thử với màn hình mục tiêu trước khi chọn.

Các lựa chọn **Expand/Shrink** trong Screen Match Mode có quy tắc khác; không giả định giá trị Match vẫn điều khiển như trên khi bạn đổi mode.

### 5.4. Vì sao scaling không đủ cho màn hình dọc?

Một menu hai cột, mỗi cột rộng 600 đơn vị UI, có thể không vừa màn hình portrait. Giảm toàn bộ scale chỉ làm **chữ/nút nhỏ đi**, không bảo đảm đọc được hay chạm đúng. Cần chính sách:

- Khi vùng đủ rộng: dùng **hai cột**.
- Khi vùng hẹp: dùng **một cột** hoặc `ScrollRect`, cho nội dung dài xuống dòng.
- Giữ kích thước nút tối thiểu phù hợp với input chạm/gamepad.

Đây là quyết định **responsive layout/breakpoint**, có thể triển khai bằng prefab layout khác hoặc script dựa trên **`RectTransform.rect.width` của vùng UI thực**, thay vì dựa duy nhất vào `Screen.width` khi Canvas không phủ toàn màn.

## 6. Layout Groups: xếp phần tử theo nội dung

| Component | Phù hợp | Ví dụ |
| --- | --- | --- |
| `HorizontalLayoutGroup` | Danh sách con cạnh nhau. | Icon máu + số HP + thanh HP. |
| `VerticalLayoutGroup` | Menu xếp dọc. | Resume, Settings, Quit. |
| `GridLayoutGroup` | Các ô cùng kích thước và spacing. | Túi đồ, danh sách kỹ năng. |
| `LayoutElement` | Min/preferred/flexible width/height. | Thanh HP giãn rộng khi có thêm chỗ. |
| `ContentSizeFitter` | Thay kích thước theo kích thước nội dung. | Tooltip tăng chiều cao vì text dài. |
| `ScrollRect` | Cuộn nội dung vượt viewport. | Danh sách 30 nhiệm vụ trên màn hình thấp. |

### 6.1. Thanh HP tự giãn theo vùng cha

~~~text
HealthGroup (HorizontalLayoutGroup)
  Padding: 8
  Spacing: 8
  Alignment: Middle Left
  ├── HeartIcon (LayoutElement: preferredWidth=40)
  ├── HpText    (LayoutElement: preferredWidth=90)
  └── HpBar     (LayoutElement: flexibleWidth=1)
~~~

Khi parent hẹp đi, **HpBar** có thể nhận phần chiều rộng còn lại. Kết quả cụ thể còn tùy **Control Child Size, Child Force Expand**, kích thước min/preferred và các sibling; cần xem trực tiếp trong Play Mode.

### 6.2. Chọn một nơi sở hữu kích thước/vị trí

Nếu `HorizontalLayoutGroup` đang drive vị trí/kích thước của child, việc thay `anchoredPosition` hoặc `sizeDelta` bằng script mỗi frame có thể bị ghi đè ở lần layout rebuild sau.

1. Chỉnh **padding/spacing/alignment** trên Layout Group.
2. Dùng **LayoutElement** trên child để chỉ định min/preferred/flexible size.
3. Với icon trang trí cần đặt tự do, bật **Ignore Layout** có chủ đích rồi đặt anchors riêng.
4. Chỉ gắn `ContentSizeFitter` trên object/trục phù hợp. Tránh gắn fitter lên con mà parent Layout Group đang drive cùng trục, gây tranh chấp layout.

`ContentSizeFitter` có thể dùng cùng Layout Group trên **chính container** trong một số thiết kế, nhưng phải tránh vòng phụ thuộc parent lấy size từ con trong khi con lại muốn giãn theo parent. Không ép gọi `LayoutRebuilder.ForceRebuildLayoutImmediate` mỗi frame để chữa một cây layout sai.

### 6.3. GridLayoutGroup không tự chọn số cột theo màn hình

Grid có **Cell Size, Spacing, Constraint, Constraint Count**. Khi chọn Fixed Column Count = 5, grid cố giữ năm cột dù viewport hẹp, trừ khi bạn đổi số cột/kích thước ô.

- Đặt kích thước ô mục tiêu (ví dụ **150 đơn vị UI**), cộng spacing/padding rồi tính số cột có thể chứa trong **RectTransform vùng nội dung**.
- Với viewport hẹp, giảm số cột từ 5 xuống 2 hoặc 1.
- Với danh sách dài, dùng `ScrollRect`; nó **không tự virtualization** hàng nghìn item, nên cân nhắc pooling khi dữ liệu lớn.

## 7. Nội dung văn bản, ảnh và độ dễ sử dụng

Anchor và Canvas Scaler đúng vẫn có thể để chữ bị cắt, nút khó chạm hoặc ảnh méo.

| Thành phần | Cách thiết kế | Lỗi hay gặp |
| --- | --- | --- |
| `TextMeshProUGUI` | Font có glyph tiếng Việt/fallback, wrapping và overflow có chủ đích. | Mất dấu, cắt dòng hoặc auto-size xuống quá nhỏ. |
| Nút bấm | Padding/minimum size đủ lớn, trạng thái focus rõ. | Trên màn hình nhỏ chỉ còn biểu tượng rất khó chạm. |
| `Image` | `preserveAspect` hoặc chế độ aspect phù hợp. | Hình bị kéo méo khi stretch cả hai chiều. |
| Progress/HP Bar | Background/Fill có anchors riêng, test khi giá trị 0–max. | Fill tràn khung ở màn khác. |
| Tooltip | Preferred size, giới hạn chiều rộng, reposition gần mép. | Tooltip tràn ngoài Safe Area. |
| Danh sách nhiệm vụ | Layout Group trong ScrollRect. | Nội dung cuối bị cắt ở màn thấp. |

**Auto Size** của TextMeshPro có ích nhưng không nên là giải pháp duy nhất cho bản địa hóa. Nếu nhãn dài gấp đôi, hãy cho xuống dòng, đổi bố cục hoặc mở vùng cuộn; giữ giới hạn cỡ chữ tối thiểu để người chơi đọc được.

## 8. Safe Area: giữ nội dung ngoài tai thỏ và thanh hệ thống

Trên mobile, `Screen.safeArea` cho biết một hình chữ nhật **theo pixel màn hình** nơi các nội dung quan trọng có thể nằm, dựa trên dữ liệu nền tảng. Vùng này có thể thay đổi khi thiết bị xoay hoặc thay trạng thái hệ thống.

Ví dụ màn hình **2400 × 1080**, giả định Safe Area là `Rect(x=80, y=0, width=2240, height=1080)`. Tức hai bên đều có khoảng 80 pixel không an toàn cho nút. Để chuyển tọa độ pixel thành anchors chuẩn hóa cho một RectTransform có **parent phủ toàn màn hình**:

\[
\mathrm{anchorMin} =
(80/2400,\ 0/1080) \approx (0.0333,\ 0)
\]

\[
\mathrm{anchorMax} =
(2320/2400,\ 1080/1080) \approx (0.9667,\ 1)
\]

**Không bó cả background vào Safe Area nếu thiết kế muốn background phủ tràn màn hình.** Đặt phần hình nền full-bleed dưới Canvas; chỉ các nút, văn bản, HUD quan trọng nằm trong `SafeAreaContent`.

### 8.1. Hàm tính anchors có thể unit test

Tạo file **`ScreenSafeAreaMath.cs`**:

~~~csharp
using System;
using UnityEngine;

public static class ScreenSafeAreaMath
{
    public static void GetAnchors(
        Rect safeAreaPixels,
        int screenWidthPixels,
        int screenHeightPixels,
        out Vector2 anchorMin,
        out Vector2 anchorMax)
    {
        if (screenWidthPixels <= 0 || screenHeightPixels <= 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(screenWidthPixels),
                "Kích thước màn hình phải dương.");
        }

        if (safeAreaPixels.width < 0f ||
            safeAreaPixels.height < 0f ||
            !IsFinite(safeAreaPixels.xMin) ||
            !IsFinite(safeAreaPixels.yMin) ||
            !IsFinite(safeAreaPixels.xMax) ||
            !IsFinite(safeAreaPixels.yMax))
        {
            throw new ArgumentException(
                "Safe Area không hợp lệ.", nameof(safeAreaPixels));
        }

        // Clamp nếu tọa độ thiết bị nằm ngoài phần màn đang xét.
        anchorMin = new Vector2(
            Mathf.Clamp01(safeAreaPixels.xMin / screenWidthPixels),
            Mathf.Clamp01(safeAreaPixels.yMin / screenHeightPixels));

        anchorMax = new Vector2(
            Mathf.Clamp01(safeAreaPixels.xMax / screenWidthPixels),
            Mathf.Clamp01(safeAreaPixels.yMax / screenHeightPixels));
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
    }
}
~~~

Phép tính chỉ đúng khi RectTransform của panel là **con của vùng UI phủ toàn màn hình và cùng display/viewport**. Nếu parent chỉ chiếm một phần màn hình hoặc Canvas Screen Space - Camera dùng viewport riêng, phải chuyển tọa độ tới **hệ của parent thực tế**, không lấy `Screen.width/height` áp thẳng.

### 8.2. Cập nhật khi xoay thiết bị

Tạo file **`SafeAreaContentFitter.cs`** và gắn vào RectTransform `SafeAreaContent`:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(RectTransform))]
public sealed class SafeAreaContentFitter : MonoBehaviour
{
    private RectTransform rect;
    private Rect lastSafeArea;
    private int lastWidth;
    private int lastHeight;
    private bool initialized;

    private void Awake()
    {
        rect = GetComponent<RectTransform>();
    }

    private void OnEnable()
    {
        initialized = false;
        ApplyIfChanged();
    }

    private void Update()
    {
        ApplyIfChanged();
    }

    private void ApplyIfChanged()
    {
        int width = Screen.width;
        int height = Screen.height;
        Rect safe = Screen.safeArea;

        if (width <= 0 || height <= 0)
            return;

        if (initialized && width == lastWidth &&
            height == lastHeight && safe.Equals(lastSafeArea))
        {
            return;
        }

        ScreenSafeAreaMath.GetAnchors(
            safe, width, height,
            out Vector2 min, out Vector2 max);

        rect.anchorMin = min;
        rect.anchorMax = max;
        rect.offsetMin = Vector2.zero;
        rect.offsetMax = Vector2.zero;

        lastWidth = width;
        lastHeight = height;
        lastSafeArea = safe;
        initialized = true;
    }
}
~~~

Component kiểm tra điều kiện mỗi `Update` nhưng **chỉ ghi RectTransform khi Safe Area hoặc độ phân giải thay đổi**, tránh gây layout rebuild mỗi frame. Đặt nó lên **một panel nội dung** con trực tiếp của Canvas phủ toàn màn; các thành phần UI quan trọng nằm bên trong panel này.

Không gắn cùng lúc lên mọi panel: mỗi panel sẽ áp một phép scale vào parent không còn toàn màn, tạo kết quả sai. Nếu thiết bị hoặc Editor Simulator trả Safe Area bằng toàn màn, cần xác minh lại trên thiết bị thực; không suy ra mọi điện thoại có notch đều có cùng tọa độ vùng an toàn.

## 9. Responsive UI khi thay đổi orientation và nội dung

Hãy nghĩ theo **các điều kiện bố cục có ý nghĩa**, không chỉ chiều rộng pixel:

| Tình huống | Hướng xử lý |
| --- | --- |
| Landscape rộng, HUD ở hai mép | HealthGroup ở trái, Pause ở phải; TopBar stretch, lề đều. |
| Landscape rất rộng (20:9) | Giữ phần nội dung quan trọng gần vùng quan sát, không kéo dãn ảnh/logo. |
| Tablet 4:3 | Giới hạn max width của menu, cho panel bên cạnh cuộn hoặc thu gọn. |
| Portrait khi được hỗ trợ | Đổi menu hai cột thành một cột, ưu tiên scroll hơn việc thu chữ quá nhỏ. |
| Có Safe Area thay đổi | Áp lại anchors của SafeAreaContent, không thu ảnh nền full-bleed. |
| Text tăng gấp đôi do ngôn ngữ/khả năng truy cập | Wrap, preferred size, breakpoint hoặc scroll; giữ mục tiêu chạm đủ lớn. |

### 9.1. Khi nào nên dùng script responsive riêng?

Với một Grid chứa 12 kỹ năng và ô mục tiêu rộng 150 đơn vị UI, có thể tính số cột từ **vùng sẵn có thực tế**:

\[
n_{\mathrm{columns}} =
\max\left(1,
\left\lfloor
\frac{W_{\mathrm{usable}} + S}{W_{\mathrm{cell}} + S}
\right\rfloor
\right)
\]

Trong đó `W_usable` đã trừ padding trái/phải, `S` là spacing ngang. Ví dụ usable width **680**, cell **150**, spacing **16**:

\[
\left\lfloor(680+16)/(150+16)\right\rfloor
= \left\lfloor 696/166 \right\rfloor = 4
\]

Nếu usable width giảm còn **310**, số cột là `floor(326/166) = 1`; bạn có thể quyết định giữ một cột hoặc điều chỉnh kích thước cell theo quy tắc thiết kế. **GridLayoutGroup không tự tính số cột phù hợp mọi màn hình khi bạn khóa Fixed Column Count.**

Nếu `W_usable` nhỏ hơn cell chuẩn, phải **giảm cell width có giới hạn** hoặc chuyển sang bố cục khác; chỉ tính `max(1, ...)` không tự làm một cell 150 đơn vị vừa vùng rộng 100. Với UI đòi hỏi thay layout liên tục, cập nhật khi `RectTransform.rect.width` thay đổi thay vì tạo và hủy toàn bộ UI mỗi frame.

### 9.2. Những trường hợp không nên giải bằng scaling

- Menu có nhiều hàng hơn chiều cao màn: dùng **ScrollRect** và quy tắc bố trí nội dung.
- UI quan trọng bị che bởi vùng camera khuyết: dùng **Safe Area**.
- Text tiếng Việt dài hơn text placeholder tiếng Anh: dùng font/fallback, wrapping và **kích thước container phù hợp**.
- Màn portrait có hướng tương tác khác landscape: cân nhắc **layout variant** hoặc vị trí điều khiển mới.
- UI quá nhiều element khiến CPU tăng: giảm layout rebuild và tổ chức Canvas, không chỉ hạ CanvasScaler.

## 10. Kiểm thử EditMode cho phép chuẩn hóa Safe Area

Đặt **`ScreenSafeAreaMathTests.cs`** trong Unity Test Framework, test assembly EditMode:

~~~csharp
using System;
using NUnit.Framework;
using UnityEngine;

public sealed class ScreenSafeAreaMathTests
{
    [Test]
    public void FullScreen_UsesFullStretchAnchors()
    {
        ScreenSafeAreaMath.GetAnchors(
            new Rect(0f, 0f, 1920f, 1080f),
            1920, 1080, out Vector2 min, out Vector2 max);

        Assert.That(min, Is.EqualTo(Vector2.zero));
        Assert.That(max, Is.EqualTo(Vector2.one));
    }

    [Test]
    public void LandscapeInsets_AreNormalized()
    {
        ScreenSafeAreaMath.GetAnchors(
            new Rect(80f, 0f, 2240f, 1080f),
            2400, 1080, out Vector2 min, out Vector2 max);

        Assert.That(min.x,
            Is.EqualTo(80f / 2400f).Within(0.0001f));
        Assert.That(min.y, Is.EqualTo(0f));
        Assert.That(max.x,
            Is.EqualTo(2320f / 2400f).Within(0.0001f));
        Assert.That(max.y, Is.EqualTo(1f));
    }

    [Test]
    public void PortraitInsets_AreNormalized()
    {
        ScreenSafeAreaMath.GetAnchors(
            new Rect(0f, 80f, 1080f, 1760f),
            1080, 1920, out Vector2 min, out Vector2 max);

        Assert.That(min.y,
            Is.EqualTo(80f / 1920f).Within(0.0001f));
        Assert.That(max.y,
            Is.EqualTo(1840f / 1920f).Within(0.0001f));
    }

    [Test]
    public void ZeroScreenWidth_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            ScreenSafeAreaMath.GetAnchors(
                new Rect(0f, 0f, 100f, 100f),
                0, 100, out _, out _));
    }
}
~~~

Unit test xác nhận **phép đổi pixel → normalized anchors**, không đo được Safe Area của từng điện thoại hay kiểm tra panel có được gắn vào đúng parent. Kết quả cuối vẫn cần **PlayMode và Player build trên thiết bị đích**.

## 11. Tổ chức HUD prefab và input

Một cấu trúc có thể tái sử dụng giữa các Scene:

~~~text
HUDRoot (Canvas + CanvasScaler + GraphicRaycaster)
├── FullBleedBackground (full stretch)
└── SafeAreaContent (SafeAreaContentFitter)
    ├── TopBar (top stretch)
    │   ├── HealthGroup (HorizontalLayoutGroup)
    │   └── PauseButton (top-right)
    ├── ObjectivePanel (anchored side, optional ScrollRect)
    └── ActionBar (bottom stretch, HorizontalLayoutGroup)

EventSystem được quản lý rõ trong Scene hoặc UI root.
~~~

Khi tổ chức prefab:

- Không kéo tham chiếu Scene khác vào prefab nếu không có cơ chế binding rõ khi spawn/load Scene.
- Tránh **nhiều EventSystem cùng active** ngoài chủ đích, nhất là với additive scenes.
- `GraphicRaycaster` và UI input module phải hoạt động với chuột, touch, keyboard/gamepad theo thiết bị game hỗ trợ.
- Khi mở Pause Menu, chọn nút focus hợp lệ; navigation không được nhảy vào nút đang ẩn hoặc disabled.
- Đối với Canvas Screen Space - Camera, gán camera phù hợp; không buộc UI Overlay phụ thuộc `Camera.main` khi không cần.
- Nếu người chơi có thể kéo di chuyển HUD, lưu tọa độ **chuẩn hóa tương đối vùng parent/Safe Area** hoặc layout state có phiên bản, không ghi cứng vị trí theo pixel màn hình hiện tại.

## 12. Ma trận kiểm thử nhiều độ phân giải

| Case | Kích thước | Đặc điểm | Cần kiểm |
| --- | --- | --- | --- |
| A | 1920 × 1080 | Landscape 16:9, reference | Anchor, spacing, readability chuẩn. |
| B | 1280 × 720 | Landscape 16:9 nhỏ | UI scale và vùng nhấn không mất. |
| C | 2400 × 1080 | Landscape khoảng 20:9 | HUD bám đúng mép, icon không méo, Safe Area. |
| D | 1024 × 768 | 4:3 | Menu không bị cắt, panel bên cạnh còn chỗ. |
| E | 1080 × 1920 | Portrait (nếu hỗ trợ) | Menu hai cột → một cột và scroll. |
| F | Thiết bị có camera khuyết | Safe Area không bằng full screen | Nút tránh notch; background vẫn phủ kín. |
| G | DPI/OS UI scale khác | Thiết bị và vùng chạm thật | Text đủ đọc, nút đủ lớn để tương tác. |
| H | Nội dung rất dài | Localization/accessibility | Text wrap, ScrollRect, không chồng lớp. |

Trong Editor, dùng **Game View presets** và **Device Simulator** (nếu dự án cài package hỗ trợ) để phát hiện lỗi sớm. Nhưng Simulator **không thay thế** thử thực tế về Safe Area, DPI, cảm ứng, font rendering, hiệu năng và hệ điều hành.

### Kiểm tra tương tác, không chỉ ảnh chụp

1. Chạm/nhấp các nút ở mép màn và ở sát Safe Area; thử gamepad focus nếu có.
2. Mở và đóng Pause/Settings; xem layout cập nhật sau khi nội dung bị ẩn/hiện.
3. Xoay thiết bị (nếu hỗ trợ), kiểm tra `Screen.safeArea` và RectTransform không bị chồng nhau.
4. Cuộn danh sách đủ dài, tới được phần tử cuối; kiểm tra có lớp `Image` vô tình chặn raycast.
5. Thử text nhiệm vụ dài gấp đôi, thông báo lỗi, HP đầy/HP gần 0 và nhiều popup.

Chỉ thấy “không cắt ảnh” chưa đủ: giao diện còn phải **đọc được, chạm được, giữ đúng trạng thái gameplay và không che vùng chơi quan trọng**.

## 13. Bài thực hành: một HUD cho ba loại màn hình

### Đề bài

Thiết kế HUD cho game hành động 2D/3D dùng **Canvas Screen Space - Overlay**, reference **1920 × 1080**:

| Thành phần | Quy tắc |
| --- | --- |
| Background | Phủ toàn màn, kể cả ngoài Safe Area. |
| HealthGroup | Bám trên trái của SafeAreaContent, lề 24 UI units. |
| PauseButton | Bám trên phải của SafeAreaContent, lề 24, kích thước 120 × 64 UI units. |
| ObjectivePanel | Bám mép hoặc co gọn theo viewport; có scroll khi quá dài. |
| ActionBar | Bám đáy Safe Area, các nút xếp bằng HorizontalLayoutGroup. |
| Canvas Scaler | Scale With Screen Size, 1920 × 1080, Match = 0.5. |

Giả định game **hỗ trợ landscape** trên desktop/mobile; thử portrait là tình huống mở rộng. Trên một điện thoại thử kích thước **2400 × 1080**, giả sử Safe Area được báo là `(80,0,2240,1080)` pixel.

### Các bước

1. Tạo Canvas, CanvasScaler, FullBleedBackground và SafeAreaContent như bảng; gắn `SafeAreaContentFitter` lên SafeAreaContent.
2. Đặt `TopBar` stretch ngang, `HealthGroup` bám trái, `PauseButton` bám phải; chừa lề đúng `24` đơn vị UI.
3. Dùng `HorizontalLayoutGroup` cho nhóm HP/ActionBar, thêm `LayoutElement` cho icon và thanh HP có flexible width.
4. Thêm ObjectivePanel với text nhiệm vụ dài và `ScrollRect` khi nội dung vượt viewport.
5. Thử **1920 × 1080**, **1280 × 720**, **2400 × 1080** trong Game View; ghi nhận các anchor và kích thước.
6. Thử Safe Area giả định có lề 80 pixel mỗi bên; kiểm tra nút và HP không đi vào vùng khuyết.
7. Đổi text nhiệm vụ dài gấp đôi; đảm bảo không cắt chữ hoặc chặn nút.
8. Chạy `ScreenSafeAreaMathTests`, rồi kiểm tra **Player build trên thiết bị thật** và đo UI layout rebuild bằng Profiler.

### Câu hỏi và đáp án

| Câu hỏi | Kết quả |
| --- | --- |
| PauseButton bám trên phải dùng anchor/pivot nào? | `anchorMin = anchorMax = (1,1)`, `pivot = (1,1)`, `anchoredPosition = (-24,-24)`. |
| 300 UI units ở 1280 × 720 với Match Width? | `300 × 1280/1920 = 200` pixel. |
| 300 UI units ở 2400 × 1080 với Match Width? | `300 × 1.25 = 375` pixel. |
| Với Match Height? | `300 × 1 = 300` pixel. |
| Với Match = 0.5? | `300 × √1.25 ≈ 335` pixel. |
| Safe Area có lề 80 pixel trên màn rộng 2400, anchorMin.x? | `80/2400 ≈ 0.0333`. |
| anchorMax.x trong tình huống đó? | `2320/2400 ≈ 0.9667`. |
| Đổi Canvas Scaler có tự đổi hai cột thành một cột không? | **Không**; phải có layout breakpoint/variant hoặc logic tương ứng. |
| Parent Layout Group drive size của child, có nên ép `sizeDelta` mỗi frame? | **Không**; điều chỉnh Layout Group/LayoutElement. |
| Background có buộc nằm trong Safe Area? | **Không**; nền thường phủ toàn màn, còn UI quan trọng ở Safe Area. |

**Bài tập mở rộng:** trên tablet 4:3, ObjectivePanel che vùng chơi bên phải. Bạn nên giảm toàn bộ UI xuống một nửa hay cho ObjectivePanel thu gọn/scroll với giới hạn chiều rộng? **Gợi ý:** thay bố cục và hành vi panel. Giảm toàn UI có thể khiến nút khó chạm và chữ khó đọc.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nút góc phải trôi vào giữa trên màn siêu rộng | Anchors đặt ở giữa thay vì phải trên. | Chọn anchors/pivot phải trên, sửa lề bằng anchoredPosition. |
| Thanh ngang không tăng chiều rộng | Hai anchor X trùng, fixed width. | Stretch anchor X 0 → 1, chừa Left/Right offsets. |
| Ảnh UI bị kéo méo | Stretch hai trục nhưng không giữ aspect. | Kiểm tra `Image.preserveAspect` hoặc giải pháp aspect thích hợp. |
| Nút bị notch che | Nội dung nằm ngoài Safe Area. | Giới hạn HUD trong SafeAreaContent, để background phủ toàn. |
| Menu chồng ở tỷ lệ 4:3 | Canvas Scaler không đổi layout cố định. | Dùng Layout Groups, breakpoints hoặc ScrollRect. |
| Text dài làm nút bị đẩy khỏi viewport | Thiếu wrap, giới hạn chiều cao và scroll. | Thiết kế min/preferred sizes, giới hạn độ dài hiển thị. |
| Script đổi kích thước nhưng UI lại về vị trí cũ | Layout Group đang drive RectTransform con. | Thay thuộc tính layout/`LayoutElement`. |
| `ContentSizeFitter` làm layout giật | Hai hệ tranh chấp hoặc vòng phụ thuộc cùng trục. | Tách parent/wrapper và chọn một owner. |
| Tooltip xuất hiện lệch con trỏ | Nhầm screen pixels và UI units, hoặc sai event camera. | Dùng `RectTransformUtility` đúng Canvas render mode. |
| ScrollRect không nhận kéo | Image che phía trước bật Raycast Target hoặc EventSystem sai. | Kiểm tra GraphicRaycaster, input module và raycast targets. |
| Chữ tiếng Việt thành ô vuông | TMP font asset thiếu glyph/fallback. | Chọn font atlas/fallback đầy đủ. |
| Tablet chữ nhỏ dù UI không bị cắt | Reference/Match không phù hợp hoặc thiết kế ép scale quá nhỏ. | Kiểm tra readability trên thiết bị và đổi layout. |
| Editor ổn nhưng mobile sai | DPI, Safe Area, viewport, Graphics API hoặc input khác. | Test Device Simulator và Player build trên máy thật. |
| HUD thay đổi làm FPS giảm | Layout rebuild, geometry/text cập nhật quá thường xuyên. | Tránh ép rebuild per-frame, nhóm Canvas hợp lý và đo Profiler. |

## Ghi nhớ

**Anchor và pivot giúp UI bám đúng mép/co giãn theo parent; Layout Group sắp nội dung; Canvas Scaler thay đổi tỷ lệ theo màn hình.** Với nhiều thiết bị, hãy chọn **Reference Resolution/Match** có chủ đích, dành **Safe Area** cho nút và nội dung quan trọng, đổi layout khi tỷ lệ khung hình quá khác và kiểm tra text dài. Nghiệm thu bằng các tỷ lệ màn hình, thao tác chạm/focus, Safe Area thực tế và hiệu năng trên Player build, không chỉ một ảnh đẹp trong Editor.

