# Hiển thị văn bản, font và nội dung có định dạng

Trong một trò chơi Unity, văn bản không chỉ là dòng chữ tĩnh: HUD cần cập nhật máu/tiền, nhiệm vụ cần tô đậm thông tin quan trọng, hội thoại cần hiển thị dấu tiếng Việt, menu phải giữ bố cục khi đổi ngôn ngữ, còn người chơi có thể nhập tên chứa những ký tự giống thẻ định dạng. Nếu cấu hình font hoặc layout không đúng, UI có thể xuất hiện **ô vuông thay chữ**, tràn khỏi nút, bị mờ khi thay độ phân giải hoặc hiển thị sai nội dung do Rich Text.

Bài thuộc chương **Giao diện người dùng** của module **GAME_UNITY**. Chúng ta tập trung vào **TextMeshPro (TMP)** trong giao diện uGUI, giới thiệu điểm khác biệt với **UI Toolkit**, rồi kết nối nội dung văn bản với dữ liệu gameplay, prefab, scene và bản Player trên thiết bị đích. Mục tiêu là tạo văn bản **dễ đọc, đúng ngôn ngữ, đúng trạng thái và kiểm soát được chi phí hiển thị**.

Sau bài học, bạn có thể:

- Chọn đúng thành phần văn bản giữa `TextMeshProUGUI`, `TextMeshPro` 3D, UI Toolkit `Label` và Legacy `Text`.
- Tạo/chọn **TMP Font Asset**, hiểu font atlas, SDF, character set, glyph fallback và cách kiểm tra dấu tiếng Việt.
- Cấu hình căn lề, xuống dòng, overflow, Auto Size, RectTransform và Canvas Scaler.
- Sử dụng các thẻ **Rich Text** phổ biến để nhấn mạnh, tô màu, gắn icon và link mà không biến dữ liệu người dùng thành lệnh định dạng.
- Cập nhật HUD theo thay đổi của gameplay, không ghép chuỗi và dựng lại text vô ích mỗi frame.
- Kiểm thử localization, font fallback, khả năng truy cập, batching và độ sắc nét trên Player thực.

## 1. Các hệ thống văn bản trong Unity

Unity có nhiều loại đối tượng hiển thị text. Chúng có mục tiêu và API khác nhau:

| Công nghệ / component | Dùng ở đâu? | Đặc điểm cần nhớ |
| --- | --- | --- |
| **`TextMeshProUGUI`** | Canvas uGUI: HUD, menu, popup, hội thoại. | Tích hợp RectTransform, layout, font asset, rich text và mask của uGUI. |
| **`TextMeshPro`** (3D) | Nhãn thế giới, biển hiệu, tên nổi trên nhân vật. | Đặt trong world space, chịu tác động của camera và tỉ lệ Transform. |
| **UI Toolkit `Label` / `TextElement`** | Giao diện xây bằng UXML/USS và UI Document. | Dùng hệ layout/style riêng; không thể bê nguyên setup Canvas/TMP vào. |
| **Legacy `UnityEngine.UI.Text`** | Dự án uGUI cũ. | Có thể vẫn hoạt động, nhưng dự án mới thường ưu tiên TMP cho nhu cầu chữ phức tạp. |
| **`TMP_InputField`** | Người chơi nhập tên, chat hoặc dữ liệu. | Cần giới hạn/kiểm tra input và xử lý nội dung không tin cậy. |

**Phạm vi ví dụ:** các script trong bài sử dụng namespace `TMPro` và thường đặt trên **Canvas với TextMeshProUGUI**. Cần có package/text essentials của TextMeshPro theo phiên bản Unity đang dùng. Với UI Toolkit, hãy sử dụng tài liệu API/markup đúng phiên bản: hệ rich-text, layout và font rendering có thể không trùng từng thuộc tính với TMP.

### Chọn theo chức năng

- **HUD và menu game:** `TextMeshProUGUI` trong Canvas là lựa chọn thực dụng khi dự án đang dùng uGUI.
- **Tên NPC trong thế giới:** có thể dùng world-space TextMeshPro hoặc world-space Canvas, nhưng cân nhắc billboard, khoảng cách camera và che khuất.
- **Tool/editor hoặc giao diện theo USS/UXML:** UI Toolkit phù hợp khi toàn bộ giao diện được thiết kế theo hệ đó.
- **Chữ rất nhiều, phải tương tác/cuộn:** cần thiết kế layout và chỉ cập nhật phần đang hiển thị, không tạo hàng nghìn text object độc lập một cách tùy tiện.

Không nên trộn hai hệ giao diện mà không có lý do: uGUI và UI Toolkit có quy tắc input, style, event, render và phân cấp riêng, khiến việc điều phối focus/sorting trở nên phức tạp hơn.

## 2. TMP Font Asset và font atlas hoạt động thế nào?

**Font nguồn** (ví dụ tệp TTF/OTF có quyền sử dụng) chứa thông tin glyph và kiểu chữ. **TMP Font Asset** là tài nguyên Unity tạo từ font nguồn và cấu hình, cung cấp dữ liệu ký tự, glyph, atlas và material để TextMeshPro kết xuất.

TextMeshPro thường sử dụng **Signed Distance Field (SDF)** để vẽ đường viền chữ tương đối rõ ở nhiều kích cỡ, đồng thời hỗ trợ material effects như outline/underlay tùy shader. Điều đó không đồng nghĩa font luôn sắc ở mọi tỉ lệ hoặc không tốn GPU: độ phân giải atlas, kích cỡ glyph, sampling, scale và shader vẫn quan trọng.

```text
Font source (TTF/OTF)
        |
        v
TMP Font Asset
  ├── Character / glyph lookup
  ├── Atlas texture page(s)
  ├── Material / SDF shader
  └── Fallback font assets
        |
        v
TMP_Text → Text mesh → Canvas / Camera → Screen
```

