# Xử lý font, ký tự, độ dài văn bản và bố cục theo ngôn ngữ trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, quá trình phát triển và phát hành game bằng Unity gồm thiết kế scene, GameObject, prefab, viết C# với `MonoBehaviour`, tích hợp hình ảnh, âm thanh, vật lý, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích. Khi phát hành nhiều ngôn ngữ, một giao diện chạy đẹp ở tiếng Anh có thể xuất hiện **ô vuông thay chữ, mất dấu tiếng Việt, tràn nút, che phụ đề hoặc đảo sai thứ tự văn bản** ở một locale khác.

Đây không chỉ là lỗi dịch thuật. Cần giải quyết đồng thời **dữ liệu Unicode**, **khả năng hiển thị glyph của font**, **quy tắc định dạng theo ngôn ngữ**, **kích thước thực của câu đã dịch**, **bố cục thích ứng** và **khả năng tiếp cận**. Bài thuộc chương **Bản địa hóa và tiếp cận**, tập trung vào cách triển khai những yếu tố này trong Unity, từ TextMeshPro/uGUI đến UI Toolkit và Unity Localization.

Sau bài, bạn có thể:

1. Phân biệt **Unicode code unit, code point, grapheme cluster, glyph** và biểu diễn chuẩn hóa NFC/NFD.
2. Tạo chiến lược **TextMeshPro Font Asset, atlas, fallback chain** phù hợp các ngôn ngữ và thiết bị.
3. Sử dụng **String Tables**, locale và các chuỗi được tham số hóa trong Unity Localization mà không nối câu sai ngữ pháp.
4. Thiết kế UI chịu được **text expansion**, xuống dòng, cỡ chữ do người dùng tăng và độ dài biến động.
5. Đối chiếu thực hành giữa **uGUI/TextMeshPro** và **UI Toolkit**, không sao chép máy móc thuộc tính từ hệ này sang hệ kia.
6. Xử lý cẩn thận **ngôn ngữ từ phải sang trái (RTL), ký tự kết hợp, chữ tượng hình và hệ chữ phức tạp**.
7. Viết mã C# để **kiểm tra Unicode** và **đo kích thước nhãn đã bản địa hóa** sau khi layout cập nhật.
8. Tính toán dung lượng font atlas cơ bản, xác định tradeoff giữa font chất lượng và bộ nhớ.
9. Thiết lập bộ kiểm thử locale, thiết bị, accessibility và hiệu năng đủ để phát hiện lỗi trước khi phát hành.

**Phạm vi:** tập trung vào font, văn bản và bố cục theo ngôn ngữ. Tích hợp hệ quản lý dịch, phụ đề và input được nhắc tới khi cần, nhưng không biến bài này thành hướng dẫn toàn bộ quy trình dịch hoặc một tiêu chuẩn pháp lý về tiếp cận. API và hỗ trợ shaping/RTL có thể thay đổi theo **phiên bản Unity, TextMeshPro, UI Toolkit, package Localization và target**, vì vậy các trường hợp cần provider chuyên dụng phải được kiểm thử trên bản build thật.

## 1. Một chuỗi được dịch đi qua những lớp nào?

Khi game hiển thị nút `Play` ở menu, dữ liệu thường đi theo quy trình:

```mermaid
flowchart TD
    A["Locale hiện tại"] --> B["String Table / bản dịch"]
    B --> C["Định dạng biến, số, ngày, plural"]
    C --> D["Unicode text + rich text policy"]
    D --> E["Font asset, glyph lookup và fallback"]
    E --> F["Text shaping, line breaking, text measurement"]
    F --> G["uGUI hoặc UI Toolkit layout"]
    G --> H["Camera/canvas + device screen"]
    H --> I["Người chơi: đọc, điều khiển, tiếp cận được"]
```

Một lỗi ở lớp bất kỳ có thể giống lỗi ở lớp khác:

| Triệu chứng | Nguyên nhân thực có thể là |
| --- | --- |
| Chữ `ă` hoặc `ệ` thành ô vuông | Font atlas/fallback không có glyph hoặc ký tự kết hợp |
| Có chữ nhưng dấu lệch | Shaping/mark positioning hoặc font không phù hợp |
| Nút bị tràn | Dịch dài hơn, layout width cố định hoặc cỡ chữ lớn |
| Chữ bị cắt mặc dù container rộng | Overflow/mask, auto-sizing, padding, anchor hoặc layout rebuild |
| Câu ở ngôn ngữ RTL lộn xộn | BiDi/shaping chưa được xử lý đúng, trộn số/Latin |
| Phụ đề quá nhỏ | Cỡ chữ cố định theo pixel, không hỗ trợ user text scale |
| Đổi ngôn ngữ mà text không cập nhật | Không bind string table/không subscribe locale changes |
| Cứ chuyển locale là frame giật | Dynamic font atlas tạo glyph, đổi layout nhiều lần, asset load |

**Chẩn đoán theo lớp** giúp tránh sửa font khi lỗi nằm ở layout, hoặc giảm chữ khi thực ra cần fallback và khả năng xuống dòng.

## 2. Unicode: code unit, code point và ký tự người dùng nhìn thấy

Trong C#, `string` lưu text theo các **UTF-16 code units**. Vì vậy `string.Length` trả số code units, **không phải số chữ mà người dùng nhìn thấy**.

### Bốn khái niệm khác nhau

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Code unit** | Một đơn vị mã hóa UTF-16 16-bit trong `string` | Một emoji ngoài BMP thường chiếm 2 code units |
| **Code point / Unicode scalar** | Giá trị Unicode, được mã hóa bằng 1–2 UTF-16 code units (trừ surrogate không hợp lệ) | `U+1F600` cho 😀 |
| **Grapheme cluster** | Nhóm code points được người đọc cảm nhận như một đơn vị ký tự | Chữ `e` và dấu kết hợp acute có thể hiển thị như `é` |
| **Glyph** | Hình dạng do font và shaping engine chọn để vẽ | Một ligature có thể biểu diễn nhiều ký tự, hoặc một ký tự cần nhiều dấu/glyph |

Không dùng `text.Length` để:

- Giới hạn số chữ hiển thị trong tên người chơi mà chưa định nghĩa rõ giới hạn.
- Tính pixel width, số dòng hoặc thời gian phụ đề.
- Quyết định cắt câu theo một số vị trí cố định.
- Đếm số “ký tự” của emoji, chữ có dấu, chữ viết kết hợp.

### Ví dụ tiếng Việt có hai dạng Unicode

```text
Dạng dựng sẵn (precomposed):  é      U+00E9
Dạng kết hợp (decomposed):    e +  ́  U+0065 U+0301
Hiển thị mong muốn:          é      é
```

Hai chuỗi có thể **trông giống nhau**, nhưng số code points/code units và dữ liệu so sánh dạng thô khác nhau. Tiếng Việt có nhiều dấu thanh và dấu phụ, vì thế font cần **glyph coverage lẫn hỗ trợ đặt dấu**.

**NFC (Normalization Form C)** thường giúp đưa những tổ hợp có thể ghép về biểu diễn chuẩn hóa dựng sẵn; **NFD** phân tách theo dạng chuẩn hóa. Không phải mọi tổ hợp đều tạo thành một code point duy nhất, và việc normalize không thay thế text shaping.

### Khi nào nên chuẩn hóa?

- Có thể chuẩn hóa **dữ liệu text hiển thị** hoặc nguồn dịch khi quy trình nội dung quy định nhất quán.
- Có thể dùng normalization trước khi kiểm tra tương đương **theo quy tắc cụ thể**.
- **Không** tự đổi tất cả keys, hashes, tên asset, protocol IDs hoặc token mà hệ khác đã định nghĩa so sánh byte-for-byte.
- Không dùng normalization để xóa dấu tiếng Việt hay thay thế việc kiểm tra glyph.
- Đừng nghĩ NFC giải quyết BiDi, chữ Ả Rập, emoji ZWJ hoặc line breaking tiếng Nhật.

