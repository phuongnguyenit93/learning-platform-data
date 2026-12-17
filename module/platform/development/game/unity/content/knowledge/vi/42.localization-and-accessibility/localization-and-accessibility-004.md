# Bản địa hóa ngày giờ, số, hình ảnh và âm thanh khi cần thiết

Một game Unity có thể đã dịch toàn bộ menu sang tiếng Việt nhưng vẫn hiển thị **12/07/2026**, **1,234.5** hoặc phát lời hướng dẫn tiếng Anh giữa màn chơi. Người chơi không biết ngày đó là 12 tháng 7 hay 7 tháng 12; số tiền có thể bị hiểu sai; hình hướng dẫn có chữ nhúng không đổi theo ngôn ngữ; còn người tắt âm thanh thì không tiếp cận được thông tin nhiệm vụ. **Bản địa hóa** không chỉ thay chuỗi chữ: đó là cách trình bày dữ liệu, tài nguyên hình và tiếng sao cho **đúng ngôn ngữ, đúng ngữ cảnh và vẫn sử dụng được**.

Bài thuộc chương **Bản địa hóa và tiếp cận** của module **GAME_UNITY**, liên quan trực tiếp đến UI, scene, prefab, mã C#/`MonoBehaviour`, ảnh, âm thanh và hiệu năng trên thiết bị đích. Mục tiêu là biết **khi nào cần bản địa hóa ngày giờ, số, hình ảnh và âm thanh**, cách tổ chức bằng **Unity Localization package**, cách giữ dữ liệu gameplay độc lập với chuỗi đã định dạng và cách kiểm thử cả chất lượng lẫn khả năng tiếp cận. API minh họa dựa trên cách dùng phổ biến của Unity Localization 1.x; tên menu/component có thể thay đổi theo Unity và package version.

## 1. Bốn lớp cần tách khỏi nhau

Trong game, dữ liệu nên đi qua bốn lớp thay vì gộp ngay thành một chuỗi UI:

```text
DỮ LIỆU GỐC / TRẠNG THÁI GAMEPLAY
  ├─ score = 12345.5
  ├─ lastPlayedUtc = 2026-12-31T18:00:00Z
  ├─ tutorialStepId = "interact_03"
  └─ audioEventId = "quest_completed"
                         │
                         ▼
                 NGỮ CẢNH HIỂN THỊ
  Selected Locale: vi-VN / en-US / fr-FR...
  Time zone: múi giờ người chơi hoặc lựa chọn
  Units: hệ đo đã chọn, quy tắc tiền tệ, settings
  Accessibility: captions, sound settings, scale
                         │
                         ▼
                    TÀI NGUYÊN
  String Table / Smart Strings
  Asset Table: Sprite, AudioClip hoặc asset khác
  Font fallback / glyphs / UI layout
                         │
                         ▼
                 UI + AUDIO + GAME FEEDBACK
```

Phân biệt các khái niệm:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Locale** | Người chơi muốn ngôn ngữ/quy ước hiển thị nào? | `vi-VN`, `en-US`, `fr-FR` |
| **Culture/formatting** | Dấu thập phân, nhóm chữ số, kiểu ngày và chữ số được định dạng thế nào? | `1.234,5` thay vì `1,234.5` theo quy ước |
| **Time zone** | Một thời điểm UTC tương ứng giờ địa phương nào? | 18:00 UTC thành 01:00 ngày hôm sau ở UTC+7 |
| **Asset localization** | Có cần Sprite, audio, video hoặc nội dung riêng theo locale? | Lời thoại tiếng Nhật, biển chỉ dẫn có chữ |
| **Accessibility preference** | Người chơi cần nhận cùng thông tin qua phương thức nào? | Phụ đề, transcript, bật/tắt lời dẫn, font lớn |

**Locale không đồng nghĩa time zone.** Người chơi chọn tiếng Việt nhưng ở châu Âu vẫn có thể muốn giờ địa phương nơi họ sống. Ngược lại, người chọn tiếng Anh nhưng đang ở Việt Nam không nhất thiết muốn giờ Mỹ.

**Hệ thống lưu dữ liệu không nên phụ thuộc locale UI.** Thay ngôn ngữ không được làm thay đổi số điểm, thời điểm đã hoàn thành nhiệm vụ hay mã item. UI có thể đổi dấu ngăn cách/chữ/ảnh/audio, còn trạng thái gameplay giữ nguyên.

## 2. Chọn locale và quản lý tài nguyên bằng Unity Localization

### 2.1. Các thành phần trong Localization package

Trong dự án đã cài **Unity Localization** bằng Package Manager và bật các phụ thuộc cần thiết, tổ chức thông thường là:

- **Locale assets:** danh sách ngôn ngữ và quy ước được hỗ trợ, ví dụ `vi-VN`, `en-US`, `ja-JP`.
- **Localization Settings:** xác định tập locale và lựa chọn locale hiện tại (`SelectedLocale`), cùng chính sách khởi tạo.
- **String Tables:** nhóm key → chuỗi đã dịch, dùng cho menu, HUD, thông báo và phụ đề.
- **Asset Tables:** nhóm key → asset tương ứng theo locale, ví dụ `Sprite` minh họa và `AudioClip` lồng tiếng.
- **LocalizedString/LocalizedAsset<T>:** tham chiếu tài nguyên theo key, tải/cập nhật theo locale khi dùng API phù hợp.
- **Localize String Event** và những component dành cho UI: tự cập nhật chuỗi khi locale thay đổi, thay vì viết `switch (language)` ở mọi widget.

Tên namespace thường dùng: `UnityEngine.Localization` và `UnityEngine.Localization.Settings`. Nên kiểm tra package/Assembly Definition References trước khi viết script; một C# file dùng Localization APIs nhưng assembly chưa tham chiếu package có thể không biên dịch.

### 2.2. Thiết kế keys theo ý nghĩa, không theo câu tiếng Anh

Ví dụ String Table `UI_Gameplay`:

| Key | Tiếng Việt | English |
| --- | --- | --- |
| `hud.score.label` | Điểm | Score |
| `hud.last_played.label` | Chơi lần cuối | Last played |
| `quest.complete.title` | Hoàn thành nhiệm vụ | Quest completed |
| `tutorial.pick_up.instruction` | Nhấn nút tương tác để nhặt vật phẩm | Press interact to pick up the item |
| `audio.caption.door_open` | [Tiếng cửa mở] | [Door opening] |

