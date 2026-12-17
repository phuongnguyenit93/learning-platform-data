# Xử lý clipboard và giới hạn dữ liệu nhạy cảm

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **clipboard/pasteboard** là vùng trao đổi dữ liệu do hệ điều hành quản lý giữa các ứng dụng, không phải nơi lưu bí mật an toàn và cũng không đồng nghĩa bộ nhớ nội bộ của app.
2. Phân biệt **copy, cut, paste, share, drag-and-drop, autofill** và luồng dữ liệu qua content provider; chọn đúng cơ chế cho mã xác nhận, địa chỉ giao hàng, ảnh, liên kết và thông tin tài khoản.
3. Xác định rủi ro của dữ liệu clipboard: ứng dụng khác đọc được khi OS cho phép, bản xem trước/nhắc dán, clipboard history, đồng bộ giữa thiết bị, nội dung giả mạo, thao tác dán nhầm, log và tài khoản dùng chung máy.
4. Sử dụng Android `ClipboardManager`, `ClipData`, `ClipDescription`, MIME types và cờ gợi ý `EXTRA_IS_SENSITIVE`; hiểu giới hạn đọc clipboard khi chạy nền trên Android 10+, thông báo truy cập trên Android 12+ và chính sách xem trước/tự xóa trên Android 13+.
5. Sử dụng iOS `UIPasteboard`, `UIPasteControl`, SwiftUI `PasteButton` và các tùy chọn `localOnly`/`expirationDate`; giải thích cơ chế xin phép dán từ iOS 16, Universal Clipboard và lý do không đọc pasteboard tự động lúc app khởi động.
6. Thiết kế **copy có chủ ý**, **paste dựa trên hành động người dùng**, kiểm dữ liệu vào theo allowlist/size/format, phản hồi giao diện, hỗ trợ accessibility, không đọc clipboard ngầm và không đưa secrets vào analytics.
7. Phân biệt **biện pháp giảm hiển thị dữ liệu nhạy cảm** (gắn cờ sensitive, expiry, xóa theo lựa chọn) với **bảo mật thực sự** (không dùng clipboard cho token/password, Keychain/Keystore, expiry và authorization phía server).
8. Xử lý vòng đời **foreground/background, app restart, logout/account switch, nhiều cửa sổ, keyboard và autofill**, không hứa app có thể theo dõi hoặc xóa clipboard đúng hạn trong nền.
9. Phân tích các tình huống paste injection, liên kết độc hại, URI sai quyền, Unicode khó nhận biết, rich text/HTML, định dạng tiền/số điện thoại và clipboard dữ liệu cũ.
10. Xây bộ kiểm thử thực tế Android/iOS cho quyền riêng tư, kiểu dữ liệu, nội dung có hại, giới hạn kích thước, mất focus, dữ liệu thuộc tài khoản khác và tình huống OS thay đổi hành vi.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, chúng ta thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, sử dụng SDK gốc, hiểu vòng đời ứng dụng và quyền truy cập, lưu trữ offline cùng tích hợp với hệ điều hành. Bài thuộc chương **Tích hợp hệ điều hành**, tập trung vào **đọc/ghi clipboard một cách có chủ đích và tránh biến nó thành kênh rò rỉ thông tin nhạy cảm**.

**Nguyên tắc cốt lõi:** *Clipboard là phương tiện chuyển dữ liệu tiện lợi cho người dùng, không phải một kho bí mật của ứng dụng.* Cờ `sensitive`, cảnh báo paste, cài đặt local-only hoặc tính năng OS tự dọn clipboard có thể **giảm một số nguy cơ**, nhưng **không bảo đảm** nội dung không bao giờ bị ứng dụng, bàn phím, người dùng khác hay thiết bị được đồng bộ nhìn thấy sau khi đã copy.

## 1. Tình huống xuyên suốt: sao chép mã xác nhận giao nhận

Ứng dụng giao hàng có tính năng nhân viên xác nhận đã bàn giao một kiện hàng. Sau khi server đồng ý, app hiển thị **mã đối chiếu 6 chữ số** để người dùng chuyển sang ứng dụng đối tác rồi dán vào ô nhập. App cũng cho phép copy **mã vận đơn** và **địa chỉ khách nhận**.

Các dữ kiện học tập độc lập:

| Dữ liệu | Ví dụ | Độ nhạy cảm giả định | Luồng mong muốn |
| --- | --- | --- | --- |
| Mã xác nhận ngắn hạn | `042719` | Nhạy cảm trong thời gian còn hiệu lực. | Ưu tiên auto-fill/deep link an toàn; chỉ cho copy khi người dùng chủ động. |
| Mã vận đơn | `SHIP-2048-X7` | Có thể dùng để tra cứu, đôi khi là thông tin nội bộ. | Có nút Copy, label và feedback rõ. |
| Địa chỉ khách | `Địa chỉ mẫu số 12, đường A` | Dữ liệu cá nhân. | Không tự copy; cân nhắc share sheet hoặc hiển thị chỉ khi được phép. |
| Access token API | `<REDACTED_TOKEN>` | Bí mật xác thực. | **Không** có tính năng copy từ màn hình người dùng; dùng kho bảo mật. |
| Liên kết tra cứu đơn | `https://example.invalid/orders/2048` | Có thể đưa người dùng sang website khác. | Kiểm host/scheme, không tự mở URL vừa dán. |

Ví dụ **mã 042719** có **số 0 ở đầu**, vì thế cần xử lý như **chuỗi**, không parse thành `Int` rồi chuyển lại thành `42719`. Thời hạn hiệu lực mã do **server** quy định và kiểm, không do thời điểm OS dọn clipboard quyết định.

### 1.1. Ba lỗi thiết kế dễ gặp

**Lỗi A — Copy không hỏi:** khi app nhận mã 6 số từ server, code tự gọi `setPrimaryClip`/`UIPasteboard.general.string=...`. Người dùng có thể đang giữ một đoạn văn quan trọng trong clipboard; app tự thay thế nó, đồng thời đẩy mã nhạy cảm ra vùng dùng chung.

**Lỗi B — Paste tự động để “giúp user”:** khi màn hình đăng nhập hoặc chuyển khoản mở, app đọc clipboard trước khi user nhấn Dán. Trên iOS hiện đại hành vi này có thể hiện lời nhắc quyền truy cập paste; trên Android cũng có hạn chế/cảnh báo theo OS. Quan trọng hơn, app vừa thu một nội dung người dùng chưa chủ động chia sẻ với màn hình này.

**Lỗi C — Tin cờ sensitive là mã hóa:** app copy một access token, gắn cờ “sensitive” rồi báo “đã bảo mật”. Cờ này chủ yếu giúp hạn chế **bản xem trước** trong một số phiên bản Android, **không mã hóa clipboard và không chặn hoàn toàn việc dán vào app khác**.

### 1.2. Kết quả mà sản phẩm nên hứa

- Khi user nhấn **Sao chép mã**, app đặt đúng giá trị đã chọn vào clipboard và hiển thị phản hồi ngắn, dễ hiểu.
- Nếu là mã ngắn hạn, UI nêu **rủi ro chia sẻ** khi thích hợp và server vẫn kiểm hạn.
- Khi user nhấn **Dán**, app nhận đúng kiểu dữ liệu cho trường đang nhập, kiểm kích thước/format, không thực thi nội dung pasted như command.
- Khi người dùng rời app hoặc logout, app không mặc định có quyền thu hồi clipboard toàn hệ thống đúng giây; nếu có lựa chọn xóa, phải tránh phá dữ liệu mà user vừa copy từ app khác.
- Khi app không còn quyền xem dữ liệu (logout/account switch), **không tự điền lại nội dung clipboard cũ** vào form của tài khoản mới.

## 2. Clipboard thuộc hệ điều hành, không phải bộ nhớ của ứng dụng

### 2.1. Sơ đồ đường đi

```mermaid
flowchart TD
    A["App A: user chọn Copy"] --> B["OS clipboard / pasteboard"]
    C["App B: user chọn Paste"] --> B
    B --> D["App B nhận nội dung nếu OS cho phép"]
    D --> E["Parse/validate dưới quyền App B"]
    B --> F["OS preview / history / sync tùy nền tảng"]
    G["Secure storage Keychain/Keystore"] -. "Không phải clipboard" .-> B
```

Clipboard là **kênh chuyển nội dung giữa các ngữ cảnh**. Bản thân nội dung có thể là plain text, rich text/HTML, URI, ảnh, file representation hoặc loại dữ liệu khác; khả năng hỗ trợ phụ thuộc API và ứng dụng nhận.

Một ứng dụng không nên giả clipboard:

- Chỉ mình app được đọc.
- Luôn tồn tại cho đến khi app xóa.
- Luôn trống khi user logout.
- Luôn chỉ chứa `String`.
- Sẽ chỉ được đọc bởi ứng dụng đối tác đáng tin.
- Tự hết hạn cùng với token/mã xác nhận trên backend.

### 2.2. Các đường chuyển dữ liệu khác không tương đương

| Cơ chế | Bản chất | Khi nên dùng |
| --- | --- | --- |
| **Clipboard/pasteboard** | Một vùng chia sẻ được OS quản, user copy và paste. | Văn bản ngắn cần chuyển thủ công. |
| **Share sheet / ACTION_SEND / UIActivityViewController** | User chọn ứng dụng nhận và chia sẻ nội dung tại thời điểm đó. | Địa chỉ, tài liệu, báo cáo, tệp khi muốn chọn đích rõ. |
| **Android ContentProvider / FileProvider** | Cung cấp quyền truy cập URI có kiểm soát cho app khác. | Chia sẻ ảnh/PDF mà không copy bytes vào clipboard. |
| **Drag and drop** | Người dùng kéo dữ liệu giữa vùng giao diện/app được OS hỗ trợ. | Chuyển ảnh/văn bản theo ngữ cảnh UI. |
| **Autofill / credential APIs** | Hệ thống điền dữ liệu theo ngữ cảnh/phê duyệt. | OTP, mật khẩu, passkey và thông tin đăng nhập. |
| **Deep link / app-to-app handoff** | Chuyển tới đích rõ bằng link/intent có xác thực. | Kết nối quy trình giữa hai ứng dụng đáng tin. |
| **Keychain / Android Keystore-backed storage** | Lưu giữ credential hoặc khóa theo policy ứng dụng. | Secret không nên bị đưa vào clipboard. |

**Không** dùng clipboard để “lách” việc thiết kế share API hoặc quyền truy cập file. Với tệp lớn, đưa blob bytes vào plain-text base64 có thể tốn bộ nhớ, tăng diện tích lộ dữ liệu và làm UI/clipboard preview hoạt động kém.

### 2.3. Định nghĩa mức nhạy cảm trước khi thiết kế copy

| Nhóm | Ví dụ | Chính sách mặc định gợi ý |
| --- | --- | --- |
| Công khai hoặc vô hại | Mã tham khảo công khai, tiêu đề không bí mật. | Cho phép copy rõ ràng. |
| Dữ liệu doanh nghiệp hạn chế | Số đơn hàng, mã kiện có thể truy cứu nội bộ. | Copy theo hành động user, không tự đọc/paste. |
| PII/có thể định danh | Địa chỉ, số điện thoại khách, tọa độ, email. | Giảm nội dung, có consent/role, cân nhắc share sheet. |
| Secret ngắn hạn | OTP, magic link dùng một lần, mã xác nhận. | Ưu tiên autofill/handoff, giới hạn thời gian ở server. |
| Secret dài hạn hoặc bearer credential | Refresh token, API key, session cookie, private key. | **Không copy** trong flow tiêu chuẩn; dùng storage/credential APIs. |

Không phải mọi số đơn hàng đều công khai; hãy áp data classification thực tế. Một mã tra cứu có thể trở thành **bearer token** nếu ai có mã cũng lấy được toàn bộ thông tin người nhận.

## 3. Threat model: nội dung đi qua vùng không còn do app sở hữu hoàn toàn

### 3.1. Những bên có thể ảnh hưởng dữ liệu

- **Người dùng:** có thể paste nhầm sang chat, ghi chú, trình duyệt hoặc ứng dụng khác.
- **Ứng dụng khác:** khi hệ điều hành cho phép đọc/dán clipboard, có thể thấy nội dung từ app của bạn.
- **Bàn phím/IME hoặc tiện ích nhập liệu:** một số chức năng gợi ý, lịch sử clipboard hoặc hành vi sản phẩm có thể tương tác với văn bản đã copy/paste.
- **Hệ điều hành:** có thể hiển thị bản xem trước, thông báo đã đọc clipboard, tự dọn hoặc đồng bộ qua thiết bị theo version/policy.
- **Ứng dụng nhận:** có thể lưu lại nội dung đã paste trong form, crash log, analytics, clipboard history riêng.
- **Người cầm thiết bị sau đó:** có thể dán nội dung cũ nếu clipboard còn giữ.

**Clipboard không có hợp đồng “chỉ ứng dụng X được đọc, chỉ trong 30 giây” chung cho Android và iOS.** Một cơ chế UX giảm hiển thị không thể thay mã hóa, kiểm quyền hoặc khóa server.

### 3.2. Mô hình rủi ro

```mermaid
flowchart LR
    A["Sensitive content"] --> B{"Có thật sự cần Copy?"}
    B -->|Không| C["Giữ trong app secure storage / autofill / handoff"]
    B -->|Có, user chủ động| D["Minimize payload + clipboard sensitive hint"]
    D --> E["OS shared clipboard"]
    E --> F["User pastes into chosen target"]
    E --> G["Preview/history/sync/other apps as OS allows"]
    F --> H["Target validates; server checks expiry/authorization"]
```

Thiết kế an toàn bắt đầu ở bước **“có cần copy hay không”**, chứ không bắt đầu ở lựa chọn một API để đặt text lên clipboard.

### 3.3. Phân biệt rò rỉ, giả mạo và tính toàn vẹn

Ba vấn đề khác nhau:

1. **Confidentiality:** OTP/địa chỉ/token có thể bị app khác hoặc người khác nhìn thấy sau copy.
2. **Integrity:** một tác nhân/hành vi khác có thể **thay đổi nội dung clipboard** trước khi user paste. Ví dụ một địa chỉ ví điện tử hoặc URL có thể bị thay, nên nội dung đã paste không được coi là do chính app vừa copy ban đầu.
3. **Availability:** clipboard có thể trống, đã hết hạn, bị thay hoặc bị OS giới hạn; app nhận phải hoạt động bình thường ngay cả khi không đọc được gì.

Từ đó có ba yêu cầu: **không đặt bí mật dài hạn vào clipboard**, **validate nội dung nhận như dữ liệu không đáng tin**, và **có đường nhập tay/fallback**.

## 4. Android: ClipboardManager, ClipData, ClipDescription và MIME

### 4.1. Các thành phần của SDK

Android dùng `android.content.ClipboardManager` làm cổng truy cập clipboard. `ClipData` chứa một `ClipDescription` và một hoặc nhiều `ClipData.Item`. Mỗi item có thể mang text, HTML, Uri hoặc Intent tùy API/kiểu dữ liệu.

| Thành phần | Dùng để | Không được giả định |
| --- | --- | --- |
| `ClipboardManager` | Đặt/lấy primary clip và đọc metadata khi OS cho phép. | Đọc được mọi lúc trong background. |
| `ClipData.newPlainText(...)` | Tạo clip text thông thường. | Nội dung được mã hóa hoặc chỉ app đích đọc được. |
| `ClipDescription` | Mô tả label, MIME types và các extras. | Label là trường bảo mật. |
| `ClipData.Item.text` | Lấy plain text có sẵn trong item. | Mọi clipboard item đều có `text != null`. |
| `ClipData.newHtmlText(...)` | Mang HTML kèm plain text. | HTML an toàn để render trong WebView. |
| `ClipData.newUri(...)` | Mang tham chiếu nội dung URI. | App khác có quyền đọc URI vô hạn. |
| `ClipDescription.EXTRA_IS_SENSITIVE` | Gợi ý OS tránh hiển thị preview nhạy cảm trên Android hỗ trợ. | Chặn dán/đọc bởi ứng dụng khác. |

