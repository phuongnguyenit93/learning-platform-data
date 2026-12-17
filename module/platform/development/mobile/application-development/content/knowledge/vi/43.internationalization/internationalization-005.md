# Hỗ trợ bố cục right-to-left khi có nhu cầu

## Bối cảnh, phạm vi và mục tiêu

Ứng dụng giả định **Kho Di Động** có bản **Android (Kotlin, Jetpack Compose, Android Views)** và **iOS (Swift, SwiftUI, UIKit)**. Nhân viên tạo phiếu xuất kho, chọn ảnh chứng từ, quét mã QR, xem bản đồ giao hàng, quản lý dữ liệu ngoại tuyến và đồng bộ bằng tác vụ nền. Ứng dụng ban đầu chỉ phục vụ tiếng Việt/tiếng Anh (bố cục thường theo **left-to-right — LTR**). Khi khách hàng bắt đầu triển khai cho bộ phận sử dụng **tiếng Ả Rập, Do Thái hoặc tiếng Ba Tư**, đội cần quyết định **có hỗ trợ right-to-left (RTL) hay không, ở phạm vi nào, và cách triển khai an toàn**.

Ví dụ nhân viên có giao diện tiếng Ả Rập, số phiếu `INV-2026-0042`, mã `SKU-A17`, giá `1,250.75 USD` và tên kho bằng tiếng Anh. Nếu chỉ lật ngang toàn bộ màn hình bằng phép biến đổi hình ảnh, giao diện có thể **đảo cả chữ Latin, logo, barcode, ký hiệu số và điều khiển phát video**; nếu không lật gì, nút Back, lề, menu và thứ tự hành động sẽ trái kỳ vọng. Nếu thiếu xử lý **Unicode bidirectional text (BiDi)**, dấu câu và mã phiếu có thể trông bị đảo thứ tự dù dữ liệu gốc vẫn đúng.

Bài **“Hỗ trợ bố cục right-to-left khi có nhu cầu”** thuộc chương **Quốc tế hóa** của module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử, phát hành ứng dụng Android/iOS, SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Nội dung là một bài tự chứa bằng tiếng Việt, gồm mô hình quyết định, kỹ thuật Android/iOS, BiDi, exceptions, accessibility, kiểm thử và vận hành. Không có ghi chú đặc biệt bổ sung. Các account, số liệu, build IDs, rủi ro và tình huống thực hành đều là **giả định giáo dục**, không phải sự cố thật.

### Kết quả học tập

Sau bài, học viên có thể:

1. Quyết định **khi nào cần RTL** dựa trên language/script, người dùng và thị trường, tránh bật/bỏ hỗ trợ theo suy đoán.
2. Phân biệt **ngôn ngữ ứng dụng**, **hướng bố cục**, **hướng đoạn văn**, **hướng thành phần dữ liệu** và **thứ tự ngữ nghĩa**.
3. Dùng **start/end** trên Android và **leading/trailing** trên iOS thay cho tọa độ `left/right` cố định khi ý nghĩa là vị trí tương đối.
4. Dùng Android Views/Compose và iOS UIKit/SwiftUI để theo ngôn ngữ/hướng hệ thống, kiểm trường hợp chuyển language khi app đang hoạt động.
5. Hiểu **Unicode Bidirectional Algorithm**, text isolation, `BidiFormatter`, các ký tự FSI/LRI/RLI/PDI, cũng như rủi ro spoofing khi hiển thị mã hoặc tên tệp không tin cậy.
6. Phân loại **cái cần đảo** và **cái không được đảo**: navigation/affordance, ảnh, logo, media timeline, bản đồ, dữ liệu tọa độ, QR/barcode, số và đồ thị.
7. Định dạng **ngày, giờ, số, tiền tệ, số lượng, địa chỉ và thông báo** theo locale, không nối chuỗi bằng cách thay hướng chữ thủ công.
8. Thiết kế form, search, soft keyboard, copy/paste, screen readers và accessibility focus đúng với RTL/LTR mixed content.
9. Kiểm thử bằng locale thật, Android Force RTL và Xcode RTL pseudolanguage, screenshot/golden tests, offline/restore/multiwindow và visual QA.
10. Giải sáu ca thực hành độc lập kèm lời giải, thực hiện ma trận **100 mã kiểm thử `RTL-001`–`RTL-100`**, vận hành release và review checklist.

**Quy tắc bao trùm:** **RTL là hành vi layout/reading của ngữ cảnh, không phải phép lật ảnh toàn màn hình và không đồng nghĩa mọi dữ liệu phải đọc từ phải sang trái.** Dùng framework locale-aware trước, chỉ override khi có **ngữ nghĩa sản phẩm** và bằng chứng kiểm thử.