Không dùng **chính văn bản hiện tại** làm ID. Nếu đổi “Last played” thành “Last session”, key `hud.last_played.label` vẫn không đổi, giúp code, UI prefab và dịch giả không bị đứt tham chiếu.

Có thể dùng **Smart Strings** của Localization package để truyền biến, quy tắc số nhiều hoặc vị trí tham số mà từng ngôn ngữ cần. Không ghép một thông báo bằng ba mảnh dịch riêng rồi giả định thứ tự từ giống nhau ở mọi locale. Ví dụ câu có số lượng kẻ địch phải để bản dịch quyết định cách nói và vị trí giá trị, thay vì hard-code `"Enemy: " + count`.

### 2.3. Đổi ngôn ngữ là một thao tác bất đồng bộ về tài nguyên

Khi đổi `LocalizationSettings.SelectedLocale`, UI text, Sprite và audio có thể phải tải từ Addressables hoặc asset tables. **Đổi locale không nhất thiết hoàn tất tức thì trong cùng frame**. Quy trình UX nên:

1. Người chơi chọn locale trong Settings.
2. Hệ thống bắt đầu đổi locale; có thể hiển thị trạng thái tải nếu cần.
3. UI nhận bản dịch/tài nguyên mới thông qua callback/component đã đăng ký.
4. Những bảng thiếu bản dịch áp **fallback đã xác định**, không hiện key nội bộ hoặc màn hình trắng.
5. Lưu lựa chọn locale của người dùng theo chính sách; không tự ép về system language mỗi lần mở menu.

Đừng dùng `Application.systemLanguage` làm **nguồn sự thật duy nhất** nếu người chơi đã chọn ngôn ngữ trong game. Nó có thể làm gợi ý mặc định; locale đang được Localization package chọn mới là ngữ cảnh hiển thị bạn muốn áp dụng.

## 3. Bản địa hóa số: giữ giá trị, đổi cách trình bày

Số `12345.5` là cùng một giá trị bất kể locale. Nhưng chuỗi hiển thị có thể khác:

| Locale ví dụ | Giá trị 12.345,5 theo kiểu nhóm/số thập phân phổ biến | Cách hiểu |
| --- | --- | --- |
| `en-US` | `12,345.5` | Dấu phẩy nhóm nghìn, dấu chấm thập phân |
| `vi-VN` | `12.345,5` | Dấu chấm nhóm nghìn, dấu phẩy thập phân theo quy ước thường gặp |
| `fr-FR` | `12 345,5` | Nhóm nghìn thường bằng dấu cách không ngắt/hẹp, dấu phẩy thập phân |

Các dấu nhóm thực tế phụ thuộc vào **CultureInfo/CLDR/runtime** và có thể là ký tự Unicode như U+202F, không nhất thiết là dấu cách ASCII. **Không viết unit test chỉ so từng ký tự dấu cách nếu yêu cầu thực là giá trị và khả năng đọc đúng**. Với người dùng nhập số, test parsing theo locale và định dạng bàn phím thực tế.

### 3.1. Điểm, phần trăm, đơn vị và tiền tệ là các bài toán khác nhau

- **Điểm và số lượng:** dùng định dạng phù hợp như `N0`, `N1`, hoặc format chuyên biệt của game. Không ép dùng dấu phẩy/thập phân bằng `Replace`.
- **Phần trăm:** dữ liệu tỉ lệ `0.75` thường hiển thị thành khoảng `75%` hoặc `75 %` theo quy ước locale. `ToString("P0", culture)` nhân với 100; đừng truyền giá trị 75 rồi bị thành 7.500%.
- **Thời lượng gameplay:** `TimeSpan`/giây đếm ngược không phải mốc thời gian lịch. `02:30` có thể dùng cho timer nếu quy tắc UI thống nhất; mô tả “2 phút 30 giây” cần bản dịch và khả năng tiếp cận.
- **Đơn vị đo:** km/mi, °C/°F chỉ đổi nếu thiết kế hoặc cài đặt người chơi yêu cầu; hệ đơn vị **không thể suy chắc chỉ từ ngôn ngữ**.
- **Tiền tệ:** nếu người chơi sở hữu 12,50 **USD**, đổi locale **không biến USD thành VND**. Đổi tiền cần tỉ giá, nguồn, thời điểm và quy tắc làm tròn riêng. Ký hiệu `$` có thể mơ hồ; khi cần hãy hiển thị mã ISO 4217 như `USD`, `VND` theo nội dung giao dịch.

Không gọi `amount.ToString("C", culture)` cho một giao dịch **đã biết USD** rồi kết luận mọi locale sẽ hiển thị đúng đồng USD: định dạng `C` thường dùng **tiền tệ mặc định của culture**, có thể cho ký hiệu đồng tiền khác mà **không hề quy đổi giá trị**.

### 3.2. C# thuần: format theo locale đã chọn

Tạo `LocalizedValueFormatter.cs` trong runtime assembly. Code dùng thư viện chuẩn `System.Globalization`; có thể unit test mà không cần bật Unity scene:

```csharp
using System;
using System.Globalization;

public static class LocalizedValueFormatter
{
    // Locale nhập từ LocalizationSettings.SelectedLocale.Identifier.Code.
    public static CultureInfo ResolveCulture(string localeCode)
    {
        if (!string.IsNullOrWhiteSpace(localeCode))
        {
            try
            {
                return CultureInfo.GetCultureInfo(localeCode);
            }
            catch (CultureNotFoundException)
            {
                // Locale tùy biến hoặc culture không có
                // trên runtime đang chạy.
            }
        }

        // Đây là fallback CÓ CHỦ ĐÍCH của game mẫu.
        // Dự án thật chọn theo supported locales.
        return CultureInfo.GetCultureInfo("en-US");
    }

    public static string FormatScore(
        int value, CultureInfo culture)
    {
        return value.ToString("N0", culture);
    }

    public static string FormatProgress(
        float ratio, CultureInfo culture)
    {
        // Ratio được chuẩn hóa trong [0, 1] ở UI này.
        float clamped = Math.Max(0f, Math.Min(1f, ratio));
        return clamped.ToString("P0", culture);
    }

    public static string FormatFixedCurrency(
        decimal amount, string isoCurrencyCode,
        CultureInfo culture)
    {
        // Không dùng "C": locale không được
        // thay mã tiền của transaction.
        return amount.ToString("N2", culture) +
            " " + isoCurrencyCode;
    }

    public static string FormatLocalDateTime(
        DateTimeOffset timestampUtc,
        TimeZoneInfo displayZone,
        CultureInfo culture)
    {
        DateTimeOffset shown = TimeZoneInfo.ConvertTime(
            timestampUtc.ToUniversalTime(), displayZone);

        // f: lịch/ngày + giờ theo culture;
        // zzz: UTC offset cụ thể tại thời điểm đó.
        return shown.ToString("f", culture) +
            " (UTC" + shown.ToString(
                "zzz", CultureInfo.InvariantCulture) + ")";
    }
}
```