### 4.2. Copy plain text khi người dùng nhấn nút

```kotlin
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context

fun copyShipmentReference(
    context: Context,
    shipmentId: String
): Boolean {
    if (shipmentId.isBlank() || shipmentId.length > 128) {
        return false
    }

    val clipboard = context.getSystemService(
        Context.CLIPBOARD_SERVICE
    ) as ClipboardManager

    val clip = ClipData.newPlainText(
        "Mã vận đơn", // Nhãn mang tính mô tả, không là secret.
        shipmentId
    )
    clipboard.setPrimaryClip(clip)
    return true
}
```

Đây là một phương thức **được gọi trong callback của nút Sao chép**, không phải từ `onResume()` hay khi API vừa trả response. Trong ứng dụng thật, có thể thêm try/catch cho lỗi môi trường phù hợp và hiện phản hồi accessibility; không log giá trị `shipmentId` để “xác nhận đã copy”.

### 4.3. MIME không phải giấy phép xử lý mọi loại dữ liệu

Nếu ô nhập chỉ nhận mã vận đơn, hãy nhận **plain text** với giới hạn định dạng. Clipboard có thể có HTML/URI/Intent hoặc nhiều items; không tự coi `ClipData.getItemAt(0).coerceToText(context)` là chuỗi vô hại. Phương thức coercion có thể diễn giải kiểu dữ liệu khác, bao gồm URI/content provider, nên cần chọn quy tắc rõ thay vì tự động kéo dữ liệu ngoài ý muốn.

Nếu user dán một file/ảnh vào màn hình upload, dùng một luồng **import file** riêng với content URI permission, MIME/size validation và copy sang app-private storage khi cần. Không dùng text-only parser để mở `content://` hoặc `file://` tự do.

## 5. Android: clipboard privacy thay đổi theo phiên bản OS

### 5.1. Android 10+: hạn chế đọc clipboard ở nền

Kể từ Android 10 (API 29), Android hạn chế khả năng truy cập clipboard của ứng dụng **không đang có focus/ở foreground**, với ngoại lệ hệ thống như default IME và những trường hợp được hệ điều hành cho phép. Vì thế một background service không thể được thiết kế để **poll clipboard liên tục và chắc chắn đọc mọi thay đổi**.

**Không** khắc phục bằng một foreground service chỉ để theo dõi clipboard, không dùng accessibility service giả danh để đọc nội dung và không đặt một bộ hẹn giờ nền quét text bí mật. Thiết kế dựa trên hành động Paste của user ở màn hình đích.

### 5.2. Android 12+: thông báo khi ứng dụng đọc clipboard

Android 12 (API 31) bổ sung tín hiệu riêng tư hiển thị khi một ứng dụng truy cập nội dung clipboard trong những điều kiện hệ thống áp dụng. Lý do UX và kỹ thuật đều ủng hộ cùng một hướng: **đọc clipboard chỉ tại hành động người dùng có ý định dán**, không tự đọc khi mở màn hình để “đoán xem có mã không”.

Không suy luận rằng “không thấy toast” nghĩa là app chưa đọc clipboard; hành vi thông báo phụ thuộc OS/version, thao tác, ứng dụng và ngoại lệ. Không dùng sự xuất hiện của toast làm bằng chứng kỹ thuật duy nhất.

### 5.3. Android 13+: preview, sensitive content và tự dọn

Android 13 (API 33) cải tiến giao diện xác nhận/preview nội dung sao chép và bổ sung cơ chế **tự dọn clipboard** theo chính sách OS. Từ Android 13, ứng dụng có thể cung cấp hint nhạy cảm qua `ClipDescription.EXTRA_IS_SENSITIVE` để OS **ẩn/giảm preview** thích hợp.

Hai điều không được hứa:

1. **Tự dọn của OS không là đồng hồ bảo mật chính xác** với thời hạn 20/30/60 giây do app yêu cầu.
2. **Sensitive hint không khóa quyền đọc/paste** của ứng dụng khác. Nó chủ yếu là thông tin cho hệ điều hành điều chỉnh biểu diễn; không thay secret expiration, permission hay server validation.

Với Android 12 và các phiên bản thấp hơn có hỗ trợ extras liên quan, tài liệu Android hướng dẫn dùng literal `"android.content.extra.IS_SENSITIVE"` để tương thích với cờ được các OS hỗ trợ. Không giả mọi thiết bị OEM sẽ xử lý tương tự Android 13.

### 5.4. Android: bảng phạm vi hành vi

| Mốc OS | Rủi ro/đặc điểm cần test | Kết luận thiết kế |
| --- | --- | --- |
| Android 9 trở xuống | Khả năng clipboard access khác nền tảng mới, đặc biệt với app nền. | Không đưa secret dài hạn vào clipboard ngay cả khi SDK cũ chưa có cảnh báo. |
| Android 10–11 | Hạn chế đọc clipboard khi app không foreground/không focus. | Không dùng clipboard polling chạy nền. |
| Android 12 | Có notification/toast khi clipboard được đọc theo chính sách. | Đọc theo user gesture, giải thích lý do khi cần. |
| Android 13+ | Preview UI mới, sensitive flag, tự dọn clipboard theo OS. | Gắn hint đúng nhưng không hứa giữ kín hay xóa đúng hạn. |
| Android tương lai/OEM khác | Hành vi có thể thay đổi theo version/security policy. | Kiểm thử trên OS/target thực và fail closed cho dữ liệu nhạy cảm. |

## 6. Android: đánh dấu nội dung nhạy cảm khi người dùng chủ động Copy

### 6.1. Ví dụ Kotlin đặt sensitive hint

```kotlin
import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.content.Context
import android.os.Build
import android.os.PersistableBundle

private const val LEGACY_SENSITIVE_KEY =
    "android.content.extra.IS_SENSITIVE"

fun copyTemporaryVerificationCode(
    context: Context,
    code: String
): Boolean {
    // Chỉ nhận đúng 6 chữ số ASCII. Số 0 đầu là có ý nghĩa.
    if (!Regex("^[0-9]{6}$").matches(code)) return false

    val clipboard = context.getSystemService(
        Context.CLIPBOARD_SERVICE
    ) as ClipboardManager

    val clip = ClipData.newPlainText(
        "Nội dung tạm thời",
        code
    )
    val key = if (Build.VERSION.SDK_INT >=
        Build.VERSION_CODES.TIRAMISU
    ) {
        ClipDescription.EXTRA_IS_SENSITIVE
    } else {
        LEGACY_SENSITIVE_KEY
    }

    val extras = PersistableBundle().apply {
        putBoolean(key, true)
    }
    clip.description.extras = extras

    clipboard.setPrimaryClip(clip)
    return true
}
```

Đây là hàm để gọi **chỉ khi user đã nhấn “Sao chép mã”**, không tự động ngay khi server gửi mã. Với project `compileSdk` cũ chưa có hằng số `ClipDescription.EXTRA_IS_SENSITIVE`, cần nâng SDK phù hợp hoặc cân nhắc literal có tài liệu và test; không bỏ kiểm phiên bản rồi gọi API không hỗ trợ.

### 6.2. Gắn cờ thực sự giúp gì?

Cờ nhạy cảm là **hint dành cho UI của OS** về việc tránh hiển thị nguyên văn nội dung khi hệ điều hành đưa ra preview. Nó **không**:

- Mã hóa `ClipData`.
- Chỉ cho phép một app đích truy cập.
- Cấm user dán mã vào chat, email, trình duyệt hay ứng dụng không đáng tin.
- Ngăn bàn phím/clipboard history của mọi nhà sản xuất trong mọi điều kiện.
- Đảm bảo mã tự hết hạn đúng số giây.
- Thay xác thực một lần/expiry/rate limit phía backend.

Vì vậy có thể dùng cờ như **defense in depth**, không được gọi tính năng này là **“clipboard mã hóa”**.

### 6.3. Vì sao label cũng cần trung tính?

Không đặt `ClipData` label bằng **OTP thật, email riêng tư hoặc access token**. Label có thể được xử lý cùng metadata clipboard hoặc phục vụ thông tin dành cho người dùng. Dùng label ngắn như `"Mã xác nhận"`, `"Đoạn văn bản"` hoặc `"Nội dung tạm thời"`, còn nội dung thực chỉ nằm trong `Item.text` (vẫn là dữ liệu clipboard chia sẻ).

### 6.4. Kiểm nhập đúng định dạng, không tự tạo “token mới”

Mã `042719` phải giữ nguyên cả 6 ký tự. Không dùng:

```kotlin
// SAI: làm mất số 0 đầu.
val code = clipboardText.toInt().toString()

// SAI: ghi lại thời điểm phát mã ngay khi user copy.
val codeExpiredAt = System.currentTimeMillis() + 60_000
```

Thời hạn mã và dữ liệu đã phát được server quản lý. Nếu cần gửi mã, gửi **chuỗi gốc đã validate** qua kết nối bảo mật, kiểm attempt/rate/expiry trên backend; không tạo code hoặc gia hạn bằng việc copy.

## 7. Android: Paste dựa trên hành động người dùng, kiểm đầu vào chặt

### 7.1. Vì sao không đọc trong onResume?

Đọc clipboard ngay khi `Activity.onResume()` khiến app truy cập nội dung user đang giữ dù chưa có hành động paste, dễ làm xuất hiện thông báo truy cập clipboard và có thể lộ dữ liệu ngoài ý muốn. Một luồng rõ ràng hơn:

```text
User mở màn hình nhập mã
  -> App hiển thị ô nhập và nút "Dán mã"
  -> User nhấn nút
  -> App đọc một plain-text item nếu OS cho phép
  -> App validate format/size
  -> App điền form, user có thể kiểm lại
  -> User nhấn Xác nhận hoặc auto-submit theo UX đã công bố
```

Nếu nền tảng hỗ trợ menu paste chuẩn của ô nhập, hãy ưu tiên cho phép người dùng dùng **context menu / keyboard paste**. Nút “Dán mã” chỉ là tiện ích bổ sung, không thay tất cả thao tác nhập liệu chuẩn.

### 7.2. Kotlin: chỉ nhận plain text 6 chữ số

```kotlin
import android.content.ClipDescription
import android.content.ClipboardManager
import android.content.Context

sealed interface PasteCodeResult {
    data class Valid(val value: String) : PasteCodeResult
    data object Empty : PasteCodeResult
    data object UnsupportedType : PasteCodeResult
    data object InvalidFormat : PasteCodeResult
}

fun pasteSixDigitCodeOnUserAction(
    context: Context
): PasteCodeResult {
    val manager = context.getSystemService(
        Context.CLIPBOARD_SERVICE
    ) as ClipboardManager

    val description = manager.primaryClipDescription
        ?: return PasteCodeResult.Empty
    if (!description.hasMimeType(
            ClipDescription.MIMETYPE_TEXT_PLAIN
        )
    ) {
        return PasteCodeResult.UnsupportedType
    }

    val clip = manager.primaryClip
        ?: return PasteCodeResult.Empty
    if (clip.itemCount != 1) {
        return PasteCodeResult.UnsupportedType
    }

    val raw = clip.getItemAt(0).text?.toString()
        ?: return PasteCodeResult.UnsupportedType

    // Không gọi coerceToText để tự mở URI/HTML lạ.
    if (raw.length != 6 || !Regex("[0-9]{6}").matches(raw)) {
        return PasteCodeResult.InvalidFormat
    }
    return PasteCodeResult.Valid(raw)
}
```

**Phạm vi:** ví dụ chọn **ASCII digits** vì contract mã 6 số; không phải mọi ứng dụng nên từ chối Unicode digits hoặc dấu cách. Nếu API chấp nhận định dạng khác (ví dụ mã có dấu gạch nối), tạo validator tương ứng và unit tests. Điều quan trọng là **kiểm theo contract trước khi sử dụng**, không nhận mọi kiểu MIME rồi gọi các hàm coercion không kiểm soát.

### 7.3. Các nhánh lỗi nên có UX

| Kết quả | UX |
| --- | --- |
| `Valid("042719")` | Điền đúng cả số 0 đầu, cho user kiểm tra/gửi. |
| `Empty` | “Clipboard hiện không có mã để dán.” |
| `UnsupportedType` | “Nội dung đã sao chép không phải mã văn bản phù hợp.” |
| `InvalidFormat` | “Mã cần có 6 chữ số.” Không hiển thị nguyên clipboard lạ. |
| Clipboard tạm thời không đọc được | Hiển thị nhập tay, không spam xin quyền khác hoặc crash. |

Trong log chỉ ghi trạng thái kiểu `INVALID_FORMAT`, **không ghi toàn bộ clipboard text** vào analytics/crash reporter. Nếu người dùng đang dùng TalkBack hoặc switch access, cần thông báo trạng thái qua accessible text, không chỉ màu hoặc toast quá nhanh.

### 7.4. Khi dán một URL, không tự mở

Một nội dung clipboard có thể chứa:

```text
https://example.invalid/orders/2048
javascript:alert(1)
file:///private/path
content://untrusted.authority/items/123
https://example.invalid@attacker.example/phish
```

Nếu app cho phép dán link:

1. Parse bằng API URL/URI của nền tảng, không kiểm bằng `startsWith("https://example.invalid")`.
2. Chỉ chấp nhận **scheme https** và exact/correctly matched **host allowlist**.
3. Xác định có cho port, subdomain và redirect hay không; không mặc định cho mọi redirect.
4. Không đưa token/session vào URL bất kỳ từ clipboard.
5. Chỉ mở sau hành động user và kiểm auth/ownership của entity sau khi vào app.

`example.invalid@attacker.example` là ví dụ **userinfo trong URL**: hostname thực có thể là `attacker.example`, nên phép kiểm prefix bằng string là nguy hiểm.

### 7.5. Rich text/HTML và paste injection

Nếu ứng dụng có trình soạn thảo rich text, clipboard có thể mang `text/html`, spans, images hoặc URI. Không đưa HTML thô vào WebView bằng cách tin rằng đã được OS “sanitize”. Cần:

- Allowlist tags/attributes và URL schemes.
- Loại script/event handlers, block dangerous links.
- Giới hạn payload bytes, số nodes, chiều sâu markup trước render.
- Chọn representation thích hợp giữa plain text và HTML theo tính năng.
- Với dữ liệu xuất sang Excel/CSV, đánh giá **formula injection** nếu text bắt đầu bằng `=`, `+`, `-` hoặc `@` khi sau này xuất file.

Đối với ô OTP/mã vận đơn, **đừng tự mở rộng thành rich-text paste** chỉ vì clipboard có HTML.

## 8. Clipboard có file, URI hoặc nhiều item: điều gì thay đổi?

### 8.1. Một item không đồng nghĩa một chuỗi

Android `ClipData.Item` có thể chứa:

- `text` / styled text.
- `htmlText` và plain representation.
- `uri` trỏ tới content provider.
- `intent` trong một số kiểu trao đổi dữ liệu.

Ứng dụng nhận không nên tự lấy `item.uri.path` rồi coi đó là đường dẫn file hệ thống có thể đọc. Với `content://` URI, quyền truy cập do Android cấp theo cơ chế provider/intent/temporary URI grant; việc quyền còn hay không phụ thuộc thao tác và lifecycle. Nên xử lý qua `ContentResolver`, kiểm MIME/size, copy sang app-private storage nếu cần xử lý về sau.

### 8.2. Đường nhập ảnh/file nên tách khỏi text paste

```mermaid
flowchart TD
    A["Paste event"] --> B{"MIME/representation"}
    B -->|Plain text| C["Validator text theo field"]
    B -->|Image/URI| D["Import pipeline: permission/size/MIME"]
    B -->|HTML| E["Sanitize rich content hoặc convert plain"]
    B -->|Unknown/too large| F["Reject + explain safe fallback"]
    D --> G["App-private durable file"]
    G --> H["Metadata and privacy checks before upload"]
```