| Khái niệm | Vai trò | Sai lầm dễ gặp |
| --- | --- | --- |
| **Character** | Điểm mã Unicode trong chuỗi. | Nghĩ mọi ký tự có dấu đều tồn tại trong font. |
| **Glyph** | Hình dạng mà font dùng để vẽ ký tự. | Chỉ kiểm tra có font mà không kiểm tra glyph cần thiết. |
| **Atlas texture** | Chứa dữ liệu glyph dùng khi render. | Dùng atlas quá nhỏ rồi mong text luôn sắc hoặc có đủ ký tự. |
| **Font material/preset** | Shader và các hiệu ứng chữ. | Tạo quá nhiều material instance hoặc sửa shared material ngoài ý muốn. |
| **Fallback chain** | Tìm glyph ở font khác khi font chính thiếu. | Không ship font fallback hoặc tạo chuỗi fallback khó quản lý. |
| **Atlas Population Mode** | Static hoặc Dynamic theo cấu hình/font asset. | Cứ để Dynamic cho mọi UI mà không tính RAM, thời gian thêm glyph. |

### Static và Dynamic Font Asset

- **Static:** xác định tập ký tự/glyph từ trước. Dễ kiểm soát kích thước và nội dung build; phải đưa đủ ký tự có thể xuất hiện.
- **Dynamic:** có thể bổ sung glyph vào atlas lúc chạy trong điều kiện font nguồn/cơ chế population hỗ trợ. Thích hợp nội dung thay đổi, nhưng có thể phát sinh thời gian cập nhật atlas, bộ nhớ và lỗi khi hết chỗ hoặc thiếu glyph từ font nguồn.

Không có chế độ nào luôn tốt nhất. Game chỉ có vài ngôn ngữ cố định và HUD quan trọng thường có lợi khi **kiểm chứng bộ glyph trước khi phát hành**; chat với nội dung người dùng nhập cần chiến lược dynamic/fallback rộng hơn. Atlas nhiều trang và khả năng hỗ trợ runtime phụ thuộc phiên bản TMP/cấu hình asset; đừng giả định một font asset luôn chứa mọi ký tự không giới hạn.

## 3. Tiếng Việt, Unicode và font fallback

Tiếng Việt cần nhiều chữ có dấu, kể cả **đ/Đ** và các nguyên âm mang tổ hợp dấu. Một font hiển thị tốt chữ Latin cơ bản chưa chắc có glyph cho `ắ`, `ẵ`, `ậ`, `ỡ`, `ự` hoặc ký hiệu tiền tệ `₫`.

Tập chuỗi kiểm thử có thể dùng trong dự án:

> **“Tiếng Việt: Trường Nguyễn, Đặng Thảo; Ắt hẳn, Ủy ban, quyền lợi, 1.234.567 ₫.”**

### Quy trình cấu hình font có hỗ trợ tiếng Việt

1. Chọn font có **quyền sử dụng phù hợp** và glyph tiếng Việt đầy đủ; kiểm tra chữ thường, chữ hoa, dấu câu và ký hiệu thật sự dùng trong game.
2. Dùng **Font Asset Creator** hoặc quy trình tạo TMP Font Asset tương ứng với phiên bản Unity, chọn font nguồn.
3. Nếu dùng Static, cung cấp **character set** đủ cho tất cả chuỗi có thể xuất hiện, bao gồm nội dung localization và dữ liệu động đã kiểm soát. Nếu dùng Dynamic, kiểm tra runtime atlas population trên Player, không chỉ Editor.
4. Tạo/gán **Fallback Font Assets** cho bộ ký tự mà font chính thiếu. Sắp xếp thứ tự fallback có chủ đích để tránh chữ cùng dòng bị lệch phong cách.
5. Gán font vào TextMeshProUGUI, thử ở các cỡ chữ thấp/cao, weight, outline, nhiều resolution và trên Player của thiết bị đích.
6. Bật cơ chế cảnh báo glyph thiếu trong giai đoạn kiểm thử, rà soát những ô vuông hoặc ký tự bị thay thế khi tải localization.

**Lưu ý Unicode:** cùng chữ nhìn thấy có thể được biểu diễn bằng một **ký tự dựng sẵn** hoặc một **chuỗi base + dấu kết hợp**. Nếu nguồn dữ liệu có cách chuẩn hóa khác, atlas hoặc renderer có thể xử lý khác nhau. Có thể chuẩn hóa chuỗi về **NFC** ở tầng dữ liệu khi hợp đồng nội dung cho phép, nhưng vẫn phải thử văn bản thực trong TMP. Với chữ viết yêu cầu **shaping/bidirectional** (ví dụ một số ngôn ngữ phải→trái), không được mặc định font fallback là đủ; còn cần hệ hiển thị/giải pháp tạo hình chữ tương thích.

### Công cụ nhỏ để kiểm tra glyph theo bộ chữ mẫu

Tạo file **`TmpGlyphCoverageProbe.cs`** và gắn lên GameObject trong scene thử:

```csharp
using System.Collections.Generic;
using System.Text;
using TMPro;
using UnityEngine;

public sealed class TmpGlyphCoverageProbe : MonoBehaviour
{
    [SerializeField] private TMP_FontAsset fontAsset;
    [SerializeField, TextArea(2, 5)]
    private string sample =
        "Tiếng Việt: Trường Nguyễn, Đặng Thảo; " +
        "Ắt hẳn, Ủy ban, quyền lợi, 1.234.567 ₫.";

    [ContextMenu("Check Sample Glyphs")]
    private void CheckSample()
    {
        if (fontAsset == null)
        {
            Debug.LogWarning("[TMP_FONT_MISSING]", this);
            return;
        }

        var seen = new HashSet<char>();
        var missing = new StringBuilder();

        foreach (char c in sample)
        {
            if (char.IsWhiteSpace(c) || char.IsControl(c) ||
                !seen.Add(c))
                continue;

            // true: thử tìm ở fallback được liên kết với font.
            if (!fontAsset.HasCharacter(c, true))
                missing.Append(c);
        }

        if (missing.Length == 0)
            Debug.Log("[TMP_GLYPHS_OK] Mẫu đã có glyph.", this);
        else
            Debug.LogWarning(
                "[TMP_GLYPHS_MISSING] " + missing, this);
    }
}
```

Ví dụ kiểm tra **những ký tự BMP trong chuỗi mẫu**, không phải toàn bộ mọi ngôn ngữ hoặc mọi chuỗi Unicode có surrogate pair/emoji. Việc font có glyph cũng chưa bảo đảm kerning, shaping, kích cỡ và bố cục đẹp. Với fallback global, dynamic font hoặc một font asset được thay lúc chạy, cần kiểm tra cả kết quả hiển thị trên TextMeshProUGUI thật, không chỉ dựa vào một lượt `HasCharacter`.