**Ý nghĩa của contract:** `ResolveCulture` nhận locale ID từ game, không phụ thuộc mù vào `CultureInfo.CurrentCulture` của OS. `FormatFixedCurrency` giữ nguyên đơn vị ISO. `FormatLocalDateTime` nhận **time zone riêng**, không suy từ culture.

**Điểm cần kiểm tra trên Player:** danh sách culture hỗ trợ của runtime, đặc biệt với IL2CPP và môi trường ít globalization data; fallback phải được thiết kế và log chẩn đoán phù hợp. Dùng **Localization Smart Strings hoặc String Tables** để chuyển cấu trúc câu, vì chỉ gọi `ToString` cho các con số không tự dịch các từ xung quanh.

### 3.3. Parse và serialize không được nhầm với hiển thị

Sai lầm nguy hiểm:

```csharp
// Không nên làm: ghi save bằng chuỗi đã được format cho UI.
// saveData.Score = score.ToString("N0", selectedCulture);
// Sau khi đổi ngôn ngữ, parse lại có thể hiểu sai.
```

Đúng hơn, lưu `int`, `long`, `decimal` hoặc một schema dữ liệu có kiểu rõ ràng. Nếu phải giao tiếp dạng text với server, dùng định dạng số và thời gian **bất biến theo quy ước giao thức** (thường invariant/ISO 8601/Unix time), rồi định dạng riêng khi hiển thị. Không dùng chuỗi `12.345,5` từ UI làm dữ liệu trao đổi giữa máy.

Với ô nhập số của người chơi, dùng `TryParse` với `CultureInfo` của locale nhập liệu và `NumberStyles` phù hợp; cần chặn ký tự, khoảng giá trị và cách hiển thị lỗi. **Không giả định hệ điều hành bàn phím luôn khớp locale trong game**.

## 4. Ngày giờ: thời điểm UTC, múi giờ và lịch hiển thị

### 4.1. Ba dữ liệu dễ bị lẫn

- **Instant (thời điểm tuyệt đối):** một event xảy ra đúng thời điểm nào. Lưu UTC, Unix timestamp hoặc `DateTimeOffset` có offset rõ.
- **Local date/time:** cách người chơi nhìn thấy thời điểm đó tại một múi giờ, có quy tắc chuyển giờ mùa hè (DST) khi áp dụng.
- **Duration:** “còn 2 phút 30 giây”, thời gian trận đấu, cooldown. Lưu số giây hoặc `TimeSpan`, **không** đổi qua múi giờ.

Giả sử server xác nhận sự kiện:

```text
2026-12-31T18:00:00Z    (UTC)

Cùng thời điểm ở UTC+7:
2027-01-01 01:00         (đã sang ngày và năm mới)

Cùng thời điểm ở UTC-5:
2026-12-31 13:00         (vẫn là ngày 31/12)
```

Đây là ví dụ chuyển offset cố định. Trong hệ thống thật, **múi giờ theo địa danh** có thể thay offset theo DST hoặc thay đổi quy định pháp lý. `TimeZoneInfo` xử lý các quy tắc khi môi trường cung cấp đầy đủ timezone data. Không hard-code `+7` cho tất cả người chọn tiếng Việt hoặc `-5` cho tất cả người chọn English.

### 4.2. Quy tắc lưu và hiển thị

1. Server/source of truth lưu và truyền **UTC timestamp có kiểu rõ**, ví dụ `DateTimeOffset` ở UTC hoặc số giây Unix. Nếu serialize ISO 8601, giữ `Z`/offset, không tạo chuỗi ngày không có múi giờ.
2. Client xác định **locale hiển thị** từ Localization Settings và **time zone hiển thị** từ cài đặt hoặc thiết bị (`TimeZoneInfo.Local`) theo chính sách sản phẩm.
3. Chuyển **instant UTC** sang múi giờ trước khi format ngày giờ theo culture, vì có thể đổi **ngày/tháng/năm**.
4. Thông tin quan trọng như thời gian sự kiện online nên kèm **UTC offset/time zone label** rõ ràng để tránh mơ hồ, nhất là khi DST thay đổi.
5. Với **ngày không có giờ** như ngày sinh hoặc ngày phát hành nội dung, lưu kiểu/chuỗi “date-only” theo hợp đồng. **Không** tự ghép 00:00 UTC rồi chuyển timezone khiến ngày bị lùi/tiến ngoài ý muốn.
6. Với **giờ hẹn theo địa phương** trong tương lai, cần biết tên múi giờ và quy tắc DST; không đủ chỉ lưu số giờ `09:00` nếu lịch hẹn phải đúng sau đợt chuyển giờ.
7. Timer/cooldown dùng **thời lượng hoặc clock phù hợp**; không lấy `DateTime.Now` của thiết bị làm nguồn xác nhận phần thưởng online vì người chơi có thể chỉnh đồng hồ.

**Lưu ý khả năng tương thích:** tên time zone/ID trên Windows, Android, iOS và WebGL có thể khác nhau, hoặc API timezone không có đủ dữ liệu trên mọi target. Khi cần múi giờ do người chơi chọn thay vì máy hiện tại, dùng danh mục được hỗ trợ và kiểm thử chuyển đổi trên từng Player; không hard-code một `TimeZoneInfo.FindSystemTimeZoneById` duy nhất rồi giả định chạy tất cả nền tảng.