## 3. Mã C# nhỏ: kiểm tra Unicode trước khi đổ lỗi cho font

Ví dụ sau là tiện ích chẩn đoán thuần C#: kiểm tra **surrogate pair không hợp lệ**, đếm UTF-16 code units và số **text elements** theo `StringInfo` của runtime.

Tạo `UnicodeTextDiagnostics.cs`:

```csharp
using System;
using System.Globalization;
using System.Text;
using UnityEngine;

public static class UnicodeTextDiagnostics
{
    public static bool ContainsInvalidSurrogates(string value)
    {
        if (value == null)
            return false;

        for (int i = 0; i < value.Length; i++)
        {
            char c = value[i];

            if (char.IsHighSurrogate(c))
            {
                if (i + 1 >= value.Length ||
                    !char.IsLowSurrogate(value[i + 1]))
                    return true;

                i++; // Bỏ qua low surrogate đã ghép.
            }
            else if (char.IsLowSurrogate(c))
            {
                return true;
            }
        }

        return false;
    }

    public static void PrintSummary(
        string label, string value)
    {
        value = value ?? string.Empty;

        bool invalid = ContainsInvalidSurrogates(value);

        int elements = 0;
        TextElementEnumerator enumerator =
            StringInfo.GetTextElementEnumerator(value);

        while (enumerator.MoveNext())
            elements++;

        string normalized = invalid
            ? "(invalid UTF-16)"
            : value.Normalize(NormalizationForm.FormC);

        Debug.Log(
            "[LOC-QA] " + label +
            " UTF16Units=" + value.Length +
            " TextElements=" + elements +
            " InvalidSurrogates=" + invalid +
            " AlreadyNFC=" + (!invalid &&
                               string.Equals(
                                   normalized, value,
                                   StringComparison.Ordinal)));
    }
}
```

Thử gọi trong scene QA từ main thread:

```csharp
UnicodeTextDiagnostics.PrintSummary(
    "Vietnamese", "Tiếng Việt");

UnicodeTextDiagnostics.PrintSummary(
    "Combining", "e\u0301");

UnicodeTextDiagnostics.PrintSummary(
    "Emoji", "\U0001F600");
```

**Không dùng số `TextElements` như thước đo tuyệt đối của grapheme hiện đại trên mọi Unity/.NET runtime.** `StringInfo` có thể nhận diện các tổ hợp khác nhau theo phiên bản Unicode/runtime, đặc biệt với emoji ZWJ mới. Đây là công cụ chẩn đoán hữu ích, **không phải** engine segmentation quốc tế hóa đầy đủ. Với bài toán nhập văn bản phức tạp, cần thư viện/engine hỗ trợ **Unicode extended grapheme clusters** phù hợp phiên bản và platform.

Ví dụ log chỉ ghi thống kê và **nhãn thử nghiệm**, không in toàn bộ tên người chơi, chat hay dữ liệu cá nhân.

## 4. Từ Unicode sang glyph: font có hỗ trợ chưa?

Unicode cho biết **ký tự là gì**, còn font quyết định **hình dạng có thể vẽ**. Font asset không có glyph thì UI có thể hiển thị ô vuông, ký tự thay thế hoặc rỗng, dù chuỗi Unicode hoàn toàn hợp lệ.

### Đường tìm glyph trong TextMeshPro

```text
Chuỗi Unicode
     │
     ▼
TMP_FontAsset chính
     │ thiếu glyph
     ▼
Fallback font assets theo cấu hình
     │ vẫn thiếu
     ▼
Các fallback cấp project / cơ chế thay thế
     │
     ▼
Glyph thay thế, ô vuông hoặc không hiển thị
```

Đây là sơ đồ khái niệm. Chi tiết **lookup order**, font asset variants, sprites, missing glyph character và fallback settings phụ thuộc TextMeshPro/TextCore version. Phải kiểm tra chuỗi fallback **đúng thứ tự được Unity sử dụng** thay vì tự suy từ hình trong Inspector.

### Các lỗi font phổ biến

| Hiện tượng | Nguyên nhân có thể | Biện pháp |
| --- | --- | --- |
| Đầy đủ ASCII nhưng mất `đ, ắ, ệ` | Font atlas chỉ chứa Basic Latin | Thêm glyph phù hợp hoặc font fallback tiếng Việt |
| Có glyph nhưng dấu nằm sai | Font chất lượng kém hoặc thiếu mark positioning | Dùng font có hỗ trợ script, kiểm thử renderer/shaping |
| Chữ Hán/kanji thành ô vuông | CJK glyph set rất lớn, thiếu fallback | Chia font theo locale và chiến lược atlas phù hợp |
| Emoji hiện đen trắng hoặc không hiện | Font/sprite/color glyph support khác target | Dùng font/sprite asset được hỗ trợ, fallback nội dung |
| Dấu cách/câu trông bất thường | Metrics, kerning, font switching giữa glyph | Tối ưu thứ tự fallback, dùng family nhất quán |
| Chữ bị cắt khi đổi font | Ascender/descender khác, padding/layout thấp | Đo lại preferred size và line height |
| Nhảy layout lần đầu gặp ký tự | Dynamic atlas thêm glyph, metrics/asset load | Warm-up hoặc preload font/glyph theo policy |

**Một font có đủ code points chưa chắc hiển thị đẹp mọi hệ chữ.** Với Arabic, Indic scripts hoặc tổ hợp marks phức tạp, còn phụ thuộc **shaping engine**, font features và khả năng của text component/version.

## 5. TextMeshPro Font Asset, SDF và atlas

Trong nhiều dự án uGUI của Unity, **TextMeshPro (TMP)** là lựa chọn thực tế để render UI text. TMP thường dùng font asset dựa trên **signed distance field (SDF)**: đưa hình dạng glyph vào atlas texture và dùng shader để hiển thị sắc nét khi scale trong phạm vi phù hợp.

### Font asset không phải chỉ là file TTF/OTF

Một TMP font asset có thể chứa:

- **Character table:** ánh xạ Unicode characters sang glyphs.
- **Glyph table:** thông tin glyph, metrics/atlas rectangles.
- **Atlas texture(s):** hình ảnh distance field của glyphs.
- **Font material/shader settings:** face/outline/underlay và các thông số hiển thị.
- **Fallback references:** chỉ tới font assets khác khi glyph thiếu.
- **Population mode:** dữ liệu glyph cố định hoặc được bổ sung động tùy workflow.
- **Nguồn font và thông tin tạo atlas** theo cấu hình version.

### Static vs Dynamic Atlas

| Chế độ/chiến lược | Phù hợp | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Static font atlas** | Bộ ký tự đã biết, UI cố định | Dễ tái lập, không phát sinh glyph mới lúc chạy | Quên glyph là thiếu ngay trong bản build |
| **Dynamic font atlas** | Ngôn ngữ có tập glyph khó xác định, user-generated content | Có thể thêm glyph khi cần nếu font nguồn/setting cho phép | Thêm atlas/bộ nhớ runtime, spike lần đầu, thiếu source font |
| **Multi-atlas** | Tập glyph nhiều hơn một atlas | Mở rộng coverage theo policy | Tăng texture/material/draw state, memory |
| **Fallback per locale** | Ngôn ngữ có script riêng | Không đóng gói một atlas khổng lồ cho mọi scene | Thêm dependency và yêu cầu load/unload đúng vòng đời |

Trong TMP Font Asset Creator và Inspector, tên tùy chọn có thể khác theo TextMeshPro version. Đừng bật dynamic chỉ vì dễ: cần kiểm soát font nguồn, **license**, bộ nhớ và **runtime build có thể lấy glyph được hay không**.