## 4. Bố cục text trong Canvas: RectTransform, wrapping, overflow

TextMeshProUGUI sống trong vùng RectTransform và chịu ảnh hưởng của **Canvas**, anchors, pivot, Layout Group, Mask/RectMask2D và Canvas Scaler.

| Thiết lập | Khi dùng | Điều cần kiểm chứng |
| --- | --- | --- |
| **Alignment** | Trái/giữa/phải/trên/giữa theo mục đích. | Văn bản nhiều dòng có điểm neo đọc dễ chịu không? |
| **Word Wrapping** | Hội thoại, mô tả dài, thông báo. | Câu tiếng Việt có bị ngắt ở chỗ khó đọc hoặc tràn container không? |
| **Overflow / Truncate / Ellipsis** | Tên vật phẩm, nút và danh sách giới hạn chiều rộng. | Có mất thông tin quan trọng hoặc cắt dấu/ký tự không? |
| **Auto Size** | Nhãn ngắn cần vừa vùng. | Cỡ chữ nhỏ nhất còn đọc được, tránh mỗi nút một cỡ khác nhau. |
| **Margins / Line Spacing** | Chữ nhiều dòng, phụ đề. | Dấu tiếng Việt có bị cắt ở phía trên/dưới không? |
| **Text alignment / RTL rules** | Đổi ngôn ngữ và cấu trúc câu. | Không giả định mọi ngôn ngữ đọc trái→phải như nhau. |
| **Content Size Fitter / Layout Group** | Thành phần cần tự điều chỉnh theo nội dung. | Có xung đột điều khiển kích thước hoặc tạo layout rebuild liên tục không? |

### Nút có chữ khác mô tả hội thoại

- Với **button**: thường dùng một dòng, chiều rộng và chiều cao tối thiểu rõ ràng, text không vượt quá vùng bấm. Tránh ép Auto Size xuống mức khó đọc để chứa một bản dịch dài.
- Với **tooltip**: giới hạn chiều rộng, cho xuống dòng và cho container tự tăng chiều cao theo nội dung khi được thiết kế đúng.
- Với **hội thoại**: dùng vùng có kích thước/scroll hợp lý, đảm bảo khoảng cách dòng và vị trí chữ ổn định khi text thay đổi.
- Với **subtitle**: cần hỗ trợ nhiều dòng, nền/outline tương phản, không che HUD cốt lõi và kiểm thử vùng an toàn.

**Lưu ý kích thước:** `TMP_Text.fontSize` biểu thị kích cỡ chữ trong hệ thống của TMP/UI, không đồng nghĩa một đơn vị luôn bằng một pixel vật lý. `CanvasScaler`, reference resolution, font metrics và pixel density màn hình quyết định kích thước thực. Với Screen Space Overlay, hãy bắt đầu từ một **Reference Resolution** nhất quán, rồi test nhiều tỷ lệ màn hình thay vì kéo tay từng RectTransform trên một máy.

## 5. Rich Text: định dạng có chủ đích, không dùng cho mọi chuỗi

TextMeshPro hỗ trợ nhiều **rich-text tags** bên trong chuỗi. Những tag thường gặp:

| Thẻ TMP | Mục đích | Ví dụ |
| --- | --- | --- |
| `<b>... </b>` | In đậm. | Nhấn tên nhiệm vụ hoặc điểm thưởng. |
| `<i>... </i>` | In nghiêng. | Một câu trích dẫn hoặc lời nghĩ của nhân vật. |
| `<color=#FFD166>... </color>` | Đổi màu một đoạn. | Nhấn số vàng hoặc cảnh báo. |
| `<size=120%>... </size>` | Thay kích cỡ tương đối đoạn chữ. | Tiêu đề con ngắn. |
| `<mark=#3366FF55>... </mark>` | Tô nền highlight ở phiên bản/shader hỗ trợ. | Đánh dấu đoạn tìm kiếm. |
| `<sprite name="coin">` | Chèn glyph icon từ TMP Sprite Asset. | Hiển thị biểu tượng tiền. |
| `<link="quest-log">... </link>` | Đánh dấu vùng có ID để script xử lý click. | Mở nhật ký nhiệm vụ. |

Đoạn mẫu **đặt trong thuộc tính Text Input của TextMeshProUGUI**, không phải HTML của browser:

```text
<b>Nhiệm vụ:</b> Tìm <color=#FFD166>3 mảnh chìa khóa</color>.
Thưởng: <sprite name="coin"> 100 xu
<link="quest-log"><color=#80CFFF>Xem nhật ký</color></link>
```

Chú ý: `<sprite name="coin">` chỉ hiển thị nếu **TMP Sprite Asset** tương ứng được tạo và gán/tìm thấy theo cấu hình. `<link="quest-log">` chỉ **đánh dấu vùng văn bản**; nó **không tự mở URL hay scene**. Muốn tương tác cần có EventSystem, raycast và handler riêng.

Rich Text là cách diễn giải nội dung, **không nên nhầm với logic gameplay**. Câu `“+100 xu”` được tô màu không có nghĩa người chơi thật sự nhận xu; hệ gameplay phải cập nhật tiền trước, rồi UI phản chiếu kết quả.

### Chọn nguồn chuỗi tin cậy

**Chuỗi do dự án kiểm soát** (text template, nội dung localization đã duyệt, label được tạo từ hệ thống) có thể dùng Rich Text khi cần. **Tên người chơi, chat, nội dung server hoặc dữ liệu nhập từ người dùng** không được tùy tiện nối vào chuỗi rich text, vì ký tự như `<color=...>` có thể bị TMP diễn giải như thẻ định dạng.

Cách an toàn và đơn giản cho một label hiển thị **chỉ dữ liệu không tin cậy** là **tắt Rich Text**. Nếu UI cần vừa template rich text vừa nội dung người dùng, cân nhắc **tách thành hai đối tượng TMP** hoặc dùng bộ escaping/serialization được kiểm chứng phù hợp parser và phiên bản TMP đang dùng. Không chỉ thay một vài ký tự thủ công rồi coi đã loại bỏ mọi khả năng can thiệp định dạng.