### 4.3. UI cập nhật theo locale mà không thay dữ liệu gốc

Ví dụ `LocalizedStatValuesPresenter.cs` chỉ trình bày **giá trị số** và **mốc last-played**, còn các nhãn như “Điểm” hoặc “Chơi lần cuối” đặt trên các `TMP_Text` khác và dùng **Localize String Event** trong Inspector. Cách này tránh ghép label bằng tiếng Anh vào câu.

```csharp
using System;
using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.Localization.Settings;

public sealed class LocalizedStatValuesPresenter : MonoBehaviour
{
    [SerializeField] private TMP_Text scoreValueText;
    [SerializeField] private TMP_Text lastPlayedValueText;

    // Ví dụ data có kiểu; trong game thực nhận từ save service.
    [SerializeField] private int score = 12345;
    [SerializeField] private long lastPlayedUnixSeconds;

    private Coroutine initRoutine;
    private bool subscribed;

    private void OnEnable()
    {
        initRoutine = StartCoroutine(InitializeAndRefresh());
    }

    private IEnumerator InitializeAndRefresh()
    {
        // Đợi Localization Settings/Locale sẵn sàng.
        yield return LocalizationSettings.InitializationOperation;

        if (!isActiveAndEnabled)
            yield break;

        LocalizationSettings.SelectedLocaleChanged += OnLocaleChanged;
        subscribed = true;
        RefreshValues();
    }

    private void OnDisable()
    {
        if (subscribed)
        {
            LocalizationSettings.SelectedLocaleChanged -= OnLocaleChanged;
            subscribed = false;
        }

        if (initRoutine != null)
        {
            StopCoroutine(initRoutine);
            initRoutine = null;
        }
    }

    private void OnLocaleChanged(Locale locale)
    {
        RefreshValues();
    }

    public void SetStats(int newScore, long lastPlayedUtcSeconds)
    {
        score = newScore;
        lastPlayedUnixSeconds = lastPlayedUtcSeconds;
        if (subscribed)
            RefreshValues();
    }

    private void RefreshValues()
    {
        Locale locale = LocalizationSettings.SelectedLocale;
        var culture = LocalizedValueFormatter.ResolveCulture(
            locale != null ? locale.Identifier.Code : null);

        if (scoreValueText != null)
            scoreValueText.text =
                LocalizedValueFormatter.FormatScore(score, culture);

        if (lastPlayedValueText == null)
            return;

        if (lastPlayedUnixSeconds <= 0)
        {
            lastPlayedValueText.text = "—";
            return;
        }

        try
        {
            var utc = DateTimeOffset.FromUnixTimeSeconds(
                lastPlayedUnixSeconds);

            lastPlayedValueText.text =
                LocalizedValueFormatter.FormatLocalDateTime(
                    utc, TimeZoneInfo.Local, culture);
        }
        catch (ArgumentOutOfRangeException)
        {
            // Save data không hợp lệ: UI không được crash.
            lastPlayedValueText.text = "—";
        }
    }
}
```

**Lắp đặt:** thêm TextMeshPro UI texts để hiện giá trị; các label được gắn Localize String Event với các key `hud.score.label`, `hud.last_played.label`. Tạo Localization Settings và Locale assets; kết nối Presenter vào đúng texts. Gọi `SetStats` khi dữ liệu thay đổi, **không format lại mỗi frame trong `Update`**.

**Giới hạn của mẫu:** sử dụng `TimeZoneInfo.Local` tức múi giờ thiết bị, không phải location bắt buộc của account. Nếu game có setting chọn múi giờ, truyền zone ấy vào formatter; khi người dùng đổi timezone, app quay lại foreground hoặc hệ điều hành đổi timezone, cần có **sự kiện refresh riêng**, bởi `SelectedLocaleChanged` chỉ phản ánh đổi locale. Placeholder `—` nên được thay bằng nội dung accessible như “Chưa từng chơi” từ String Table nếu thông tin này cần screen reader.

Trong hệ thống dùng Smart Strings, có thể xây **một câu đầy đủ** “Chơi lần cuối lúc …” bằng một localized template và đưa vào chuỗi ngày đã format. Nhưng nếu vị trí giá trị, cách gọi múi giờ hoặc ngữ pháp phức tạp, nên định nghĩa **placeholder với lời dịch trọn vẹn** và có bài test cho từng locale.

## 5. Hình ảnh: khi nào cần một asset riêng theo locale?

Không phải mọi Sprite đều cần bản dịch. Một icon trung tính của thanh máu, biểu tượng pause hoặc background không có chữ thường có thể dùng chung. Nhưng hình có nội dung gắn với ngôn ngữ/văn hóa có thể cần asset khác.

| Hình/tài nguyên | Có cần bản địa hóa? | Cách làm tốt hơn |
| --- | --- | --- |
| Icon heart/HP không có chữ | Thường không | Dùng asset chung, kiểm thử độ dễ hiểu |
| Biển chỉ dẫn chứa chữ “EXIT” | Có nếu chữ là thành phần quan trọng | Dùng text UI/TMP riêng nếu được, hoặc Sprite theo locale |
| Tutorial screenshot có hướng dẫn tiếng Anh | Có | Tách text overlay; nếu không thể, dùng Asset Table theo locale |
| Hình gamepad chỉ phím `A` | Theo **thiết bị input**, không chỉ locale | Chọn glyph từ Input System/device profile; mô tả văn bản được dịch |
| Bản đồ có tên địa danh hư cấu | Tùy yêu cầu thế giới/game | Tách nhãn text khỏi map; kiểm tra độ dài và vị trí |
| Biểu tượng/gestures mang nghĩa văn hóa | Có thể | Research với nhóm người dùng, không suy văn hóa từ mỗi ngôn ngữ |
| Hình chứa thông tin cần đọc bằng screen reader | Phải có phương án thay thế | Thêm mô tả/label có bản địa hóa, không chỉ thay ảnh |

**Nguyên tắc giảm chi phí:** nếu hình chỉ khác ở **một dòng chữ**, ưu tiên một background chung và lớp text bản địa hóa trên UI. Việc tạo mười ảnh full-resolution chỉ để thay một câu làm tăng asset, thời gian bảo trì và chi phí tải. Tuy nhiên, với biển hiệu 3D có bố cục/phông chữ cố định, một asset theo locale có thể hợp lý hơn.