### Các bước tạo font asset cho game nhiều locale

1. Liệt kê **ngôn ngữ và tập ký tự** dùng trong String Tables, subtitles, UI và user-generated text.
2. Chọn font có hỗ trợ script, dấu, trọng lượng chữ và chất lượng hiển thị theo target.
3. Tạo TMP Font Asset từ nguồn font hợp lệ với quyền nhúng/phân phối.
4. Xác định atlas resolution, padding, SDF quality và population mode.
5. Tạo hoặc cấu hình fallback cho **Vietnamese, Cyrillic, Greek, CJK, Arabic...** theo yêu cầu thực tế của sản phẩm.
6. Test ký tự có dấu, dấu câu, số, emoji, ký hiệu tiền tệ và tên riêng.
7. Chỉ bật multi-atlas/dynamic khi ngân sách và runtime policy cho phép.
8. Build và test trên target; kiểm tra glyph có hiện dù asset/source font không nằm trong Editor.
9. Chụp Profiler để biết atlas và bản sao asset nào đang resident.
10. Khi thay font, so lại chiều cao dòng, baseline, button width và accessibility minimum size.

## 6. Tính toán bộ nhớ font atlas và đánh đổi hiệu năng

Giả sử một atlas có kích thước **1024 × 1024 pixel**, lưu **1 byte/pixel** theo một format một kênh phù hợp (giả thiết minh họa).

\[
M=1024\times1024\times1
=1\,048\,576\text{ byte}
=1\text{ MiB}
\]

Nếu một font cần **4 atlas** như vậy:

\[
M_\text{4 atlases}=4\times1=4\text{ MiB}
\]

Một atlas **2048 × 2048** cùng format 1 byte/pixel:

\[
2048\times2048=4\,194\,304\text{ byte}=4\text{ MiB}
\]

Đổi atlas resolution **gấp đôi mỗi chiều** làm diện tích/pixel memory **gấp 4**, nếu format không thay đổi.

### Tại sao đây chỉ là số cơ sở?

- Một số SDF/color glyph configurations dùng định dạng khác một byte/pixel.
- Texture format compression, mipmaps, alignment và GPU/driver allocation có thể làm khác footprint.
- Font asset còn có metadata, glyph/character tables và CPU/native objects.
- Fallback/multi-atlas có thể được load đồng thời hoặc theo nhu cầu.
- Có thể tồn tại atlas texture/material instances khác do cùng font được dùng với nhiều shader configurations.

**Đừng cộng các con số tùy tiện thành “tổng RAM của font”**. Dùng Memory Profiler và build thật để đo resident assets, đồng thời kiểm tra texture memory và frame spikes khi thêm glyph.

### Tradeoff theo ngôn ngữ

Một UI dùng Latin + Vietnamese có thể tạo tập glyph tương đối nhỏ và dễ kiểm soát. Một game hỗ trợ **tiếng Nhật, tiếng Trung, tiếng Hàn** hoặc chat do người dùng nhập có tập glyph tiềm năng lớn hơn nhiều. Khi đó:

- Có thể chia atlas theo script và **chỉ load các font assets cần cho locale**.
- Có thể dùng dynamic population với giới hạn chất lượng/bộ nhớ đã được profile.
- Có thể kết hợp static glyphs cho UI cố định và dynamic fallbacks cho nội dung phát sinh.
- Cần test những câu chứa glyph ít gặp, không chỉ menu chính và ký tự phổ biến.

## 7. Unity Localization: String Tables thay vì hardcode chuỗi

Với Unity Localization package, một workflow thường dùng:

- **Locale**: ngôn ngữ/vùng được chọn.
- **String Table Collection**: nhóm chuỗi có cùng ý nghĩa, nhiều bản dịch theo locale.
- **Key**: định danh ổn định cho một chuỗi, ví dụ `menu.start`.
- **LocalizedString**: tham chiếu tới entry trong String Table.
- **LocalizedStringEvent** hoặc cách bind tương ứng: cập nhật text khi locale/data thay đổi.
- **Smart Strings**: định dạng biến, giá trị, plural/select khi cần theo quy tắc localization.

Tên menu và thành phần UI tích hợp có thể đổi theo phiên bản package; cần dùng documentation/inspector đúng version.

### Ví dụ dữ liệu

| Key | vi | en | de |
| --- | --- | --- | --- |
| `menu.start` | Bắt đầu | Start | Spiel starten |
| `menu.settings` | Cài đặt | Settings | Einstellungen |
| `menu.exit` | Thoát | Exit | Beenden |
| `hud.health` | Máu | Health | Gesundheit |
| `dialog.confirm` | Bạn muốn tiếp tục? | Do you want to continue? | Möchtest du fortfahren? |

Các câu là ví dụ giáo dục, không phải bản dịch được kiểm định bởi dịch giả. **Key không nên đổi khi sửa nội dung dịch**, để prefab/UI references không gãy.

### Quy trình trong Editor

1. Cài/kiểm tra Unity Localization package phù hợp Editor.
2. Tạo các **Locale assets** cần hỗ trợ, ví dụ `vi`, `en`, `de`.
3. Tạo **String Table Collection** cho UI/Gameplay/Subtitle theo cấu trúc phù hợp.
4. Nhập bản dịch, giữ key ổn định và **tránh cùng một key cho hai ngữ cảnh ngữ nghĩa khác nhau**.
5. Bind các đối tượng TMP/UI Toolkit với các localized entries qua workflow hỗ trợ.
6. Khi user đổi locale, UI cập nhật **không phụ thuộc hardcoded if/switch trong mỗi MonoBehaviour**.
7. Xác minh cả **fallback locale** khi bản dịch thiếu: fallback phải được định nghĩa rõ, không ngầm để chuỗi trống ở UI quan trọng.
8. Kiểm tra localization tables/asset dependencies được đóng gói đúng Player build/Addressables policy nếu được sử dụng.

### Tránh “dịch bằng cách nối từ”

Sai về mặt thiết kế:

```csharp
// Không dùng cách này cho câu đa ngôn ngữ.
label.text = "You have " + count + " items.";
```

Một câu có số lượng, giới tính ngữ pháp hoặc dạng từ thay đổi theo locale. Ngay cả hai câu cùng ý nghĩa có thể đảo thứ tự thành phần. Nên lưu **cả câu mẫu trong String Table**, dùng tham số/smart formatting phù hợp.

**Không tự viết plural bằng `count == 1` cho mọi locale.** Một số ngôn ngữ có nhiều dạng số đếm hoặc quy tắc khác. Dùng quy tắc localization và kiểm thử các giá trị biên; số hiển thị cũng cần định dạng theo locale.

## 8. Giá trị biến động, số, ngày giờ và placeholder

Một chuỗi UI hiếm khi cố định hoàn toàn. Ví dụ:

- Số lượng đạn/coin.
- Tên nhân vật.
- Thời gian còn lại.
- Phần trăm hoàn thành.
- Nội dung nhiệm vụ có danh từ thay đổi.
- Phụ đề có tên người nói.

### Vì sao placeholder cần metadata?

Một string như “{0} đã nhặt {1}” không cho dịch giả biết `{0}` là tên player hay loại vật phẩm. Nên đặt tên tham số có nghĩa, cung cấp **context comment**, screenshot/usage notes và type/expected range. Ví dụ `playerName`, `itemDisplayName`, `itemCount`.

**Không dịch tên key hay tên tham số** nếu code dựa vào chúng; nhưng dịch **ngữ cảnh và câu bao quanh**.

### Số và tiền tệ

Số `1234.5` có thể được trình bày khác giữa các vùng; không hardcode một dấu phân cách nếu dữ liệu có tính quốc tế hóa. Kiểu dữ liệu số/timestamp nên giữ **định dạng có cấu trúc**, rồi format tại tầng hiển thị bằng locale rules.