## 6. Cập nhật HUD bằng C#, không viết lại string mỗi frame

Một nhãn máu chỉ cần thay đổi khi máu đổi. Hệ gameplay là nguồn sự thật cho `currentHealth`, `maximumHealth` và `coins`; presenter chỉ **hiển thị** các giá trị được truyền vào.

Tạo file **`HudTextPresenter.cs`**:

```csharp
using TMPro;
using UnityEngine;

public sealed class HudTextPresenter : MonoBehaviour
{
    [Header("Canvas labels")]
    [SerializeField] private TMP_Text healthLabel;
    [SerializeField] private TMP_Text coinLabel;
    [SerializeField] private TMP_Text warningLabel;

    private int currentHealth = 100;
    private int maximumHealth = 100;
    private int coins;

    private void Awake()
    {
        // Hai nhãn chỉ có chữ và số, không cần Rich Text.
        if (healthLabel != null)
            healthLabel.richText = false;
        if (coinLabel != null)
            coinLabel.richText = false;

        // warningLabel chỉ hiển thị template do code kiểm soát.
        if (warningLabel != null)
            warningLabel.richText = true;
    }

    private void OnEnable()
    {
        Refresh();
    }

    // Gọi khi Health/CombatSystem báo giá trị mới.
    public void SetHealth(int current, int maximum)
    {
        int validMaximum = Mathf.Max(1, maximum);
        int validCurrent = Mathf.Clamp(current, 0, validMaximum);

        if (currentHealth == validCurrent &&
            maximumHealth == validMaximum)
            return;

        currentHealth = validCurrent;
        maximumHealth = validMaximum;
        ShowHealth();
    }

    // Gọi khi Currency/InventorySystem báo số xu mới.
    public void SetCoins(int value)
    {
        int validCoins = Mathf.Max(0, value);
        if (coins == validCoins)
            return;

        coins = validCoins;
        ShowCoins();
    }

    public void Refresh()
    {
        ShowHealth();
        ShowCoins();
    }

    private void ShowHealth()
    {
        if (healthLabel != null)
            healthLabel.SetText(
                "Máu: {0}/{1}", currentHealth, maximumHealth);

        if (warningLabel == null)
            return;

        if (currentHealth == 0)
            warningLabel.SetText(
                "<b><color=#FF6464>ĐÃ GỤC NGÃ</color></b>");
        else if (currentHealth * 4 <= maximumHealth)
            warningLabel.SetText(
                "<b><color=#FFD166>NGUY HIỂM</color></b>");
        else
            warningLabel.SetText(string.Empty);
    }

    private void ShowCoins()
    {
        if (coinLabel != null)
            coinLabel.SetText("Xu: {0}", coins);
    }
}
```

### Vì sao cách này phù hợp?

- Script sử dụng `TMP_Text` nên nhận được cả tham chiếu TextMeshProUGUI lẫn các thành phần TMP phù hợp khi cần, nhưng ở scene thực hành hãy gán **TextMeshProUGUI trong Canvas**.
- `SetHealth` và `SetCoins` kiểm tra giá trị mới, chỉ cập nhật khi thay đổi. Không cần nối string trong `Update` ở mỗi frame.
- `SetText` có các overload định dạng số hữu ích cho HUD. Với ngày, tiền tệ, số lớn hoặc ngữ pháp theo locale, phải dùng **định dạng theo ngôn ngữ** ở tầng localization thay vì coi template này là bản dịch đầy đủ.
- `warningLabel` dùng Rich Text từ **template cố định do code kiểm soát**, không bao giờ ghép tên người chơi vào tag.
- `OnEnable` chỉ đồng bộ lại **giá trị presenter đang giữ**. Trong game thật, khi HUD được bật sau một thời gian tắt, **session/controller phải gọi `SetHealth`/`SetCoins` bằng trạng thái gameplay mới nhất hoặc bind lại dữ liệu**. Đừng nhầm `Refresh` với việc tự tìm nguồn sự thật mới.

Ví dụ ở dự án có một `HealthState` sở hữu `Current`/`Maximum` và event `Changed`: subscriber của scene có thể gọi `hud.SetHealth(current, maximum)` khi event xảy ra và gọi ngay một lần bằng state hiện tại sau khi bind. Nếu người chơi respawn hoặc đổi nhân vật, phải hủy đăng ký nguồn cũ, đăng ký nguồn mới và đồng bộ lại. **Presenter không tự quyết định sát thương, hồi máu hoặc số tiền được thưởng.**

## 7. Nội dung người dùng: tắt Rich Text để tránh hiểu sai

Tên nhân vật hoặc chat có thể chứa ký tự như `<b>Admin</b>`. Nếu hiển thị trên đối tượng Rich Text đang bật, giao diện có thể tô đậm chữ dù người dùng không có quyền điều khiển style.

Tạo file **`PlayerDisplayNameText.cs`** và đặt cùng một TextMeshProUGUI riêng:

```csharp
using TMPro;
using UnityEngine;

[RequireComponent(typeof(TextMeshProUGUI))]
public sealed class PlayerDisplayNameText : MonoBehaviour
{
    private TMP_Text label;

    private void Awake()
    {
        label = GetComponent<TextMeshProUGUI>();
        label.richText = false;
    }

    public void ShowName(string displayName)
    {
        if (label == null)
            return;

        label.SetText(displayName ?? string.Empty);
    }
}
```

**Thử với chuỗi `<color=#FF0000>Người chơi</color>`:** trên label đã tắt Rich Text, chuỗi sẽ được coi là **văn bản** thay vì lệnh đổi màu. Nếu bạn muốn highlight tên bằng một nền hoặc style, áp dụng lên **component/khung chứa**, không ép người dùng tự gửi tag.

Đây là **bảo vệ ở tầng hiển thị Rich Text**, không thay cho kiểm tra nội dung nhập: vẫn cần giới hạn độ dài, xử lý ký tự điều khiển, quy tắc tên, moderation/chat policy và cắt/trình bày chuỗi dài ở tầng dữ liệu/UI. Với nội dung đa ngôn ngữ, tránh cắt chuỗi tại vị trí làm vỡ surrogate pair hoặc tổ hợp ký tự có dấu; dùng quy tắc giới hạn theo ký tự hiển thị phù hợp.