### 5.1. Dùng Asset Table và LocalizedSprite

Tạo Asset Table Collection `TutorialImages` có key `tutorial.pickup.image`. Trong từng locale, gán Sprite phù hợp hoặc asset chung theo chính sách fallback. Đặt một reference kiểu **Localized Sprite** lên component của prefab; package sẽ chọn asset đúng locale và thông báo khi có thay đổi.

Cần kiểm tra cả **Texture Import Settings** cho nền tảng (max size, compression, alpha, mipmaps, Sprite Atlas): Sprite dịch đúng nhưng bị nhòe trên Android vẫn là lỗi chất lượng. Một số bản dịch dài cần **layout khác**, không chỉ đổi sprite.

Đối với UI Toolkit, có thể áp tài nguyên tương ứng vào background/VisualElement sau khi load, theo API và lifecycle UI Toolkit đang dùng. Không tự giả định event callback có thể cập nhật một VisualElement đã detach khỏi panel; phải kiểm tra đời sống view.

## 6. Âm thanh: khi nào cần lồng tiếng, khi nào cần phụ đề?

**Không phải âm thanh nào cũng là ngôn ngữ.** Nhạc nền không lời, tiếng click menu, footstep hoặc tiếng mở cửa thường có thể dùng chung. Nhưng **voice-over có lời, thông báo hệ thống phát bằng tiếng nói, bài hướng dẫn và câu chuyện** cần lựa chọn locale hoặc phương án thay thế.

| Nội dung | Cách tổ chức | Yêu cầu tiếp cận |
| --- | --- | --- |
| Nhạc không lời | Dùng chung khi không có ràng buộc nội dung | Điều khiển âm lượng/mute độc lập |
| SFX tương tác ngắn | Dùng chung nếu nghĩa nhất quán | Visual feedback/haptic phù hợp, không chỉ dựa tiếng |
| Thoại NPC/voice-over | AudioClip theo locale, sync subtitle key | Phụ đề đúng ngôn ngữ, nhịp câu, speaker labels |
| Hướng dẫn bằng giọng nói | Voice theo locale khi có ngân sách | **Luôn có hướng dẫn đọc được** và khả năng phát lại |
| Âm báo nguy hiểm | Có thể dùng SFX chung | Visual warning rõ, không chỉ âm thanh |
| Video/cinematic có lời | Audio track/subtitle track theo locale | Captions, timing và cách chọn audio/subtitle độc lập |

**Phụ đề (subtitles)** chuyển lời thoại thành chữ; **captions** thường bao gồm cả thông tin âm thanh quan trọng như `[Tiếng cửa mở]`, `[Còi báo động]` và speaker identification. Một người không nghe được âm thanh cần **nhận thông tin gameplay tương đương**, không chỉ có dòng phụ đề của voice actors.

Đừng gắn một setting “Language” duy nhất bắt buộc voice và subtitle luôn giống nhau. Nhiều người muốn **voice tiếng Anh, subtitle tiếng Việt**, hoặc voice chỉ hỗ trợ một số locale. Thiết kế ít nhất tách **text locale**, **voice locale**, và các **accessibility settings** như captions enabled, text scale, speech volume, nếu sản phẩm yêu cầu.

### 6.1. Đồng bộ voice và subtitle có ID chung

Ví dụ một đoạn thoại:

```text
DialogueId: npc_guard_warning_02

String Table / Subtitle:
   vi-VN → "Dừng lại! Cửa sắp đóng!"
   en-US → "Stop! The gate is closing!"

Asset Table / Voice:
   vi-VN → npc_guard_warning_02_vi.ogg
   en-US → npc_guard_warning_02_en.ogg

Captions/SFX cue:
   caption.gate_alarm
```

Hệ thống dialogue dùng **ID ổn định** để tìm voice/subtitle đồng thời. Với voice actor/locale khác nhau, độ dài câu sẽ thay đổi; **không hard-code phụ đề biến mất sau 2,0 giây cho mọi ngôn ngữ**. Nên quản lý clip duration, cue timings theo locale, thời gian đọc tối thiểu và khả năng bật phụ đề bất kể audio đang mute.

Nếu đang phát voice mà người chơi đổi locale, phải có chính sách: **đợi hết câu rồi đổi ở câu sau**, hoặc **dừng/restart phân đoạn có chủ đích**. Không tùy tiện thay `AudioSource.clip` trong khi UI đã đổi subtitle làm lời nói cũ không khớp chữ mới.

### 6.2. C# sử dụng LocalizedSprite và LocalizedAudioClip

Ví dụ dưới đây dùng các kiểu phổ biến `LocalizedSprite` và `LocalizedAudioClip` trong `UnityEngine.Localization` (Unity Localization 1.x). Đây là **asset references** đặt qua Inspector, không phải đường dẫn chuỗi tự ghép. Mỗi lần locale được đổi, reference phát callback khi asset tương ứng sẵn sàng.

```csharp
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Localization;

public sealed class LocalizedTutorialMedia : MonoBehaviour
{
    [SerializeField] private Image instructionImage;
    [SerializeField] private Sprite fallbackIllustration;
    [SerializeField] private LocalizedSprite illustration;

    [SerializeField] private AudioSource voiceSource;
    [SerializeField] private LocalizedAudioClip narration;

    private AudioClip selectedVoice;

    private void OnEnable()
    {
        if (illustration != null)
            illustration.AssetChanged += OnIllustrationChanged;

        if (narration != null)
            narration.AssetChanged += OnVoiceChanged;
    }

    private void OnDisable()
    {
        if (illustration != null)
            illustration.AssetChanged -= OnIllustrationChanged;

        if (narration != null)
            narration.AssetChanged -= OnVoiceChanged;

        // Không giữ một đoạn voice cũ khi UI/scene đã bị tắt.
        if (voiceSource != null)
            voiceSource.Stop();

        selectedVoice = null;
    }

    private void OnIllustrationChanged(Sprite sprite)
    {
        if (instructionImage != null)
        {
            instructionImage.sprite =
                sprite != null ? sprite : fallbackIllustration;
        }
    }

    private void OnVoiceChanged(AudioClip clip)
    {
        // Chính sách của ví dụ: nếu đang phát thì dừng;
        // người chơi có thể nhấn Play lại bằng voice mới.
        if (voiceSource != null && voiceSource.isPlaying)
            voiceSource.Stop();

        selectedVoice = clip;
    }

    public void PlayNarration()
    {
        if (voiceSource == null || selectedVoice == null)
            return; // Thiếu voice: text/captions vẫn hiển thị.

        voiceSource.clip = selectedVoice;
        voiceSource.Play();
    }
}
```