File nhập qua clipboard phải đi qua cùng security checks như file chọn từ Photo Picker/Storage Access Framework:

- Validate **magic bytes/content**, không tin MIME extension duy nhất.
- Giới hạn kích thước và kiểm RAM/decode budget.
- Kiểm EXIF GPS/metadata có cần giữ hay loại bỏ.
- Không upload file bằng URI có quyền tạm sau khi process chết nếu chưa stage.
- Không lưu raw URI nhạy cảm vào logs.
- Không cấp quyền đọc một provider nội bộ cho tất cả ứng dụng chỉ để paste tiện hơn.

### 8.3. Quyền truy cập URI không thể được hứa vô hạn

Nếu ứng dụng khác đặt một `content://` URI lên clipboard, app nhận chỉ nên đọc khi **OS và provider cho phép**. Quyền đó có thể không kéo dài qua restart/đổi owner, tùy cơ chế grant. **Không** chuyển URI từ clipboard vào WorkManager job sẽ chạy sau một ngày rồi giả chắc chắn còn đọc được. Nếu business cần xử lý nền, import dữ liệu vào storage của ứng dụng và lưu một reference bền.

## 9. Có nên tự xóa clipboard sau 30 giây?

### 9.1. Vấn đề ownership: clipboard có thể đã bị người dùng đổi

Xét timeline:

| Thời điểm | Sự kiện |
| --- | --- |
| 10:00:00 | App A copy mã `042719` và lập lịch “xóa sau 30 giây”. |
| 10:00:10 | User sang app B, copy một địa chỉ quan trọng. |
| 10:00:30 | Callback của A chạy và gọi `clearPrimaryClip`. |
| 10:00:31 | User định dán địa chỉ vừa copy nhưng clipboard trống. |

Đây là lỗi **phá dữ liệu clipboard hiện tại của người dùng**. Không nên dùng một timer xóa **vô điều kiện**. Nếu một tính năng cần “dọn khi còn nguyên nội dung của mình”, app cũng không thể bảo đảm sẽ đọc/so sánh clipboard ở background do giới hạn OS, và việc so sánh secret có thể khiến app phải giữ bản sao không cần thiết.

### 9.2. Xóa theo yêu cầu của user khác xóa tự động

Android có `ClipboardManager.clearPrimaryClip()` ở các phiên bản hỗ trợ. Nếu người dùng nhấn nút **“Xóa clipboard hiện tại”** và UI giải thích rằng sẽ xóa *bất kỳ nội dung nào đang có*, lệnh đó rõ ý định hơn một timer âm thầm. Tuy vậy:

- Nó xóa **clipboard hiện tại** trên thiết bị theo API, không thu hồi bytes đã được app khác paste/ghi lại.
- Không bảo đảm xóa lịch sử bàn phím, bản đã đồng bộ sang thiết bị khác hoặc ảnh chụp màn hình preview.
- Nếu app đang background, không nên giả sẽ đọc/xóa được đúng thời điểm.
- Nếu cần tự dọn, hãy ưu tiên **cơ chế hệ điều hành** mà không đưa lời hứa bảo mật vượt khả năng.

### 9.3. Android: thao tác Clear theo hành động trực tiếp

```kotlin
import android.content.ClipboardManager
import android.content.Context
import android.os.Build

fun clearCurrentClipboardAfterUserConfirmation(
    context: Context
): Boolean {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.P) {
        return false // Cần UX/fallback riêng cho API cũ.
    }

    val manager = context.getSystemService(
        Context.CLIPBOARD_SERVICE
    ) as ClipboardManager
    manager.clearPrimaryClip()
    return true
}
```

Không quảng bá nút này là **“xóa dấu vết bí mật trên mọi ứng dụng”**; đây là thao tác giảm khả năng một lần paste về sau nhìn thấy nội dung hiện tại, không phải cơ chế thu hồi dữ liệu đã được chia sẻ.

### 9.4. Thời hạn có hiệu lực thuộc hệ thống nghiệp vụ

Ví dụ server phát mã `042719` với `expiresAtUtc` đã xác định:

```text
User copies at t0:
  clipboard may keep code until OS/user/another app changes it

Server validates at t1:
  reject when code expired/reused/rate limited

Security guarantee:
  server expiry + one-time use + account binding
  NOT "clipboard was cleared at t0 + 30s"
```

Nếu app chỉ có client timer, user đổi đồng hồ hoặc app bị OS suspend có thể khiến timer sai; server vẫn phải enforce expiry/attempt policy.

## 10. iOS: UIPasteboard và sự khác nhau giữa sao chép với dán

### 10.1. UIPasteboard.general là pasteboard dùng chung

Trên iOS/iPadOS, `UIPasteboard.general` cho phép app ghi/đọc những representation được hệ thống hỗ trợ, theo cơ chế quyền riêng tư hiện hành. Nó không phải `UserDefaults`, không phải `Keychain` và không có quyền sở hữu độc quyền của app. Nội dung có thể được dán từ ứng dụng khác nếu OS và người dùng cho phép.

API thường gặp:

| API | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `UIPasteboard.general.string` | Đọc/ghi một chuỗi đơn giản. | Read programmatically có thể kích hoạt cảnh báo/quyền dán theo OS. |
| `UIPasteboard.general.setItems(_:options:)` | Ghi danh sách representation kèm tùy chọn hỗ trợ. | Local-only/expiration không phải encryption/allowlist app nhận. |
| `UIPasteboard.OptionsKey.localOnly` | Đánh dấu nội dung chỉ lưu theo phạm vi thiết bị thay vì đi qua cơ chế handoff/Universal Clipboard được hỗ trợ. | App khác trên **cùng thiết bị** vẫn có thể paste khi được OS cho phép. |
| `UIPasteboard.OptionsKey.expirationDate` | Yêu cầu hệ thống đặt thời hạn nội dung pasteboard. | Không thay hạn hiệu lực server hay thu hồi dữ liệu đã paste. |
| `UIPasteControl` | Điều khiển Paste do hệ thống cung cấp cho UIKit. | Cần target/paste configuration đúng; không là quyền đọc vô hạn. |
| SwiftUI `PasteButton` | Cung cấp thao tác paste theo kiểu dữ liệu thông qua giao diện chuẩn. | Cần hệ điều hành và loại Transferable được hỗ trợ. |

Không nên dựa vào một **changeCount** hay notification khi pasteboard thay đổi để bí mật theo dõi user đã copy gì trong app khác. Ngay cả khi SDK cung cấp thông tin thay đổi, các hạn chế đọc theo OS và lựa chọn riêng tư của user vẫn áp dụng.

### 10.2. iOS: copy có nút riêng

```swift
import UIKit

@MainActor
func copyShipmentIdOnUserTap(_ shipmentId: String) -> Bool {
    guard !shipmentId.isEmpty,
          shipmentId.count <= 128 else {
        return false
    }
    UIPasteboard.general.string = shipmentId
    return true
}
```

Chỉ gọi khi user bấm **“Sao chép mã vận đơn”**, không gọi lúc app foreground hoặc API tự nhận một mã. Sau khi copy có thể hiện snackbar/toast trong app theo cách hỗ trợ VoiceOver. Không đọc ngược pasteboard chỉ để xác nhận copy và không đưa `shipmentId` vào analytics.

### 10.3. Đọc pasteboard theo cách cũ có thể sinh prompt

```swift
import UIKit

// Chỉ là ví dụ API, không nên gọi tự động ở init/onAppear.
func readClipboardFromExplicitUserTap() -> String? {
    UIPasteboard.general.string
}
```

Trên iOS 16+, việc ứng dụng **đọc pasteboard bằng code** khi nội dung từ ứng dụng khác có thể dẫn đến **lời nhắc cho phép dán**. Việc developer tự tạo một nút “Dán” rồi đọc `UIPasteboard.general.string` trong handler **không đồng nghĩa luôn tránh được prompt**. Các thao tác paste được hệ thống nhận biết (menu Paste chuẩn, `UIPasteControl`, SwiftUI `PasteButton`) có cơ chế tương tác và quyền riêng tư phù hợp hơn trong những trường hợp được hỗ trợ.

Nếu người dùng từ chối paste:

- Không coi đó là lỗi tài khoản hay security breach.
- Không lặp popup bằng cách đọc pasteboard liên tục.
- Cho phép nhập tay hoặc dùng autofill nếu phù hợp.
- Không yêu cầu user cấp quyền paste bằng một instruction gây hiểu nhầm về phạm vi dữ liệu app muốn đọc.

### 10.4. iOS “Paste from Other Apps” là lựa chọn của user

Một số phiên bản iOS có thiết lập quyền **Paste from Other Apps** theo ứng dụng, ảnh hưởng hành vi truy cập pasteboard liên ứng dụng. Tên lựa chọn, vị trí và trường hợp hiện prompt có thể khác nhau theo phiên bản OS. Vì vậy không giả **“mọi iPhone đều luôn hỏi”** hoặc **“user đã đồng ý một lần là app được phép scan pasteboard mãi mãi”**.

Thiết kế phải đúng kể cả khi:

1. OS yêu cầu người dùng cho phép paste.
2. User chọn từ chối.
3. User chuyển lựa chọn trong Settings.
4. Clipboard không có văn bản phù hợp.
5. Ứng dụng đích không hỗ trợ kiểu representation được copy.

## 11. iOS 16+: ưu tiên PasteButton và UIPasteControl khi phù hợp

### 11.1. SwiftUI: nút PasteButton rõ ý định

Ví dụ nhận một mã xác nhận có **đúng 6 chữ số ASCII** mà không đọc pasteboard trong `onAppear`:

```swift
import SwiftUI

@available(iOS 16.0, *)
struct VerificationCodePasteView: View {
    @State private var code = ""
    @State private var message = ""

    var body: some View {
        VStack(spacing: 12) {
            TextField("Nhập mã 6 chữ số", text: $code)
                .keyboardType(.numberPad)
                .textContentType(.oneTimeCode)
                .accessibilityLabel("Mã xác nhận")

            PasteButton(payloadType: String.self) { values in
                guard let candidate = values.first else {
                    message = "Không có văn bản để dán."
                    return
                }

                if candidate.range(
                    of: "^[0-9]{6}$",
                    options: .regularExpression
                ) != nil {
                    code = candidate
                    message = "Đã điền mã từ clipboard."
                } else {
                    message = "Nội dung phải có 6 chữ số."
                }
            }
            .labelStyle(.titleAndIcon)

            Text(message)
                .accessibilityAddTraits(.updatesFrequently)
        }
        .padding()
    }
}
```

**Giới hạn và QA:** đây là ví dụ SwiftUI dành cho iOS 16+ sử dụng API PasteButton; cần kiểm đúng cách các version SDK hiện tại xử lý `Transferable`, visibility, disabled state và accessibility. Nếu ứng dụng hỗ trợ iOS cũ, dùng **menu Paste chuẩn** của `UITextField`/`TextField` hoặc một flow có thông báo quyền rõ, không cố áp toàn bộ API iOS 16 xuống thiết bị cũ.

`.textContentType(.oneTimeCode)` cho hệ thống gợi ý điền mã một lần trong bối cảnh phù hợp; nó **không** tự bỏ qua chính sách bảo mật OTP của backend và không đảm bảo mọi tin nhắn/email đều được nhận diện.

### 11.2. UIKit: UIPasteControl thay vì tự đọc ngầm

Trong UIKit từ iOS 16, `UIPasteControl` cho phép tích hợp thao tác Paste theo giao diện hệ thống. Ứng dụng cần cấu hình **target tuân `UIPasteConfigurationSupporting`**, khai kiểu có thể paste và implement phương thức paste nhận item providers theo SDK. Đây là một đường user-initiated chuyên biệt hơn việc đọc `UIPasteboard.general.string` trong một observer âm thầm.

Không dùng `UIPasteControl` như bằng chứng:

- Dữ liệu dán luôn hợp lệ cho mọi ô form.
- App được quyền đọc tất cả MIME types vô hạn.
- Không có clipboard prompt nào trên bất kỳ OS version nào.
- User được bảo vệ khỏi URL/HTML chứa nội dung độc hại.

Ngay sau callback paste vẫn phải **validate/sanitize dữ liệu ở phía ứng dụng**.

### 11.3. Sử dụng ô nhập có Paste chuẩn

Với một ô OTP thông thường:

- Cho phép user chạm giữ và chọn **Paste** nếu hệ thống hỗ trợ.
- Cho phép bàn phím đề xuất mã một lần.
- Giữ trạng thái form không thay đổi khi user từ chối Paste.
- Không tự động gửi một giao dịch lớn ngay khi một clipboard item bất kỳ có dạng 6 chữ số.
- Dùng server-side expiry, account binding và rate limiting.

Nếu ứng dụng tự động submit OTP sau đủ 6 chữ số, cần nêu điều này trong UX và có cơ chế xử lý lỗi/đếm attempt đúng; clipboard chỉ cung cấp input, không chứng minh user đã xác nhận giao dịch cuối cùng.

### 11.4. Khi nào PasteButton không phải công cụ đúng?

Nếu màn hình cần import một PDF hoặc ảnh, không nên giả `String.self` có thể đại diện tệp. Cần chọn đúng loại `Transferable`/UTType, giới hạn kích thước, định dạng và chuyển file vào app-owned storage khi cần. Nếu app cần chia sẻ một nội dung sang bên ngoài, dùng `ShareLink`/`UIActivityViewController` có thể thể hiện intent chọn đích rõ hơn clipboard.

## 12. iOS: localOnly, expirationDate và Universal Clipboard

### 12.1. Ví dụ copy mã tạm với tùy chọn pasteboard

```swift
import UIKit
import UniformTypeIdentifiers

@MainActor
func copyTemporaryCodeOnUserTap(
    _ code: String
) -> Bool {
    guard code.range(
        of: "^[0-9]{6}$",
        options: .regularExpression
    ) != nil else {
        return false
    }

    UIPasteboard.general.setItems(
        [[UTType.utf8PlainText.identifier: code]],
        options: [
            .localOnly: true,
            .expirationDate: Date().addingTimeInterval(60)
        ]
    )
    return true
}
```

Điều kiện thực tế:

- `localOnly=true` nhằm hạn chế nội dung đi qua **Universal Clipboard** sang thiết bị khác trong phạm vi tùy chọn mà hệ thống hỗ trợ. Nó **không** biến general pasteboard thành vùng chỉ app này đọc được trên cùng iPhone.
- `expirationDate` là một **tùy chọn hệ điều hành** cho item clipboard; không thể dùng làm chứng cứ secret không còn tồn tại ở ứng dụng đã paste, history hoặc bên nhận.
- **Hạn mã tại backend** vẫn phải được kiểm độc lập: nếu mã hết hạn ở server lúc 10:00:45 thì không được chấp nhận lúc 10:01:00 chỉ vì pasteboard expiry ở 60 giây.
- Tùy chọn cụ thể/OS behavior cần test trên iOS versions, không giả mọi thiết bị cùng dọn chính xác tại một thời điểm.

### 12.2. Universal Clipboard làm thay đổi bề mặt rủi ro

Universal Clipboard có thể cho người dùng copy trên một thiết bị Apple và paste trên thiết bị Apple khác đủ điều kiện, tùy cấu hình hệ thống/tài khoản/kết nối. Khi copy **PII/mã tạm**, cần cân nhắc:

1. User có thực sự muốn chuyển mã qua thiết bị khác không?
2. Mã có được server ràng buộc với account/device/flow không?
3. Có thể dùng `localOnly` cho nội dung nhạy cảm khi sản phẩm không cần handoff không?
4. Nếu người dùng đã paste sang thiết bị khác, app ban đầu có thể thu hồi nội dung đó không? **Không**.

**Local-only không đồng nghĩa không bao giờ lộ**: người dùng vẫn có thể copy màn hình, nhập lại, paste trong app khác trên cùng thiết bị hoặc chuyển bằng một kênh khác.

### 12.3. Clipboard expiration khác session expiration