## 8. Rich Text link: thẻ liên kết chỉ hoạt động khi có handler

Để làm nút “Xem nhật ký” ngay trong TextMeshProUGUI, dùng thẻ `<link="quest-log">` trong text do game kiểm soát. Sau đó dùng `TMP_TextUtilities.FindIntersectingLink` để xác định người chơi bấm vào link nào.

Tạo file **`TmpQuestLinkHandler.cs`** trên cùng GameObject TextMeshProUGUI:

```csharp
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;

[RequireComponent(typeof(TextMeshProUGUI))]
public sealed class TmpQuestLinkHandler :
    MonoBehaviour, IPointerClickHandler
{
    private TextMeshProUGUI label;

    private void Awake()
    {
        label = GetComponent<TextMeshProUGUI>();
        label.raycastTarget = true;
    }

    public void OnPointerClick(PointerEventData eventData)
    {
        if (label == null)
            return;

        Camera eventCamera = eventData.pressEventCamera;
        int linkIndex = TMP_TextUtilities.FindIntersectingLink(
            label, eventData.position, eventCamera);

        if (linkIndex < 0)
            return;

        TMP_LinkInfo link = label.textInfo.linkInfo[linkIndex];
        if (link.GetLinkID() == "quest-log")
        {
            // Demo: thay bằng yêu cầu mở Quest UI do UI manager xử lý.
            Debug.Log("[QUEST_LINK_CLICKED]", this);
        }
    }
}
```

**Điều kiện để click hoạt động:** Canvas có `GraphicRaycaster`, scene có `EventSystem` với input module tương ứng **Legacy Input / Input System**, TextMeshProUGUI nhận raycast và không bị một Graphic khác chắn tương tác. Trong Screen Space Overlay, event camera thường là `null` — đó có thể là giá trị hợp lệ đối với tiện ích TMP; với Screen Space Camera/World Space phải để event camera phù hợp.

**Không xử lý link như URL tùy ý từ người dùng.** Ví dụ dùng ID `quest-log` đã được game định nghĩa, chỉ chuyển yêu cầu cho UI manager. Nếu cần mở URL, phải xác minh scheme/domain và có chính sách bảo mật/UX riêng, không lấy `GetLinkID()` từ chat rồi gọi mở đường dẫn tùy ý.

## 9. Localization: hiển thị văn bản còn là vấn đề ngữ nghĩa

Khi game có nhiều ngôn ngữ, chỉ đổi font không đủ. Câu tiếng Việt và tiếng Anh có thể khác thứ tự thành phần, độ dài, cách chia số ít/nhiều, định dạng số/thời gian và hướng đọc. Tránh nối câu theo công thức cố định như:

```text
"You have " + count + " coins"
```

Cách nối này khó dịch sang ngôn ngữ có trật tự khác hoặc quy tắc plural phức tạp. Nên dùng **key + localized template/Smart String** do hệ localization sở hữu.

Trong Unity có **Localization package** (nếu cài), cách tổ chức phổ biến:

1. Tạo **Locale** cho các ngôn ngữ cần hỗ trợ.
2. Tạo **String Table Collection** với key bền vững, ví dụ `hud.health`, `hud.coins`, `quest.find_keys`.
3. Tạo bản dịch trong từng locale, kể cả tham số số lượng và quy tắc plural bằng cơ chế mà phiên bản Localization hỗ trợ.
4. Liên kết String Table tới TextMeshProUGUI bằng **Localize String Event** hoặc một presenter/service có subscription đúng vòng đời.
5. Khi locale đổi, cập nhật chuỗi lẫn font/material/font fallback phù hợp (nếu cần), rồi để layout tính lại.
6. Kiểm thử **độ dài câu và character set thật**, không chỉ xem một dòng ví dụ.

| Dữ liệu | Điều cần bản địa hóa | Ví dụ |
| --- | --- | --- |
| Số lượng | Phân tách nhóm số, quy tắc plural. | 1 xu, 2 xu; ngôn ngữ khác có thể có plural khác. |
| Tiền tệ | Ký hiệu, vị trí ký hiệu, dấu phân tách và glyph. | `1.234 ₫` thay vì cố dùng dấu `$`. |
| Ngày/giờ | Thứ tự ngày-tháng-năm, hệ 12/24 giờ, múi giờ khi liên quan. | Nội dung nhiệm vụ theo ngày. |
| Tên vật phẩm | Độ dài, từ ghép, giới tính/ngữ pháp theo ngôn ngữ. | Button có thể dài gấp đôi. |
| Văn bản có tag | Template có tag nhưng phần biến phải được chèn an toàn. | Không để tên người chơi làm vỡ rich-text markup. |
| Ngôn ngữ phức tạp | Glyph, shaping, bidi, breaking rules. | Cần thử công nghệ text phù hợp. |

**Khi hiển thị số:** `ToString("N0", culture)` trong C# có thể định dạng có dấu phân cách nhóm theo CultureInfo phù hợp, nhưng **culture phải khớp locale người chơi đã chọn**, không mặc định lấy culture máy nếu game có bộ chọn ngôn ngữ riêng. Với Localization package, ưu tiên tích hợp format trong string table và xác minh trên từng locale.

## 10. Font size, màu, độ tương phản và accessibility

Chữ đúng Unicode nhưng quá nhỏ hoặc thiếu tương phản vẫn là **UI thất bại**.

| Yếu tố | Kiểm tra thực tế |
| --- | --- |
| **Typography hierarchy** | Tiêu đề, mô tả, nút và thông báo có ít mức kích cỡ nhất quán, không thay đổi tùy tiện. |
| **Contrast** | Chữ vẫn đọc được trước nền nhiều màu hoặc hiệu ứng VFX. |
| **Outline/Underlay** | Tăng tách biệt chữ và nền nếu cần; đừng lạm dụng làm nét chữ dày và khó nhìn. |
| **Line spacing** | Dấu tiếng Việt phía trên/dưới không bị cắt và dòng văn bản không va nhau. |
| **Auto Size tối thiểu** | Không tự thu chữ trên nút xuống cỡ quá nhỏ chỉ để vừa bản dịch. |
| **User text scale** | Có chính sách tăng cỡ chữ cho hội thoại/phụ đề và kiểm tra layout theo tùy chọn đó. |
| **Color meaning** | Không dùng màu đỏ/xanh làm cách duy nhất thông báo trạng thái. |
| **Safe area** | Chữ/nút không bị notch, góc bo, viền màn hình hoặc HUD khác che. |