- Một chuỗi hiển thị được bản địa hóa **không phải dữ liệu để parse ngược** thành số gameplay.
- Giá trị server/network nên gửi bằng kiểu dữ liệu có cấu trúc, không gửi chuỗi đã chèn dấu nhóm nghìn như `"1.234,5"` rồi coi là float thống nhất.
- Thời gian được lưu theo mốc/timestamp thích hợp; định dạng ngày, giờ và múi giờ là quyết định presentation riêng.
- Đơn vị đo, nhiệt độ và tiền tệ có thể đòi chuyển đổi/nhãn theo locale, ngoài phạm vi font thuần.

### Rich text từ nguồn không tin cậy

TMP có rich-text tags; hiển thị nội dung người chơi nhập vào một TMP field bật rich-text có thể làm thay đổi style/size hoặc chèn markup ngoài ý muốn. Với text không tin cậy:

1. Quyết định có cho phép rich text hay không.
2. Escape/sanitize các ký hiệu markup theo renderer hoặc **tắt rich text cho trường nhập** khi phù hợp.
3. Hạn chế số text elements/bytes theo giao thức và kiểm tra Unicode validity.
4. Không đưa dữ liệu tên người chơi vào tên font/asset key hay expression parser mà chưa validate.
5. Không dùng localized formatting như đường thực thi code tùy ý.

## 9. Độ dài sau dịch: text expansion và thiết kế màn hình

Một câu tiếng Anh ngắn có thể dài hơn đáng kể khi dịch sang tiếng Đức, tiếng Việt hoặc ngôn ngữ khác. Ngược lại, một câu CJK có thể chiếm ít ký tự hơn nhưng glyph rộng, quy tắc xuống dòng khác. **Số ký tự không bằng số pixel**.

Ví dụ:

| Ý nghĩa | en | de | vi |
| --- | --- | --- | --- |
| Bắt đầu | Start | Spiel starten | Bắt đầu |
| Cài đặt | Settings | Einstellungen | Cài đặt |
| Hủy thao tác | Cancel | Abbrechen | Hủy |
| Tiếp tục | Continue | Fortsetzen | Tiếp tục |

### Không dùng tỷ lệ chiều dài làm thước đo cứng

Nếu một label tiếng Anh dài **80 px**, kế hoạch UI có thể dành **35% headroom**:

\[
W_\text{plan}=80\times(1+0{,}35)=108\text{ px}
\]

Đây là **ước lượng ngân sách thiết kế**, không phải bảo đảm mọi bản dịch sẽ vừa 108 px. Chữ Đức rất dài, font metrics, cỡ chữ, bold hoặc đường Unicode phức tạp vẫn có thể làm tràn.

### Ba phương án ứng xử

1. **Co giãn container:** nếu bố cục cho phép, button/card mở rộng theo nội dung.
2. **Cho xuống dòng có chủ đích:** nhãn nhiều dòng với min/max height và spacing.
3. **Dùng bản dịch ngắn hợp lệ:** để dịch giả tạo biến thể phù hợp ngữ cảnh, không tự cắt chữ tùy tiện.

**Tự động giảm font size là phương án cuối cùng có giới hạn.** Shrink-to-fit có thể khiến một locale khó đọc hơn locale khác và làm mất khả năng tiếp cận. Nên có **minimum readable size**, thiết kế overflow strategy và test font scaling.

### Thử nghiệm pseudo-localization

Dùng chuỗi giả lập dài thêm, ví dụ bao quanh bằng ký hiệu, mở rộng nguyên âm hoặc thay thế ký tự với dấu để kiểm tra độ bền bố cục. Nhưng pseudo-localization:

- Không mô phỏng đầy đủ BiDi/Arabic shaping.
- Không đảm bảo tập glyph CJK/emoji.
- Không thay bản dịch thật hoặc test với người đọc ngôn ngữ đó.
- Phải bảo toàn **placeholder, rich-text tags và markup hợp lệ**; không thêm ký tự phá format.
- Nên là **locale QA** hoặc test fixture, không được đưa lên production ngoài ý định.

## 10. uGUI/TextMeshPro: anchors, layout groups và kích thước văn bản

Trong hệ **Canvas/uGUI**, text có thể nằm dưới `RectTransform` và tham gia `HorizontalLayoutGroup`, `VerticalLayoutGroup`, `GridLayoutGroup`, `LayoutElement` hoặc `ContentSizeFitter`. Bố cục tốt không phụ thuộc một nhãn cố định có chiều rộng đúng cho một ngôn ngữ.

### Cấu hình gợi ý cho nút đa ngôn ngữ

```text
StartButton (Button + Image)
├── LayoutElement (minWidth/minHeight nếu cần)
└── Label (TextMeshProUGUI)
    └── RectTransform: anchors stretch, padding qua parent
```

Giá trị minh họa:

- Min hit target theo yêu cầu trải nghiệm/thiết bị, không chỉ theo chữ.
- Padding hai bên đủ cho chữ và trạng thái focus.
- Parent layout chịu trách nhiệm sắp nút nếu nhiều nút.
- Text wrap phù hợp hoặc có variant short-label được dịch.
- Không đặt nhiều component cùng cố điều khiển kích thước RectTransform trái ngược nhau.

### `ContentSizeFitter` và Layout Group

Một lỗi phổ biến là đặt `ContentSizeFitter` để object tự tăng kích thước, đồng thời để một `LayoutGroup` khác cũng quyết định kích thước của chính object đó. Điều này có thể tạo **layout cycle, rebuild liên tục hoặc kích thước không ổn định**.

Nguyên tắc: **mỗi chiều rộng/cao có một owner rõ**. Ví dụ parent Layout Group quản lý size con; con `TextMeshProUGUI` báo preferred size qua layout interface, còn `LayoutElement` đặt minimum/preferred constraints nếu cần.

Không phải mọi tổ hợp ContentSizeFitter/LayoutGroup đều sai, nhưng cần hiểu **ai điều khiển kích thước của ai** và tránh lặp đệ quy.

### Tránh làm nút không thể bấm

Một nút có text dài vẫn cần vùng nhấn đủ lớn; nếu chỉ text được scale rất nhỏ hoặc overflow mask che mất phần quan trọng, UX sai. Kiểm tra:

- Nhãn có còn đọc đủ nghĩa không?
- Tương phản và trạng thái focus/disabled có rõ không?
- Các nút có đè nhau hoặc tràn safe area không?
- Navigation bằng keyboard/gamepad có vẫn tới được nút không?
- Khi font scale tăng, các nút có thể cuộn hoặc chuyển sang bố cục dọc không?

## 11. C# lab: đo text đã localized sau khi layout cập nhật

Ví dụ kết hợp **Unity Localization + TextMeshPro + uGUI**. Nó dùng `LocalizedString.StringChanged` để nhận bản dịch mới, đánh dấu layout cần rebuild, đợi một lần cập nhật layout rồi đo **preferred height** và diện tích `RectTransform` hiện tại. Đây là **công cụ QA**, không phải hệ tự động chỉnh kích thước phù hợp mọi UI.

Tạo `LocalizedTextLayoutAudit.cs` trong project **có Unity Localization và TextMeshPro**:

```csharp
using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.UI;

public sealed class LocalizedTextLayoutAudit : MonoBehaviour
{
    [SerializeField]
    private LocalizedString localizedString;

    [SerializeField]
    private TextMeshProUGUI label;

    [SerializeField, Min(0f)]
    private float tolerancePixels = 1f;

    private Coroutine pendingAudit;

    private void OnEnable()
    {
        if (localizedString == null || label == null)
        {
            Debug.LogWarning(
                "[LOC-QA] Missing string or TMP label.",
                this);
            return;
        }

        // Unity Localization phát giá trị mới khi
        // locale/string-table arguments thay đổi.
        localizedString.StringChanged += OnStringChanged;
    }

    private void OnDisable()
    {
        if (localizedString != null)
            localizedString.StringChanged -= OnStringChanged;

        if (pendingAudit != null)
        {
            StopCoroutine(pendingAudit);
            pendingAudit = null;
        }
    }

    private void OnStringChanged(string translated)
    {
        if (label == null)
            return;

        label.text = translated ?? string.Empty;

        // Đánh dấu giao diện cần bố trí lại.
        LayoutRebuilder.MarkLayoutForRebuild(
            label.rectTransform);

        if (pendingAudit != null)
            StopCoroutine(pendingAudit);

        pendingAudit = StartCoroutine(
            AuditAfterLayout());
    }

    private IEnumerator AuditAfterLayout()
    {
        // Đợi cuối frame để UI layout có cơ hội xử lý.
        yield return new WaitForEndOfFrame();
        pendingAudit = null;

#if UNITY_EDITOR || DEVELOPMENT_BUILD
        if (!isActiveAndEnabled || label == null)
            yield break;

        label.ForceMeshUpdate();

        Rect rect = label.rectTransform.rect;

        float width = Mathf.Max(1f, rect.width);

        // Ước lượng height cần để hiển thị text
        // tại bề rộng hiện có (theo TMP settings).
        Vector2 preferred = label.GetPreferredValues(
            label.text, width, Mathf.Infinity);

        bool potentialVerticalOverflow =
            rect.height > 0f &&
            preferred.y > rect.height + tolerancePixels;

        Debug.Log(
            "[LOC-QA] " + gameObject.name +
            " ActualSize=" + rect.width.ToString("F1") +
            "x" + rect.height.ToString("F1") +
            " PreferredHeight=" +
            preferred.y.ToString("F1") +
            " PossibleOverflow=" +
            potentialVerticalOverflow,
            this);
#endif
    }
}
```

### Thực hành

1. Tạo String Table Collection có các key `menu.start`, `dialog.confirm` và một vài câu dài.
2. Tạo một Button với `TextMeshProUGUI`, parent layout cho phép co giãn.
3. Gắn `LocalizedTextLayoutAudit` vào GameObject; kéo `LocalizedString` reference và nhãn TMP vào Inspector.
4. Chuyển qua `vi`, `en`, `de`, và một locale có chuỗi dài hơn 40–60% trong môi trường QA.
5. Theo dõi dòng `ActualSize` và `PreferredHeight`; thử các cỡ font, độ phân giải và Canvas Scaler.
6. Nếu phát hiện overflow, **chỉnh bố cục/height policy**; đừng chỉ sửa code để bỏ warning.
7. Kiểm tra lần nữa **trên thiết bị đích**, nơi font render và safe area có thể khác.

### Những giới hạn của phép đo

- `GetPreferredValues` là **ước lượng kích thước của TMP theo setting hiện tại**; chưa phát hiện mọi trường hợp **Mask/RectMask2D**, chữ nằm ngoài parent, scroll clipping, custom layout hoặc đoạn rich-text phức tạp.
- Các loại overflow như Ellipsis/Truncate có thể làm text trông vừa dù **nội dung đã bị mất**. Cần kiểm tra hiển thị và accessibility bằng mắt/người dùng.
- Nếu text không cho wrap, overflow có thể xảy ra **theo chiều ngang**, dù phép kiểm tra ở đây chú trọng chiều cao.
- `WaitForEndOfFrame` là cơ chế QA để chờ layout tương đối ổn định, **không phải bảo đảm mọi async asset/font load hoặc mọi layout animation đã hoàn tất**. Với async UI, có thể cần lặp phép đo tại điểm xác nhận stable.
- Unity Localization sẽ tra cứu bảng theo workflow package đang dùng; nếu bảng/locale chưa sẵn sàng, callback có thể đến sau. Không suy đó là lỗi UI.
- Không đặt log đo này vào `Update` trên bản production; chỉ log sau một lần đổi text/locale trong môi trường QA.
- `LocalizedString` là tham chiếu dữ liệu localization; đừng tự cập nhật `label.text` từ nhiều script không có owner rõ.

## 12. Bố cục phải chịu được đổi locale ở runtime

Một màn hình có thể được tạo khi `en` active rồi người dùng đổi sang `vi` hoặc `de` ngay tại menu. Khi đó text có thể đổi giữa frame, layout và font asset có thể load bất đồng bộ.

### Thứ tự hợp lý

```text
Người dùng chọn ngôn ngữ
     │
     ▼
Localization system đổi SelectedLocale
     │
     ▼
String Tables trả text mới
     │
     ▼
Components nhận string changed
     │
     ▼
Font/fallback + text geometry tính lại
     │
     ▼
Layout Groups/UITK Flex layout cập nhật
     │
     ▼
UI sẵn sàng tương tác
```

Không cần bắt người chơi **khởi động lại game** chỉ để text đổi nếu pipeline hỗ trợ runtime locale switching, nhưng các thay đổi asset/font nặng vẫn có thể cần UX loading. Một màn hình nên:

- Có **một nguồn sở hữu locale** cho toàn bộ UI.
- Tránh mỗi component tự polling locale trong `Update`.
- Không giữ text “cũ” trong tooltip/hotkey labels do thiếu event subscription.
- Dùng fallback nếu bản dịch của một key thiếu theo chính sách.
- Làm layout rebuild theo **sự kiện đổi text**, không gọi `Canvas.ForceUpdateCanvases` mỗi frame.
- Tránh thay đổi locale nửa chừng giữa một thao tác nhạy cảm nếu logic game phụ thuộc dữ liệu không phải presentation.

### Race khi đổi locale nhanh

Nếu người dùng chuyển `en → de → vi` liên tiếp, việc tải bảng/font có thể bất đồng bộ. Các callback của request cũ **không được ghi đè UI của locale mới**. Khi tự làm hệ load, gắn **request generation** hoặc giữ cơ chế quản lý của Unity Localization thay vì tùy tiện xử lý các request không liên kết.

Dữ liệu gameplay nên lưu **key/ID**, không lưu mỗi chuỗi đã localized. Như vậy đổi locale không làm mất ý nghĩa mục tiêu, quest hoặc item.

## 13. UI Toolkit: chữ và flex layout khác uGUI

**UI Toolkit** dùng `VisualElement`, `Label`, `Button` và layout dựa trên **flexbox**. Nó không dùng `RectTransform` hoặc `LayoutGroup` của uGUI. Một `TextMeshProUGUI` component trong Canvas không thể được kéo trực tiếp vào UI Toolkit hierarchy như một `Label`.

### Các quyết định thiết kế

| Yêu cầu | uGUI/TMP | UI Toolkit |
| --- | --- | --- |
| Text component | `TextMeshProUGUI` | `Label`/text element tương ứng |
| Layout | Anchors, Layout Group, LayoutElement, ContentSizeFitter | Flex layout, style width/min/max, wrapping |
| Font setup | TMP Font Asset, material, fallback | Font/text settings theo UITK/TextCore version và project |
| Overflow | TMP overflow mode + masks/layout | Style overflow, wrap và container constraints |
| Change locale | LocalizedString, Localize String Event, custom bind | Localization binding hỗ trợ hoặc update text của element theo event |
| Responsive | Canvas Scaler, anchors, safe area | Panel scaling, USS responsive styles và layout constraints |
| Debug | RectTransform/Inspector, UI Profiler | UI Toolkit Debugger/layout inspection theo version |

**Font và text pipeline của UI Toolkit thay đổi theo phiên bản Unity**; không giả định mọi TMP font asset/material setting dùng trong uGUI được UITK dùng y hệt. Cần kiểm tra Text Settings, fallback và font-definition workflow của đúng Editor.

### Mẫu USS tư duy