| Loại hết hạn | Ai quản lý | Điều bảo đảm |
| --- | --- | --- |
| `UIPasteboard.expirationDate` | OS/pasteboard. | Một cơ chế vòng đời nội dung pasteboard theo SDK/OS; không chứng minh mã không bị lưu nơi khác. |
| Hết hạn mã OTP | Backend/auth domain. | Server từ chối mã quá hạn hoặc đã sử dụng theo contract. |
| Hết hạn access token | Authorization server. | API từ chối token không còn hợp lệ, có revoke/rotation policy. |
| UI countdown | Ứng dụng hiển thị. | Chỉ là hiển thị từ deadline hợp lệ, có thể lệch nếu client clock chưa đúng. |

Không đặt các thời điểm này phụ thuộc vào việc app còn chạy nền hay không. Nếu user tắt app, **server vẫn phải từ chối token hết hạn**.

### 12.4. Đừng đụng clipboard trên mỗi lần scene active

Trong SwiftUI/UIScene lifecycle, một app có thể active/inactive nhiều lần khi user chuyển ứng dụng. Không tự đọc `UIPasteboard.general.string` trong `scenePhase == .active`, `viewDidAppear` hoặc `applicationDidBecomeActive` chỉ để “xem user vừa copy mã nào”. Điều đó xâm phạm kỳ vọng quyền riêng tư, có thể trigger paste prompt và tạo sự khác biệt khó debug giữa thiết bị.

Thay vào đó, hiển thị **Paste button** hoặc chọn Autofill theo ngữ cảnh và để user chủ động cung cấp nội dung.

## 13. Thiết kế hành động Copy/Paste theo dữ liệu và mục đích

### 13.1. Câu hỏi trước khi đặt một nút Copy

Đối với mỗi trường dữ liệu, đội thiết kế nên trả lời:

1. Người dùng cần **chuyển đến đâu**: vào một form trong app, app đối tác, chat, website hay lưu offline?
2. Nội dung có thể gây thiệt hại nếu **bất kỳ app nào paste được** không?
3. Có cách **auto-fill, deep link hoặc share sheet có đích rõ** thay clipboard không?
4. Có thể chỉ copy **một phần** dữ liệu, thay vì nguyên bản ghi nhạy cảm không?
5. Người dùng có thể **kiểm lại** giá trị vừa dán trước khi gửi một lệnh quan trọng không?
6. Có cần **expiry/one-time use phía server** và revoke token không?
7. Nếu user copy xong nhưng app bị force-stop, tính năng còn an toàn không?

Nút “Sao chép” thường rẻ về implementation nhưng có thể đắt về privacy và support khi nội dung là mã xác thực, địa chỉ khách, dữ liệu sức khỏe hay credential.

### 13.2. Ma trận quyết định theo nhóm dữ liệu

| Dữ liệu | Copy vào clipboard? | Lựa chọn ưu tiên hơn nếu có | Lưu ý |
| --- | --- | --- | --- |
| Mã vận đơn/ID công khai có scope. | Có thể, user nhấn. | Copy chính trường cần thiết. | Không log giá trị, giữ leading zeros/format. |
| Địa chỉ khách hàng. | Chỉ nếu nghiệp vụ cho phép và user chủ động. | Share sheet/đích bản đồ được duyệt, hoặc hiển thị nội bộ. | Hạn chế PII, không tự copy khi mở màn hình. |
| Số điện thoại khách. | Cẩn trọng. | Nút Gọi qua dialer hoặc share có xác nhận. | Không giả sao chép số là user muốn công khai. |
| OTP/mã xác nhận ngắn hạn. | Chỉ khi thật cần chuyển thủ công. | OS OTP autofill/deep link/handoff đáng tin. | Server expiry, one-time use, rate limits. |
| Mật khẩu đăng nhập. | Hạn chế tối đa theo product/security policy. | Password manager, Autofill/Credential Manager. | Copy password có thể đi vào history/sync; không là kênh mặc định tốt. |
| Refresh token/API key/session cookie. | **Không trong UX thông thường.** | Keychain, Android Keystore-backed storage, credential SDK. | Sensitive hint không biến clipboard thành kho secret. |
| Ảnh hóa đơn/PDF. | Không copy bytes vào plain text. | Share sheet + URI grant/file-backed transfer. | File permission, MIME, retention, metadata. |
| URL thanh toán. | Có thể theo policy. | Verified App Links/Universal Links/deep link có auth. | Phải kiểm scheme/host; không chứa bearer token dài hạn. |

### 13.3. Share sheet khi có đích nhận rõ

Ví dụ nhân viên cần gửi một file PDF đã ký sang ứng dụng đối tác. Clipboard plain text không phải giao thức file transfer. Trên Android:

- Tạo content URI từ provider phù hợp (ví dụ FileProvider).
- Dùng `ACTION_SEND` hoặc cơ chế chia sẻ tương ứng với MIME type.
- Đặt quyền truy cập URI tạm theo chính sách, không public file path tùy ý.
- Chỉ xuất đúng tệp được user chọn và tách metadata nhạy cảm nếu cần.

Trên iOS:

- Dùng `UIActivityViewController`/`ShareLink` theo phiên bản UI.
- Cung cấp `URL` tệp tạm đã bảo vệ hoặc Transferable representation phù hợp.
- Theo dõi lifecycle cleanup nếu app đã tạo một file dùng để chia sẻ; không xóa trước khi hệ thống nhận.
- Không hứa app có thể xóa bản file mà app đích đã lưu.

Share sheet **không tự động bảo mật tuyệt đối**; user vẫn có thể chọn nhầm app. Nhưng nó thể hiện **đích chia sẻ và hành động** rõ hơn so với ghi mọi thứ vào clipboard vô điều kiện.

### 13.4. Bảo vệ trường nhập mật khẩu không đồng nghĩa bảo vệ clipboard

Android password input type và iOS `SecureField` có tác dụng giảm hiển thị/quan sát nội dung khi nhập trên màn hình, nhưng:

- Nếu app có nút “Copy password”, nội dung vẫn đi ra clipboard.
- Màn hình bị bảo vệ screenshot không ngăn clipboard text được dán sang app khác.
- Keyboard/IME, accessibility và Autofill có cơ chế riêng cần tuân theo.
- Không tự “disable paste everywhere” khiến người dùng không dùng được password manager; giải quyết threat model đúng thay vì hy sinh accessibility.

Đặc biệt **`FLAG_SECURE` trên Android bảo vệ một số đường capture của cửa sổ**, không phải cơ chế mã hóa `ClipData`. Tương tự một `SecureField` không biến `UIPasteboard.general` thành Keychain.

### 13.5. UX tốt cần cho phép người dùng sửa và kiểm lại

Với URL/địa chỉ ví/số tiền/mã xác nhận, hãy cân nhắc:

- Cho user nhìn lại **giá trị sẽ gửi** theo chính sách hiển thị, không tự submit giao dịch quan trọng ngay vì paste.
- Giữ copy/paste có accessible labels và feedback.
- Không xóa nội dung input/form khác khi paste thất bại.
- Không auto-trim/auto-format khiến input không còn khớp contract; nếu normalize, giải thích rõ.
- Có đường nhập tay/scan/choose file khi clipboard không khả dụng.

## 14. Vòng đời ứng dụng: foreground, background, restart và nhiều tài khoản

### 14.1. Clipboard nằm ngoài lifecycle của Activity/Scene

Android Activity/Compose screen có thể bị destroy/recreate; iOS View/Scene có thể inactive/suspended. Clipboard vẫn do OS quản, không chịu ràng buộc giống một `ViewModel`, `@State` hoặc SQLite record. Vì thế:

- Không suy ra clipboard đã trống khi Activity bị destroy.
- Không suy ra mã còn đó khi app mở lại vì OS/user/ứng dụng khác có thể thay đổi.
- Không dùng clipboard như nguồn dữ liệu bền cho công việc background.
- Không dùng background task/Worker để polling clipboard hoặc hứa dọn đúng giờ.

### 14.2. Khi account A logout và B login

Tình huống:

```text
09:00 User A copy địa chỉ khách thuộc tenant A
09:01 User A logout; user B login
09:02 Clipboard vẫn có thể đang giữ địa chỉ A
09:03 User B mở form và nhấn Paste
```

Nếu form chỉ nhận text, **không có cách chung để app biết chắc chuỗi vừa dán thuộc tenant A hay B**. Cần giải quyết từ nhiều tầng:

1. UI của B **không tự đọc/dán** clipboard khi mở form.
2. Nếu B chủ động dán một địa chỉ, app validate format theo trường và yêu cầu user xác nhận khi rủi ro cao.
3. Những thao tác có quyền (truy xuất đơn A, đính kèm file A) phải qua **server account/tenant authorization**.
4. Khi logout, app hủy/khóa view và cache dữ liệu A theo policy; không giữ `copiedSecretFromA` trong singleton dùng chung cho B.
5. Có thể cung cấp **lựa chọn xóa clipboard với giải thích rõ**, nhưng không coi đó là bảo đảm đã thu hồi PII đã copy.

### 14.3. Không tự đọc clipboard trên login

App có thể muốn phát hiện một mã mời hoặc OTP từ clipboard khi user vào login. Nhưng **tự đọc lúc login** gây rủi ro cao vì đây là thời điểm user có thể đã copy password/token từ password manager/ứng dụng khác.

Thay vì scan tự động:

- Dùng Autofill/OTP suggestion của OS.
- Có nút Paste chuẩn hoặc PasteButton/PasteControl nơi được hỗ trợ.
- Chỉ parse khi user cung cấp input.
- Nếu mã dán thuộc account khác, backend kiểm scope.

Không coi “clipboard có 6 chữ số” là quyền tự động đăng nhập hoặc xác nhận đơn.

### 14.4. Multi-window và keyboard

Trên Android split-screen, app không nên tin một biến `isForeground=true` từ Activity duy nhất làm bằng chứng được phép đọc clipboard ở mọi thời điểm; tình trạng **focus** và chính sách OS mới là điều kiện truy cập thực tế. Trên iPadOS có thể có nhiều scenes/windows, user paste ở một scene trong khi scene khác đang hiện dữ liệu tenant khác. Store form/input và session scope phải được tổ chức đúng.

Với bàn phím bên thứ ba, app không nên giả mọi chức năng clipboard history/preview hoạt động giống nhau; cần test keyboard mặc định và ít nhất một cấu hình đầu vào đại diện, tránh thao tác dựa vào hành vi đặc thù của một IME.

### 14.5. Nếu app cần sao chép trong workflow offline

Giả sử nhân viên offline copy mã phiếu cho đồng nghiệp. Clipboard có thể là **cơ chế chuyển text tạm**, nhưng nguồn dữ liệu phiếu vẫn phải nằm trong **DB offline có ràng buộc tài khoản**. Nếu OS xóa clipboard, app có thể cho user copy lại từ phiếu theo quyền, **không mất operation nghiệp vụ**.

Nếu app dự định upload mã/tệp nhờ WorkManager hoặc BGTaskScheduler, phải đọc từ **DB/file riêng** chứ không đọc lại clipboard sau 30 phút. Clipboard không hỗ trợ hợp đồng durable work.

## 15. Bảo vệ dữ liệu nhạy cảm: thứ gì thực sự có tác dụng?

### 15.1. Mô hình nhiều lớp, không có một “sensitive=true” thần kỳ

| Lớp | Biện pháp | Giới hạn |
| --- | --- | --- |
| **Không đưa secret ra ngoài** | Dùng Keychain/Keystore, Autofill/Credential Manager, deep link/handoff. | UX có thể cần thiết kế thêm. |
| **Minimize** | Chỉ copy đúng mã/ngắn dữ liệu user chọn, không copy cả JSON/PII. | Phần đã copy vẫn có thể bị dán/lưu. |
| **User intent** | Copy button và Paste action rõ, không scan ngầm. | User có thể vẫn chọn nhầm đích paste. |
| **OS presentation hint** | Android `EXTRA_IS_SENSITIVE`; iOS paste interactions chuẩn. | Không mã hóa, không tạo quyền app-specific. |
| **Local-only/expiration** | iOS `localOnly/expirationDate`; hành vi auto-clear do OS. | Không thu hồi những bản đã được nhận, không cam kết timing. |
| **Input validation** | MIME/size/format/allowlist, URI security. | Không bảo vệ nội dung đã rò khỏi app nguồn. |
| **Domain security** | Token expiry, revoke, one-time use, rate limit, tenant auth. | Cần backend đúng và không tin client. |
| **Audit/privacy** | Không log raw clipboard, test account switch. | Không xóa được lịch sử của bên thứ ba. |

### 15.2. Android Keystore và iOS Keychain được dùng để làm gì?

**Android Keystore** dùng để quản lý khóa mật mã với các chính sách bảo vệ được hệ thống hỗ trợ. Ứng dụng có thể dùng các cơ chế lưu trữ/crypto thích hợp để bảo vệ token ở trạng thái lưu local, thay vì đưa token ra clipboard để “chuyển cho service”. Lựa chọn thư viện/cơ chế lưu trữ cần tương thích Android API, backup policy và threat model.

**iOS Keychain** là kênh lưu credential và secrets với access controls/data protection phù hợp; nó khác hoàn toàn `UIPasteboard.general`. Nếu tính năng dùng passkey/password manager, hãy triển khai API credential/authentication của nền tảng thay vì tái tạo “copy password sang clipboard”.

**Không có lý do hợp lệ chung để dùng clipboard làm IPC bí mật giữa các thành phần nội bộ của cùng app.** Dùng repository, bound service, intents với explicit component và quyền kiểm soát, hoặc cơ chế chia sẻ có security contract riêng.

### 15.3. Token đã copy phải được coi như đã chia sẻ

Nếu một bearer token đã bị copy vào clipboard:

1. Không tin rằng việc clear clipboard sẽ xóa các bản đã bị paste/chụp.
2. Tùy tính nhạy cảm và bằng chứng rủi ro, thực hiện **rotate/revoke token** ở authorization server.
3. Xác định sessions nào đã được tạo/đọc bằng token cũ nếu có audit.
4. Không đưa token vào log khi điều tra sự cố.
5. Thay đổi UI để loại hành vi copy token khỏi flow thường.

Chỉ dán một token vào một ứng dụng khác có thể đủ tạo rủi ro lớn dù clipboard được dọn ngay sau đó. **Cơ chế server revoke/token binding** mới giảm khả năng lạm dụng tiếp tục.

### 15.4. OTP và mã một lần

Một OTP an toàn hơn khi:

- Có thời hạn hiệu lực **phía server**.
- Dùng một lần hoặc có cơ chế chống replay.
- Bị ràng buộc với đúng tài khoản/purpose/transaction khi cần.
- Có rate limit, lockout và audit thích hợp.
- Không chứa thông tin nhạy cảm khác trong clipboard label.
- Hỗ trợ AutoFill để giảm nhu cầu copy/paste giữa app.

Đừng dùng `clipboard expiration=60s` làm thay thế cho server TTL=60s. Hai cơ chế khác mục đích; user vẫn có thể nhớ/chụp một mã đã copy.

### 15.5. Privacy by default trong tài liệu sản phẩm

Thay vì quảng cáo:

> “Dữ liệu copy được bảo mật và tự hủy sau 30 giây trên mọi điện thoại.”

Nên ghi:

> “Khi bạn nhấn Sao chép, nội dung được đưa vào clipboard của thiết bị để dán sang ứng dụng khác. Với mã nhạy cảm, chúng tôi giảm bản xem trước khi nền tảng hỗ trợ; mã vẫn có thời hạn hiệu lực do hệ thống xác thực kiểm soát.”

Lời giải thích đúng sẽ giúp người dùng hiểu sự khác biệt giữa **tiện ích Copy** và **phạm vi kiểm soát dữ liệu thực tế**.

## 16. Dữ liệu clipboard là input không đáng tin: xử lý ở tầng domain

### 16.1. Không tin nội dung vừa dán là do app của mình tạo