Ví dụ gameplay cần hiển thị “**Máu thấp**” khi HP dưới 25%. Ngoài màu đỏ, hãy cân nhắc **icon**, nội dung rõ nghĩa hoặc nhịp hiển thị phù hợp. Không đưa thông tin cốt lõi vào một hiệu ứng nhấp nháy khó quan sát.

**Font fallback không có nghĩa font nhất quán:** chữ lấy từ hai font có x-height, ascender/descender và stroke weight khác nhau có thể khiến một dòng tiếng Việt bị “nhảy”. Chọn fallback gần phong cách, kiểm tra bằng ảnh ở font size nhỏ nhất cần hỗ trợ.

## 11. Hiệu năng: TextMeshPro không phải chi phí bằng không

Những thay đổi text có thể khiến TMP dựng lại geometry hoặc UI layout:

| Nguồn chi phí | Dấu hiệu | Cách giảm có kiểm chứng |
| --- | --- | --- |
| **Đổi text mỗi frame** | CPU và Canvas rebuild tăng dù giá trị hiển thị không đổi. | Chỉ cập nhật theo event hoặc sau khi giá trị thật đổi. |
| **Dynamic font atlas** | Spike khi lần đầu gặp glyph mới, tăng memory. | Chuẩn bị glyph phổ biến, kiểm tra atlas population/fallback trong Player. |
| **Quá nhiều TMP objects** | Nhiều mesh/UI components được cập nhật, nhiều draw/material changes. | Gộp nội dung tĩnh hợp lý, chỉ hiện những dòng nhìn thấy trong list dài. |
| **Auto Size + layout động** | Recalculate thường xuyên khi nội dung thay đổi. | Giới hạn vùng/chữ, tách layout, tránh chuỗi Content Size Fitter/LayoutGroup xung đột. |
| **Material presets/effects** | Nhiều material variant hoặc hiệu ứng outline/underlay phức tạp. | Dùng preset tái sử dụng, đo batch và shader cost. |
| **Rich-text sprite/link** | Thêm glyph icon, material/submesh, hit testing. | Chỉ dùng nơi cần, profile prefab và tình huống thực. |
| **Raycast Target trên nhãn không tương tác** | Tăng số Graphic tham gia UI raycast. | Tắt Raycast Target cho text chỉ hiển thị. |

**`TMP_Text.SetText`** hữu ích để cập nhật số/chuỗi có format, nhưng không phải phép màu: mỗi lần đặt text mới vẫn có chi phí xử lý/layout/render. **Không gọi `SetText` 60 lần/giây chỉ vì muốn cập nhật 60 FPS**, nếu HP chỉ đổi vài lần mỗi giây. Ngược lại, đồng hồ đếm ngược có thể cần cập nhật theo khoảng thời gian mong muốn, ví dụ 0,1 giây hoặc khi số giây hiển thị đổi.

Một font atlas lớn có thể giảm nhu cầu tìm glyph mới nhưng tăng texture memory/download. Nhiều font fallback cũng tăng tài nguyên được nạp; cần kiểm tra số font/material thật sự được giữ trong bộ nhớ và các submeshes xuất hiện khi trộn font. **Không kết luận ít font asset luôn nhanh hơn** nếu nó khiến mọi chữ mất chất lượng hoặc phải dùng dynamic atlas khổng lồ.

### Phép đo chính xác hơn việc nhìn FPS

1. Chạy một Player ở độ phân giải/quality mục tiêu, ghi **CPU frame time**, GPU frame time nếu có và bộ nhớ.
2. Mở UI có 20 dòng tĩnh, sau đó thử cập nhật 20 dòng liên tục mỗi frame.
3. Đổi sang cập nhật theo event/thời gian cần thiết, giữ cùng layout và dữ liệu mẫu.
4. Dùng **Unity Profiler** và công cụ UI/Canvas profiling để kiểm tra text/layout rebuild và CPU spikes; dùng Frame Debugger/GPU capture khi cần xem draw/material passes.
5. Thử cùng UI với các glyph/locale chưa từng hiển thị trước đó để phát hiện dynamic font atlas spikes.

Phân biệt Editor overhead với Player, nhất là khi vừa import font hoặc mới biên dịch shader lần đầu. Thử trên **thiết bị đích**, bao gồm màn hình mật độ cao, độ phân giải thấp và ngôn ngữ có bản dịch dài.

## 12. Thiết lập scene và prefab thực hành

Tạo scene **`TextUiLab`** với một Canvas uGUI và hệ EventSystem:

```text
TextUiLab
├── Canvas
│   ├── HudPanel
│   │   ├── HealthLabel (TextMeshProUGUI)
│   │   ├── CoinLabel (TextMeshProUGUI)
│   │   ├── WarningLabel (TextMeshProUGUI)
│   │   └── HudTextPresenter
│   ├── QuestPanel
│   │   ├── QuestDescription (TextMeshProUGUI)
│   │   │   └── TmpQuestLinkHandler
│   │   └── PlayerName (TextMeshProUGUI)
│   │       └── PlayerDisplayNameText
│   └── FontDebugPanel
│       └── GlyphSample (TextMeshProUGUI)
├── EventSystem
└── FontProbe (TmpGlyphCoverageProbe)
```

**Các bước cấu hình:**