```css
/* Ví dụ style UI Toolkit: có thể cần điều chỉnh
   theo phiên bản và hierarchy của dự án. */

.locale-button {
    min-width: 160px;
    min-height: 48px;
    max-width: 100%;
    padding-left: 14px;
    padding-right: 14px;
    flex-shrink: 1;
}

.locale-button__label {
    white-space: normal;
    flex-shrink: 1;
}
```

Những rule này thể hiện chủ đích **cho text có cơ hội wrap trong container**. Tuy nhiên, nếu parent bị width fixed quá nhỏ hoặc overflow hidden, label vẫn có thể bị cắt; phải xem **computed layout và hierarchy thật** bằng UI Toolkit Debugger.

### Một cách kiểm tra UITK

1. Tạo `UIDocument` với `Label` và `Button`, dùng localized string theo workflow project.
2. Đổi locale lúc runtime; xác nhận `text` được cập nhật.
3. Kiểm tra computed size của label/button trong Debugger khi tăng text scale.
4. Chạy trên các tỉ lệ màn hình; thử ngôn ngữ dài, RTL và CJK.
5. Không thay bằng TMP/uGUI component nếu dự án đang dùng UITK và không có cầu nối rõ ràng.
6. Nếu UI hỗn hợp uGUI + UITK, viết một **locale service** chung nhưng áp layout rules **riêng cho từng hệ**.

## 14. RTL, BiDi và những hệ chữ cần shaping

**Right-to-left (RTL)** thường gặp với Arabic/Hebrew. Ngoài hướng dòng, text còn có **bidirectional text (BiDi)** khi trộn số, Latin, tên riêng, URL hoặc code. Arabic còn có chữ nối/biến hình theo vị trí; nhiều script khác có ligature hoặc dấu kết hợp.

### Không làm theo những “mẹo sửa” nguy hiểm

- Không đảo thứ tự ký tự của cả chuỗi bằng `Reverse()`.
- Không coi `TextAlignment.Right` tương đương xử lý RTL/BiDi đầy đủ.
- Không giả định lựa chọn một font có Arabic glyph sẽ tự giải quyết shaping.
- Không ghép chuỗi tên Latin với câu RTL mà bỏ qua isolation/Unicode direction control hợp lý.
- Không hardcode icon back arrow luôn bên trái/luôn bên phải mà không xét UX/locale.

### Quy trình kiểm chứng RTL

1. Chọn một bản dịch thực bằng Arabic hoặc Hebrew và font có hỗ trợ script.
2. Kiểm tra khả năng **BiDi và shaping thực tế của text renderer/version**; khi không được hỗ trợ đầy đủ, cân nhắc giải pháp shaping/rendering được kiểm chứng cho Unity target.
3. Test câu có chữ RTL + số + dấu ngoặc + tên Latin.
4. Đánh giá layout direction của các phần UI, thứ tự icon/navigation và vị trí nút back/next.
5. Kiểm tra nhập văn bản/selection/caret nếu game có chat hoặc form.
6. Test line wrapping, số tiền, timer, subtitles và dynamic placeholders.
7. Kiểm tra trên device, không chỉ screenshot tĩnh trong Editor.

**Lật toàn bộ Canvas theo trục X không phải chiến lược bản địa hóa RTL.** Nó có thể đảo hình ảnh, icon, chuyển động và thứ tự input không mong muốn. Layout mirroring cần chính sách theo component và nội dung.

### CJK: quy tắc xuống dòng và glyph size

Tiếng Trung/Nhật/Hàn thường có glyph rộng, nhiều ký tự, cách xuống dòng khác với tiếng Anh; một số dấu câu **không nên nằm đầu/cuối dòng** theo quy tắc kiểu chữ. Cần kiểm tra:

- Line breaking và punctuation rules.
- Font atlas/fallback coverage với glyph ít gặp.
- Vertical text hoặc ruby annotation nếu game thật sự cần (không tự cho là có sẵn trong TMP/UITK).
- Khả năng hiện tên riêng, ký tự mở rộng và số.
- Các font family có ascender/descender khác gây thay đổi line height.

**Không dùng một chuỗi “こんにちは” duy nhất để tuyên bố đã kiểm tra toàn bộ tiếng Nhật**. Tập QA cần menu, dialogue dài, tên riêng, kết hợp kanji/kana/dấu câu và text phát sinh.

## 15. Accessibility: văn bản phải đọc được chứ không chỉ vừa chỗ

Nguyên tắc tiếp cận ảnh hưởng trực tiếp đến localization: bản dịch dài có thể buộc người dùng nhận cỡ chữ nhỏ hơn. Đó là **regression về khả năng đọc**, dù về kỹ thuật chữ không còn tràn.

### Những yêu cầu nên kiểm chứng

| Mục tiêu | Hướng thiết kế |
| --- | --- |
| **Cỡ chữ đọc được** | Có min font size hợp lý theo thiết bị/độ phân giải; không thu nhỏ vô hạn |
| **User text scale** | Khi có tùy chọn phóng to chữ, layout vẫn wrap/reflow/scroll được |
| **Tương phản** | Kiểm tra text trên từng background, trạng thái disabled/focus |
| **Keyboard/gamepad navigation** | Focus order không mất khi nút đổi kích thước/vị trí |
| **Readability** | Không dùng all caps cho mọi ngôn ngữ; hạn chế text sát mép |
| **Subtitle** | Đủ thời gian đọc, line break hợp lý, tùy chỉnh size/background khi có |
| **Color independence** | Lỗi không chỉ báo bằng màu; có chữ/icon và mô tả phù hợp |
| **Clipping** | Không cắt nội dung cần thiết; có scroll/expand hay bản dịch ngắn chính thức |
| **Touch targets** | Phần nhấn không thu nhỏ theo text; UI ở trong safe area |
| **Screen reader** | Nếu sản phẩm yêu cầu, cần integration/platform validation riêng |

Unity không có một cam kết chung rằng **mọi uGUI/TMP/UITK label được OS screen reader đọc tự động trên mọi platform**. Khi screen reader/assistive technology là mục tiêu sản phẩm, phải xác nhận hệ hỗ trợ, SDK/cầu nối accessibility và thử trên thiết bị với người dùng/công cụ phù hợp.

### Quy tắc thực hành quan trọng

Không đánh đổi:

- Font 22 px tiếng Anh → 11 px tiếng Đức chỉ vì nút cố định.
- Câu đầy đủ → ellipsis không giải thích ở một cảnh báo quan trọng.
- Tên nhiệm vụ dễ hiểu → ký hiệu viết tắt tùy tiện không thể dịch.
- Keyboard/gamepad focus → một nhãn khác bị che che lấp focus indicator.

Cần có **chiến lược layout khi text lớn**: cho UI cuộn, chuyển nút từ hàng ngang sang dọc, tăng chiều cao card hoặc dùng popup chi tiết.

## 16. Safe area, tỉ lệ màn hình và thiết bị đích

Bố cục chịu hai thay đổi độc lập:

1. **Ngôn ngữ** làm text dài/ngắn và có metrics khác.
2. **Thiết bị** làm vùng hiển thị/độ phân giải/DPI/safe area thay đổi.

Một UI đúng trên 1920×1080 chưa chắc đúng trên điện thoại 1080×2400 có notch, hoặc trên Steam Deck ở độ phân giải thấp.

### Với uGUI

- Dùng **Canvas Scaler** hợp lý theo thiết kế tham chiếu, không hardcode mọi pixel.
- Dùng RectTransform anchors để giữ panel trong vùng mong muốn.
- Bố trí top/bottom bars trong **safe area** khi target có cutout/notch/system bars.
- Test màn hình portrait/landscape nếu sản phẩm hỗ trợ.
- Dùng Layout Groups hoặc cấu trúc responsive thay vì xếp nhãn cố định theo tọa độ.
- Khi text scale tăng, cho content area cuộn hoặc chia trang.