Giả sử app vừa copy một địa chỉ ví `0xABCD...`. Ứng dụng khác hoặc user có thể thay clipboard. Khi app nhận một địa chỉ dán vào form chuyển tiền, phải kiểm toàn bộ định dạng/network/chain và cho user xác nhận, không chỉ so sánh “chuỗi có vẻ giống địa chỉ ví”. Với địa chỉ liên quan tiền hoặc quyền truy cập, giữ **phân biệt input đã paste và giá trị đã xác nhận**.

### 16.2. Cần bao nhiêu bước validation?

Một pipeline chung:

```mermaid
flowchart TD
    A["User-initiated Paste"] --> B["OS supplies representation"]
    B --> C{"Allowed type and byte budget?"}
    C -->|Không| X["Reject with accessible message"]
    C -->|Có| D["Normalize according to field contract"]
    D --> E{"Syntax/length/domain checks?"}
    E -->|Không| X
    E -->|Có| F["Show/review in UI"]
    F --> G["Authorized API or local domain operation"]
    G --> H["Server validates permission/expiry/business rules"]
```

Ví dụ:

| Trường | Kiểu mong đợi | Kiểm tối thiểu |
| --- | --- | --- |
| OTP 6 số | Plain text | ASCII digits đúng 6 ký tự, giữ 0 đầu, backend expiry. |
| Mã vận đơn | Plain text | Regex/prefix/length theo backend, không dùng trực tiếp làm quyền xem. |
| Email | Text | Parse theo tiêu chuẩn product, không tin chứa @ là hợp lệ. |
| URL đơn hàng | URI | HTTPS + exact allowlist host + auth, không open tự động. |
| Địa chỉ giao hàng | Text | Length/normalization có chủ đích, không làm mất dấu tiếng Việt. |
| Số tiền | Text | Locale/currency precision, không parse sai `1.000,50`. |
| Ảnh/file | File representation | MIME/content validation, size/decode limits, import ownership. |

### 16.3. Unicode, ký tự ẩn và confusables

Một text chứa:

```text
"SHIP-2048-X7"
"SHIP-2048-\u200bX7"      (có ký tự zero-width)
"0" ASCII versus glyphs looking similar
"é" as one composed code point or combining sequence
```

có thể trông giống nhau trên màn hình nhưng bytes khác. Quy tắc normalize phải **phụ thuộc trường**:

- Với OTP mã 6 số ASCII: từ chối Unicode digits/zero-width nếu contract chỉ cho ASCII.
- Với tên người/địa chỉ tiếng Việt: không tự loại dấu/ghép Unicode theo cách làm sai danh tính.
- Với URL/host: dùng URL parser/IDNA rules và exact host checks; không tự chấp nhận homoglyph tên miền.
- Với giá trị cryptographic/hash/token: **không normalize tùy tiện**, vì thay một byte có thể biến nội dung thành giá trị khác.

Không áp một `trim().lowercase()` chung cho mọi clipboard text. Với mã case-sensitive, token hoặc chữ ký, thao tác này có thể làm dữ liệu sai.

### 16.4. Giới hạn kích thước trước khi xử lý sâu

Nếu clipboard chứa một văn bản 10 MiB nhưng ô nhập chỉ chấp nhận mã 6 số:

- Đừng copy toàn bộ vào state/UI/logs rồi mới validate.
- Kiểm representation/size càng sớm càng tốt.
- Không parse HTML/JSON không cần thiết.
- Không dùng regex với pattern có nguy cơ catastrophic backtracking trên input quá lớn.
- Nếu paste ảnh, dùng streaming/decode budget phù hợp.

Ví dụ Kotlin:

```kotlin
fun parseShippingId(raw: String): String? {
    // Contract minh họa: SHIP-<4 digits>-<2 alphanumerics>.
    if (raw.length > 32) return null
    return raw.takeIf {
        Regex("^SHIP-[0-9]{4}-[A-Z0-9]{2}$").matches(it)
    }
}
```

Validator trên là **minh họa format**, không đại diện tất cả mã vận đơn có thật. Server vẫn phải xác thực tenant/owner khi tra cứu mã đã dán.

### 16.5. Không đưa clipboard vào log/analytics khi báo lỗi

Phản mẫu:

```text
Analytics.log("paste_failed", {
    "rawClipboard": clipboardText,
    "userId": user.email,
    "fullUri": clipboardUri
})
```

Nên ghi:

```text
Analytics.log("paste_attempt", {
    "field": "verification_code",
    "outcome": "invalid_format",
    "source": "user_initiated_paste",
    "sizeBucket": "small",
    "platform": "android"
})
```

Cũng không ghi nội dung clipboard vào crash reporter thông qua exception text, `toString()` của một payload, debug snackbar hoặc state snapshot. Với dữ liệu nhạy cảm, tốt hơn không log độ dài chính xác nếu nó có thể tiết lộ loại secret; dùng nhóm size và policy lưu trữ ngắn.

## 17. Kiến trúc tích hợp: giao diện, adapter hệ điều hành và domain policy

### 17.1. Không để View tự quyết định mọi chính sách bảo mật

Một kiến trúc đơn giản:

```mermaid
flowchart TB
    UI["UI Copy/Paste actions"] --> U["ClipboardUseCase"]
    U --> POLICY["ClipboardPolicy: field/type/sensitivity"]
    U --> VAL["PasteValidator: MIME/length/syntax"]
    U --> OS["Platform Clipboard Adapter"]
    OS --> AND["Android ClipboardManager"]
    OS --> IOS["iOS UIPasteboard/PasteButton"]
    U --> AUTH["Current Session / Tenant"]
    VAL --> REPO["Repository / Authorized Backend"]
    REPO --> DB["App DB/Keychain/Keystore as appropriate"]
```

Ranh giới:

- **UI:** chỉ phát hành hành động rõ ràng, hiển thị lỗi/feedback.
- **Clipboard policy:** dữ liệu nào có thể copy, cần sensitive hint hay không, có feature bị cấm.
- **Platform adapter:** gọi đúng API, xử lý OS availability và privacy behavior.
- **Validator:** đối xử pasted text như untrusted input.
- **Repository:** xác thực account/domain, không tin mã vừa paste là quyền.
- **Secure storage:** lưu secret cần tồn tại mà **không đưa vào clipboard**.

### 17.2. Hợp đồng use case chung

Ví dụ định nghĩa domain kiểu giả mã dùng được trong thiết kế Android/iOS:

```text
ClipboardPolicy:
  classification: PUBLIC | INTERNAL | PII | SHORT_LIVED_SECRET
  allowedToCopy: Boolean
  allowedTypes: set of MIME/UTType
  maxBytes: Integer
  requireUserGesture: true
  serverExpiryRequired: true/false
  sensitiveHint: best effort

CopyRequest:
  field: SHIPMENT_ID | OTP | ADDRESS
  tenantScope: current authorized scope
  immutableValue: payload already approved to show
  userConfirmed: true

PasteResult:
  VALID(value)
  EMPTY
  UNSUPPORTED_TYPE
  INVALID_FORMAT
  USER_DECLINED
  PLATFORM_UNAVAILABLE
```

Domain không nên dùng `CopyRequest.allowedToCopy=true` do UI tự cung cấp như chứng thực quyền; policy cần được quyết định từ classification + session/domain authorization. Nếu nội dung chỉ được phép xem khi có quyền A, user B không được copy lại từ cached object A trong một màn hình stale.

### 17.3. Android adapter: giới hạn truy cập theo user gesture

Kotlin minh họa tổ chức interface:

```kotlin
interface TextClipboardPort {
    fun copyPlainText(
        label: String,
        text: String,
        sensitive: Boolean
    ): Boolean

    // API này chỉ được gọi từ hành động paste đã xác nhận.
    fun readPlainTextFromUserPaste(): String?
}

class AndroidTextClipboardPort(
    private val context: android.content.Context
) : TextClipboardPort {
    override fun copyPlainText(
        label: String,
        text: String,
        sensitive: Boolean
    ): Boolean {
        if (text.isEmpty() || text.length > 256) return false
        val manager = context.getSystemService(
            android.content.Context.CLIPBOARD_SERVICE
        ) as android.content.ClipboardManager
        val clip = android.content.ClipData.newPlainText(
            label, text
        )
        if (sensitive) {
            val extras = android.os.PersistableBundle().apply {
                putBoolean(
                    if (android.os.Build.VERSION.SDK_INT >= 33)
                        android.content.ClipDescription.EXTRA_IS_SENSITIVE
                    else
                        "android.content.extra.IS_SENSITIVE",
                    true
                )
            }
            clip.description.extras = extras
        }
        manager.setPrimaryClip(clip)
        return true
    }

    override fun readPlainTextFromUserPaste(): String? {
        val manager = context.getSystemService(
            android.content.Context.CLIPBOARD_SERVICE
        ) as android.content.ClipboardManager
        val desc = manager.primaryClipDescription ?: return null
        if (!desc.hasMimeType(
                android.content.ClipDescription.MIMETYPE_TEXT_PLAIN
            )
        ) return null
        val clip = manager.primaryClip ?: return null
        if (clip.itemCount != 1) return null
        return clip.getItemAt(0).text?.toString()
    }
}
```

**Tách responsibility:** adapter trên mới kiểm representation/cỡ copy chung, không tự quyết định một mã OTP 6 chữ số hay một đường link được phép. `ClipboardUseCase` gọi validator theo field sau khi nhận text. Điều kiện “chỉ user gesture mới gọi” không thể được Java/Kotlin type system đảm bảo bằng tên hàm; cần **UI wiring, code review và integration test**.

### 17.4. iOS adapter khác Android vì quyền dán

Không nên tạo một interface xuyên nền tảng hứa:

```text
readClipboardSilentlyAtAnyTime() -> String
```

vì iOS có paste permission/paste-control semantics, Android giới hạn background access, và cả hai có nhiều kiểu content. Một thiết kế đa nền tảng nên biểu diễn:

- **copy**: user action đưa text lên OS clipboard.
- **paste request**: UI chuẩn của OS trả value theo user interaction.
- **validation**: domain kiểm representation, syntax, size và permission.
- **unsupported/unavailable/declined**: UI xử lý bình thường, không crash.

SwiftUI `PasteButton` có thể đưa dữ liệu thẳng vào callback; Android edit control paste menu có thể đưa text qua input framework, không cần ép UI luôn gọi một method polling clipboard giống hệt iOS. **Giữ chung domain rules, không cưỡng ép chung mọi chi tiết API**.

### 17.5. Khi chọn Flutter/React Native/giải pháp đa nền tảng

Một plugin clipboard có thể cho `setString/getString` đơn giản, nhưng:

- Android vẫn chịu privacy behavior theo OS/target SDK, và có thể cần native bridge cho sensitive hint.
- iOS vẫn có paste permission, PasteControl/PasteButton và Universal Clipboard policy.
- Cross-platform abstractions có thể không hỗ trợ **MIME/UTType** đa dạng hoặc file-based sharing hoàn chỉnh.
- Plugin có thể đọc clipboard trong lifecycle hook nếu developer viết không cẩn thận, gây prompt/analytics rủi ro.
- Các nền tảng có thể khác khi app ở background hoặc khi user thao tác bằng keyboard/accessibility.

Vì module tập trung **đánh giá khi nào chọn đa nền tảng**, tiêu chí lựa chọn không phải “có API clipboard không”, mà là **giữ đúng user intent, behavior theo OS, dữ liệu nhạy cảm và kiểm thử được trên native devices**.

### 17.6. Kiểm thử độc lập platform bằng fake adapter

```kotlin
class FakeTextClipboardPort(
    var content: String? = null
) : TextClipboardPort {
    var copyCalls = 0
    var pasteReads = 0

    override fun copyPlainText(
        label: String,
        text: String,
        sensitive: Boolean
    ): Boolean {
        copyCalls++
        content = text
        return true
    }

    override fun readPlainTextFromUserPaste(): String? {
        pasteReads++
        return content
    }
}
```

Unit test có thể chứng minh `pasteReads==0` khi màn hình khởi tạo hoặc app resume (qua use case/wiring được test) và chỉ tăng khi user nhấn Paste; kiểm validator không chấp nhận nội dung sai. **Fake không chứng minh OS hiển thị prompt hoặc cờ sensitive hoạt động** — việc đó cần Android/iOS device test.

## 18. UX, accessibility, telemetry và xử lý lỗi nền tảng

### 18.1. Feedback phải rõ nhưng không lộ secret

Khi user nhấn Copy:

- Hiển thị “Đã sao chép” hoặc “Đã sao chép mã”, **không lặp lại toàn mã nhạy cảm trong toast**.
- Nếu sensitive data cần cảnh báo, mô tả ngắn “Chỉ dán vào ứng dụng bạn tin cậy.”
- Có accessible announcement/label thay vì chỉ icon màu xanh.
- Không tự đóng biểu mẫu hoặc xóa ô nhập khác.
- Nếu copy không khả dụng, cho phép thao tác khác (chọn text, share, nhập tay).

Khi Paste:

- Chỉ thông báo lỗi theo **loại** như “Mã phải có 6 chữ số”, không in toàn giá trị vô tình dán.
- Không lặp lời nhắc permission bằng polling.
- Người dùng có thể kiểm lại giá trị trước một action khó hoàn tác.
- Nếu OS không hỗ trợ PasteButton, giữ đường nhập liệu chuẩn.

### 18.2. Không dùng clipboard để quyết định auth state

Ví dụ sai:

```text
if (clipboard contains "Bearer ..."):
    enableAdminMode()

if (clipboard startsWith "INVITE-"):
    autoJoinTenantWithoutServerCheck()
```

Đúng hơn: parse input như một invitation code/hint và gửi qua **authorized API**. Server kiểm expiry, quyền người mời, tenant, one-time use và chống brute force. Client không đưa một chuỗi clipboard thành session credential chỉ vì trông giống token.

### 18.3. Tránh analytics làm rò thứ đáng bảo vệ

Một event telemetry có thể gồm:

| Thuộc tính | Giá trị hợp lý | Không nên ghi |
| --- | --- | --- |
| `action` | `copy_tapped`, `paste_tapped` | Raw clipboard text. |
| `fieldType` | `shipment_id`, `verification_code` | Email/địa chỉ thật. |
| `result` | `success, empty, invalid_format, denied` | Toàn bộ exception chứa text user. |
| `platform` | `android_13, ios_16_plus` | Device secret/token. |
| `sizeBucket` | `tiny, small, large` nếu cần | Raw file bytes/PII. |
| `sensitiveHintUsed` | true/false khi relevant | Nội dung đã gắn sensitive. |
| `sessionScope` | Opaque tenant category nếu cần | Tenant/customer PII trực tiếp. |

Với trường OTP/password, **ngay cả độ dài, hash hoặc fingerprint clipboard** có thể không phù hợp lưu nếu policy không cần. Không tự băm token rồi log với suy nghĩ hash luôn không nhạy cảm; hash của dữ liệu có không gian nhỏ có thể bị dò.

### 18.4. Xử lý trạng thái không có clipboard và lỗi nền tảng

| Trạng thái | Android | iOS | Fallback |
| --- | --- | --- | --- |
| Clipboard rỗng/không có text | `primaryClip==null` hoặc không có text. | Paste control không có nội dung phù hợp; user không paste được. | Nhập tay/chọn nguồn khác. |
| Không truy cập được vì trạng thái app | Background access bị giới hạn trên Android hiện đại. | Paste prompt/authorization/scene policy. | Chờ user paste foreground. |
| Nội dung quá lớn | Không cố đưa vào state hoặc render. | Không đọc hàng MB vào TextField không giới hạn. | Import pipeline/giới hạn size. |
| MIME/UTType sai | Không `coerceToText` tùy ý. | Chỉ nhận type app hỗ trợ. | Thông báo không đúng định dạng. |
| Permission/prompt user từ chối | Không tự mở Settings liên tục. | Không lặp paste reads để ép user. | Nhập tay/Autofill. |
| OS xóa hoặc app khác thay clipboard | Không coi là lỗi hệ thống. | Không coi là lỗi hệ thống. | Copy lại từ app khi có quyền. |