1. Tạo **Canvas**, đặt Canvas Scaler theo reference resolution của dự án, ví dụ **1920 × 1080** cho phép thử desktop. Cấu hình anchors của HUD; đặt EventSystem đúng input system đang bật.
2. Import font có hỗ trợ tiếng Việt, tạo TMP Font Asset, gán cho các TextMeshProUGUI. Chuẩn bị fallback có quyền sử dụng hợp lệ nếu cần.
3. Gắn `HudTextPresenter` lên `HudPanel`, kéo ba nhãn TMP vào Inspector. Gọi `SetHealth`/`SetCoins` từ code gameplay hoặc từ các lệnh thử được chuẩn bị riêng.
4. Điền QuestDescription bằng một mẫu Rich Text ở mục 5. Nếu muốn nhận click link, gắn `TmpQuestLinkHandler` trên chính TextMeshProUGUI, bật Raycast Target.
5. Điền PlayerName bằng chuỗi thử chứa tag và gọi `PlayerDisplayNameText.ShowName(...)` từ nguồn dữ liệu mẫu. Xác nhận nhãn **không diễn giải tag**.
6. Gắn `TmpGlyphCoverageProbe` trên `FontProbe`, gán font asset, chạy lệnh **Check Sample Glyphs** và quan sát GlyphSample bằng mắt.
7. Thử các kích thước Panel hẹp, nhiều dòng, text dài và đổi resolution; chụp ảnh đối chứng.

**Lưu ý layout:** vị trí class trong hierarchy ở trên có tính minh họa. Component `HudTextPresenter` đặt trên HudPanel, không phải child của một label riêng; tham chiếu tới đúng các TMP_Text. Trong dự án có scene/prefab runtime spawn, hãy để session/UI coordinator truyền dữ liệu vào presenter sau khi tạo nhân vật.

## 13. Ma trận kiểm thử văn bản và font

| Ca thử | Điều kiện | Kết quả đạt |
| --- | --- | --- |
| A | Nhãn `“Trường Nguyễn, Đặng Thảo, ₫”` | Đủ dấu, không ô vuông, không cắt dấu trên/dưới. |
| B | Font chính thiếu một vài glyph, có fallback đúng | Ký tự cần thiết hiển thị; kiểu chữ không lệch quá mức. |
| C | Gỡ fallback trong bản thử | Nhìn thấy/lưu được cảnh báo glyph thiếu; không coi đó là bản build đạt. |
| D | Nhiệm vụ có `<b>` và `<color>` đã được duyệt | Định dạng đúng mà không che phần nội dung còn lại. |
| E | Tên người chơi là `<color=red>Test</color>` | Hiển thị như text thông thường, không đổi màu toàn vùng. |
| F | Click `<link="quest-log">...` | Chỉ handler link được gọi; không mở URL tùy ý. |
| G | HUD bị tắt trong khi HP đổi | Khi bật lại/bind, hiển thị đúng HP mới nhất. |
| H | Button hẹp, bản dịch dài gấp đôi | Có wrap/truncate/layout được thiết kế; không chồng nút khác. |
| I | Chạy trên 1280 × 720 và 1920 × 1080 | Text có tỷ lệ, tương phản và vùng an toàn hợp lý. |
| J | Thay locale và font ở runtime | Không bị missing glyph, nội dung/layout đồng bộ sau chuyển. |
| K | Mở panel chứa nhiều dòng liên tục | Không có GC/layout spike bất thường; số đo được ghi từ Profiler. |
| L | Camera/world-space text | Chữ không quá nhỏ khi camera thay đổi, được che khuất/sắp xếp đúng ý đồ. |

### Phân biệt lỗi hiển thị và lỗi dữ liệu

Nếu HUD hiển thị `“Máu: 90/100”` trong khi gameplay thực tế còn 50 HP, hãy kiểm tra **đường truyền sự kiện/binding và nguồn state**, không tự sửa font. Nếu gameplay đưa đúng `“90”` nhưng text biến thành ô vuông, đó là lỗi **font/glyph/shaping**. Nếu nội dung đầy đủ nhưng mất chữ bên phải, đó là lỗi **layout/overflow**. Chẩn đoán theo lớp sẽ nhanh hơn việc chỉnh cùng lúc font size, code gameplay và Canvas.

## 14. Bài thực hành đối chứng

**Đề bài:** trong scene 2D hoặc 3D Unity, thiết kế một **HUD sức khỏe + tiền tệ** và một **panel nhiệm vụ có Rich Text**. Dữ liệu thử:

- HP ban đầu **100/100**, sau lần gây sát thương còn **25/100**, sau lần tiếp theo còn **0/100**.
- Số xu từ **0 → 1.250**.
- Nhiệm vụ: `“Tìm 3 mảnh chìa khóa. Thưởng: 100 xu.”`, có icon coin nếu có TMP Sprite Asset.
- Tên thử: `“Trường Nguyễn <color=red>Test</color>”` — đây là **nội dung người dùng**, không phải template Rich Text.
- Hai độ phân giải đối chứng: **1280 × 720** và **1920 × 1080**, dùng cùng reference layout.

### Phần A — font và văn bản cơ bản

1. Tạo Font Asset và fallback tiếng Việt. Hiển thị chuỗi có chữ **đ/Đ, ẵ, ậ, ỡ, ₫**.
2. Chạy `TmpGlyphCoverageProbe` trên tập ký tự kiểm thử; ghi font chính, font fallback và các ký tự chưa hỗ trợ (nếu có).
3. Tạo ba TMP labels cho HP, xu và cảnh báo; gắn `HudTextPresenter`. Lần lượt truyền `SetHealth(100,100)`, `SetHealth(25,100)` và `SetHealth(0,100)`. Quan sát cảnh báo được tô màu **chỉ bởi template do code kiểm soát**.
4. Truyền `SetCoins(1250)`. Với bản game có localization, thử format tiền phù hợp locale thay cho tiền tố hard-code của demo.

### Phần B — Rich Text và nội dung không tin cậy

5. Gán văn bản nhiệm vụ với tag `<b>`, `<color>` và, nếu đã tạo TMP Sprite Asset, `<sprite>`.
6. Tạo vùng `<link="quest-log">Xem nhật ký</link>` và thử handler `TmpQuestLinkHandler`. Xác minh click chỉ tạo yêu cầu mở panel nhiệm vụ trong hệ UI.
7. Với PlayerName, dùng `PlayerDisplayNameText` và giá trị thử chứa `<color=red>...`. Xác nhận toàn bộ chuỗi được hiển thị **như dữ liệu thuần**, không làm đổi style.

### Phần C — bố cục và hiệu năng