**Lắp prefab:** thêm `Image` UI, `AudioSource`, script và hai localized asset references. Trong `TutorialImages` đặt key ảnh cho từng locale; trong `TutorialVoices` đặt key narration tương ứng. Dùng nút UI có label dịch “Nghe hướng dẫn” gọi `PlayNarration`. Phần câu chữ luôn được hiển thị bởi **LocalizedString/Localize String Event độc lập**, để người tắt voice vẫn nhận đủ hướng dẫn.

**Lưu ý đời sống tài nguyên:**

- Callback `AssetChanged` có thể đến **sau một khoảng tải**; prefab cần placeholder để không để khung ảnh trống đáng sợ.
- `Add/Remove` handler trong `OnEnable/OnDisable` tránh nhiều callback sau khi đổi scene hoặc pooling.
- Việc hủy/đổi locale có thể giải phóng handles của asset cũ theo policy package. Nếu cần tiếp tục phát voice cũ trong lúc đổi ngôn ngữ, phải quản lý clip lifetime/load handle đúng cách thay vì dùng ví dụ dừng ngay này.
- Nếu asset voice bị thiếu, **không tự phát clip sai ngôn ngữ** khi nội dung có thể gây hiểu nhầm; áp fallback đã được QA và luôn giữ text/caption.
- Khi bật/tắt script, cần kiểm tra prefab/asset reference **không null** và UI fallback hoạt động; behavior cụ thể của callback có thể khác theo version.
- `AudioSource.Play()` phát một clip theo thao tác người dùng. Không gọi trong `Update` hoặc cứ đổi locale là tự phát giọng nói nhiều lần.
- Lồng tiếng thường chiếm nhiều dung lượng; cân nhắc Addressables/Asset Tables theo phạm vi và **giải phóng tài nguyên đúng scene**. Không tự load tất cả clip của mọi ngôn ngữ trong màn đầu.

## 7. Fallback, accessibility và tính đúng của gameplay

### 7.1. Thiếu dịch/thiếu asset không được làm hỏng scene

Định nghĩa chuỗi fallback rõ ràng cho mỗi key:

```text
Locale yêu cầu: vi-VN
   │
   ├─ Bản dịch/asset vi-VN tồn tại? → Dùng
   │
   └─ Không
       ├─ Có locale fallback đã được phê duyệt? → Dùng fallback
       └─ Không → Hiển thị thông báo an toàn, ghi diagnostic
                  (không lộ key nội bộ trong bản phát hành)
```

Ví dụ `tutorial.pickup.image` có thể dùng ảnh chung **không chứa chữ** nếu thiếu bản vi-VN; một đoạn voice chỉ có en-US nên đi kèm **text vi-VN** và quyền tắt voice, hoặc không phát nếu game yêu cầu không dùng voice khác ngôn ngữ. Không fallback ngẫu nhiên asset có chữ tiếng khác và coi đó là “đã bản địa hóa”.

**Một cảnh báo chỉ bằng audio là lỗi tiếp cận:** nếu cảnh “có kẻ địch phía sau” chỉ phát voice, người chơi mute hoặc không nghe được sẽ mất thông tin. Nên có visual cue/subtitle/caption, và nếu phù hợp haptic nhưng **không dùng rung làm thay thế duy nhất cho cả âm thanh lẫn hình**.

### 7.2. Font, layout và hướng chữ

Số, ngày và các chuỗi dịch còn phải **hiển thị đọc được**:

- TextMeshPro font asset cần đủ **glyph** cho tiếng Việt có dấu, tiếng Nhật/Trung và những ngôn ngữ dự án hỗ trợ; cấu hình **fallback fonts** và kiểm tra glyph trên build.
- Một bản dịch có thể dài hơn tiếng Anh nhiều; dùng layout co giãn, wrap, không cắt nhãn quan trọng. Cân nhắc scale UI theo tùy chọn accessibility.
- Một số locale dùng **right-to-left (RTL)** hoặc complex text shaping. Không chỉ đảo thứ tự ký tự bằng `Reverse()`; cần hệ hiển thị/layout hỗ trợ đúng và test thực tế.
- Nên có **nhãn/mô tả accessible** cho icon/hình mang thông tin. Không mặc định TMP_Text được screen reader hệ điều hành đọc mà không cần tích hợp accessibility riêng.
- Subtitle/caption cần tương phản, vị trí tránh che HUD, cho chỉnh kích cỡ và có đủ thời gian đọc; đồng bộ với voice/animation ở từng locale.
- Chuyển đổi locale khi menu đang mở phải cập nhật **focus/navigation** và kích thước layout sau khi asset tải; không làm người chơi mất input focus.

### 7.3. Không bản địa hóa những gì không liên quan

Một âm `footstep` có thể dùng chung cho mọi locale; một ảnh icon “sức khỏe” không chứa chữ cũng vậy. Tạo asset theo locale khi nó mang **ý nghĩa ngôn ngữ/văn hóa** hoặc yêu cầu pháp lý/UX thật sự, không tạo hàng chục bản trùng nhau vì nghĩ localization đồng nghĩa nhân bản tất cả assets.

Đối với icon gamepad, cần xét **thiết bị đầu vào** khác với locale: biểu tượng `A`/`Cross` thay theo controller profile, trong khi dòng “Nhấn để tương tác” theo ngôn ngữ. Trong game Unity dùng Input System, hai chính sách có thể kết hợp mà không cần hard-code hình nút theo một tiếng cụ thể.

## 8. Kiểm thử và đo hiệu năng của localization

### 8.1. Ma trận kiểm thử thực tế