### 18.5. QA accessibility và ngôn ngữ

- TalkBack/VoiceOver phải đọc được **nút Sao chép** và **nút Dán**, không chỉ icon.
- Nội dung dạng số có số 0 đầu được giữ nguyên; không đọc bằng kiểu số làm thay đổi ý nghĩa.
- Tránh auto-focus/auto-submit khiến người dùng công cụ hỗ trợ không kiểm lại được.
- Nếu có paste prompt của OS, không cố giả lập/làm mờ nó; người dùng cần hiểu app nào đang xin quyền.
- Hỗ trợ font scaling, keyboard navigation, landscape/split-screen và text input theo ngôn ngữ được app hỗ trợ.
- Không dùng một timer tự biến mất sau 1 giây cho thông báo lỗi quan trọng mà screen reader chưa đọc kịp.

### 18.6. Quan sát privacy khác quan sát business result

App có thể đo được **user đã nhấn copy** hoặc **paste input đã hợp lệ**, nhưng **không biết chắc user đã paste nội dung vào app đối tác nào**, trừ khi có tích hợp/app-to-app contract riêng được user cho phép. Không quảng cáo analytics “OTP đã được dán thành công ở ứng dụng B” chỉ vì API copy trả về thành công.

Tương tự:

```text
ClipboardWriteSucceeded != OtherAppPasted
OtherAppPasted         != BusinessVerified
OSAutoClearOccurred    != TokenRevoked
SensitiveHintApplied   != EncryptedClipboard
```

Đặt tên trạng thái theo **bằng chứng thực có**, không theo suy đoán để tránh tạo SLA/security claim sai.

## 19. Ma trận 56 ca kiểm thử clipboard và dữ liệu nhạy cảm

### 19.1. Ba tầng kiểm thử

| Tầng | Cần kiểm | Không thể kết luận |
| --- | --- | --- |
| **Pure domain/unit** | Validator định dạng, data classification, policy cấm copy secret, tenant check, lỗi paste, normalization. | Android/iOS đã thực sự kiểm paste permission/ẩn preview. |
| **Integration/UI** | Copy/Paste buttons, Android `ClipData`/MIME, SwiftUI PasteButton, focus/keyboard, navigation/logout state. | Mọi keyboard/OEM/OS xử lý clipboard giống nhau. |
| **Thiết bị thật** | Android privacy behavior theo API, iOS 16+ paste prompt, Universal Clipboard/localOnly, lịch dọn, VoiceOver/TalkBack. | Một lần test đủ để bảo đảm OS luôn xóa đúng giờ hay không bao giờ lộ. |

Nên ghi **OS version, target SDK, thiết bị, keyboard, quyền/setting paste và app state** cho mỗi lần thử; không chỉ ghi “copy/paste pass”.

### 19.2. Unit test Kotlin cho mã 6 số

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

fun isSixDigitAsciiCode(text: String): Boolean =
    Regex("^[0-9]{6}$").matches(text)

class ClipboardCodeValidatorTests {
    @Test
    fun leadingZeroMustRemainPartOfCode() {
        assertTrue(isSixDigitAsciiCode("042719"))
        assertEquals(6, "042719".length)
    }

    @Test
    fun rejectsShortAndLongCodes() {
        assertFalse(isSixDigitAsciiCode("42719"))
        assertFalse(isSixDigitAsciiCode("0042719"))
    }

    @Test
    fun rejectsWhitespaceAndHiddenCharacters() {
        assertFalse(isSixDigitAsciiCode("042719 "))
        assertFalse(isSixDigitAsciiCode("04\u200B2719"))
    }

    @Test
    fun rejectsNonAsciiDigits() {
        assertFalse(isSixDigitAsciiCode("０４２７１９"))
    }

    @Test
    fun rejectsArbitraryClipboardText() {
        assertFalse(isSixDigitAsciiCode("Bearer abc123"))
        assertFalse(isSixDigitAsciiCode("https://example.invalid"))
    }
}
```

Test validator không chứng minh API paste đã chạy đúng. Cần integration test wiring để xác nhận **clipboard không bị đọc trong `onResume/onAppear`**, chỉ có hành động user mới gọi adapter, và nếu value không hợp lệ UI không log nội dung.

### 19.3. Ma trận kiểm thử

| ID | Tình huống | Kết quả đúng | Tầng |
| --- | --- | --- | --- |
| CLIP-01 | Android user nhấn Copy mã vận đơn. | Copy đúng text, feedback rõ, không tự copy khi load màn hình. | Android/UI. |
| CLIP-02 | Android copy OTP `042719`. | Giữ số 0 đầu, label trung tính, sensitive hint khi OS hỗ trợ. | Android/SDK. |
| CLIP-03 | Android 13+ copy mã sensitive. | Preview được hạn chế theo OS hỗ trợ, không tuyên bố clip mã hóa. | Android/device. |
| CLIP-04 | Android 12 copy/read clipboard. | Kiểm privacy UI/toast theo OS, không dùng toast làm bằng chứng duy nhất. | Android/device. |
| CLIP-05 | Android 10+ app ở background cố đọc clipboard. | App không dựa vào polling; đường Paste foreground hoạt động. | Android/lifecycle. |
| CLIP-06 | Android clipboard rỗng. | Paste trả Empty, không crash hoặc render giá trị cũ. | Android/integration. |
| CLIP-07 | Android clipboard plain text đúng 6 số. | Fill đúng, không tự biến thành int. | Android/domain. |
| CLIP-08 | Android clipboard chứa HTML/URI khi ô OTP cần text. | UnsupportedType, không tự mở provider. | Android/MIME. |
| CLIP-09 | Android `ClipData` có nhiều items. | Không lấy item ngẫu nhiên để xác nhận OTP; policy rõ. | Android/MIME. |
| CLIP-10 | Android clipboard chứa 10 MiB text, field chỉ nhận mã nhỏ. | Size/type guard tránh OOM/log huge data. | Android/performance. |
| CLIP-11 | Android code copy từ API tự chạy khi onResume. | Test phát hiện phản mẫu và ngăn. | Architecture. |
| CLIP-12 | Android 13+ OS auto-clear clipboard sau thời gian riêng. | App vẫn hoạt động, không hứa thời gian dọn chính xác. | Android/device. |
| CLIP-13 | App A timer 30 giây, B copy nội dung mới tại giây 10. | App A không xóa vô điều kiện tại giây 30. | Race/UX. |
| CLIP-14 | User chủ động nhấn “Xóa clipboard hiện tại”. | UI giải thích ảnh hưởng và xóa theo API khi hỗ trợ. | Android/UX. |
| CLIP-15 | Android API thấp hơn hỗ trợ clear API. | Có fallback rõ, không gọi API không tồn tại. | Android/compat. |
| CLIP-16 | Android Copy với label chứa secret. | Security test chặn, label không chứa raw token/OTP. | Android/privacy. |
| CLIP-17 | Android paste `content://` ảnh. | Import pipeline dùng ContentResolver/quyền hợp lệ; không lưu URI không bền vào work. | Android/file. |
| CLIP-18 | Content provider từ chối read URI. | Thông báo lỗi, không bypass permission/file path. | Android/security. |
| CLIP-19 | Clipboard HTML có script/onerror. | Sanitizer hoặc plain conversion chặn thực thi HTML. | Security/injection. |
| CLIP-20 | Clipboard URL `https://example.invalid@evil.invalid/`. | Host parser phát hiện không thuộc allowlist. | Security/URL. |
| CLIP-21 | Clipboard chứa `javascript:`/`file://` link. | Không mở/truy xuất tự động, fallback an toàn. | Security/URL. |
| CLIP-22 | Paste dữ liệu tiền có locale `1.000,50`. | Parse theo locale/currency contract, không gửi số tiền sai. | Domain. |
| CLIP-23 | Clipboard có zero-width Unicode trong mã. | Validator từ chối theo contract ASCII, không tự xóa tùy tiện. | Domain/Unicode. |
| CLIP-24 | Paste địa chỉ có dấu tiếng Việt tổ hợp. | Normalization không làm mất địa chỉ/nội dung thật. | Domain/Unicode. |
| CLIP-25 | iOS user nhấn Copy mã vận đơn. | `UIPasteboard.general.string` được ghi khi có gesture. | iOS/UI. |
| CLIP-26 | iOS app khởi chạy nhưng không có paste action. | Không tự đọc pasteboard trong onAppear/sceneActive. | iOS/privacy. |
| CLIP-27 | iOS 16+ app đọc pasteboard bằng code từ app khác. | Test paste permission prompt/settings; không spam reads. | iOS/device. |
| CLIP-28 | iOS 16+ dùng PasteButton user gesture. | Nhận đúng String representation khi OS cho phép, validate. | iOS/SwiftUI. |
| CLIP-29 | iOS UIKit dùng UIPasteControl. | Control được cấu hình target/type và user-initiated paste. | iOS/UIKit. |
| CLIP-30 | iOS người dùng từ chối paste. | Form còn nhập tay, không crash/permission loop. | iOS/UX. |
| CLIP-31 | iOS general pasteboard chứa ảnh nhưng form cần String. | Không ép decode ảnh thành text, unsupported. | iOS/UTType. |
| CLIP-32 | iOS copy với `localOnly=true`. | Kiểm không mong muốn handoff sang thiết bị khác khi OS hỗ trợ; vẫn paste được local. | iOS/device. |
| CLIP-33 | iOS copy với `expirationDate`. | Kiểm OS policy, không thay server OTP expiry. | iOS/device. |
| CLIP-34 | Universal Clipboard được user bật giữa thiết bị Apple. | Privacy review và localOnly policy đúng nhu cầu. | iOS/security. |
| CLIP-35 | iOS app bị background/suspend rồi mở lại. | Không giả clipboard còn hoặc đã bị xóa; user paste mới. | iOS/lifecycle. |
| CLIP-36 | iPad có hai scenes đang mở. | Input không bị điền vào sai scene/tài khoản. | iOS/multiwindow. |
| CLIP-37 | Android split-screen focus đổi. | Không quét clipboard ngầm, xử lý user paste khi focus đúng. | Android/multiwindow. |
| CLIP-38 | Bàn phím có clipboard history/gợi ý. | UX/privacy không dựa một IME; không tuyên bố đã xóa mọi lịch sử. | Both/IME. |
| CLIP-39 | User A copy địa chỉ khách A rồi logout. | Không tự điền clipboard vào form B, cache tách scope. | Both/account. |
| CLIP-40 | B paste address A vào form B chủ động. | Validate/confirm; server ownership rules bảo vệ dữ liệu nghiệp vụ. | Both/security. |
| CLIP-41 | User copy refresh token/API key qua nút UX. | Security review loại nút/đổi sang secure storage. | Both/credentials. |
| CLIP-42 | OTP hết hạn server nhưng vẫn còn trong clipboard. | Backend từ chối đúng, không gia hạn do paste/copy. | Backend/auth. |
| CLIP-43 | Token đã copy rồi app clear clipboard. | Không tuyên bố token thu hồi; cần revoke/rotate nếu rủi ro. | Security/incident. |
| CLIP-44 | App bật screenshot FLAG_SECURE rồi copy text. | Không coi FLAG_SECURE là clipboard encryption. | Android/security. |
| CLIP-45 | App gửi share sheet file PDF thay clipboard base64. | User chọn đích, quyền URI/file đúng, file không bị leak. | Both/share. |
| CLIP-46 | Clipboard có một CSV cell bắt đầu bằng `=` và xuất sang bảng tính. | Sanitization/export policy ngăn formula injection. | Security/export. |
| CLIP-47 | App tự mở URL pasted mà không hỏi. | Test phát hiện, yêu cầu allowlist và user confirmation. | Both/navigation. |
| CLIP-48 | Accessibility dùng TalkBack để copy/paste mã. | Labels/feedback đọc được, giữ input và leading zeros. | Android/a11y. |
| CLIP-49 | Accessibility dùng VoiceOver/PasteButton. | User nghe được action/result; không auto-submit bất ngờ. | iOS/a11y. |
| CLIP-50 | Hệ thống tự dọn clipboard khi app offline 30 phút. | App không mất local business record, không retry đọc background. | Both/offline. |
| CLIP-51 | Paste thất bại/InvalidFormat, analytics được ghi. | Chỉ log outcome/fieldType, không raw clipboard. | Both/privacy. |
| CLIP-52 | Clipboard item chứa email/địa chỉ khách bị dán vào WebView. | Không render unsanitized HTML hoặc lộ dữ liệu qua URL. | Both/webview. |
| CLIP-53 | Clipboard text có newline/ký tự điều khiển trong mã. | Contract reject hoặc normalize có chủ đích, không silently accept. | Domain. |
| CLIP-54 | Nút Copy bị bấm nhiều lần liên tiếp. | Không tạo nhiều overlay thông báo gây nhiễu; không log secret. | Both/UX. |
| CLIP-55 | App đa nền tảng dùng plugin clipboard chung. | Native behavior sensitive hint/paste prompt được test; không hứa API đồng nhất. | Cross-platform. |
| CLIP-56 | Bản Release theo Android/iOS SDK đích. | Permission, clipboard UX, privacy, accessibility và account switch được kiểm trên thiết bị thật. | Release E2E. |

### 19.4. Kiểm tra chéo các phiên bản

Đối với Android, kiểm các dải API có trong sản phẩm:

- **API 28 và thấp hơn nếu được hỗ trợ:** đặc biệt không dùng giả định background clipboard giống Android 10+.
- **Android 10–11:** hạn chế đọc clipboard khi không focus/foreground.
- **Android 12:** chỉ dấu riêng tư khi đọc clipboard, tùy trạng thái.
- **Android 13+**: UI preview, sensitive hint và auto-clear policy.
- **Android target SDK mới:** kiểm thay đổi OS/OEM/IME/permission theo bản phát hành.

Đối với iOS:

- **iOS 15 nếu còn hỗ trợ:** menu paste chuẩn, khác API iOS 16+.
- **iOS 16+:** PasteButton/UIPasteControl, programmatic read privacy prompts và settings.
- **Các bản iOS/iPadOS mới hơn:** Universal Clipboard, multi-scene, accessibility và Data Protection khi app inactive.

Không lấy một emulator/simulator làm bằng chứng rằng **OS sẽ xóa clipboard sau đúng X giây** hay **mọi user luôn thấy một thông báo đọc clipboard**.

### 19.5. Nên test cả hai ứng dụng thật

Một app-test đơn lẻ có thể chứng minh gọi `ClipboardManager.setPrimaryClip` hoặc `UIPasteboard.general.string`, nhưng không chứng minh dữ liệu **được app khác paste trong điều kiện user cho phép**. Khi rủi ro liên ứng dụng là trung tâm:

1. Dùng app nguồn test với dữ liệu synthetic.
2. Dùng app nhận test chỉ nhận text.
3. Thử copy → đổi app → paste, rồi copy dữ liệu khác → trở lại.
4. Thử dùng keyboard/IME khác và trạng thái background khác.
5. Thử iOS Universal Clipboard với thiết bị thứ hai trong môi trường test nếu cần.
6. Quan sát các **OS privacy UI** và ghi version/setting.
7. Đảm bảo không dùng OTP/token thật của nhân viên/khách.

### 19.6. Ma trận kiểm thử bảo mật tích cực

Ngoài happy path, tạo input có thể gây hại nhưng không dùng dữ liệu cá nhân:

```text
Empty clipboard
6 digits: "042719"
5 digits: "42719"
7 digits: "0042719"
Space: "042719 "
Zero-width code: "04\u200B2719"
Malformed URL: "https://example.invalid@evil.invalid/path"
Unsupported scheme: "javascript:alert(1)"
Large text: 10 MiB synthetic content
HTML with script / event handler
URI that denies ContentResolver access
Data copied by account A, pasted in account B
```