### Với UI Toolkit

- Thiết lập Panel Settings/scaling theo target.
- Dùng USS flex sizing và constraints, không chỉ pixel tuyệt đối.
- Kiểm tra bounds/overflow qua UI Toolkit Debugger.
- Xử lý safe area theo workflow của Unity version và panel.
- Kiểm thử mouse, touch, keyboard/gamepad focus sau khi content đổi locale.

### Ví dụ yêu cầu thiết kế

Một dialog có nút `Confirm` và `Cancel` nằm ngang có thể vừa ở `en`. Với `de` hoặc text scale 150%, hai nút có thể tràn. Một policy hợp lý là:

```text
Nếu đủ rộng:
   [ Confirm        ] [ Cancel        ]

Nếu vùng UI hẹp hoặc text scale lớn:
   [ Confirm                       ]
   [ Cancel                        ]

Nếu nội dung chính dài:
   [ Scrollable body               ]
   [ Confirm                       ]
   [ Cancel                        ]
```

Không nhất thiết phải tính “một ngôn ngữ = một layout riêng”. Thiết kế nên dựa **kích thước cần hiển thị thực tế** và breakpoint/constraints, tránh bảng `if(locale == "de") width = 300` dần trở nên không thể bảo trì.

## 17. Font asset, Addressables và tải tài nguyên theo locale

Trong game nhiều ngôn ngữ, các font assets lớn hoặc String Tables có thể được nạp theo ngôn ngữ, ảnh hưởng **bộ nhớ, thời gian tải và dependency graph**.

### Những nguyên tắc

1. Giữ **font lõi** đủ cho UI tối thiểu: chọn ngôn ngữ, loading, thông báo lỗi.
2. Cấu hình **fallback assets theo ngôn ngữ** nếu tập glyph không cần đồng thời.
3. Nếu dùng Addressables hoặc hệ tải asset riêng, load string tables/font dependencies **trước khi UI yêu cầu hiển thị** hoặc có placeholder UX rõ.
4. Không unload font asset mà một TMP label/UI đang dùng.
5. Khi người dùng đổi locale, xử lý asset requests cũ và release đúng handles khi không còn reference.
6. Đừng vô tình đóng gói cùng font ở nhiều bundles gây duplication.
7. Nếu dynamic atlas tăng nhiều trang, đo memory và tránh chiến lược “chỉ thêm, không giới hạn”.
8. Đo khi chuyển qua lại `vi → ja → ar → vi` để tìm memory growth hoặc texture atlas accumulation.

### Tách chi phí nào khi profile?

| Hạng mục | Đo bằng |
| --- | --- |
| Thời gian load String Table/locale assets | Timeline/Profiler/Addressables events theo version |
| Runtime glyph atlas growth | Memory Profiler, texture memory và TMP diagnostics |
| Mesh regeneration do đổi text | CPU Profiler UI/TMP markers |
| Layout rebuild | UI Profiler, LayoutGroup/Canvas timings |
| Frame time khi đổi locale | CPU/GPU Profiler |
| Font atlas texture memory | Memory Profiler và công cụ GPU/platform |
| Tổng memory sau 10 lượt đổi locale | Snapshot A/B, native/graphics allocations |

Không gọi `Resources.UnloadUnusedAssets` mỗi lần chuyển locale như một giải pháp mặc định; việc đó có thể gây spike và không sửa reference leak. Hãy quản lý vòng đời asset đúng cơ chế mà project dùng.

## 18. Ma trận kiểm thử LOC-01 đến LOC-22

Tạo scene `LocalizationLayoutLab` gồm menu, dialog, settings, HUD, popup phụ đề và một ô nhập tên. Chuẩn bị bộ chuỗi có Vietnamese combining marks, tiếng Đức dài, CJK, Arabic RTL và emoji/symbols, chỉ dùng nội dung thử nghiệm không chứa thông tin cá nhân.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **LOC-01** | Chuỗi tiếng Việt có `ă â ê ô ơ ư đ` và dấu thanh | Không thiếu glyph, dấu không lệch |
| **LOC-02** | Chuỗi NFC và NFD hiển thị cùng nghĩa | Hiển thị đúng, không giả định code unit count giống |
| **LOC-03** | Emoji ngoài BMP và emoji tổ hợp | Không bị cắt surrogate; fallback hợp policy |
| **LOC-04** | Font thiếu glyph thử nghiệm | Có cơ chế phát hiện/log/fallback rõ |
| **LOC-05** | Static TMP atlas trên Player build | Tập ký tự cần thiết thực sự hiện đủ |
| **LOC-06** | Dynamic font asset gặp glyph mới | Không crash, bộ nhớ/atlas được đo |
| **LOC-07** | Chuyển `en → vi → de` ở menu | String Table cập nhật đúng, không giữ nhãn cũ |
| **LOC-08** | Bản dịch Đức dài hơn bản gốc | Nút co giãn/wrap/scroll hợp policy |
| **LOC-09** | Tăng text scale lên mức thử nghiệm lớn | Không bắt buộc thu nhỏ chữ tới không đọc được |
| **LOC-10** | Đổi độ phân giải và tỉ lệ màn hình | Panel không đè, nút còn truy cập được |
| **LOC-11** | Safe area trên điện thoại có notch | Text/interactive controls không bị che |
| **LOC-12** | TMP overflow/ellipsis/truncate | Không mất nội dung trọng yếu im lặng |
| **LOC-13** | UI Toolkit label với nội dung dài | Flex layout, wrap và focus hợp lệ |
| **LOC-14** | Arabic/Hebrew + Latin + số + ngoặc | BiDi/shaping đúng theo giải pháp được hỗ trợ |
| **LOC-15** | CJK dài với dấu câu | Line breaking hợp ngôn ngữ; không thiếu glyph |
| **LOC-16** | Smart strings với 0/1/2/nhiều | Plural/format theo locale, không nối từ tùy tiện |
| **LOC-17** | User-generated text có dấu, emoji, markup | Unicode hợp lệ, độ dài và rich text policy đúng |
| **LOC-18** | Subtitles/dialogue dài | Đủ thời gian đọc, wrap và font size hợp lý |
| **LOC-19** | Keyboard/gamepad focus sau đổi locale | Focus order và hit target vẫn đúng |
| **LOC-20** | Chuyển locale nhiều lần liên tục | Không có callback cũ ghi đè locale mới |
| **LOC-21** | Mười lượt đổi locale có font load/unload | Không tăng memory không kiểm soát, không frame spikes bất thường |
| **LOC-22** | Player build trên thiết bị đích | Glyph, layout, hiệu năng và khả năng đọc được xác nhận |

**Không tự đánh dấu PASS** cho LOC-03/LOC-06/LOC-14/LOC-15/LOC-21/LOC-22 nếu chưa thử trên renderer/device và có bản dịch/feature cần thiết. UI screenshot ở một locale không chứng minh toàn bộ hệ đã được bản địa hóa đúng.

### Ghi bằng chứng

Mỗi ca test nên ghi:

- Build ID, Unity/TMP/Localization versions, target resolution và OS.
- Locale tag, font asset/fallback set và text scaling settings.
- Ảnh trước/sau, số dòng, frame time, overflow/missing glyph warnings.
- Những ca thiếu thiết bị/font/shaping provider: **BLOCKED** hoặc **NOT RUN**, không tự coi là PASS.
- Bản dịch thật hoặc tài liệu do người đọc ngôn ngữ đó kiểm tra khi có yêu cầu ngữ pháp/RTL.

## 19. Bài tập tổng hợp và đáp án tự đối chiếu

### Bối cảnh

Một game trong **GAME_UNITY** có menu chính, bảng nhiệm vụ và HUD. Bản tiếng Anh đã hoạt động tốt trên PC; nhóm muốn thêm **tiếng Việt, tiếng Đức, tiếng Nhật và tiếng Ả Rập**, đồng thời phát hành lên điện thoại có tỉ lệ màn hình cao.

