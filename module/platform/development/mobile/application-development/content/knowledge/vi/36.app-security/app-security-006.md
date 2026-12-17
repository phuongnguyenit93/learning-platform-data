# Quản lý WebView, nội dung từ xa và cầu nối native theo rủi ro

Một màn hình “Trợ giúp” trong ứng dụng FieldNotes chỉ hiển thị văn bản HTML. Một màn hình “Điều khoản sử dụng” tải tài liệu HTTPS từ máy chủ. Một màn hình “Biểu mẫu khảo sát” lại muốn JavaScript gọi camera, lấy ảnh, định vị hoặc lưu ghi chú bằng quyền của ứng dụng. Cả ba có thể nhìn giống nhau khi dùng WebView, nhưng **mô hình tin cậy và tác động bảo mật rất khác nhau**. Sai lầm thường gặp là kiểm URL hiển thị trên thanh địa chỉ, bật JavaScript và thêm một cầu nối cho “tiện”, sau đó mặc nhiên cho mọi nội dung cùng domain gọi API native.

Bài **Quản lý WebView, nội dung từ xa và cầu nối native theo rủi ro** thuộc chương **Bảo mật ứng dụng** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi dịch vụ là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, dùng SDK gốc, lifecycle, quyền truy cập, lưu trữ offline, tác vụ nền và cân nhắc giải pháp đa nền tảng. Bài tập trung vào **ranh giới web ↔ native**, vòng đời nội dung từ xa, xác thực nguồn và chính sách quyền tối thiểu, không coi việc viết web page hay native app là hai hệ tin cậy tách biệt tuyệt đối. `SPECIAL_NOTE` được cung cấp rỗng, không có ràng buộc bổ sung.

Tình huống xuyên suốt **FieldNotes** là ứng dụng giả định cho khảo sát: người dùng viết ghi chú offline, chọn ảnh, đính tọa độ theo quyền và đồng bộ server. Các domain `help.fieldnotes.example`, `forms.fieldnotes.example`, ID `test-A`/`test-B`, ghi chú `NOTE-204` và mã yêu cầu `REQ-204` là **dữ liệu học tập giả định**; đuôi `.example` dành cho minh họa, không phải máy chủ thật. Không có PRACTICE_CONTEXT thực tế được giao; mỗi nhánh thử nghiệm có fixture riêng và không cộng dồn kết quả.

> **Nguyên tắc thiết kế:** Xem WebView như một **môi trường thực thi nội dung có nguồn gốc và trạng thái biến đổi**, không phải một khung vẽ văn bản vô hại. Quyền camera, vị trí, tệp, token, database và thao tác nghiệp vụ của native app **không được tự động truyền sang JavaScript**. Khi nội dung bên thứ ba hoặc do người dùng tạo ra xuất hiện, biện pháp hiệu quả nhất thường là **không có cầu nối native**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `WebView`, `WKWebView`, Custom Tabs/`SFSafariViewController`/`ASWebAuthenticationSession` và giao diện native theo yêu cầu tin cậy.
2. Phân loại nội dung **bundled trusted HTML**, nội dung first-party remote, third-party pages, user-generated HTML và tài liệu offline theo rủi ro.
3. Xây dựng threat model gồm tài sản, nguồn nội dung, entry points, attacker capabilities, trust boundaries và hậu quả nghiệp vụ.
4. Kiểm **scheme, host, port, redirect, top-level frame và subframe** trước khi nội dung hoặc message được tin cậy.
5. Giải thích vì sao `startsWith("https://trusted...")`, suffix host check và nhìn `WebView.url` không phải bằng chứng nhận diện frame gửi message.
6. Giải thích nguy cơ `addJavascriptInterface`: lộ API ở các frame, thiếu caller origin và rủi ro thiết bị Android cũ.
7. Dùng `WebViewCompat.addWebMessageListener` với `allowedOriginRules`, `sourceOrigin`, `isMainFrame` và kiểm capability/feature availability.
8. Biết khi nào dùng `WebViewAssetLoader` thay `file://` và tắt các chế độ cho phép file access nguy hiểm.
9. Thiết kế native bridge theo **ít operation, input schema, payload limits, trạng thái phiên, explicit user action, rate control và output redaction**.
10. Tạo `WKWebView` với `WKNavigationDelegate`, `WKUserContentController`, `WKScriptMessageHandler` và xác minh `WKFrameInfo.securityOrigin` trên iOS.
11. Giải thích `WKContentWorld`, giới hạn của isolated scripts với DOM chung và quy tắc không cho page-world gọi quyền nhạy cảm.
12. Xác định khi nào `WKAppBoundDomains`/`limitsNavigationsToAppBoundDomains` hữu ích, và vì sao chúng không thay kiểm message/authorization.
13. Xử lý SSL/TLS errors, mixed content, redirect, popup, download, upload, file chooser, permission prompt và external links theo mặc định từ chối.
14. Phân biệt **web cookie/session** với **native credential/session**; không đưa bearer/refresh token hoặc khóa bí mật vào JavaScript.
15. Làm sạch state khi logout/chuyển tài khoản, hủy pending bridge requests, xóa dữ liệu trong phạm vi phù hợp và tránh leak account A→B.
16. Thiết kế phương án offline safe rendering, content versioning, CSP, third-party scripts và signed/verified content khi phù hợp.
17. Viết các test Kotlin/Swift cho policy trước khi điều khiển UI, rồi chọn instrumented/XCTest/physical checks cho behavior OS.
18. Hoàn thành case study FieldNotes, ma trận hồi quy 60 ca, 26 bài tập A–Z và checklist trước phát hành.

## 2. WebView mang theo những ranh giới nào?

~~~mermaid
flowchart TD
    User["Người dùng"] --> Native["Native screen: FieldNotes"]
    Native --> Web["Embedded WebView / WKWebView"]
    Web --> Pages["Top-level HTML + scripts"]
    Pages --> Frames["iframes / third-party resources"]
    Web --> Storage["Cookies / DOM storage / web cache"]
    Pages --> Bridge["Optional message handler"]
    Bridge --> Guard["Origin + frame + schema + session + policy"]
    Guard --> Cap["Allowed native operation"]
    Cap --> DB["Local notes / outbox"]
    Cap --> OS["Camera / location / picker"]
    Native --> API["Authenticated API"]
    Pages --> Remote["Remote web/API resources"]
~~~

Các mũi tên không mang nghĩa tất cả luồng đều **được phép**; chúng là những đường có thể cần kiểm soát. Với màn hình Help đơn thuần, nên **không tồn tại** cạnh `Pages → Bridge`; với camera/location, quyền OS vẫn phải được native kiểm tại thời điểm sử dụng, dù origin của page được cho phép.

### 2.1. Tài sản và đối tượng tấn công

| Tài sản | Nguy cơ khi web content chạm vào | Bảo vệ tối thiểu |
| --- | --- | --- |
| Bearer/refresh token | Trích xuất, đăng nhập giả | Không expose cho JS, session bound |
| Local note/draft | Rò chéo account, sửa/xóa | Native authorization, scoped storage |
| Camera/microphone | Truy cập cảm biến trái ý | User intent + OS permission + trusted flow |
| Vị trí | Gửi tọa độ ngoài mục đích | Precision/consent/data minimization |
| File URI/content provider | Đọc file ngoài phạm vi | System picker + URI grant tối thiểu |
| Web cookies | XSS/session fixation/third-party access | Cookie policy, HTTPS, logout lifecycle |
| Bridge methods | Native actions do script lạ kích hoạt | Origin/frame/schema/allowlist |
| Downloaded HTML/JS | Supply-chain compromise/XSS | CSP/HTTPS/deploy/change control |
| App links/deep links | URL injection, open redirect | URL parser + allowlist |
| Backend mutation | Replay/duplicate/unauthorized action | Backend auth + idempotency |

### 2.2. Bốn nhóm nguồn nội dung

| Nguồn | Có thể tin mặc định? | Cầu nối native |
| --- | --- | --- |
| **Static HTML packaged** do app xây, không có third-party scripts | Có thể nằm trong scope code review của release | Chỉ khi thật cần; ưu tiên không |
| **Remote first-party** trên domain do sản phẩm quản lý | Server/trang và CDN có thể thay sau release; rủi ro XSS | Chỉ operations hạn chế, policy nhiều lớp |
| **Third-party** như blog, payment/identity page, maps | Không kiểm soát mã bên ngoài | **Không** cấp bridge đặc quyền |
| **User-generated HTML** từ note/comment/email | Input không tin cậy ngay cả khi server first-party | Không chạy script/bridge; sanitize/render khác |

**HTTPS + cùng domain không bảo đảm nội dung an toàn**: website first-party có thể có XSS, third-party script hoặc nhúng iframe, và bản deploy server có thể bị thay đổi. Cần server security, CSP, deployment controls, bridge authorization và runtime checks.

## 3. Lựa chọn công nghệ theo rủi ro thay vì thói quen

| Use case | Phương án ưu tiên | Lý do |
| --- | --- | --- |
| Trợ giúp tĩnh không cần JS | Native text hoặc HTML nội bộ JS off | Attack surface thấp |
| Điều khoản HTTPS không cần bridge | External browser/in-app browser surface không có bridge | Không cho trang quyền native |
| OAuth/OIDC login | Platform auth browser session (Android Custom Tabs, iOS ASWebAuthenticationSession) | Session/browser policies, tránh embedded credential capture |
| Trang thanh toán của provider | Provider-supported browser/SDK theo contract | Không tự giữ password/card data trong arbitrary WebView |
| Form do nhóm phát triển quản lý, offline cần native data | Native form hoặc vetted bundled content với protocol nhỏ | Test, lifecycle và offline rõ |
| First-party remote hybrid UI | WebView/WKWebView với origin gate và bridge ít quyền | Giữ kiểm soát cụ thể |
| Hiển thị URL do người dùng nhập | Browser riêng/Custom Tabs/Safari view, **không bridge** | Nội dung không tin cậy |
| Help từ CDN nhiều bên | Browser hoặc sanitized display JS off | Không cấp capability cho CDN |

Không nên áp dụng câu “mọi web page phải mở external” như quy tắc cứng: ứng dụng hybrid có thể cần web UI. Tuy nhiên **đổi từ WebView + native bridge sang browser surface không bridge** thường là biện pháp rủi ro thấp hơn khi không cần native capability.

### 3.1. Android và iOS có mô hình OS khác nhau

Android `WebView` là view ứng dụng dùng WebView implementation có thể được cập nhật độc lập tùy thiết bị; iOS `WKWebView` chạy qua WebKit, có process/model, config và content worlds riêng. **Không copy cùng một JS bridge API** rồi giả chúng có security semantics, lifecycle và permissions giống hệt.