Nội dung test ở đây hoàn toàn **synthetic**; không cần đem mã OTP thật, access token hoặc địa chỉ thật vào test/screenshot/log.

## 20. Tình huống tích hợp: mã xác nhận, địa chỉ khách và đổi tài khoản

### 20.1. Mục tiêu nghiệp vụ

Ứng dụng giao nhận Android/iOS cần cho nhân viên đối chiếu một mã ngắn hạn với hệ thống đối tác. App có cả tính năng copy **mã vận đơn** và **địa chỉ khách**, đồng thời lưu dữ liệu theo tài khoản. Yêu cầu quan trọng:

- User **chủ động chọn** dữ liệu cần copy; app không thay clipboard khi server nhận sự kiện.
- Mã xác nhận được bảo vệ theo policy của backend; clipboard không tự gia hạn mã.
- Dữ liệu nhạy cảm được giảm hiển thị/đồng bộ clipboard khi nền tảng hỗ trợ, nhưng app **không quảng cáo đây là vùng bí mật**.
- Khi user A logout/B login, không tự điền dữ liệu đã copy của A sang form B.
- Khi nội dung clipboard bị app khác thay hoặc OS dọn, form vẫn hoạt động và có fallback.
- Khi người dùng paste một URL hoặc file, app xử lý theo kiểu và allowlist thay vì coi mọi thứ là mã 6 số.

### 20.2. Dữ kiện giả định của tình huống

| Thành phần | Giá trị |
| --- | --- |
| Thiết bị Android thử nghiệm | Android 13 (API 33), có clipboard preview/sensitive hint theo OS. |
| Thiết bị iOS thử nghiệm | iOS 16+, có PasteButton và tùy chọn pasteboard. |
| Account ban đầu | `DRIVER-A`, tenant `DEPOT-1`. |
| Account sau đó | `DRIVER-B`, tenant `DEPOT-2`. |
| Mã vận đơn | `SHIP-2048-X7`. |
| Mã xác nhận | `042719`, phải giữ số 0 đầu. |
| Hết hạn mã tại server | **10:01:00 UTC** trong dữ kiện bài tập. |
| Địa chỉ khách | **“Số 12, đường Mẫu, Quận Ví Dụ”** (địa chỉ tổng hợp). |
| User action | Copy mã lúc 10:00:00 UTC, chuyển ứng dụng, paste, rồi đổi tài khoản. |
| Tùy chọn iOS | `localOnly=true`, `expirationDate=copyAt+60 giây` để minh họa. |

**Các mốc thời gian là dữ kiện giả định để phân tích; không phải cam kết Android/iOS sẽ dọn pasteboard đúng một phút.** Mã vẫn hết hạn do server từ chối sau **10:01:00 UTC** theo contract. Các tài khoản/địa chỉ ở đây đều synthetic.

### 20.3. Dòng thời gian và hành vi đúng

| Thời điểm | Sự kiện | Hành vi sản phẩm |
| --- | --- | --- |
| **09:59:55** | Màn hình A nhận mã xác nhận `042719` từ server. | Hiển thị theo policy; **không tự copy** vào clipboard. |
| **10:00:00** | A nhấn “Sao chép mã”. | Đặt đúng text 6 chữ số, Android sensitive hint hoặc iOS localOnly/expiration tùy OS. |
| **10:00:08** | A sang app đối tác và chủ động Paste. | App đích đọc nếu OS/user cho phép, validate 6 chữ số, gửi auth/verification tới server. |
| **10:00:12** | User mở app khác B và copy một địa chỉ văn bản mới. | Clipboard hiện tại có thể **không còn mã**; app nguồn không được xóa vô điều kiện lúc 10:00:30. |
| **10:00:20** | A logout, DRIVER-B login. | App khóa cache A, không tự đọc clipboard/prefill dữ liệu A trong form B. |
| **10:00:30** | Timer dọn cũ của A lẽ ra “xóa mã sau 30 giây”. | **Không chạy lệnh clear vô điều kiện** vì sẽ có thể xóa địa chỉ vừa copy từ app B. |
| **10:00:45** | User B mở form và nhấn Dán. | Form B validate dữ liệu mới theo contract; không giả nó là mã của A. |
| **10:01:05** | Ai đó thử submit mã `042719` đã lưu bên ngoài. | Server **từ chối mã hết hạn**, dù clipboard trên thiết bị nào còn giữ. |
| **10:05:00** | User A login lại và copy mã vận đơn. | Sao chép từ dữ liệu được phép đọc của A, không phụ thuộc clipboard cũ. |

### 20.4. Sequence diagram

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as App giao nhận
    participant CL as OS Clipboard/Pasteboard
    participant B as App đối tác
    participant S as Backend
    S-->>A: Mã 042719, expiresAt 10:01 UTC
    Note over A,CL: App không tự copy khi nhận API
    U->>A: Nhấn Sao chép mã
    A->>CL: Write "042719" + best-effort privacy hints
    A-->>U: Đã sao chép
    U->>B: Chọn Paste
    B->>CL: User-initiated read (OS controls)
    CL-->>B: "042719" nếu được phép
    B->>S: Verify code
    S-->>B: Success nếu còn hạn và đúng flow
    U->>B: Copy địa chỉ khác
    B->>CL: Replace current content
    U->>A: Logout A, login B
    Note over A,CL: Không tự paste hoặc clear vô điều kiện
    U->>A: Nhấn Paste ở form B
    A->>CL: Read only on user action
    CL-->>A: Nội dung hiện tại, không là credential
    A->>A: Validate field + account scope
    Note over S: Sau 10:01 UTC mã cũ hết hạn
```

### 20.5. Vì sao localOnly/expirationDate không giải quyết hết vấn đề?

Giả sử iOS ghi mã với `localOnly=true`, `expirationDate=10:01:00 UTC`. Trong trường hợp thành công:

- Universal Clipboard không được dùng để chuyển mã sang thiết bị khác theo tùy chọn hỗ trợ.
- Hệ thống có thể xóa nội dung pasteboard khi đến thời hạn theo API/policy.

Nhưng **ứng dụng đối tác đã paste mã lúc 10:00:08** có thể lưu một bản trong form/log (tùy sản phẩm). Chính sách ở pasteboard nguồn **không thu hồi bản đó**. Nếu người dùng paste nhầm vào chat và gửi đi, expired pasteboard không xóa tin nhắn. **Backend expiry/one-time use** mới giới hạn tác dụng lâu dài của mã.

### 20.6. Ba câu hỏi nghiệp vụ độc lập

**1. Mã có phải bí mật?** Có trong thời gian còn hiệu lực. Vì vậy cần server expiry/rate limit và hạn chế copy khi có giải pháp autofill.

**2. App có nên tự xóa clipboard không?** Không vô điều kiện. Clipboard có thể thuộc nội dung người dùng vừa copy từ nơi khác; OS có thể hạn chế background access và không bảo đảm timer.

**3. User B có được dùng text đã paste không?** B có thể chủ động dán bất cứ text nào mà hệ điều hành cho phép, nhưng **ứng dụng không được tự mang dữ liệu A vào UI của B**, và server phải kiểm mọi thao tác/record thuộc B. Nếu text A chứa ID tài khoản, app B phải xử lý bằng policy/authorization, không bằng cách mặc định nhận.

### 20.7. Khi một link giả mạo xuất hiện

Một người dùng paste:

```text
https://example.invalid@attacker.example/orders/2048
```

vào ô “Liên kết tra cứu đơn”. Nếu app chỉ dùng:

```kotlin
// SAI: prefix string không xác minh hostname thực.
if (value.startsWith("https://example.invalid")) {
    openUrl(value)
}
```

thì nó có thể mở một website **không phải** `example.invalid`. App phải parse URI, so sánh exact hostname và scheme theo allowlist, đồng thời chỉ mở sau user confirmation. Nếu link thực sự tới đơn, backend vẫn kiểm account/tenant.

### 20.8. Ma trận 16 tiêu chí nghiệm thu

| ID | Kiểm gì? | Kết quả phải có |
| --- | --- | --- |
| CB-01 | App nhận mã 042719 từ API. | **Không tự ghi** vào clipboard khi chưa có user action. |
| CB-02 | A nhấn Copy. | Clipboard nhận đúng 6 số, không mất số 0. |
| CB-03 | Android 13+ copy sensitive. | Có sensitive hint/preview behavior theo OS, không hứa mã hóa. |
| CB-04 | iOS 16+ copy sensitive. | `localOnly` và `expirationDate` được dùng theo chính sách, không coi là server expiry. |
| CB-05 | App đích được user cho Paste. | Dữ liệu vào form, validate đúng, có fallback nếu không được phép. |
| CB-06 | Một app khác copy nội dung mới lúc 10:00:12. | App nguồn **không** xóa vô điều kiện lúc 10:00:30. |
| CB-07 | A logout, B login. | App không tự đọc/dán cached text A vào form B. |
| CB-08 | B nhấn Paste ở form khác. | Validator dùng field contract hiện tại, không suy từ clipboard rằng user là A. |
| CB-09 | Mã bị dùng sau 10:01:00 UTC. | Server từ chối theo expiry/attempt policy. |
| CB-10 | Clipboard rỗng/mất quyền dán. | UI hướng nhập tay/Autofill, không crash/loop prompt. |
| CB-11 | Paste URI/HTML vào ô OTP. | Unsupported/Invalid, không mở provider hoặc render HTML nguy hiểm. |
| CB-12 | Paste URL userinfo giả mạo. | Host allowlist chặn, không tự chuyển sang trang lừa đảo. |
| CB-13 | User A login lại, copy shipment ID. | Copy dữ liệu A đã được phép xem, không phụ thuộc clipboard cũ. |
| CB-14 | Paste thất bại trong test. | Logs/analytics không chứa raw clipboard, token, địa chỉ. |
| CB-15 | TalkBack/VoiceOver thực hiện Copy/Paste. | Nhãn và feedback accessible, giữ dữ liệu form. |
| CB-16 | Test trên Android/iOS phiên bản hỗ trợ. | Privacy prompt, sensitive flag, MIME, localOnly, account isolation được xác minh thực tế. |

**Kết luận tình huống:** Kết quả đạt không phải “clipboard luôn trống sau đúng 30 giây”, mà là **user kiểm soát hành động Copy/Paste, nội dung nhạy cảm chỉ được đưa ra khi thật cần, app không phá clipboard mới, và hệ thống xác thực không còn chấp nhận mã sau hạn**.

## 21. Bài tập thực hành và gợi ý tự đối chiếu

### 21.1. Đề bài độc lập: sao chép mã phiếu kho

Thiết kế chức năng Copy/Paste trong ứng dụng **Kiểm kho di động** trên Android và iOS. Dữ kiện bài tập **độc lập**, không cộng dồn với mã giao nhận ở mục 20:

- User `STAFF-A` thuộc tenant `WAREHOUSE-EAST` có mã phiếu `INV-0905-Q2`.
- User `STAFF-B` thuộc tenant `WAREHOUSE-WEST`, không được xem phiếu của A.
- App có ba nút: **Sao chép mã phiếu**, **Sao chép mã xác nhận**, **Chia sẻ PDF phiếu**.
- Mã xác nhận là `005831` (6 chữ số, bắt đầu bằng hai số 0), server phát lúc **13:20:00 UTC** và hết hạn **13:21:00 UTC**.
- User A nhấn Copy mã xác nhận lúc **13:20:15 UTC** rồi chuyển sang app đối tác để Paste.
- Lúc **13:20:30 UTC**, user copy một ghi chú khác bằng app B.
- Product manager đề nghị “app tự xóa clipboard sau 30 giây tính từ lần Copy” — hãy phân tích race.
- iOS cần test `PasteButton`, `localOnly`, `expirationDate`; Android cần sensitive hint, API 29/31/33 behavior.
- Một người dùng thử paste `https://trusted.invalid@evil.invalid/ticket` vào ô URL và một HTML snippet vào ô mã phiếu.
- App có thể background/force-stop; dữ liệu nghiệp vụ tồn tại trong local DB theo account.
- Backend **không** cho xác nhận đơn chỉ nhờ một text đã paste; phải có auth/tenant, expiry và chống replay.

Các giá trị và địa chỉ là **synthetic**. Không dùng token thật hoặc PII thật khi test.

### 21.2. Nhiệm vụ thực hiện

1. Lập bảng classification cho mã phiếu `INV-0905-Q2`, mã OTP `005831`, PDF phiếu và refresh token.
2. Với từng trường, quyết định có dùng clipboard hay nên chọn **share sheet, AutoFill, Keychain/Keystore** hoặc một API khác. Giải thích vì sao.
3. Viết Kotlin `copyPlainText` khi user nhấn, và nhánh sensitive flag cho Android 13+ cùng literal tương thích các OS hỗ trợ trước đó.
4. Viết một validator Kotlin hoặc Swift **giữ nguyên `005831`**, từ chối mã 5/7 chữ số, whitespace và Unicode zero-width không phù hợp.
5. Thiết kế nút Paste riêng cho Android, chỉ đọc **plain text một item** theo user gesture; không dùng `coerceToText` một cách vô điều kiện.
6. Tạo SwiftUI view dùng `PasteButton(payloadType: String.self)` và `.textContentType(.oneTimeCode)`, có thông báo lỗi accessible.
7. Viết phương thức iOS copy mã với `localOnly=true` và `expirationDate=copyAt+45s`; giải thích tại sao đây không phải bảo đảm mã hết hạn server.
8. Phân tích timer tự xóa 30 giây: lúc nào nó chạy? Clipboard đã đổi trước đó chưa? Có nên clear vô điều kiện không?
9. Thiết kế chính sách **logout A/login B**: cache partition, không tự đọc clipboard, không tự điền dữ liệu của A, nhưng vẫn hỗ trợ user B Paste vào form theo validation.
10. Thiết kế tính năng chia sẻ PDF phiếu qua Android FileProvider/`ACTION_SEND` và iOS ShareLink/`UIActivityViewController`, không nhúng bytes PDF vào clipboard text.
11. Thiết kế allowlist cho URL pasted; kiểm hostname thực của `https://trusted.invalid@evil.invalid/ticket`.
12. Đề xuất policy cho HTML pasted vào trường chỉ nhận mã phiếu: từ chối hay chuyển plain text có kiểm soát?
13. Thêm test cho nội dung quá lớn, clipboard rỗng, nhiều items, URI không còn quyền và app bị suspend.
14. Chọn logs/analytics đủ để đo Copy/Paste thành công/thất bại mà không chứa raw text, URL có credential hoặc OTP.
15. Thiết kế UI accessibility (TalkBack/VoiceOver, font scale, keyboard navigation) và fallback nhập tay.
16. Phân biệt **user copied**, **OS clipboard contains**, **other app pasted**, **backend verified**; định nghĩa thứ nào app thực sự đo được.
17. Viết ít nhất **20 test cases**, trong đó có privacy prompt iOS, Android 10 background access, sensitive flag Android 13, account switch, timer race và server expiry.
18. Lập ADR (Architecture Decision Record) về việc **không copy refresh token**, chỉ copy OTP theo user gesture khi bắt buộc và lựa chọn thay thế.

### 21.3. Bảng tình huống để tự giải

| Thời điểm UTC | Sự kiện | Câu hỏi |
| --- | --- | --- |
| **13:20:00** | Server phát `005831`, hết hạn 13:21. | App có được tự copy ngay khi nhận API không? |
| **13:20:15** | A nhấn Copy mã. | Android/iOS nên gắn những privacy hints nào? |
| **13:20:20** | A paste sang app đối tác. | App nguồn có biết chắc đối tác đã nhận/verify không? |
| **13:20:30** | B copy một ghi chú mới lên clipboard. | Clipboard hiện tại còn của A không? |
| **13:20:45** | Timer “xóa sau 30 giây từ 13:20:15” kích hoạt. | Có được clear vô điều kiện không? |
| **13:21:05** | Một người thử gửi mã `005831` đã lưu ở app khác. | Server phải xử lý thế nào? |

### 21.4. Đáp án tự đối chiếu