Giả định bài tập:

- Nút `Start` có văn bản tiếng Anh dài **80 px** theo font đang dùng, nếu dành **35% headroom** thì container dự kiến bao nhiêu pixel?
- Font atlas SDF thử nghiệm sử dụng một kênh **1 byte/pixel**, kích thước **1024×1024**. Khi chuyển sang locale CJK, hệ có thể sử dụng **4 atlas** như vậy cùng lúc.
- Một atlas khác 2048×2048 có cùng format và chưa tính mipmaps/overhead.
- Chuỗi tiếng Việt thử nghiệm có dấu kết hợp; tên người chơi có thể chứa emoji ngoài BMP.
- Một dialog trong tiếng Đức dài thêm đáng kể; người chơi bật text scale **150%**.
- UI có cả uGUI/TMP và một panel UI Toolkit.
- Nhóm chưa có bản kiểm thử shaping RTL trên thiết bị đích.

### Nhiệm vụ

1. Phân biệt `string.Length`, code point, grapheme và glyph; giải thích vì sao không dùng `Length` để giới hạn 10 “ký tự nhìn thấy”.
2. Chạy `UnicodeTextDiagnostics` với `"Tiếng Việt"`, `"e\u0301"` và emoji; giải thích các con số có thể khác nhau.
3. Kiểm tra font TMP có hỗ trợ đầy đủ các chữ cái và dấu tiếng Việt không; thêm fallback có chủ đích nếu thiếu.
4. Thiết lập String Table Collection với `en`, `vi`, `de`, `ja`, `ar` và bind các nhãn bằng localized references.
5. Tính width nếu nút 80 px có headroom 35%; giải thích vì sao không bảo đảm đủ cho mọi ngôn ngữ.
6. Tính memory cơ sở cho một atlas 1024² 1 B/px và bốn atlas; so với một atlas 2048² cùng format.
7. Thiết kế layout để dialog dài và text scale 150% **không bị giảm cỡ chữ dưới ngưỡng đọc được**.
8. Gắn `LocalizedTextLayoutAudit` vào nhãn TMP, chuyển locale và so preferred height với ActualSize.
9. Tạo một label trong UI Toolkit và áp rule wrap/flex; giải thích vì sao không thể kéo `LayoutElement` của uGUI vào `VisualElement`.
10. Với locale Ả Rập, đề xuất cách kiểm tra BiDi và shaping; giải thích vì sao không `Reverse()` chuỗi.
11. Kiểm tra tên có emoji, ký tự kết hợp và ký tự markup theo policy user-generated text.
12. Thử màn hình portrait, safe area và gamepad navigation sau locale switch.
13. Lặp đổi locale 10 lần, đo font atlas count, memory và UI rebuild cost.
14. Chạy LOC-01 đến LOC-22, đánh dấu **BLOCKED/NOT RUN** cho RTL hoặc thiết bị chưa có.

### Đáp án tự đối chiếu

**A. Tại sao `string.Length` không phải số ký tự hiển thị?**

Vì `string.Length` đếm **UTF-16 code units**. Một emoji có thể dùng 2 units; `e + combining acute` dùng 2 code points nhưng có thể hiện thành một grapheme; grapheme cũng không bằng glyph sau shaping. Đếm ký tự hiển thị và đo chiều rộng phải dùng công cụ phù hợp với yêu cầu.

**B. 80 px với headroom 35% là bao nhiêu?**

\[
W=80\times1{,}35=108\text{ px}
\]

Đây là ngân sách **ước tính**, không thể dùng làm khẳng định rằng `Spiel starten` hay bản dịch bất kỳ luôn vừa. Cần đo **preferred size** bằng renderer/font thực.

**C. 1024² atlas 1 B/px là bao nhiêu?**

\[
1024\times1024\times1=1\,048\,576\text{ byte}=1\text{ MiB}
\]

Bốn atlas:

\[
4\times1=4\text{ MiB}
\]

Một atlas 2048² có cùng format:

\[
2048^2\times1=4\,194\,304\text{ byte}=4\text{ MiB}
\]

Hai phương án bằng nhau về **số byte texture cơ sở** trong giả định, nhưng không đồng nghĩa chi phí material/draw calls, packing hoặc runtime memory giống nhau.

**D. Nếu text tiếng Đức tràn khi scale 150%, nên làm gì?**

Ưu tiên cho dialog **tăng chiều cao, wrap hoặc scroll**, có minimum readable size và giữ button hit target. Có thể dùng bản dịch ngắn phù hợp nếu được dịch giả xác nhận. Không tự ép fontsize giảm liên tục cho đến khi vừa.

**E. Font đã có Arabic glyph nhưng câu RTL vẫn lộn xộn: vì sao?**

Có glyph chưa đủ; renderer phải xử lý **BiDi, shaping và mark positioning**, đặc biệt khi trộn Latin/số/dấu ngoặc. Cần hệ text hỗ trợ đã được kiểm chứng cho Unity version và target; đảo chuỗi thủ công có thể phá thứ tự và dấu.

**F. Tại sao String Table không giải quyết mọi vấn đề?**

String Table cung cấp **bản dịch và dữ liệu format**; nó không tự làm font có glyph, atlas đủ bộ nhớ, layout co giãn hoặc trình render có shaping phù hợp. Bản địa hóa phải kiểm tra toàn bộ pipeline.

**G. Khi nào một ca test được PASS?**

Khi có bằng chứng từ **font/shaping/layout thật**, với locale, thiết bị, scale và build cần hỗ trợ. Ca chưa có người kiểm tra RTL hoặc chưa chạy Player build phải giữ trạng thái **chưa kiểm chứng**.

## 20. Ghi nhớ

- **Unicode text khác glyph và khác kích thước hiển thị.** Không dùng `string.Length` để đo pixel width hay số ký tự người dùng nhìn thấy.
- **Font asset phải có coverage và shaping phù hợp**, không chỉ “có file TTF/OTF”. Kiểm tra tiếng Việt, tổ hợp dấu, CJK, emoji và RTL.
- **TMP SDF atlas có tradeoff memory**, đặc biệt với dynamic/multi-atlas và font fallbacks theo locale.
- **Unity Localization quản lý locale và string tables**; chuỗi có biến, plural hoặc số phải được định dạng theo ngữ pháp của locale, không nối cụm từ cố định.
- **Dịch có thể dài hơn nhiều so với bản gốc**; dùng preferred-size measurement, wrapping, flexible layout và các bản dịch ngắn có chủ đích.
- **uGUI/TMP và UI Toolkit có layout systems riêng**; áp cùng nguyên tắc UX nhưng không sao chép component/API trực tiếp.
- **RTL/BiDi và shaping cần support thực**, không đảo chuỗi, không coi right alignment là tương đương.
- **Accessibility không được hi sinh để tránh tràn:** có min font size, text scaling, focus, contrast, subtitles và vùng nhấn đủ dùng.
- **Safe area và device resolution là biến độc lập với locale**, cần test kết hợp với text expansion.
- **Đo trên Player build**, theo dõi atlas memory, layout rebuild, overflow và phản hồi người dùng; không lấy một screenshot tiếng Anh làm kết luận.

Câu hỏi thiết kế quan trọng nhất cho **GAME_UNITY** là: **“Từ Unicode và bản dịch được chọn, font có thể hiển thị đúng từng hệ chữ không, và bố cục có đủ linh hoạt để mọi người đọc và thao tác được trên thiết bị đích không?”** Trả lời bằng kiểm thử, số liệu và UI thích ứng sẽ giúp game mở rộng ngôn ngữ mà không đánh đổi chất lượng trải nghiệm và khả năng tiếp cận.