8. Thu hẹp panel mô tả nhiệm vụ tới khoảng một nửa chiều rộng ban đầu. Chọn chiến lược wrap/scroll/ellipsis phù hợp; không để chữ đè lên nút khác.
9. Đổi độ phân giải giữa hai ca. Kiểm tra text không bị cắt dấu, đủ contrast, button không bị nhỏ tới mức khó bấm.
10. Dùng Profiler so sánh giao diện tĩnh với giao diện bị cập nhật không cần thiết mỗi frame, rồi quay lại cập nhật theo event. Ghi **CPU frame time/UI rebuild/GC** nếu profiler cung cấp; không suy từ FPS.

**Tiêu chí đạt:** mọi chữ tiếng Việt xuất hiện đúng, tên người chơi không thi hành Rich Text, link chỉ đi qua handler, HUD hiển thị đúng dữ liệu sau cập nhật và không tràn layout ở hai độ phân giải. Các số liệu hiệu năng phải được đo từ Player hoặc Profiler thực, không tự đặt làm kết quả.

## 15. Sai lầm thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Chữ `ắ/ậ/đ` thành ô vuông | Font chính/fallback thiếu glyph hoặc atlas static không chứa character. | Kiểm tra font source, character set, fallback và bản build. |
| Dấu tiếng Việt bị cắt | Line height, margins, RectTransform, mask hoặc font metrics không đủ. | Kiểm tra bounding box, spacing, font size, mask và layout. |
| Chữ bị mờ khi thay resolution | Font atlas sampling, Canvas scale, Auto Size, material shader hoặc render scale. | Đo đúng viewport, kiểm tra SDF/font atlas và pipeline. |
| Một số chữ khác kiểu/font | Fallback glyph có metrics/weight khác. | Chọn fallback đồng bộ, kiểm tra glyph cần thiết. |
| Chữ vượt ra ngoài button | Bản dịch dài hơn, Auto Size/truncate chưa phù hợp. | Thiết kế giới hạn chiều rộng và layout theo nhiều locale. |
| HUD không cập nhật sau khi mở lại | Presenter giữ giá trị cũ hoặc chưa bind state mới. | Đồng bộ trực tiếp từ gameplay state khi OnEnable/bind. |
| Dòng text tự đổi màu ngoài ý muốn | Nội dung người dùng chứa rich-text tags. | Tắt Rich Text ở label dữ liệu không tin cậy; tách template. |
| `<sprite>` không ra icon | TMP Sprite Asset chưa gán/không chứa tên sprite hoặc material không phù hợp. | Kiểm tra Sprite Asset, tên glyph và build. |
| Click link không có phản ứng | Không có EventSystem/GraphicRaycaster/raycast target hoặc thiếu handler. | Kiểm tra input module, event camera và TMP link ID. |
| UI giật khi hội thoại dài | SetText/layout rebuild liên tục, dynamic glyph atlas hoặc nhiều TMP objects. | Giảm cập nhật, pool/virtualize list, profile Canvas/TMP. |
| UI hiển thị đúng trong Editor nhưng lỗi Player | Font/sprite asset không được đóng gói, fallback chưa load hoặc khác locale/quality. | Kiểm tra build/Addressables và Player đích. |

## 16. Tự kiểm tra kiến thức

1. `TextMeshProUGUI` và `TextMeshPro` 3D khác nhau về nơi hiển thị và tổ chức transform thế nào?
2. TMP Font Asset, glyph và atlas texture có quan hệ gì? Vì sao có Font Asset chưa chắc đã hiển thị được tiếng Việt?
3. Static Font Asset và Dynamic Font Asset khác nhau về cách cung cấp glyph và chi phí nào?
4. Vì sao một label hiển thị tên người chơi nên tắt `richText`?
5. Thẻ `<link="quest-log">` có tự mở cửa sổ nhiệm vụ không? Muốn tương tác cần điều kiện gì?
6. Khi đổi ngôn ngữ, vì sao ngoài chuỗi văn bản còn phải kiểm tra font, kích thước panel và thứ tự thành phần câu?
7. `OnEnable` gọi `Refresh` từ một giá trị presenter cũ có bảo đảm HUD đang hiển thị đúng gameplay state mới nhất không?
8. Vì sao không cần gọi `SetText` mỗi frame để hiển thị HP nếu HP chỉ đổi khi bị đánh?
9. Text của UI Image/Button trong Canvas Scaler có luôn cùng kích thước pixel vật lý trên mọi màn hình không?
10. Khi ký tự bị cắt ở cuối một khung, nên phân biệt lỗi font và lỗi bố cục như thế nào?

**Gợi ý đối chiếu:**

1. TextMeshProUGUI dùng Canvas/uGUI và RectTransform; TextMeshPro 3D hiển thị trong thế giới, chịu chiếu của camera và Transform.
2. Font Asset ánh xạ ký tự tới glyph/atlas/material; thiếu glyph tiếng Việt hoặc fallback phù hợp sẽ khiến ký tự không hiển thị đúng.
3. Static chuẩn bị tập glyph từ trước; Dynamic có thể sinh thêm glyph, đổi lại cần font source và chi phí atlas/runtime phù hợp.
4. Để ký tự giống tag trong dữ liệu người dùng không bị parser hiểu là lệnh định dạng.
5. **Không.** Cần EventSystem, GraphicRaycaster, raycast target và handler đọc TMP link ID.
6. Bản dịch có độ dài/ngữ pháp khác; font cần glyph, bố cục cần thích nghi.
7. **Không.** Phải bind/đọc lại nguồn gameplay đang có thẩm quyền sau khi mở lại UI.
8. Đổi text gây công việc xử lý/mesh/layout; update theo sự kiện giảm thao tác không cần thiết.
9. **Không.** Canvas Scaler, reference resolution và pixel density màn hình làm tỷ lệ hiển thị thay đổi.
10. Kiểm tra glyph thiếu trước; nếu glyph có nhưng bị tràn/mask/overflow thì sửa RectTransform/layout thay vì thay font vô cớ.

**Ghi nhớ:** văn bản UI là kết quả phối hợp giữa **dữ liệu gameplay, Font Asset/glyph, quy tắc Rich Text, layout và camera/Canvas**. Hãy ưu tiên TextMeshPro với font đủ ký tự tiếng Việt, dùng fallback có kiểm soát, chỉ định dạng chuỗi tin cậy, cập nhật theo sự kiện và kiểm thử độ đọc/hiệu năng ở nhiều độ phân giải trên Player của thiết bị đích.