**Phân loại:**

- `INV-0905-Q2`: dữ liệu doanh nghiệp, có thể copy khi user có quyền.
- `005831`: secret ngắn hạn, ưu tiên Autofill/handoff; nếu copy thì user gesture + privacy hints, server expiry.
- PDF: share sheet/FileProvider/file URL theo policy, không copy base64 toàn file.
- Refresh token: **không copy**; quản lý trong storage/credential APIs bảo mật, rotate/revoke khi cần.

**Dòng thời gian:**

- Tại 13:20:00, **không tự copy**; app chỉ hiển thị nội dung cho người dùng được phép.
- Tại 13:20:15, Android dùng sensitive flag khi OS hỗ trợ, iOS có thể đặt `localOnly`/`expirationDate` theo policy nhưng **không gọi đó là mã hóa**.
- Tại 13:20:20, app nguồn chỉ biết nó **đã ghi vào clipboard**, không tự biết app đối tác đã paste/verify trừ khi có protocol/backend receipt riêng.
- Tại 13:20:30, clipboard **có thể đã bị thay** bằng ghi chú của B.
- Tại 13:20:45, app A **không xóa vô điều kiện**; làm vậy sẽ phá nội dung người dùng vừa copy.
- Tại 13:21:05, server **từ chối mã đã hết hạn** dù bất kỳ thiết bị/app nào còn giữ bytes.

**URL pasted:** trong `https://trusted.invalid@evil.invalid/ticket`, hostname thực là `evil.invalid`; kiểm prefix string sẽ mắc lỗi. URL parser/allowlist phải từ chối nếu chỉ tin `trusted.invalid`.

**Mã nhiều số 0 đầu:** giữ `005831` là `String`; không parse `Int`, vì `"005831".toInt().toString()` sẽ mất hai số 0.

### 21.5. Câu hỏi tự kiểm tra

1. `ClipDescription.EXTRA_IS_SENSITIVE` có mã hóa text clipboard trên Android không?
2. Android 10 thay đổi điều gì với khả năng đọc clipboard từ app không foreground?
3. Android 12 có thể cho người dùng biết việc app đọc clipboard thế nào? Việc không thấy toast có chứng minh app chưa đọc không?
4. Android 13 auto-clear có phải một cơ chế hết hạn token ở backend không?
5. Vì sao `ClipboardManager.clearPrimaryClip` sau timer có thể phá thao tác Copy vừa thực hiện ở app khác?
6. iOS 16+ có thể hiện Paste permission prompt khi app đọc `UIPasteboard.general.string` thế nào?
7. `UIPasteControl` và SwiftUI `PasteButton` giúp biểu đạt ý định người dùng ra sao?
8. `localOnly=true` có bảo vệ dữ liệu khỏi app khác trên **cùng iPhone** không?
9. `expirationDate` có thể thu hồi mã đã được người khác paste vào một ứng dụng khác không?
10. Vì sao không nên dùng `Keychain`/`Keystore` như tên gọi khác của clipboard?
11. Vì sao copy mật khẩu/refresh token có rủi ro dù app đã bật `FLAG_SECURE`?
12. Khi paste text từ clipboard, vì sao không nên tin đó là dữ liệu do app của mình vừa copy?
13. Những rủi ro của HTML/URL/file URI pasted khác gì plain text OTP?
14. Tại sao kiểm hostname bằng `startsWith("https://trusted.invalid")` là sai?
15. Vì sao phải giữ leading zeros của mã 6 chữ số?
16. Khi A logout và B login, ứng dụng phải làm gì để không tự điền PII của A sang B?
17. Nếu ứng dụng cần upload ảnh sau 24 giờ, vì sao không lưu clipboard URI làm đường dẫn duy nhất?
18. Android/iOS có bảo đảm background timer của app sẽ chạy đúng 30 giây để dọn clipboard không?
19. Khi user từ chối Paste, fallback nào hợp lý hơn việc tự lặp prompt?
20. Những chỉ số privacy analytics nào không được chứa raw clipboard content?

## 22. Checklist triển khai, phát hành và tài liệu tham khảo

### 22.1. Checklist quyết định có dùng clipboard hay không

- [ ] Phân loại dữ liệu trước khi có nút Copy: công khai, nội bộ, PII, mã ngắn hạn hay secret dài hạn.
- [ ] Với password, refresh token, private key, bearer credential: mặc định **không copy**, ưu tiên Keychain/Keystore/Credential Manager/Autofill.
- [ ] Với OTP/mã ngắn hạn: có user gesture và server expiry/one-time use/rate limit.
- [ ] Với tệp/PDF/ảnh: ưu tiên share sheet, file/provider API và import pipeline nếu cần.
- [ ] Với địa chỉ khách/PII: tránh tự copy và không đưa vào label/logs; UI có quyền xem đúng scope.
- [ ] Với đường link: cân nhắc verified deep link hoặc share sheet, không tự mở pasted URL.
- [ ] UX và tài liệu không hứa “clipboard được mã hóa” khi chỉ dùng sensitive flag.
- [ ] Không dùng clipboard như một database, work queue, secret storage hoặc IPC nội bộ cho data nhạy cảm.

### 22.2. Checklist Android

- [ ] `ClipboardManager.setPrimaryClip` chỉ được gọi sau hành động user có mục đích rõ, không tự chạy khi app nhận API data.
- [ ] `ClipData.newPlainText` có label trung tính, không chứa token/OTP thật.
- [ ] `ClipDescription` MIME được kiểm trước khi paste; không ép mọi item URI/HTML thành text.
- [ ] Android 13+ có sensitive hint `ClipDescription.EXTRA_IS_SENSITIVE` cho nội dung phù hợp; Android trước đó có hướng tương thích đúng tài liệu/SDK.
- [ ] Sensitive flag được mô tả là **giảm preview**, không cấm app khác paste hoặc mã hóa bytes.
- [ ] Android 10+ background clipboard access restrictions đã được tôn trọng; không polling ngầm.
- [ ] Android 12+ clipboard read privacy behavior được kiểm trên thiết bị, không đọc ở `onResume`.
- [ ] Android 13+ clipboard preview và auto-clear được test, **không** dùng thời gian dọn làm server security deadline.
- [ ] Có guard cho API `clearPrimaryClip` trên thiết bị được hỗ trợ; không dùng timer clear vô điều kiện.
- [ ] Tác vụ background/WorkManager không đọc clipboard để làm nguồn durable data.
- [ ] Nếu có pasted `content://` URI, app dùng ContentResolver/grants, kiểm type/size và import vào storage riêng khi cần.
- [ ] Không giữ provider URI tạm trong queue upload cần chạy sau nhiều giờ.
- [ ] Không nhầm `FLAG_SECURE` hoặc password field thành bảo vệ clipboard.
- [ ] Compose/ViewModel/Activity không giữ một secret từ account A sau khi B login.
- [ ] Kiểm split-screen, keyboard/IME, API levels được hỗ trợ và các phiên bản OEM đại diện.

### 22.3. Checklist iOS

- [ ] Dùng `UIPasteboard.general` đúng chức năng chuyển dữ liệu tạm, không thay Keychain.
- [ ] Không tự đọc `UIPasteboard.general.string` trong `onAppear/scenePhase active/applicationDidBecomeActive`.
- [ ] Trên iOS 16+ ưu tiên `PasteButton`/`UIPasteControl` hoặc Paste menu chuẩn theo use case để user chủ động.
- [ ] Nếu app đọc pasteboard bằng code, kiểm iOS paste permission prompt/settings và xử lý user từ chối.
- [ ] `localOnly` được dùng khi sản phẩm không cần Universal Clipboard, nhưng không coi là bảo vệ khỏi app khác trên cùng thiết bị.
- [ ] `expirationDate` được dùng theo OS behavior, không coi là cách thu hồi dữ liệu đã paste hoặc expiry của server.
- [ ] SwiftUI `PasteButton` chỉ nhận kiểu Transferable phù hợp; TextField OTP có Autofill support khi hữu ích.
- [ ] `UIPasteControl` target/paste configuration chính xác và không tự động chấp nhận nội dung nguy hiểm.
- [ ] `UIActivityViewController/ShareLink` được cân nhắc cho tệp/địa chỉ thay copy bytes vào pasteboard.
- [ ] Test Universal Clipboard với cấu hình nhiều thiết bị khi threat model yêu cầu, không suy từ simulator.
- [ ] Test iPad multi-scene, iOS versions thực tế và user paste settings.
- [ ] Không hứa background task/scene cleanup sẽ chạy đúng hạn để xóa clipboard.

### 22.4. Checklist dữ liệu, input validation và account isolation

- [ ] Form OTP giữ leading zeros và dùng đúng kiểu `String`; backend kiểm expiry/one-time use.
- [ ] Plain text được validate format, length/bytes, MIME/type và cú pháp theo từng field.
- [ ] Không dùng `coerceToText` hoặc rich-text parser để tự mở file/URI không cần thiết.
- [ ] URL pasted được parse và kiểm HTTPS/exact hostname; không dùng chỉ `startsWith`.
- [ ] HTML/Markdown pasted nếu render phải được sanitize theo allowlist, không thực thi scripts/handlers.
- [ ] Rich content/file paste có size, memory, MIME/content validation và metadata privacy review.
- [ ] Unicode normalization theo field, không áp `trim().lowercase()` chung cho token/địa chỉ/tên.
- [ ] Input có thể bị thay bởi app khác sau Copy; không coi nó là signature hay security credential.
- [ ] Logout A/login B không tự đưa dữ liệu cached A vào form của B và không tự đọc clipboard.
- [ ] Server không tin tenant/entity ID từ clipboard để vượt authorization.
- [ ] Định nghĩa rõ trạng thái `EMPTY, UNSUPPORTED, INVALID, DECLINED` và fallback nhập tay.
- [ ] Không tự submit thanh toán/xác nhận quan trọng chỉ vì một clipboard value trông đúng định dạng.

### 22.5. Checklist quyền riêng tư và UX

- [ ] Nút Copy/Paste có text, accessibility label và phản hồi qua TalkBack/VoiceOver.
- [ ] Thông báo “Đã sao chép” không lặp toàn bộ secret trong toast/snackbar.
- [ ] Người dùng có thể sửa/kiểm nội dung đã paste trước action quan trọng.
- [ ] Nếu permission paste bị từ chối, không lặp prompt bằng polling, có Autofill/nhập tay.
- [ ] Không log raw clipboard, refresh token, OTP, địa chỉ hoặc file URI vào analytics/crash reports.
- [ ] Không log hash của một secret có không gian nhỏ nếu có thể dò ngược.
- [ ] Không hứa OS tự dọn clipboard đúng 30/60 giây hoặc xóa được mọi lịch sử bên thứ ba.
- [ ] Nếu có chức năng xóa clipboard, giải thích nó tác động tới **clipboard hiện tại** và không thu hồi dữ liệu đã dán.
- [ ] Không dùng clipboard monitor ẩn, accessibility service không đúng mục đích hoặc FGS giả để đọc clipboard nền.
- [ ] UI tôn trọng font scale, bàn phím, landscape, split-screen, màu tương phản và screen reader.
- [ ] Tài liệu privacy của sản phẩm diễn đạt đúng ai có thể nhận dữ liệu sau khi user Copy.

### 22.6. Checklist kiểm thử và phát hành

- [ ] Unit tests cho OTP, dẫn số 0, Unicode ẩn, URL parse/host allowlist, nội dung sai type và field limits.
- [ ] UI/integration tests chứng minh clipboard không bị đọc trong `onResume/onAppear`.
- [ ] Android tests cho `ClipDescription.EXTRA_IS_SENSITIVE`, API version guard, privacy UI/toast và ClipboardManager.
- [ ] iOS tests cho PasteButton, UIPasteControl, permission prompt, localOnly và expiration semantics.
- [ ] Test cả clipboard rỗng, rất lớn, multi-item, HTML, URI quyền hạn chế, rich-text và file.
- [ ] Test Android split-screen, iPad multi-scene, keyboard mặc định/ví dụ bên thứ ba, accessibility.
- [ ] Test account switch A→B khi clipboard còn PII của A; không tự prefill/sử dụng credentials A.
- [ ] Test **race app khác copy tại t=10s, timer của app mình clear tại t=30s**, bảo đảm không phá clipboard mới.
- [ ] Test server OTP expiry và replay; không coi OS auto-clear là bảo đảm domain.
- [ ] Test URL userinfo giả host, `javascript:`, `file://`, các ký tự control/zero-width và rich-content injection.
- [ ] Test clipboard content không xuất hiện trong debug/Crashlytics/analytics/logcat/system logs do app tự tạo.
- [ ] Test app nền/OS kill/force-stop: không cam kết đọc/xóa clipboard đúng hạn; business record vẫn bền ở app storage.
- [ ] Release notes ghi rõ SDK/OS được hỗ trợ và những hành vi clipboard phụ thuộc thiết bị.
- [ ] Có security/privacy review riêng nếu ứng dụng bắt buộc cho copy PII/secret, kể cả rủi ro downstream apps.
- [ ] Không coi PASS của fake adapter là chứng cứ về prompt, Universal Clipboard hoặc OS clipboard preview; có device E2E.

### 22.7. Tài liệu chính thức để đối chiếu khi cập nhật SDK

Clipboard/pasteboard privacy behavior thay đổi theo Android/iOS, SDK và nhà sản xuất. Trước khi phát hành, đối chiếu tài liệu chính thức và **kiểm trên thiết bị/OS mục tiêu**, đặc biệt với API permission/preview:

- [Android Developers — Copy and paste](https://developer.android.com/develop/ui/views/touch-and-input/copy-paste)
- [Android Developers — Android 13 copy and paste UI](https://developer.android.com/about/versions/13/features/copy-paste)
- [Android Developers — Android 12 behavior changes](https://developer.android.com/about/versions/12/behavior-changes-all)
- [Android Developers — ClipboardManager API](https://developer.android.com/reference/android/content/ClipboardManager)
- [Android Developers — ClipDescription API](https://developer.android.com/reference/android/content/ClipDescription)
- [Android Developers — Share simple data to other apps](https://developer.android.com/training/sharing/send)
- [Android Developers — Sharing files securely with FileProvider](https://developer.android.com/training/secure-file-sharing)
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore)
- [Android Developers — Credential Manager](https://developer.android.com/identity/sign-in/credential-manager)
- [Apple Developer — UIPasteboard](https://developer.apple.com/documentation/uikit/uipasteboard)
- [Apple Developer — UIPasteControl](https://developer.apple.com/documentation/uikit/uipastecontrol)
- [Apple Developer — SwiftUI PasteButton](https://developer.apple.com/documentation/swiftui/pastebutton)
- [Apple Developer — Uniform Type Identifiers](https://developer.apple.com/documentation/uniformtypeidentifiers)
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services)
- [Apple Developer — UIActivityViewController](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller)

**Ghi nhớ:** Clipboard/pasteboard là **kênh trao đổi dữ liệu do hệ điều hành quản**, không phải kho bí mật của ứng dụng. Đặt nội dung lên clipboard **chỉ khi người dùng chủ động**, dùng Android sensitive hint hoặc iOS localOnly/expiration **như biện pháp giảm rủi ro**, không quảng cáo chúng mã hóa hay thu hồi dữ liệu đã dán. Khi Paste, chỉ tiếp nhận kiểu dữ liệu cần thiết, **validate theo field và kiểm quyền nghiệp vụ**, không tự đọc clipboard khi app foreground, không tin URL/HTML/URI hoặc mã đã copy vẫn nguyên vẹn. **Không dùng clipboard cho refresh token, mật khẩu hoặc dữ liệu cần tồn tại bền**, và không xóa clipboard vô điều kiện bằng timer vì có thể phá nội dung user vừa copy ở nơi khác. Khi app bị dừng hoặc người dùng đổi tài khoản, **server expiry/authorization, secure storage và sự chủ động của người dùng** mới là nền tảng bảo vệ dữ liệu nhạy cảm.