| Nhóm | Ca kiểm tra | Kết quả cần đạt |
| --- | --- | --- |
| Số | Điểm 0, âm (nếu hợp lệ), 1.234.567, phần trăm 0/100% | Đúng culture, không sai giá trị |
| Tiền | 12,50 USD hiển thị ở vi-VN và en-US | Không âm thầm biến thành VND |
| Ngày giờ | Event sát nửa đêm UTC, UTC+7/UTC-5 | Đúng ngày/tháng/năm khi đổi zone |
| DST | Event gần lúc chuyển giờ tại zone áp DST | Không bỏ/nhân giờ sai |
| Locale change | Đổi vi-VN → en-US → vi-VN khi menu mở | Text, số, ngày, ảnh, captions refresh |
| Fallback | Thiếu Sprite hoặc voice ở một locale | Không crash, có ảnh/text an toàn |
| Audio | Đổi locale khi voice đang phát | Hành vi dừng/tiếp tục rõ, không lệch subtitle |
| Accessibility | Mute voice, tắt SFX, bật captions, tăng text scale | Thông tin quan trọng vẫn nhận được |
| Text | Tên item dài, tiếng Việt dấu, RTL nếu hỗ trợ | Không missing glyph/tràn UI |
| Scene lifecycle | Load/unload scene 20 lần, bật/tắt prefab | Không nhân listener, không giữ asset sai |
| Save/network | Đổi locale rồi load score/time | Giá trị gốc bất biến |
| Platform | Android/iOS/desktop/WebGL trong phạm vi phát hành | Culture/timezone/fonts/audio tương thích |

Đặc biệt **đừng chỉ test Editor**. Các build IL2CPP, platform font, time zone database, audio compression và AssetBundle/Addressables có thể có hành vi khác. Thử trên ít nhất một thiết bị thật ở mỗi nhóm phần cứng/nền tảng quan trọng.

### 8.2. NUnit test cho định dạng dữ liệu

Test dưới đây đặt trong test assembly thích hợp, không phụ thuộc Localization package để kiểm tra **quy tắc định dạng thuần C#**:

```csharp
using System;
using System.Globalization;
using NUnit.Framework;

public sealed class LocalizedValueFormatterTests
{
    [Test]
    public void NumbersKeepSameValueAcrossCultures()
    {
        var us = CultureInfo.GetCultureInfo("en-US");
        var vi = CultureInfo.GetCultureInfo("vi-VN");

        int score = 1234567;
        string usDisplay = LocalizedValueFormatter.FormatScore(
            score, us);
        string viDisplay = LocalizedValueFormatter.FormatScore(
            score, vi);

        Assert.AreEqual(score, int.Parse(
            usDisplay, NumberStyles.Number, us));
        Assert.AreEqual(score, int.Parse(
            viDisplay, NumberStyles.Number, vi));
    }

    [Test]
    public void UtcInstantMayBecomeNextDayInDifferentZone()
    {
        var utc = new DateTimeOffset(
            2026, 12, 31, 18, 0, 0, TimeSpan.Zero);
        var plusSeven = TimeZoneInfo.CreateCustomTimeZone(
            "TestUTCPlus7", TimeSpan.FromHours(7), "UTC+7", "UTC+7");

        DateTimeOffset local = TimeZoneInfo.ConvertTime(
            utc, plusSeven);

        Assert.AreEqual(2027, local.Year);
        Assert.AreEqual(1, local.Month);
        Assert.AreEqual(1, local.Day);
        Assert.AreEqual(1, local.Hour);
        Assert.AreEqual(TimeSpan.FromHours(7), local.Offset);
    }

    [Test]
    public void FixedCurrencyDoesNotChangeCode()
    {
        var vi = CultureInfo.GetCultureInfo("vi-VN");
        string text = LocalizedValueFormatter.FormatFixedCurrency(
            12.50m, "USD", vi);

        StringAssert.Contains("USD", text);
        Assert.IsFalse(text.Contains("VND"));
    }
}
```

Test đầu tiên tập trung vào **round-trip giá trị**, tránh giả định dấu nhóm giống nhau trong mọi runtime. Test múi giờ tạo zone **cố định UTC+7** để không phụ thuộc tên zone của OS; bài test **DST riêng** cần một time zone có quy tắc thật và dữ liệu phù hợp trên thiết bị đích. Unit tests không thay thế việc xác nhận **String Table keys, asset tables, UI layout và AudioClip** trong Player build.

### 8.3. Profiling ảnh và âm thanh theo locale

Dữ liệu translation cũng có chi phí hiệu năng:

- Đổi một locale có thể tải nhiều Sprite/AudioClip và font glyph, gây tăng **Memory/Loading/GC**; không đo frame ngay lúc tải rồi so với steady-state mà không ghi nhãn.
- Lồng tiếng nhiều ngôn ngữ làm tăng build/download size; dùng Addressables/asset grouping có chính sách rõ để chỉ tải phần cần thiết.
- TextMeshPro đổi chuỗi dài có thể rebuild mesh/layout; chỉ refresh khi locale hoặc dữ liệu đổi, không định dạng cả HUD mỗi `Update`.
- Asset thiếu fallback dẫn đến null reference trong UnityEvent callback; kiểm tra scene unload và component disable.
- Đo CPU/GPU/UI rendering/memory trên **thiết bị đích**; một bản dịch dài làm Canvas rebuild nhiều không nhất thiết là GPU bottleneck, có thể là CPU UI.

Khi test performance, cần giữ cùng scene, camera, số NPC và quality; so hai locale còn phải xét **font atlas và nội dung hiển thị khác nhau**. Không tuyên bố “locale A tối ưu hơn locale B” chỉ từ một frame loading.

## 9. Bài thực hành: bản địa hóa màn hình kết quả và hướng dẫn

### 9.1. Dữ kiện

Game Unity co-op `SkyGarden` hỗ trợ `vi-VN`, `en-US` và `fr-FR`. Màn hình kết quả có:

- `score = 12345.5` (chỉ số điểm, cần một chữ số thập phân khi hiển thị).
- `progress = 0.75` (tỉ lệ hoàn thành nhiệm vụ).
- Giá vật phẩm `price = 12.50` và `currency = USD`; đây là giá USD đã được server xác nhận, **không có hệ thống đổi ngoại tệ**.
- Sự kiện nhận thưởng ở `2026-12-31T18:00:00Z` (UTC). Một người chơi hiển thị giờ ở **UTC+7**, người khác ở **UTC-5**; cả hai có thể chọn `en-US` làm locale UI.
- `tutorial_step_03` là ảnh có chữ “PRESS INTERACT” nhúng trực tiếp.
- `voice_tutorial_step_03` có clip tiếng Anh và tiếng Việt, chưa có tiếng Pháp.
- Game có option **captions**, **mute narration**, tăng kích cỡ chữ và đổi ngôn ngữ ngay trong menu.
- Khi đổi locale, một số prefab tutorial bị tắt/bật do load lại scene.

**Yêu cầu:**

1. Phân biệt **locale** và **time zone** trong hai người chọn tiếng Anh nhưng ở UTC+7 và UTC-5.
2. Định dạng `score` với một chữ số thập phân và `progress` thành phần trăm theo culture. Có được ghi chuỗi đã format vào save file thay số gốc không?
3. Giá `12.50 USD` có thể đổi thành “12,50 VND” chỉ vì chọn vi-VN không? Nêu chính sách hiển thị đúng.
4. Tính giờ địa phương của mốc thưởng UTC ở hai offset trên; giải thích vì sao dùng ngày không có offset trong save là nguy hiểm.
5. Đề xuất cách tổ chức tutorial image và localized voice; khi nào nên tách text overlay thay vì tạo nhiều Sprite?
6. Nếu người chơi fr-FR không có audio tiếng Pháp, cần làm gì để thông tin hướng dẫn vẫn tiếp cận được?
7. Nếu người chơi đổi locale khi voice đang phát, đề xuất chính sách subtitle/audio nhất quán.
8. Nêu ít nhất sáu test trên UI/Player, gồm font tiếng Việt, DST, fallback, scene reload, mute/captions và memory.

### 9.2. Tự đối chiếu

**Câu 1.** Cả hai có thể dùng cùng `en-US` để định dạng chữ/số, nhưng thời điểm event được **chuyển sang múi giờ riêng**. Locale không xác định nơi sinh sống hoặc timezone.

**Câu 2.** Theo quy ước phổ biến, `score` en-US được hiện dạng `12,345.5` và vi-VN thường là `12.345,5`; fr-FR có dấu nhóm là không gian Unicode phù hợp và dấu phẩy thập phân. `progress = 0.75` dùng định dạng `P0` sẽ thành khoảng `75%` hoặc có khoảng cách trước ký hiệu theo culture. Save **số gốc**, không lưu chuỗi UI.

**Câu 3.** Không. Giá vẫn là `USD`, ví dụ dùng `12,50 USD` khi locale dùng dấu phẩy; thay đơn vị tiền là **quy đổi thật**, cần tỉ giá và quy tắc riêng. Không dùng `"C"` nếu nó khiến UI giả báo đơn vị tiền mặc định của locale.

**Câu 4.** UTC+7: `2027-01-01 01:00`. UTC-5: `2026-12-31 13:00`. Nếu chỉ lưu “31/12/2026 18:00” mà không có timezone/offset, client không biết đó là UTC hay giờ địa phương và có thể hiển thị sai ngày.

**Câu 5.** Key ảnh `tutorial_step_03` trong Asset Table có thể chọn Sprite theo locale; tốt hơn nếu ảnh chỉ khác một câu, dùng hình chung + lớp TMP_Text lấy từ String Table. `voice_tutorial_step_03` dùng LocalizedAudioClip theo locale; các key/cue phụ đề phải liên kết đúng đoạn thoại.

**Câu 6.** Có thể dùng fallback voice được **phê duyệt và thông báo rõ**, hoặc không phát clip khác ngôn ngữ; bắt buộc cung cấp **text/caption tiếng Pháp** cùng hướng dẫn visual đủ rõ. Người mute narration vẫn làm được nhiệm vụ.

**Câu 7.** Một lựa chọn là **dừng voice cũ rồi cho phát lại câu mới** sau khi asset đổi; lựa chọn khác là chờ hết câu và cập nhật voice/subtitle ở ranh giới phân đoạn. Chọn một chính sách rõ, không để voice tiếng Anh đang phát trong khi subtitle tự chuyển sang câu có nghĩa khác giữa chừng.

**Câu 8.** Ví dụ: (a) score/percent ở ba cultures, round-trip parse theo từng culture; (b) timestamp gần nửa đêm qua UTC± offset và DST zone thật; (c) TMP font hỗ trợ dấu tiếng Việt, text dài và layout; (d) thiếu voice fr-FR vẫn có caption; (e) mute voice hoặc SFX vẫn giữ visual warning; (f) đổi locale liên tiếp, scene disable–enable không nhân event listeners; (g) asset loading/fallback không gây null; (h) Player build Android/iOS/desktop trong phạm vi hỗ trợ; (i) Profiler đo memory/UI/GC khi chuyển locale.

### 9.3. Tiêu chí hoàn thành

- Phân biệt đúng **dữ liệu gốc, locale, culture, time zone, unit/currency và accessibility settings**.
- Định dạng số/ngày giờ theo locale của game mà không phá save/network serialization; dùng UTC cho mốc thời gian thực.
- Chọn đúng **String Tables** và **Asset Tables**; ưu tiên tách text khỏi hình khi có thể.
- Bản địa hóa voice khi nội dung có lời, giữ subtitles/captions và phương án mute phù hợp.
- Quản lý callback, placeholder/fallback và đời sống tài nguyên khi đổi locale, unload scene, đổi prefab.
- Có test trên Editor lẫn Player cho số, thời gian/DST, font, UI, audio/captions và hiệu năng.

**Kết quả cần đạt:** người học triển khai được việc bản địa hóa ngày giờ, số, hình ảnh và âm thanh trong game Unity theo đúng nhu cầu nội dung; biết giữ dữ liệu gameplay độc lập với ngôn ngữ hiển thị, xử lý thời gian UTC/múi giờ, tiền tệ và định dạng số an toàn, tổ chức localized assets/voice/captions có fallback, đồng thời kiểm chứng trải nghiệm tiếp cận và hiệu năng trên thiết bị đích.