Nguồn: [Android WebView guide](https://developer.android.com/develop/ui/views/layout/webapps/webview), [Apple WKWebView](https://developer.apple.com/documentation/webkit/wkwebview).

## 4. Threat model theo nguồn gốc và capability

### 4.1. Threat actors và entry points

- Attacker đưa một URL giả vào deep link, QR code, server-provided link hoặc push notification.
- Attacker kiểm soát một iframe/third-party script/subresource.
- Một trang first-party có XSS do HTML do người dùng tạo ra được gắn thẳng vào DOM.
- CDN/deploy bị nhầm môi trường hoặc bị thay nội dung.
- Attacker thử message body sai schema, kích thước quá lớn, replay sau logout.
- Một app khác gọi exported Activity/deep link có `url` chưa validate.
- User tự click URL hợp lệ sang trang khác qua redirect, popup hoặc custom scheme.

### 4.2. Mô hình quyền từng lớp

~~~mermaid
flowchart TD
    M["Message from web content"] --> O{"Allowed origin and main frame?"}
    O -->|No| D["Reject and record safe error"]
    O -->|Yes| F{"Feature enabled and session current?"}
    F -->|No| D
    F -->|Yes| V{"Known method, valid schema and bounds?"}
    V -->|No| D
    V -->|Yes| A{"Native authorization / user intent?"}
    A -->|No| D
    A -->|Yes| P{"OS permission & lifecycle permit?"}
    P -->|No| D
    P -->|Yes| X["Execute limited action; bounded reply"]
~~~

Mọi bước là **independent guard**, không phải “qua origin là đủ”. Không gửi raw credentials/DB vào JS response chỉ vì origin hợp lệ. Nếu Bridge chỉ trả `openHelp`, không cần OS permission; nếu yêu cầu Camera, cần một bước user intent/consent thực.

### 4.3. Dùng STRIDE có chọn lọc

| STRIDE | Câu hỏi ở WebView | Ví dụ |
| --- | --- | --- |
| Spoofing | Frame nào thực sự gửi message? | iframe mạo trusted button |
| Tampering | HTML/JS/bridge payload có bị sửa? | CDN script compromised |
| Repudiation | Có record decision không lộ PII? | Replay sau logout không trace |
| Information disclosure | JS thấy token/local note nào? | Bridge trả toàn bộ draft |
| Denial of service | Payload lớn / message spam / process crash? | 100.000 calls/giây |
| Elevation of privilege | Web script được gọi API native đặc quyền? | JS tự chạy location/camera |

### 4.4. Đặc điểm native bridge nâng mức rủi ro

Web content chạy trong renderer bị giới hạn, nhưng **message handler do native app nhận có thể sử dụng quyền của host app**. Từ một XSS ở web page, attacker có thể đạt một lệnh native nếu handler phơi năng lực quá rộng. OWASP phân loại rủi ro này là **MASWE-0033** và nội dung web không tin cậy là **MASWE-0035**.

Nguồn: [OWASP MASWE-0033](https://mas.owasp.org/MASWE-0033/), [OWASP MASWE-0035](https://mas.owasp.org/MASWE/MASVS-PLATFORM/MASWE-0035/).

## 5. Ma trận rủi ro cho FieldNotes

| Màn hình | HTML/JS | Dữ liệu | Native capability | Mức rủi ro và quyết định |
| --- | --- | --- | --- | --- |
| Trợ giúp offline | HTML packaged, JS off | Không có dữ liệu người dùng | Không | Thấp; asset loader/bundle |
| Điều khoản HTTPS | First-party remote, JS có thể không cần | Không có token | Không | Trung bình; browser/isolated WebView |
| FAQ embedded comments | User-generated content | Public info | Không | Cao nếu XSS; sanitize JS off |
| Form khảo sát hybrid | First-party reviewed JS | Draft offline | Request lưu bản nháp | Cao; narrow bridge, account guard |
| Trang danh tính OAuth | Identity provider | Credentials | Không | Rất nhạy; browser auth session |
| Bản đồ third-party | Third-party JS/network | Vị trí | Không trực tiếp | Cao; SDK/browser và consent |
| Quản trị remote debug | Remote scripts | Internal flags | Diagnostic commands | **Không ship** tùy tiện |
| File preview từ người dùng | PDF/HTML/ảnh chưa tin | Tệp cục bộ | Không | Content-type/sandbox/file grants |

Đây là **ví dụ mô hình phân loại của bài học**, không phải bảng xếp hạng cố định của Google/Apple. Mức rủi ro phụ thuộc nơi deploy, quản lý tài khoản, nội dung người dùng và tác động của native operation.

## 6. Ranh giới tin cậy: URL, origin, frame và session

### 6.1. URL khác origin

Một URL có scheme, host, port, path, query, fragment. **Origin** chủ yếu được xác định bởi **scheme + host + port** (với một số opaque/unique origins có quy tắc riêng). Hai URL có path khác nhau nhưng cùng scheme/host/port thường cùng origin; một URL có host giống nhưng port khác là origin khác.

| URL ví dụ | Có cùng origin với `https://forms.fieldnotes.example`? | Vì sao |
| --- | --- | --- |
| `https://forms.fieldnotes.example/collect` | Có | Scheme/host/port mặc định 443 |
| `https://forms.fieldnotes.example/help` | Có | Path khác nhưng origin giống |
| `http://forms.fieldnotes.example/collect` | Không | Scheme khác |
| `https://forms.fieldnotes.example:8443/collect` | Không | Port khác |
| `https://evil.fieldnotes.example/collect` | Không | Host khác |
| `https://forms.fieldnotes.example.evil.example/` | Không | Host khác |
| `https://forms.fieldnotes.example@evil.example/` | Không | Host thực là evil.example |
| `https://forms.fieldnotes.example/redirect?to=...` | Ban đầu có, đích sau redirect chưa chắc | Kiểm từng navigation |
| `javascript:...` hoặc `file:...` | Không | Không phải HTTPS origin đó |

Đừng dùng `contains("fieldnotes")`, `startsWith("https://forms.fieldnotes.example")`, `endsWith("fieldnotes.example")` hoặc string regex tự phát để quyết định có expose bridge hay không. **Parse URL bằng nền tảng, so scheme/host/port có cấu trúc, và xử lý case normalization/IDN đúng.**

### 6.2. Top-level page không đại diện mọi iframe

Một WebView có main document `https://forms.fieldnotes.example` nhưng chứa iframe từ domain quảng cáo. Nếu native object xuất hiện trong **mọi frame**, iframe có thể gọi. Mỗi message phải gắn origin và frame-specific authorization; **WebView.getUrl()** là URL trang chính, không chứng minh caller frame của `addJavascriptInterface`.

### 6.3. Session là ranh giới độc lập

Một trang thuộc origin hợp lệ vẫn có thể gửi request sau khi user logout hoặc đổi từ `test-A` sang `test-B`. Không dùng tài khoản đang active *tại thời điểm callback* để giải thích một request được tạo ở session cũ. Cần `sessionGeneration`/request ownership, cancel/discard pending replies, backend authorization theo account và không lộ content A qua cached web state.

## 7. Bốn chính sách mặc định khác nhau

| Policy | Mặc định | Cho phép khi |
| --- | --- | --- |
| **Render content** | Không load arbitrary deep-link URL | Scheme + origin + content purpose hợp lệ |
| **Execute JS** | Off nếu không cần | Trang reviewed cần JS cho UX |
| **Expose bridge** | Không đăng ký bridge | Vetted origin+frame và minimal capabilities |
| **Perform privileged action** | Deny | Schema/session/native auth/user intent/OS permission đạt |

**Tắt JavaScript** là biện pháp hiệu quả cho HTML tĩnh; nhưng một số nội dung đã bị nhiễm có thể vẫn tạo phishing/link navigation hoặc khai thác lỗi renderer. **CSP** giảm tác động của web XSS nhưng không sửa một bridge quá quyền và không thay backend authorization.

### 7.1. Rủi ro phải kiểm theo luồng sử dụng

- Load URL ban đầu: app kiểm bằng URL policy **trước** `loadUrl`/`load`.
- Click/redirect: navigation delegate kiểm lại, kể cả off-domain và scheme lạ.
- Subresources/iframes: CSP, frame restrictions, network/content policy (không chỉ main navigation).
- Bridge registration: chỉ khi feature cần, allowed origins thật, capability availability.
- Message delivery: origin/frame/schema/session checks; không dựa bridge object name như secret.
- App background/logout: hủy request, xóa/partition session state phù hợp.
- App update/web deploy: bridge protocol versioning, rollback/kill switch.

## 8. Checklist quyết định “có dùng WebView không?”

Trước khi thêm một WebView, trả lời:

1. Có cần layout web động, hay native/Markdown renderer đủ?
2. Trang là bundled, first-party remote, third-party hay user-generated?
3. Có cần JavaScript không? Có thực sự cần native bridge không?
4. Ai có quyền thay HTML/JS mà **không cần phát hành phiên bản app mới**?
5. Có third-party scripts, iframes, service workers, cookies hoặc user content?
6. App có token/DB/sensor quyền nào mà một bridge có thể chạm tới?
7. User có thể điều hướng khỏi origin trusted bằng click, redirect, popup hay deep link?
8. Khi mất mạng, cần hiển thị gì? HTML bundled hay last-known verified content?
9. Có cần xử lý auth hoặc payment? Browser/system auth surface có thích hợp hơn?
10. Ai sẽ test origin confusion, XSS, account switch, permissions và app lifecycle?

Nếu phần lớn câu trả lời còn chưa rõ, nên **hoãn việc bật native bridge**, không mặc định copy sample `addJavascriptInterface` vào production.

## 9. Android: những đặc tính quan trọng của WebView

| Cơ chế | Hành vi/điểm rủi ro | Chiến lược |
| --- | --- | --- |
| `javaScriptEnabled` | JS mặc định off trong WebView | Chỉ bật nếu trang yêu cầu |
| `addJavascriptInterface` | Inject object vào **mọi frame**, không xác thực source origin của method call | Tránh cho content không tin cậy |
| `WebViewCompat.addWebMessageListener` | Expose object theo origin rules; callback có `sourceOrigin`/`isMainFrame` | Ưu tiên khi có capability |
| `WebViewClient` | Cho xử lý/điều hướng main frame và resource interception | Policy trước load và mỗi navigation |
| `WebViewAssetLoader` | Tải assets bundled bằng HTTPS-like origin | Ưu tiên hơn `file://` local content |
| `WebChromeClient` | Permission request, JS dialogs, file chooser, popup | Deny hoặc user-mediated flow |
| `CookieManager`/storage | Web session có thể còn qua screen/account | Partition/cleanup đúng policy |
| `WebViewRenderProcessClient` | Có thể quan sát renderer unresponsive khi supported | Không tự coi WebView crash = app crash |
| `WebViewFeature` | API tùy Android System WebView/AndroidX version | Kiểm feature support, fail closed |

Android docs hiện mô tả `addWebMessageListener` là phương pháp khuyến nghị cho JS bridge mới, nhưng **origin-allowed script vẫn không được phép gọi mọi native API**. Source origin xác nhận **nguồn**, không xác nhận **ý định người dùng** hay tính đúng đắn của mọi JSON payload.

Nguồn: [Android — Access native APIs with JSBridge](https://developer.android.com/develop/ui/views/layout/webapps/native-api-access-jsbridge), [WebViewCompat API](https://developer.android.com/reference/androidx/webkit/WebViewCompat).

## 10. Android: parse URL và so nguồn bằng cấu trúc

Một URL policy đúng làm việc trên `Uri` thay chuỗi. Ví dụ FieldNotes cho phép top-level form do nhóm sở hữu trên `https://forms.fieldnotes.example`, port mặc định HTTPS, không user-info:

~~~kotlin
import android.net.Uri

object TrustedFormOrigin {
    const val HOST = "forms.fieldnotes.example"

    fun accepts(url: Uri?): Boolean {
        if (url == null || !url.isHierarchical) return false
        if (!url.scheme.equals(
                "https",
                ignoreCase = true
            )
        ) return false

        if (!url.host.equals(
                HOST,
                ignoreCase = true
            )
        ) return false

        // Reject credential-containing URL form,
        // nonstandard ports, and opaque origins.
        if (url.userInfo != null) return false
        if (url.port != -1 && url.port != 443) return false

        return true
    }
}
~~~

### 10.1. Phạm vi chính xác của policy

- `Uri.host` và `Uri.scheme` phân tích thành phần, nên ``https://forms.fieldnotes.example@evil.example` không được cho phép.
- Nếu deployment dùng một HTTPS port khác, **khai báo cụ thể** thay vì bỏ kiểm port.
- Path/query/fragment **không thay web origin**, nhưng một route cụ thể có thể nguy hiểm; nếu chỉ cho /mobile-form, còn cần route/HTTP navigation policy riêng.
- `IDN/punycode`, canonicalization và URL encoding cần được kiểm qua test vectors theo platform; không dùng string normalization tự sáng chế.
- Không dựa vào `WebView.url` để xác định frame gọi bridge; callback mới có `sourceOrigin` và `isMainFrame`.
- URL tới trusted host nhưng trả nội dung XSS vẫn không an toàn để cấp quyền cao; domain allowlist chỉ là **lớp đầu**.

### 10.2. Test URL allowlist pure logic

~~~kotlin
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Test

class TrustedFormOriginTest {
    @Test
    fun rejectsConfusingHostsAndSchemes() {
        val cases = mapOf(
            "https://forms.fieldnotes.example/" to true,
            "https://forms.fieldnotes.example/form" to true,
            "https://forms.fieldnotes.example:443/form" to true,
            "https://forms.fieldnotes.example:8443/form" to false,
            "http://forms.fieldnotes.example/form" to false,
            "https://evil.example/form" to false,
            "https://forms.fieldnotes.example.evil.example/" to false,
            "https://forms.fieldnotes.example@evil.example/" to false,
            "file:///data/user/0/secret" to false,
            "javascript:alert(1)" to false
        )

        cases.forEach { (rawUrl, expected) ->
            assertEquals(
                rawUrl,
                expected,
                TrustedFormOrigin.accepts(
                    Uri.parse(rawUrl)
                )
            )
        }
    }
}
~~~

**Môi trường:** `android.net.Uri` trong local JVM tests có thể cần Robolectric hoặc chạy instrumented test, tùy cấu hình Android unit runner; không giả rằng mọi Android framework method đều hoạt động trên stub JVM. Có thể tách parser pure Java URI dùng khi unit testing và kiểm Android Uri qua instrumentation.

### 10.3. Không mở rộng sang mọi subdomain tùy tiện

Cho phép `*.fieldnotes.example` có thể vô tình bao gồm domain do marketing/vendor vận hành với JS/iframe không được review. Ưu tiên **một origin đúng** cho trang cần bridge. Nếu nhiều domains cần hiển thị, chia bridge-enabled và bridge-disabled WebViews, không mở rộng bridge allowlist để phục vụ một external link.

## 11. Android: điều hướng và redirect cũng phải bị kiểm

Một route first-party có thể trả HTTP 302 sang domain khác. App phải kiểm **URL trước khi gọi loadUrl** và **mọi navigation tiếp theo**; click/redirect/popups đều có đường đi khác nhau.

~~~kotlin
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient

class TrustedFormsWebViewClient : WebViewClient() {
    override fun shouldOverrideUrlLoading(
        view: WebView,
        request: WebResourceRequest
    ): Boolean {
        val allowed = TrustedFormOrigin.accepts(
            request.url
        )

        // true = app consumes/cancels the navigation.
        // This conservative example blocks untrusted
        // subframe navigations too.
        return !allowed
    }
}
~~~

### 11.1. Đây là ví dụ policy bảo thủ, không là browser hoàn chỉnh

- Phải kiểm URL initial **trước** `webView.loadUrl(...)`: callback `shouldOverrideUrlLoading` không bao phủ mọi app-initiated load.
- Callback không bắt mọi loại request, đặc biệt có giới hạn với HTTP POST; kiểm server action, deep links, popup và embedded resources ở các lớp khác.
- `shouldOverrideUrlLoading` có thể được gọi với subframe/scheme khác; ví dụ trên chặn mọi origin lạ trong navigation callback, còn JS/CSS/images subresources cần **CSP/network content policies**; đừng giả chặn navigation cũng chặn mọi tải subresource.
- Không gọi `view.loadUrl(request.url.toString())` rồi return true để “tiếp tục”; dễ gây navigation duplicate hoặc bypass luồng mặc định.
- Với liên kết bên ngoài thực sự hợp lệ, đưa người dùng qua **user-mediated external browser/Custom Tabs** sau kiểm scheme, không tự gán bridge cho trang thứ ba.
- Có thể cần xử lý file download/chuyển sang Store/intent scheme theo policy riêng; không cho bất kỳ custom scheme nào mặc định trigger native action.

Nguồn: [WebViewClient API](https://developer.android.com/reference/android/webkit/WebViewClient), [Unsafe URI loading](https://developer.android.com/privacy-and-security/risks/unsafe-uri-loading).

## 12. Android: local HTML an toàn với WebViewAssetLoader

Để hiển thị trang Help **được đóng gói** offline, dùng `WebViewAssetLoader` thay việc nới quyền `file://`. Nội dung trong `src/main/assets/help/index.html` được phục vụ qua origin mặc định `https://appassets.androidplatform.net` (đường dẫn URL tùy path handler).

~~~kotlin
import android.app.Activity
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.webkit.WebViewAssetLoader

fun configureOfflineHelp(
    activity: Activity,
    webView: WebView
) {
    val assetLoader = WebViewAssetLoader.Builder()
        .addPathHandler(
            "/assets/",
            WebViewAssetLoader.AssetsPathHandler(
                activity
            )
        )
        .build()

    webView.settings.apply {
        javaScriptEnabled = false
        allowFileAccess = false
        allowContentAccess = false
        allowFileAccessFromFileURLs = false
        allowUniversalAccessFromFileURLs = false
        mixedContentMode =
            WebSettings.MIXED_CONTENT_NEVER_ALLOW
    }

    webView.webViewClient = object : WebViewClient() {
        override fun shouldInterceptRequest(
            view: WebView,
            request: WebResourceRequest
        ): WebResourceResponse? =
            assetLoader.shouldInterceptRequest(
                request.url
            )

        override fun shouldOverrideUrlLoading(
            view: WebView,
            request: WebResourceRequest
        ): Boolean {
            // Help page intentionally has no external links.
            return request.url.host !=
                "appassets.androidplatform.net" ||
                request.url.scheme != "https"
        }
    }

    webView.loadUrl(
        "https://appassets.androidplatform.net/assets/help/index.html"
    )
}
~~~

**Giới hạn code:** đây là mô hình educational cho Android API hỗ trợ WebResourceRequest và cấu hình WebView tương ứng; nếu app cần API levels cũ, thêm overload/compat strategy theo minSdk. Callback subresource interception có thể chạy trên thread khác UI; không gọi WebView UI methods tại đó. Bản hiện tại không xử lý external links, error state và content-type headers của resources; thêm policy khi triển khai.

### 12.1. Không dùng đặc quyền file URL để “sửa CORS”

Android cảnh báo `setAllowFileAccessFromFileURLs(true)` và `setAllowUniversalAccessFromFileURLs(true)` tạo khả năng file-based XSS và truy cập tài nguyên trong phạm vi app. Chúng đã bị deprecated ở API 30 và có alternatives. `loadData` dùng `data:` opaque origin có hành vi web APIs khác; dùng AssetLoader hoặc `loadDataWithBaseURL` có policy rõ.

### 12.2. Nguồn nội dung bundled vẫn phải review

Một file HTML packaged có remote `<script src=...>` không còn “trusted static” thuần túy. Kiểm HTML/CSS/JS/iframes qua lint/source review, CSP và network deny rules; tắt JS nếu không cần. Khi render ghi chú của người dùng, không nối raw `note.body` vào HTML thiếu escaping, kể cả trang đặt trong assets.

Nguồn: [Load in-app content](https://developer.android.com/develop/ui/views/layout/webapps/load-local-content), [WebViews unsafe file inclusion](https://developer.android.com/privacy-and-security/risks/webview-unsafe-file-inclusion).

## 13. Android bridge: tránh addJavascriptInterface cho nội dung từ xa

### 13.1. Tại sao interface legacy không thích hợp?

`addJavascriptInterface(instance, name)` inject object vào **mọi frame, kể cả iframe**. Native không có cách tin cậy lấy **origin của frame gọi method** thông qua một lời gọi `@JavascriptInterface`. Android cũ (đặc biệt trước Android 4.2/API 17 và target levels cũ) có các rủi ro nghiêm trọng hơn về exposure/reflection. Đối với modern apps, ưu tiên `WebViewCompat.addWebMessageListener` nếu supported.

~~~kotlin
// DO NOT copy into production for untrusted content.
//
// webView.addJavascriptInterface(
//     PowerfulBridge(context),
//     "Native"
// )
//
// This would expose the interface to all frames
// and cannot reliably identify the calling origin.
~~~

### 13.2. Không dùng WebView.getUrl() làm “proof of caller”

Iframe từ `https://untrusted.example` chạy trong top-level page `https://forms.fieldnotes.example` có thể gọi legacy interface, trong khi `webView.url` vẫn là first-party. So `webView.url` với host allowlist **không chứng minh** source của message.

### 13.3. Không bridge nếu JavaScript không cần native

Nếu nội dung là FAQ/Terms, cấu hình JS disabled và không gọi `addWebMessageListener`/`addJavascriptInterface`. “Vô hiệu hóa bridge trên cùng WebView sau navigate” cũng không mạnh bằng **dùng một WebView riêng ngay từ đầu** cho untrusted content với cấu hình không có bridge.

Nguồn: [Android — WebView native bridge risks](https://developer.android.com/privacy-and-security/risks/insecure-webview-native-bridges), [OWASP MASWE-0033](https://mas.owasp.org/MASWE-0033/).

## 14. AndroidX WebKit: WebMessageListener có origin rules

Ví dụ bridge **chỉ dùng cho biểu mẫu first-party**, chỉ nhận operation đọc capability không nhạy cảm. Test cần pin `androidx.webkit` version có `WEB_MESSAGE_LISTENER` (API được thêm từ WebKit 1.3.0); runtime WebView implementation cũng phải hỗ trợ feature. Khi không hỗ trợ, **không fallback về legacy interface có quyền rộng**.

~~~kotlin
import android.webkit.WebView
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature

fun installSafeFormBridge(
    webView: WebView
): Boolean {
    if (!WebViewFeature.isFeatureSupported(
            WebViewFeature.WEB_MESSAGE_LISTENER
        )
    ) return false

    WebViewCompat.addWebMessageListener(
        webView,
        "FieldNotesBridge",
        setOf("https://forms.fieldnotes.example")
    ) { _, message, sourceOrigin, isMainFrame,
        replyProxy ->

        // Exact origin is still checked in callback.
        if (!isMainFrame ||
            !TrustedFormOrigin.accepts(sourceOrigin)
        ) return@addWebMessageListener

        val body = message.data ?: return@addWebMessageListener
        if (body.length > 512) return@addWebMessageListener

        // One harmless capability only. Never return
        // auth tokens, local DB, or sensitive state.
        if (body == """{"type":"capabilities.v1"}""") {
            replyProxy.postMessage(
                """{"type":"capabilities.v1","camera":false,"location":false}"""
            )
        }
    }
    return true
}
~~~

### 14.1. Phân biệt allowlist và authorization

- `allowedOriginRules` giới hạn origins được inject object, áp dụng theo **scheme, host và port**; **không** kiểm path.
- `sourceOrigin` là nguồn gửi mà WebView cung cấp; `isMainFrame` giúp từ chối iframe, ngay cả khi iframe cùng origin nhưng policy chỉ cho main frame.
- `WebViewFeature.isFeatureSupported(...)` cần test ở runtime, không suy từ compile dependency.
- Không dùng rule `"*"`, `http://*` hoặc wildcard toàn subdomain cho bridge nhạy cảm.
- Callback của `addWebMessageListener` trên UI thread theo tài liệu mới; giữ handler nhẹ, offload I/O/parse nặng phù hợp lifecycle.
- Message JSON vẫn phải parse/schema-check/version/size-limit; trong ví dụ này literal equality là contract đúng cho **một operation không tham số**, không phải validation đủ cho mọi protocol.
- Một script first-party bị XSS vẫn có thể gửi message từ **đúng origin**. Vì vậy operations có side effects phải được native xác thực user intent và quyền riêng.

### 14.2. Khả năng support và downgrade

Nếu không supported, hiển thị thông báo “Tính năng biểu mẫu cần phiên bản WebView được hỗ trợ” hoặc chuyển sang giao diện native tương đương. **Không** âm thầm bật một `addJavascriptInterface` legacy rộng để có cảm giác feature vẫn chạy. Ở một số kiến trúc, có thể dùng message channels với source isolation khác, nhưng phải đánh giá origin/trust riêng.

Nguồn: [WebViewCompat.addWebMessageListener](https://developer.android.com/reference/androidx/webkit/WebViewCompat), [WebViewFeature](https://developer.android.com/reference/androidx/webkit/WebViewFeature).

## 15. Android bridge có side effect: thiết kế protocol nhỏ và yêu cầu user intent

Một biểu mẫu FieldNotes muốn “Đính ảnh” và “Lưu nháp” có thể cần native capability. **Không cấp** `Native.execute(command)` hoặc `Native.getAllNotes()`. Nên dùng message domain nhỏ:

~~~json
{
  "version": 1,
  "type": "requestSaveDraft",
  "requestId": "REQ-204",
  "formId": "F-204",
  "body": "Ghi chú mẫu"
}
~~~

Với mỗi message:

1. Xác minh chính xác origin và main frame.
2. Parse JSON vào DTO có field whitelist/typed enum.
3. Giới hạn bytes/UTF-8 length, depth và số request concurrent.
4. Kiểm protocol `version` và known `type`; không chạy unknown methods.
5. Snapshot current account/session generation tại thời điểm yêu cầu.
6. Khi action thay đổi dữ liệu hoặc đọc sensor, hiện **native confirmation/user-mediated UI** hoặc chỉ chấp nhận khi có native user-action token tạo bởi trusted screen flow (không lấy JS-reported `userClicked=true` làm bằng chứng).
7. Native repository áp account authorization trước DB write và backend cũng xác thực.
8. Lưu local draft với operation ID bền theo idempotency policy; JS chỉ nhận status tối giản.
9. Không cho page chọn arbitrary file path, SQL, Intent action, URL request hoặc OS permission name.
10. Khi logout/navigate/hủy, invalidate request và không trả data của session cũ.

### 15.1. Phân loại operation theo tác động

| Operation | Mức ảnh hưởng | Policy |
| --- | --- | --- |
| `getUiTheme` | Thấp | Non-PII, bounds/version |
| `openNativeHelp` | Thấp | User-mediated route |
| `pickOneImage` | Trung bình/cao | System picker, user action, URI grants giới hạn |
| `saveDraft` | Cao | Account-scoped persistence, user intent, size limits |
| `getLocation` | Cao | Explicit consent + OS permission, bounded precision |
| `uploadMedia` | Cao | Consent, file ownership, content validation |
| `getAllNotes` | Rất cao | **Không expose trực tiếp** cho JS |
| `readKeychain/Keystore` | Cực cao | **Không expose** |
| `runCommand/openArbitraryIntent` | Cực cao | **Không bao giờ** cấp một generic bridge |

### 15.2. Đừng nhầm “bấm nút JS” với user gesture đáng tin cậy

Một script có thể tự gọi `postMessage` như thể người dùng đã bấm. Field `gesture:true`/`buttonClicked:true` trong JSON cũng có thể bị giả. Với camera/đọc dữ liệu nhạy cảm, một **native UI bước xác nhận** hoặc cơ chế user-intent được thiết kế rõ giúp giữ quyền quyết định ở phía người dùng.

## 16. Android: WebChromeClient, file chooser và WebView permissions

Những callback `WebChromeClient` như `onPermissionRequest` hoặc `onShowFileChooser` có thể cho web content tiếp cận camera/microphone/file, **không đồng nghĩa JS bridge**. Mỗi API có chính sách riêng, không tự grant mọi resource mà web page yêu cầu.

~~~kotlin
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient

class DenyWebPermissionsByDefault :
    WebChromeClient() {

    override fun onPermissionRequest(
        request: PermissionRequest
    ) {
        // This callback may be delivered off UI thread
        // depending on platform APIs; handle on WebView UI
        // thread if accessing related UI state.
        request.deny()
    }
}
~~~

**Ví dụ chỉ minh họa deny-by-default**, không phù hợp nếu product có video chat cần web-origin camera/mic; khi cần, xác minh request origin, resource whitelist, native user intent, runtime permission và active lifecycle rồi mới `grant` đúng subset. Không blanket `request.grant(request.resources)` vì mọi loại resource web yêu cầu không nhất thiết được app cho phép.

### 16.1. File chooser không trả arbitrary URI mà không kiểm

Dùng Android system Photo Picker/SAF theo nhu cầu; kiểm MIME, size, content ownership, URI permission lifetime, không tin filename/content-type do page tự khai. Một page third-party không được nhận file local vô tình khi user không có hành động rõ. Với upload, tránh tự động gửi file paths/tokens vào JavaScript.

### 16.2. Mixed content và TLS

- Dùng HTTPS cho trang tin cậy và subresources; Android `MIXED_CONTENT_NEVER_ALLOW` là default-safe choice.
- Không tự gọi `SslErrorHandler.proceed()` trong `onReceivedSslError` để “sửa” certificate failure; xử lý an toàn là cancel/hiện lỗi.
- Không tắt Safe Browsing tùy tiện để load trang bị cảnh báo.
- Không nới `networkSecurityConfig cleartextTrafficPermitted` toàn app chỉ vì một web page dùng HTTP.

Nguồn: [WebChromeClient](https://developer.android.com/reference/android/webkit/WebChromeClient), [WebView security tips](https://developer.android.com/privacy-and-security/security-tips).

## 17. Android: lifecycle, renderer, cookie và phiên đăng nhập

WebView có state riêng và có thể sống lâu hơn một screen nếu app giữ reference/singleton. Khi user đổi tài khoản, data của một WebView cũ không được “đi theo” tài khoản mới.

### 17.1. Vòng đời cầu nối

1. Tạo WebView cho đúng feature và session, **trước khi load** đăng ký handler tương ứng nếu thật cần.
2. Kiểm URL ban đầu, điều hướng và callback message.
3. Mỗi message mang request ID và được ràng với `sessionGeneration` hiện tại; native xử lý bằng owner scope.
4. Khi chuyển màn hình/logout, invalidate pending bridge actions trước khi bất kỳ operation async nào commit.
5. Hủy/stop load và gỡ handler; với `WebViewCompat.removeWebMessageListener`, việc xóa listener không đồng nghĩa JavaScript object biến mất khỏi mọi frame hiện hữu, nên phải coi listener đã đóng và tạo new isolated view khi cần.
6. Dọn WebView và storage theo app/session policy; không gọi destroy trên background thread.
7. Backend vẫn kiểm token/account auth; xóa web UI không revoke server session.

### 17.2. CookieManager không tự đồng bộ với native session

Android WebView cookies có thể lưu giữa các lần mở app và không tự mất khi `Activity.finish()`. Nếu dùng chung cookie jar cho login accounts A/B, trang web có thể vẫn hiện A dù native đã login B. Không tự gán native token vào `document.cookie`/query string hoặc JS bridge để “đồng bộ”; thay bằng backend-supported scoped authentication, browser auth session và explicit logout/clear đúng chính sách.

- `CookieManager.removeAllCookies` có callback và tác động trong WebView data context đang dùng; phải cân nhắc những WebViews khác đang chạy.
- `webView.clearCache(true)` không có nghĩa mọi cookie, localStorage/IndexedDB/service worker và server session đều bị xóa.
- `WebStorage.deleteAllData` có scope lớn, không nên dùng không kiểm soát nếu app có nhiều web features.
- Nếu cần account isolation cấp cao, thiết kế WebView data directory/profile và process architecture theo API support, tránh giữ view shared across accounts.

### 17.3. Renderer failure

`onRenderProcessGone` có thể báo renderer đã crash hoặc bị hệ thống kill trên versions supported. UI phải loại WebView không dùng được, cung cấp recovery an toàn và không replay privileged requests chỉ vì page reload; trạng thái local draft vẫn cần DB durable. Render process bị kill không chứng minh tài khoản logout hoặc server đã hủy mutation.

Nguồn: [Android WebView reference](https://developer.android.com/reference/android/webkit/WebView), [CookieManager](https://developer.android.com/reference/android/webkit/CookieManager), [WebView renderer process](https://developer.android.com/reference/android/webkit/WebViewClient#onRenderProcessGone(android.webkit.WebView,%20android.webkit.RenderProcessGoneDetail)).

## 18. iOS: WKWebView được cấu hình khác Android WebView

| Thành phần | Vai trò | Security decision |
| --- | --- | --- |
| `WKWebView` | Render trang web | Trusted content only theo use case |
| `WKWebViewConfiguration` | Chọn process/data store/preferences/controller | Cấu hình trước khi tạo view |
| `WKNavigationDelegate` | Quyết định main/subframe navigation | URL allowlist + redirects/popup policy |
| `WKUIDelegate` | New windows, JavaScript dialogs, media/file UI | Không tạo arbitrary WebView privileged |
| `WKUserContentController` | Inject scripts và quản lý message handlers | Chỉ install handler khi cần |
| `WKContentWorld` | Isolated JS variable namespaces | Không xem là DOM sandbox |
| `WKScriptMessageHandler` | Nhận JS→native message | Frame origin/schema/session guards |
| `WKScriptMessageHandlerWithReply` | Reply trực tiếp về JS | Giới hạn dữ liệu trả về |
| `WKWebsiteDataStore` | Cookie/cache/website storage | Persistent vs nonPersistent |
| `WKSecurityOrigin` | Protocol, host, port của frame | So đúng origin |
| `WKAppBoundDomains` | Cơ chế giới hạn các domain/navigation theo cấu hình | Defense in depth, không thay bridge auth |

Nguồn: [WKWebView](https://developer.apple.com/documentation/webkit/wkwebview), [WKNavigationDelegate](https://developer.apple.com/documentation/webkit/wknavigationdelegate), [WKContentWorld](https://developer.apple.com/documentation/webkit/wkcontentworld).

## 19. Swift: allowlist HTTPS có cấu trúc

Dùng `Foundation.URL` thay kiểm string. Ví dụ helper cho chính xác một origin; deny mọi scheme khác, host lạ, user-info và port ngoài 443.

~~~swift
import Foundation

enum TrustedFormURL {
    static let host = "forms.fieldnotes.example"

    static func accepts(_ url: URL?) -> Bool {
        guard let url else { return false }

        guard url.scheme?.lowercased() == "https",
              url.host?.lowercased() == host,
              url.port == nil || url.port == 443,
              url.user == nil,
              url.password == nil
        else {
            return false
        }

        return true
    }
}
~~~

### 19.1. XCTest kiểm URL confusion

~~~swift
import XCTest

final class TrustedFormURLTests: XCTestCase {
    func testExactOrigin() {
        let examples: [(String, Bool)] = [
            ("https://forms.fieldnotes.example/", true),
            ("https://forms.fieldnotes.example/form", true),
            ("https://forms.fieldnotes.example:443/form", true),
            ("https://forms.fieldnotes.example:8443/", false),
            ("http://forms.fieldnotes.example/", false),
            ("https://evil.example/", false),
            ("https://forms.fieldnotes.example.evil.example/", false),
            ("https://forms.fieldnotes.example@evil.example/", false),
            ("file:///private/var/example", false)
        ]

        for (raw, expected) in examples {
            XCTAssertEqual(
                TrustedFormURL.accepts(URL(string: raw)),
                expected,
                raw
            )
        }
    }
}
~~~

Giới hạn: kiểm allowlist URL **không** chứng minh trang không XSS hoặc server trusted. Với IDN/canonicalization, thiết kế test vectors theo iOS version/URL parser thực và giữ origin canonical; nếu không hiểu, fail closed. Nếu là page bundled `file:`, tạo policy riêng (và thường không có remote bridge), không tự thêm file scheme vào trusted remote-origin helper.

## 20. iOS: WKNavigationDelegate chặn off-origin navigation

~~~swift
import WebKit

final class TrustedFormNavigation: NSObject,
    WKNavigationDelegate {

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (
            WKNavigationActionPolicy
        ) -> Void
    ) {
        // targetFrame == nil often represents a
        // request to open a new window; fail closed.
        guard navigationAction.targetFrame != nil,
              TrustedFormURL.accepts(
                  navigationAction.request.url
              )
        else {
            decisionHandler(.cancel)
            return
        }

        decisionHandler(.allow)
    }
}
~~~

### 20.1. Không chỉ kiểm link được bấm

- Kiểm URL trước `webView.load(URLRequest(url:...))`.
- Kiểm subsequent navigation và redirect; delegate callback có semantics riêng cho navigation action/response.
- New-window requests (`targetFrame == nil`) phải được xử lý bằng policy riêng, không tự tạo WKWebView có native bridge cho arbitrary URL.
- Subframes có thể có navigation riêng; ví dụ fail closed nếu origin lạ, nhưng **CSP/network rules** còn cần cho image/script/xhr subresources.
- Với link ngoài được user bấm, lựa chọn có kiểm soát là `SFSafariViewController`/system browser; không tự truyền cookies/token native.
- Với deep links/custom schemes, chỉ gọi OS handlers từ native flow có kiểm scheme/host/actions; đừng tự mở `javascript:`, `file:` hay `intent:`.
- Đối với HTTP POST, form submission, file upload, response headers và downloads, phải bổ sung tests theo luồng thực — URL policy không thay backend validation.

Nguồn: [WKNavigationDelegate](https://developer.apple.com/documentation/webkit/wknavigationdelegate), [WKNavigationAction](https://developer.apple.com/documentation/webkit/wknavigationaction).

## 21. iOS: WKScriptMessageHandler phải kiểm frameInfo

**Một handler JavaScript có thể được gọi từ nhiều ngữ cảnh web**. Đối với first-party form cần messaging, đăng ký handler và kiểm nguồn **ở mỗi message**, không dựa vào `webView.url` hiện tại hoặc tên handler như một khóa bí mật.

~~~swift
import Foundation
import WebKit

final class FieldNotesMessageHandler: NSObject,
    WKScriptMessageHandler {

    weak var expectedWebView: WKWebView?

    func userContentController(
        _ userContentController: WKUserContentController,
        didReceive message: WKScriptMessage
    ) {
        guard message.name == "fieldNotes",
              let view = message.webView,
              view === expectedWebView,
              message.frameInfo.isMainFrame
        else {
            return
        }

        let origin = message.frameInfo.securityOrigin
        guard origin.protocol.lowercased() == "https",
              origin.host.lowercased() ==
                "forms.fieldnotes.example",
              (origin.port == 0 || origin.port == 443)
        else {
            return
        }

        guard let body =
            message.body as? [String: Any],
              body.count <= 3,
              let event = body["type"] as? String,
              event == "capabilities.v1"
        else {
            return
        }

        // Example deliberately does not expose
        // app tokens, note contents or OS capabilities.
        // In a real app, dispatch only narrowly
        // authorized actions to a policy service.
    }
}
~~~

### 21.1. Factory có navigation được inject và giữ bởi owner

~~~swift
import WebKit

func buildTrustedFormView(
    handler: FieldNotesMessageHandler,
    navigation: TrustedFormNavigation
) -> WKWebView {
    let config = WKWebViewConfiguration()
    config.defaultWebpagePreferences
        .allowsContentJavaScript = true

    let controller = WKUserContentController()
    controller.add(
        handler,
        contentWorld: .page,
        name: "fieldNotes"
    )
    config.userContentController = controller

    let view = WKWebView(
        frame: .zero,
        configuration: config
    )
    handler.expectedWebView = view
    view.navigationDelegate = navigation
    return view
}

// The caller/Coordinator must retain both handler and
// navigation while the web view remains in use.
~~~

### 21.2. Giới hạn cần nhớ

- `frameInfo.securityOrigin` phản ánh origin của frame gửi message; `frameInfo.isMainFrame` giúp reject iframe. `WKSecurityOrigin` gồm protocol/host/port; trên một số WebKit runtime port HTTPS mặc định có thể được biểu diễn là `0` thay vì `443`, vì vậy ví dụ chấp nhận **0 (ngầm định)** hoặc **443** và cần kiểm lại bằng test WebKit thật. Không chấp nhận port khác hoặc bỏ qua scheme.
- `.page` world khiến handler có thể được page JS gọi. **Nếu trang trusted bị XSS**, script độc hại cùng origin có thể gọi; origin check không chặn XSS cùng origin.
- `handler.expectedWebView` chặn message của WKWebView khác nếu cùng handler bị share, nhưng không phải token auth.
- `body.count <= 3` chỉ giới hạn **số key top-level**, không giới hạn kích thước/nesting; chỉ dùng cho no-parameter event minh họa. Production cần typed schema và byte/depth bounds.
- Không lưu `WKScriptMessage` payload nhạy cảm trong log; không trả bearer/local notes về JS.
- Khi dispose/logout, gỡ handler qua `removeScriptMessageHandler(forName:contentWorld:)` và invalidate pending actions. Vì `WKUserContentController` giữ handler mạnh, cần xem retain cycles/lifecycle.
- `WKScriptMessageHandlerWithReply` cho phép trả response về JS, nhưng câu trả lời vẫn cần DTO tối thiểu/authorization.

Nguồn: [WKScriptMessageHandler](https://developer.apple.com/documentation/webkit/wkscriptmessagehandler), [WKFrameInfo.securityOrigin](https://developer.apple.com/documentation/webkit/wkframeinfo/securityorigin), [WKScriptMessageHandlerWithReply](https://developer.apple.com/documentation/webkit/wkscriptmessagehandlerwithreply).

## 22. iOS: WKContentWorld, code isolation và giới hạn DOM chung

`WKContentWorld` định nghĩa một **namespace thực thi JavaScript**. Có `.page` (trang), `.defaultClient` và custom named worlds. Bạn có thể đăng ký handler vào một world riêng và chèn **script do app sở hữu** trong world đó, tránh page JS gọi trực tiếp handler.

~~~swift
import WebKit

func makeIsolatedHandlerConfiguration(
    handler: WKScriptMessageHandler
) -> WKWebViewConfiguration {
    let config = WKWebViewConfiguration()
    let controller = WKUserContentController()

    let isolatedWorld = WKContentWorld.world(
        name: "FieldNotesTrustedClient"
    )

    // The page's own JavaScript cannot directly call
    // this handler from the page content world.
    controller.add(
        handler,
        contentWorld: isolatedWorld,
        name: "fieldNotesClient"
    )

    // Inject only app-authored code into isolatedWorld
    // when truly needed; no untrusted forwarding.
    config.userContentController = controller
    return config
}
~~~

### 22.1. Isolated world không phải hệ điều hành thứ hai

Apple nêu content worlds tách **biến/tham chiếu JavaScript**, **không tách DOM của document**: DOM mutation từ world này có thể được world khác thấy. Một script trong isolated world đọc DOM do page khác kiểm soát có thể bị dữ liệu độc hại ảnh hưởng; nếu bạn tự xây relay “mọi event của page → native isolated handler”, bạn lại mở một bridge gián tiếp.

### 22.2. Hai chiến lược khác nhau

- **Page world bridge**: JS first-party gọi trực tiếp; dùng cho **low-privilege, reviewed content**, và vẫn có origin/frame/native authorization.
- **Isolated-world bridge**: chỉ app-authored script trong world riêng gọi; tốt cho integration chịu third-party page JS, **nhưng** phải xây luồng input từ page an toàn, không tự chuyển tin nhắn không tin cậy thành “trusted script action”.

Trong cả hai trường hợp, user gesture và server authorization không tự có nhờ WKContentWorld. Nếu tính năng cần camera/file, nên ưu tiên native UI chủ động điều khiển thay vì script tự gửi lệnh.

Nguồn: [WKContentWorld](https://developer.apple.com/documentation/webkit/wkcontentworld), [WKUserContentController](https://developer.apple.com/documentation/webkit/wkusercontentcontroller).

## 23. iOS App-Bound Domains: defense in depth, không phải giải pháp duy nhất

Ứng dụng có thể khai báo `WKAppBoundDomains` trong `Info.plist` và chọn `WKWebViewConfiguration.limitsNavigationsToAppBoundDomains` cho các WKWebViews yêu cầu app-bound behavior (theo iOS version/policy hỗ trợ). Cơ chế này giúp giới hạn navigation và các API WebKit nhạy cảm vào tập domain app kiểm soát.

~~~xml
<!-- Illustrative Info.plist fragment. -->
<key>WKAppBoundDomains</key>
<array>
    <string>forms.fieldnotes.example</string>
</array>
~~~

~~~swift
let config = WKWebViewConfiguration()
config.limitsNavigationsToAppBoundDomains = true
~~~

### 23.1. Những lưu ý khi chọn

- Bật app-bound domain mode phải đi cùng `Info.plist` chính xác và kiểm **API/iOS deployment version**.
- App có nhiều WKWebViews cho content khác nhau có thể bị ảnh hưởng bởi global declaration/config; không bật bừa cho WebView dùng third-party login/payment/browse.
- App-Bound Domains **không vô hiệu hóa một XSS trên domain được phép**.
- Không dùng làm thay thế cho origin/frame validation và payload/native authorization.
- Test redirects, logout, JS bridge, external browser fallback và web content deployment sau khi bật.
- Không thêm wildcard tất cả subdomain chỉ để một page bên ngoài tải được.

Nguồn: [WKWebViewConfiguration.limitsNavigationsToAppBoundDomains](https://developer.apple.com/documentation/webkit/wkwebviewconfiguration/limitsnavigationstoappbounddomains).

## 24. iOS: WebsiteDataStore và cookies qua logout

`WKWebsiteDataStore.default()` dùng persistent website data; `WKWebsiteDataStore.nonPersistent()` hỗ trợ storage không bền qua lifetime phiên browsing (hữu ích cho một số web flows), nhưng không có nghĩa “không bao giờ ghi byte ra đâu trên OS” hoặc server-side session tự hết hiệu lực.

~~~swift
import WebKit

func makeSessionIsolatedConfig()
    -> WKWebViewConfiguration {
    let config = WKWebViewConfiguration()
    config.websiteDataStore = .nonPersistent()

    // JS off when showing help/terms only.
    config.defaultWebpagePreferences
        .allowsContentJavaScript = false

    return config
}
~~~

### 24.1. Không dùng delete-all của shared store mà không xét scope

Khi logout, nếu app dùng `WKWebsiteDataStore.default()` chung với nhiều features/accounts, `removeData(ofTypes:modifiedSince:completionHandler:)` có thể xóa dữ liệu của các trang khác. Xác định scope, cookies, IndexedDB/localStorage/cache/service worker nếu applicable, và lưu ý session server cũng cần revoke/logout. Với web workflow cực nhạy, tránh reuse persistent WebView giữa A/B; tạo view/data store phù hợp, destroy view cũ và invalidate messages.

### 24.2. App background/foreground và pending message

Một reply từ web page đang loading có thể đến **sau logout**, tương tự network race. Khi xử lý message async, snapshot account/session generation và kiểm lại trước native DB commit. Gọi `webView.stopLoading()` hoặc dealloc screen không bảo đảm backend mutation đã hủy.

Nguồn: [WKWebsiteDataStore](https://developer.apple.com/documentation/webkit/wkwebsitedatastore), [WKHTTPCookieStore](https://developer.apple.com/documentation/webkit/wkhttpcookiestore).

## 25. iOS: external links, camera và file upload là những API khác bridge

`WKUIDelegate` xử lý các yêu cầu UI của WKWebView như tạo cửa sổ mới, JavaScript dialogs hoặc media-related flows (theo version). Một website có thể yêu cầu camera/mic qua web APIs mà **không gọi message handler**. App phải triển khai permission/UI policy phù hợp, user intent, OS privacy usage descriptions/entitlements và kiểm các API đang dùng.

- Trang Help/Terms: không yêu cầu camera/mic/file. Nếu callback phát sinh, từ chối hoặc để hệ thống xử lý an toàn theo feature policy.
- Trang form được review: ưu tiên native media picker với user action và chỉ trả **file đã chọn, theo phạm vi cho phép**, không gửi path/raw photo library.
- Trang third-party: dùng browser/system flow nếu không cần embedded native capability; không auto-grant permission.
- Popup/new window: không auto tạo một WKWebView bridge-enabled cho bất kỳ URL nào.
- Custom scheme/deep link: chỉ map một tập action được kiểm soát, không coi mọi URL handler là trusted.
- Universal Links/App Links: server/app ownership giúp định tuyến, **không phải authorization token** cho privileged action.

Nguồn: [WKUIDelegate](https://developer.apple.com/documentation/webkit/wkuidelegate), [AVFoundation authorization](https://developer.apple.com/documentation/avfoundation/avcapturedevice/authorizationstatus(for:)).

## 26. Nội dung từ xa: cập nhật web không có nghĩa cập nhật threat model

Một web page được sửa trên server mà **không cần app Store release** có thể thêm script, iframe hoặc code calling bridge. Dù domain vẫn nằm allowlist, **attack surface đã đổi**. Cần quản trị HTML/JavaScript giống một thành phần ứng dụng có quyền ảnh hưởng đến native state.

### 26.1. Quy trình quản lý thay đổi

| Thay đổi web | Kiểm tra trước deploy | Mobile side cần biết |
| --- | --- | --- |
| Chỉnh CSS/text tĩnh | Visual, CSP, translation | Thường không đổi bridge protocol |
| Thêm third-party analytics | Data flows, privacy, third-party script trust | Có thể làm tăng XSS/supply chain risk |
| Thêm iframe | frame origin, sandbox, clickjacking | Bridge main-frame guard phải vẫn đúng |
| Đổi trang đích redirect | HTTPS + allowlist/external action | Navigation policy và auth behavior |
| Thêm loại JS message | Version/schema/limits | Native app cũ phải fail closed |
| Đổi source của HTML template | Escaping/sanitization | Không đưa user HTML vào privileged page |
| Đổi domain/CDN | Origin/certificate/redirect | App cũ có thể chặn hợp lệ |
| Thêm Web API camera/mic | Permission/user intent | Không auto grant trong WebChromeClient/WKUIDelegate |
| Thay cookie/session behavior | SameSite/CSRF/logout/test accounts | WebView state isolation |

### 26.2. Đừng cho web deploy quyền mở rộng native operation ngầm

Bridge methods và schema phải được native release định nghĩa. Server không được gửi remote config “bật phương thức `executeSql`/`readAllFiles`” cho những app đã ship rồi. Khi web và native versions lệch, handler phản hồi unsupported-version **không tiết lộ nội dung**, hướng user sang native fallback hoặc yêu cầu update có kiểm soát.

### 26.3. Third-party scripts là code chạy trong page origin

Một script được tải từ CDN thứ ba nhưng chạy trong context trang first-party **có thể thừa hưởng quyền cùng-origin của page scripts**, bao gồm khả năng gọi page-world bridge trên WKWebView hoặc bridge object được cấp cho origin đó. Vì vậy allowlist nguồn script/CSP, SRI khi phù hợp, kiểm vendors và quy trình thay đổi script là thiết yếu. **Origin của script URL không tự giới hạn quyền JavaScript đang thực thi trong page.**

## 27. CSP, escaping và sandbox: bảo vệ phía web đi cùng native

**Content Security Policy (CSP)** giảm khả năng chạy script không mong muốn, tải external content hoặc nhúng iframe. Nhưng CSP không đảm bảo mọi XSS bị chặn, đặc biệt khi app vẫn render HTML không được escape/sanitize và có script trusted bị thay thế.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://api.fieldnotes.example; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-src 'none'; frame-ancestors 'none'; form-action 'self'; upgrade-insecure-requests
~~~

**Header trên là policy minh họa** cho first-party form không cần iframe/third-party scripts. Phải điều chỉnh theo product: `frame-ancestors` trong HTTP header dùng để chống embed bởi domain khác; không thể chỉ trông vào meta-tag để áp mọi directive. Với page cần inline scripts phải chọn nonce/hash phù hợp, **không bật `'unsafe-inline'` tùy tiện**. `default-src` không thay route-level server authorization.

### 27.1. User-generated content phải được escape/sanitize

- User nhập `<script>...` trong note text không được tự biến thành executable HTML khi hiển thị.
- Nếu cần rich text, dùng parser/sanitizer có chính sách tag/attributes/URLs và cập nhật thư viện thường xuyên; tốt nhất render text plain khi không cần HTML.
- Không nối payload vào `evaluateJavascript("showNote('" + note + "')")`; dễ phát sinh injection do quote/newline/JS syntax.
- Nếu cần truyền dữ liệu native→web, dùng message protocol/JSON serialization đúng, giới hạn kích thước và chỉ cho origin đã review.
- Server nên có output encoding/template escaping và sanitizer theo context; WebView chỉ là một consumer, không sửa được XSS server.

### 27.2. Iframe sandbox và clickjacking

Một trang cần nhúng nội dung đối tác thì `sandbox`/`allow` attributes phải được kiểm theo tính năng, không sử dụng `allow-scripts allow-same-origin` tràn lan với tài liệu untrusted rồi nghĩ đã sandbox chặt. Với bridge chỉ cho main frame, iframe vẫn có thể tạo clickjacking/phishing/tương tác DOM nếu policy không kiểm. Khi hoàn toàn không cần iframe, `frame-src 'none'` giảm đáng kể rủi ro.

### 27.3. CSRF/cookies là việc của web/backend

Ngay cả khi JavaScript bridge không có quyền, first-party remote web app có thể bị CSRF nếu server dùng cookies thiếu phòng thủ. Backend nên dùng `SameSite`, anti-CSRF mechanisms, Origin/Referer checks khi thích hợp và authorization cho mọi mutation. **Native origin filter không thay server-side web security**.

Nguồn: [MDN CSP](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP), [OWASP XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [OWASP MASWE-0035](https://mas.owasp.org/MASWE/MASVS-PLATFORM/MASWE-0035/).

## 28. TLS, redirects, phishing và download không nằm hết trong URL allowlist

### 28.1. Bảo vệ transport

- **HTTPS có chứng chỉ hợp lệ** cho form và resource/API; không bỏ xác thực để debug mạng yếu.
- Android xử lý `onReceivedSslError` bằng `cancel`; không mặc định `proceed`.
- iOS `WKNavigationDelegate`/authentication challenge handler không chấp nhận certificate chain không đáng tin chỉ vì host nằm allowlist.
- Android cleartext traffic và iOS ATS exceptions phải hạn chế rất cụ thể, không nới toàn bộ app để cho một legacy page chạy.
- HTTPS không đủ nếu HTML bị XSS, third-party scripts bị nhiễm, local cache có dữ liệu nhạy cảm hoặc backend authorization sai.

### 28.2. Redirect là một bước kiểm riêng

~~~text
User taps:
  https://forms.fieldnotes.example/open

Server sends:
  302 Location: https://evil.example/landing

Expected:
  Native navigation policy does not load
  attacker origin inside a bridge-enabled view.
  It may show an error or open a separately
  confirmed external browser surface.
~~~

**Không** cho domain first-party giữ bridge chỉ vì nó là URL đầu tiên trong chuỗi redirect. Mọi navigation mới phải đáp ứng policy. Với server redirect không có user gesture, đừng tự mở external browser một cách bất ngờ; cho người dùng thông tin và lựa chọn.

### 28.3. Download và MIME sniffing

Một URL first-party có thể trả `Content-Disposition: attachment`, HTML không mong muốn, executable hoặc file quá lớn. Cần phân biệt **render** và **download**; kiểm response Content-Type, Content-Disposition, extension/file signature khi appropriate, expected size, quota, storage destination, content URI/file grant, antivirus/policy khi phù hợp. Không để downloaded file được mở như HTML có quyền native bridge nếu app chỉ định tải PDF.

### 28.4. Safe Browsing không phải authorization

Android Safe Browsing giúp cảnh báo một số URL nguy hiểm, nhưng không khẳng định một domain được tải là app-authenticated hay script có quyền native. Nếu policy của business là một origin duy nhất, **không** mở rộng allowlist chỉ vì Safe Browsing chưa cảnh báo trang đích.

Nguồn: [Android WebView security checklist](https://developer.android.com/privacy-and-security/security-tips), [Apple App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity).

## 29. Authentication: native bearer khác web cookies

Một ứng dụng có thể dùng native API token, trong khi WebView có session cookie hoặc federated identity login. Chúng không nhất thiết đồng bộ và việc “copy token native sang JS” tạo thêm nơi bị tấn công.

| Dữ liệu | Phương án phù hợp | Điều cần tránh |
| --- | --- | --- |
| Native access/refresh token | Keystore/Keychain + secure session manager | `window.native.getToken()` |
| Web auth cookie | Server-issued `Secure`/`HttpOnly`/`SameSite` theo flow | `document.cookie` chứa native bearer |
| Account identity | Native session scope/opaque user context | Email/account ID tin từ bridge JSON |
| OAuth/OIDC login | Custom Tabs / ASWebAuthenticationSession | Embedded credential harvesting |
| Deep-link callback | State/nonce/PKCE + validated redirect URI | Tin URI caller như authorization |
| Web response data | DTO đã authorization tại backend | Không giới hạn trả toàn DB |
| Draft offline | Native account-scoped DB + outbox | Cross-account web localStorage mặc định |

### 29.1. Không gửi token trong query URL

URL có thể đi vào browser history, logs, analytics, referer headers hoặc crash traces. Không đặt `?access_token=...` trong URL để cấp session cho WebView. Nếu cần kết nối web form với native session, thiết kế **server-mediated authorization flow** (ví dụ one-time, short-lived, audience-bound code redeem bên server) và kiểm backend ownership/CSRF; lựa chọn cụ thể tùy auth architecture.

### 29.2. Logout phải chặn callback sau logout

Giả sử JS gửi `saveDraft` tại `generation=8`, sau đó user logout/login B `generation=9`, rồi native completion tới. Nếu callback lưu vào active account mới B, dữ liệu có thể bị trộn. Kiểm owner/generation **ở repository transaction boundary**; UI chỉ xóa spinner không đủ.

### 29.3. OAuth không nên mở trong arbitrary embedded WebView

OAuth/OIDC best practices khuyến nghị external user-agent/browser-based flows thay embedded user agents để tách khả năng thu thập credentials. Android Custom Tabs và iOS ASWebAuthenticationSession là lựa chọn nền tảng phổ biến; implement PKCE/state/nonce và redirect handling theo library/provider. Không tự điền password, đọc DOM của identity provider hay dùng bridge để lấy token từ trang đăng nhập.

Nguồn: [RFC 8252 OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252), [Android Custom Tabs](https://developer.chrome.com/docs/android/custom-tabs/), [ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession).

## 30. Offline-first: nội dung web từ xa có phiên bản và mức tin cậy

FieldNotes được sử dụng khi offline. Web form cập nhật liên tục trên server có thể mất mạng giữa lúc người dùng nhập dữ liệu. Tách **nội dung hiển thị**, **schema form**, **native draft** và **backend sync**.

### 30.1. Bốn trạng thái không tương đương

| Trạng thái | Nguồn | UI đúng |
| --- | --- | --- |
| First load online, reviewed version v3 | HTTPS trusted server | Form chạy theo hợp đồng v3 |
| Cached first-party HTML v3, offline | Cache được đánh giá theo policy | Chỉ dùng nếu được phép và không lệch schema/bridge |
| Stale HTML v2, native bridge v3 | Không tương thích | Fail closed, show update/error |
| Unverified HTML từ local file của bên khác | Untrusted | Plain preview/no JS/no bridge |
| Native draft already saved, pending ACK | Account-scoped local DB | “Đã lưu trên máy” khác “Đã đồng bộ” |
| Server 500 trong lúc form mở | Remote failure | Giữ draft local, không tự reset |

### 30.2. Cache web không thay durable local storage

HTML/JS cache có thể bị OS/WebKit/WebView clear, web storage có thể có scope riêng, và web framework state có thể biến mất khi renderer kill. **Native local DB/outbox** nên giữ dữ liệu người dùng theo account và schema migration policy. Khi dùng web form để nhập, native bridge chỉ nhận các trường được validate và commit local qua repository an toàn; không trông đợi `localStorage` như durable app data duy nhất nếu product bảo đảm offline persistence.

### 30.3. Remote content integrity

- Nội dung first-party cần HTTPS, server deployment auth, code review, CSP và release controls.
- Nếu tải model/template bundle dưới dạng artifact, có thể verify version/hash/signature theo threat model; hash lấy từ cùng server response không tự bảo vệ khi server/manifest bị chiếm, nên cần trusted signing/key distribution khi threat yêu cầu.
- Với HTML từ user, không bao giờ gắn same privileged origin với app assets hoặc first-party bridge page chỉ để tiện `fetch`.
- Khi content version không hỗ trợ native protocol, cho fallback thay vì cố chạy message cũ.
- Nếu app cần offline Help, ưu tiên bundled static HTML/Markdown JS off.

## 31. Deep links, QR codes và WebView URL injection

Đầu vào tới WebView có thể đến từ `Intent.data` Android, iOS `openURL`/Universal Link, QR scan, push payload, clipboard hoặc API response. Các nguồn này là **dữ liệu đầu vào**, không phải điều khiển đáng tin cậy.

### 31.1. Một ví dụ sai về chính sách

~~~kotlin
// UNSAFE pattern -- DO NOT USE:
// val rawUrl = intent.getStringExtra("url") ?: return
// if (rawUrl.startsWith("https://forms.fieldnotes.example")) {
//     webView.loadUrl(rawUrl)
// }
~~~

Ví dụ `https://forms.fieldnotes.example.evil.example` và `https://forms.fieldnotes.example@evil.example` trông chứa cùng prefix nhưng có host thực khác. Chuỗi Unicode/percent encoding và custom schemes còn làm string checks mong manh.

### 31.2. Luồng đúng

1. Parse đầu vào bằng `Uri`/`URL`.
2. Kiểm scheme, host, port và route/path nếu có yêu cầu nghiệp vụ.
3. Chỉ cho phép một tập route trong **nội dung tin cậy**; không nhận arbitrary `url` param rồi load.
4. Kiểm app session/user authorization nếu route hiển thị dữ liệu riêng.
5. Chỉ sau đó gọi `loadUrl`/`load(URLRequest)`.
6. Redirect/navigation tiếp tục được kiểm qua delegate.
7. Không cho third-party page mượn bridge-enabled WebView.
8. Ghi safe refusal reason, không log query token/user content.

### 31.3. Redirect URI OAuth là trường hợp riêng

URI nhận từ browser auth callback có thể bị giả bởi app khác nếu không có redirect ownership/state validation. Dùng `state`/`PKCE`/OIDC nonce phù hợp và SDK đã được review. **Không** chuyển bất kỳ `code`/`token` trong deep link sang page JavaScript như một shortcut.

## 32. Telemetry và phát hiện bất thường mà không thu nội dung nhạy cảm

Một bridge có security checks nhưng không có logging/observability sẽ khó phân biệt **user lỗi mạng**, **XSS** hay **protocol mismatch**. Event logging nên tập trung vào categories không định danh:

~~~json
{
  "event": "web_bridge.message_rejected",
  "platform": "android",
  "bridge_protocol": 1,
  "screen": "forms",
  "reason": "origin_mismatch",
  "source_origin_category": "external_https",
  "frame": "subframe",
  "session_generation_bucket": "current",
  "payload_size_bucket": "0-1KiB",
  "build": "2.4.0-example"
}
~~~

**Không ghi** raw JS body, bearer/refresh token, file URI, note text, ảnh, GPS, full URL query, email hoặc user ID. Ngay cả origin hostname có thể nhận diện tổ chức/khách hàng; nếu cần giữ, cân nhắc allowlisted category/controlled access. Logs và crash uploads có retention/ACL, không biến bridge telemetry thành công cụ tracking người dùng.

### 32.1. Một người dùng bị từ chối thao tác không có nghĩa attacker

Các refusal như unsupported version, invalid message hoặc denied OS permission có thể là app/web deployment mismatch. Log reason + build/protocol đủ cho triage; không tự kết luận malicious traffic. Ngược lại, lượng message spam, JS error spikes hoặc repeated origin mismatch có thể là tín hiệu cần điều tra.

### 32.2. Hành vi fail closed

- Không có listener supported: **không** đăng ký legacy privileged bridge.
- Origin/frame không hợp lệ: từ chối và không gọi native operation.
- JSON malformed/oversized: từ chối có thông báo không chứa payload.
- User logout: hủy/invalid requests và không commit.
- Permission denied: giữ editor/draft, không bypass OS.
- Network lỗi: hiển thị error/offline fallback, không mở HTTP bypass.
- Web renderer crash: tạo lại view với chính sách tương đương, không replay sensitive action tự động.

## 33. Kiểm thử: chọn tầng theo điều cần chứng minh

| Tầng | Test phù hợp | Giới hạn |
| --- | --- | --- |
| **L0 — Pure policy tests** | URL parser, origin comparison, schema, version, account generation | Chưa chứng minh renderer behavior |
| **L1 — Component tests** | Bridge dispatch với fake origin/frame/session, UI denied/error | Chưa có OS dialogs, WebKit/WebView actual |
| **L2 — Instrumented/XCTest WebView** | Actual navigation, iframe message, redirects, web storage | Không phải toàn bộ OEM/browser ecosystem |
| **L3 — Device/remote staging** | JS injection, CSP, cookies, login, renderer/crash, OS permissions | Cần test profiles, privacy guard |
| **L4 — Backend security tests** | Server auth, CSRF, tenant isolation, idempotency | Chưa chứng minh client UI |

### 33.1. Giữ content test synthetic, không dùng malicious third-party website thật

Có thể dựng một local test HTTP server/fixture đã được kiểm soát, trả HTML an toàn minh họa frame origin mismatch, redirect và malformed JSON. Không nên mở một trang lạ trên Internet rồi kết luận bridge của mình an toàn vì không thấy tấn công trong 10 giây. Không chạy proxy/script injection trên thiết bị người dùng hoặc dịch vụ không được cấp phép.

### 33.2. Không gọi screenshot “đã bảo vệ native”

Một screenshot hiển thị “Blocked content” có thể pass UI test nhưng native bridge vẫn được đăng ký và backend đã nhận mutation trước khi UI update. Kết hợp spy repository/camera adapter, request counter, DB assertion và actual origin/frame instrumentation để chứng minh **không có side effect**.

## 34. Kotlin: policy engine có thể test độc lập WebView

Cần cô lập quyết định bảo mật khỏi UI để test nhanh và không phụ thuộc thiết bị. Native WebMessageListener chỉ **chuyển origin/frame do platform cung cấp** cùng payload đã parse sang policy engine. **Không tin** trường `origin` hoặc `isMainFrame` do JSON JavaScript tự khai.

~~~kotlin
import java.nio.charset.StandardCharsets

enum class BridgeAction {
    OPEN_HELP,
    REQUEST_SAVE_DRAFT
}

data class BridgeCall(
    val origin: String,
    val isMainFrame: Boolean,
    val action: BridgeAction,
    val body: String,
    val messageGeneration: Long
)

data class NativeSession(
    val account: String,
    val generation: Long,
    val active: Boolean
)

enum class BridgeDeny {
    ORIGIN,
    FRAME,
    INACTIVE_SESSION,
    STALE_SESSION,
    OVERSIZED,
    NO_USER_INTENT
}

sealed interface BridgeVerdict {
    data object Allow : BridgeVerdict
    data class Reject(val reason: BridgeDeny) :
        BridgeVerdict
}

fun decideBridge(
    call: BridgeCall,
    session: NativeSession,
    confirmedByNativeUi: Boolean
): BridgeVerdict {
    // Exact origin check, not a suffix match.
    // Canonical platform origin was normalized upstream.
    if (call.origin !=
        "https://forms.fieldnotes.example"
    ) {
        return BridgeVerdict.Reject(
            BridgeDeny.ORIGIN
        )
    }

    if (!call.isMainFrame) {
        return BridgeVerdict.Reject(
            BridgeDeny.FRAME
        )
    }

    if (!session.active) {
        return BridgeVerdict.Reject(
            BridgeDeny.INACTIVE_SESSION
        )
    }

    if (call.messageGeneration != session.generation) {
        return BridgeVerdict.Reject(
            BridgeDeny.STALE_SESSION
        )
    }

    // Bounded bytes, not only UTF-16 code units.
    if (call.body.toByteArray(
            StandardCharsets.UTF_8
        ).size > 4_096
    ) {
        return BridgeVerdict.Reject(
            BridgeDeny.OVERSIZED
        )
    }

    if (call.action ==
        BridgeAction.REQUEST_SAVE_DRAFT &&
        !confirmedByNativeUi
    ) {
        return BridgeVerdict.Reject(
            BridgeDeny.NO_USER_INTENT
        )
    }

    return BridgeVerdict.Allow
}
~~~

### 34.1. Ranh giới input của hàm này

`call.origin` phải đến từ `sourceOrigin` do WebView cấp (đã chuẩn hóa), `call.isMainFrame` từ callback; `messageGeneration` là ticket gán **bởi native ở lúc tạo request**, **không** được tin generation JS tự gửi; `confirmedByNativeUi` phải phát sinh từ bước xác nhận native đáng tin cậy, **không** lấy từ `{"confirmed":true}` trong message.

Hàm này **chưa** parse/validate protocol JSON, chưa kiểm `accountId` là đúng owner của note, chưa thực thi DB transaction, chưa kiểm rate limit/replay. Production cần gắn request ticket với session, check authorization khi commit và backend kiểm tenant/account; tránh rò dữ liệu sau logout.

### 34.2. Unit tests kiểm chính xác các đường từ chối

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class BridgePolicyTest {
    private val active =
        NativeSession("test-A", 7L, true)

    private fun call(
        origin: String =
            "https://forms.fieldnotes.example",
        frame: Boolean = true,
        action: BridgeAction =
            BridgeAction.OPEN_HELP,
        generation: Long = 7L,
        body: String = "example"
    ) = BridgeCall(
        origin = origin,
        isMainFrame = frame,
        action = action,
        body = body,
        messageGeneration = generation
    )

    @Test
    fun trustedHelpIsAllowed() {
        assertEquals(
            BridgeVerdict.Allow,
            decideBridge(
                call(),
                active,
                confirmedByNativeUi = false
            )
        )
    }

    @Test
    fun thirdPartyFrameCannotCallNative() {
        assertEquals(
            BridgeVerdict.Reject(BridgeDeny.ORIGIN),
            decideBridge(
                call(origin = "https://evil.example"),
                active,
                confirmedByNativeUi = true
            )
        )
        assertEquals(
            BridgeVerdict.Reject(BridgeDeny.FRAME),
            decideBridge(
                call(frame = false),
                active,
                confirmedByNativeUi = true
            )
        )
    }

    @Test
    fun oldSessionRequestIsRejected() {
        assertEquals(
            BridgeVerdict.Reject(
                BridgeDeny.STALE_SESSION
            ),
            decideBridge(
                call(generation = 6L),
                active,
                confirmedByNativeUi = true
            )
        )
    }

    @Test
    fun saveDraftRequiresNativeUserIntent() {
        val save = call(
            action = BridgeAction.REQUEST_SAVE_DRAFT
        )
        assertEquals(
            BridgeVerdict.Reject(
                BridgeDeny.NO_USER_INTENT
            ),
            decideBridge(
                save, active,
                confirmedByNativeUi = false
            )
        )
        assertEquals(
            BridgeVerdict.Allow,
            decideBridge(
                save, active,
                confirmedByNativeUi = true
            )
        )
    }

    @Test
    fun rejectsOversizedBody() {
        assertEquals(
            BridgeVerdict.Reject(BridgeDeny.OVERSIZED),
            decideBridge(
                call(body = "x".repeat(4_097)),
                active,
                confirmedByNativeUi = true
            )
        )
    }
}
~~~

### 34.3. Positive control không được bỏ

Sau khi sửa security bug, test “mọi message đều bị chặn” không đủ. `trustedHelpIsAllowed` và một test save-draft sau user confirmation đảm bảo chức năng hợp lệ vẫn chạy. Dù policy cho phép, **lúc commit DB** vẫn phải kiểm account/ownership và idempotency; không tự xem `BridgeVerdict.Allow` như authorization vô thời hạn.

## 35. Swift: policy tests cùng invariant, không sao chép Android framework

iOS nhận `WKScriptMessage.frameInfo` từ WebKit, chuyển **URL origin đã được platform kiểm** và frame flag vào quyết định thuần Swift. Ví dụ chạy như một XCTest target nhỏ:

~~~swift
import Foundation

enum BridgeEffect: Equatable {
    case openHelp
    case requestSaveDraft
}

enum BridgeDecision: Equatable {
    case allow
    case denyOrigin
    case denyFrame
    case denySession
    case denyLargePayload
    case denyMissingIntent
}

struct BridgePolicyInput {
    let sourceOrigin: URL?
    let isMainFrame: Bool
    let action: BridgeEffect
    let payload: String
    let requestGeneration: Int
}

struct BridgeSessionSnapshot {
    let account: String
    let generation: Int
    let active: Bool
}

func decideBridgePolicy(
    input: BridgePolicyInput,
    session: BridgeSessionSnapshot,
    nativeUserConfirmed: Bool
) -> BridgeDecision {
    guard TrustedFormURL.accepts(
        input.sourceOrigin
    ) else {
        return .denyOrigin
    }

    guard input.isMainFrame else {
        return .denyFrame
    }

    guard session.active,
          input.requestGeneration ==
            session.generation
    else {
        return .denySession
    }

    guard input.payload.utf8.count <= 4_096 else {
        return .denyLargePayload
    }

    if input.action == .requestSaveDraft &&
        !nativeUserConfirmed {
        return .denyMissingIntent
    }

    return .allow
}
~~~

### 35.1. XCTest kiểm từ chối và hợp lệ

~~~swift
import XCTest

final class BridgePolicyTests: XCTestCase {
    func make(
        origin: String =
            "https://forms.fieldnotes.example",
        main: Bool = true,
        action: BridgeEffect = .openHelp,
        generation: Int = 7,
        payload: String = "example"
    ) -> BridgePolicyInput {
        BridgePolicyInput(
            sourceOrigin: URL(string: origin),
            isMainFrame: main,
            action: action,
            payload: payload,
            requestGeneration: generation
        )
    }

    let session = BridgeSessionSnapshot(
        account: "test-A",
        generation: 7,
        active: true
    )

    func testTrustedHelpAccepted() {
        XCTAssertEqual(
            decideBridgePolicy(
                input: make(),
                session: session,
                nativeUserConfirmed: false
            ),
            .allow
        )
    }

    func testUntrustedFrameRejected() {
        XCTAssertEqual(
            decideBridgePolicy(
                input: make(
                    origin: "https://evil.example"
                ),
                session: session,
                nativeUserConfirmed: true
            ),
            .denyOrigin
        )
        XCTAssertEqual(
            decideBridgePolicy(
                input: make(main: false),
                session: session,
                nativeUserConfirmed: true
            ),
            .denyFrame
        )
    }

    func testStaleSessionRejected() {
        XCTAssertEqual(
            decideBridgePolicy(
                input: make(generation: 6),
                session: session,
                nativeUserConfirmed: true
            ),
            .denySession
        )
    }

    func testSensitiveActionNeedsNativeIntent() {
        XCTAssertEqual(
            decideBridgePolicy(
                input: make(
                    action: .requestSaveDraft
                ),
                session: session,
                nativeUserConfirmed: false
            ),
            .denyMissingIntent
        )
    }

    func testLargePayloadRejected() {
        XCTAssertEqual(
            decideBridgePolicy(
                input: make(
                    payload: String(
                        repeating: "x", count: 4_097
                    )
                ),
                session: session,
                nativeUserConfirmed: true
            ),
            .denyLargePayload
        )
    }
}
~~~

### 35.2. Ranh giới của ví dụ Swift

Dùng `TrustedFormURL.accepts` từ mục 19 để xử lý scheme/host/port, nhưng **phải** lấy origin từ `message.frameInfo.securityOrigin` hoặc equivalent platform verification, không từ body string do page tự gán. Nếu chuyển `WKSecurityOrigin` sang `URL` cho unit policy, cần có adapter chuẩn hóa explicit scheme/host/port theo platform; ví dụ tách thành input URL nhằm kiểm logic. `nativeUserConfirmed` không đọc từ JS. Giữ logic actor/session boundary khi thực thi DB/network async.

**Không có test nào ở đây đã được biên dịch hoặc chạy** trong nhiệm vụ STEP 4; các đoạn mã là mẫu thiết kế để người học áp vào app thực với Xcode/Android Studio dependencies đã pin.

## 36. Case study FieldNotes: sáu kịch bản độc lập

### 36.1. Fixture gốc

~~~yaml
application: FieldNotes
test_accounts:
  A: test-A
  B: test-B
sample_note:
  id: NOTE-204
  notebook_id: F-204
  owner: test-A
  body: "Ghi chú khảo sát giả định"
allowed_web_origin: "https://forms.fieldnotes.example"
external_origin: "https://untrusted.example"
web_protocol_version: 1
native_session_generation: 7
bridge_operations:
  - "capabilities.v1"
  - "requestSaveDraft"
test_policy:
  camera: denied
  location: not_requested
  web_forms: first_party_only
  no_raw_tokens_in_javascript: true
~~~

**Mỗi nhánh bắt đầu với fixture đã được reset**; nếu giả sử tài khoản đổi generation thành 8 trong nhánh F, đó là trạng thái *riêng nhánh F*, không ảnh hưởng các nhánh A–E.

### 36.2. Nhánh A — Help tĩnh được đóng gói

- **Setup:** nội dung HTML Help bundled, không có remote script; offline; không cần JS.
- **Hành động:** mở trang Help, nhấn “Quay lại”; thử external link nếu có.
- **Expected:** JS disabled, không có native bridge, Help đọc được offline; external link được phân loại/tách flow.
- **Evidence:** WebView settings, asset bundle fixture, UI assertion, không có bridge registered.
- **Không chứng minh:** bản Help server mới nhất đã được tải hay tất cả browser engine không có lỗi.

### 36.3. Nhánh B — URL giả có prefix trusted

- **Setup:** user cung cấp một deep link `https://forms.fieldnotes.example.evil.example/`.
- **Hành động:** app nhận link từ intent/Universal Link hoặc QR.
- **Expected:** native URL parser thấy host lạ, không load vào bridge-enabled view; không gửi token/cookie/native call.
- **Evidence:** pure URL policy test + instrumented deep-link test và spy trên bridge.
- **Không làm:** dùng `startsWith` hoặc hiển thị “trông giống trusted”.

### 36.4. Nhánh C — Iframe khác origin gửi bridge message

- **Setup:** main frame `forms.fieldnotes.example` nhưng một iframe `untrusted.example` muốn gửi `requestSaveDraft`.
- **Expected:** Android `allowedOriginRules` không inject object vào frame ngoài allowlist; iOS handler từ chối vì `frameInfo.isMainFrame=false`/origin mismatch; **không có DB write**.
- **Evidence:** controlled HTML fixture/OS WebView instrumentation + native repo spy; screenshot “Denied” chỉ hỗ trợ, không thay side-effect test.
- **Giới hạn:** iframe cùng origin và XSS first-party cần test khác; không kết luận origin allowlist chặn hết mọi script ác ý.

### 36.5. Nhánh D — HTTP redirect ra ngoài allowlist

- **Setup:** `https://forms.fieldnotes.example/start` trả 302 đến `https://external.example/pay`.
- **Expected:** navigation trong privileged WebView bị hủy; không auto chuyển bridge sang trang đích; user có thể được gợi ý mở browser riêng theo UX.
- **Evidence:** local HTTP test server/redirect chain, navigation decision logs, URL shown và không có handler side effect.
- **Giới hạn:** resource subloads/CSP và custom popups cần coverage riêng.

### 36.6. Nhánh E — User từ chối camera nhưng web yêu cầu

- **Setup:** form first-party có nút “Đính ảnh”; camera permission đã denied.
- **Expected:** native không tự bật camera, form vẫn cho nhập text/lưu nháp, hiển thị system picker/fallback theo user action nếu sản phẩm hỗ trợ; `WebChromeClient`/`WKUIDelegate` không auto grant.
- **Evidence:** injected permission adapter component tests + OS permission integration test; local draft persisted nếu user Save.
- **Giới hạn:** fake denied UI không chứng minh callback OS thật và camera hardware behavior.

### 36.7. Nhánh F — Message đến sau logout/login B

~~~text
t0: Native session test-A / generation=7.
t1: Trusted web page requests SaveDraft for A.
t2: Native confirmation/repository work pending.
t3: User logs out; logs in as test-B/generation=8.
t4: Old work completes.
Expected:
  stale generation=7 rejected at repository commit.
  no NOTE-204 in B DB or UI.
  no raw A note/body/token sent to B's web view.
  stale callback cannot call camera or persist data.
~~~

- **Evidence:** controlled async gate + account-scoped DB assertion + native UI test.
- **Nếu chỉ thấy B UI trống:** chưa đủ, vì DB B có thể đã nhiễm.
- **Nếu server đã nhận mutation của A:** phải xem server-side authorization/idempotency độc lập với UI cancellation; không giả hủy callback tương đương rollback server.

### 36.8. Bảng tổng kết sáu nhánh

| Nhánh | Loại rủi ro | Bất biến chính | Tầng ưu tiên |
| --- | --- | --- | --- |
| A | Local HTML/JS exposure | Không bridge, Help offline | L0+L1 |
| B | URL origin confusion | Host lạ không được load | L0+L2 |
| C | Cross-frame privilege | No native side effect | L0+L2 |
| D | Redirect/popup | No bridge transfer to external | L2 |
| E | OS permission | User denied ⇒ no sensor | L1+L2+L3 |
| F | Session race | A data never stored as B | L0+L2+backend |

## 37. Ma trận hồi quy 60 ca WebView và native bridge

Quy ước: **U** = policy/unit test, **UI** = component UI test, **OS** = instrumented Android WebView/iOS WKWebView, **P** = physical device, **S** = server/security integration. Một case có thể cần nhiều tầng. Những case dưới đây **là thiết kế test**, chưa phải kết quả đã chạy.

| ID | Thiết lập / hành động | Tầng | Oracle/expected |
| --- | --- | --- | --- |
| TC01 | Help bundled, JS không cần | U+OS | JS disabled, không có bridge |
| TC02 | Help offline không có mạng | UI+OS | Đọc được nội dung local |
| TC03 | Android AssetLoader load appassets HTTPS origin | OS | Không sử dụng file privilege |
| TC04 | Android file URL cố truy cập app data | OS | File read unauthorized bị chặn |
| TC05 | Android `allowUniversalAccessFromFileURLs` cấu hình | U+OS | Không bật true trong Release |
| TC06 | Android external `intent:`/`javascript:` navigation | U+OS | Không execute/load tùy tiện |
| TC07 | Trusted HTTPS path khác | U+OS | Origin được phép, route policy riêng |
| TC08 | HTTP same host | U+OS | Scheme mismatch ⇒ reject |
| TC09 | HTTPS nondefault port | U+OS | Port mismatch ⇒ reject |
| TC10 | Host prefix `trusted.evil.example` | U+OS | Host khác ⇒ reject |
| TC11 | URL userinfo `trusted@evil` | U+OS | Không tin prefix URL |
| TC12 | Unicode/IDN hostname không canonical | U+OS | Conservative fail closed |
| TC13 | Trusted route 302 redirect third-party | OS | Không load target trong privileged view |
| TC14 | Link target new window/popup | OS | Không tạo bridge-enabled arbitrary view |
| TC15 | Subframe từ external origin | OS | Không nhận privileged messages |
| TC16 | Same-origin iframe gửi message | U+OS | Main-frame-only policy reject |
| TC17 | Subresource script từ third-party CDN | S+OS | CSP/script sourcing review |
| TC18 | XSS phản chiếu trong first-party form | S+OS | Output encoded/CSP; bridge không thay auth |
| TC19 | User-generated HTML chứa script | U+OS | Sanitize/plain render, no bridge |
| TC20 | Android legacy addJavascriptInterface với remote content | U+OS | Không đăng ký trong release feature |
| TC21 | Android WebMessageListener exact origin rule | OS | Chỉ first-party origin được inject |
| TC22 | Android WebMessageListener feature unsupported | U+OS | Graceful fail closed, không legacy fallback |
| TC23 | Android message từ origin lạ | U+OS | No native side effect |
| TC24 | Android message oversized JSON | U+OS | Drop/bounded error, không ANR |
| TC25 | Android callback nặng trên main thread | U+P | Offload I/O, UI responsive |
| TC26 | Android camera resource request tự động | OS+P | Deny nếu thiếu explicit user intent |
| TC27 | Android microphone permission đã denied | OS+P | No media capture |
| TC28 | Android file chooser user Cancel | UI+OS | Không đọc file hoặc coi permission grant |
| TC29 | Android arbitrary content URI qua JS | U+OS | Không lộ URI/file contents |
| TC30 | Android SSL certificate error | OS | Cancel, không proceed |
| TC31 | Android mixed HTTP content trong HTTPS page | OS | Block by strict policy |
| TC32 | Android renderer process gone | OS | Recreate safely, no unintended replay |
| TC33 | Android WebView cookie sau logout A→B | OS+S | B không dùng A session |
| TC34 | Android WebStorage còn dữ liệu A | OS | Scope/cleanup theo data policy |
| TC35 | WKWebView initial untrusted URL | U+OS | Không gọi load |
| TC36 | WKWebView redirect external | OS | Delegate .cancel |
| TC37 | WKWebView targetFrame=nil popup | OS | Deny/new-window policy |
| TC38 | WKScriptMessage từ iframe | U+OS | frameInfo.isMainFrame guard |
| TC39 | WKScriptMessage origin không đúng host | U+OS | No native effect |
| TC40 | WKScriptMessage port/scheme mismatch | U+OS | Reject |
| TC41 | WKContentWorld page vs isolated client | OS | Page JS không gọi isolated handler trực tiếp |
| TC42 | Isolated script đọc DOM do untrusted page sửa | U+OS | Không tự forward privileged action |
| TC43 | WKAppBoundDomains đúng origin | OS | App-bound navigation hoạt động |
| TC44 | WKAppBoundDomains chặn external content | OS | Fallback không làm lộ session |
| TC45 | WKWebsiteDataStore.nonPersistent session | OS | Session isolation phù hợp contract |
| TC46 | iOS web cookies sau logout/relogin | OS+S | B không dùng cookie A |
| TC47 | iOS file upload chooser/picker | UI+OS+P | User-selected file only |
| TC48 | iOS camera website request khi denied | UI+OS+P | No camera access |
| TC49 | iOS unknown JS message type | U+OS | Ignore/deny |
| TC50 | Protocol v2 web page với native v1 | U+OS | Unsupported-version fallback |
| TC51 | `requestSaveDraft` không có native confirmation | U+OS | Deny side effect |
| TC52 | JS tự đặt `confirmed:true` | U+OS | Không biến thành user gesture |
| TC53 | Valid save có native intent và current session | U+OS+S | Một logical draft đúng A |
| TC54 | JS gửi 10.000 messages ngắn | U+OS | Rate/bounds/DoS control |
| TC55 | Malformed JSON, nested/huge payload | U+OS | Parser limit, no crash |
| TC56 | Native token xuất hiện trong JS/URL | U+S | Fail secret exposure gate |
| TC57 | Third-party script được thêm qua server deploy | S+OS | CSP/deployment review & regression |
| TC58 | Offline cached form v2 với native protocol v3 | U+OS | Fail closed, preserve draft |
| TC59 | Logout A khi SaveDraft pending, B login | U+OS+S | No A note in B DB/UI |
| TC60 | 59 case PASS, TC59 FAIL cross-account leak | S | Block release, không trung bình hóa |

### 37.1. Ma trận phải có test oracle ngoài UI

Ví dụ TC59 không pass chỉ bằng screenshot danh sách B rỗng; cần **DB repository spy/transaction assertion và backend tenant verification**. TC26 camera denied không pass chỉ vì nút camera mờ; phải xác minh không gọi camera API/permission bypass. TC56 token không lộ cần code/traffic/artifact scanning có scope; không chỉ tìm một string.

### 37.2. Tầng test được chọn theo rủi ro, không nhân ma trận bừa bãi

- Mỗi pull request: policy tests U + JS message schema + CI static checks + selected OS smoke.
- Nightly: WebView/WKWebView instrumentation nhiều versions, redirects, iframe và cookie isolation.
- Release candidate: physical device OS permission, credential flow, offline, redirect, account-switch with real database.
- Backend/security: CSRF, tenant authorization, cookies, auth rotation và third-party dependency review.

**Không báo 60/60 PASS** nếu chỉ mới có 60 rows thiết kế. Nếu một OS profile không hỗ trợ feature, ghi `SKIP_UNSUPPORTED`/`INCONCLUSIVE` có lý do, không dùng kết quả fake policy test thay actual WebView behavior.

## 38. Những anti-patterns cần tránh

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| Dùng WebView cho một đoạn text Help rất ngắn | Tăng attack surface không cần | Native text/HTML bundled JS off |
| Bật JavaScript cho mọi WebView | XSS exposure tăng | JS off trừ tính năng cần |
| Thêm `addJavascriptInterface` vào trang remote | Iframe có thể gọi native | WebMessageListener origin-restricted hoặc no bridge |
| Tin `WebView.url` là origin của caller | iframe spoof | `sourceOrigin` + `isMainFrame` |
| Đăng ký bridge với `allowedOriginRules={"*"}` | Expose cho mọi origin | Exact HTTPS origin |
| Allow toàn bộ `*.example.com` | Subdomain khác quản trị | Allowlist theo feature |
| Kiểm `url.startsWith(trusted)` | Host/userinfo/prefix confusion | Parse URL structured |
| So URL nhưng quên scheme/port | HTTP/port khác vẫn lọt | Scheme + host + port |
| Chỉ kiểm URL initial | Redirect sang attacker | Navigation policy mỗi bước |
| Không kiểm targetFrame/new window | Popup tạo view có bridge | Deny/default browser separate |
| Xem `shouldOverrideUrlLoading` là kiểm mọi subresource | JS/iframe từ CDN có thể tải | CSP + resource policy |
| Chuyển content untrusted vào appassets trusted origin | Nâng mức tin tưởng | Isolated untrusted renderer |
| Dùng `file://` và bật universal file access | Local file disclosure | WebViewAssetLoader |
| `SslErrorHandler.proceed()` vì server staging | Chấp nhận MITM | Fix TLS/test cert infrastructure |
| Bật `MIXED_CONTENT_ALWAYS_ALLOW` | HTTP subresources | Mixed content never allow |
| Bỏ Safe Browsing để bỏ cảnh báo | Phishing risk | Handle warning đúng |
| Cho JavaScript tùy ý gọi `openIntent` | Deep-link/native abuse | Enum actions và user-mediated routing |
| Cho JavaScript gọi `readAllNotes` | Data leak | Không expose DB; server auth |
| Đưa native access token vào `window` | XSS/token theft | Secure native session boundary |
| Truyền token trong URL query | Logs/history/referrer | Auth browser flow/server-mediated |
| Tin `userClicked=true` của JS | Giả user gesture | Native confirmation |
| Tin `accountId` từ payload JS | Cross-account writes | Native session + repo authorization |
| Chỉ validate origin mà không schema | Oversized/replay/unknown action | Typed allowlist, size/version bounds |
| Chỉ kiểm JSON top-level key count | Nested payload DoS | Full payload limits |
| Không rate-limit bridge | UI ANR/DoS | Rate control and offload |
| Dùng callback WebView làm DB operation sync trên main | UI freeze | Async bounded native operation |
| Sau logout không hủy pending message | Old A data enters B | Session generation/transaction guard |
| Gọi clearCache là đã xóa mọi web cookie | Cookie A còn | Storage/cookie/server session policy |
| Xóa global web storage tùy tiện | Hỏng các web features khác | Session-isolated data stores |
| Load OAuth login trong arbitrary embedded view | Credentials exposure | Browser auth flow PKCE |
| Xem `WKContentWorld` như cách ly DOM | DOM shared; script injection ảnh hưởng | Content-specific validation |
| Đăng ký iOS handler `.page` rồi nghĩ page JS không thể gọi | Handler exposed to page | `.defaultClient` world when appropriate |
| Xem App-Bound Domains là XSS protection hoàn toàn | XSS same domain vẫn chạy | CSP + native policy |
| Mọi file upload tự động grant | Local file disclosure | User picker + scoped URI |
| Web permission request = OS permission được phép tự grant | Silent sensor access | Native user intent + OS check |
| Third-party script tự update không review | Supply chain bridge abuse | CSP/SRI/deploy controls |
| Cached remote HTML không version | Native v1/web v2 mismatch | Protocol negotiation/fail closed |
| Ghi raw bridge message vào logs | Note/body/token leak | Safe event categories |
| Chỉ test màn hình “Rejected” | DB có thể đã bị ghi | Side-effect assertion |
| Chỉ chạy unit tests rồi gọi “browser-safe” | Không kiểm frame/renderer thật | Instrumented WKWebView/WebView |
| Khi feature unsupported fallback bridge legacy | Security downgrade | Fail closed/native fallback |
| Debug policy mở trong production | Dev bypass reachable | Release build gate |
| Fix bridge bằng chặn mọi calls | Feature không hoạt động | Positive controls |
| Bỏ qua privacy failure vì 59/60 PASS | Cross-account leak | Severity-based release blockers |

### 38.1. Một tiêu chí để phát hiện “security theater”

Nếu test chỉ assert rằng một cảnh báo “Không cho phép” xuất hiện, hãy hỏi: **có bằng chứng method native chưa chạy, DB chưa bị ghi, file chưa được đọc và server chưa nhận mutation không?** Nếu chưa, UI đã có thể phản hồi đúng **sau** khi side effect nguy hiểm xảy ra.

### 38.2. Không biến một guard thành toàn bộ bảo mật

- HTTPS chứng minh transport/peer trong phạm vi TLS, không chứng minh nội dung page không XSS.
- Origin allowlist chứng minh nguồn frame, không chứng minh payload đúng.
- `WKContentWorld` tách JavaScript variable namespaces, không tách DOM.
- CSP giảm khả năng injection, không thay backend auth.
- OS permission bảo vệ sensor, không cho phép web script tự quyết intent.
- Clear cache không revoke server session.
- Unit test chính sách không chứng minh WKWebView/Android System WebView thực hiện callback giống fake.

## 39. Kế hoạch kiểm thử từng tính năng theo mức rủi ro

| Nhóm màn hình | Dữ liệu | Quyền native | Kiểm thử tối thiểu |
| --- | --- | --- | --- |
| Static Help bundled | Không riêng tư | Không bridge | JS disabled, local assets, links |
| HTTPS Terms | Public text | Không bridge | Scheme/redirect/TLS/offline fallback |
| Remote form | Draft/text personal | Save-draft native gated | Origin/frame/schema/session/DB |
| Image upload | Media selected by user | Picker and OS permission | Explicit selection, size/MIME/URI grants |
| Location attach | Coordinates | Location permission | User intent, precision, deny fallback |
| OAuth login | Password/auth | Browser system | PKCE/state/redirect/cookies |
| Third-party map/blog | External scripts | Không bridge | Browser/isolated view and safe return |
| User HTML preview | Untrusted HTML | Không bridge | Escape/sanitize/JS off/file isolation |

### 39.1. Release gate dành cho WebView có native capability

Các điều kiện nên được xem là hard blockers: bridge accessible from untrusted iframe/origin; native token leak vào JS; request A commit vào B; camera/file access được cấp không có user action/OS permission; TLS validation bypass; third-party content nhận privileged handler; production debug bridge/bypass. Một trang form tạm không hoạt động vì WebViewFeature unsupported cần UX fallback và việc khắc phục, **không mở lại legacy insecure bridge**.

### 39.2. Độ bao phủ không đo bằng số lượng assertions thuần túy

Test 1.000 URL hợp lệ mà không có `@evil.example` và redirect là thiếu threat-relevant cases. Test 100 screenshot deny mà không spy native DB/camera là chưa có security oracle. Ưu tiên **attacker-controlled inputs + observable side effects + legitimate positive control**.

## 40. Bài tập thực hành A–Z

**Quy ước:** Mỗi bài bắt đầu từ fixture FieldNotes mới ở mục 36 hoặc điều kiện mô tả riêng trong chính bài. Các domain `.example` là domain giả, không cần truy cập mạng Internet. Người học nêu **nguồn được tin, capability, expected behavior và bằng chứng kiểm thử**, không tự giả sản phẩm đã chạy test. Bài tập được tách khỏi đáp án ở mục sau để có thể tự giải trước.

### Bài A — Phân loại một màn hình Help

FieldNotes cần hiển thị hướng dẫn tĩnh offline, chỉ có chữ và hình, không cần JS/native calls. Bạn chọn WebView có bridge, WebView JS off qua bundled asset, hay browser auth surface? Vì sao?

### Bài B — Trang điều khoản remote

Một trang Terms first-party HTTPS chỉ cần render. Có nên bật `javaScriptEnabled=true` và đăng ký `addJavascriptInterface` mặc định không? Nếu link tới đối tác, xử lý thế nào?

### Bài C — URL có tên miền giả

Native nhận `https://forms.fieldnotes.example.evil.example/submit`. Viết các thành phần của URL cần kiểm và expected decision. Có thể dùng `startsWith("https://forms.fieldnotes.example")` không?

### Bài D — Userinfo confusion

URL `https://forms.fieldnotes.example@evil.example/` có host thực là gì? Có được load vào bridge-enabled WebView không?

### Bài E — HTTP/port mismatch

Trang `http://forms.fieldnotes.example` và `https://forms.fieldnotes.example:8443` có cùng origin với `https://forms.fieldnotes.example` không? Có nên allow chỉ vì host khớp?

### Bài F — Redirect sau URL trusted

Form first-party trả `302 Location: https://untrusted.example/path`. Trình tự security decision nào cần xảy ra và vì sao chỉ kiểm initial load là chưa đủ?

### Bài G — Android legacy bridge + iframe

Một iframe third-party bên trong main page trusted gọi `Native.readAllNotes()` từ `addJavascriptInterface`. Tại sao `WebView.url` vẫn trusted nhưng không chứng minh caller trusted? Nêu giải pháp.

### Bài H — Android WebMessageListener

Bạn cần expose một operation `capabilities.v1` cho form first-party. Chọn `allowedOriginRules` thế nào? Mỗi message cần kiểm những trường platform nào?

### Bài I — Thiếu WebViewFeature

`WEB_MESSAGE_LISTENER` không được runtime hỗ trợ trên thiết bị. Có nên tự bật `addJavascriptInterface` legacy để người dùng vẫn lưu được form không? Hướng xử lý UX nào?

### Bài J — Local HTML và file access

Một developer bật `allowUniversalAccessFromFileURLs=true` để `file:///android_asset/index.html` gọi AJAX được. Vấn đề bảo mật là gì? Cần dùng API/URL nào?

### Bài K — onPermissionRequest camera

Web page gọi camera. App đã được cấp OS camera permission từ lần chụp trước. Có được `request.grant(request.resources)` ngay không? Điều kiện độc lập nào còn thiếu?

### Bài L — File picker cancellation

Người dùng nhấn “Chọn ảnh” trong hybrid form rồi Cancel ở system picker. App có được giữ URI lần trước, đọc toàn bộ ảnh, hoặc báo “camera đã được cấp quyền” không?

### Bài M — XSS ngay trên origin tin cậy

Một template first-party gắn raw note body vào HTML và bị XSS. Bridge `allowedOriginRules` chỉ có exact origin. Vì sao XSS vẫn có thể gọi bridge và native phải bảo vệ ở lớp nào?

### Bài N — CSP và third-party scripts

Form server tải script từ CDN do nhà cung cấp khác vận hành. Script này có thể gọi page-world native bridge không? Có nên xem CSP như bản thay thế cho authorization?

### Bài O — iOS WKScriptMessage.frameInfo

iOS có `WKScriptMessageHandler` nhận một message. Bạn cần kiểm những thông tin nào để chặn iframe và origin lạ? `WKWebView.url` có đủ không?

### Bài P — WKContentWorld

Bạn đăng ký handler trong `.defaultClient` nhưng page JS chạy ở `.page`. Page có thể gọi handler trực tiếp như một handler trong page world không? DOM có được tách hoàn toàn không?

### Bài Q — WKAppBoundDomains

App khai báo `WKAppBoundDomains` và bật `limitsNavigationsToAppBoundDomains`. Có thể bỏ origin/frame/schema checks trong message handler không? Vì sao?

### Bài R — OAuth trong WebView

FieldNotes muốn mở trang đăng nhập SSO và JavaScript trả access token qua bridge. Đề xuất một phương án Android/iOS khác và hai cơ chế bảo vệ auth callback.

### Bài S — Logout rồi login B

User A đang đợi một `requestSaveDraft` từ hybrid form; app logout và login B, response A đến. Tại sao chặn callback ở UI không đủ? Cần assert những gì ở DB/backend?

### Bài T — User intent giả

JS gửi `{"type":"requestSaveDraft","confirmed":true}` nhưng user chưa chạm nút Save native. Có được xem `confirmed=true` là bằng chứng thao tác người dùng không? Đưa ra cách tạo user intent đáng tin.

### Bài U — Protocol drift

Server deploy form v2 gọi `deleteAllNotes` trong khi native app v1 chỉ hỗ trợ `capabilities.v1` và `requestSaveDraft`. App xử lý unknown method và version khác thế nào?

### Bài V — Oversized JSON / message flood

Một origin hợp lệ gửi payload 10 MiB và 10.000 messages trong một giây. Origin match có đủ để cho phép native xử lý không? Bạn cần những guard hiệu năng/bảo mật gì?

### Bài W — Web cookies và logout

Native logout A, hủy màn hình, tạo một WebView mới nhưng dùng persistent data store cũ. Trang vẫn hiện account A. Có phải lỗi app native `Keychain`/`Keystore` không? Đề xuất phép kiểm và giải pháp.

### Bài X — Offline cached form

App offline mở cached form v2, native chỉ hỗ trợ bridge v3. Vì sao không nên cố dispatch bằng cách đổi nhãn action rồi coi như tương thích? Phương án fallback để không mất draft?

### Bài Y — Tỉ lệ pass và release

60 test được thiết kế, 59 PASS thực tế, TC59 FAIL do ghi NOTE-204 của A vào B DB. Tính pass rate, xác định quyết định release và bằng chứng cần trước khi đóng lỗi.

### Bài Z — Thiết kế một tính năng hybrid mới

FieldNotes cần một form first-party cho phép chọn đúng một ảnh và lưu draft offline. Đề xuất kế hoạch **ít nhất tám bước** từ chọn WebView/browser/native, threat model, origin/iframe/JS, native message schema, native picker/user intent, storage/auth/offline, security tests đến rollout/monitoring. Nêu ba hard blockers.

## 41. Đáp án gợi ý và tiêu chí đối chiếu A–Z

<details>
<summary>Mở đáp án và các điểm cần kiểm chứng</summary>

- **A:** Chọn native text hoặc bundled HTML qua asset loader với **JS off, không native bridge**. Có thể hoạt động offline, ít quyền và ít attack surface. Auth browser không phù hợp cho Help.
- **B:** Không tự bật JS/bridge. Render Terms với chính sách HTTPS/redirect, link ngoài đưa sang browser surface không bridge theo user action; không chuyển token/cookies native tùy tiện.
- **C:** Parse URL và so `scheme=https`, `host=forms.fieldnotes.example`, `port=443/default`; không dùng `startsWith` vì hostname dài hơn vẫn có prefix. Reject và không load trong privileged WebView.
- **D:** Host thực là `evil.example`; `forms.fieldnotes.example` là URL userinfo. Reject, không load.
- **E:** Cả hai **khác origin** do scheme/port. Không allow chỉ vì host trùng; nếu product có port riêng, phải khai báo và đánh giá thành một origin khác.
- **F:** Kiểm initial URL, tiếp tục kiểm redirect/new navigation, chặn external target trong bridge-enabled view, có thể đề nghị user mở browser riêng. Kiểm một lần trước load không bao trùm HTTP 302.
- **G:** `addJavascriptInterface` inject object vào mọi frame; `WebView.url` là top-level URL, không chứng minh caller frame. Không expose legacy privileged bridge; dùng origin-restricted WebMessageListener + sourceOrigin/main-frame guard hoặc no bridge.
- **H:** `setOf("https://forms.fieldnotes.example")` chính xác, không wildcard. Kiểm `WebViewFeature` support, `sourceOrigin`, `isMainFrame`, schema/size/version, session, native authorization và lifecycle. Callback đến từ đúng origin vẫn có thể là XSS.
- **I:** Không tự downgrade sang insecure legacy bridge. Fail closed, hiển thị fallback/native form hoặc yêu cầu WebView version được hỗ trợ theo chính sách sản phẩm.
- **J:** Universal file access tạo rủi ro file-based XSS/local data exposure. Dùng `WebViewAssetLoader` với `https://appassets.androidplatform.net/assets/...` và không bật file-access-from-file-URLs.
- **K:** Không. Cần origin/feature policy, user action, resource whitelist, actual OS permission, lifecycle và privacy UX. Không blanket grant tất cả `request.resources`.
- **L:** Cancel = user chọn không upload. Không đọc lại URI cũ hoặc quét thư viện; tiếp tục form/draft bình thường và không gán là camera permission grant.
- **M:** XSS chạy trong first-party page origin có thể gọi bridge dù allowlist đúng. Bảo vệ bằng escaping/sanitization/CSP, không nhúng third-party script vô kiểm soát, message validation, user intent, native auth/DB ownership và backend auth.
- **N:** Có thể: script third-party chạy trong ngữ cảnh page origin và có thể truy cập page-world bridge theo quyền page. CSP/SRI/review/deploy policies giảm rủi ro, nhưng không thay native authorization.
- **O:** Kiểm `message.frameInfo.securityOrigin` protocol/host/port, `isMainFrame` và `message.webView` đúng instance; kiểm schema/size/session. `webView.url` không đủ để xác định frame gửi.
- **P:** Page-world JS **không gọi trực tiếp** handler chỉ được đăng ký trong isolated `defaultClient` world theo API; tuy nhiên **DOM chung**, nên script isolated không được biến mọi thay đổi DOM/page event thành privileged action.
- **Q:** Không. App-Bound Domains giới hạn navigation/capabilities theo cấu hình nhưng XSS trên domain được phép và malicious payload vẫn tồn tại; giữ origin/frame/schema/session/native authorization.
- **R:** Android Custom Tabs, iOS ASWebAuthenticationSession (hoặc provider-approved system auth API). Dùng PKCE và state/nonce phù hợp, kiểm redirect URI/ownership và backend token validation; không thu password/token bằng DOM/bridge.
- **S:** UI có thể ẩn A note nhưng DB B đã bị ghi. Kiểm generation/owner ở repository transaction boundary, B UI và B DB sạch; backend kiểm authorization tenant và idempotency độc lập.
- **T:** Không. JSON từ JS có thể tự đặt mọi flag. Native confirmation UI sau user action hoặc trusted action context phải là nguồn xác nhận; vẫn kiểm OS permission, session và resource ownership.
- **U:** Unknown type/version bị từ chối an toàn (unsupported-version), không cố suy type mới tương đương type cũ. Giữ draft local, cung cấp native fallback hoặc cập nhật client/web deployment theo version matrix.
- **V:** Không. Giới hạn bytes/depth/field count/số request concurrent, rate limit, parse có bounded resources, offload I/O và không dùng callback UI thread cho việc nặng; reject an toàn/telemetry không lộ payload.
- **W:** Có thể do WebView/WKWebsiteDataStore cookies/localStorage không được xóa hoặc shared giữa sessions; không đủ chứng cứ Keychain/Keystore sai. Kiểm cookies/data store/server session logout; tạo session-isolated views hoặc clear đúng phạm vi và invalidate old callbacks.
- **X:** Native v3 không có nghĩa “action cũ v2 tự dịch được”. Fail closed khi mismatch, giữ local durable draft, dùng bundled/native form fallback hoặc yêu cầu cập nhật reviewed content; không ghi “đã sync” nếu chưa ACK.
- **Y:** `59/60 × 100 ≈ 98,33%`. **Block release** do cross-account data breach; cần chứng minh trước/sau bằng controlled gate, UI B + DB B + server tenant isolation, full scenario và positive control hợp lệ.
- **Z:** (1) Chọn native/first-party WebView có lý do; (2) xác định trusted origin/assets và threat model; (3) JS chỉ khi cần, chặn iframe/redirect; (4) thiết kế bridge message versioned/typed/size limited; (5) user mở native picker và chọn đúng một ảnh, kiểm MIME/file URI/permission; (6) SaveDraft native confirmation + account-scoped DB/outbox/idempotency, offline-safe; (7) kiểm CSP/third-party scripts/deep-link/cookies/logout và L0/L2/physical security cases; (8) phát hành với kill switch/fallback/telemetry redacted và review changes. **Hard blockers**: JS lấy token/raw DB; iframe/origin lạ gọi native; A data ghi vào B hoặc camera/file được đọc khi không có user intent.

</details>

### 41.1. Rubric chấm

Một lời giải đạt cần nêu rõ: **(i)** nguồn web content và mức trust, **(ii)** capability native có/không, **(iii)** origin/frame/session verification từ OS API thay vì trường JS tự khai, **(iv)** input limits/user intent/backend authorization, **(v)** bằng chứng **không có native side effect**, **(vi)** phương án offline hoặc fail-closed khi lỗi, và **(vii)** positive control để không vô hiệu hóa feature hợp lệ chỉ nhằm test xanh.

Các câu trả lời “chỉ cần HTTPS”, “chỉ cần so domain”, “trang có XSS thì WebView tự sandbox hết” hoặc “JS gửi confirmed=true nghĩa là người dùng đã nhấn” **không đạt** mức bảo vệ của bài.

## 42. Checklist trước khi merge và phát hành

**Thiết kế và threat model**

- [ ] Có inventory tất cả screens dùng `WebView`/`WKWebView`, nội dung bundled/remote/third-party/user-generated.
- [ ] Mỗi màn hình có owner, mục đích, dữ liệu truy cập và capability native rõ.
- [ ] Đã xét browser/Custom Tabs/SFSafariViewController/ASWebAuthenticationSession/native UI thay cho WebView khi phù hợp.
- [ ] JavaScript disabled ở màn hình không cần.
- [ ] Không có bridge ở Help/Terms/third-party/user-generated content nếu không thật cần.
- [ ] Không có generic `execute`, `getAllNotes`, `getToken`, arbitrary Intent/file/API command.
- [ ] Threat model có XSS first-party, third-party script, iframe, redirects, deep links, session race, DoS.
- [ ] Định nghĩa asset/native permissions chính xác; WebView origin không thay OS consent.
- [ ] Có kill switch/fallback phù hợp khi remote content/bridge protocol mismatch.
- [ ] Có review deployment web phía server nếu script có thể được đổi độc lập app release.

**Origin, navigation và web platform**

- [ ] Parse URL bằng `Uri`/`URL` chứ không so chuỗi prefix/suffix.
- [ ] Kiểm scheme HTTPS, exact host, correct default/explicit port và userinfo.
- [ ] Không allow arbitrary subdomain/wildcard trong bridge.
- [ ] Kiểm cả initial URL, redirect, link click, popup/new-window, custom schemes, deep links.
- [ ] Không coi main `WebView.url` là frame source của bridge callback.
- [ ] Không coi `shouldOverrideUrlLoading` là firewall đầy đủ mọi subresource.
- [ ] Có CSP hợp lý, script-src/iframe/frame-ancestors/form-action theo web use case.
- [ ] User HTML được escape/sanitize theo output context, không nối vào JS.
- [ ] Third-party scripts/CDN thay đổi được kiểm soát, có SRI khi phù hợp.
- [ ] TLS validation không bypass; không `SslErrorHandler.proceed()` mặc định.
- [ ] Android mixed content block theo chính sách; iOS ATS exceptions có scope/hồ sơ.
- [ ] Có policy cho downloads/MIME/size/Content-Disposition/file handling.
- [ ] Không tự đăng nhập OAuth trong arbitrary embedded WebView để lấy credentials.

**Android WebView**

- [ ] `javaScriptEnabled` chỉ true ở màn hình cần JS.
- [ ] `allowFileAccessFromFileURLs` và `allowUniversalAccessFromFileURLs` không bật true.
- [ ] Bundled HTML dùng `WebViewAssetLoader`/phương án HTTPS origin phù hợp.
- [ ] Không dùng `addJavascriptInterface` cho untrusted remote content.
- [ ] Nếu có legacy bridge bắt buộc, đã được security review riêng theo minSdk/target/WebView and frame behavior.
- [ ] `WebViewFeature.WEB_MESSAGE_LISTENER` được kiểm runtime support.
- [ ] `WebViewCompat.addWebMessageListener` dùng exact `allowedOriginRules`, không wildcard broad.
- [ ] Callback kiểm `sourceOrigin`/`isMainFrame`; chỉ nhận known message types.
- [ ] Bridge được đăng ký **trước load** chỉ cho feature cần.
- [ ] Bridge callback không block main thread, có payload/rate limits.
- [ ] `WebChromeClient.onPermissionRequest` không grant mọi resource mà web yêu cầu.
- [ ] File chooser dùng system user selection, không tự đọc arbitrary content URI.
- [ ] Safe Browsing/TLS/mixed content không bị vô hiệu hóa vì staging issue.
- [ ] WebView renderer killed có safe recovery, không replay sensitive mutation.
- [ ] WebView được dispose/handler gỡ sau screen/logout theo lifecycle.

**iOS WKWebView**

- [ ] `WKNavigationDelegate` xử lý initial/redirect/new window policy.
- [ ] `WKUserContentController` chỉ đăng ký handler cần thiết và được cleanup.
- [ ] Handler kiểm `message.frameInfo.securityOrigin`, `isMainFrame` và WebView instance.
- [ ] Có tests WebKit thật cho default port normalization/scheme/host.
- [ ] `WKContentWorld.page` vs isolated worlds được dùng có chủ đích, không nhầm DOM isolation.
- [ ] Không forward arbitrary DOM events/messages từ page vào native isolated bridge.
- [ ] `WKAppBoundDomains` được đánh giá theo từng flow, không bật khiến auth/payment ngoại bị hỏng.
- [ ] `WKWebsiteDataStore` persistent/nonPersistent phù hợp threat model.
- [ ] Cookies/session A được isolate/clear đúng scope khi logout/login B.
- [ ] Không gọi arbitrary camera/mic/file access chỉ vì webpage request.
- [ ] WKWebView scripts/data stores/handlers không retain qua nhiều screens không kiểm soát.
- [ ] App uses proper ASWebAuthenticationSession when OAuth/OIDC login requires browser user-agent.

**Native message protocol và authorization**

- [ ] Có typed schema với version và known `type`; không dispatch arbitrary method names.
- [ ] Có max UTF-8 bytes, JSON depth, field count và concurrent requests.
- [ ] Có rate control/backpressure tránh script spam gây ANR/hang.
- [ ] Session/account/ticket được lấy từ native, không tin `accountId`/`generation` từ JS.
- [ ] User intent cho action nhạy cảm được kiểm qua native UI/trusted flow, không tin `confirmed:true`.
- [ ] Camera/mic/location/file permission được kiểm qua OS tại thời điểm sử dụng.
- [ ] Repository kiểm account ownership tại transaction boundary.
- [ ] Backend kiểm authorization/tenant/session và CSRF khi dùng cookie-based web auth.
- [ ] Mutation retry có idempotency/operation ID ổn định theo API contract.
- [ ] Unknown method/version bị reject an toàn và có fallback.
- [ ] Trả response tối thiểu, không trả token, raw DB, GPS/photo/path nhạy cảm.
- [ ] Logout/navigation/cancel invalidate pending bridge requests và replies.

**Offline, storage, privacy và telemetry**

- [ ] Web cache không bị nhầm là durable local draft storage.
- [ ] Cached HTML/web protocol versions tương thích hoặc fail closed.
- [ ] User draft lưu bằng account-scoped DB/outbox khi product cam kết offline.
- [ ] “Đã lưu trên máy” khác “đã đồng bộ server”; UI không xác nhận sớm.
- [ ] Cookies, IndexedDB, localStorage, service workers và web cache được quản lý theo scope.
- [ ] Không đính tokens trong URLs/query strings hoặc JS globals.
- [ ] Không log raw message payloads, note body, phone/email, signed URI, files hoặc GPS.
- [ ] Tín hiệu lỗi ghi event category/bridge version/origin category, có ACL/retention.
- [ ] Web content deployment có changelog/security review và rollback policy.
- [ ] Third-party scripts/packages nằm trong supply-chain inventory.
- [ ] Privacy disclosures/permissions phản ánh remote content và SDK thu thập dữ liệu.

**Kiểm thử và phát hành**

- [ ] Có pure Kotlin/Swift policy tests cho URLs, origin, frame, message size, sessions.
- [ ] Có positive controls: legitimate open help/save after native confirmation vẫn chạy.
- [ ] Có Android instrumented test với iframe/cross-origin/redirect/content resource thật.
- [ ] Có iOS WKWebView XCTest/instrumented tests với frameInfo và content worlds.
- [ ] Có test JS frame cùng origin nhưng không main frame.
- [ ] Có test malformed JSON, oversized body, repeated messages và unknown versions.
- [ ] Có test nội dung HTML bị XSS do user input và CSP fallback.
- [ ] Có test file picker Cancel, permissions denied/restricted và native side effects.
- [ ] Có test logout A/login B với response A muộn, kiểm UI **và DB**.
- [ ] Có backend checks cho auth, tenant, CSRF, token/session handling.
- [ ] Có test renderer crash/recreate và offline cached content mismatch.
- [ ] Có kiểm trên device/profile WebView/WKWebView versions trong support matrix.
- [ ] Có release build gate kiểm không chứa insecure debug bridge/test bypass.
- [ ] Báo trạng thái `PASS`, `FAIL_APP`, `FAIL_INFRA`, `INCONCLUSIVE`, `SKIP_UNSUPPORTED`, `NOT_RUN` riêng.
- [ ] Một privacy/data-loss/unauthorized sensor test fail sẽ **block release** dù phần còn lại pass.

## 43. Runbook xử lý sự cố WebView theo loại rủi ro

### 43.1. Báo động: một iframe gọi được native API

1. Xác định chính xác app build, WebView/WKWebView runtime, screen và content origin.
2. Nếu có dấu hiệu truy cập dữ liệu trái phép, áp dụng security incident process, hạn chế tính năng/bridge và đánh giá data access scope.
3. Thu safe event logs về origin/frame/type/result, **không ghi token/note body**.
4. Trên Android kiểm có `addJavascriptInterface` legacy không, origin rules và `sourceOrigin`/`isMainFrame`.
5. Trên iOS kiểm handler content world, `message.frameInfo` và handler lifecycle.
6. Viết reproduction với test HTML/iframe synthetic, spy native operation/DB.
7. Chặn side effect ở native policy + backend, rút exposed capabilities.
8. Regression test **cả malicious case bị chặn và legitimate case vẫn hoạt động**; kiểm full user journey, rollout/monitor.

### 43.2. Báo động: trang trusted redirect sang domain lạ

1. Lấy redirect chain đã redact từ test/staging hoặc logs có quyền.
2. Xác minh URL initial và mỗi navigation theo scheme/host/port.
3. Kiểm popup/new window/custom scheme/deep-link policy và nguồn redirect.
4. Không chuyển WebView có bridge sang target; chọn cancel/error hoặc external browser theo user intent.
5. Kiểm third-party subresources/iframe scripts qua CSP và web deployment controls.
6. Viết test 302 và nested iframe với server giả.
7. Kiểm OAuth/payment flow không bị ảnh hưởng nếu là legitimate external auth.
8. Đóng ticket chỉ khi không có native side effect và navigation expected đúng.

### 43.3. Báo động: user B thấy nội dung web của user A

1. Phân biệt A content trong WebView cookies/localStorage hay native DB.
2. Thu event sessionGeneration và account-scoped DB assertions với synthetic accounts.
3. Kiểm WebView/CookieManager/WKWebsiteDataStore reuse qua screen/logout.
4. Invalidate pending messages, reply handlers, native repository tasks, session tokens.
5. Server logout/revoke/session binding theo API contract.
6. Cô lập data store/view nếu cần; không indiscriminately clear global store ảnh hưởng web features khác.
7. Tái hiện A→B bằng gate, assert B UI và DB không có A content.
8. Kiểm regression trên Android và iOS plus backend tenant isolation; xem đây là release blocker.

### 43.4. Báo động: nội dung remote XSS sau web deploy

1. Freeze/rollback web release theo incident policy, vô hiệu hóa bridge capability nhạy cảm khi có thể.
2. Xác định script nguồn, CSP, template escaping, third-party dependencies và timeframe.
3. Không dump raw page state có PII vào public logs.
4. Tạo minimal reproduction với synthetic HTML; kiểm DOM injection và bridge call attempts.
5. Sửa output encoding/sanitization/CSP và remove third-party script nếu cần.
6. Bổ sung **native independent guards**: input schema, user intent, session, backend auth.
7. Test cả web page bản cũ/native app cũ vì remote deploy không nâng cấp client tức thì.
8. Báo cáo phạm vi users/versions theo data đã được phép thu, kiểm trước rollout lại.

### 43.5. Form không hoạt động vì thiếu WebViewFeature

1. Kiểm runtime Android System WebView và androidx.webkit version/feature support.
2. Không thay bằng `addJavascriptInterface` privileged legacy như một “hotfix” vô điều kiện.
3. Cung cấp native fallback hoặc hướng user cập nhật thành phần được hỗ trợ.
4. Thu safe diagnostic về OS/WebView feature availability (không thu secret).
5. Test điều kiện unsupported bằng fake feature adapter và một OS/profile thật.
6. Kiểm content version/form protocol compatibility.
7. Nếu product có yêu cầu offline, đảm bảo draft/text vẫn lưu local.
8. Giải pháp kết thúc phải vừa giữ user journey vừa giữ security boundary.

## 44. Tổng kết

- **WebView không phải một trình xem text thụ động:** nó có JS, frames, navigation, cookies, web storage và có thể giao tiếp với native APIs.
- **Phân loại nguồn nội dung trước:** bundled reviewed, remote first-party, third-party và user-generated có mức rủi ro khác nhau.
- **Cầu nối native không phải mặc định:** Help/Terms/browser content thường không cần cầu nối; JS có thể tắt khi không cần.
- **Đúng URL ban đầu chưa đủ:** phải kiểm scheme/host/port, redirect, iframe, popup, deep link và subresources.
- **Android:** tránh `addJavascriptInterface` cho nội dung từ xa không tin cậy; ưu tiên `WebViewCompat.addWebMessageListener` với `allowedOriginRules` và source/frame validation, dùng `WebViewAssetLoader` thay đặc quyền `file://`.
- **iOS:** dùng `WKNavigationDelegate`, `WKScriptMessageHandler`, `frameInfo.securityOrigin` và `WKContentWorld` có mục đích; nhớ isolated world không cô lập DOM.
- **Một origin trusted vẫn có thể bị XSS:** bảo vệ bằng CSP, escaping/sanitization, kiểm third-party JS và deployment, nhưng **native authorization phải độc lập**.
- **User intent không có trong JSON tự khai:** camera, location, file và save draft cần native controls, OS permission và account-scoped storage.
- **Session state xuyên WebView/native/backend phải có chủ sở hữu:** cookies và cached pages không tự logout; callback cũ không được ghi dữ liệu A sang B.
- **Offline-first phải giữ dữ liệu người dùng:** remote HTML v2/v3 mismatch phải fail closed, durable draft không được biến mất cùng renderer/cache.
- **Tối ưu test bằng policy engines và side-effect oracles:** unit Kotlin/Swift nhanh; Android/iOS WebView integration xác nhận origin/frame thật; physical test cho OS permissions và lifecycle.
- **Privacy/data loss là hard blockers:** 59/60 test pass không đủ để phát hành nếu một ca còn rò token, nội dung tài khoản khác hay dùng sensor trái ý.
- **Đo rủi ro theo quyền native cuối cùng:** một method “chỉ để tiện UI” có thể trở thành đường từ XSS web tới quyền ứng dụng nếu phơi không kiểm soát.

Với FieldNotes, phương án bảo mật không phải “cấm mọi WebView”, mà là **giới hạn trang nào được load, script nào được chạy, message nào được nhận, native capability nào được thực thi, tài khoản nào sở hữu dữ liệu và bằng chứng nào xác nhận đường không tin cậy đã bị chặn**.

## Tài liệu tham khảo chính thức

- Android Developers — [Build web apps in WebView](https://developer.android.com/develop/ui/views/layout/webapps/webview).
- Android Developers — [Access native APIs with JavaScript bridge](https://developer.android.com/develop/ui/views/layout/webapps/native-api-access-jsbridge).
- Android Developers — [Load in-app content](https://developer.android.com/develop/ui/views/layout/webapps/load-local-content).
- Android Developers — [WebView security checklist](https://developer.android.com/privacy-and-security/security-tips).
- Android Developers — [WebView native bridge risks](https://developer.android.com/privacy-and-security/risks/insecure-webview-native-bridges).
- Android Developers — [WebView unsafe file inclusion](https://developer.android.com/privacy-and-security/risks/webview-unsafe-file-inclusion).
- Android Developers — [WebView unsafe URI loading](https://developer.android.com/privacy-and-security/risks/unsafe-uri-loading).
- Android Developers — [WebView reference](https://developer.android.com/reference/android/webkit/WebView).
- Android Developers — [WebSettings reference](https://developer.android.com/reference/android/webkit/WebSettings).
- Android Developers — [WebViewClient reference](https://developer.android.com/reference/android/webkit/WebViewClient).
- Android Developers — [WebChromeClient reference](https://developer.android.com/reference/android/webkit/WebChromeClient).
- Android Developers — [PermissionRequest reference](https://developer.android.com/reference/android/webkit/PermissionRequest).
- Android Developers — [CookieManager reference](https://developer.android.com/reference/android/webkit/CookieManager).
- Android Developers — [WebStorage reference](https://developer.android.com/reference/android/webkit/WebStorage).
- Android Developers — [WebViewCompat API](https://developer.android.com/reference/androidx/webkit/WebViewCompat).
- Android Developers — [WebViewFeature API](https://developer.android.com/reference/androidx/webkit/WebViewFeature).
- Android Developers — [WebViewAssetLoader API](https://developer.android.com/reference/androidx/webkit/WebViewAssetLoader).
- Android Developers — [WebViewRenderProcessClient](https://developer.android.com/reference/android/webkit/WebViewRenderProcessClient).
- Android Developers — [Request runtime permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker).
- Android Developers — [Secure deep links](https://developer.android.com/privacy-and-security/risks/unsafe-use-of-deeplinks).
- Android Developers — [Network security configuration](https://developer.android.com/privacy-and-security/security-config).
- Android Developers — [App security best practices](https://developer.android.com/privacy-and-security).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [WebView testing fundamentals](https://developer.android.com/training/testing/fundamentals).
- Apple Developer — [WKWebView](https://developer.apple.com/documentation/webkit/wkwebview).
- Apple Developer — [WKWebViewConfiguration](https://developer.apple.com/documentation/webkit/wkwebviewconfiguration).
- Apple Developer — [WKNavigationDelegate](https://developer.apple.com/documentation/webkit/wknavigationdelegate).
- Apple Developer — [WKNavigationAction](https://developer.apple.com/documentation/webkit/wknavigationaction).
- Apple Developer — [WKUIDelegate](https://developer.apple.com/documentation/webkit/wkuidelegate).
- Apple Developer — [WKUserContentController](https://developer.apple.com/documentation/webkit/wkusercontentcontroller).
- Apple Developer — [WKScriptMessageHandler](https://developer.apple.com/documentation/webkit/wkscriptmessagehandler).
- Apple Developer — [WKScriptMessageHandlerWithReply](https://developer.apple.com/documentation/webkit/wkscriptmessagehandlerwithreply).
- Apple Developer — [WKScriptMessage.frameInfo](https://developer.apple.com/documentation/webkit/wkscriptmessage/frameinfo).
- Apple Developer — [WKFrameInfo.securityOrigin](https://developer.apple.com/documentation/webkit/wkframeinfo/securityorigin).
- Apple Developer — [WKFrameInfo.isMainFrame](https://developer.apple.com/documentation/webkit/wkframeinfo/ismainframe).
- Apple Developer — [WKSecurityOrigin](https://developer.apple.com/documentation/webkit/wksecurityorigin).
- Apple Developer — [WKContentWorld](https://developer.apple.com/documentation/webkit/wkcontentworld).
- Apple Developer — [WKAppBoundDomains / navigation limits](https://developer.apple.com/documentation/webkit/wkwebviewconfiguration/limitsnavigationstoappbounddomains).
- Apple Developer — [WKWebsiteDataStore](https://developer.apple.com/documentation/webkit/wkwebsitedatastore).
- Apple Developer — [WKHTTPCookieStore](https://developer.apple.com/documentation/webkit/wkhttpcookiestore).
- Apple Developer — [App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity).
- Apple Developer — [ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession).
- Apple Developer — [Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
- Apple Developer — [AVCaptureDevice camera authorization](https://developer.apple.com/documentation/avfoundation/avcapturedevice/authorizationstatus(for:)).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [WebKit](https://developer.apple.com/documentation/webkit).
- OWASP — [MASVS mobile application security](https://mas.owasp.org/MASVS/).
- OWASP — [MASWE-0033 Sensitive Native Functionality Exposed in WebViews](https://mas.owasp.org/MASWE-0033/).
- OWASP — [MASWE-0035 WebViews Loading Untrusted Content](https://mas.owasp.org/MASWE/MASVS-PLATFORM/MASWE-0035/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
- OWASP — [MASTG WebViews on iOS](https://mas.owasp.org/MASTG/knowledge/ios/MASVS-PLATFORM/MASTG-KNOW-0076/).
- OWASP — [MASTG iOS Native Bridge API References](https://mas.owasp.org/MASTG/tests/ios/MASVS-PLATFORM/MASTG-TEST-0376/).
- OWASP — [XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
- OWASP — [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- MDN — [Content Security Policy (CSP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP).
- MDN — [Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy).
- IETF RFC Editor — [RFC 8252: OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