**Tài liệu nền đã đối chiếu ngày 15/12/2026:** [Android — Support different languages and cultures](https://developer.android.com/training/basics/supporting-devices/languages), [Apple Human Interface Guidelines — Right to left](https://developer.apple.com/design/human-interface-guidelines/right-to-left), [SwiftUI LayoutDirection](https://developer.apple.com/documentation/swiftui/layoutdirection) và [Unicode UAX #9](https://www.unicode.org/reports/tr9/). Các API, hệ điều hành và policy có thể thay đổi; khi triển khai hãy kiểm SDK/toolchain hiện hành.

## 1. “Khi có nhu cầu” có nghĩa gì?

### 1.1. Quyết định bằng yêu cầu người dùng, không bằng địa lý đơn thuần

RTL thường liên quan **script được viết từ phải sang trái**, chẳng hạn **Arabic, Hebrew, Persian (Farsi), Urdu**. Nhưng **ngôn ngữ, script và nơi sống** không thể hoán đổi:

| Ngữ cảnh | Hướng thường gặp | Quyết định sản phẩm |
|---|---|---|
| Tiếng Việt hoặc tiếng Anh | LTR | Giao diện LTR mặc định |
| Arabic dùng chữ Ả Rập | RTL | Hỗ trợ RTL khi đã hỗ trợ locale/script tương ứng |
| Hebrew dùng chữ Hebrew | RTL | Cần RTL layout và mixed LTR content |
| Persian dùng chữ Ả Rập-Ba Tư | RTL | Cần test chữ/số địa phương và font |
| Urdu dùng chữ Ả Rập | RTL | Cần kiểm line height, shaping, fallback fonts |
| Người ở UAE chọn app tiếng Anh | Thường LTR cho UI tiếng Anh | Không ép RTL chỉ dựa IP/country |
| User dùng app Arabic nhưng kho có tên tiếng Anh | RTL layout; field tên có thể LTR | Không đảo nội dung mã Latin |
| Locale chưa có bản dịch chính thức | Tùy fallback/source language | Không tuyên bố “đã hỗ trợ Arabic” chỉ vì Force RTL test pass |

**Không đoán ngôn ngữ từ GPS, SIM hoặc IP để tự đổi hướng**; tôn trọng ngôn ngữ app/system và cấu hình mà framework trả về. Một dự án có thể **chuẩn bị code start/end từ sớm** với chi phí thấp, nhưng công bố hỗ trợ RTL chính thức chỉ khi có translations, test, accessibility và quy trình support.

### 1.2. Tín hiệu ra quyết định đầu tư RTL

- **Nhu cầu được xác thực:** khách hàng/thị trường cần Arabic/Hebrew/Persian/Urdu.
- **Phạm vi nghiệp vụ:** forms, giao dịch, PDF chứng từ, maps, camera overlay, reporting.
- **Rủi ro nếu sai:** dấu âm/giá, mã SKU/OTP, chọn nhầm nút, vị trí bản đồ, thao tác xóa.
- **Chi phí của legacy UI:** hardcoded `left/right`, custom Canvas/UIView, animations, icons, gesture handlers.
- **Chất lượng localization:** translator có context, plural/gender rules, font shaping và accessibility.
- **Release readiness:** thiết bị thật, QA bản dịch, fallback và support policy.

Nên ưu tiên **“RTL-ready architecture”** trong code mới (semantic anchors, localized formatting, data isolations) dù chưa có thị trường RTL; tránh chủ động **force layout RTL cho mọi người dùng** khi sản phẩm chỉ có tiếng Việt.

### 1.3. Hai mức hỗ trợ

**Mức 1 — RTL-resilient:** các màn hình cốt lõi dùng semantic layout, text LTR/RTL mixed hiển thị không vỡ khi framework nhận RTL, test Force RTL/Pseudolanguage; chưa cam kết bản dịch hoàn chỉnh.

**Mức 2 — RTL-supported:** bản dịch/locale được hỗ trợ chính thức, các luồng người dùng và accessibility được test trên thiết bị, documentation/screenshot/store localization phù hợp, hỗ trợ khách hàng có người chịu trách nhiệm. Không được quảng bá mức 2 chỉ vì `android:supportsRtl=true`.

### 1.4. Không đánh đồng script, locale và direction

```text
App language:            ar, he, fa, ur, en, vi...
Writing script:          Arab, Hebr, Latn ...
UI layout direction:     RTL or LTR for this view context.
Paragraph base direction: RTL/LTR from content or explicit text policy.
Inline run direction:    Unicode BiDi resolves text runs.
Numeric/identifier runs: often semantically LTR inside RTL context.
Data storage order:      canonical logical order; never mirror bytes.
```

Tùy một ngôn ngữ có nhiều script và người dùng chọn ngôn ngữ khác trên từng app, **không viết đơn giản `locale.language == "ar" ? RTL : LTR` cho mọi tình huống**. Framework cung cấp layout direction theo effective locale/context; custom override chỉ khi được review.

### 1.5. Năm câu hỏi trước khi lật một đối tượng

1. Đây là **vị trí tương đối** trong giao diện (leading/trailing), hay **tọa độ vật lý** trên bản đồ/ảnh?
2. Đây là **ký hiệu điều hướng theo hướng đọc**, hay **logo/ảnh/điều khiển playback** có ý nghĩa cố định?
3. Nội dung là **ngôn ngữ tự nhiên** cần BiDi, hay **mã định danh dữ liệu** phải giữ thứ tự code point?
4. Người dùng có thể **copy, scan, nhập, tìm, hoặc ký** chuỗi này không? Có thể bị spoof bởi Unicode controls?
5. Framework đã xử lý tự động hay widget vẽ tùy chỉnh cần xử lý? **Double flip** có gây sai?

## 2. Mô hình tư duy: đảo luồng giao diện, không đảo ngữ nghĩa dữ liệu

### 2.1. Layout coordinates vs semantic order

```mermaid
flowchart TD
    L["Effective app locale + view context"] --> D{"Layout direction"}
    D -->|"LTR"| LTR["Leading = left; trailing = right"]
    D -->|"RTL"| RTL["Leading = right; trailing = left"]
    LTR --> UI["Semantic components: navigation, labels, actions"]
    RTL --> UI
    UI --> E{"Object semantics?"}
    E -->|"Directional navigation"| MIRROR["Mirror/order by platform convention"]
    E -->|"Logo/map/photo/playback/physical"| KEEP["Preserve object direction/geometry"]
    E -->|"Mixed language text"| BIDI["Unicode BiDi + isolation"]
    E -->|"IDs, values, amounts"| FORMAT["Logical order + locale-aware formatting"]
```

**Leading/trailing** là vị trí theo ngữ cảnh layout; **left/right** là hướng tuyệt đối. Một dòng “avatar, tên, menu” trong LTR có thể được đảo vị trí thành “menu, tên, avatar” theo RTL nếu đó là **reading flow**. Nhưng một ảnh bản đồ có Đông ở bên phải không được tự làm Đông thành phía trái.

### 2.2. Đảo navigation không có nghĩa đảo task progression

Ví dụ một wizard ba bước “Nhập phiếu → Xác minh → Hoàn tất”: vị trí thanh bước, mũi tên Back/Next và thứ tự đọc UI có thể thay đổi theo RTL, nhưng **business process vẫn 1→2→3**, timestamps và backend transitions không đảo. Không dùng layout direction để sửa `currentStepIndex` hoặc sort lịch sử sự kiện từ mới sang cũ nếu product không yêu cầu.

### 2.3. “Có thể tự mirror” vs “cần kiểm riêng”

| Thành phần | Thường theo RTL? | Ghi chú |
|---|---|---|
| Navigation drawer, tab order, leading icon | Có | Dựa vào component semantic |
| Back arrow/chevron trong stack | Có, nếu mang nghĩa back/forward reading flow | Dùng icon/framework có RTL-aware support |
| Text alignment của mô tả Arabic | Có, theo tự nhiên/leading | Không set left tuyệt đối |
| Form labels và help text | Có | Giữ reading/focus order |
| Text `INV-2026-0042` | **Không đảo ký tự** | BiDi isolate trong câu Arabic |
| Ảnh chụp chứng từ, ảnh sản phẩm | **Không mirror ảnh** | Chứng cứ/văn bản trên ảnh phải nguyên |
| Barcode/QR code | **Không lật/tái mã hóa** | Scan phụ thuộc dữ liệu gốc |
| Logo/brand wordmark | Thường không | Brand guideline |
| Media play, fast-forward, rewind | Không mặc định mirror | Ý nghĩa tiến/lùi theo thời gian |
| Đồ thị có trục thời gian hoặc số học | Phụ thuộc semantics | Không đảo âm thầm dữ liệu/số |
| Bản đồ địa lý/GPS coordinate | Không | N/S/E/W có ý nghĩa vật lý |
| Camera preview + crop overlay | Không mirror toàn preview theo layout | Selfie camera là trường hợp preview orientation riêng |
| Thao tác swipe “về màn hình trước” | Thường theo navigation framework | Custom gesture phải test direction |

### 2.4. Tại sao `scaleX = -1` hoặc `CGAffineTransform(scaleX:-1)` nguy hiểm?

Phép lật toàn tree có thể làm:

- Chữ Arabic/Latin thành mirror glyphs không còn đọc được.
- Mã vạch, QR và ảnh chứng từ bị đổi hình.
- Hit-testing/toạ độ touch không đồng bộ với vị trí nhìn thấy.
- Animation, video playback và bản đồ có chiều sai.
- Child view vốn đã tự RTL lại **bị lật hai lần**.
- Accessibility visual/semantic order không còn đồng bộ.

Nên để **layout engine tính vị trí theo semantic anchors**. Chỉ biến đổi hình một hình ảnh directional có kiểm định, không phủ transform lên cả màn hình.

## 3. Unicode BiDi: vấn đề nằm trong từng câu, không chỉ lề màn hình

### 3.1. Unicode text lưu theo thứ tự logic

Một chuỗi Arabic chứa mã Latin được lưu dưới dạng **thứ tự code point theo nội dung**, sau đó Unicode Bidirectional Algorithm phân định **display order**. Ví dụ user thấy (biểu diễn gần đúng):

```text
Arabic context:
  [Arabic words]  INV-2026-0042  [Arabic words]

Canonical identifier:
  "INV-2026-0042"

Do not store:
  "2400-6202-VNI"   // Sai: đảo data để sửa display.
```

**Không đảo ký tự trong database** để bù một lỗi hiển thị. Khi copy/paste, quét barcode, tìm kiếm, ký số hoặc đồng bộ, chuỗi phải giữ thứ tự logic. Một rendering screenshot không chứng minh giá trị trong DB đã đúng; phải test round-trip.

### 3.2. Ký tự strong, weak và neutral

BiDi theo [Unicode UAX #9](https://www.unicode.org/reports/tr9/) xem xét các **directional classes**:

- Chữ Latin thường có strong LTR.
- Arabic/Hebrew có strong RTL class theo hệ chữ.
- Chữ số có quy tắc weak/number riêng; không phải tất cả mọi chữ số đều hiển thị cùng cách trong mọi context.
- Khoảng trắng, dấu gạch ngang, dấu hai chấm, ngoặc thường là weak/neutral và dễ bị “kéo” theo direction lân cận.
- Dấu `-`, `/`, `:`, dấu cộng/trừ, dấu phần trăm và ngoặc đóng/mở dễ biểu hiện sai khi chuỗi pha trộn.

Vì thế **“đã đặt TextView alignment END” chưa giải quyết BiDi**: lề đoạn văn và thứ tự run ký tự là hai vấn đề độc lập.

### 3.3. Isolates thay cho chèn ký tự điều khiển bừa bãi

Unicode định nghĩa các ký tự:

| Ký hiệu | Mã Unicode | Ý nghĩa |
|---|---|---|
| LRI | U+2066 | Bắt đầu isolated LTR run |
| RLI | U+2067 | Bắt đầu isolated RTL run |
| FSI | U+2068 | Bắt đầu isolated run, xác định hướng từ nội dung |
| PDI | U+2069 | Kết thúc isolate tương ứng |
| LRM | U+200E | Left-to-right mark, xử lý biên giới trong một số ngữ cảnh |
| RLM | U+200F | Right-to-left mark, xử lý biên giới trong một số ngữ cảnh |
| ALM | U+061C | Arabic letter mark, áp dụng theo semantics khi cần |

Những ký tự này **không hiển thị thành chữ thường**, nhưng ảnh hưởng ordering. Khi chèn chuỗi không tin cậy vào thông báo Arabic/English, có thể cần **isolate thành phần được chèn**, đặc biệt mã đơn, tên file, tên người và token. **Không tự nối RLO/LRO/PDF override** để “đảo nhanh” vì dễ tạo spoofing và khó đọc.

### 3.4. Ví dụ về isolates trong một thông báo

Để hiển thị mã LTR bên trong đoạn Arabic mà không làm dấu câu chạy lạc:

```text
UI template (conceptual):
  Arabic prefix + LRI + "INV-2026-0042" + PDI + Arabic suffix.

Logical Unicode sequence:
  [Arabic] U+2066 INV-2026-0042 U+2069 [Arabic]

Displayed result:
  Arabic sentence in RTL; identifier remains LTR as a unit.
```

Không dùng mã minh họa theo kiểu **thêm isolate vào dữ liệu persistent ID**. Isolates thuộc lớp **presentation**; khi người dùng copy raw identifier từ UI, cần xác định có loại control chars không để tránh dán vào ERP/API bị từ chối.

### 3.5. BidiFormatter, ICU và text runs

Trên Android, **AndroidX Core `BidiFormatter`** có `unicodeWrap` để bọc chuỗi trái hướng trong một context an toàn hơn. Theo tài liệu chính thức, implementation có thể dùng embedding + directional marks chứ **không đảm bảo mọi phiên bản trả đúng FSI/PDI**; quan trọng là dùng helper và **không sửa payload business**. Ở Swift/NSAttributedString, có thể sử dụng paragraph writing direction/bidi controls qua text layout khi phù hợp, nhưng phải test rendering và copy/paste. Không tự viết parser UAX #9 khi system Unicode engine đã xử lý.

### 3.6. An toàn: BiDi spoofing và hiển thị tên file

Một tên file do user hoặc backend gửi có thể chứa invisible controls (ví dụ RLO/LRO) làm đuôi file trông khác, như một executable bị render thành file ảnh. **Không được dùng render string đã BiDi để kiểm extension, MIME, entitlement hoặc chữ ký**. Biện pháp:

1. Server kiểm canonical bytes và file type độc lập UI; whitelist accepted extensions/MIME khi nghiệp vụ cần.
2. Phát hiện/báo cáo các bidi control code points trong **untrusted identifiers/filenames** theo chính sách, tránh lộ PII.
3. Dùng display sanitizer phù hợp; không xóa mọi RTL chữ viết hợp lệ.
4. Không render raw tên file để quyết định nhấn “Mở an toàn”; dùng validated file metadata.
5. Test malicious mixed-direction labels, especially dấu gạch/chấm/ngoặc.

**Ngôn ngữ RTL không nguy hiểm**; rủi ro là **thiếu ranh giới giữa data, display và xác thực nội dung**.

### 3.7. Dấu câu, phần trăm và biểu thức

Ví dụ:

```text
Arabic UI, values:
  invoice: INV-2026-0042
  quantity: 12.5 kg
  price: 1,250.75 USD
  interval: 09:30–10:45
  ratio: 3/5
  formula: x = (a + b) / 2
```

Các đoạn trên không phải chuỗi UI cuối cùng: formatter/locale có thể thay digits, decimal separators, currency symbol placement, grouping hoặc timezone. **Không đảo số/chữ bằng String.reversed()**; dùng locale-aware formatting rồi BiDi-isolate các inline values cần giữ.

### 3.8. Unicode controls và round-trip fidelity

Kiểm cùng lúc:

- Trên màn hình, mã đọc đúng thứ tự.
- Copy → paste vào input khác → API request **không có controls ngoài dự kiến**.
- DB store/retrieve không biến đổi.
- VoiceOver/TalkBack đọc hợp lý.
- Screenshot có dấu ngoặc/dấu âm ở đúng run.
- Sort/search sử dụng canonical identifier, không dùng **visual order**.
- Logs/analytics không ghi nội dung user nếu không có quyền/necessity.

Không xem screenshot “trông giống” là bằng chứng đủ cho correctness của dữ liệu định danh.

## 4. Android Views: layoutDirection, start/end và nguồn lực riêng cho RTL

### 4.1. Bật framework RTL khi app thực sự hỗ trợ

Android cung cấp hỗ trợ bố cục RTL từ **API 17** cho các view/layout phù hợp. Trong app có translations/RTL đã được kiểm thử, manifest:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:supportsRtl="true"
        android:label="@string/app_name">
        <!-- Activities/services declared as usual; omitted here. -->
    </application>
</manifest>
```

Thuộc tính `android:supportsRtl="true"` cho phép framework tự điều chỉnh giao diện nơi có semantic attributes; **không dịch chuỗi, không fix layout custom, không validate UI accessibility**. Cần cung cấp resources `values-ar/`, `values-he/`, ... và kiểm hệ thống locale. Đừng đặt flag true rồi tự động tuyên bố “ứng dụng hỗ trợ tiếng Ả Rập”.

### 4.2. Thay left/right có ý nghĩa tương đối bằng start/end

Ví dụ một dòng biên nhận có icon bên đầu, tên bên sau. Tránh:

```xml
<!-- Sai cho UI cần mirror: left/right bị khóa vị trí vật lý. -->
<TextView
    android:id="@+id/receiptTitle"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:gravity="left"
    android:paddingLeft="16dp"
    android:text="@string/receipt_title" />
```

Ưu tiên:

```xml
<!-- Ví dụ một TextView trong layout đã có parent phù hợp. -->
<TextView
    android:id="@+id/receiptTitle"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:gravity="start"
    android:textAlignment="viewStart"
    android:textDirection="firstStrong"
    android:paddingStart="16dp"
    android:paddingEnd="8dp"
    android:text="@string/receipt_title" />
```

Khác biệt:

| Thuộc tính | Tác động | Nhận xét |
|---|---|---|
| `gravity="start"` | Canh nội dung theo leading side | Cho LTR→trái, RTL→phải |
| `paddingStart/End` | Lề theo layout direction | Thay paddingLeft/Right nếu semantic |
| `layout_marginStart/End` | Khoảng cách theo start/end | Tương thích resource config |
| `textAlignment="viewStart"` | Alignment theo view direction | Không thay rules BiDi |
| `textDirection="firstStrong"` | Xác định hướng đoạn từ strong char đầu | Có thể khác base UI direction |
| `layoutDirection` | Hướng bố trí view hierarchy | Không đảo logical text data |

Chỉ dùng `left/right` khi **ngữ nghĩa là hướng vật lý**, ví dụ vạch chỉ phía Đông/bản đồ hoặc căn trục X bắt buộc. Tài liệu: [Android — Support different languages and cultures](https://developer.android.com/training/basics/supporting-devices/languages).

### 4.3. ConstraintLayout: anchor start/end

```xml
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="wrap_content">

    <ImageView
        android:id="@+id/icon"
        android:layout_width="32dp"
        android:layout_height="32dp"
        android:contentDescription="@string/receipt_icon_desc"
        android:src="@drawable/ic_receipt"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintTop_toTopOf="parent" />

    <TextView
        android:id="@+id/title"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_marginStart="12dp"
        android:layout_marginEnd="12dp"
        android:text="@string/receipt_title"
        android:gravity="start"
        app:layout_constraintStart_toEndOf="@id/icon"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintTop_toTopOf="parent" />
</androidx.constraintlayout.widget.ConstraintLayout>
```

**Lưu ý:** Đây là fragment minh họa, cần bọc resource XML trong file hợp lệ và khai `strings`/drawables trong project thực. ConstraintLayout `Start/End` giúp icon và label chuyển bên theo effective layout direction. Với arrow icon, kiểm riêng có mirror hay không.

### 4.4. Thay drawable theo hướng khi cần

Android cho phép:

- Drawable `android:autoMirrored="true"` (trên Android versions phù hợp) cho **icon directional đơn giản** như back chevron, khi đúng semantics.
- `res/drawable-ldrtl/` cung cấp tài nguyên RTL riêng khi không thể mirror tự động.
- `res/layout-ldrtl/` cho bố cục đặc thù (ít dùng nếu start/end đã đủ).
- Tài nguyên `values-ar/`, `values-he/` cho bản dịch theo ngôn ngữ, **khác** qualifiers direction.

Ví dụ XML vector icon direction-aware:

```xml
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24"
    android:autoMirrored="true">
    <path
        android:fillColor="#FF000000"
        android:pathData="M19,12 L5,12 L12,5 L10.6,3.6 L1.2,13 L10.6,22.4 L12,21 L5,14 L19,14 Z" />
</vector>
```

**Chỉ minh họa cơ chế `autoMirrored`**: đường path này là hình mẫu, không khẳng định là bộ asset hoàn chỉnh/đúng tỷ lệ UX. Với logo, QR, tài liệu scan, biểu tượng play hoặc nút “đi về hướng Tây vật lý”, **không** bật autoMirrored. Các Material icons/API hiện hành có thể có phiên bản `AutoMirrored`; tránh mirror thủ công hai lần.

### 4.5. BidiFormatter cho nội dung LTR trong câu RTL

Một cách xử lý **presentation-only** trên Android:

```kotlin
import android.content.res.Configuration
import android.view.View
import androidx.core.text.BidiFormatter

fun receiptIdForDisplay(
    rawIdentifier: String,
    layoutDirection: Int
): String {
    val isRtlContext = layoutDirection == View.LAYOUT_DIRECTION_RTL
    val formatter = BidiFormatter.getInstance(isRtlContext)
    return formatter.unicodeWrap(rawIdentifier)
}

// In a View/Activity with the effective layout direction:
val raw = "INV-2026-0042"
val displayOnly = receiptIdForDisplay(
    rawIdentifier = raw,
    layoutDirection = resources.configuration.layoutDirection
)

// Use displayOnly only for the UI string, not as DB/API identifier.
val canonicalForNetwork = raw
```

AndroidX `BidiFormatter.unicodeWrap` thêm directional formatting khi cần, giúp giữ LTR identifier ở giữa RTL sentence. **Không giả nó luôn phát sinh U+2066/U+2069**: implementation có thể dùng embedding marks/LRM/RLM; hành vi chính xác tùy library/version. Kiểm visual/copy/assistive tech; **BidiFormatter không HTML-escape** nên vẫn cần escape/sanitize cho HTML/WebView. Tham khảo [AndroidX BidiFormatter](https://developer.android.com/reference/androidx/core/text/BidiFormatter).

### 4.6. TextView/EditText: “start” không giải quyết mọi dữ liệu

| Loại field | Hướng trình bày nên xét | Bảo đảm |
|---|---|---|
| Mô tả tự nhiên Arabic/Hebrew | Context RTL/firstStrong | Shaping và dấu câu |
| Mã phiếu Latin | LTR run trong RTL screen | Giữ `INV-...` logical |
| Giá/đơn vị | Locale formatting + BiDi isolation | Decimal/grouping/currency |
| Số điện thoại/OTP | Theo định dạng số và UX, thường LTR run | Không đảo digits |
| URL/email | Giữ canonical LTR identity | Copy/paste và security |
| Địa chỉ nhiều ngôn ngữ | Natural/mixed + line wrap | Không nối bằng thứ tự English cố định |

Đừng để `EditText` tự lưu directional marks từ một formatted label nếu field thực là canonical SKU. Ưu tiên **raw canonical state**, display transform riêng; input validation và selection indices phải xử lý Unicode code point/grapheme, không cắt ngang ký tự kết hợp.

### 4.7. Thay locale trong app

Android 13 trở lên hỗ trợ **per-app language settings**. Với AndroidX AppCompat, có `AppCompatDelegate.setApplicationLocales(LocaleListCompat.forLanguageTags("ar"))` cho ứng dụng có AppCompat setup phù hợp; thay ngôn ngữ có thể **recreate Activity**. Cần:

- Khai supported language resources và app language config đúng phiên bản Android/AGP.
- Không tự tính hướng dựa trên language string khi framework có effective `layoutDirection`.
- Giữ draft qua Activity recreation bằng ViewModel/SavedStateHandle/Room tùy tuổi dữ liệu.
- Đảm bảo WorkManager/offline outbox business state không đổi owner khi UI đổi locale.
- Chỉ dùng language picker khi có bản dịch và support policy thực.

Nguồn: [Android — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages). Một cuộc gọi `setApplicationLocales` không biến dữ liệu người dùng sang ngôn ngữ khác và không dịch những ảnh đã chụp.

### 4.8. RTL tests trên Android

Hai cách khác nhau:

1. **Locale thật `ar`/`he`/`fa`:** kiểm translation, typography, formatting, Android keyboard và layout engine.
2. **Developer Options → Force RTL layout direction:** để phát hiện left/right hardcoding khi vẫn dùng chuỗi LTR. Force RTL là **diagnostic**, không thay kiểm translation thật và có thể kích hoạt các widget mà product chưa hỗ trợ.

Ngoài ra test:

- API levels/OS skins và Material/Compose versions được support.
- Dynamic font size, accessibility bold text, split screen/foldables.
- Rotation/recreation, app background/restore, device low RAM.
- Popup/dialog/toast/bottom sheet được tạo ngoài activity hierarchy.
- Custom View `onDraw`, touch hit regions và directional animations.
- `drawable-ldrtl`/`layout-ldrtl` selection trong resource resolution.

### 4.9. Android Views custom canvas

Nếu một custom chart vẽ trên Canvas với X tăng từ trái qua phải, không được giả:

```kotlin
// Pseudocode only: physical canvas X and semantic item index are different.
val xFromLeft = index * stepPx
// Wrong if product expects RTL reading order and points are labels.
```

Với **reading-order cards**, ánh xạ `x = width - leadingInset - itemWidth - index * step` trong RTL khi có approval về layout. Với **time-series chart**, có thể cần giữ timeline left-to-right hoặc theo conventions của chart library/user base; bất cứ đảo trục nào cũng phải **được chứng minh** để không làm sai “giá trị tăng theo thời gian”. Dùng `layoutDirection` như một input rendering, **không sửa underlying event order**.

## 5. Jetpack Compose: semantic paddings, order, previews và state

### 5.1. Compose lấy hướng từ môi trường

Compose cung cấp `LocalLayoutDirection` với `LayoutDirection.Ltr/Rtl`. Các thành phần phù hợp như `Row` và `Modifier.padding(start=..., end=...)` dựa vào hướng hiệu lực. **Không nên tạo biến global `isArabic` để tái tạo logic layout cho mọi composable**, vì direction là một phần của composition/local context.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

@Composable
fun ReceiptSummary(
    receiptTitle: String,
    rawIdentifier: String,
    formattedAmount: String
) {
    Row(
        modifier = Modifier.padding(start = 16.dp, end = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Column {
            Text(
                text = receiptTitle,
                textAlign = TextAlign.Start
            )
            Text(
                text = rawIdentifier,
                textAlign = TextAlign.Start
                // For a real mixed-direction sentence, consider
                // a display-only BiDi wrapper around this field.
            )
        }
        Spacer(Modifier.width(8.dp))
        Text(text = formattedAmount, textAlign = TextAlign.End)
    }
}
```

Đoạn Compose là **component rút gọn**, giả sử string đã được localization/formatting ở presentation layer. Không dùng `String.reversed()` hay `Modifier.graphicsLayer(scaleX = -1f)` để “hỗ trợ RTL”; chúng làm mất nghĩa hoặc lật content.

### 5.2. Preview LTR và RTL của cùng một component

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection

@Composable
fun ReceiptPreviewInRtl() {
    CompositionLocalProvider(
        LocalLayoutDirection provides LayoutDirection.Rtl
    ) {
        ReceiptSummary(
            receiptTitle = "إيصال المخزن",
            rawIdentifier = "INV-2026-0042",
            formattedAmount = "1,250.75 USD"
        )
    }
}

@Composable
fun ReceiptPreviewInLtr() {
    CompositionLocalProvider(
        LocalLayoutDirection provides LayoutDirection.Ltr
    ) {
        ReceiptSummary(
            receiptTitle = "Phiếu kho",
            rawIdentifier = "INV-2026-0042",
            formattedAmount = "1.250,75 USD"
        )
    }
}
```

**Chỉ nên override `LocalLayoutDirection` để test/preview hoặc trường hợp đã có semantics đặc biệt**, không bọc **toàn app production** bằng RTL chỉ vì muốn đổi locale. Compose chưa chắc tự dịch literal text trong test; phải dùng string resources và locale thật trong app. Các số/giá trong preview là **dữ liệu mẫu**, không phải kết quả formatter chính xác theo currency/storefront.

### 5.3. LocalLayoutDirection và UI state

Ví dụ màn hình form đang nhập mã `INV-2026-0042`:

- `StateFlow` từ ViewModel giữ **raw identifier canonical**.
- Compose UI quyết định alignment/spacing theo `LocalLayoutDirection`.
- Khi user đổi app locale và Activity được recreate, draft phải được khôi phục.
- `rememberSaveable` có thể phù hợp state nhỏ; hồ sơ offline quan trọng nên có persistence bền vững trong Room.
- Không emit submit/upload trong recomposition chỉ vì direction thay.
- Khi WorkManager upload chứng từ, locale chỉ ảnh hưởng **user-facing strings**, không đổi backend protocol/operation ID.

### 5.4. Chọn icon theo nghĩa: AutoMirrored hay giữ nguyên

Material Icons hiện hành có **nhóm icon tự mirror** cho một số thao tác điều hướng. Khi sử dụng icon:

1. Nếu icon mang nghĩa **Back/Forward** trong luồng điều hướng, ưu tiên framework-provided auto-mirrored icon (nếu API/library đã có).
2. Nếu icon mang nghĩa **Play, Pause, map compass, QR/brand logo**, **không** tự mirror chỉ dựa RTL.
3. Nếu thư viện tự mirror asset, không chèn thêm `graphicsLayer(scaleX=-1)`.
4. Accessibility label phải có nghĩa (“Quay lại”), không nói cứng “mũi tên trái” khi RTL.
5. Test screenshot trên Android versions và Material versions thực; icon naming/API thay theo version.

### 5.5. LazyRow, carousels, pager và gestures

Một `LazyRow` hoặc pager có thể dùng bố cục theo direction; **thứ tự dữ liệu vẫn không nên reverse thủ công nếu component đã xử lý**. Với carousels tùy chỉnh:

| Hành vi | Cần kiểm |
|---|---|
| Card đầu tiên ở leading edge | Có tự theo RTL chưa? |
| Drag/swipe sang item kế | Mapping physical drag → logical next có đúng? |
| Page indicator “1/5” | Chỉ số logical vẫn là 1/5; đặt chỗ theo locale |
| Scroll restore sau rotation/locale change | Stable item keys, không nhảy nhầm |
| Screen reader focus | Follows visual reading order |
| Infinite/reverseLayout | Không đảo hai lần vì `reverseLayout=true` và RTL |

Các quy tắc scroll có thể thay theo thư viện; **test hành vi trên phiên bản Compose/Android thực**, không suy từ tên tham số `reverseLayout`.

### 5.6. Compose test logic thuần, không chỉ screenshot

Một hàm ra quyết định cho **mũi tên mang ý nghĩa “đi tới bước tiếp theo”**:

```kotlin
enum class VisualChevron { POINTS_LEFT, POINTS_RIGHT }

fun nextStepChevron(isRtl: Boolean): VisualChevron =
    if (isRtl) VisualChevron.POINTS_LEFT
    else VisualChevron.POINTS_RIGHT

fun backChevron(isRtl: Boolean): VisualChevron =
    if (isRtl) VisualChevron.POINTS_RIGHT
    else VisualChevron.POINTS_LEFT
```

**Chỉ là quy tắc minh họa cho icon tự vẽ với semantics điều hướng**, không thay navigation framework hoặc icon auto-mirror. Dùng test table LTR/RTL để bắt mapping; **không áp cho play/rewind hoặc compass**.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ChevronSemanticsTest {
    @Test fun ltrNextPointsRight() {
        assertEquals(
            VisualChevron.POINTS_RIGHT,
            nextStepChevron(isRtl = false)
        )
    }

    @Test fun rtlNextPointsLeft() {
        assertEquals(
            VisualChevron.POINTS_LEFT,
            nextStepChevron(isRtl = true)
        )
    }

    @Test fun rtlBackPointsRight() {
        assertEquals(
            VisualChevron.POINTS_RIGHT,
            backChevron(isRtl = true)
        )
    }
}
```

Test này xác minh helper chứ **không chứng minh icon vẽ, touch target hoặc screen reader chạy đúng**; phải thêm Compose UI/instrumented tests trên thiết bị LTR/RTL.

### 5.7. Compose interoperability và Android Views

Một app dùng `AndroidView` host legacy EditText/WebView/camera preview vẫn phải xử lý:

- `View.layoutDirection` và `textDirection` của view con.
- Legacy constraints và icon semantics không tự sửa vì Compose parent RTL.
- WebView HTML `dir="auto"` hoặc CSS `direction` riêng, **không** tự inherit mọi Compose env.
- Camera preview/MapView không mirror geometry.
- Scroll/gestures logic ở ranh giới Compose↔Views.
- Lifecycle/rebind khi đổi locale; tránh recreating preview/camera trong mỗi recomposition.

**RTL support của framework không miễn trừ kiểm thử những thành phần từ SDK ngoài hoặc custom drawing.**

## 6. UIKit/iOS: leading/trailing, semanticContentAttribute và Auto Layout

### 6.1. UIKit có layout direction ngữ nghĩa

UIKit cung cấp `UIView.semanticContentAttribute` và `effectiveUserInterfaceLayoutDirection`. Mặc định `.unspecified` để view thích nghi theo effective interface direction; một vài vùng có ngữ nghĩa khác:

| Giá trị `UISemanticContentAttribute` | Ý nghĩa |
|---|---|
| `.unspecified` | Dùng hành vi direction bình thường/được kế thừa |
| `.playback` | Điều khiển playback, timeline, fast-forward/rewind nên không lật như navigation |
| `.spatial` | Điều khiển vị trí vật lý/directional D-pad, không đổi hướng tùy ngôn ngữ |
| `.forceLeftToRight` | Luôn LTR trong vùng có lý do rõ |
| `.forceRightToLeft` | Luôn RTL trong vùng có lý do rõ |

**Đừng dùng `forceRightToLeft` trên app root để thay cho localization**; force chỉ dành cho tình huống được review, ví dụ preview/isolated component. Nguồn [Apple — UISemanticContentAttribute](https://developer.apple.com/documentation/uikit/uisemanticcontentattribute) và [UIView semanticContentAttribute](https://developer.apple.com/documentation/uikit/uiview/semanticcontentattribute).

### 6.2. Auto Layout: thay leftAnchor/rightAnchor bằng leading/trailing

```swift
import UIKit

final class ReceiptRowView: UIView {
    private let titleLabel = UILabel()
    private let receiptIdLabel = UILabel()

    override init(frame: CGRect) {
        super.init(frame: frame)
        setup()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setup()
    }

    private func setup() {
        titleLabel.translatesAutoresizingMaskIntoConstraints = false
        receiptIdLabel.translatesAutoresizingMaskIntoConstraints = false
        titleLabel.numberOfLines = 0
        receiptIdLabel.numberOfLines = 1
        titleLabel.textAlignment = .natural
        receiptIdLabel.textAlignment = .natural

        addSubview(titleLabel)
        addSubview(receiptIdLabel)

        NSLayoutConstraint.activate([
            titleLabel.leadingAnchor.constraint(
                equalTo: layoutMarginsGuide.leadingAnchor
            ),
            titleLabel.trailingAnchor.constraint(
                lessThanOrEqualTo: layoutMarginsGuide.trailingAnchor
            ),
            titleLabel.topAnchor.constraint(
                equalTo: layoutMarginsGuide.topAnchor
            ),
            receiptIdLabel.leadingAnchor.constraint(
                equalTo: titleLabel.leadingAnchor
            ),
            receiptIdLabel.trailingAnchor.constraint(
                lessThanOrEqualTo: layoutMarginsGuide.trailingAnchor
            ),
            receiptIdLabel.topAnchor.constraint(
                equalTo: titleLabel.bottomAnchor,
                constant: 4
            ),
            receiptIdLabel.bottomAnchor.constraint(
                equalTo: layoutMarginsGuide.bottomAnchor
            )
        ])
    }

    func show(title: String, canonicalReceiptId: String) {
        titleLabel.text = title
        receiptIdLabel.text = canonicalReceiptId
        // If embedded in an Arabic sentence, apply contextual BiDi
        // presentation separately; never reverse canonicalReceiptId.
    }
}
```

Đây là UIKit view rút gọn, giả định margins từ superview đã được cấu hình. **Leading/trailing anchors tự theo effective direction**, không cần tự xem locale rồi đổi constraints. Với text mã phiếu, một standalone LTR identifier có thể hiển thị ổn; khi **trộn với câu Arabic và dấu câu**, dùng BiDi presentation đúng context thay vì sửa canonical data.

### 6.3. Ưu tiên intrinsic content và semantic alignment

Nên:

- `UILabel.textAlignment = .natural` với văn bản tự nhiên.
- Dùng `leadingAnchor/trailingAnchor` và `directionalLayoutMargins`.
- Dùng `UIStackView` với alignment/arranged subviews phù hợp; kiểm kết quả thực tế theo direction.
- Dùng dynamic type và `numberOfLines=0` khi văn bản dịch dài, không khóa width vào tiếng Anh.
- Nếu một item cần thứ tự vật lý cố định (ví dụ cột tọa độ), ghi rõ exception.
- Đừng tạo code xử lý `isRtl ? rightAnchor : leftAnchor` cho mọi màn hình nếu Auto Layout đã có semantic anchors.

Một form có **label-leading/value-trailing** phải test giá/đơn vị, split view, narrow iPhone và iPad orientation; **một leading/trailing constraint không tự chữa text wrapping lỗi**.

### 6.4. UIKit current direction phải đọc ở view context

```swift
import UIKit

func isRtlLayout(of view: UIView) -> Bool {
    view.effectiveUserInterfaceLayoutDirection == .rightToLeft
}

func configureSemanticRegion(
    playbackControls: UIView,
    mapCompass: UIView,
    ordinaryForm: UIView
) {
    playbackControls.semanticContentAttribute = .playback
    mapCompass.semanticContentAttribute = .spatial
    ordinaryForm.semanticContentAttribute = .unspecified
}
```

**Không dùng `Locale.current.language.languageCode` để giả chắc view direction**, vì app-specific language/context hoặc semantic override có thể khác. `.playback` và `.spatial` mô tả semantics của view và ảnh hưởng UIKit mirroring behavior; **vẫn phải test controls/child assets tùy chỉnh**, không chỉ đặt attribute là xong.

### 6.5. Text trong UIKit: biên paragraph và inline dữ liệu

UIKit hỗ trợ text layout/ngôn ngữ từ Foundation/TextKit. Với một đoạn Arabic và tên kho English:

- Dùng localized template có placeholders, không nối các câu bằng thứ tự English cố định.
- Định dạng số/tiền/ngày bằng Foundation theo locale thích hợp.
- Với đoạn có mã SKU/URL/email, **isolate** run LTR theo nhu cầu, tránh chèn control chars vào backend payload.
- Có thể cấu hình paragraph style/base writing direction khi cần **và có kiểm thử**, thay vì ép `label.textAlignment=.right` cho mọi trường.
- Không áp text transformation cho mã có QR/barcode.
- Test VoiceOver đọc đúng string và thông tin hỗ trợ.

**Không giải quyết việc “ngoặc chạy sang phía kia” bằng cách đảo toàn chuỗi** — sai ngay khi chứa nhiều đoạn strong LTR/RTL hoặc dấu âm.

### 6.6. UIButton/navigation gesture

Một back button thuộc UINavigationController thường được framework xử lý phù hợp; custom back chevron có thể cần asset direction-aware. Nhưng:

- “Back” là **lùi trong navigation stack**, không phải sự kiện “chuyển timestamp về quá khứ”.
- Swipe-back gesture tùy system conventions và device; **không tự hack UIViewController transition bằng scaleX -1**.
- Text label của button và accessibility label cần bản dịch, không ghi “mũi tên trái”.
- Custom `UIPanGestureRecognizer` phải map physical direction sang semantic action, test khi direction đổi.
- Một nút undo/redo hoặc camera pan có thể có semantics riêng; review thay vì lật tất cả.

### 6.7. Xcode language/region và RTL pseudolanguage

Trong Xcode có thể dùng **Run Scheme → Application Language/Region** và các **pseudolanguages** (tùy Xcode version) để thử bố cục, ví dụ **Right-to-Left Pseudolanguage**. Nó giúp phơi bày hardcoded left/right và UI assumptions nhưng **không thay kiểm thử Arabic/Hebrew thật với native review**. Ngoài direction, chạy:

- Pseudolanguage dài chuỗi để lộ truncation.
- Arabic/Hebrew region khác nhau khi có digits/currency/time.
- Large Dynamic Type, VoiceOver, Bold Text và reduced motion.
- iPad split view/stage manager khi app hỗ trợ.
- iOS app-specific language trong Settings (khi app khai localization phù hợp).
- Offline draft/app background/restart sau khi đổi app language.

Nguồn [Apple — Testing localizations in Xcode](https://developer.apple.com/documentation/xcode/testing-localizations-in-xcode) và [Apple HIG — Right to left](https://developer.apple.com/design/human-interface-guidelines/right-to-left).

## 7. SwiftUI: layoutDirection, view hierarchy và preview

### 7.1. SwiftUI tự đọc direction theo locale

SwiftUI cung cấp `@Environment(\.layoutDirection)` và hai giá trị `.leftToRight`/`.rightToLeft`. Các layout semantic như `HStack`, alignment `.leading/.trailing`, padding edge sets và hệ thống navigation thường đáp ứng thay đổi direction mà **không cần xáo trộn mảng data**. Nguồn [SwiftUI LayoutDirection](https://developer.apple.com/documentation/swiftui/layoutdirection).

### 7.2. Component SwiftUI dùng leading/trailing

```swift
import SwiftUI

struct ReceiptRow: View {
    let localizedTitle: String
    let canonicalId: String
    let amountForDisplay: String

    var body: some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                Text(localizedTitle)
                    .font(.headline)
                    .multilineTextAlignment(.leading)

                Text(canonicalId)
                    .font(.footnote.monospaced())
                    .accessibilityLabel(canonicalId)
            }
            Spacer(minLength: 8)
            Text(amountForDisplay)
                .multilineTextAlignment(.trailing)
        }
        .padding(.leading, 16)
        .padding(.trailing, 12)
    }
}
```

**Chú ý:** `Text(canonicalId)` render mã standalone bằng Unicode text engine; nếu ghép vào câu Ả Rập, cần isolate presentation. `.font(.footnote.monospaced())` là lựa chọn UI thử nghiệm, không phải yêu cầu mọi script dùng monospace (Arabic shaping có thể kém khi font sai). Dùng **system font phù hợp bản địa hóa** và test thiết bị.

### 7.3. Preview RTL không bằng localized app production

```swift
import SwiftUI

struct ReceiptRTLPreview: View {
    var body: some View {
        ReceiptRow(
            localizedTitle: "إيصال المستودع",
            canonicalId: "INV-2026-0042",
            amountForDisplay: "1,250.75 USD"
        )
        .environment(\.layoutDirection, .rightToLeft)
        .environment(\.locale, Locale(identifier: "ar"))
    }
}

struct ReceiptLTRPreview: View {
    var body: some View {
        ReceiptRow(
            localizedTitle: "Phiếu kho",
            canonicalId: "INV-2026-0042",
            amountForDisplay: "1.250,75 USD"
        )
        .environment(\.layoutDirection, .leftToRight)
        .environment(\.locale, Locale(identifier: "vi_VN"))
    }
}
```

Các amounts ở trên là **fixture literal để so vị trí**, không phải ví dụ `NumberFormatter` tính theo locale. `environment(\.layoutDirection, .rightToLeft)` hữu ích cho preview/snapshot tests; ở **production**, dùng effective system/app locale và framework direction, trừ vùng semantic ngoại lệ được thiết kế.

### 7.4. Layout direction không thay data IDs và business state

Một ứng dụng hiện có:

```swift
struct Receipt: Identifiable {
    let id: String           // Canonical "INV-2026-0042"
    let createdAt: Date      // Absolute timestamp
    let totalMinorUnits: Int // Canonical amount in a known currency
    let currencyCode: String
}
```

Khi UI chuyển RTL:

- `id` vẫn là đúng bytes ký/gửi backend.
- `createdAt` vẫn là cùng thời điểm UTC; **formatter hiển thị** theo locale/time zone.
- `totalMinorUnits` và currency code không đảo dấu/đổi tiền tự động.
- Sort list “mới nhất trước” không biến thành “cũ nhất trước” trừ quyết định sản phẩm.
- `Identifiable.id`/SwiftUI list state vẫn ổn định, không tạo duplicates khi view direction đổi.
- Background task không được xóa draft/attachment do UI locale update.

### 7.5. Khi cần đọc direction để điều chỉnh custom layout

```swift
import SwiftUI

struct StepChevron: View {
    @Environment(\.layoutDirection) private var direction

    var body: some View {
        Image(
            systemName: direction == .rightToLeft
                ? "chevron.left"
                : "chevron.right"
        )
        .accessibilityLabel("Next step")
    }
}
```

**Chỉ minh họa một custom chevron có nghĩa “đi tới bước tiếp theo”**. Trong ứng dụng thực, dùng localized accessibility text, asset auto-mirrored nếu system cung cấp, và tránh double-mirror. Đừng áp logic này lên media fast-forward hoặc map compass. Nếu đã dùng navigation framework semantics, **thường không cần** custom arrow picker.

### 7.6. SwiftUI forms, keyboard focus và sheet

Kiểm:

1. `TextField` tên người có thể nhận Arabic/Hebrew, cursor selection không bị đảo.
2. `TextField` SKU/OTP/email/url giữ canonical logical order và validation, chọn keyboard type phù hợp.
3. `@FocusState` chuyển trường theo **visual reading/task order**, không hardcode mảng từ LTR mà quên RTL UX.
4. Sheet/alert/context menu anchors theo `leading/trailing`, không off-screen trên iPad split view.
5. Dynamic Type/truncation với Arabic ligatures và dấu phụ.
6. Copy/paste vào UI từ clipboard chứa mixed-direction controls.
7. VoiceOver focus order và label đọc đúng ngôn ngữ.
8. Khi thay app locale, form không mất drafts/confirmation do view rebuild.

### 7.7. SwiftUI và UIKit interoperability

Khi dùng `UIViewRepresentable` hoặc `UIHostingController`:

- Đồng bộ effective layout direction tại **đúng view boundary**, không bọc toàn app force RTL.
- Legacy UIKit control có `semanticContentAttribute` riêng (playback/spatial).
- Kiểm `TextField`, charts, maps/camera views và UIKit dialog nằm ngoài SwiftUI tree.
- Đừng để một UIKit child `forceLeftToRight` vô tình ép cả đoạn form Arabic.
- Dữ liệu props/Bindings vẫn giữ canonical raw values; only rendering changes.

### 7.8. SwiftUI accessibility và ngôn ngữ đọc

Không thể xác nhận accessibility chỉ bằng screenshot. Test VoiceOver:

- Đọc label/placeholder tiếng Ả Rập đúng, không đọc tiếng Việt phonetic.
- Focus order theo màn hình và task flow.
- Nút directional được đặt tên **hành động** (Back, Next, Expand), không dùng trái/phải vật lý nếu không phải ý nghĩa.
- Số, currency, dấu âm, đơn vị, mã phiếu có pause/readout dễ hiểu; đôi khi cần accessibilityLabel riêng đã localized/format.
- Ảnh barcode/QR có mô tả “Mã phiếu ...” và hành động copy/scan phù hợp, không đọc raw bitmap.
- Hỗ trợ Dynamic Type/Reduce Motion khi hiện có animations mirrored.

## 8. Quốc tế hóa giá, ngày, đơn vị, địa chỉ và thông báo có nội dung hỗn hợp

### 8.1. Locale-aware formatting không bằng đổi hướng layout

Một màn hình tiếng Ả Rập có thể cần:

- Arabic-Indic hoặc Latin digits tùy locale/preferences.
- Dấu thập phân/hàng nghìn khác tiếng Việt/tiếng Anh.
- Vị trí/định dạng currency symbol và currency code phù hợp.
- Calendar/date/numbering preferences theo hệ thống/người dùng.
- Cách đọc plural, giới tính ngữ pháp và chuỗi được dịch phù hợp.
- Bidi isolation cho mã SKU/URL/numeric expressions nằm giữa Arabic sentence.

**Không đổi giá trị**: 1.250,75 và 1,250.75 là **hai biểu diễn tùy locale của cùng một lượng** khi đúng ngữ cảnh. `Currency("USD")` không thể bị tự đổi thành EGP chỉ vì ngôn ngữ Arabic; **currency là thuộc tính nghiệp vụ** và conversion/FX là hành động kinh tế khác.

### 8.2. Kotlin/Android NumberFormat

```kotlin
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale

fun formatReceiptAmount(
    amount: BigDecimal,
    locale: Locale,
    currencyCode: String
): String {
    val numberFormat = NumberFormat.getCurrencyInstance(locale)
    numberFormat.currency = Currency.getInstance(currencyCode)
    return numberFormat.format(amount)
}

val rawAmount = BigDecimal("1250.75")
val displayForArabic = formatReceiptAmount(
    amount = rawAmount,
    locale = Locale.forLanguageTag("ar-EG"),
    currencyCode = "USD"
)
val displayForVietnamese = formatReceiptAmount(
    amount = rawAmount,
    locale = Locale.forLanguageTag("vi-VN"),
    currencyCode = "USD"
)
// Only presentation differs. Store decimal/amount + currency separately.
```

**Không gán chính xác một output string cho mọi Android/CLDR versions**: glyphs, spacing, digit set và currency formatting có thể đổi theo locale data. `BigDecimal` tránh lỗi biểu diễn decimal bằng double khi ứng dụng cần lưu số tiền; với nghiệp vụ tài chính, cân nhắc minor units, rounded precision theo currency và backend contract. Format display **không thay authorization hoặc tính giá**.

### 8.3. Swift/Foundation NumberFormatter và DateFormatter

```swift
import Foundation

func displayMoney(
    amount: Decimal,
    currencyCode: String,
    locale: Locale
) -> String? {
    let formatter = NumberFormatter()
    formatter.numberStyle = .currency
    formatter.locale = locale
    formatter.currencyCode = currencyCode
    return formatter.string(from: NSDecimalNumber(decimal: amount))
}

func displayDay(
    date: Date,
    locale: Locale,
    timeZone: TimeZone
) -> String {
    let formatter = DateFormatter()
    formatter.locale = locale
    formatter.timeZone = timeZone
    formatter.dateStyle = .long
    return formatter.string(from: date)
}

let locale = Locale(identifier: "ar_EG")
let value = Decimal(string: "1250.75")!
let priceText = displayMoney(
    amount: value, currencyCode: "USD", locale: locale
)
let dayText = displayDay(
    date: Date(timeIntervalSince1970: 1_767_000_000),
    locale: locale,
    timeZone: TimeZone(secondsFromGMT: 0)!
)
```

Đoạn này là **ví dụ format**, số timestamp chỉ là fixture. App thật nên dùng API formatting hiện hành phù hợp Swift toolchain, cache formatter cẩn thận và phản ánh time zone/user settings; **đừng lấy một UI calendar date string làm timestamp để lưu DB**.

### 8.4. Tránh ambiguous date/time

Ngày viết `05/06/2026` có thể bị hiểu là 5 tháng 6 hoặc 6 tháng 5 tùy locale. Đối với:

- **Thời gian tuyệt đối:** lưu UTC/ISO 8601 với offset hợp lệ và timezone policy.
- **UI display:** format theo locale, calendar và time zone.
- **Mốc giao hàng:** ghi rõ timezone/store/warehouse location nếu cross-border.
- **Time ranges:** BiDi/isolates để dấu gạch giữa 09:30–10:45 không bị kéo nhầm.
- **Relative time:** “hôm qua/2 ngày nữa” dịch theo ngữ pháp, plural và calendar.

Không dùng `date.toString()` hoặc `dd/MM/yyyy` hardcode để gọi là internationalized, và **không đảo các chữ số khi RTL**.

### 8.5. Plurals và grammatical forms

Tiếng Ả Rập có nhiều plural categories tùy CLDR (ví dụ zero/one/two/few/many/other, tùy số/ngữ cảnh), khác tiếng Anh. Không dùng logic `if (count == 1) singular else plural` cho mọi locale. Dùng:

- Android `plurals` resources hoặc giải pháp localized ICU MessageFormat khi phù hợp.
- iOS String Catalog plural variation/stringsdict nếu phù hợp Xcode version.
- Thông tin context cho translators: “%d phiếu đang chờ” là pending receipts, không phải delivered.
- Các trường gender/grammatical rules khi ngôn ngữ cần; tránh nối fragments.

Ví dụ Android:

```xml
<resources>
    <!-- English example; Arabic variant must be professionally localized
         with its own plural forms/categories, not copied unchanged. -->
    <plurals name="pending_receipt_count">
        <item quantity="one">%d pending receipt</item>
        <item quantity="other">%d pending receipts</item>
    </plurals>
</resources>
```

Trong `values-ar` phải có bản dịch/các plural forms phù hợp CLDR và translators; Android resource selection có fallback theo version. Không đưa ví dụ English này làm proof Arabic grammar đã đúng. Nguồn [Unicode CLDR plural rules](https://cldr.unicode.org/index/cldr-spec/plural-rules).

### 8.6. Không nối chuỗi tiếng Anh theo thứ tự cố định

Sai:

```text
message = "Receipt " + id + " from " + warehouse + " has " + count + " items."
```

Đúng hướng:

```text
messageTemplate(locale, placeholders):
  {receipt_id} + warehouse + pluralized({item_count})

Translator controls:
  sentence order, grammatical case, plural form,
  punctuation and where placeholders appear.

Runtime:
  format locale-specific quantities,
  isolate mixed-direction identifiers for presentation,
  escape user-controlled placeholders for rendering context.
```

**Không dùng template string interpolation tùy ý với untrusted HTML**; ICU MessageFormat/Android strings/resources vẫn cần escape đúng context. Translator phải biết ID có thể là English/Latin, tiếng Arabic là RTL, và tên kho có thể là tiếng Việt/English.

### 8.7. Địa chỉ và số điện thoại

Một địa chỉ có thể gồm:

```text
Warehouse name: "Kho Trung Tâm"
Street line:    "طريق الملك فهد"
Building code:  "B-17"
Postal code:    "12345"
Phone:          "+971 50 123 4567"
```

Không đổi thứ tự các trường địa chỉ theo một mẫu US cố định hoặc ép toàn bộ LTR. Dùng **địa chỉ có cấu trúc** (country, region, locality, postal code, building/unit) và trình bày phù hợp địa phương. **Phone E.164** giữ canonical để gọi, display có spacing/RTL treatment; không đảo `+` hay country code. Nếu product dùng map route, coordinates WGS84/GPS không thay đổi vì locale.

### 8.8. Điều gì cần giữ LTR ngay trong màn hình RTL?

Không phải mọi “mã” bắt buộc tuyệt đối LTR trong mọi locale, nhưng các giá trị có cấu trúc sau thường có **canonical sequence** không được đảo:

- SKU, invoice/order IDs, UUID, API path, tracking number.
- URLs, email addresses, domain names.
- OTP/PIN, version numbers, IP addresses.
- QR/barcode payload, crypto hashes/signature fingerprints.
- Monetary decimal representation trong data model.
- GPS latitude/longitude và timed sample arrays.

Đặt **presentation direction/isolates** theo UX và text renderer, không đổi bytes. Đối với field có user input RTL name, cho phép Arabic/Hebrew chữ hợp lệ; đừng áp LTR cho mọi ô chỉ vì có số.

### 8.9. Font shaping, glyph joining và line height

Arabic-script rendering không chỉ là dịch chuỗi:

1. Font phải có glyphs và **shaping/ligature support** phù hợp (script shaping engine của Android/iOS thường xử lý).
2. Không giả ký tự Arabic có chiều rộng cố định; không dùng monospace nếu không có lý do chuyên môn.
3. Diacritics/tashkeel có thể vượt bounding box, cần đủ line height.
4. Tránh `letterSpacing` tùy tiện phá kết nối chữ trong script nhạy cảm.
5. Test Font Scale/Dynamic Type, bold, high-contrast, zoom.
6. Screenshot Arabic/Hebrew/Persian native, không chỉ pseudolanguage English.
7. Với ảnh có text baked-in, cần bản dịch ảnh hoặc UI text overlay, **không flip bitmap** để giả dịch.

### 8.10. Search/collation và normalization

Data ID canonical, tên người/địa điểm multilingual và search queries có **yêu cầu khác nhau**:

- Search ID: exact/normalized theo business rules, không theo visual order.
- Search Arabic/Hebrew: locale-aware collation/tokenization nếu search engine hỗ trợ; chỉ loại diacritics khi product đã kiểm tác động.
- Unicode normalization NFC/NFKC có thể đổi byte sequence; **không dùng cho signed IDs, hashes hoặc token** tùy tiện.
- Case folding Latin không đủ cho mọi script.
- Highlight search matches dựa trên **grapheme clusters**/text indices, không cắt đôi Arabic combining marks.
- Sort theo locale trong UI nhưng backend priority/date sorting vẫn theo business semantics.

RTL không làm các bản ghi được sort “đảo ngược” nếu người dùng không yêu cầu.

## 9. Navigation, hình ảnh, media, charts, maps và cảm ứng

### 9.1. Lập bảng semantics trước khi chỉnh asset

| Thành phần | Cách ứng xử trong RTL | Vì sao |
|---|---|---|
| Stack Back/Next | Theo navigation semantic framework | Tương ứng hướng luồng đọc |
| Side menu mở từ leading edge | Theo direction/layout | Affordance tại đầu dòng |
| Breadcrumb/sequential process | Có thể đổi vị trí mũi tên, giữ logical step indices | Business order bất biến |
| Video play/pause | Không tự lật | Media semantics |
| Rewind/Fast-forward | Không lật thành chức năng ngược | Timeline semantics |
| Timeline scrubber | Theo media convention, không mặc định đảo | Thời gian có hướng riêng |
| Logo/company wordmark | Giữ asset brand | Không biến chữ/hình |
| Scan chứng từ, ảnh thẻ kho | Giữ pixel orientation | Legal/business proof |
| QR/barcode | Giữ bit pattern/module arrangement | Scan được và ký hiệu đúng |
| Map tile/navigation compass | Giữ hướng địa lý | Đông/Tây không đổi |
| “Đi sang Tây” icon | Physical left, không mirror | Direction thật |
| “Đi tới mục tiếp theo” icon | Có thể mirror | Reading flow |
| Chart time-axis | Có quyết định UX rõ; raw data không đổi | Tránh lầm xu hướng |
| Custom signature canvas | Giữ strokes và touch coordinates | Chữ ký/khóa thao tác |
| Camera preview | Giữ orientation theo camera subsystem | Selfie preview có semantics riêng |
| Gesture swipe-back | Theo platform navigation convention | Không tự map trái thành phải mọi nơi |

### 9.2. Ví dụ: bản đồ không phải một thẻ UI bình thường

Một thẻ chỉ đường có text “Giao tại kho phía Đông” trên RTL screen:

- Text/alignment và icon UI trong card có thể theo RTL.
- Tọa độ kho `(lat,long)` không đổi.
- Compass **E/W/N/S** không đảo thành hướng đối diện.
- Tile map/route polylines không được mirror.
- Drag/pinch gestures trên map vẫn là tương tác vật lý.
- Labels Arabic trên map theo SDK localization, **không tự đảo raster**.
- Click vào “dẫn đường” phải dùng địa điểm thật, không trộn đơn vị km/miles theo direction.

Nếu vendor Map SDK có UI buttons/labels riêng, kiểm **API/RTL support của đúng phiên bản SDK**. Đừng đặt `scaleX=-1` lên MapView để lật toolbar.

### 9.3. Biểu đồ thời gian là nơi dễ đảo sai

Ví dụ biểu đồ doanh số:

```text
Business data:
  09:00 -> 10
  10:00 -> 15
  11:00 ->  9

UI RTL options (product decision):
  A. Keep physical time axis increasing left -> right.
  B. Present time axis increasing right -> left,
     but labels, pointer hit-tests and legends adapt consistently.

Forbidden:
  Reverse value series only while axis labels remain unchanged.
```

Nếu chọn B, **tooltip/hit testing, screen reader order, export/PDF, interactions, mini-map và drill-down** phải đồng nhất với trục mới. Chỉ đổi vị trí axis labels không đủ. Với biểu đồ lưu lượng/đồ thị toán học, convention có thể ưu tiên hình vật lý LTR; phải có xác nhận product/research.

### 9.4. Camera, ảnh, chữ ký và QR

Camera preview có orientation từ camera lens/device/sensor, không phải từ language. Khi app dùng OCR/scan:

1. Dữ liệu ảnh gốc phải giữ đúng orientation metadata, không mirror vì RTL.
2. Overlay crop/scan targets có thể căn theo UI nhưng **mapping sensor coordinates → preview pixels** phải được tính riêng.
3. Selfie preview có thể mirror theo camera experience; đó là quyết định camera, **không phải RTL behavior**.
4. OCR có thể nhận văn bản Arabic/English hỗn hợp; BiDi là vấn đề **text display** sau khi nhận, không sửa pixel nhận dạng để “đọc ngược”.
5. QR/barcode output phải bằng canonical payload, giống nhau ở LTR/RTL.
6. Chữ ký tay/signature bitmap không được lật: có thể biến chữ ký thành chứng từ khác.

### 9.5. Swipe và drag/drop

Một custom carousel có drag từ trái qua phải để tới item trước trong LTR; trong RTL người dùng có thể kỳ vọng khác. Nhưng swipe card để **xóa** có thể có quy ước khác swipe navigation. Cần:

- Định nghĩa action theo **semantic previous/next**.
- Phân biệt physical deltaX từ touch với logical index.
- Dựa vào framework scrolling/navigation khi có thể.
- Test gesture discoverability, haptic feedback, undo và accessibility alternatives.
- Không đổi điều kiện “swipe to confirm payment” chỉ vì direction, vì có thể đổi chủ đích.
- Test với stylus/external keyboard/trackpad, không chỉ ngón tay.

### 9.6. Assets và animations có thể được localize riêng

Animation có mũi tên vận chuyển từ kho A đến B cần:

- Kiểm meaning: **thể hiện flow trong quy trình** hay **chuyến xe đi hướng Đông**?
- Nếu flow, dùng directional asset variant hoặc layout aware animation.
- Nếu hành trình vật lý, giữ đường bay/địa lý.
- Text trong animation không nên baked in; dịch được bằng string resources.
- Không lật video/ảnh có chữ chỉ để đạt screenshot “đối xứng”.

### 9.7. Quy tắc cho component bên thứ ba

Với SDK charts, calendar pickers, maps, payments, camera, WebView hoặc rich text:

1. Đọc version/API docs về RTL/localization support.
2. Test **native locale + layout direction** thay vì giả parent auto xử lý.
3. Nếu SDK không hỗ trợ, dùng fallback hoặc wrapper được kiểm riêng.
4. Không patch binary/DOM bừa khiến compliance/accessibility sai.
5. Khi nâng SDK, thêm screenshot/accessibility regression cho RTL.
6. Đối với payment/store sheet: UI nền tảng chịu trách nhiệm localize chính nó; app chỉ hiển thị **offer/giá đúng** trước khi mở sheet.

## 10. Form, accessibility, offline, bảo mật và trạng thái người dùng

### 10.1. Biểu mẫu đa ngôn ngữ

Form nhập phiếu có:

- “Tên kho” có thể Arabic/Hebrew/English.
- “Mã SKU” có format Latin do backend định nghĩa.
- “Số lượng” theo digit/decimal locale khi nhập, lưu canonical numeric type.
- “Ngày giao” theo locale/calendar/timezone ở UI, lưu timestamp/date-only theo business contract.
- “Ảnh chứng từ” là bytes/URI không mirror.
- “Ghi chú” có thể nhiều đoạn LTR/RTL, cần natural paragraph direction.

Mỗi trường có **semantic input policy riêng**, không ép toàn bộ form RTL textDirection cho URL/OTP rồi đảo validation. Các labels có thể RTL dù raw value là LTR.

### 10.2. Cursor, selection và clipboard

Thử trên thiết bị thật:

1. Chọn một đoạn SKU ở giữa câu Arabic bằng long-press.
2. Chèn text Latin, dấu `-`, dấu ngoặc và chữ số vào giữa Arabic.
3. Dùng Backspace và arrow keys; **visual movement** có thể khác logical order.
4. Copy/paste một mã vào app khác và vào input backend test.
5. Kiểm cursor indices tính theo grapheme clusters/UTF-16 khi API dùng indices khác.
6. Dùng keyboard tiếng Arabic/Persian/Hebrew và English xen kẽ.
7. Undo/redo, autocorrect, bidirectional selection.

Không dùng screenshot selection để chứng minh canonical bytes; lấy giá trị từ model trong test môi trường synthetic.

### 10.3. OTP, email, URL và security identifiers

**Định danh phải được xác thực theo dữ liệu gốc**:

- OTP: giữ thứ tự chữ số, không đảo để hiển thị “đẹp”.
- URL: parsing/validation bằng URL libraries, không string-reverse.
- Email: Unicode domain/internationalized email có quy tắc riêng; đừng tự lowercase/reverse toàn bộ.
- Receipt ID: copy/paste raw `INV-2026-0042`, không kèm bidi marks nếu backend không chấp nhận.
- Hash/signature: hiển thị theo groups LTR để đọc, vẫn so bytes/checksum canonical.
- User-supplied filename có bidi control characters: đánh dấu an toàn/cảnh báo thay vì mở file dựa đuôi file visual.

**Bidi spoofing** là rủi ro UI/security, không phải lỗi của người nói tiếng RTL. Kết hợp input validation, canonical metadata và UX disclosure; không chặn mọi non-Latin string vô lý.

### 10.4. Offline-first và chuyển ngôn ngữ

Giả sử có 12 phiếu PENDING trong Room/Core Data, user đang ở kho không có mạng, đổi app language từ `en` sang `ar`:

```mermaid
sequenceDiagram
    actor U as User
    participant App as Android/iOS UI
    participant DB as Offline DB / Outbox
    participant BG as Background worker
    participant API as Backend
    U->>App: Change app language to Arabic
    App->>App: Recreate/re-render view in RTL
    App->>DB: Read same canonical PENDING receipts
    DB-->>App: IDs, amounts, images unchanged
    App-->>U: Localized "12 pending" state, RTL layout
    BG->>DB: Resume due authorized operation
    DB-->>BG: Original operation IDs and account owners
    BG->>API: Send unchanged canonical payload
    API-->>BG: Authorized idempotent result
    BG->>DB: Commit status only after verified ACK
    DB-->>App: New status; UI displays localized text
```

**RTL là presentation state.** Không thay stable operation IDs, API payload, account ownership, DB migrations hoặc authorization rules chỉ vì language changed. App có thể cần recreate Activity/scene nhưng phải **khôi phục draft/focus/scroll**. Worker và server luôn xử lý cùng canonical account/data.

### 10.5. Thông báo nền và deep links

Một push khi app ở background có thể chứa text Arabic lẫn mã `INV-...`:

- Backend gửi message localized theo preference/source nếu có và privacy policy, hoặc app localize khi có context.
- Token/notification permission/recipient không phụ thuộc RTL.
- BiDi isolation cho mã trong text nhưng **không đổi deep link URI**.
- Notification actions như “Xem”/“Bỏ qua” cần labels localized; OS có thể đặt action buttons khác nhau.
- Deep link mở đúng phiếu bằng canonical ID, không trim bidi marks như business input nếu có nguy cơ spoofing.
- Nếu user đã logout, không render sensitive receipt info cho account cũ.

**Push arrival không đồng nghĩa tác vụ nền đã chạy**; iOS/Android OS có background limits, không gắn language change với retry network vô điều kiện.

### 10.6. Quyền camera, vị trí và ảnh

Permission request strings phải được dịch và đúng mục đích, nhưng việc xin quyền không phụ thuộc hướng lật:

- Android/iOS hệ thống có dialog theo OS locale hoặc app localization, app không được giả tự vẽ native permission prompt.
- Denied/limited/restricted/revoked states có UX translated và RTL-aware.
- Camera overlay, photo picker/image thumbnail geometry không mirror ảnh.
- Location map/heading E/W giữ nguyên nghĩa vật lý.
- Background location/audio/notifications cần permission đã được cấp, không bật thêm khi đổi locale.
- Privacy disclosure/consent UI phải rõ trong RTL và VoiceOver/TalkBack, không được “giấu” nút từ chối bằng layout.

### 10.7. Accessibility focus/order khác visual flipping

| Nội dung | Visual RTL | Trình đọc màn hình |
|---|---|---|
| Header → main content → action | Thường mirror horizontal placement | Focus theo flow và semantic order |
| Back/Next button | Icon có thể mirror | Label “Quay lại/Tiếp”, không chỉ hình |
| Multi-line Arabic note | RTL base text | Đọc đúng language annotation |
| SKU `INV-...` trong Arabic | LTR-isolated run | Đọc mã đúng thứ tự, có pause |
| 1,250.75 USD | Locale-aware format | Đọc số và đơn vị có nghĩa |
| Map compass | Không mirror physical | Direction E/W thực |
| Offline pending chip | Leading/trailing theo UI | Thông báo “12 phiếu đang chờ”, không “đã đồng bộ” |

Một view tree RTL đẹp nhưng VoiceOver/TalkBack đi từ footer sang header, đọc CTA trước price/trial terms hoặc đọc sai dấu âm là **lỗi accessibility/commerce nghiêm trọng**. Kiểm bằng assistive tech thật, không chỉ automated accessibility checker.

### 10.8. Tests chống mất dữ liệu khi RTL được bật

Phải có regressions:

- Change en→ar khi đang nhập phiếu, không mất value.
- Force RTL khi WorkManager/BGTask đang pending, không duplicate upload.
- Logout A, login B sau khi đổi locale, không hiện phiếu A của B.
- Copy/paste canonical SKU và scan QR khi UI RTL.
- Undo/sửa phiếu giữa mixed-direction note.
- Restore app từ process death/memory pressure, đúng id và trạng thái.
- Network lỗi 503, báo pending text Arabic đúng, không báo SYNCED giả.
- Backend signed request/token/idempotency bất biến qua locale change.

### 10.9. Không biến việc tắt RTL thành hotfix data

Nếu phát hiện UI RTL làm nút xóa nhầm vị trí, có thể tạm **không mở feature locale Arabic** với bản phát hành mới hoặc dùng bản sửa; nhưng **không sửa account/receipt data bằng cách đảo mã** để chữa. Nếu đã gây giao dịch sai, cần **business recovery/incident response** riêng, không chỉ chuyển UI trở lại English.

## 11. Kiến trúc, lộ trình triển khai và tiêu chí chấp nhận RTL

### 11.1. Thiết kế hướng trong design system

Thay vì mỗi màn hình tự hỏi `if arabic`, đặt các quy tắc ở **design system và platform framework**:

```text
Design tokens:
  spacing.leading / spacing.trailing (semantic)
  icon.navigation.back / next (semantic)
  text.alignment.natural / start / end
  content.preservePhysicalDirection for map/media/signature
  data.identifierCanonicalRepresentation for SKU/QR/OTP

Runtime:
  Android effective Configuration.layoutDirection /
  Compose LocalLayoutDirection

  iOS UIView.effectiveUserInterfaceLayoutDirection /
  SwiftUI Environment.layoutDirection

Data:
  domain models, DB, offline queues and API independent
  from presentation direction.
```

Không tạo **một hàm `mirrorEverything()`** áp lên toàn app. Design tokens mới có thể dự phòng LTR/RTL mà không tạo data migration.

### 11.2. Quy tắc quyết định cho asset

Một enum/hàm business-free có thể giúp review:

```kotlin
enum class DirectionalAssetKind {
    READING_FLOW,   // Back/Next semantics
    PHYSICAL,       // Compass/route/cardinal direction
    MEDIA,          // Play/fast-forward/timeline
    BRAND_OR_DATA,  // Logo, QR, photo, scanned receipt
    NEUTRAL         // Symmetric icon
}

enum class AssetBehavior { MIRROR_FOR_RTL, PRESERVE_ORIENTATION }

fun assetBehavior(
    kind: DirectionalAssetKind,
    isRtl: Boolean
): AssetBehavior =
    when (kind) {
        DirectionalAssetKind.READING_FLOW ->
            if (isRtl) AssetBehavior.MIRROR_FOR_RTL
            else AssetBehavior.PRESERVE_ORIENTATION
        DirectionalAssetKind.PHYSICAL,
        DirectionalAssetKind.MEDIA,
        DirectionalAssetKind.BRAND_OR_DATA,
        DirectionalAssetKind.NEUTRAL ->
            AssetBehavior.PRESERVE_ORIENTATION
    }
```

**Đây là policy sample về asset tự vẽ**, không thay behavior của Android `autoMirrored`/UIKit `semanticContentAttribute`/SwiftUI system icons. Nếu framework đã mirror, việc áp thêm chính sách có thể gây **double flip**. Ý nghĩa “MEDIA” có thể có ngoại lệ qua product research; **không biến enum minh họa thành quy luật nền tảng tuyệt đối**.

### 11.3. Contract cho chuỗi dữ liệu vs chuỗi hiển thị

```text
Canonical model:
  Receipt(id: "INV-2026-0042", amountMinor: 125075, currency: "USD")

Presentation service:
  formatAmount(125075, "USD", locale)
  wrapIdentifierForMixedText("INV-2026-0042", baseDirection)
  localizeReceiptStatus(PENDING, count, locale)

UI:
  uses semantic leading/trailing and intrinsic content.

Persistence/Network:
  receives exact canonical model, never a reversed display string.
```

**Quan trọng:** `amountMinor: 125075` với USD được hiểu là 1.250,75 USD theo 2 decimal places trong **ví dụ này**; currency fraction digits không cố định 2 cho mọi currency. App financial phải có hợp đồng về minor units/precision/FX.

### 11.4. Chọn phạm vi hỗ trợ theo rủi ro

| Mức ưu tiên | Luồng | Tiêu chí |
|---|---|---|
| P0 | Đăng nhập/tài khoản, phiếu, gửi dữ liệu, xác nhận xóa/thanh toán | Không nhấn nhầm, không mất dữ liệu, không leak |
| P1 | Forms, search, giao dịch, thông báo, permissions | Usability + accessibility |
| P1 | QR/barcode, camera, maps | Preserve physical/identity correctness |
| P2 | Charts, reporting, PDF/export | Có semantic review và dữ liệu chính xác |
| P2 | Marketing/empty states/onboarding | Localization quality và layout |
| P3 | Animations/trang trí | Không double flip, không che nội dung |

Nếu bản release không thể kiểm một **P0 flow**, đừng chỉ dựa vào phần trăm screenshot PASS chung để tuyên bố hỗ trợ RTL sẵn sàng.

### 11.5. Giữ lựa chọn language và phân vùng tài khoản

Với multi-account enterprise app:

- Nếu language preference là **per user**, gắn cache theo account đúng, clear/re-evaluate khi logout/login.
- Nếu là **per device/app**, giải thích UI setting áp dụng cho mọi người dùng trên máy.
- Không dùng country/GPS để ghi lại language choice.
- Khi có conflicting system vs in-app language, xác định precedence và lưu preference hợp lệ.
- Người dùng đã lưu dữ liệu offline vẫn thấy cùng phiếu sau khi đổi locale.
- Store display name/permission descriptions/notifications có localization theo target/app rules, không phụ thuộc một flag ngẫu nhiên.

### 11.6. Kế hoạch rollout RTL có khả năng dừng

Một quy trình giả định:

```text
0. Confirm product need, target script/locales and acceptance.
1. Inventory UI components, directional assets and canonical identifiers.
2. Refactor start/end and leading/trailing.
3. Localize strings, plurals, numbers, dates and semantics.
4. Test forced RTL/pseudolanguage + actual native locale.
5. Test P0 offline/data/security and accessibility on devices.
6. Pilot to a scoped eligible group (e.g., 5% in a fictional plan).
7. Observe UI completion, errors, support reports, data integrity.
8. Expand only with approved gate; keep LTR regressions.
9. Remove temporary workarounds after stable rollout and QA.
```

Một **feature flag chọn language/RTL rendering** có thể giảm blast radius trong app nếu nhánh OFF an toàn, nhưng **không thể sửa code layout đã cài ở máy bằng cách chỉ đổi JSON remote config** nếu không có đường fallback. Khi phát hiện cross-account data leak hoặc payment amount sai, cần backend/security incident response và hotfix, không đơn thuần tắt nút ngôn ngữ.

### 11.7. Observability cho RTL sau phát hành

Theo dõi **privacy-safe, consent-aware** metrics:

| Metric | Định nghĩa | Vì sao có ích |
|---|---|---|
| RTL active sessions | Sessions với effective layout direction RTL / eligible observed sessions | Biết mức tiếp xúc thực |
| Locale switch success | Language change hoàn tất không mất draft / attempted changes | Đo lifecycle |
| P0 task completion | Verified successful business operations / eligible attempts | Đo khả dụng |
| Mis-tap/undo proxy | Synthetic QA hoặc telemetry phù hợp quyền riêng tư | Chẩn đoán position confusion |
| Form validation errors | Error rates phân theo field/locale | Dấu thập phân/OTP |
| Accessibility blockers | Confirmed TalkBack/VoiceOver failures | Hard gate với P0 |
| Copy/scan fidelity | Correct canonical ID round-trips / tested IDs | Không phá dữ liệu |
| RTL crash/ANR/hang | App-specific metrics với cùng denominators | Đo rủi ro OS/device |
| Support tickets | RTL-related cases / active RTL accounts | Theo dõi chất lượng |
| Screenshot regressions | Diff count có review / expected screenshots | Phát hiện layout |

Không ghi nội dung người dùng, số phiếu thật, ảnh, GPS hay tokens chỉ để phân tích direction. **RTL support không đòi tracking**; user privacy/analytics opt-out vẫn có hiệu lực.

### 11.8. Điều kiện STOP cho pilot

Các hard signals đáng quan tâm:

- Thao tác Xóa/Gửi/Thanh toán nhầm vì vị trí nút.
- Confirmed sai amount/dấu âm/currency, dữ liệu API bị biến đổi.
- SKU/QR/OTP copy/scan sai khác canonical.
- Screen reader đọc không được payment terms/consent, hoặc focus gây thao tác ngoài ý muốn.
- Một dòng offline PENDING bị xóa/sync vào nhầm account do language switch.
- Map compass/route bị mirror khiến chỉ sai hướng địa lý.

Không bình quân các hard blockers theo “99% màn hình PASS” rồi tiếp tục rollout. Với visual minor defects, dùng triage theo severity; với data/security hard FAIL phải xử lý trước mở rộng.

### 11.9. Phân biệt kiểm thử hướng và kiểm thử bản dịch

| Loại kiểm thử | Có thể bắt được | Không đủ để chứng minh |
|---|---|---|
| Android Force RTL với English | Hardcoded left/right, spatial issues | Arabic translation và glyph shaping |
| SwiftUI forced rightToLeft preview | Semantic layout mismatch | iOS locale/system full flow |
| Xcode RTL Pseudolanguage | Layout/typography stress | Tính tự nhiên của Arabic grammar |
| ar/he/fa locale trên emulator | Font, digits, UI strings | Tất cả device/accessibility |
| Native-language reviewer | Ngữ pháp, context, biểu tượng | Backend canonical integrity |
| End-to-end offline tests | Data persistence/operation IDs | Chất lượng bản dịch |
| Assistive tech manual tests | Focus/readout | Mọi OS/SDK variants |

**Không dùng một loại test để thay loại khác**. Đây là lý do định nghĩa “RTL-ready” khác “RTL-supported”.

### 11.10. Hợp đồng chấp nhận một màn hình

Mỗi screen nên có:

```yaml
# Ví dụ checklist specification, không phải Android/iOS config API.
screen: receipt_editor
targets: [android, ios]
supportedLocales: [en, vi, ar, he]
layoutSemantics:
  formAnchors: leading_trailing
  backNavigation: framework_directional
  invoiceId: canonical_ltr_inline_bidi
  cameraPreview: preserve_physical_orientation
  mapCompass: preserve_physical_orientation
dataInvariants:
  idMustRemainExact: true
  amountMustRemainNumeric: true
  pendingOfflineDraftSurvivesLocaleSwitch: true
accessibility:
  readingOrder: user_task_order
  actionableLabelsLocalized: true
  largeTextTested: true
release:
  androidForceRtl: required_diagnostic
  iosRtlPseudolanguage: required_diagnostic
  actualArabicDevice: required_before_official_support
  unknownOrHardFailure: blocks_localized_launch
```

Một hợp đồng như vậy cho QA biết **mục gì mirror và mục gì bất biến**, tránh tranh luận “tất cả mọi thứ phải đảo vì đây là màn hình Arabic”.

## 12. Ma trận 100 mục tiêu kiểm thử RTL trên Android và iOS

Các mã `RTL-001` đến `RTL-100` là **mục tiêu kiểm thử/kiểm toán, không phải khẳng định tests đã chạy**. Một mã có thể tương ứng nhiều assertions trên Android/iOS/OS versions. Với mỗi case, QA ghi: **test build, screen, app/device locale, effective layout direction, data fixture canonical, actual vs expected, screenshot/video/accessibility evidence, owner, PASS/FAIL/UNKNOWN/N/A có lý do**. Các mã được nhóm theo rủi ro; một lỗi dữ liệu/permission/P0 không được bỏ qua chỉ vì tổng pass rate cao.

### 12.1. Quyết định hỗ trợ, locale và cấu hình

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-001 | User chọn English khi ở quốc gia dùng Arabic | UI English LTR nếu đó là effective app language |
| RTL-002 | User chọn Arabic trong app có hỗ trợ chính thức | App RTL + bản dịch phù hợp |
| RTL-003 | Locale RTL nhưng translation chưa phát hành | Không quảng bá hỗ trợ giả; fallback nhất quán |
| RTL-004 | Chuyển English→Arabic đang mở app | State/business data được giữ |
| RTL-005 | Chuyển Arabic→English | Không còn forced RTL sai khi LTR |
| RTL-006 | Account A có per-user language khác B | Scoped preference, không cross-account leak |
| RTL-007 | App locale và system locale khác nhau | Effective direction theo supported app setting |
| RTL-008 | Fresh install không có user preference | Tôn trọng system/app language policy |
| RTL-009 | Force RTL với English là diagnostic | Bắt layout lỗi, không claim Arabic translation PASS |
| RTL-010 | Unsupported locale/unknown script | Fallback không làm app crash hoặc hỏng dữ liệu |

### 12.2. Android Views và resources

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-011 | Manifest RTL support được bật cho build hỗ trợ | Effective Android RTL đúng |
| RTL-012 | XML marginLeft thay vì marginStart | Snapshot phát hiện lệch reading flow |
| RTL-013 | TextView gravity start dưới Arabic | Canh semantic start |
| RTL-014 | `textDirection=firstStrong` với Arabic/Latin | Paragraph direction hợp context |
| RTL-015 | ConstraintLayout start/end anchors | Icon/label đúng vị trí |
| RTL-016 | `layout-ldrtl` resource khi cần | Android chọn đúng direction resource |
| RTL-017 | `drawable-ldrtl`/autoMirrored directional icon | Back/Next đúng semantics, không double flip |
| RTL-018 | Logo/barcode accidental autoMirrored | FAIL, giữ visual/data identity |
| RTL-019 | Dialog/toast View ngoài normal hierarchy | Direction lấy từ correct context |
| RTL-020 | Android per-app language switch recreate Activity | View state và drafts không mất |

### 12.3. Android Compose và interactions

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-021 | `LocalLayoutDirection.Ltr` preview | Semantic layout LTR |
| RTL-022 | `LocalLayoutDirection.Rtl` preview | Semantic layout RTL |
| RTL-023 | `Modifier.padding(start/end)` | Vị trí đúng sau layout switch |
| RTL-024 | Row item order từ logical data | Không reverse data hai lần |
| RTL-025 | LazyRow/pager scroll item đầu trong RTL | Stable item IDs, expected leading edge |
| RTL-026 | `reverseLayout=true` kết hợp RTL | Không double-reverse |
| RTL-027 | Compose recomposition sau locale change | Không gửi hai phiếu/submit lại |
| RTL-028 | AndroidView bọc legacy EditText | Mixed-direction input không bị hỏng |
| RTL-029 | Compose screenshot ở font scale lớn | Không overlap/truncate P0 |
| RTL-030 | TalkBack icon/button đọc theo task order | Action label localized |

### 12.4. UIKit và Auto Layout

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-031 | Leading/trailing anchors với RTL | View positions semantic đúng |
| RTL-032 | Legacy left/right anchors trong form | Screenshot phát hiện sai |
| RTL-033 | UILabel natural alignment | Arabic và English paragraph đúng |
| RTL-034 | Stack view/directional margins | Không đổi thứ tự business data |
| RTL-035 | `semanticContentAttribute.unspecified` | Automatic direction where supported |
| RTL-036 | `semanticContentAttribute.playback` | Media controls không bị lật sai |
| RTL-037 | `semanticContentAttribute.spatial` | Compass/D-pad giữ physical semantics |
| RTL-038 | Forced RTL dùng trong test preview | Không bị giữ ở production root |
| RTL-039 | Custom UIButton Back/Next icon | Semantics đúng, không double flip |
| RTL-040 | iPad split view/rotation | Constraints và hit-target ổn |

### 12.5. SwiftUI và accessibility

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-041 | SwiftUI `layoutDirection=rightToLeft` preview | Leading/trailing tự đáp ứng |
| RTL-042 | SwiftUI `locale=ar` với actual localized strings | Không dùng literal English giả |
| RTL-043 | `VStack(alignment:.leading)` | Align đúng start trong effective direction |
| RTL-044 | Custom chevron “Next” | Points right LTR/left RTL nếu là reading flow |
| RTL-045 | SF Symbol/framework icon auto-mirror | Không mirror lần thứ hai |
| RTL-046 | User đang nhập form khi language switch | `@FocusState` và draft hợp lệ |
| RTL-047 | UIKit wrapper trong SwiftUI | Direction bridge và lifecycle đúng |
| RTL-048 | iOS scene restored sau process death | Cùng canonical receipt IDs |
| RTL-049 | VoiceOver đọc Arabic title + Latin SKU | Mixed-language output rõ |
| RTL-050 | Dynamic Type/Accessibility Bold Text | Không cắt CTA/permission terms |

### 12.6. Unicode BiDi, identifier và security

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-051 | Arabic sentence chứa `INV-2026-0042` | LTR ID giữ đúng logical order |
| RTL-052 | BidiFormatter display-only wrapping | Không lưu marks vào DB ID |
| RTL-053 | URL/email trong Arabic help text | Không hỏng dấu chấm/slash/copy |
| RTL-054 | Dấu âm/ngoặc trong mixed-direction sentence | Đúng numerical/semantic meaning |
| RTL-055 | FSI/LRI/RLI/PDI balanced isolation | Không rò direction sang phần kế |
| RTL-056 | LRM/RLM insert ngoài policy | Không ghi invisible marks vào API payload |
| RTL-057 | User filename chứa RLO/LRO spoofing | Validated metadata, safe warning |
| RTL-058 | Copy/paste identifier từ RTL vào LTR form | Exact canonical bytes |
| RTL-059 | Unicode combining marks/diacritics | Không cắt giữa grapheme, shaping đúng |
| RTL-060 | Search/DB sort SKU | Không dùng visual order để so IDs |

### 12.7. Formatting, font, plurals và nội dung

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-061 | Giá 1250.75 USD ở Arabic locale | Format phù hợp, amount/currency bất biến |
| RTL-062 | Chuyển VN/US Arabic digits formatting | Round-trip numeric value đúng |
| RTL-063 | Nhập decimal separator theo locale | Parse đầy đủ, không parse một phần |
| RTL-064 | Ngày 05/06/2026 ambiguous | Locale/format/timezone rõ |
| RTL-065 | 09:30–10:45 trong RTL | Time order đúng, dấu gạch không đảo nghĩa |
| RTL-066 | Arabic plural count 0/1/2/3/11/100 | CLDR-based forms phù hợp |
| RTL-067 | Long Arabic translation + text scale | No clipping/overlap |
| RTL-068 | Font Arabic diacritics/ligatures | Shaping đúng trên thiết bị thật |
| RTL-069 | Tên kho Hebrew + SKU Latin | BiDi mixed runs đúng |
| RTL-070 | Địa chỉ/phone + country code | Canonical contact data, localized presentation |

### 12.8. Iconography, media, map, camera và gesture

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-071 | Back arrow RTL | Mirror/navigation correctly |
| RTL-072 | Video play/rewind/fast-forward | Không đảo chức năng |
| RTL-073 | Timeline scrubber | Theo media convention, không biến thời gian |
| RTL-074 | Camera preview/crop overlay | Sensor coordinate mapping chính xác |
| RTL-075 | QR/barcode screenshot và scan | Payload không đổi qua RTL |
| RTL-076 | Chữ ký ảnh/receipt thumbnail | Pixel orientation không bị mirror |
| RTL-077 | Map compass + N/E/S/W | Giữ hướng địa lý |
| RTL-078 | Chart time axis + tooltip | X/Y/data ordering nhất quán |
| RTL-079 | Custom swipe-to-next | Semantic index/gesture đúng |
| RTL-080 | Logo/brand wordmark | Không mirror sai branding |

### 12.9. Offline, tài khoản, quyền và accessibility

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-081 | 12 PENDING receipts, đổi language offline | Vẫn 12 records PENDING |
| RTL-082 | Background upload khi app RTL | Same operation ID + backend ACK |
| RTL-083 | A logout, B login sau chuyển language | Không lộ receipts/account A |
| RTL-084 | Permission camera denied Arabic UI | Message/buttons đúng quyền và locale |
| RTL-085 | Photo picker limited selection | Không tự đọc toàn thư viện |
| RTL-086 | Location map RTL và reduced accuracy | Không báo precise giả |
| RTL-087 | Push Arabic message + Latin ID | Đúng notification/deep link canonical |
| RTL-088 | TalkBack focus và action order | Không focus CTA trước required terms |
| RTL-089 | VoiceOver order/payment terms | Đọc đúng giá/dấu âm/chu kỳ |
| RTL-090 | App restored từ backup/iOS scene/Android process | Draft/locale/pending state không sai |

### 12.10. Release, đo lường và bảo trì

| ID | Tình huống | Oracle |
|---|---|---|
| RTL-091 | Screenshot test LTR baseline sau thêm RTL | Không regress LTR |
| RTL-092 | Force RTL/Pseudolanguage pass nhưng Arabic text lỗi | Support gate vẫn FAIL |
| RTL-093 | UI RTL xuất hiện lỗi che nút Xóa | P0 BLOCKED, rollout không mở rộng |
| RTL-094 | Arabic-specific crash/ANR segmented metrics | Tử số/mẫu số/cửa sổ nhất quán |
| RTL-095 | Nâng SDK Map/Chart/Camera | Re-review mirroring semantics |
| RTL-096 | RTL locale enabled cho 5% pilot | Exposure và activation được đo đúng |
| RTL-097 | Test 99/100 PASS, canonical SKU copied wrong | Hard FAIL despite score |
| RTL-098 | Rollback UI direction config | Không tự xóa dữ liệu/gỡ binary |
| RTL-099 | Native-language/accessibility reviewer chưa sign-off | UNKNOWN, chưa claim full support |
| RTL-100 | Đóng release | Ghi exact build, locales, canonical tests, QA, screenshot, owner và incident rollback plan |

### 12.11. Gợi ý lựa chọn test theo rủi ro

| Giai đoạn | Tập ưu tiên |
|---|---|
| Pull request | Start/end lint review, pure logic tests, BiDi identifier fixtures, no implicit string reversal |
| UI/nightly | Android Force RTL, SwiftUI RTL preview, screenshot main screens, dynamic text |
| Integration | Offline outbox, account switching, QR/OTP, localized format and API canonical equality |
| Pre-release | Native Arabic/Hebrew review on devices, TalkBack/VoiceOver, permissions, accessibility and maps |
| Pilot | Feature eligibility, error/copy fidelity/critical task metrics by effective layout direction |
| Incident | Stop scope, fallback/hotfix, data recovery and LTR regression |
| Maintenance | New SDK/OS/font versions, translation review, retired assets and long-term support |

**Một mục PASS phải có oracle đúng**: “screenshot đã RTL” chưa đủ khi tài liệu bị mirror, giá sai currency, hoặc QR scan ra payload khác. Test visual, domain và accessibility phải kết hợp.

## 13. Bài thực hành: sáu nhánh độc lập, có phép tính và quyết định

### 13.1. Quy ước và phạm vi

Các nhánh **A–F độc lập hoàn toàn**. Không cộng số components nhánh A vào nhánh D, không cộng người dùng nhánh B với receipt nhánh F. Tất cả số liệu, threshold, app builds, thời lượng pipeline là **giả định để luyện**, không phải chuẩn Apple/Android hoặc số liệu thật. Đơn vị cần nêu rõ: **components, users, sessions, receipts, checked IDs, minutes, pass/fail cases**.

```text
Percentage = numerator / matching denominator × 100%.
Known-case pass = PASS / (PASS + FAIL) × 100%.
In-scope pass = PASS / required in-scope items × 100%.
Unknown is not N/A.
Relative rate multiplier = new rate / baseline rate.
Independent CI lanes critical path = shared + max(lanes) + trailing.
```

**Một lỗi hard về mã chứng từ, tiền, GPS, privacy, cross-account data hoặc accessibility thao tác thiết yếu có thể chặn release dù 99% visual tests PASS.**

### 13.2. Nhánh A — Phân loại 60 thành phần UI trước triển khai

Một nhóm UI audit **60 components độc lập** trong app Kho Di Động để chuẩn bị Arabic:

| Loại đã xác định | Số components | PASS | FAIL |
|---|---:|---:|---:|
| Nên mirror theo reading flow | 32 | 28 | 4 |
| Phải giữ physical/data orientation | 12 | 11 | 1 |
| Nội dung hỗn hợp cần BiDi isolation | 8 | 6 | 2 |
| Giá/ngày/đơn vị cần locale formatting | 5 | 4 | 1 |

Ngoài ra **3 components chưa xác định được semantics** vì thiếu owner, ghi **UNKNOWN**. Các nhóm loại trừ nhau theo cách phân loại đề. Trong **một FAIL của nhóm phải giữ orientation**, QA xác nhận **bitmap barcode đã bị mirror** và scanner kiểm thử không đọc ra đúng mã. Các FAIL khác là lệch vị trí/copy/dấu câu theo nhóm; không có dữ liệu tài chính.

Câu hỏi:

1. Có bao nhiêu components đã xác định semantics, bao nhiêu UNKNOWN?
2. Tổng PASS và FAIL đã có bằng chứng?
3. PASS rate trong **57 components đã phân loại**?
4. Verified PASS trên **tất cả 60 components**?
5. Tỷ lệ FAIL trong 57 đã đánh giá?
6. Có được coi 3 UNKNOWN là N/A để mở release không?
7. Cần xử lý barcode FAIL thế nào? Flag/layout mirror có đủ không?
8. Vì sao không dùng một global `flipHorizontal()` để sửa cả 60?

### 13.3. Nhánh B — Pilot RTL và stop conditions

Ứng dụng có **12.000 eligible accounts** cho một chương trình pilot Arabic. Team được phê duyệt bật RTL cho **15% accounts**, giả định assignment đúng tuyệt đối 15%:

- **1.440** trong nhóm được bật đã được quan sát activate UI RTL.
- **1.080** trong 1.440 đã hoàn thành ít nhất một lần mở/điền form phiếu quan trọng (unique active accounts trong cửa sổ).
- **27 accounts** trong nhóm 1.080 gặp **form validation failure liên quan RTL**.
- QA còn xác nhận **3 accounts bị thay đổi raw SKU sau copy/paste** (có bằng chứng canonical mismatch, thuộc nhóm 1.080, không cần giả có overlap với 27).

Policy giả định:

- **PAUSE** nếu tỷ lệ form validation failure trên **users thực dùng form** **lớn hơn 1%**.
- **PAUSE ngay** nếu có **≥1 confirmed canonical data corruption**.
- Tăng từ 15% lên **40%** cần approval mới; hiện **chưa có**.

Câu hỏi:

1. 15% và 40% tương ứng bao nhiêu eligible accounts?
2. Activation share trên assigned 15%?
3. Form-use share trên 1.440 đã activate?
4. Validation failure rate trên 1.080 form users?
5. Confirmed SKU corruption affected share trên 1.080?
6. Có được mở 40%? Nêu từng hard/soft gate.
7. Tại sao không dùng all 12.000 eligible để tính tỷ lệ lỗi của form đã dùng?
8. Tắt UI RTL có tự phục hồi 3 SKU bị corrupt trong backend không?

### 13.4. Nhánh C — BiDi render khác canonical copy/paste

QA dùng **250 synthetic receipt IDs** được lưu canonical và thử ở màn hình Arabic. Kết quả:

- **18 IDs** hiển thị thứ tự/dấu câu sai trên screenshot.
- **5 IDs** khi người dùng copy từ UI thì **không bằng bytes canonical** (bao gồm control characters hoặc thứ tự đã bị biến đổi).
- **3 IDs** thuộc **cả hai nhóm** trên.
- Các nhóm còn lại không có lỗi được phát hiện trong bộ test này.

Assume tất cả 250 được test đủ cả display lẫn clipboard. Chính sách: **bất kỳ confirmed canonical copy mismatch nào là hard blocker** vì app quét/đồng bộ phiếu.

Câu hỏi:

1. Tỷ lệ visual display defects?
2. Tỷ lệ canonical clipboard corruption?
3. Có bao nhiêu IDs lỗi **ít nhất một loại** (dùng inclusion–exclusion)?
4. Tỷ lệ unique affected IDs trên 250?
5. Có bao nhiêu IDs chỉ lỗi hiển thị, chỉ lỗi copy, lỗi cả hai?
6. Có bao nhiêu IDs PASS cả hai dạng kiểm tra?
7. Được sửa bằng cách đảo raw ID trong Room/Core Data không?
8. Phân biệt phương án fix presentation với phương án fix canonical copy/API.

### 13.5. Nhánh D — Kiểm tra accessibility 40 màn hình

Một scope có **40 screens** dự kiến test với TalkBack hoặc VoiceOver:

- **24 screens** đã đạt tất cả checks trong scope (**PASS**).
- **8 screens** đã có lỗi được xác minh (**FAIL**).
- **6 screens** chưa chạy đủ assistive technology tests (**UNKNOWN**).
- **2 screens** ngoài scope theo tài liệu, được phê duyệt **N/A có chứng cứ**.

Trong 8 FAIL có một **payment confirmation screen** mà screen reader đọc sai vị trí dấu âm của số tiền, khiến người dùng có thể hiểu sai số phải trả. Policy: toàn bộ màn hình P0 cần PASS; unresolved UNKNOWN không tự đạt.

Câu hỏi:

1. Có bao nhiêu required in-scope screens?
2. Verified PASS rate trên in-scope?
3. Known-case PASS rate trên màn hình có verdict PASS/FAIL?
4. Tỷ lệ overall satisfied gồm PASS + N/A trên 40?
5. Tỷ lệ đã có verdict PASS/FAIL trong 38 in-scope (test coverage)?
6. Có được lấy kết quả screenshot visual để đổi 6 UNKNOWN thành PASS?
7. Vì sao payment confirmation là hard blocker dù 24 màn hình khác PASS?
8. Cần kiểm accessibility ngoài label nội dung những gì?

### 13.6. Nhánh E — Critical path của bộ kiểm thử RTL đa nền tảng

CI/QA pipeline của một bản release, thời gian **giả định**:

```text
Common fixture/locale preflight:                4 phút

Three independent lanes, enough runners:
  Android Force RTL + Compose UI tests:        14 phút
  iOS RTL pseudolanguage + SwiftUI tests:     22 phút
  Native Arabic language/accessibility review:18 phút

After ALL lanes complete:
  Integrated data/QR/offline audit:             6 phút
  Scoped release approval:                      5 phút
  Controlled rollout stage:                     3 phút
```

Khi chỉ có một runner/reviewer tài nguyên chia sẻ, ba lanes bắt buộc chạy tuần tự, các bước khác không đổi. Một cải tiến giảm **iOS lane từ 22 còn 12 phút**, không đổi 14 phút Android hay 18 phút native review. Giả định **không có queue, retry, network delay hoặc setup khác**.

Câu hỏi:

1. Wall-clock baseline khi ba lanes chạy song song?
2. Wall-clock nếu ba lanes tuần tự?
3. Song song tiết kiệm bao nhiêu phút và % so baseline tuần tự?
4. Critical lane ban đầu?
5. Sau tối ưu iOS còn 12 phút, critical lane mới và wall-clock song song mới?
6. Tối ưu tiết kiệm bao nhiêu phút trên pipeline song song?
7. Vì sao không bỏ lane native-language review nếu Force RTL và pseudolanguage PASS?
8. Nếu QR/canonical audit FAIL, pipeline có được publish vì ba lanes PASS không?

### 13.7. Nhánh F — Đổi locale khi phiếu ngoại tuyến đang chờ

App có **460 logical receipts**, mỗi receipt có **stable unique operation ID**:

- Local UI đang ghi **140 SYNCED** và **320 PENDING**.
- Trong 320 PENDING, backend đã **commit đúng 12 logical receipts** nhưng ACK mất; **308 chưa từng commit**.
- Sau đó user đổi language từ English sang Arabic khi offline, màn hình RTL bật. **Không có business migration được phép thực hiện bởi language change**.
- Backend có idempotency theo `(account, operationId)`. Khi trở lại online, trước tiên app **reconcile 12 lost ACK** rồi sau khi có policy cho phép sẽ gửi **308 chưa commit** đúng một lần và nhận ACK.
- Implementation sai **tạo thêm 12 operation IDs khác cho 12 lost ACK** khi đồng bộ lại, backend không nhận ra duplicates và chấp nhận 12 records mới. Giả định tất cả 308 genuine new operations vẫn commit.

Câu hỏi:

1. Trước đổi locale, số local SYNCED/PENDING/TOTAL?
2. Backend đã commit bao nhiêu unique receipts trước đổi locale?
3. Khi reconcile 12 mất ACK (chưa commit 308 mới), local SYNCED/PENDING?
4. Sau recovery **đúng**, local SYNCED/PENDING và backend records?
5. Nếu implementation sai tạo IDs mới, backend records tổng cộng và số duplicates?
6. Có được delete 320 PENDING khi bật RTL không?
7. Những thuộc tính dữ liệu nào phải giữ bất biến qua language change?
8. Nêu regression tests trên Android/iOS cho process death, account switch, barcode và negative amount.

### 13.8. Hồ sơ học viên cần nộp

1. **RTL scope document**: locales/scripts, mức resilient/supported, P0 screens, non-goals.
2. **Component inventory**: mirror/keep/BiDi/locale format/unknown, owner và verdict.
3. **Android sample** gồm `supportsRtl`, View start/end, Compose `LocalLayoutDirection` và BidiFormatter.
4. **iOS sample** gồm Auto Layout leading/trailing, UIKit semanticContentAttribute, SwiftUI RTL preview.
5. **Canonical data test** cho receipt IDs, SKU, QR, amount, GPS, timestamps, offline operation IDs.
6. **Accessibility/screenshot test plan** có locale thật và pseudolanguage/Force RTL, large font, VoiceOver/TalkBack.
7. **Đáp án A–F độc lập** với công thức, mẫu số, thời gian và release decisions.
8. Ít nhất **4 layout tests, 4 mixed-text/identifier tests, 4 input/accessibility tests, 4 offline/media tests và 2 release hard gates** trong `RTL-001`..`RTL-100`.

## 14. Đáp án và tự đối chiếu sáu nhánh

### 14.1. Nhánh A — 49/57 components PASS, barcode vẫn chặn release

```text
All components = 60.
Known semantics = 32 + 12 + 8 + 5 = 57.
UNKNOWN = 3.

Verified PASS:
  28 mirrored + 11 preserved + 6 BiDi + 4 locale formatted
  = 49 components.

Verified FAIL:
  4 mirrored + 1 preserve + 2 BiDi + 1 format
  = 8 components.

Check: 49 PASS + 8 FAIL + 3 UNKNOWN = 60 total.

Known-case PASS:
  49 / (49 + 8) × 100
  = 49 / 57 × 100 ≈ 85.96%.

Verified PASS over all:
  49 / 60 × 100 ≈ 81.67%.

Confirmed FAIL among classified:
  8 / 57 × 100 ≈ 14.04%.

UNKNOWN share:
  3 / 60 × 100 = 5.00%.
```

**Release gate = BLOCKED/FAIL** vì có **confirmed barcode mirroring** làm scan sai và **3 UNKNOWN** chưa có owner/semantics. Không chuyển UNKNOWN sang N/A để làm tỷ lệ đẹp. Barcode fix là **giữ nguyên pixels/payload**, tách control lật hướng cho icon/navigation và **regression test scan round-trip**. Không có lý do áp `flipHorizontal()` cho tất cả 60 vì mỗi loại có semantics khác: reading flow, physical image, BiDi text và numeric formatting.

### 14.2. Nhánh B — Pilot 15% được bật, 2,5% lỗi form + 3 corrupt IDs

```text
Eligible accounts = 12,000.

Approved 15% cohort:
  12,000 × 0.15 = 1,800 accounts.

Proposed 40% cohort:
  12,000 × 0.40 = 4,800 accounts.

Activated RTL share among assigned:
  1,440 / 1,800 × 100 = 80.00%.

Form users among activated:
  1,080 / 1,440 × 100 = 75.00%.

Form validation failure among form users:
  27 / 1,080 × 100 = 2.50%.

Confirmed canonical SKU corruption among form users:
  3 / 1,080 × 100 ≈ 0.2778% ≈ 0.28%.
```

**Không mở 40%** do ba lý do **độc lập**:

1. **2,50% > 1%** threshold form validation failure trong đề.
2. **3 confirmed corrupt SKUs** vi phạm hard gate dù rate chỉ khoảng 0,28% của form users.
3. Chưa có **scoped approval** mở 15%→40%.

Không lấy 27/12.000 để gọi “form failure rate” vì **10.920 eligible accounts không được xác định là đã dùng form**; mẫu số đúng cho lỗi thao tác form là 1.080 form users. Đổi RTL OFF **không tự khôi phục 3 raw SKUs đã ghi sai**. Cần containment, xác định affected records, khôi phục canonical từ nguồn có thể kiểm, sửa copy/paste transformations, test Android/iOS và kiểm backend idempotency/audit.

### 14.3. Nhánh C — 20/250 IDs có ít nhất một lỗi, 5 hỏng copy là hard blocker

```text
Total tested IDs = 250.
Visual defects set V = 18.
Clipboard corruption set C = 5.
Intersection |V ∩ C| = 3.

Visual defect rate:
  18 / 250 × 100 = 7.20%.

Clipboard corruption rate:
  5 / 250 × 100 = 2.00%.

Union inclusion-exclusion:
  |V ∪ C| = |V| + |C| - |V ∩ C|
          = 18 + 5 - 3 = 20 unique IDs.

Any-error affected rate:
  20 / 250 × 100 = 8.00%.

Visual-only:
  18 - 3 = 15 IDs.

Clipboard-only:
  5 - 3 = 2 IDs.

Both types:
  3 IDs.

PASS both:
  250 - 20 = 230 IDs.
```

**Không đảo raw identifier trong DB**: nó làm corrupt API/scan/copy dù screenshot nhìn có vẻ đúng. Fix visual là **BiDi isolation/contextual text direction** tại presentation; fix clipboard là **copy canonical raw bytes** từ data model thay vì styled/rendered string có hidden controls. Các bài test cần assert exact string/code points/QR payload và kiểm accessibility. Với **5 copy mismatches**, **release FAIL** theo policy dù 230/250 pass cả hai checks.

### 14.4. Nhánh D — 63,16% in-scope PASS; payment screen hard FAIL

```text
All screens = 40.
Justified N/A = 2.
Required in-scope = 40 - 2 = 38.

PASS = 24.
FAIL = 8.
UNKNOWN = 6.
Check: 24 + 8 + 6 = 38 in-scope.

In-scope verified PASS:
  24 / 38 × 100 ≈ 63.16%.

Known-case PASS:
  24 / (24 + 8) × 100
  = 24 / 32 × 100 = 75.00%.

PASS + justified N/A over all:
  (24 + 2) / 40 × 100
  = 26 / 40 × 100 = 65.00%.

Verdict coverage in-scope:
  (24 + 8) / 38 × 100
  = 32 / 38 × 100 ≈ 84.21%.
```

**Gate = FAIL/UNKNOWN**: lỗi screen reader đọc **sai dấu âm ở payment confirmation** là lỗi nghiêm trọng dù 24 screens khác PASS; còn sáu chưa test thì không được đổi thành PASS chỉ nhờ screenshot. Cần kiểm **reading order, language tagging/pronunciation, amounts and negative signs, focus transitions, selected/disabled states, labels for icons, dynamic font size, action targets và confirmation semantics** với TalkBack/VoiceOver, không chỉ visual layout.

### 14.5. Nhánh E — Song song 40 phút, tuần tự 72 phút

```text
Common preflight = 4 min.

Parallel verification lanes:
  max(Android 14, iOS 22, Native review 18) = 22 min.

Trailing required work:
  Data/QR/offline audit 6 + approval 5 + controlled rollout 3
  = 14 min.

Baseline parallel wall-clock:
  4 + 22 + 14 = 40 min.

Sequential wall-clock:
  4 + (14 + 22 + 18) + 14
  = 4 + 54 + 14 = 72 min.

Savings by parallelizing:
  72 - 40 = 32 min.
  32 / 72 × 100 ≈ 44.44%.

Original critical verification lane:
  iOS = 22 min.
```

Sau khi iOS giảm còn 12 phút:

```text
New critical lane:
  max(Android 14, iOS 12, Native review 18) = 18 min.
  Native language review is the new critical lane.

New parallel wall-clock:
  4 + 18 + 14 = 36 min.

Saved from original parallel:
  40 - 36 = 4 min.
```

**Không bỏ 18 phút native-language/accessibility review** để tiết kiệm thời gian: Force RTL/Pseudolanguage không xác minh Arabic grammar/shaping/screen readers. Nếu audit QR/canonical **FAIL**, release bị chặn dù ba lanes UI xanh, vì **hình mã và dữ liệu business** là ranh giới an toàn. Chỉ có thể giảm thời gian thông qua chuẩn bị fixtures, parallelization có kiểm và tooling; không bỏ gate đã được phê duyệt.

### 14.6. Nhánh F — Đổi language không được làm 460 receipts thành 472 records

```text
Local before language switch:
  SYNCED  = 140.
  PENDING = 320.
  TOTAL   = 460.

Backend already committed before switch:
  140 ACKed + 12 committed-but-ACK-lost
  = 152 unique logical receipts.

After reconciling 12 lost ACKs (before new commits):
  Local SYNCED  = 140 + 12 = 152.
  Local PENDING = 320 - 12 = 308.
  Backend remains 152.

After 308 genuine new commits with valid ACK:
  Local SYNCED  = 152 + 308 = 460.
  Local PENDING = 0.
  Backend unique logical records = 152 + 308 = 460.

Wrong implementation after reissuing 12 lost-ACK receipts
under NEW operation IDs:
  Backend total records = 152 + 308 + 12 = 472.
  Unintended duplicates = 472 - 460 = 12.
```

**Không xóa 320 PENDING khi bật RTL**: chúng gồm 12 đã commit nhưng ACK mất và 308 chưa gửi. Bắt buộc bất biến: **account owner, operation ID, SKU/receipt ID, amount/currency, timestamps, image bytes/QR payload, backend auth và idempotency keys**; chỉ layout, localized labels và text formatting được thay. Regression tests Android/iOS cần cover process kill trước/sau ACK, logout A→B, offline AppCompat locale change/SwiftUI environment rebuild, QR scan/copy, negative amount, background WorkManager/BGTask và restored drafts.

### 14.7. Mười hai câu đúng/sai

1. “Hỗ trợ Arabic chỉ cần lật ảnh toàn màn hình.” — **Sai**.
2. “Leading là phía trái trong LTR và phía phải trong RTL.” — **Đúng**.
3. “BiDi là thay đổi thứ tự dữ liệu để mã SKU khớp screenshot.” — **Sai**.
4. “Android `supportsRtl=true` tự dịch mọi string resources.” — **Sai**.
5. “AndroidX BidiFormatter có thể dùng để định dạng inline ID theo context mà không đổi ID gốc.” — **Đúng**.
6. “SwiftUI `layoutDirection` hữu ích để test/preview RTL.” — **Đúng**.
7. “UIKit playback/spatial controls luôn cần bị lật như Back arrow.” — **Sai**.
8. “Ảnh barcode bị mirror có thể ảnh hưởng khả năng quét.” — **Đúng**.
9. “Một giá 1250.75 USD tự đổi thành EGP khi chọn tiếng Ả Rập.” — **Sai**.
10. “Force RTL với English là đủ để cam kết bản dịch Arabic production.” — **Sai**.
11. “Đổi app locale không được xóa phiếu offline PENDING.” — **Đúng**.
12. “Một confirmed corrupted receipt ID có thể chặn RTL rollout dù phần lớn screenshot PASS.” — **Đúng**.

## 15. Anti-patterns: những cách triển khai RTL gây lỗi phổ biến

| Anti-pattern | Hậu quả | Biện pháp |
|---|---|---|
| Ép RTL chỉ vì user ở một quốc gia Arabic | Người dùng English vẫn bị đảo UI | Dựa effective app language |
| Bật `supportsRtl` rồi claim Arabic supported | Không có translations/QA | Tách RTL-ready vs supported |
| Lật root view bằng `scaleX=-1` | Đảo chữ, ảnh, touch, map | Semantic layout anchors |
| Đảo toàn bộ String bằng `reversed()` | Hỏng IDs, Arabic shaping | Unicode BiDi engine |
| Hardcode left/right cho form | UI sai ở RTL | Start/end, leading/trailing |
| Hardcode right align cho mọi Arabic field | URL/OTP bị đọc sai | Natural alignment per content |
| Kiểm country code thay effective layoutDirection | Sai per-app locale/script | Framework direction |
| Dùng một Boolean global `isRtl` bất biến | Lỗi khi locale đổi/runtime scene | Context-driven direction |
| Coi ngôn ngữ RTL là script “lật chữ” | Font joining/diacritics lỗi | Proper shaping/font |
| Thêm directional marks vào raw SKU lưu DB | API/QR/copy sai | Presentation-only isolation |
| Chèn Unicode RLO/LRO/PDF thủ công | Spoofing, dấu câu chạy lạc | Trusted BiDi/isolate helpers |
| Giả BidiFormatter luôn phát FSI/PDI | API assumption sai | Test output/semantics theo version |
| BidiFormatter thay HTML escaping | Injection vào WebView | Contextual escaping riêng |
| Dùng left/right vì “chỉ có một màn hình” | Công nợ khi mở rộng locale | Start/end ngay từ đầu |
| Tự reverse list và framework cũng mirror | Thứ tự cards ngược hai lần | Choose single direction owner |
| Thêm `reverseLayout=true` khi chưa hiểu LazyRow | Scroll/order sai | Test actual semantics |
| Force `LayoutDirection.Rtl` cho toàn app production | English cũng RTL, state lỗi | System/app locale context |
| Set `UIView.forceRightToLeft` trên root | Playback/map cũng có thể đảo | Semantic overrides scoped |
| Chưa xử lý custom `onDraw` | Hit region/labels lệch | Coordinate/layout review |
| Dùng icon auto-mirror rồi lật tiếp | Back mũi tên sai | One mirroring owner |
| Mirror Play/Rewind/FastForward | Đổi ý nghĩa media | Playback semantics |
| Mirror map compass | Đông/Tây sai | Physical orientation |
| Mirror camera preview theo locale | Bounding boxes/OCR sai | Camera sensor transforms |
| Mirror QR/barcode image | Mã không scan đúng | Preserve bitmap/payload |
| Mirror chữ ký/ảnh chứng từ | Chứng cứ khác dữ liệu gốc | Preserve bytes |
| Mirror brand wordmark | Logo bị biến dạng | Brand asset |
| Đảo giá trị chart nhưng không đổi axis label | Phân tích nhầm | Semantic chart contract |
| Lật date string như text thuần | Ngày/thứ tự dấu sai | Locale DateFormatter |
| Ép đổi tiền USD thành tiền địa phương theo script | Sai kinh tế | Currency code from business |
| Dùng dot/comma English cho mọi số | Parse amount sai | NumberFormat/NumberFormatter |
| Dùng floating-point/double làm tiền vì RTL | Precision/revenue risk | Decimal/minor units policy |
| Dùng `String.format("%s"...)` ghép câu bất biến | Ngữ pháp Arabic sai | Localized resource/templates |
| Dùng English singular/plural cho Arabic | Grammar sai | CLDR plural rules |
| Font không hỗ trợ Arabic shaping | Glyph nối/dấu lỗi | Script-aware font fallback |
| Đặt fixed lineHeight quá thấp | Diacritics bị cắt | Typographic regression |
| Font monospace cho toàn Arabic paragraph | Khó đọc, glyph kém | Font theo script |
| Screenshot chỉ English Force RTL | Bỏ lỗi dịch/glyph | Native Arabic/Hebrew test |
| Chạy iOS pseudolanguage rồi không QA VoiceOver | Focus/đọc sai | Manual assistive tech |
| Không test Dynamic Type/font scale | CTA/trial terms bị cắt | Responsive constraints |
| Language switch xóa Activity form state | Mất draft offline | ViewModel/Room/recovery |
| SwiftUI body thay state khiến gửi lại HTTP | Duplicate transactions | Side effects ở domain action |
| Đổi `operationId` theo localized ID | Duplicate backend record | Canonical IDs stable |
| Lấy render string đã isolate để ký API | Signed payload sai | Separate raw model |
| Copy styled text cả BiDi marks vào form | Clipboard corrupt | Copy canonical |
| Validation dựa vào visual extension của file | Filename spoofing | Canonical type metadata |
| Không sanitize malicious Bidi controls | Security/UX spoofing | Context-aware display policy |
| Gửi raw tên file/user text vào analytics debug | Privacy leakage | Redact/synthetic fixtures |
| Chuyển locale nhưng không update notifications | UX không nhất quán | Localization delivery policy |
| Deep link chứa UI localized ID thay canonical | Không mở đúng record | Stable URI/data identity |
| Chỉ sửa UI, bỏ accessibility reading order | Người dùng screen reader thao tác sai | Focus/task order tests |
| Nút delete/send mirror mà hit target vẫn cũ | Người dùng nhấn nhầm | Hit-test + accessibility |
| Tắt feature RTL bằng config rồi coi data phục hồi | Dữ liệu đã sai vẫn còn | Separate incident/data recovery |
| Bỏ native reviewer khi Android/iOS screenshot PASS | Translation/semantics chưa đúng | Linguistic QA gate |
| Mở RTL 100% khi có confirmed SKU corruption | Lan tác động dữ liệu | Pause/hotfix |
| Bỏ LTR regression suite khi thêm RTL | Màn hình cũ bị hỏng | Two-direction matrix |

### 15.1. Ba nguyên nhân gốc quan trọng

**(1) Nhầm layout direction với nội dung.** Lập trình viên đảo cả bitmap hoặc ký tự thay vì chỉ thay reading flow. Hệ quả: QR/ảnh/bản đồ/định danh không còn đúng.

**(2) Nhầm language với locale/business values.** UI Arabic có thể hiển thị USD và mốc giờ của kho Việt Nam; **không tự chuyển tiền/timezone** chỉ vì script thay đổi.

**(3) Nhầm visual PASS với production correctness.** Một màn hình có thể có alignment hoàn hảo nhưng copy sai SKU, VoiceOver đọc nhầm dấu âm, hoặc app mất PENDING drafts khi Activity recreate.

### 15.2. Điều cần tránh khi xử lý incident

Khi thấy lỗi sau rollout:

- **Không** thay đổi DB canonical receipt IDs để làm screenshot đẹp.
- **Không** xóa toàn bộ local cache/Room/Core Data chỉ để reset layout.
- **Không** tắt authorization/permissions để “test nhanh” locale.
- **Không** lật camera/map/video toàn vùng và gọi là fix.
- **Không** hứa “mọi thiết bị đã được sửa ngay” nếu cần signed app hotfix.
- **Không** kết luận “chỉ visual defect” khi chưa test copy, scan, business side effects.

Một runbook cần kiểm **tác động ở từng lớp**: UI display, input/copy, local persistence, backend commits, accessibility và external SDKs.

## 16. Chín runbook chẩn đoán RTL trên mobile

### 16.1. Runbook A — Form labels nằm sai cạnh ở Arabic

**Triệu chứng:** label tên người dùng và nút Back vẫn sát mép trái khi app Arabic RTL.

```text
1. Record exact app build, locale, OS, screen and screenshot.
2. Verify effective layout direction at view/component level.
3. Audit gravity, margins, anchors: left/right vs start/end.
4. Check parent vs child semantic override/embedded View.
5. Replace physical anchors only where intended as reading flow.
6. Test LTR regression and RTL on actual Android/iOS.
7. Verify accessibility focus and hit targets.
8. Keep canonical form values unchanged.
```

Nếu lỗi chỉ ở một View custom, đừng force root RTL; sửa **layout constraints của component**. Trên Android kiểm `supportsRtl` và resource qualifiers; iOS kiểm Auto Layout `leadingAnchor/trailingAnchor`.

### 16.2. Runbook B — Back arrow lật sai hai lần

**Triệu chứng:** RTL app nhưng nút Back lại chỉ về trái (nghĩa Next trong UX đã chọn).

- Kiểm framework navigation icon có **AutoMirrored** chưa.
- Kiểm Android `autoMirrored` drawable hoặc Material icon variant.
- Kiểm iOS SF Symbol/UIButton semantic behavior và custom transforms.
- Tìm `scaleX=-1`/manual resource suffix và `reverseLayout`.
- Có đang dùng cùng SVG/asset cho **physical west arrow** và **navigation Back** không?
- Sửa mapping theo **ý nghĩa action**, không theo màu/hình mũi tên.
- Test taps, focus, screen reader label, history stack và LTR/RTL.

Không mirror Media Play/rewind để “đồng bộ tất cả arrows”; playback phải có semantics riêng.

### 16.3. Runbook C — Mã SKU nhìn đúng nhưng copy sai

**Triệu chứng:** `INV-2026-0042` ở UI Arabic nhìn đúng, nhưng paste ra `U+200E`/`U+2066` hoặc thứ tự khác, backend reject.

1. Dùng **synthetic test IDs**, không sao chép ID/PII thật vào issue.
2. In/check Unicode code points trong **isolated test environment**, tránh log production data.
3. So raw data model vs display string vs clipboard payload vs API request.
4. Xác định ai thêm Bidi controls: AndroidX BidiFormatter, manual wrapper, web renderer hay copy helper.
5. Dùng **canonical raw ID cho copy/backend**; visual text có isolated display wrapper.
6. Kiểm các chuỗi chứa `-`, `/`, `:`, ngoặc, Latin/Arabic/English.
7. Reconcile record nào đã gửi hỏng từ bản cũ, không đảo lại bừa.
8. Thêm regression `RTL-051`, `RTL-052`, `RTL-058` và screenshot/accessibility.

Một screenshot được sửa không xác nhận network payload đã đúng. Nếu IDs đã bị lưu sai, phải có business recovery có audit và owner.

### 16.4. Runbook D — Barcode, QR, ảnh và bản đồ bị mirror

**Triệu chứng:** scanner không đọc QR, hướng East/West sai trên bản đồ hoặc chữ ký bị lật khi bật RTL.

```text
Inspect:
  parent view transforms (scaleX = -1)
  autoMirrored drawable flags
  image processing/camera preview transforms
  map SDK RTL localization/compass semantics
  QR payload vs generated bitmap vs scanner result

Contain:
  disable unsafe mirrored asset path for affected scope;
  preserve original image files and canonical payload.

Fix:
  split navigational chrome from physical/data canvas;
  keep barcode, maps, scanned documents and signatures unmirrored.

Verify:
  exact decoded QR payload, image hash/orientation,
  map coordinate/compass and hit mapping on both platforms.
```

Nếu lỗi gây giao nhầm địa điểm hoặc sai chứng từ, đây là **business correctness incident**, không chỉ vấn đề layout. Có thể cần hotfix signed binary mới.

### 16.5. Runbook E — Giá âm/ngày/đơn vị hiển thị sai

**Triệu chứng:** số `-1250.75` bị hiển thị dấu âm ở sai vị trí, giá USD bị hiểu như EGP, hoặc ngày giao thành sai tháng.

1. Kiểm **raw amount numeric + currencyCode + due Date/timezone** từ backend/DB.
2. Kiểm effective locale, numbering system, calendar và app preference.
3. Kiểm dùng NumberFormat/NumberFormatter/DateFormatter hay string concatenation.
4. Kiểm BiDi context/isolation, dấu `-`, `%`, `/`, ngoặc trong labels.
5. So với một **reference locale formatter** trên device, dùng fixtures synthetic.
6. Kiểm VoiceOver/TalkBack đọc số và dấu âm, không chỉ screenshot.
7. Gắn hard gate nếu số tiền/chiều âm/due date khiến user giao dịch sai.
8. Không sửa backend numeric values để bù display format.

Các kết quả formatting có thể thay theo OS/CLDR version, nên **không lấy một literal string sample làm universal expected**; test chính xác về **numeric meaning và business currency**.

### 16.6. Runbook F — Soft keyboard, cursor và focus bị nhảy

**Triệu chứng:** khi nhập SKU LTR trong form Arabic, caret nhảy phía không mong muốn hoặc bấm Next chuyển sai field.

- Xác định input field là natural language, structured ID, number hay URL.
- Kiểm `TextView/EditText.textDirection` hoặc SwiftUI/UIKit text alignment và keyboard type.
- Kiểm selection indices, grapheme clusters, combining marks.
- Kiểm code đang tự reverse string/insert BiDi controls ở model layer.
- Kiểm focus order/IME actions/tap targets theo visual task flow.
- Test Arabic keyboard→English keyboard, copy/paste, accessibility keyboard.
- Không ép tất cả inputs LTR hoặc RTL khi semantics khác nhau.
- Thử khi app background/resume và locale change trong form.

Một lỗi selection nhỏ có thể thành lỗi dữ liệu khi user sửa nhầm ký tự SKU; nên có **canonical round-trip assertion**.

### 16.7. Runbook G — TalkBack/VoiceOver đọc sai thứ tự hoặc số tiền

**Triệu chứng:** giao diện đẹp nhưng screen reader đọc “Gửi” trước điều khoản thanh toán, hoặc đọc sai dấu âm của số tiền.

1. Test native Arabic/Hebrew/Persian script và English mixed content trên thiết bị.
2. Kiểm **accessibility tree semantics**, không chỉ view hierarchy/screenshot.
3. Kiểm action labels localized theo nhiệm vụ, focus order và grouping.
4. Kiểm number/currency formatting, language annotation và punctuation.
5. Kiểm icon directional focus/Back/Next semantics và keyboard navigation.
6. Đặt hard FAIL cho P0 actions/price/consent đọc sai.
7. Thử large text/VoiceOver rotor/TalkBack swipe navigation.
8. Sau sửa, chạy cả LTR regression và RTL, ghi reviewer/evidence.

Không dùng một automated checker “không báo error” để thay **manual assistive-technology review** khi ngôn ngữ RTL được công bố hỗ trợ.

### 16.8. Runbook H — Đổi locale làm mất phiếu offline hoặc gửi trùng

**Triệu chứng:** user English→Arabic khi offline, app recreate, nhiều PENDING biến mất hoặc backend có duplicate receipts.

```text
Contain:
  stop unsafe sync path, do not clear local outbox.

Capture privacy-safe evidence:
  account/session generation, operation ID existence,
  local transaction state, latest server commit receipts.

Investigate:
  Activity recreation/SwiftUI state restore;
  UI transformed display IDs used as DB primary keys;
  WorkManager/BGTask re-enqueue after locale switch;
  old account callback after logout.

Recover:
  reconcile backend by unchanged account + operation ID,
  restore only verified pending records,
  avoid new IDs for already committed receipts.

Verify:
  same user draft/currency/attachments/QR,
  no duplicate business commits across LTR and RTL.
```

**RTL là presentation, không phải data migration**. Nếu DB bị corrupt, không tự làm một migration “reverse all IDs”; đánh giá affected records, khôi phục từ authoritative source và audit.

### 16.9. Runbook I — SDK/third-party component không tôn trọng RTL

**Triệu chứng:** app host Arabic đã RTL nhưng chart, Maps SDK, calendar picker, WebView hoặc payment SDK hiển thị sai.

- Ghi vendor/library/version/platform và có support RTL/language nào.
- Kiểm component có **own locale/textDirection** hay inherit host.
- Kiểm WebView `dir="auto"`/CSS direction, external content escaping.
- Kiểm chart axis time order, touch mapping và accessibility.
- Kiểm MapView/physical direction exceptions; không mirror tile.
- Kiểm store purchase UI được platform localized, app paywall vẫn đúng giá.
- Nếu không sửa được, dùng **scoped fallback**, vendor update hoặc component replacement.
- Re-test trên SDK upgrade; không đổi source external khi license/policy không cho.

### 16.10. Mẫu incident record phục vụ QA và hỗ trợ

```text
Incident ID: RTL-INC-EXAMPLE-043
App: Kho Di Động, Android/iOS build 520 (fictional)
Locale: ar-EG; effective direction RTL
Screen: Receipt editor / barcode preview
Symptom: Mixed RTL text renders identifier differently.
Risk: Canonical copy or scan mismatch under investigation.

Evidence:
  synthetic receipt fixture and expected Unicode code points
  screenshot/assistive-tech log without real customer PII
  raw model equality checks, clipboard and scanner result
  OS/device/library versions, layoutDirection/semanticContentAttribute
  scope by accounts and app build, not assumed all devices.

Containment:
  suspend affected unsafe UI flow if needed;
  preserve offline drafts and backend operation IDs.

Resolution:
  correct semantic layout or presentation isolation;
  run LTR/RTL visual + data + accessibility regression;
  forward hotfix/release approval when required.

Status: INVESTIGATING, not RESOLVED.
```

Tài liệu incident này là **mẫu giả định**, không phải log người dùng thật. Đừng đăng ảnh chứng từ, ID khách hàng, GPS hoặc tài liệu có chữ ký thật lên ticket công khai chỉ vì muốn debug một lỗi direction.

## 17. Checklist 80 điểm trước khi công bố hỗ trợ RTL

Checklist dành cho **một bản ứng dụng/candidate, danh sách locale và phạm vi OS/device cụ thể**. Đánh dấu từng mục `PASS / FAIL / UNKNOWN / N/A có lý do`, kèm screenshot/tests/evidence, reviewer, build và owner. Các checkbox bao gồm cả sản phẩm, kỹ thuật, security, accessibility và release governance, **không phải tất cả đều là unit tests**.

### 17.1. Quyết định sản phẩm và locale scope

1. [ ] Đã có user/business requirement rõ về Arabic/Hebrew/Persian/Urdu.
2. [ ] Đã định nghĩa “RTL-ready” vs “RTL-supported” cho build cụ thể.
3. [ ] Supported app languages/scripts/store localizations được công bố đúng.
4. [ ] Không ép RTL dựa đơn thuần IP/GPS/country khi user chọn LTR.
5. [ ] Per-app/system locale precedence được mô tả và test.
6. [ ] Screen inventory có P0/P1/P2 priorities và owners.
7. [ ] Mọi component được gán mirror/preserve/BiDi/formatter/unknown.
8. [ ] Unknown semantics có owner/review, không tự N/A.
9. [ ] Đã xác nhận translation scope và native-language review.
10. [ ] Có rollback/hotfix policy và điều kiện dừng localized rollout.

### 17.2. Android Views và Compose

11. [ ] Android `supportsRtl` khớp trạng thái hỗ trợ đã kiểm thử.
12. [ ] Form layout dùng `start/end` cho relative positions.
13. [ ] ConstraintLayout uses start/end anchors where semantic.
14. [ ] Gravity/text alignment theo direction và paragraph content.
15. [ ] `layout-ldrtl/drawable-ldrtl` chỉ dùng khi cần.
16. [ ] AutoMirrored drawable không áp nhầm QR/logo/map.
17. [ ] AndroidX BidiFormatter được dùng trong presentation khi thích hợp.
18. [ ] Compose `LocalLayoutDirection`/start-end padding đúng.
19. [ ] Legacy AndroidView/Custom Canvas không double-flip hoặc lệch hits.
20. [ ] Android per-app locale change/recreation giữ ViewModel/draft/worker state.

### 17.3. iOS UIKit/SwiftUI

21. [ ] UIKit Auto Layout dùng leading/trailing cho reading flow.
22. [ ] `UILabel.textAlignment=.natural` được cân nhắc cho natural text.
23. [ ] `semanticContentAttribute=.unspecified` mặc định nơi thích hợp.
24. [ ] Playback controls có semantics không mirror sai.
25. [ ] Spatial/map/compass controls giữ physical directions.
26. [ ] SwiftUI HStack/VStack/padding leading/trailing theo direction.
27. [ ] SwiftUI RTL preview và LTR regression được xem.
28. [ ] UIKit↔SwiftUI wrapper nhận đúng layout/locale context.
29. [ ] Scene/lifecycle và Dynamic Type không làm vỡ forms.
30. [ ] Xcode RTL pseudolanguage **và** actual Arabic/Hebrew locale được test.

### 17.4. Unicode BiDi, typography và input

31. [ ] Không có code `String.reversed()` để xử lý RTL display.
32. [ ] Canonical ID/SKU/URL/OTP tách khỏi formatted display text.
33. [ ] Mixed Arabic+Latin+numbers có BiDi isolation khi cần.
34. [ ] FSI/LRI/RLI/PDI hoặc helper behavior được kiểm ở biên dấu câu.
35. [ ] Không ghi BiDi control marks ngoài policy vào DB/API.
36. [ ] Untrusted filenames/identifiers có policy chống bidi spoofing.
37. [ ] Copy/paste raw IDs chính xác, không thêm hidden control chars.
38. [ ] Arabic/Hebrew diacritics/glyph shaping/line height được test.
39. [ ] Keyboard/caret/selection/IME navigation đúng với mixed scripts.
40. [ ] Search/sort/collation không nhầm visual order với canonical order.

### 17.5. Localized business content và formatting

41. [ ] Strings dùng localization resources, không hardcode fragment order.
42. [ ] Plural logic dùng quy tắc ngôn ngữ/CLDR thích hợp.
43. [ ] Price/quantity được format theo locale, numeric meaning không đổi.
44. [ ] Currency code không tự đổi vì language/script.
45. [ ] Date/time/timezone hiển thị rõ, storage UTC/business date chính xác.
46. [ ] Negative signs, percent, fraction, parentheses hiển thị đúng.
47. [ ] Phone/address formatting khác canonical dữ liệu, không đảo số.
48. [ ] SKU/QR/OTP không bị validate dựa vào displayed/reversed text.
49. [ ] UI trial/payment/consent terms không bị cắt trong Arabic.
50. [ ] Locale fixtures đã thử English/Arabic/Hebrew, digits và long texts.

### 17.6. Ảnh, bản đồ, camera, đồ thị và điều hướng

51. [ ] Back/Next icons theo navigation semantics, không mirror hai lần.
52. [ ] Play/rewind/fast-forward và media timelines không bị đổi nghĩa.
53. [ ] Brand logos và product photos giữ orientation.
54. [ ] QR/barcode scan ra đúng canonical payload ở hai directions.
55. [ ] Chữ ký/ảnh chứng từ giữ original pixels/orientation metadata.
56. [ ] Camera preview/overlay sensor mapping đúng, không lật theo ngôn ngữ.
57. [ ] Map compass, GPS, E/W/N/S giữ physical directions.
58. [ ] Chart time axes/legends/tooltips cùng semantic convention.
59. [ ] Swipe/carousel/scroll gestures theo task semantics được test.
60. [ ] External SDKs/WebView/Calendar/Maps có RTL compatibility evidence.

### 17.7. Offline, privacy, security và accessibility

61. [ ] Thay locale không mất phiếu offline PENDING/attachments.
62. [ ] Account A→B không dùng language cache/data/worker của A trái quyền.
63. [ ] Stable operation IDs, backend payload và idempotency keys bất biến.
64. [ ] Permission denied/limited/revoked paths có UX RTL an toàn.
65. [ ] Deep links/notifications dùng canonical IDs và localized labels.
66. [ ] TalkBack focus/reading order theo luồng nhiệm vụ.
67. [ ] VoiceOver đọc đúng Arabic/Latin mixed values và dấu âm/đơn vị.
68. [ ] CTA/xác nhận/xóa/thanh toán có labels và touch targets đúng.
69. [ ] Không ghi raw identifiers/PII/GPS/receipt images vào logs RTL test.
70. [ ] Có hard blocker cho canonical corruption, wrong amount hoặc cross-account leak.

### 17.8. Release QA, quan trắc và bảo trì

71. [ ] LTR regression tests PASS trên candidate đã thêm RTL.
72. [ ] Android Force RTL, iOS RTL pseudolanguage là diagnostic PASS có evidence.
73. [ ] Native Arabic/Hebrew linguistic review hoàn tất cho supported locales.
74. [ ] Accessibility review trên device thật, large font/multitasking PASS.
75. [ ] Screenshot tests có baseline/diff review theo build/locale/device.
76. [ ] Pilot guardrails đo actual RTL activation, errors và task completion.
77. [ ] Confirmed P0 FAIL không bị tỷ lệ PASS chung làm mờ.
78. [ ] Có runbooks cho BiDi, barcode/map, form state và SDK regressions.
79. [ ] Có owner tiếp nhận bugs khi Android/iOS/SDK/CLDR cập nhật.
80. [ ] Release closure lưu app build, tested locales, canonical data tests, QA sign-off và rollback plan.

### 17.9. Những câu hỏi phải trả lời trước khi bấm Release

- **Ai cần dùng RTL?** Script/locale được hỗ trợ thật hay chỉ đang “force RTL” để thử?
- **Thứ gì cần mirror?** Có inventory/owner phân biệt flow với physical media/data?
- **Dữ liệu có đúng không?** SKU/QR/amount/UTC/GPS/operation IDs bất biến ở DB/API?
- **Trình đọc màn hình có đúng không?** VoiceOver/TalkBack đọc đúng nút, đơn vị, điều khoản và dấu âm?
- **Offline và quyền có an toàn không?** Drafts, account isolation, permission states và background tasks không đổi nghĩa?
- **Chúng ta đã thử LTR/RTL thật chưa?** Force RTL/pseudolanguage không đủ để certify Arabic.
- **Khi sai thì dừng thế nào?** Có decision maker, feature fallback/hotfix, data recovery và support?

**Không gọi 79/80 PASS là đủ** nếu mục còn lại làm mã QR bị lật, số tiền đọc sai hoặc thao tác gửi nhầm tài khoản.

## 18. Nguồn chính thức và lưu ý theo phiên bản

Các nguồn dưới đây được đối chiếu khi soạn ngày **15/12/2026**. Trước khi áp dụng lên project thật, kiểm tài liệu của **Android SDK/AndroidX Compose/AppCompat**, **Xcode/iOS/SwiftUI/UIKit**, fonts/CLDR và phiên bản SDK ngoài. Bài cung cấp **hợp đồng thiết kế và ví dụ**, không chứng nhận tương thích mọi OS/device.

| Chủ đề | Tài liệu tham khảo |
|---|---|
| Android RTL/localization, supportsRtl, start/end, qualifiers | [Android Developers — Support different languages and cultures](https://developer.android.com/training/basics/supporting-devices/languages) |
| Android per-app languages, locale switch | [Android Developers — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages) |
| AndroidX BidiFormatter | [Android Developers — AndroidX Core BidiFormatter](https://developer.android.com/reference/androidx/core/text/BidiFormatter) |
| Android TextView textDirection and alignment | [Android Developers — TextView](https://developer.android.com/reference/android/widget/TextView) |
| Android layout direction and view hierarchy | [Android Developers — View](https://developer.android.com/reference/android/view/View) |
| Compose LocalLayoutDirection | [Android Developers — LocalLayoutDirection](https://developer.android.com/reference/kotlin/androidx/compose/ui/platform/package-summary) |
| Android accessibility testing | [Android Developers — Test accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing) |
| Android background/offline work | [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) |
| Apple RTL design principles | [Apple HIG — Right to left](https://developer.apple.com/design/human-interface-guidelines/right-to-left) |
| UIKit view semantics | [Apple — UIView.semanticContentAttribute](https://developer.apple.com/documentation/uikit/uiview/semanticcontentattribute) |
| UIKit semantic content cases | [Apple — UISemanticContentAttribute](https://developer.apple.com/documentation/uikit/uisemanticcontentattribute) |
| SwiftUI layout direction | [Apple — LayoutDirection](https://developer.apple.com/documentation/swiftui/layoutdirection) |
| SwiftUI environment direction | [Apple — EnvironmentValues.layoutDirection](https://developer.apple.com/documentation/swiftui/environmentvalues/layoutdirection) |
| Xcode localization testing | [Apple — Testing localizations in Xcode](https://developer.apple.com/documentation/xcode/testing-localizations-in-xcode) |
| Apple accessibility | [Apple Developer — Accessibility](https://developer.apple.com/accessibility/) |
| iOS background tasks | [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) |
| Unicode bidirectional algorithm | [Unicode Standard Annex #9 — UAX #9](https://www.unicode.org/reports/tr9/) |
| Unicode security and identifier issues | [Unicode Technical Standard #39 — UTS #39](https://www.unicode.org/reports/tr39/) |
| Locale plural rules | [Unicode CLDR — Plural Rules](https://cldr.unicode.org/index/cldr-spec/plural-rules) |
| ICU number/date/message formatting | [ICU User Guide](https://unicode-org.github.io/icu/userguide/) |
| Locale-dependent language tag conventions | [IETF — BCP 47](https://www.rfc-editor.org/info/bcp47) |

### 18.1. Tại sao cần kiểm tài liệu mới mỗi lần release?

- Android `supportsRtl` và resource precedence phụ thuộc manifest/SDK setup.
- Material/Compose icons, pager/scrolling APIs và `reverseLayout` có behavior theo version.
- Apple SwiftUI/ UIKit direction may evolve with new OS/toolchain.
- Unicode BiDi/CLDR data, digits/currency/number formatting được cập nhật.
- External Maps/Camera/Calendar/Charts/WebView có cải tiến hoặc regressions riêng.
- Thiết bị Foldable/iPad multiwindow và Dynamic Type làm rủi ro layout tăng.
- VoiceOver/TalkBack thay đổi focus order hoặc speech handling theo OS.

**Một screenshot Android 15 không chứng minh iOS 18, một Arabic font trên emulator không chứng minh mọi máy, và một helper BiDi không thay security validation.**

### 18.2. Khi làm bằng Flutter/React Native/Kotlin Multiplatform

Nguyên tắc kiến trúc **giữ nguyên**, nhưng API cụ thể khác:

- Flutter: `Directionality`, `TextDirection`, `EdgeInsetsDirectional`, `AlignmentDirectional` và widgets RTL-aware; test platform views gắn SDK ngoài.
- React Native: `I18nManager.isRTL`/direction-related support, CSS-like layout semantics và React Native version-specific text handling; không force RTL on the fly nếu cần app restart mà chưa preserve state.
- Kotlin Multiplatform: chia sẻ **canonical data, localized formatting/business policies** khi có thư viện phù hợp; Compose Multiplatform/UIKit/SwiftUI host vẫn chịu trách nhiệm layout và accessibility.
- Với mọi lựa chọn: **không chuyển raw ID thành mirrored display string trước khi gọi backend**, không flip images/maps/QR, test Android và iOS thật.

Không suy một framework có “RTL enabled” nghĩa tất cả native plugins, chart SDK, keyboard và font đã compliant. Đội chọn công nghệ cần đo chi phí QA theo use case và target devices.

### 18.3. Giới hạn của ví dụ và công việc chưa thực hiện

Các đoạn Kotlin, XML, Swift, YAML, JSON, Mermaid, tests và số liệu trong bài đều **minh họa giáo dục**. Chưa:

1. Chạy Gradle/Xcode compilation, Compose UI tests, XCTest hoặc simulator.
2. Thực hiện Force RTL/Xcode RTL pseudolanguage trên thiết bị thật.
3. Nhờ native Arabic/Hebrew/Persian reviewer duyệt UI thực.
4. Thực hiện scanner/QR/camera/map tests hoặc backend receipt verification.
5. Kiểm dữ liệu người dùng thật hay phát hành app ở cửa hàng.
6. Chạy **STEP 6 Content QA/refactor chuyên môn** theo quy trình module.

Khi áp dụng, project owner phải **xác nhận API tại version đang dùng**, chạy kiểm thử đầy đủ, dùng synthetic data phù hợp và xử lý security/privacy before release.

## 19. Kết luận

**Hỗ trợ bố cục right-to-left khi có nhu cầu** là mở rộng hệ thống giao diện theo **ngữ nghĩa đọc và điều hướng** cho người dùng Arabic/Hebrew/Persian/Urdu, không phải một phép lật ngang toàn màn hình. Android có `supportsRtl`, semantic `start/end`, `LocalLayoutDirection` và `BidiFormatter`; iOS có Auto Layout `leading/trailing`, UIKit `semanticContentAttribute` và SwiftUI `layoutDirection`. Các framework xử lý nhiều phần mặc định nhưng **không tự dịch mọi chuỗi, không nhận biết mọi asset tùy chỉnh và không bảo đảm toàn bộ SDK ngoài hỗ trợ RTL**.

Để một bản release thật an toàn, đội phải kiểm đồng thời **hướng bố cục**, **Unicode BiDi/mixed text**, **định dạng số/ngày/tiền theo locale**, **semantics của icon, media, camera và bản đồ**, cùng **tương tác/accessibility của forms**. Đặc biệt, **mã phiếu/SKU/QR, số tiền, GPS, timestamp, operation IDs và tài khoản phải giữ nguyên canonical meaning** khi người dùng đổi ngôn ngữ, kể cả khi app đang offline hoặc worker nền vẫn chạy.

Lộ trình hợp lý là **chuẩn bị semantic layout sớm**, chỉ chính thức hỗ trợ locale RTL khi có nhu cầu được xác thực, bản dịch tốt, native-language review, screenshot/assistive-tech tests và kế hoạch rollout/incident. Khi gặp lỗi nghiêm trọng, **ngừng phạm vi ảnh hưởng và sửa tầng đúng**, không đảo dữ liệu đã lưu hoặc xóa phiếu PENDING để che một vấn đề hiển thị.

**Điểm cần nhớ:** **RTL đúng là khi người dùng đọc và thao tác tự nhiên từ phải sang trái nhưng các giá trị nghiệp vụ, chứng từ, quyền truy cập và hướng vật lý vẫn giữ đúng nghĩa; một bản dịch có giao diện đối xứng mà làm sai mã phiếu, số tiền hoặc bản đồ chưa phải hỗ trợ RTL thành công.**









