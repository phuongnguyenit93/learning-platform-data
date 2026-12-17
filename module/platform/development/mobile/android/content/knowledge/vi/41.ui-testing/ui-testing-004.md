# Mở cùng một App Link hai lần qua bước đăng nhập rồi nhấn Back để kiểm tra bộ lọc

**Chương:** Kiểm thử giao diện  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager. Kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
**Trọng tâm bài học:** Thiết kế và kiểm thử **hai lượt mở cùng một Android App Link** khi ứng dụng yêu cầu đăng nhập, sau đó kiểm tra **bộ lọc danh sách** và **Back stack** khi di chuyển giữa màn hình danh sách và chi tiết.

> **Quy tắc của ca thực hành:** Một URL mở danh sách ghi chú với bộ lọc `unread`; khi chưa đăng nhập, app giữ yêu cầu điều hướng và hiển thị Login. Hai lần gửi **cùng URL** trước khi đăng nhập không tạo hai Login hoặc hai màn danh sách. Sau khi đăng nhập thành công, app mở danh sách `unread` **một lần**; người dùng chọn ghi chú N01 rồi nhấn **Back** để trở về danh sách với **bộ lọc vẫn là `unread`**. Back lần nữa không được trở lại Login hoặc một màn danh sách bị nhân đôi. Đích Back sau đó phải tuân thủ **chính sách điều hướng được thiết kế và bối cảnh task Android**, không được suy đoán từ một ảnh chụp màn hình.

Ứng dụng mẫu là **“Sổ tay học Android”**, viết bằng Kotlin + Jetpack Compose, ViewModel + StateFlow, Room là nguồn dữ liệu cục bộ, WorkManager đồng bộ khi có mạng. Các URL, tài khoản, note IDs và times dưới đây đều là **dữ kiện học tập giả định do bài tạo ra**, không phải thông tin của hệ thống thật. `SPECIAL_NOTE` rỗng; không có ràng buộc bổ sung.

## 1. Mục tiêu học tập

Kết thúc bài học, bạn có thể:

1. Phân biệt **Android App Link đã xác minh** với deep link thông thường, URL mở bằng browser và intent `ACTION_VIEW` được gửi trực tiếp vào package.
2. Hiểu quan hệ giữa `AndroidManifest.xml` intent-filter, miền HTTPS, `assetlinks.json` và thiết bị.
3. Thiết kế **một kịch bản có dữ kiện đầu vào, bối cảnh task và kết quả Back rõ ràng**.
4. Dùng `adb shell pm get-app-links`/`verify-app-links` để xác minh domain trước bài test E2E thực.
5. Tách **ingest URL**, **parse/validate**, **auth gate**, **navigation**, **filter state**, **Room query** và **UI assertion**.
6. Phân biệt hai lượt `ACTION_VIEW` thật, hai lần gọi cùng handler, Activity được tạo mới và `onNewIntent()` trên Activity được tái sử dụng.
7. Hiểu giới hạn của `launchMode="singleTop"`: chỉ tái sử dụng Activity khi nó đang ở **đỉnh stack liên quan**, không đảm bảo mọi lần click link đều tới cùng instance.
8. Chống việc đẩy `Login`/`FilteredList` lên back stack nhiều lần, nhưng **không bỏ những lượt link khác URL** một cách tùy tiện.
9. Kiểm tra URI bằng allowlist scheme/host/path/query; loại tham số trùng, `filter` không hợp lệ và redirect không an toàn.
10. Giữ yêu cầu đến từ App Link qua bước đăng nhập, xóa nó sau khi tiêu thụ hoặc hủy Login và không làm thất lạc vì recomposition.
11. Dùng `SavedStateHandle`/state restoration phù hợp để không mất pending link trong một số lần cấu hình lại, đồng thời **không lưu token/password vào URL**.
12. Viết Navigation Compose với `NavHost`, `NavController`, `launchSingleTop`, `popUpTo` và đường Back phù hợp chính sách sản phẩm.
13. Tạo danh sách ghi chú dựa trên **filter argument `unread`** và Repository/Room thay vì một Boolean tạm trong Composable.
14. Kiểm tra thứ tự và số lượng bản ghi theo account; không coi UI text đơn lẻ là bằng chứng đã lọc đúng.
15. Tách Back từ chi tiết về danh sách, Back từ danh sách về Home/previous app, Back khi Login, và **Up** trong toolbar.
16. Kiểm thử pure Kotlin parser/reducer, Navigation Compose, UI Automator, ADB App Link và Room integration ở đúng cấp.
17. Gửi cùng link hai lần trong test mà không làm test chỉ vì `adb -n ComponentName` đã ép mở Activity.
18. Test rotation, process recreation, màn hình bị mở trùng, đăng nhập thất bại và đổi tài khoản trong lúc có yêu cầu chờ.
19. Ghi kết quả `PASS/FAIL/NOT_RUN` kèm thiết bị/OS/target/verified state/launch flags thay vì tuyên bố đã test giả.
20. Xác định giới hạn của test: UI pass không tự chứng minh Android App Links verified, backend auth thật hay filter database SQL đúng.
21. Bảo vệ ứng dụng khỏi open redirect, link giả host gần giống, access control bypass và leakage của thông tin trong URL/logcat.
22. Thiết kế bộ test hồi quy chạy được trên emulator Android và trong CI với dữ liệu giả, không cần tài khoản thật.

**Điều kiện tiên quyết:** Kotlin, `ComponentActivity`/Intent, Compose test semantics, Navigation Compose, `SavedStateHandle` và Room `Flow`. Biết phân biệt lệnh ADB gửi intent trực tiếp với click từ browser thật là rất quan trọng.

## 2. Cố định dữ kiện của bài kiểm thử

### 2.1. URL và quy tắc bộ lọc

URL **U** dùng xuyên suốt:

```text
https://notes.example.test/notes?filter=unread
```

Miền `notes.example.test` là **miền ví dụ dành cho tài liệu**, không phải tên miền được xác minh. Khi chạy App Links verification thật, **thay bằng miền HTTPS do đội phát triển kiểm soát**, cập nhật đồng thời intent filter, URL, `assetlinks.json` và fingerprints của APK. Gửi `adb am start ... -p` tới package ví dụ **không chứng minh** domain verification.

Giải thích hợp đồng URL:
- `scheme=https`, host chính xác `notes.example.test`.
- `path=/notes` mở danh sách, **không** phải một note cụ thể.
- Query `filter=unread` là yêu cầu hiển thị **chưa đọc**.
- Chỉ nhận `filter=all` hoặc `filter=unread` trong bài; mọi giá trị khác phải được xử lý an toàn.
- Không cho link quyết định user identity, auth token, Room account hay quyền đọc dữ liệu.
- Hai lượt mở **chính xác cùng U** có **cùng canonical target**, nhưng vẫn là **hai sự kiện đầu vào** ở tầng Android.

### 2.2. Dữ liệu Room mẫu

Sau khi test đăng nhập thành công vào tài khoản **A**, Repository trả:

| Account | Note ID | Tiêu đề | isRead | Có trong kết quả `unread` của A? |
| --- | --- | --- | --- | --- |
| A | N01 | Kotlin cơ bản | `false` | **Có** |
| A | N02 | Room migration | `true` | Không |
| A | N03 | Jetpack Compose | `false` | **Có** |
| B | N01 | Ghi chú riêng của B | `false` | **Không**, khác account |

Kỳ vọng danh sách A/`unread` có đúng **2 note**: N01 và N03; **không có** N02, **không có** B/N01. Đặt thứ tự hiển thị theo chính sách ổn định của bài: `N01` rồi `N03`. App thật cần sắp xếp bằng trường ổn định/`ORDER BY`, không dựa vào thứ tự mặc định của SQLite.

### 2.3. Trạng thái khởi đầu của ca chính

| Mã | Điều kiện |
| --- | --- |
| Account session | `SIGNED_OUT` |
| Màn hình trong app | `Home`, Activity đã được mở trong task của app |
| AppLink URL | Hai lần cùng U |
| Pending navigation | Ban đầu rỗng |
| Login screen | Chưa mở |
| Auth fake | Một lần `submit` thành công, nhận session của A |
| Runtime external app | Với ca warm-task, app test được đưa vào foreground/đúng Activity; không mặc định có browser ở trên |
| Note list | Chưa hiển thị |
| Detail | Chưa mở |
| WorkManager | Có thể offline; không cần mạng để render note fixture trong Room |

Đây là **một ca warm task có Home làm root** để kiểm tra sâu navigation trong app. Nếu click App Link từ một browser/task khác, Android có thể cho Back về browser hoặc Home/previous task tùy flags, graph và đường launch. Các ca đó cần test riêng, không nhập nhằng với acceptance của ca chính.

### 2.4. Timeline chuẩn bắt buộc

```text
T0  Task của app: [Home]        signed_out, pending=null

T1  Nhận U lần 1:
    [Home, Login]               pending=Notes(unread)

T2  Nhận U lần 2 (đúng U):
    [Home, Login]               pending=Notes(unread)
                                KHÔNG tạo Login thứ hai

T3  Login thành công với user A:
    [Home, Notes(unread)]       pending đã tiêu thụ/xóa
                                KHÔNG còn Login trong stack

T4  Chọn N01:
    [Home, Notes(unread), Detail(N01)]

T5  Nhấn Back:
    [Home, Notes(unread)]       filter=unread, hiện N01 + N03

T6  Nhấn Back lần nữa:
    [Home]                      không có Login/Notes bản sao
```

Dấu ngoặc trên mô tả **Navigation Compose back stack nội bộ theo thiết kế của bài**; không mặc nhiên là toàn bộ Android Activity/task stack. Nếu yêu cầu sản phẩm khác, ghi policy mới trước rồi điều chỉnh test theo policy đó — không “sửa” assertion tùy tiện để hợp một hành vi ngẫu nhiên.

### 2.5. Các bất biến (invariants)

1. **I1:** Có đúng một đường đăng nhập đang hiển thị khi nhận U và session signed-out.
2. **I2:** Hai U trước login không tạo hai `pendingTarget` hay hai màn Login.
3. **I3:** Login thành công chuyển tới Notes(unread), không tự đưa user lại Login khi Back.
4. **I4:** Link filter là nguồn khai báo filter; không mất `unread` khi mở Detail rồi Back.
5. **I5:** UI/Room không trộn account A với B.
6. **I6:** Nhấn Back một lần từ Detail trở về Notes, một lần nữa về Home trong ca warm-task.
7. **I7:** Lượt App Link khác nội dung, ví dụ `filter=all`, phải được xử lý theo chính sách mới; chống duplicate **không** đồng nghĩa bỏ mọi link sau link đầu.
8. **I8:** Từ chối login/Back ở Login xóa pending link theo policy, không tự mở Notes sau một login không liên quan.
9. **I9:** App không dùng `Thread.sleep` để chờ login/Room/Compose; dùng fake callbacks và synchronization.
10. **I10:** Link chỉ là **yêu cầu điều hướng**, không phải quyền truy cập; backend và Room/Repository phải kiểm tra account hiện hành.

## 3. Ba lớp phải kiểm thử riêng

### 3.1. Verified App Link so với deep link

- **Deep link:** URI dẫn đến một vị trí trong ứng dụng, có thể được kích hoạt bằng `ACTION_VIEW`/Intent Filter.
- **Android App Link:** Một web deep link HTTPS có cấu hình Android `autoVerify`, miền website chứng minh mối liên hệ với app thông qua `assetlinks.json`, và được thiết bị xác minh theo cơ chế OS.
- **ADB gửi với package chỉ định:** Bỏ qua bước lựa chọn app tương tự click browser; hữu ích để kiểm tra handler và UI nhưng **không chứng minh** website đã được xác minh.
- **E2E từ browser/ứng dụng gửi link thực:** Mới kiểm thử được phần resolver của Android, user defaults và mối liên kết website/app khi môi trường được chuẩn bị phù hợp.

### 3.2. Ba câu hỏi khác nhau

| Câu hỏi | Cách kiểm tra | Bằng chứng |
| --- | --- | --- |
| URL mở đúng Activity chưa? | Intent filter, verification, logcat, ADB/browser | Activity được nhận `ACTION_VIEW` + U |
| Hai link và auth gate xử lý đúng chưa? | Parser/gate unit tests, Navigation host/UI Automator | Login 1 lần, pending 1 target, Notes 1 instance |
| Bộ lọc và Back đúng chưa? | Compose Navigation test + Room filtered query | N01/N03 visible, N02/B-N01 hidden, Back không mất `unread` |

Nếu chỉ test một lớp, không tuyên bố đã kiểm chứng cả ba.

### 3.3. Không nhầm thời điểm của sự kiện

**Hai URL giống nhau** có thể đến:
1. Từ **hai lần click thực** trong browser.
2. Từ **hai lệnh ADB** trong một UI test.
3. Từ **onCreate và onNewIntent** (tùy launch policy).
4. Từ một luồng callback app tự phân phối hai lần (bug).

Điều test cần bảo đảm là **đích cuối và stack không bị nhân đôi**, không phải tuyên bố OS luôn gọi đúng callback nào trên mọi cấu hình. Muốn kiểm callback cụ thể phải chủ động kiểm `launchMode` và flags của ca.

## 4. Khai báo App Links trong Manifest

### 4.1. Intent filter cho URL mẫu

Trích đoạn trong `AndroidManifest.xml`:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application>
        <activity
            android:name=".MainActivity"
            android:exported="true">

            <intent-filter android:autoVerify="true">
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />

                <data
                    android:scheme="https"
                    android:host="notes.example.test"
                    android:path="/notes" />
            </intent-filter>
        </activity>
    </application>
</manifest>
```

**Lưu ý phạm vi:**
- Chỉ là **trích đoạn minh họa**, không tạo một `<application>` thứ hai trong Manifest thật; tích hợp vào MainActivity/Manifest của project.
- `android:exported="true"` cần cho Activity nhận implicit intents từ ngoài app và phải đặt khi filter có mặt theo target Android mới.
- `DEFAULT` và `BROWSABLE` quan trọng cho App Links từ ứng dụng bên ngoài.
- `autoVerify="true"` là **yêu cầu xác minh**, không đồng nghĩa đã verified thành công.
- `android:path="/notes"` giới hạn path mà manifest khớp; query `filter` vẫn phải được app validate.
- Không add host từ bên thứ ba hay domain mà đội phát triển không kiểm soát.

### 4.2. Chọn launchMode theo yêu cầu, không theo mẹo

Android Navigation thường khuyến nghị `launchMode="standard"`. Khi Activity dùng `standard`, một incoming link có thể tạo **instance mới**, và Navigation component có thể tự gọi `handleDeepLink` nếu route đã khai NavDeepLink.

Để thử **tái sử dụng một Activity đang top**, có thể có một **test variant** dùng `singleTop` hoặc gửi intent với `FLAG_ACTIVITY_SINGLE_TOP`. Trong variant tái sử dụng, Activity nhận `onNewIntent` và app phải phân phối intent **một lần**. `singleTop` **không** có nghĩa “toàn bộ Android app chỉ có một Activity instance”; khi target Activity không ở top task hoặc khi flags khác, vẫn có thể có instance mới. Không đổi bừa sang `singleTask` để che lỗi double navigation, vì nó ảnh hưởng task/back stack.

**Chính sách cho ví dụ ở bài:** Tầng app tự nhận URL trong `onCreate`/`onNewIntent` rồi giao cho auth gate; **không khai `navDeepLink` cho cùng URL trong NavHost** để tránh hai đường xử lý trùng. Nếu project dùng NavHost `navDeepLink` tự động, chỉ dùng **một router chính** và điều chỉnh điểm ingest theo Navigation API thật.

### 4.3. Digital Asset Links trên domain thật

Website phải host:

```text
https://<YOUR_VERIFIED_DOMAIN>/.well-known/assetlinks.json
```

Ví dụ **khung cấu trúc JSON**, chưa thể dùng để verify vì thiếu fingerprint thật:

```json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.notebook",
      "sha256_cert_fingerprints": [
        "REPLACE_WITH_ACTUAL_RELEASE_OR_DEBUG_SHA256_FINGERPRINT"
      ]
    }
  }
]
```

- Dùng HTTPS và đúng host; không dựa vào redirect tên miền.
- Package name và SHA-256 fingerprint của **certificate ký APK thực** phải khớp. Debug và Play App Signing release có thể dùng keys khác.
- Không đưa keystore/private key vào tài liệu, repo, log hoặc UI tests.
- Với Android 15+, có thể có Dynamic App Links rules trong `assetlinks.json` (path/query/exclusion); Android 14 trở xuống không hiểu các extensions này như Android 15+. Dù OS đã match/verify, **router trong ứng dụng vẫn validate U**.
- Miền `notes.example.test` ở đây là ví dụ, không phải website để mở thật. Bài test verified link phải thay mọi placeholder bằng hệ thống thử nghiệm do đội sở hữu.

### 4.4. Không nhầm app-link verification với route đúng

Một link có thể **verified** nhưng bị app dẫn về Home vì parser từ chối query, hoặc route quên giữ `filter`. Ngược lại, gọi trực tiếp Activity qua `-n` có thể khiến route hoạt động dù verification website thất bại. Hãy ghi **hai kết quả riêng**: `DOMAIN_VERIFIED` và `NAVIGATION_FILTER_PASS`.

## 5. Định nghĩa URL contract và bộ lọc

### 5.1. Filter là giá trị có miền xác định

Trong ví dụ chỉ hỗ trợ hai giá trị:

```kotlin
package com.example.notebook.links

enum class NoteFilter(val wire: String) {
    ALL("all"),
    UNREAD("unread");

    companion object {
        fun fromWire(value: String): NoteFilter? =
            entries.firstOrNull { it.wire == value }
    }
}

data class NotesLinkTarget(
    val filter: NoteFilter
) {
    val canonicalKey: String
        get() = "notes:" + filter.wire
}
```

`wire` là dữ liệu **từ URL**, không phải câu tiếng Việt hiển thị. UI có thể dịch `UNREAD` thành “Chưa đọc”; repo lọc `isRead=false`. Nếu ứng dụng thêm `archived` hoặc `starred`, hãy cập nhật contract, query và tests đồng bộ, không nhận mọi chuỗi bất kỳ.

### 5.2. Parser pure Kotlin, test JVM không cần Android.Uri

Tạo `NotesLinkParser.kt`:

```kotlin
package com.example.notebook.links

import java.net.URI
import java.net.URLDecoder

sealed interface LinkParseResult {
    data class Accepted(
        val target: NotesLinkTarget
    ) : LinkParseResult

    data class Rejected(
        val reason: String
    ) : LinkParseResult
}

object NotesLinkParser {
    private const val HOST = "notes.example.test"
    private const val PATH = "/notes"

    fun parse(raw: String?): LinkParseResult {
        if (raw.isNullOrBlank()) {
            return LinkParseResult.Rejected("EMPTY_URL")
        }

        val uri = try {
            URI(raw)
        } catch (_: Exception) {
            return LinkParseResult.Rejected("MALFORMED_URL")
        }

        // Không cho redirect, userinfo, port lạ, fragment hay host giả.
        if (
            uri.scheme != "https" ||
            uri.host?.equals(HOST, ignoreCase = true) != true ||
            uri.rawPath != PATH ||
            uri.userInfo != null ||
            uri.port != -1 ||
            uri.rawFragment != null
        ) {
            return LinkParseResult.Rejected("UNTRUSTED_ROUTE")
        }

        // Contract bài: đúng một tham số filter.
        // Hai filter hoặc parameter không biết: reject, không đoán.
        val parts = uri.rawQuery?.split("&")
            ?: return LinkParseResult.Rejected("MISSING_FILTER")

        if (parts.size != 1 || !parts[0].startsWith("filter=")) {
            return LinkParseResult.Rejected("INVALID_QUERY")
        }

        val encoded = parts[0].substringAfter("filter=")
        val decoded = try {
            URLDecoder.decode(encoded, "UTF-8")
        } catch (_: IllegalArgumentException) {
            return LinkParseResult.Rejected("MALFORMED_FILTER")
        }

        val filter = NoteFilter.fromWire(decoded)
            ?: return LinkParseResult.Rejected("UNKNOWN_FILTER")

        return LinkParseResult.Accepted(
            NotesLinkTarget(filter)
        )
    }
}
```

**Tại sao dùng `java.net.URI`?** Parser chỉ cần string và types JVM, nên test thuần ở `src/test` không đụng Android stub `android.net.Uri`. Android Activity chỉ chuyển `intent.dataString` cho parser. Parser kiểm tra **đúng hostname**, tránh `endsWith("example.test")` cho phép `evilnotes.example.test`, và **không** nhận đường dẫn khác `/notes`. Code trên chỉ là contract cố định cho ví dụ; app thật có thể hỗ trợ tracking query params nhưng phải có allowlist và canonicalization rõ ràng.

### 5.3. Những URL cần bị từ chối

| Đầu vào | Kết quả |
| --- | --- |
| `https://notes.example.test/notes?filter=unread` | `Accepted(UNREAD)` |
| `https://notes.example.test/notes?filter=all` | `Accepted(ALL)` |
| `http://notes.example.test/notes?filter=unread` | Reject vì không HTTPS |
| `https://evilnotes.example.test/notes?filter=unread` | Reject host |
| `https://notes.example.test.evil.com/notes?filter=unread` | Reject host |
| `https://notes.example.test/notes?filter=archived` | Reject giá trị không hỗ trợ |
| `https://notes.example.test/notes?filter=all&filter=unread` | Reject query trùng |
| `https://notes.example.test/note?filter=unread` | Reject path |
| `https://notes.example.test/notes?filter=unread#fragment` | Reject fragment theo contract |
| `https://user@notes.example.test/notes?filter=unread` | Reject userinfo |
| `null`/chuỗi rỗng | Reject, không crash |

**Thêm bảo vệ server:** Parse an toàn chỉ quyết định màn hình nào được mở. Một tài khoản B vẫn không được xem note của A, kể cả URL hợp lệ; Repository/Room query và backend API luôn phải lọc theo **account identity** đã xác thực.

## 6. Auth gate: giữ đích điều hướng nhưng không nhân đôi Login

### 6.1. Vì sao không navigate trực tiếp ở Activity?

Nếu mỗi `ACTION_VIEW` đều gọi:

```kotlin
navController.navigate("login")
```

thì hai lượt U có thể tạo `Home → Login → Login`. Khi login xong, nếu mỗi callback xử lý U lại gọi `navigate("notes/unread")`, stack có thể trở thành `Home → Login → Notes → Notes`. Nhấn Back khi đó quay vào một Notes bản sao hoặc Login — chính là lỗi cần test.

### 6.2. Trạng thái auth và pending target có ý nghĩa khác nhau

- **Session:** người dùng đã xác thực hay chưa, thuộc account nào; nguồn tin cậy nằm trong SessionRepository.
- **Pending target:** người dùng muốn mở `Notes(UNREAD)` sau khi xác thực; chỉ là dữ liệu điều hướng.
- **Login visible:** UI/Navigation state, không phải access token.
- **Back stack:** do NavController sở hữu, không dựng song song một mảng màn hình riêng trong ViewModel như nguồn sự thật thứ hai.

Không lưu password, bearer token hay PII vào `pendingUri`. Chỉ lưu target đã được parse/validate nếu cần restore.

### 6.3. Một reducer thuần Kotlin để test quyết định

```kotlin
package com.example.notebook.links

sealed interface GateAction {
    data object ShowLogin : GateAction
    data class OpenNotes(
        val filter: NoteFilter
    ) : GateAction
    data object NoChange : GateAction
}

/**
 * Quy tắc trong một phiên navigation:
 * - đang signed-out: pending target duy nhất, Login một lần;
 * - link giống nhau lần hai: không push Login nữa;
 * - link khác trong lúc Login: last-link-wins, vẫn một Login;
 * - login thành công: tiêu thụ pending đúng một lần;
 * - cancel Login: xóa pending.
 *
 * Demo state machine, production cần restoration/session boundary.
 */
class AuthLinkGate(
    initialAuthenticated: Boolean
) {
    private var authenticated = initialAuthenticated
    private var awaitingLogin = false

    var pendingTarget: NotesLinkTarget? = null
        private set

    fun accept(target: NotesLinkTarget): GateAction {
        if (authenticated) {
            return GateAction.OpenNotes(target.filter)
        }

        // Last valid target wins trong phiên đang đăng nhập.
        pendingTarget = target

        if (awaitingLogin) {
            return GateAction.NoChange
        }

        awaitingLogin = true
        return GateAction.ShowLogin
    }

    fun onLoginSucceeded(): GateAction {
        authenticated = true
        awaitingLogin = false

        val target = pendingTarget
        pendingTarget = null

        return if (target == null) {
            GateAction.NoChange
        } else {
            GateAction.OpenNotes(target.filter)
        }
    }

    fun onLoginCancelled() {
        awaitingLogin = false
        pendingTarget = null
    }

    fun onLogout() {
        authenticated = false
        awaitingLogin = false
        pendingTarget = null
    }
}
```

### 6.4. Kết quả của reducer với U × 2

```text
gate = AuthLinkGate(initialAuthenticated=false)

accept(U)           -> ShowLogin
pending             -> Notes(UNREAD)

accept(U) lần 2     -> NoChange
pending             -> Notes(UNREAD), không có pending thứ 2

onLoginSucceeded()  -> OpenNotes(UNREAD)
pending             -> null

onLoginSucceeded() lần 2
                    -> NoChange
pending             -> null
```

**Giới hạn:** Reducer chưa gọi NavController; nó chỉ ra quyết định. Để chứng minh không có màn hình nhân đôi, **test thêm Navigation host thật** bằng `TestNavHostController` hoặc UI Automator. Từ `onLoginSucceeded()` lần hai trả NoChange là policy của ví dụ, không phải mô tả API auth server.

### 6.5. Hai URL khác nhau trong lúc Login

Giả sử:
1. U1 = `...?filter=unread`.
2. U2 = `...?filter=all` đến khi Login đang mở.

Policy minh họa **last-link-wins**: pending đổi thành ALL, Login không mở lần hai, sau auth app mở ALL. Đây là một **ca độc lập** với U×2 của bài chính. Một sản phẩm có thể chọn FIFO queue nhưng phải định nghĩa và kiểm tra cụ thể; không tự hiểu một yêu cầu cũ sẽ còn hợp lệ mãi.

### 6.6. Back từ Login là hủy pending

Nếu user nhấn Back trong khi đang Login:
- `onLoginCancelled` xóa pending.
- UI quay về Home hoặc previous app theo task/graph.
- Một lần login **thủ công khác** về sau không tự động replay U đã hủy.
- Nếu cần “đăng nhập thành công rồi đi đến màn hình cũ” khi người dùng *chỉ tạm gián đoạn*, phải có UX policy riêng, không lấy state cũ vô điều kiện.

## 7. Pending link và lifecycle restoration

### 7.1. ViewModel giữ state trong RAM là chưa đủ

Khi màn hình rotate:
- Activity có thể được tạo lại, ViewModel có thể tồn tại qua configuration change.
- NavController restore back stack.
- Pending target nên được giữ nếu người dùng vẫn ở flow Login và chưa hủy.

Khi system kill process:
- ViewModel RAM biến mất.
- `SavedStateHandle` có thể restore **small UI state** nếu process được hệ thống phục hồi theo SavedState contract, nhưng **không đảm bảo** sau mọi trường hợp, đặc biệt force-stop/uninstall/clear data.
- Session repository phải restore/validate auth trạng thái thật; không dùng `authenticated=true` đã cache trong UI để bypass.

### 7.2. SavedStateHandle chỉ giữ thông tin cần thiết

```kotlin
package com.example.notebook.links

import androidx.lifecycle.SavedStateHandle

class PendingLinkStore(
    private val handle: SavedStateHandle
) {
    private companion object {
        const val FILTER_KEY = "pending_note_filter"
    }

    fun replace(target: NotesLinkTarget) {
        handle[FILTER_KEY] = target.filter.wire
    }

    fun peek(): NotesLinkTarget? =
        handle.get<String>(FILTER_KEY)
            ?.let(NoteFilter::fromWire)
            ?.let(::NotesLinkTarget)

    fun consume(): NotesLinkTarget? {
        val target = peek()
        handle.remove<String>(FILTER_KEY)
        return target
    }

    fun clear() {
        handle.remove<String>(FILTER_KEY)
    }
}
```

**Lưu ý dùng chung:** Nếu dùng `AuthLinkGate` (state thuần) và `PendingLinkStore` (persistence) trong cùng ViewModel, chỉ nên có **một nguồn chân lý pending**. Tạo wrapper: khi `accept` ghi target hợp lệ thì đồng thời lưu; khi login success/cancel thì consume/clear. Khi restore, tạo lại gate state dựa trên pending store, session và NavController state một cách nhất quán, tránh chứa **hai pending targets không đồng bộ**.

### 7.3. Tránh reprocess intent sau recreation

Một Activity mới tạo lại từ saved state có thể vẫn chứa `intent.dataString` của link cũ. Nếu app parse `intent` mỗi `onCreate` bất kể `savedInstanceState`, nó có thể đẩy Login/Notes thêm lần nữa sau rotation.

Với một router **tự ingest URL**, cách minh họa:
- `onCreate(savedInstanceState)`: chỉ ingest initial intent như **sự kiện mới** nếu `savedInstanceState == null`; nếu restore thì dựa vào SavedStateHandle/NavController state.
- `onNewIntent(intent)`: ingest incoming intent **một lần**.
- Nếu app dùng Navigation `navDeepLink` auto, phối hợp theo **một điểm ingest duy nhất**; không xử lý song song custom và automatic.
- Không lấy `intent.hashCode()` hoặc hash URI làm identifier vĩnh viễn: hai user clicks giống URL vẫn là hai sự kiện, chỉ có navigation outcome được idempotent.

### 7.4. Race login callback và App Link thứ hai

Nếu callback login thành công và App Link mới đến gần như đồng thời:
- Xử lý event theo một **thứ tự được quy định** (ví dụ reducer trên Main hoặc actor/Mutex).
- Kiểm tra session state thực và pending current trước khi navigate.
- Chọn policy: link cuối đến **trước khi login commit** có được ưu tiên hay không? Với bài, giả định cả U×2 tới **trước** sự kiện login success.
- Nếu second link khác target tới **sau** success, đó là một navigation request mới hợp lệ, không phải “duplicate cần bỏ mãi”.

### 7.5. Khi người dùng chuyển account

Pending link chỉ yêu cầu **màn list unread**, không cho phép chỉ định account từ URL. Sau login vào A, Repository lấy A; sau logout/login B, Repository lấy B. Khi callback đến muộn:
- Không ghi dữ liệu vào account khác.
- Nếu account đổi trong lúc mở detail, clear state account-scoped theo policy.
- Không dùng saved filter để khôi phục note content của account cũ mà user mới không có quyền.
- Không log raw session token hoặc credential vào analytics/debug.

## 8. Chính sách Navigation Compose cho Back và chống màn hình trùng

### 8.1. Graph dự kiến

```text
Home (startDestination)
  |
  +--> Login                     (chỉ khi chưa đăng nhập)
  |
  +--> Notes(filter=unread)      (sau khi xác thực)
         |
         +--> Detail(noteId=N01)
```

**Policy của bài:** Khi login thành công, xóa Login và mọi màn phía trên Home rồi giữ đúng `Home → Notes(unread)`. Khi mở N01, stack thành `Home → Notes(unread) → Detail(N01)`. Back từ Detail dùng thao tác **pop** để phục hồi cùng entry Notes, không `navigate("notes/unread")` tạo bản sao. Back tiếp từ Notes về Home trong kịch bản warm-task.

### 8.2. Routes và chuyển action thành navigation

Tạo `NotesRoutes.kt`:

```kotlin
package com.example.notebook.navigation

import androidx.navigation.NavHostController
import com.example.notebook.links.GateAction
import com.example.notebook.links.NoteFilter

object Routes {
    const val HOME = "home"
    const val LOGIN = "login"
    const val NOTES_PATTERN = "notes/{filter}"
    const val DETAIL_PATTERN = "detail/{noteId}"

    fun notes(filter: NoteFilter): String =
        "notes/" + filter.wire

    fun detail(noteId: String): String =
        "detail/" + noteId
}

fun NavHostController.applyGateAction(action: GateAction) {
    when (action) {
        GateAction.NoChange -> Unit

        GateAction.ShowLogin -> {
            if (currentBackStackEntry?.destination?.route != Routes.LOGIN) {
                navigate(Routes.LOGIN) {
                    launchSingleTop = true
                }
            }
        }

        is GateAction.OpenNotes -> {
            navigate(Routes.notes(action.filter)) {
                // Graph của bài có Home làm startDestination.
                popUpTo(Routes.HOME) {
                    inclusive = false
                }
                launchSingleTop = true
            }
        }
    }
}
```

**Vì sao không chỉ dùng `launchSingleTop`?** Nếu ở `Detail(N01)` rồi lại nhận link Notes, Notes không ở đỉnh; `launchSingleTop` **không** xóa Detail và có thể đẩy thêm Notes. `popUpTo(Home)` theo policy bài bảo đảm không còn các màn cũ trên Home. Nhưng khi user chỉ **nhấn Back** từ Detail, không gọi `applyGateAction(OpenNotes)`; Navigation Back tự pop về Notes ban đầu nên filter không bị reset.

### 8.3. Back khác Up và khác launcher/task behavior

| Tình huống | Điều người dùng mong đợi trong bài | Điều cần kiểm tra |
| --- | --- | --- |
| Back từ Detail | Quay lại Notes(unread) | Đúng filter và N01/N03, không mở lại Login |
| Back từ Notes | Về Home trong **warm-task** | Không còn Notes/ Login bản sao |
| Back từ Login (hủy) | Trở về Home | Xóa pending URL; login sau không tự mở link cũ |
| Up từ Detail | Đi lên Notes | Có thể giống Back ở đây nhưng concept khác |
| External implicit App Link từ browser | Có thể Back về browser/previous task | Kiểm task flags và Navigation behavior; là test riêng |
| Back khi IME đang mở | Có thể đóng bàn phím trước | Không coi lần Back đóng IME là pop navigation |
| Predictive Back gesture | UI có thể animation khi Back | Vẫn cần kiểm logical destination sau gesture |

Android tài liệu phân biệt Back theo task đối với implicit deep links khi có/không `FLAG_ACTIVITY_NEW_TASK`. **Không áp cùng một assertion Home cho mọi cách mở URL**. Test ca này đặt bối cảnh warm task rõ ràng, rồi bổ sung test cold external link độc lập.

## 9. Filter phải thuộc route và dữ liệu, không chỉ màu chip

### 9.1. Fixture có cả account A và B

```kotlin
package com.example.notebook.notes

data class NoteCard(
    val accountId: String,
    val noteId: String,
    val title: String,
    val isRead: Boolean
)

val demoNotes = listOf(
    NoteCard("A", "N01", "Kotlin cơ bản", false),
    NoteCard("A", "N02", "Room migration", true),
    NoteCard("A", "N03", "Jetpack Compose", false),
    NoteCard("B", "N01", "Ghi chú riêng của B", false)
)
```

Cố ý trùng `noteId=N01` ở A và B: test phải phát hiện lọc theo `noteId` nhưng quên account là sai.

### 9.2. Reference model thuần Kotlin

```kotlin
package com.example.notebook.notes

import com.example.notebook.links.NoteFilter

fun filterNotes(
    all: List<NoteCard>,
    accountId: String,
    filter: NoteFilter
): List<NoteCard> =
    all.filter { it.accountId == accountId }
        .filter {
            filter == NoteFilter.ALL || !it.isRead
        }
        .sortedBy { it.noteId }
```

Với `filterNotes(demoNotes,"A",UNREAD)`, kết quả là **N01, N03** theo thứ tự. Trong app thật, lọc theo account và `isRead` ngay tại Room DAO/Repository để giảm dữ liệu và không đưa notes B vào memory của UI A.

### 9.3. Composable có semantics dễ assert

```kotlin
package com.example.notebook.notes

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import com.example.notebook.links.NoteFilter

@Composable
fun FilteredNotesScreen(
    accountId: String,
    filter: NoteFilter,
    notes: List<NoteCard>,
    onOpenNote: (String) -> Unit
) {
    val visible = filterNotes(notes, accountId, filter)

    Column(modifier = Modifier.testTag("notes_screen")) {
        Text(
            text = if (filter == NoteFilter.UNREAD) {
                "Bộ lọc: Chưa đọc"
            } else {
                "Bộ lọc: Tất cả"
            },
            modifier = Modifier.testTag("filter_label")
        )

        Text(
            text = "Số ghi chú: " + visible.size,
            modifier = Modifier.testTag("notes_count")
        )

        visible.forEach { note ->
            Button(
                onClick = { onOpenNote(note.noteId) },
                modifier = Modifier
                    .padding(4.dp)
                    .testTag("note_" + note.noteId)
            ) {
                Text(note.title)
            }
        }
    }
}
```

Đây là UI fixture dùng `Column` để cả hai dòng luôn nằm trong semantics tree; danh sách lớn nên dùng `LazyColumn` với stable keys và kiểm thử scroll đúng. Một test `assertDoesNotExist` trên lazy item **ngoài viewport** không chứng minh nó bị filter. Kiểm chứng filter qua Repository/Room query và tập kết quả, không chỉ ảnh chụp màn hình.

### 9.4. Assert đủ cả label, count và item identity

| Assertion | Nó chứng minh | Chưa chứng minh |
| --- | --- | --- |
| `filter_label="Bộ lọc: Chưa đọc"` | UI nhận filter từ route | Dữ liệu chưa chắc lọc đúng |
| `notes_count="Số ghi chú: 2"` | Có hai dòng của fixture | Có thể là hai dòng sai |
| N01/N03 visible, N02 không có | UI lọc đúng fixture A | Room SQL và backend auth |
| B/N01 không hiển thị | Không lộ nội dung B trong UI fixture | Không thay backend authorization |
| Back rồi vẫn là unread/N01/N03 | Navigation state không bị reset | Domain verification thật |

**Cần kiểm tra lại các assertions sau Back**, không chỉ ngay sau login; lỗi thường xuất hiện khi destination được dựng lại và filter default về ALL.

## 10. Bốn màn hình cho NavHost test

### 10.1. Các Composable độc lập, nhận callbacks

```kotlin
package com.example.notebook.navigation

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun HomeScreen() {
    Text(
        "Trang chủ sổ tay",
        modifier = Modifier.testTag("home_screen")
    )
}

@Composable
fun LoginScreen(
    onDemoLogin: () -> Unit,
    onCancel: () -> Unit
) {
    Column(modifier = Modifier.testTag("login_screen")) {
        Text("Đăng nhập để xem ghi chú")

        Button(
            onClick = onDemoLogin,
            modifier = Modifier.testTag("login_submit")
        ) {
            Text("Đăng nhập thử nghiệm")
        }

        Button(
            onClick = onCancel,
            modifier = Modifier.testTag("login_cancel")
        ) {
            Text("Để sau")
        }
    }
}

@Composable
fun DetailScreen(
    noteId: String,
    onNavigateUp: () -> Unit
) {
    Column(modifier = Modifier.testTag("detail_screen")) {
        Text("Chi tiết: " + noteId)
        Button(onClick = onNavigateUp) {
            Text("Đi lên")
        }
    }
}
```

`onDemoLogin` là **fake authentication event**; app thật phải hoàn tất xác thực server/session trước khi gọi `onLoginSucceeded`. Nút “Đi lên” chỉ test **Up**; để kiểm Back của Android, test phải gửi **Back hệ thống** hoặc gọi `NavController.popBackStack` theo đúng boundary, không giả hai hành động luôn giống nhau.

### 10.2. NavHost nhận NavController qua tham số

```kotlin
package com.example.notebook.navigation

import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import com.example.notebook.links.NoteFilter
import com.example.notebook.notes.FilteredNotesScreen
import com.example.notebook.notes.NoteCard

@Composable
fun NotebookNavHost(
    navController: NavHostController,
    currentAccountId: () -> String?,
    notes: List<NoteCard>,
    onDemoLogin: () -> Unit,
    onLoginCancelled: () -> Unit
) {
    NavHost(navController, startDestination = Routes.HOME) {
        composable(Routes.HOME) { HomeScreen() }

        composable(Routes.LOGIN) {
            val cancelLogin: () -> Unit = {
                onLoginCancelled()
                navController.popBackStack()
                Unit
            }

            // Back hệ thống phải hủy pending link, không chỉ pop Login.
            BackHandler { cancelLogin() }

            LoginScreen(
                onDemoLogin = onDemoLogin,
                onCancel = cancelLogin
            )
        }

        composable(
            route = Routes.NOTES_PATTERN,
            arguments = listOf(
                navArgument("filter") {
                    type = NavType.StringType
                }
            )
        ) { entry ->
            val filter = NoteFilter.fromWire(
                entry.arguments?.getString("filter").orEmpty()
            )

            if (filter == null) {
                HomeScreen() // Fail closed cho route không hợp lệ.
            } else {
                FilteredNotesScreen(
                    accountId = currentAccountId().orEmpty(),
                    filter = filter,
                    notes = notes,
                    onOpenNote = { id ->
                        navController.navigate(Routes.detail(id))
                    }
                )
            }
        }

        composable(
            route = Routes.DETAIL_PATTERN,
            arguments = listOf(
                navArgument("noteId") {
                    type = NavType.StringType
                }
            )
        ) { entry ->
            DetailScreen(
                noteId = entry.arguments
                    ?.getString("noteId")
                    .orEmpty(),
                onNavigateUp = {
                    navController.popBackStack()
                }
            )
        }
    }
}
```

Mẫu `DetailScreen` chỉ hiển thị ID để test navigation. **Không load note thật theo `noteId` đơn độc**: tầng Repository phải xác thực `accountId` + `noteId` khi lấy dữ liệu. Với URL filter hợp lệ nhưng session không còn quyền, UI chuyển về Login/unauthorized theo policy thay vì show dữ liệu cũ.

### 10.3. Vì sao không truyền NavController vào tất cả màn hình?

Tách callback:
- `FilteredNotesScreen` có thể được test độc lập bằng `onOpenNote = { clicked += it }`.
- `NotebookNavHost` được kiểm bằng `TestNavHostController`.
- Activity App Links được kiểm qua Intent + UI Automator/ADB.
- Đổi navigation framework sau này không phá hết UI.

Android Developers khuyến nghị thiết kế như vậy cho Navigation Compose testing.

## 11. Activity nhận URL đúng một lần trong từng đường lifecycle

### 11.1. onCreate, onNewIntent và onResume

- `onCreate` xử lý **initial intent** của Activity mới.
- `onNewIntent` xử lý intent mới nếu instance được tái sử dụng theo launchMode/flags.
- `onResume` **không** đại diện cho một link click mới; không tự ingest `activity.intent` mỗi lần resume.
- Với `launchMode=standard`, link thứ hai có thể tạo Activity instance khác, nên một reducer giữ trong ViewModel instance trước không tự chống duplicate **xuyên hai Activity instances**.
- Với `singleTop` hoặc `FLAG_ACTIVITY_SINGLE_TOP`, khi MainActivity đang là top, `onNewIntent` có thể nhận U thứ hai; **không đảm bảo reuse** nếu nó không top.

### 11.2. Integration sketch ở MainActivity

```kotlin
package com.example.notebook

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.example.notebook.links.LinkHostViewModel

class MainActivity : ComponentActivity() {

    // Cần factory/Hilt do ViewModel có SessionSource.
    private val linkHost by viewModels<LinkHostViewModel>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            // Cần nối notes/session/auth dependencies theo dự án.
            NotebookRoot(linkHost)
        }

        // Không xử lý lại initial intent khi restore state.
        if (savedInstanceState == null) {
            ingestViewIntent(intent)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        ingestViewIntent(intent)
    }

    private fun ingestViewIntent(intent: Intent?) {
        if (intent?.action != Intent.ACTION_VIEW) return
        linkHost.onIncomingUrl(intent.dataString)
    }
}
```

**Đây là integration sketch**, không phải file compile nguyên trạng: `NotebookRoot` còn cần tham số fixture/auth/Repository, `LinkHostViewModel` cần factory và imports app thật. Mẫu cố ý không gọi `NavController.handleDeepLink` cùng lúc với custom `onIncomingUrl`. Khi sử dụng Navigation `navDeepLink` tự động, phải thiết kế **một** entrypoint, tránh double handling.

### 11.3. Vì sao setIntent không thay navigate?

`setIntent(intent)` cập nhật intent hiện tại được trả về bởi `activity.intent`, **không** tự chọn destination trong NavHost. Router cần đọc `dataString`, parse/validate, chuyển cho auth gate. Nếu trong `onResume` bạn đọc lại intent và gọi navigate lần nữa, một click U có thể bị xử lý hai lần mà không hề có click thứ hai.

### 11.4. Nếu muốn bảo đảm cùng Activity top cho test

Với ca warm-task trong bài, test harness có thể:
- Mở Home Activity trước.
- Gửi `ACTION_VIEW` với `FLAG_ACTIVITY_SINGLE_TOP` **chỉ trong variant kiểm test reuse**.
- Gửi lại U lần hai khi MainActivity còn top (Login là Compose destination trong cùng Activity).
- Assert `onNewIntent` nhận intent mới, không tạo Login thứ hai.

Nhưng **bộ E2E chính thức** cần thêm một case bằng browser/URL verified thực và một case `standard`, vì product phải xử lý không chỉ một tổ hợp flags.

## 12. ViewModel gửi lệnh điều hướng và nhận ACK

### 12.1. Vì sao cần command bền trong thời gian host chưa subscribe?

Khi Activity nhận `onCreate` trước khi Composable root hoàn tất đăng ký observer, `MutableSharedFlow(replay=0)` có thể mất event. Một lựa chọn là `StateFlow` giữ **command chưa xử lý** và chỉ xóa sau khi host ACK.

```kotlin
package com.example.notebook.links

data class NavigationCommand(
    val sequence: Long,
    val action: GateAction
)
```

Đây là slot **last-link-wins**, phù hợp hai U giống nhau. Nếu sản phẩm muốn queue nhiều yêu cầu khác nhau, cần thiết kế queue/actor/ack khác; không biến một slot thành bảo đảm “mọi link đều được xử lý”.

### 12.2. Host ViewModel với SavedStateHandle

```kotlin
package com.example.notebook.links

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

interface SessionSource {
    val currentAccountId: String?
}

class LinkHostViewModel(
    handle: SavedStateHandle,
    private val session: SessionSource
) : ViewModel() {

    private val pending = PendingLinkStore(handle)

    private val internalCommand =
        MutableStateFlow<NavigationCommand?>(null)

    val command: StateFlow<NavigationCommand?> =
        internalCommand

    private var nextSequence = 0L
    private var waitingForLogin = pending.peek() != null

    fun onIncomingUrl(raw: String?) {
        val result = NotesLinkParser.parse(raw)
        val target =
            (result as? LinkParseResult.Accepted)?.target
                ?: return

        if (session.currentAccountId == null) {
            pending.replace(target)

            if (!waitingForLogin) {
                waitingForLogin = true
                publish(GateAction.ShowLogin)
            }
        } else {
            publish(GateAction.OpenNotes(target.filter))
        }
    }

    fun onLoginSucceeded() {
        // SessionRepository đã commit account hợp lệ trước.
        if (session.currentAccountId == null) return

        waitingForLogin = false

        pending.consume()?.let { target ->
            publish(GateAction.OpenNotes(target.filter))
        }
    }

    fun onLoginCancelled() {
        waitingForLogin = false
        pending.clear()
    }

    fun onLogout() {
        waitingForLogin = false
        pending.clear()
        internalCommand.value = null
    }

    fun ack(sequence: Long) {
        if (internalCommand.value?.sequence == sequence) {
            internalCommand.value = null
        }
    }

    private fun publish(action: GateAction) {
        if (action == GateAction.NoChange) return

        nextSequence++
        internalCommand.value = NavigationCommand(
            sequence = nextSequence,
            action = action
        )
    }
}
```

**Giới hạn cụ thể:**
- `by viewModels<LinkHostViewModel>()` cần DI/Factory cung cấp `SessionSource`; không tự compile chỉ bằng default constructor. App Hilt có thể dùng `@HiltViewModel`/`@Inject` sau khi setup.
- `PendingLinkStore` là nơi lưu target qua một số lần recreation; `waitingForLogin` phải reconcile với NavController/backstack khi restore.
- `StateFlow` command nằm trong RAM, không tự restore sau mọi kiểu process death; pending target trong `SavedStateHandle` chỉ có contract saved state, không đảm bảo qua force-stop.
- `onIncomingUrl` cần gọi từ Main thread/serialized event pipeline hoặc dùng Mutex/actor nếu có nhiều thread gửi đồng thời.
- Khi login bị hủy bằng **system Back**, host phải gọi cleanup pending; nút “Để sau” của ví dụ đã làm, nhưng predictive Back/system Back cần thêm lifecycle/backstack observer hoặc custom BackHandler đúng policy.
- `nextSequence` reset sau process death; ACK chỉ so sánh với command của instance hiện tại, không dùng sequence làm ID bảo mật xuyên phiên.

### 12.3. Root Compose là điểm duy nhất gọi NavController

```kotlin
package com.example.notebook.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.compose.rememberNavController
import com.example.notebook.links.LinkHostViewModel
import com.example.notebook.notes.NoteCard

@Composable
fun NotebookRoot(
    linkHost: LinkHostViewModel,
    notesForDemo: List<NoteCard>,
    currentAccountId: () -> String?,
    onDemoLogin: () -> Unit
) {
    val navController = rememberNavController()
    val command by linkHost.command.collectAsStateWithLifecycle()

    NotebookNavHost(
        navController = navController,
        currentAccountId = currentAccountId,
        notes = notesForDemo,
        onDemoLogin = onDemoLogin,
        onLoginCancelled = linkHost::onLoginCancelled
    )

    LaunchedEffect(command?.sequence, navController) {
        val next = command ?: return@LaunchedEffect

        navController.applyGateAction(next.action)
        linkHost.ack(next.sequence)
    }
}
```

**Thứ tự:** NavHost dựng graph, `LaunchedEffect` xử lý lệnh sau composition. Không gọi `navigate` trực tiếp từ thân Composable. Trong production, `NotebookRoot` phải được cấp dữ liệu session/note thật thay vì fixture, và auth success callback phải gọi `linkHost.onLoginSucceeded()` **sau khi session repository xác nhận**. Một test Navigation phải bảo đảm controller đã có graph trước khi phát command.

### 12.4. Đăng nhập thật có các bước khác nút demo

1. User submit credentials qua auth layer bảo mật; UI hiện Loading.
2. Backend/session provider trả thành công và cập nhật `currentAccountId=A`.
3. Mới gọi `onLoginSucceeded`.
4. Pending Notes(unread) được tiêu thụ **một lần**.
5. Root nhận `OpenNotes(UNREAD)`, pop Login và mở Notes.
6. Command được ACK.
7. Notes VM query Room theo A và filter.
8. Nếu login thất bại: giữ Login/pending, không phát OpenNotes.
9. Nếu user Cancel hoặc logout: clear pending theo policy.

Không lấy kết quả click nút Submit làm bằng chứng login thành công khi backend còn pending.

## 13. Room, ViewModel và bảo toàn filter qua Back

### 13.1. DAO nên lọc theo account và isRead ngay tại truy vấn

```kotlin
package com.example.notebook.storage

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(primaryKeys = ["accountId", "noteId"])
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val isRead: Boolean
)

@Dao
interface NotesDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(note: NoteEntity)

    @Query(
        "SELECT * FROM NoteEntity " +
            "WHERE accountId = :accountId AND isRead = 0 " +
            "ORDER BY noteId ASC"
    )
    fun observeUnread(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM NoteEntity " +
            "WHERE accountId = :accountId " +
            "ORDER BY noteId ASC"
    )
    fun observeAll(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM NoteEntity " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "LIMIT 1"
    )
    suspend fun findById(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
```

Mọi `NoteEntity` phải gắn account thật; `NoteId` đơn lẻ không đủ xác minh quyền xem. Trong app thật, có thể dùng thêm tenant ID, ownership và backend authorization; UI filter không thay security checks.

### 13.2. Đưa filter tới ViewModel có vòng đời đúng

Khi Navigation route là `notes/unread`, `NavBackStackEntry.arguments["filter"]` chứa `unread`; màn hình hoặc destination-scoped ViewModel có thể nhận và chuẩn hóa thành `NoteFilter.UNREAD`. ViewModel/Repository nên:
- Dùng `Flow<List<NoteEntity>>` từ DAO tương ứng.
- Tạo `StateFlow<NotesUiState>` để Compose `collectAsStateWithLifecycle()`.
- Không hardcode default `ALL` trong mọi lần `onResume`.
- Khi user đổi filter trong UI, thay route/state một cách có chủ sở hữu thay vì chỉ đổi một local Boolean.
- Nếu account đổi, cancel observation account cũ rồi đăng ký account mới; không để cached list của A xuất hiện dưới session B.
- Nếu user vào Detail và Back, entry Notes cũ còn filter argument, điều hướng phải **pop**, không tạo Notes entry mới.

### 13.3. Vì sao nhớ filter bằng remember chưa đủ?

`remember { mutableStateOf(NoteFilter.UNREAD) }` chỉ sống theo composition instance. Khi Activity/route/entry được tạo lại, state có thể khởi tạo lại. `rememberSaveable` giúp với một số UI state, nhưng với bộ lọc do App Link chỉ định, **route/`SavedStateHandle` là input rõ ràng hơn**. Đừng để hai nguồn sự thật đối lập: route nói unread nhưng chip/filter local nói all.

### 13.4. Filter không phải server-side authorization

`filter=unread` là một **yêu cầu hiển thị**, không phải token hay quyền đọc. Không cho parameter:
- quyết định account đang đăng nhập;
- tự chọn tenant của người khác;
- bypass note private/archive policy;
- tạo HTTP query truy xuất tùy ý không được validate;
- thay đổi backend state chỉ bằng GET URL.

Nếu backend cần lọc, gửi giá trị đã parse trong enum, kèm session auth thật và server kiểm tra access control.

## 14. ADB: xác minh App Links trước khi thử UI

### 14.1. Hai giai đoạn không được nhập làm một

**Giai đoạn A — verified domain:**
1. Dùng miền HTTPS thật do đội sở hữu (không phải `notes.example.test`).
2. Host `/.well-known/assetlinks.json` công khai đúng JSON/fingerprint.
3. Cài APK có package và certificate khớp.
4. Kiểm tra trạng thái verify trên thiết bị.
5. Click URL từ app/browser bên ngoài mà **không ép package** để xem Android chọn handler.

**Giai đoạn B — navigation/filter:**
1. Dùng ADB gửi `ACTION_VIEW` vào đúng package để ổn định handler trong test.
2. Gửi cùng URL hai lần; quan sát Login một lần.
3. Fake-auth vào A, mở list unread.
4. Mở N01, nhấn Back, verify N01/N03.
5. Nhấn Back lần nữa, verify Home.
6. Ghi rõ: B PASS **không kéo theo** A PASS.

### 14.2. Kiểm domain verification Android 12+

Thay `com.example.notebook` bằng applicationId bản test; lệnh sau chỉ chạy trên emulator/thiết bị thử nghiệm:

```bash
# Xem trạng thái App Links hiện tại:
adb shell pm get-app-links com.example.notebook

# Muốn test lại xác minh, reset user/domain state của test package:
adb shell pm set-app-links --package com.example.notebook 0 all

# Yêu cầu thiết bị xác minh lại:
adb shell pm verify-app-links --re-verify com.example.notebook

# Kiểm lại kết quả sau khi tác nhân xác minh hoàn tất:
adb shell pm get-app-links com.example.notebook
```

**Diễn giải:** `verified` là kết quả thiết bị xác minh domain. `none` có thể do agent chưa hoàn tất; trạng thái khác không nhất thiết là lỗi filter UI. Các lệnh/đầu ra thay đổi theo API level, user profile và cài đặt mặc định; không dùng kết quả của một thiết bị để kết luận toàn bộ người dùng.

Không chạy lệnh reset domain preference trên thiết bị cá nhân của người dùng production; nó thay đổi app-link resolution state và có thể ảnh hưởng trải nghiệm.

### 14.3. Gửi U hai lần bằng ADB

Đối với bài test handler, sau khi đã thay domain nếu cần, dùng lệnh có package để tránh browser chiếm request:

```bash
adb shell am start -W \
  -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://notes.example.test/notes?filter=unread" \
  -p com.example.notebook

# Gửi LẦN THỨ HAI, URL y hệt:
adb shell am start -W \
  -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://notes.example.test/notes?filter=unread" \
  -p com.example.notebook
```

Ký hiệu `\` nối dòng là cú pháp **shell POSIX**, không chạy nguyên trạng trong PowerShell 5.1 trên Windows. Lệnh một dòng thích hợp:

```text
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://notes.example.test/notes?filter=unread" -p com.example.notebook
```

Chạy **lệnh một dòng này hai lần riêng biệt** để tạo hai lượt external intent. Phần `-p com.example.notebook` giới hạn resolver vào package nên **không xác minh domain**; ca mở URL bằng browser thật phải bỏ `-p` và phải chuẩn bị verified domain.

### 14.4. Nếu muốn test riêng onNewIntent khi Activity đang ở top

Dùng một variant có `singleTop` hoặc thêm cờ `Intent.FLAG_ACTIVITY_SINGLE_TOP` (= `0x20000000`) trong ADB intent:

```text
adb shell am start -W -f 0x20000000 -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://notes.example.test/notes?filter=unread" -p com.example.notebook
```

Trong test này phải bảo đảm MainActivity đang ở **đỉnh Activity stack**, còn Login chỉ là một composable destination. Nếu không, có thể tạo MainActivity mới dù đã đặt singleTop. **Không** suy từ lệnh này rằng user click link từ mọi browser đều đi qua `onNewIntent`.

### 14.5. ADB gửi Back

Sau khi người dùng hoặc UI test mở N01:

```bash
adb shell input keyevent KEYCODE_BACK
```

Hoặc `adb shell input keyevent 4`. Cần bảo đảm bàn phím, dialog hoặc permission sheet đã đóng; nếu IME đang mở, một Back có thể chỉ đóng IME, không pop Detail. Vì vậy instrumentation/UI Automator có khả năng chờ UI mong đợi và phát hiện failed state đáng tin cậy hơn việc gửi Back rồi nhìn màn hình bằng mắt.

### 14.6. Phân biệt package-targeted intent và App Link thật

| Lệnh/tác vụ | Kiểm tra tốt | Không chứng minh |
| --- | --- | --- |
| `am start ... -p PACKAGE` | Manifest match + handler trong app/package | Website association verified |
| `am start ... -n PACKAGE/.MainActivity` | Activity code được chạy trực tiếp | Intent filter/verified App Link match |
| `pm get-app-links` | Trạng thái verified/user selection của domain | Filter/auth/Back UI |
| Click link từ browser/chat app | Resolver + đường launch thực | Room query/filter internal đủ sâu |
| `UiDevice.pressBack()` | Android-level Back của test | Up behavior nếu Up là toolbar riêng |

### 14.7. Android 15+ Dynamic App Links

Dynamic App Links trên Android 15+ có thể refine đường dẫn/query bằng `assetlinks.json`, theo contract phiên bản OS/Google services. Android 14 trở xuống dựa vào static intent filters và không áp dynamic rules như Android 15+. Dù rule phía website chặn một URL, app vẫn phải validate ở tầng parse để phòng intent bị gửi trực tiếp vào Activity. Trên Android 17+ tài liệu có công cụ `am start --debug-link` phục vụ chẩn đoán resolution; **không giả công cụ này luôn có trên Android 14/15/16**.

## 15. Chọn đúng loại kiểm thử cho từng điều kiện

| Loại test | Hỗ trợ | Chưa bao phủ |
| --- | --- | --- |
| **JVM unit test parser** | URL đúng/sai, canonical target, duplicate query | Android intent filter/URL resolver |
| **JVM reducer test** | Hai U -> ShowLogin rồi NoChange, Login success consume once | Back stack thật |
| **Repository fake filter test** | A/N01+N03, không N02/B/N01 | SQL Room/invalidation |
| **Compose screen test** | Chip/rows/click callback | Navigation stack thật, external intents |
| **Navigation Compose test** | `TestNavHostController`, `popUpTo`, route/back/filter | Verified App Links, task-level Back |
| **Room instrumentation** | SQL account filter/Flow emissions | Browser intent/session |
| **UI Automator E2E** | Hai lượt Intent + login UI + hardware Back | Website verification nếu ép package |
| **Verified App Links browser test** | Domain association + resolver + task behavior | Logic data nếu không assert Room/rows |
| **Network/auth integration** | Session/authorization/expiry | Tất cả gesture/UI nuances |

Chiến lược hợp lý là **đáy nhiều unit tests, giữa vài navigation/instrumentation tests, trên cùng một số E2E domain thật**. Đừng làm một test E2E duy nhất chịu mọi thứ rồi khó chẩn đoán lỗi khi CI fail.

## 16. Unit test URL parser

### 16.1. Chạy trong src/test, không cần emulator

Tạo `NotesLinkParserTest.kt`:

```kotlin
package com.example.notebook.links

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class NotesLinkParserTest {
    private val base =
        "https://notes.example.test/notes?filter="

    @Test
    fun unreadLinkReturnsCanonicalTarget() {
        val result = NotesLinkParser.parse(base + "unread")

        assertEquals(
            LinkParseResult.Accepted(
                NotesLinkTarget(NoteFilter.UNREAD)
            ),
            result
        )
    }

    @Test
    fun allLinkIsDifferentTarget() {
        val result = NotesLinkParser.parse(base + "all")
        assertEquals(
            LinkParseResult.Accepted(
                NotesLinkTarget(NoteFilter.ALL)
            ),
            result
        )
    }

    @Test
    fun rejectsHostSpoof() {
        val result = NotesLinkParser.parse(
            "https://notes.example.test.attacker.org" +
                "/notes?filter=unread"
        )
        assertTrue(result is LinkParseResult.Rejected)
    }

    @Test
    fun rejectsInsecureHttp() {
        assertTrue(
            NotesLinkParser.parse(
                "http://notes.example.test/notes?filter=unread"
            ) is LinkParseResult.Rejected
        )
    }

    @Test
    fun rejectsDuplicateFilterValues() {
        assertTrue(
            NotesLinkParser.parse(
                "https://notes.example.test/notes" +
                    "?filter=unread&filter=all"
            ) is LinkParseResult.Rejected
        )
    }

    @Test
    fun rejectsUnknownFilter() {
        assertTrue(
            NotesLinkParser.parse(base + "secret") is
                LinkParseResult.Rejected
        )
    }

    @Test
    fun nullOrMalformedUrlDoesNotCrash() {
        assertTrue(
            NotesLinkParser.parse(null) is
                LinkParseResult.Rejected
        )
        assertTrue(
            NotesLinkParser.parse("https://%") is
                LinkParseResult.Rejected
        )
    }

    @Test
    fun canonicalKeyIsStableForSameLogicalTarget() {
        val first = NotesLinkTarget(NoteFilter.UNREAD)
        val second = NotesLinkTarget(NoteFilter.UNREAD)

        assertEquals(first.canonicalKey, second.canonicalKey)
        assertEquals("notes:unread", first.canonicalKey)
    }
}
```

**Test có gì và chưa có gì?** Test validate URI contract, không chứng minh `assetlinks.json` hợp lệ hoặc máy sẽ mở app khi click website. Test không cần Room/Compose nên chạy nhanh ở JVM.

### 16.2. Case fuzz/edge bổ sung

Bổ sung test:
- `...?filter=UNREAD` nếu contract case-sensitive thì phải từ chối.
- `...?filter=%75nread` được URL-decode thành `unread` theo parser.
- `...?filter=unread&tracking=1`: bài **từ chối**, vì contract chỉ nhận đúng một tham số. Nếu app thật cho analytics tracking, cần allowlist riêng.
- `...?filter=%GG`: malformed percent encoding bị từ chối.
- `...?filter=unread#x`: fragment không hỗ trợ.
- Host letter case khác có thể được so sánh case-insensitive, nhưng **đừng** cho phép host suffix giả mạo.
- `URI` chứa userinfo, port tùy ý hoặc path khác phải bị từ chối.

Mục tiêu của fuzz test là đảm bảo URL không crash/điều hướng tới màn bảo vệ trái phép, không phải thay cơ chế auth.

## 17. Unit test auth gate: chính xác hai lượt cùng U

### 17.1. Test reducer đúng timeline

```kotlin
package com.example.notebook.links

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AuthLinkGateTest {
    private val unread = NotesLinkTarget(NoteFilter.UNREAD)

    @Test
    fun twoSameLinksNeedOneLoginAndOneDestination() {
        val gate = AuthLinkGate(initialAuthenticated = false)

        assertEquals(
            GateAction.ShowLogin,
            gate.accept(unread)
        )
        assertEquals(unread, gate.pendingTarget)

        // Lượt U thứ 2 không mở thêm Login.
        assertEquals(
            GateAction.NoChange,
            gate.accept(unread)
        )
        assertEquals(unread, gate.pendingTarget)

        assertEquals(
            GateAction.OpenNotes(NoteFilter.UNREAD),
            gate.onLoginSucceeded()
        )
        assertNull(gate.pendingTarget)

        // Không tự consume đích thêm lần nữa.
        assertEquals(
            GateAction.NoChange,
            gate.onLoginSucceeded()
        )
    }

    @Test
    fun differentLinkWhileLoginUsesLastValidTarget() {
        val gate = AuthLinkGate(initialAuthenticated = false)

        gate.accept(unread)
        assertEquals(
            GateAction.NoChange,
            gate.accept(NotesLinkTarget(NoteFilter.ALL))
        )

        assertEquals(
            GateAction.OpenNotes(NoteFilter.ALL),
            gate.onLoginSucceeded()
        )
    }

    @Test
    fun cancellingLoginDropsOldTarget() {
        val gate = AuthLinkGate(initialAuthenticated = false)
        gate.accept(unread)
        gate.onLoginCancelled()

        assertNull(gate.pendingTarget)
        assertEquals(
            GateAction.NoChange,
            gate.onLoginSucceeded()
        )
    }

    @Test
    fun signedInLinkDoesNotOpenLogin() {
        val gate = AuthLinkGate(initialAuthenticated = true)

        assertEquals(
            GateAction.OpenNotes(NoteFilter.UNREAD),
            gate.accept(unread)
        )
        assertNull(gate.pendingTarget)
    }

    @Test
    fun logoutClearsPendingLink() {
        val gate = AuthLinkGate(initialAuthenticated = false)
        gate.accept(unread)
        gate.onLogout()
        assertNull(gate.pendingTarget)
    }
}
```

### 17.2. Giá trị của test thuần

Test trên xác minh **idempotence của logic auth gate**, nhưng không xác minh:
- NavController có hai `Login` entries hay không;
- `onNewIntent` có thực sự được gọi;
- user Back từ Detail có filter đúng không;
- account A có đúng hai note trong Room không.

Do đó bắt buộc có test ở những tầng tiếp theo.

### 17.3. Cảnh báo fake auth trong bài

`AuthLinkGate.onLoginSucceeded()` ở unit test mô phỏng một sự kiện đã xác thực. Trong sản phẩm, chỉ gọi khi session repository đã nhận và kiểm chứng auth result; nếu backend trả error/expired token, pending vẫn chờ hoặc user chọn hủy. Không “chạy thử login success” bằng cách đặt userId=A vào ViewModel mà không có session thật trong production.

## 18. Unit test filter và account isolation

### 18.1. Test reference model độc lập

```kotlin
package com.example.notebook.notes

import com.example.notebook.links.NoteFilter
import org.junit.Assert.assertEquals
import org.junit.Test

class NotesFilterTest {

    @Test
    fun unreadFilterReturnsOnlyAUnreadNotesInOrder() {
        val result = filterNotes(
            demoNotes,
            accountId = "A",
            filter = NoteFilter.UNREAD
        )
        assertEquals(
            listOf("N01", "N03"),
            result.map { it.noteId }
        )
        assertEquals(
            listOf("Kotlin cơ bản", "Jetpack Compose"),
            result.map { it.title }
        )
    }

    @Test
    fun allFilterShowsAReadAndUnread() {
        val result = filterNotes(
            demoNotes,
            accountId = "A",
            filter = NoteFilter.ALL
        )
        assertEquals(
            listOf("N01", "N02", "N03"),
            result.map { it.noteId }
        )
    }

    @Test
    fun accountBWithSameNoteIdIsIsolated() {
        val result = filterNotes(
            demoNotes,
            accountId = "B",
            filter = NoteFilter.UNREAD
        )
        assertEquals(1, result.size)
        assertEquals(
            "Ghi chú riêng của B",
            result.single().title
        )
    }
}
```

### 18.2. Phát hiện “filter chip đúng nhưng data sai”

Một UI có thể hiển thị `Bộ lọc: Chưa đọc` nhưng luôn dùng `observeAll` trong DAO; test chỉ assert label sẽ pass giả. Kết hợp:
- unit test `filterNotes`;
- Room test `observeUnread("A")`;
- Compose test labels + row identities;
- Back test render lại labels + row identities.

### 18.3. Đặc tính riêng của Room Flow

Room `Flow` là nguồn dữ liệu theo SQL/transaction, không được điều khiển hoàn toàn bởi Compose test frame clock. Khi test Room thật, dùng database in-memory và `suspend DAO`/`Flow.first` hoặc Turbine để chờ emissions. `composeTestRule.waitForIdle` không chứng minh Room query đã hoàn tất nếu upstream làm việc ngoài Compose test scheduler.

## 19. Navigation Compose UI test: kiểm Back và filter cùng entry

### 19.1. Dependency kiểm thử

Kiểm tra các dependency tương thích với version catalog của project:

```kotlin
dependencies {
    // Compose UI instrumentation tests:
    androidTestImplementation(
        "androidx.compose.ui:ui-test-junit4:<compose-version>"
    )
    // Navigation Compose test controller:
    androidTestImplementation(
        "androidx.navigation:navigation-testing:<navigation-version>"
    )
    androidTestImplementation(
        "androidx.test.ext:junit:<androidx-test-version>"
    )
    // Có thể cần các dependencies test Activity / AndroidX Core
    // theo cấu hình module.
}
```

`<...-version>` là **placeholder**, không copy nguyên vào Gradle. Chọn phiên bản tương thích với Compose BOM/Kotlin/Navigation hiện có. Với `createComposeRule` và debug/test setup có thể cần `ui-test-manifest` theo cấu hình.

### 19.2. TestNavHostController và ComposeNavigator

Tạo `src/androidTest/java/com/example/notebook/navigation/RepeatedLinkNavigationTest.kt`:

```kotlin
package com.example.notebook.navigation

import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.navigation.compose.ComposeNavigator
import androidx.navigation.testing.TestNavHostController
import com.example.notebook.links.GateAction
import com.example.notebook.links.NoteFilter
import com.example.notebook.notes.demoNotes
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class RepeatedLinkNavigationTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun twoLoginCommandsDoNotDuplicateAndBackKeepsFilter() {
        val account = mutableStateOf<String?>(null)
        lateinit var nav: TestNavHostController

        rule.setContent {
            val context = LocalContext.current
            nav = remember(context) {
                TestNavHostController(context).also {
                    it.navigatorProvider.addNavigator(
                        ComposeNavigator()
                    )
                }
            }

            NotebookNavHost(
                navController = nav,
                currentAccountId = { account.value },
                notes = demoNotes,
                onDemoLogin = {
                    // Fake auth chỉ dành cho kiểm thử NavHost.
                    account.value = "A"
                    nav.applyGateAction(
                        GateAction.OpenNotes(NoteFilter.UNREAD)
                    )
                },
                onLoginCancelled = {
                    account.value = null
                }
            )
        }

        // Hai quyết định ShowLogin liên tiếp:
        // test reducer thật riêng ở mục 17.
        rule.runOnIdle {
            nav.applyGateAction(GateAction.ShowLogin)
            nav.applyGateAction(GateAction.ShowLogin)
        }

        rule.onNodeWithTag("login_screen").assertIsDisplayed()
        rule.onNodeWithTag("login_submit").performClick()

        // Login bị pop qua popUpTo(Home).
        rule.onNodeWithTag("login_screen").assertDoesNotExist()
        rule.onNodeWithTag("notes_screen").assertIsDisplayed()
        rule.onNodeWithTag("filter_label")
            .assertTextEquals("Bộ lọc: Chưa đọc")
        rule.onNodeWithTag("notes_count")
            .assertTextEquals("Số ghi chú: 2")
        rule.onNodeWithTag("note_N01").assertIsDisplayed()
        rule.onNodeWithTag("note_N03").assertIsDisplayed()
        rule.onNodeWithTag("note_N02").assertDoesNotExist()

        // Mở chi tiết N01.
        rule.onNodeWithTag("note_N01").performClick()
        rule.onNodeWithTag("detail_screen").assertIsDisplayed()

        // Đây là test Navigation pop, CHƯA phải Back của OS.
        rule.runOnIdle {
            nav.popBackStack()
        }

        rule.onNodeWithTag("notes_screen").assertIsDisplayed()
        rule.onNodeWithTag("filter_label")
            .assertTextEquals("Bộ lọc: Chưa đọc")
        rule.onNodeWithTag("notes_count")
            .assertTextEquals("Số ghi chú: 2")
        rule.onNodeWithTag("note_N01").assertIsDisplayed()
        rule.onNodeWithTag("note_N03").assertIsDisplayed()
        rule.onNodeWithTag("note_N02").assertDoesNotExist()

        // Back tiếp theo về Home, không rơi vào Login/bản sao.
        rule.runOnIdle {
            nav.popBackStack()
        }
        rule.onNodeWithTag("home_screen").assertIsDisplayed()

        rule.runOnIdle {
            assertEquals(
                Routes.HOME,
                nav.currentBackStackEntry?.destination?.route
            )
        }
    }
}
```

**Bài test này kiểm tra gì?**
- Hai `ShowLogin` commands không tạo hai màn Login khi Login đang top.
- Một login success giả lập điều hướng tới một Notes(unread).
- UI hiển thị đúng label, count, N01 và N03; không có N02.
- `popBackStack()` từ Detail khôi phục bộ lọc.
- `popBackStack()` tiếp về Home, không quay lại Login hoặc Notes bản sao.

**Bài test này chưa kiểm tra gì?** Không thật sự gửi hai `ACTION_VIEW`, không xác minh domain, không chạy backend auth thật, không chứng minh Android system Back gesture và không chạy SQL Room. Những điều này cần UI Automator/ADB/Room tests riêng.

### 19.3. Tại sao assert Back qua UI thay vì chỉ đọc route?

Route `notes/{filter}` là **pattern** trong NavDestination; nếu chỉ assert `currentDestination.route == "notes/{filter}"`, test có thể pass dù argument sai. Cần kiểm:
- `entry.arguments["filter"] == "unread"`; và/hoặc
- UI filter label, note count/IDs đúng **sau Back**.

Mục tiêu chính là phát hiện filter bị đổi về ALL, nên **route pattern một mình chưa đủ**.

### 19.4. Một test riêng cho callback của screen

```kotlin
@Test
fun selectingNoteCallsCallbackWithN01() {
    val clicked = mutableListOf<String>()
    // Dùng composeTestRule.setContent trong một test độc lập.
    // FilteredNotesScreen(accountId="A", filter=UNREAD,
    // notes=demoNotes, onOpenNote={ clicked += it })
    // rule.onNodeWithTag("note_N01").performClick()
    // assertEquals(listOf("N01"), clicked)
}
```

Mẫu trong phần comment là **outline**, không phải test đã được dựng; phải thực sự truyền `FilteredNotesScreen` vào `setContent` như test chính nếu muốn chạy. Screen-level test giúp phát hiện lỗi onClick riêng mà không cần NavController.

## 20. UI Automator E2E: gửi hai Intent và nhấn Back thật

### 20.1. Vì sao cần UI Automator?

`TestNavHostController` rất phù hợp để test điều hướng **trong app**, nhưng nó không điều khiển Activity Manager khi Android nhận `ACTION_VIEW` từ bên ngoài. UI Automator có thể:
- điều khiển app và hệ thống ở device level;
- chờ một màn hình bằng `Until.hasObject` thay vì `Thread.sleep`;
- nhấn nút, nhập dữ liệu và gọi `UiDevice.pressBack()`;
- quan sát phản ứng từ app sau intent gửi qua Android.

### 20.2. Điều kiện trước test

Trước mỗi ca:
1. Tạo **test build** với applicationId biết trước và domain fixture tương ứng.
2. Fake session trả `signed_out`, không dùng tài khoản cá nhân thật.
3. Seed đúng bốn note trong database test; A/N01, A/N02, A/N03, B/N01.
4. Kết nối fake auth: khi user nhấn `Đăng nhập thử nghiệm`, session đổi thành A và gọi `linkHost.onLoginSucceeded`.
5. Ứng dụng khởi đầu tại Home trong task sạch.
6. Cấu hình launch policy cho ca `singleTop`/`onNewIntent` (Activity top).
7. Đảm bảo test dùng **package-targeted intent**, nghĩa là xác minh UI/handler chứ **không** domain verification.
8. Không có IME/dialog/popup vô tình nhận Back trước màn Detail.

Nếu test build **chưa được nối fake auth hoặc Room fixture**, test E2E dưới đây sẽ thất bại vì thiếu setup, không phải vì Android App Links sai. Không tự sửa assertion để che việc chưa tích hợp.

### 20.3. Skeleton instrumentation gửi Intent thật

```kotlin
package com.example.notebook.e2e

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RepeatedAppLinkUiTest {

    private val url =
        "https://notes.example.test/notes?filter=unread"

    @Test
    fun twoExternalIntentsLoginOnceThenBackKeepsUnread() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val device = UiDevice.getInstance(
            InstrumentationRegistry.getInstrumentation()
        )

        // PRECONDITION: test-only fake session đã signed_out,
        // Room fixture được seed trước khi chạy ca này.
        val launch = context.packageManager
            .getLaunchIntentForPackage(context.packageName)
            ?: error("Test app needs a launcher Activity")

        launch.addFlags(
            Intent.FLAG_ACTIVITY_NEW_TASK or
                Intent.FLAG_ACTIVITY_CLEAR_TASK
        )
        context.startActivity(launch)

        assertTrue(
            device.wait(
                Until.hasObject(By.text("Trang chủ sổ tay")),
                5_000L
            )
        )

        fun sendUrl() {
            val view = Intent(
                Intent.ACTION_VIEW,
                Uri.parse(url)
            ).apply {
                addCategory(Intent.CATEGORY_BROWSABLE)
                setPackage(context.packageName)

                // Ca warm-task có host Activity đang top:
                // kiểm đường tái sử dụng onNewIntent.
                addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or
                        Intent.FLAG_ACTIVITY_SINGLE_TOP
                )
            }
            context.startActivity(view)
        }

        // Tạo HAI ACTION_VIEW riêng; không chỉ gọi reducer hai lần.
        sendUrl()
        sendUrl()

        assertTrue(
            device.wait(
                Until.hasObject(By.text("Đăng nhập thử nghiệm")),
                5_000L
            )
        )

        device.findObject(By.text("Đăng nhập thử nghiệm"))
            .click()

        assertTrue(
            device.wait(
                Until.hasObject(By.text("Bộ lọc: Chưa đọc")),
                5_000L
            )
        )
        assertTrue(device.hasObject(By.text("Kotlin cơ bản")))
        assertTrue(device.hasObject(By.text("Jetpack Compose")))
        assertFalse(device.hasObject(By.text("Room migration")))
        assertFalse(device.hasObject(By.text("Ghi chú riêng của B")))

        device.findObject(By.text("Kotlin cơ bản")).click()

        assertTrue(
            device.wait(
                Until.hasObject(By.text("Chi tiết: N01")),
                5_000L
            )
        )

        assertTrue(device.pressBack())

        assertTrue(
            device.wait(
                Until.hasObject(By.text("Bộ lọc: Chưa đọc")),
                5_000L
            )
        )
        assertTrue(device.hasObject(By.text("Kotlin cơ bản")))
        assertTrue(device.hasObject(By.text("Jetpack Compose")))
        assertFalse(device.hasObject(By.text("Room migration")))

        assertTrue(device.pressBack())

        assertTrue(
            device.wait(
                Until.hasObject(By.text("Trang chủ sổ tay")),
                5_000L
            )
        )
    }
}
```

**Trạng thái của code:** Đây là **khung integration test có các preconditions bắt buộc**, chưa phải một test chạy được nếu app không có test-only authentication, dữ liệu Room, màn hình tương ứng và policy Navigation đã triển khai. `UiDevice` chỉ kiểm tra text từ accessibility/UI hierarchy; Compose UI có thể expose semantics theo cấu trúc khác. Có thể cần điều chỉnh selectors, synchronization hoặc testTagsAsResourceId để ổn định trên các thiết bị.

### 20.4. Dùng testTag trong UI Automator

Compose `Modifier.testTag("notes_screen")` dùng ngay được với ComposeTestRule, nhưng để dùng UI Automator `By.res("notes_screen")`, có thể bật:

```kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId

// Đặt ở root của một subtree ổn định:
Modifier.semantics {
    testTagsAsResourceId = true
}
```

Đây là **đoạn modifier**, cần gắn vào Scaffold/Column host, không phải một lệnh tự chạy. Bật ở đúng cấp để UiAutomator đọc tag như resource ID; không assume tag tự xuất hiện ở UiAutomator nếu chưa bật. Với các nút có text rõ ràng, chọn text/content description có thể đơn giản hơn, nhưng nhớ bản dịch tiếng Việt/English và accessibility semantics có thể khác.

### 20.5. Test “Back thật” khác popBackStack trong unit test

`device.pressBack()` đi qua cơ chế Back của Android/Activity. Nó có thể:
- đóng IME trước;
- đóng dialog/sheet;
- kích hoạt Compose `BackHandler`;
- đưa Navigation controller pop;
- đưa app sang background hoặc previous app khi ở root.

Test phải assert **trạng thái màn hình sau mỗi lần**, không chỉ assert `pressBack()==true`. Kết quả Boolean chỉ phản ánh thao tác gửi Back, **không** chứng minh destination/filter đúng.

### 20.6. Không dùng Thread.sleep để “chờ login”

`device.wait(Until.hasObject(...), timeout)` chờ điều kiện cụ thể, giúp CI ổn định hơn sleep cố định. Với Room/Flow hoặc auth fake, còn có thể dùng `ComposeTestRule.waitUntil`, idling resource hoặc fake async control. Timeout có đơn vị milliseconds; nó là **giới hạn chờ**, không phải dự đoán UI chắc chắn tải xong sau 5 giây.

## 21. Room integration test: SQL thực sự lọc đúng

### 21.1. Database thử nghiệm riêng

```kotlin
package com.example.notebook.storage

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class NotesTestDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

Đây là **test schema** theo entity của bài, không phải hướng dẫn thay database production thành version 1 hoặc bỏ migration history.

### 21.2. Instrumentation test cho A/N01 + A/N03

```kotlin
package com.example.notebook.storage

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class FilteredNotesDaoTest {

    @Test
    fun unreadQueryNeverMixesAccounts() = runTest {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val db = Room.inMemoryDatabaseBuilder(
            context,
            NotesTestDatabase::class.java
        ).build()

        try {
            val dao = db.notesDao()

            dao.upsert(
                NoteEntity("A", "N01", "Kotlin cơ bản", false)
            )
            dao.upsert(
                NoteEntity("A", "N02", "Room migration", true)
            )
            dao.upsert(
                NoteEntity("A", "N03", "Jetpack Compose", false)
            )
            dao.upsert(
                NoteEntity("B", "N01", "Ghi chú riêng của B", false)
            )

            val unreadA = dao.observeUnread("A").first()
            assertEquals(
                listOf("N01", "N03"),
                unreadA.map { it.noteId }
            )
            assertEquals(
                listOf("Kotlin cơ bản", "Jetpack Compose"),
                unreadA.map { it.title }
            )

            // Chi tiết của A/N01 không được trả note B/N01.
            assertEquals(
                "Kotlin cơ bản",
                dao.findById("A", "N01")?.title
            )
            assertEquals(
                "Ghi chú riêng của B",
                dao.findById("B", "N01")?.title
            )
        } finally {
            db.close()
        }
    }
}
```

**Kiểm được:** SQL thực sự trả hai note chưa đọc đúng account và thứ tự. **Không** kiểm `App Links` hay Back UI. `runTest` cho phép gọi suspend DAO, nhưng Room transaction/invalidation vẫn có thể sử dụng executors thật — không giả tất cả I/O được TestCoroutineScheduler điều khiển.

### 21.3. Test Room với dữ liệu thay đổi sau khi Back

Một ca hồi quy tốt:
1. Đang ở Notes(unread): N01, N03.
2. Mở Detail(N01), người dùng đánh dấu N01 đã đọc (`isRead=true`).
3. Back về Notes(unread).
4. Lúc này query trả **N03** (không còn N01) nếu contract quy định filter phản ánh trạng thái mới nhất.

Đây là **ca mở rộng độc lập**, không trộn vào timeline gốc có N01 vẫn unread sau Back. Nếu sản phẩm muốn giữ item N01 trong list cho tới lần refresh do UX khác, phải xác định rõ trước khi viết test.

## 22. Vòng đời, rotation, process death và pending link

### 22.1. Rotate trong Login khi pending U

Tình huống:
- T1 nhận U, Login đang hiện.
- Activity rotate.
- User chưa login.
- T2 nhận U giống hệt.
- Login thành công.

Kỳ vọng: chỉ một Login đang hiển thị, pending vẫn là UNREAD, Notes được mở đúng một lần. Test ở mức `ActivityScenario.recreate()`/instrumentation cần kết hợp `SavedStateHandle` và NavController state restoration.

**Cảnh báo:** Nếu `waitingForLogin=true` được restore từ pending store nhưng NavController thực tế về Home (không có Login), một U thứ hai sẽ trả NoChange và user không thấy màn đăng nhập. Cần **reconcile state với navigation destination** khi restore: nếu pending tồn tại và session signed-out thì bảo đảm Login hiển thị, nhưng chỉ push một lần.

### 22.2. Process death không giống Activity recreation

`SavedStateHandle` lưu state qua một số lần hệ thống phục hồi process, nhưng:
- Không đảm bảo sau `force-stop`, clear data, uninstall hay backup policy khác.
- Session cần được phục hồi/xác thực từ nguồn auth riêng.
- NavController/backstack và pending filter phải được đồng bộ; không tạo route duplicate sau restore.
- Nếu pending không thể phục hồi, UI nên cho user mở lại link thay vì tự suy ra filter từ dữ liệu cũ.

Không log token/password vào SavedStateHandle hoặc intent extra để “giữ login”.

### 22.3. Nhấn Back khi vẫn ở Login

Với bài này, user hủy Login phải:
1. Đóng Login.
2. Xóa pending U.
3. Trở về Home.
4. Login thủ công sau đó **không** tự điều hướng tới Notes(unread) của link đã hủy.

Mẫu `BackHandler` trong NavHost ở mục 10 đảm bảo nút Back hệ thống gọi cleanup thay vì chỉ pop. Nếu ứng dụng dùng Navigation 3 hoặc callback/predictive-back API khác, chọn integration phù hợp; đảm bảo không tạo nhiều Back handlers tranh nhau ưu tiên và không biến một cử chỉ Back bị hủy giữa chừng thành xóa pending.

### 22.4. Khi login thất bại

Nếu auth fake/real trả lỗi:
- Giữ Login, pending UNREAD còn nếu user chưa hủy.
- Hiển thị lỗi không lộ credential.
- Không có `OpenNotes` trước session success.
- U lần hai trong khi Login lỗi vẫn không tạo màn Login thứ hai.
- Sau khi user sửa thông tin/đăng nhập thành công, đích được consume đúng một lần.

### 22.5. Khi logout trong lúc list hoặc detail đang hiển thị

- Clear account-scoped UI state/Room observation thích hợp.
- Không render note của A dưới session B.
- Pending target của session cũ không tự động được áp cho B nếu policy không cho.
- Backend vẫn cần kiểm authorization; UI router không thay nó.
- Nếu link đến sau logout, xử lý như signed-out, không mượn trạng thái signed-in trước đó.

### 22.6. Hai link nhưng từ hai Activity instances

Một test có `standard` có thể tạo hai MainActivity instances. Reducer của instance A không chia sẻ state với reducer của B. Một số hướng thiết kế sản phẩm:
- Chấp nhận task/history semantics mặc định và bảo đảm **mỗi Activity** không tạo login/notes duplicate nội bộ.
- Dùng một **deep-link entry activity** nhẹ giao URL về một host task theo flags được kiểm soát, nhưng phải test Back/predictive Back thật.
- Thiết kế **task-scoped coordinator** hoặc routing layer bền vững hơn khi requirement yêu cầu single pending target xuyên Activity recreation.
- Không chọn `singleTask` chỉ để test xanh nếu nó phá UX Back từ browser hoặc task history.

**Kết luận:** “Hai link giống nhau” không tự động có nghĩa cùng Activity; test cần nêu rõ launch policy và task state.

## 23. Ma trận kiểm thử hồi quy: hai App Links, Login, Back, filter

### 23.1. Ma trận chính

| ID | Trạng thái đầu vào | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| UL01 | Warm Home, signed-out, pending rỗng | Gửi U lần 1 | Login một lần, pending UNREAD |
| UL02 | UL01 đang Login | Gửi **cùng U lần 2** | Vẫn một Login, pending UNREAD |
| UL03 | Hai U đã đến trước auth success | Login thành công A | Home → Notes(unread), không còn Login |
| UL04 | Ở Notes(unread) A | Kiểm UI | N01/N03 có mặt, N02 vắng |
| UL05 | Ở Notes(unread) A | Kiểm account | B/N01 không xuất hiện |
| UL06 | Ở Notes(unread) | Nhấn N01 | Detail(N01), đúng account A |
| UL07 | Detail N01 | **Nhấn Back hệ thống** | Notes(unread), N01/N03, filter giữ nguyên |
| UL08 | Notes sau UL07 | Back hệ thống lần 2 | Home, không gặp Login/Notes bản sao |
| UL09 | Chưa login, U pending | Hủy Login bằng nút “Để sau” | Home, pending null |
| UL10 | Chưa login, U pending | Back **hệ thống** từ Login | Home, pending null |
| UL11 | Đã hủy pending | Đăng nhập thủ công sau đó | Không tự replay U cũ |
| UL12 | Login U pending | Login fail | Không mở Notes, pending theo policy |
| UL13 | Login fail, nhận U lần 2 | Thử login tiếp | Một Login, không double navigate |
| UL14 | Login U pending, chưa success | Rotate Activity | Pending/stack hợp lệ, không đẩy thêm Login |
| UL15 | Login U pending, chưa success | Process recreation được OS restore | Reconcile saved pending + Login state |
| UL16 | U được nhận trong Activity top | Trigger onNewIntent | Handler chỉ ingest một lần |
| UL17 | U tới MainActivity mới ở `standard` | Cold/new Activity test | Không giả là onNewIntent; stack theo policy |
| UL18 | Đã signed-in A, ở Home | Mở U | Vào Notes(unread) trực tiếp, không Login |
| UL19 | Signed-in A, đã ở Notes(unread) | Mở lại U | Không có Notes bản sao phía dưới |
| UL20 | Signed-in A, ở Detail N01 | Mở lại U | Về đúng một Notes(unread) theo policy |
| UL21 | Signed-out, pending UNREAD | Link `filter=all` tới trước login success | Last-link-wins: pending ALL, một Login |
| UL22 | Signed-in A, đang Notes(unread) | Link `filter=all` | Hiển thị ALL theo route mới |
| UL23 | Signed-out, U malformed/unknown | ACTION_VIEW | Không mở unauthorized Notes/Login sai |
| UL24 | U trùng query `filter` | ACTION_VIEW | Parser reject, không crash |
| UL25 | Link host bị giả mạo | ACTION_VIEW | Parser reject, không external redirect |
| UL26 | Domain trên thiết bị verified | Click URL từ browser | App được resolver chọn theo thiết lập OS |
| UL27 | Domain chưa verified | Click URL từ browser | Có thể mở browser/chooser; không gọi là UI fail |
| UL28 | Nhập từ URL có `filter=unread` | Rotate từ Notes | Filter vẫn UNREAD theo route/saved state |
| UL29 | Notes(unread), N01 đổi thành read | Back từ Detail | Query mới chỉ còn N03, theo chính sách |
| UL30 | Đổi account A→B khi async callback pending | Callback về muộn | Không render A notes trong B |
| UL31 | Đang Detail, IME mở | Nhấn Back một lần | Có thể chỉ đóng IME, kiểm tiếp theo state |
| UL32 | Android gesture navigation | Predictive Back từ Detail | Destination/filter sau gesture đúng |
| UL33 | WorkManager đang offline | Mở U và login | UI local list hoạt động, không cần sync ACK |
| UL34 | Room đã có dữ liệu A/B | DAO query unread A | N01/N03, không B/N01 |
| UL35 | Replay U sau auth callback bị gửi hai lần | Gate callback idempotent | Không tạo Notes lần hai |
| UL36 | User force-stop/clear data | Mở lại app | Không giả SavedStateHandle restore |
| UL37 | Test fixture chỉ có note đã đọc | Mở U | Filter label unread + empty state, không crash |
| UL38 | Test build debug cert khác release cert | Verify domain | Dùng đúng fingerprint cho build |
| UL39 | Android 15+ dynamic link rules | Link bị dynamic exclusion | Kiểm resolver rule và app parser riêng |
| UL40 | Thiết bị ChromeOS/tablet | Mở link, Login, Back | Nội dung responsive, phím Back/touch đúng |

**Đây là kế hoạch, không phải kết quả đã chạy.** Một test matrix tốt còn có cột `PASS/FAIL/NOT_RUN`, API/targetSdk, build variant, launch flags, session source và ảnh/log đã lọc dữ liệu nhạy cảm.

### 23.2. Nhóm ca không được cộng dồn

- **Ca A:** U × 2 **trước login** → chỉ một Login, một Notes sau login.
- **Ca B:** U × 2 **sau login**, đang ở Notes/Detail → route policy khác, không phải auth gate.
- **Ca C:** U1=unread, U2=all **trước login** → last-link-wins; không lấy kỳ vọng UNREAD của Ca A.
- **Ca D:** User **cancel Login** → pending bị xóa; không lấy login success của Ca A nối vào ca hủy.
- **Ca E:** N01 chuyển isRead=true trong Detail → sau Back chỉ còn N03; không dùng kỳ vọng N01/N03 của ca không thay dữ liệu.
- **Ca F:** App được mở qua browser ngoài task (cold) → Back policy khác warm Home task.

### 23.3. Thời điểm kiểm UI trong timeline

```text
T0  Home:              assert home_screen
T1  U:                 assert login_screen
T2  U lần 2:           assert login_screen vẫn một instance
T3  fake auth A:       assert notes_screen + filter_label=Chưa đọc
                       assert N01/N03 present
                       assert N02, B/N01 absent
T4  click N01:         assert detail_screen (N01)
T5  device.pressBack:  assert notes_screen + filter unread +
                       correct 2 note identities
T6  device.pressBack:  assert home_screen,
                       login_screen không xuất hiện
```

T1–T6 là **nhãn thứ tự**, không phải wall-clock milliseconds. Không gắn `Thread.sleep(1000)` giữa mỗi bước rồi hy vọng UI kịp. Dùng `ComposeTestRule.waitForIdle`, `UiDevice.wait(Until...)` hoặc fake async synchronization.

### 23.4. Những thông tin bắt buộc ghi trong test report

| Trường | Ví dụ minh họa |
| --- | --- |
| Case | UL01–UL08 |
| Build | `debug` / giả định |
| Application ID | `com.example.notebook` |
| OS | Android API 35 / giả định |
| targetSdk | Giá trị thật của build chạy |
| Package/domain | Package thật + verified host |
| Launch mode | `singleTop` hoặc `standard`, ghi rõ |
| Intent flags | `FLAG_ACTIVITY_SINGLE_TOP` nếu test dùng |
| Auth source | `FakeSessionSource` đã seed A |
| DB source | In-memory Room fixture hoặc database test |
| URL | Canonical filter, không ghi auth token |
| Kết quả | `PASS/FAIL/NOT_RUN` |
| Failure evidence | Screenshot/logcat/trace đã scrub |

Không tự ghi “PASS Android 15” nếu chưa chạy trên emulator/thiết bị Android 15; data bài học chỉ là fixture.

## 24. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
| --- | --- | --- |
| Nhấn link mà browser mở thay app | Domain chưa verified, user settings/assetlinks sai | Kiểm `pm get-app-links`, website và certificate |
| `adb -n` mở app nhưng browser không | Ép Component bỏ qua App Link verification | Test lại không ép package/Component |
| Link một lần mở Login hai lần | Custom parser + NavHost auto `navDeepLink` cùng handle | Chọn một router owner |
| Link hai lần tạo Login → Login | Mỗi `ACTION_VIEW` gọi `navigate(Login)` | Auth gate + `launchSingleTop`/check destination |
| Login xong Back về Login | Không pop auth flow | `popUpTo(Home)` đúng graph/policy |
| Login xong thấy hai màn Notes | Xử lý pending hai lần hoặc click login callback trùng | Consume pending once + command ACK + navigation policy |
| App link đến lúc Activity top nhưng không cập nhật | Quên `onNewIntent` với launch mode reuse | Ingest intent mới đúng callback |
| App nhận U mới nhưng parser vẫn đọc U cũ | Không `setIntent(intent)`/đọc stale `activity.intent` | Dùng tham số onNewIntent trực tiếp, setIntent nếu cần |
| Rotate tạo thêm Notes/Login | onCreate ingest lại intent cũ | Phân biệt savedInstanceState restore và event mới |
| Back từ Detail hiển thị All | filter là `remember("all")` mặc định | Route argument/`SavedStateHandle` làm nguồn sự thật |
| Chip “Chưa đọc” đúng nhưng N02 vẫn hiện | Repo dùng `observeAll` | Lọc trong DAO theo isRead |
| Có hai note nhưng là N02/N03 | Test chỉ đếm số lượng | Assert note IDs và titles |
| A/N01 bị ghi đè bằng B/N01 | Key/DAO thiếu accountId | Composite key/account-scoped query |
| Back về Notes bản sao | Dùng navigate thay vì pop | `popBackStack`/Back thực |
| Back lần 1 chỉ đóng bàn phím | IME đang nhận Back | Test đóng IME hoặc assert sau từng event |
| Cancel Login mà login lần sau vẫn mở unread | Pending link chưa clear | onLoginCancelled từ Back/Button |
| Link khác `filter=all` bị bỏ | Dedup toàn session theo bool đã mở link | Dedup đúng target/đúng timing; last-link-wins nếu policy |
| Link giống U mở hai Activity instances | `standard`/task flags tạo instance mới | Test task & lựa chọn launch policy có chủ đích |
| `singleTop` không nhận onNewIntent | Activity không ở top | Không giả singleTop là singleTask |
| Không thấy Room Flow update khi `waitForIdle` | DB upstream trên executor khác | Await DAO Flow/Room operation thật |
| UiAutomator không tìm `testTag` | `testTagsAsResourceId` chưa bật | Bật ở subtree hoặc dùng text selectors |
| Test pass trên tiếng Việt fail tiếng Anh | Hardcode text ngoài phạm vi test locale | Dùng testTag/strings/localization policy |
| App crash với `filter=secret` | Không validate query | Enum allowlist, fail closed |
| App mở URL external từ tham số `next` | Open redirect | Không nhận arbitrary next/returnUrl |
| Analytics chứa token từ U | Log raw URI cả query/fragment | Chỉ log route key/reason đã lọc |
| Verified trên debug nhưng không trên Play | SHA-256 debug khác release/app signing | Cập nhật website fingerprint đúng |
| U parse đúng nhưng link bị dynamic exclusion | Android 15+ dynamic rules | Tách resolver verification và parser test |
| Back trên gesture khác Back key | Predictive-back/task behavior | Test thiết bị/OS và callback đúng |
| UI test phụ thuộc tài khoản thật | Auth latency/2FA/expired token | Fake auth/fixture cho regression; staging test riêng |
| Giả lập đã login khi API chưa success | On click đã gọi navigate | Chỉ sau SessionRepository commit |
| Test luôn chỉ kiểm screenshot cuối | Không kiểm Login count/pending/Back history | Assert từng bước và navigation state |
| App offline bị coi là login fail | Gộp auth và Room local data | Test offline policy riêng, có fake session |
| User switch A→B trước callback | Async callback giữ account cũ | Generation/account check khi commit |
| UI E2E pass nhưng server lọc sai | Chỉ test fake rows | Thêm API/Room integration theo contract |

### 24.1. Thứ tự điều tra khi test fail

1. **Link có vào Activity không?** Kiểm URL, domain verification, resolver, `intent.action`, `dataString`.
2. **Activity nào nhận?** `onCreate` hay `onNewIntent`? Có hai instances/tasks?
3. **Có xử lý URL hai nơi không?** NavHost `navDeepLink` và custom parser cùng chạy?
4. **Parser trả target nào?** UNREAD/ALL/Rejected; có duplicate query không?
5. **Session đang ở trạng thái nào?** Signed-out hay signed-in thật?
6. **Pending target còn gì?** U duy nhất hay queue bị nhân đôi/đã bị xóa?
7. **Gate trả gì?** ShowLogin, NoChange, OpenNotes?
8. **Command đã được host ACK chưa?** Có phát hai command cho cùng success callback?
9. **Graph stack là gì?** Home/Login/Notes/Detail; có Login dưới Notes không?
10. **Filter route argument là gì?** `unread` hay `all`? Khi Back filter có giữ không?
11. **Repository/Room query của account nào?** `WHERE accountId=?` + `isRead=0`?
12. **Back được nhận bởi ai?** IME, dialog, BackHandler, NavController hay Activity/task?
13. **Môi trường test có đang dùng fake session/Room đúng không?**
14. **Có thể tái hiện riêng từng lớp bằng unit/UI/instrumentation không?**
15. **Đã kiểm Android version, targetSdk, launch flags, fingerprint và locale chưa?**

### 24.2. Logging có ích nhưng không lộ dữ liệu

Có thể ghi debug metadata dạng:

```text
event=app_link_received
route=notes
filter=unread
source=onNewIntent
session_state=signed_out

event=link_gate
action=NoChange
pending_target=notes:unread

event=navigation_result
destination=notes
filter=unread
stack_depth_expected=2
```

**Không log** full URL có auth token, password, note content, browser referrer nhạy cảm hoặc session credential. Với app thật, ngay cả metadata cũng phải theo privacy policy và chỉ thu thập ở mức cần thiết; test logger có thể dùng correlation ID không chứa PII.

### 24.3. Vì sao không chữa mọi lỗi bằng launchSingleTop?

`launchSingleTop` chỉ có hiệu lực khi navigate tới destination đã ở vị trí top tương ứng. Nếu ở Detail hoặc có nhiều Activity instances, nó không xóa những màn khác và không đảm bảo Back đúng. Cần phối hợp **auth gate, popUpTo, route arguments và kiểm tra task state**. Không dùng `singleTask` như một “công tắc sửa duplicate” mà chưa kiểm Back từ browser.

## 25. Bài thực hành tổng hợp: hai App Link giống nhau và Back

### 25.1. Dữ kiện bắt buộc của bài

| Ký hiệu | Giá trị |
| --- | --- |
| URL U | `https://notes.example.test/notes?filter=unread` |
| Domain test thật | Phải thay bằng miền đội phát triển sở hữu để verify |
| Account | A (ban đầu signed-out) |
| Activity/task | Warm app task với Home root |
| Link events | U lần 1, rồi U lần 2 trước login success |
| Auth result | Fake login thành công vào A |
| Notes A | N01 unread, N02 read, N03 unread |
| Notes B | N01 unread, private của B |
| Filter | UNREAD |
| Note user bấm | A/N01 |
| Back sequence | Detail → Notes(unread) → Home |
| Pending after login | null |
| Network | Không cần cho fixture local; outbox sync riêng |
| Số Login trong stack sau U×2 | 1 |
| Số Notes trong stack sau login | 1 |

**Không tự thay giả định** thành cold-start/browser task nếu chưa chọn nhánh khác: nó sẽ thay expected Back behavior.

### 25.2. Phần A — vẽ và mô tả stack

1. Vẽ `Home` tại T0.
2. Vẽ stack sau U lần 1.
3. Vẽ stack sau U lần 2 và giải thích tại sao không có Login thứ hai.
4. Mô tả pending target trong auth gate.
5. Vẽ stack sau login thành công, chỉ rõ Login đã bị pop.
6. Vẽ stack sau mở chi tiết N01.
7. Vẽ stack sau Back từ Detail.
8. Vẽ stack sau Back thứ hai.
9. So sánh với cách ứng dụng khác có thể đi về browser ở external cold-start.

### 25.3. Phần B — parser và validation

10. Viết `NoteFilter`/`NotesLinkTarget` và parser pure Kotlin.
11. Chỉ nhận scheme HTTPS, host chính xác, path `/notes`, query `filter` hợp lệ.
12. Unit test U→UNREAD.
13. Test link giả hostname và query trùng.
14. Test `filter=all` là target khác UNREAD.
15. Giải thích vì sao không đưa token/account ID vào link.
16. Nêu rõ khi nào `ADB -p` test handler nhưng không test verification.

### 25.4. Phần C — auth gate và trạng thái pending

17. Viết `AuthLinkGate` hoặc state machine tương đương.
18. U lần 1 khi signed-out→ShowLogin.
19. U lần 2 cùng target→NoChange.
20. Login success→OpenNotes(UNREAD) một lần.
21. Login success callback bị gọi lại→không replay pending.
22. Back từ Login→clear pending.
23. U2 khác filter khi Login mở→last-link-wins theo policy.
24. Mô tả restoration qua SavedStateHandle và các giới hạn process death.

### 25.5. Phần D — Compose/Room/UI test

25. Tạo NavHost Home/Login/Notes/Detail.
26. Dùng `popUpTo(Home)`/`launchSingleTop` đúng contract.
27. Đưa `filter` vào Notes route.
28. Dùng Fake note list để hiển thị A/N01 và A/N03.
29. Test A/N02 và B/N01 không xuất hiện.
30. Mở Detail(N01), Back, assert filter vẫn unread.
31. Back lần nữa, assert Home và không quay lại Login.
32. Test bằng `TestNavHostController`, sau đó bằng `UiDevice.pressBack` để kiểm OS Back thật.
33. Viết Room in-memory query account/isRead để không phụ thuộc fake data.
34. Test trạng thái không có note unread (empty state).

### 25.6. Phần E — Android App Links và device

35. Khai `VIEW`/`BROWSABLE`/`DEFAULT`/`autoVerify` trong manifest.
36. Host Digital Asset Links trên **miền thật** và dùng SHA256 certificate đúng.
37. Kiểm `pm get-app-links` trên emulator Android 12+.
38. Dùng ADB `am start -a VIEW -d ... -p ...` gửi U hai lần.
39. Ghi cách Activity nhận `onCreate`/`onNewIntent` theo launch policy.
40. Click URL từ browser thật **không ép package** để thử resolver.
41. Test Android Back và predictive Back trên thiết bị hỗ trợ.
42. Ghi kết quả `PASS/FAIL/NOT_RUN` cho từng ca, không suy diễn.

### 25.7. Bảng bằng chứng người học phải điền

| Kiểm thử | Expected | Actual |
| --- | --- | --- |
| Domain verification | Verified trên miền thật/build đúng cert | PASS/FAIL/NOT_RUN |
| Handler nhận U lần 1 | Login, pending UNREAD | PASS/FAIL/NOT_RUN |
| Handler nhận U lần 2 | Vẫn một Login | PASS/FAIL/NOT_RUN |
| Auth success A | Home→Notes(unread), pending null | PASS/FAIL/NOT_RUN |
| Filter label | Bộ lọc: Chưa đọc | PASS/FAIL/NOT_RUN |
| Result count | 2 | PASS/FAIL/NOT_RUN |
| Result IDs | N01, N03 | PASS/FAIL/NOT_RUN |
| Exclusions | Không N02, không B/N01 | PASS/FAIL/NOT_RUN |
| Detail open | Detail(N01) | PASS/FAIL/NOT_RUN |
| Back #1 | Notes(unread), vẫn đúng hai note | PASS/FAIL/NOT_RUN |
| Back #2 | Home, không Login/Notes duplicate | PASS/FAIL/NOT_RUN |
| Cancel Login | Clear pending | PASS/FAIL/NOT_RUN |
| Rotate/restore | Không reprocess U sai | PASS/FAIL/NOT_RUN |
| Different U2=ALL | Last-link-wins trong Login | PASS/FAIL/NOT_RUN |
| Signed-in direct U | Vào Notes, không Login | PASS/FAIL/NOT_RUN |

### 25.8. Rubric đề xuất

| Tiêu chí | Trọng số | Dấu hiệu đạt |
| --- | ---: | --- |
| App Links manifest/verification | 15% | Phân biệt verified và package-targeted test |
| Parser và security | 15% | Strict URL contract, không open redirect |
| Auth gate và dedup | 20% | U×2 có một Login/pending, consume once |
| Back stack policy | 20% | Home→Notes→Detail→Notes→Home, không duplicate |
| Filter/Room đúng owner | 15% | A/N01+N03, loại A/N02 và B/N01 |
| Instrumentation evidence | 10% | Test E2E + logs/status thực tế |
| Lifecycle/accessibility | 5% | Back Login, rotate, predictive Back, UX |
| **Tổng** | **100%** | Có thể tái hiện đúng ca kiểm thử |

### 25.9. Đáp án tự đối chiếu cho ca chính

```text
Bước                  Đích hiện tại       Filter        Pending
----------------------------------------------------------------
T0 Home               Home                —             null
T1 U lần 1            Login               —             UNREAD
T2 U lần 2            Login (một lần)     —             UNREAD
T3 Login success A    Notes               UNREAD        null
T4 Tap N01            Detail(N01)         route dưới    null
T5 Back lần 1         Notes               UNREAD        null
T6 Back lần 2         Home                —             null
```

Dữ liệu UI tại T3/T5: **N01 “Kotlin cơ bản” + N03 “Jetpack Compose”**, tổng 2. N02 đã đọc bị lọc; B/N01 phải bị loại theo account. Nếu nhấn Back từ Detail mà quay về Login, một trong các lỗi thường gặp là **chưa pop auth flow**. Nếu Back về Notes nhưng hiển thị N02, lỗi có thể ở filter route/ViewModel/DAO — cần phân biệt bằng các test riêng.

### 25.10. Đáp án cho các nhánh thay đổi dữ kiện

- **Người dùng hủy Login tại T2:** pending null, Home; không có T3 success của ca gốc.
- **U2=filter=all trước login:** vẫn một Login, sau success vào Notes(ALL) với N01,N02,N03 của A; không dùng expected UNREAD.
- **U2 tới sau login success:** Đây là một incoming request mới khi signed-in, xử lý route theo chính sách; không được drop vĩnh viễn chỉ vì canonical target đã từng mở.
- **N01 được đánh dấu read trong Detail:** Sau Back danh sách unread có thể chỉ còn N03; đây là query updated, không phải filter mất.
- **External cold link từ browser:** Back policy phụ thuộc task/flags và implicit deep-link semantics; không yêu cầu Home nếu sản phẩm muốn trở về browser.
- **Auth fail:** Không mở Notes, pending có thể chờ thử lại hoặc user hủy.
- **Process force-stop:** Không hứa SavedStateHandle pending luôn tồn tại; app phải xử lý gracefully.

## 26. Câu hỏi tự kiểm tra

**1. Android App Link khác deep link chung ở điểm nào?**  
App Link là web deep link HTTPS có cơ chế website–application association/domain verification. Một deep link hoạt động khi gọi Activity trực tiếp chưa chứng minh verified.

**2. Vì sao `adb shell am start -n package/.MainActivity` không đủ kiểm App Links?**  
Vì đã ép Component, bỏ qua phần resolver tìm Activity theo intent filter và domain verification.

**3. `adb am start ... -p package` kiểm chứng được gì?**  
Nó hạn chế intent vào một package và phù hợp kiểm handler/router, nhưng không xác nhận website verification từ click browser thật.

**4. App Links Manifest cần những thành phần cơ bản nào?**  
`VIEW` action, `BROWSABLE` và `DEFAULT` categories, `https` scheme, host/path phù hợp, `autoVerify=true` và exported Activity.

**5. `autoVerify=true` có bảo đảm verified không?**  
Không. Website phải có `assetlinks.json` hợp lệ, certificate/package phải khớp và thiết bị thực hiện thành công quá trình xác minh.

**6. Vì sao test dùng miền example.test chưa thể là E2E verified domain?**  
Đây là miền giả định cho bài học, không phải website do dự án đang sở hữu với Digital Asset Links thật.

**7. Đầu vào chính U là URL gì?**  
`https://notes.example.test/notes?filter=unread`.

**8. `filter=unread` có ý nghĩa gì?**  
Chỉ hiển thị ghi chú chưa đọc của tài khoản đã xác thực, không phải quyền truy cập mới.

**9. Vì sao phải parse host/path/query thay vì chỉ gọi contains("notes")?**  
Để tránh link giả host, query không hợp lệ, trùng tham số và điều hướng ngoài contract.

**10. Hai link U giống nhau là một hay hai event Android?**  
Là hai lượt event đầu vào nếu user/công cụ gửi hai lần; ứng dụng cần idempotent về kết quả navigation theo policy.

**11. Hai U trước đăng nhập dự kiến tạo mấy Login?**  
Một màn Login.

**12. Pending target sau U thứ hai là gì?**  
`Notes(UNREAD)`, vẫn một target.

**13. Sau login thành công A, pending là gì?**  
`null` vì đích đã được tiêu thụ.

**14. Sau login, stack nội bộ của ca warm-task phải là gì?**  
`Home → Notes(unread)`, không còn Login.

**15. Nếu sau login Back quay về Login, lỗi thường ở đâu?**  
Auth flow chưa được pop hoặc navigation command bị xử lý lặp.

**16. Khi mở N01 từ Notes, stack là gì?**  
`Home → Notes(unread) → Detail(N01)`.

**17. Khi nhấn Back từ Detail, nên navigate Notes mới hay pop?**  
Pop về cùng entry Notes trước đó để giữ filter/state.

**18. Bộ lọc phải còn giá trị gì sau Back từ Detail?**  
`UNREAD`.

**19. Ở dữ liệu A, những ghi chú nào nằm trong unread?**  
N01 và N03.

**20. N02 của A có được hiển thị không?**  
Không, vì `isRead=true`.

**21. B/N01 có được xuất hiện trong danh sách A không?**  
Không; account filter là bắt buộc dù trùng noteId.

**22. Vì sao chỉ assert “Số ghi chú: 2” chưa đủ?**  
Vì hai item có thể là N02 và N03 hoặc thuộc sai account; cần assert IDs/titles.

**23. Vì sao chỉ assert chip “Chưa đọc” chưa đủ?**  
Repo vẫn có thể query toàn bộ note; phải kiểm tập dữ liệu thực sự hiển thị.

**24. Sau Back lần hai trong ca warm-task, dự kiến ở đâu?**  
Home, không có bản sao Notes/Login dưới stack.

**25. Trong external cold-start từ browser, Back có phải luôn về Home không?**  
Không. Android task flags, implicit deep-link semantics và launch policy có thể đưa về previous app.

**26. Vì sao `singleTop` không luôn ngăn hai MainActivity instances?**  
Nó chỉ tái dùng Activity phù hợp khi đang top; khi không top hoặc task khác có thể tạo mới.

**27. Với singleTop, URL mới thường tới callback nào?**  
`onNewIntent` nếu Activity được tái sử dụng.

**28. Khi Activity mới được tạo, URL được lấy ở đâu?**  
`intent.dataString` trong đường `onCreate`.

**29. Có nên xử lý `activity.intent` mỗi lần `onResume` không?**  
Không, vì dễ phát lại link cũ khi app chỉ quay foreground.

**30. Vì sao không khai custom router và `navDeepLink` auto cùng xử lý một URL?**  
Hai đường cùng navigate có thể tạo Login/Notes bản sao.

**31. `launchSingleTop` trong Navigation có ngăn duplicate khi Notes nằm dưới Detail không?**  
Không một mình; cần policy `popUpTo`/navigation rõ.

**32. `popUpTo(Home)` trong bài nhằm mục đích gì?**  
Loại Login/Detail/các entry phía trên Home trước khi đặt Notes theo một đích App Link mới.

**33. Có nên copy `popUpTo(Home)` sang mọi app nhiều bottom tabs không?**  
Không. Ứng dụng multiple back stacks cần policy lưu/restore riêng.

**34. Login fail có được mở Notes(unread) không?**  
Không, chỉ mở khi session repository xác nhận đăng nhập hợp lệ.

**35. User nhấn Back ở Login thì pending link xử lý thế nào?**  
Theo policy bài phải xóa pending, không tự replay khi login thủ công sau.

**36. Vì sao BackHandler có thể cần ở Login?**  
Back mặc định có thể chỉ pop destination mà không gọi cleanup pending; BackHandler phối hợp hủy logic và pop theo policy.

**37. Có nên để một BackHandler nuốt mọi Back ở toàn app không?**  
Không. Nó có thể phá navigation/predictive Back; bật đúng phạm vi và nhu cầu UI.

**38. Nếu U2=filter=all đến trước login success thì sau login vào đâu?**  
Notes(ALL) theo chính sách last-link-wins; đây là ca khác U×2 giống nhau.

**39. Nếu U lại đến sau login success, có được bỏ vì đã thấy U trước đó không?**  
Không mặc định. Đó là request mới; có thể đưa tới route mục tiêu theo policy, chỉ tránh stack duplicate.

**40. `SavedStateHandle` có bảo đảm pending tồn tại sau force-stop/clear data không?**  
Không. Nó hỗ trợ những đường restore nhất định, không là lưu trữ vĩnh viễn.

**41. Vì sao LinkHostViewModel cần SessionSource?**  
Để biết identity đã xác thực thực tế; URL không được tự xác nhận người dùng.

**42. Tại sao command có sequence và ACK?**  
Để host chỉ clear đúng command đã xử lý, tránh mất command chưa được tiêu thụ.

**43. MutableSharedFlow(replay=0) có thể mất command lúc nào?**  
Khi Activity nhận URL trước khi Navigation host có subscriber.

**44. Vì sao StateFlow một slot chưa phải queue mọi App Links?**  
Vì command mới có thể thay command cũ; bài cố tình dùng last-link-wins, còn FIFO phải thiết kế queue riêng.

**45. Tại sao dùng TestNavHostController?**  
Để test routes, graph actions và back stack của Navigation Compose bằng fake UI mà không cần verified domain.

**46. TestNavHostController có kiểm hardware Back thật không?**  
Không trực tiếp; `nav.popBackStack()` là lời gọi Navigation API, cần UI Automator/ADB cho Back hệ thống.

**47. UiDevice.pressBack() trả true có chứng minh filter đúng không?**  
Không. Vẫn phải chờ UI và assert filter label/notes.

**48. Compose testTag có tự hiện dưới By.res trong UI Automator không?**  
Không mặc định; nếu dùng resource-id selectors cần cấu hình `testTagsAsResourceId`.

**49. Vì sao Room instrumentation quan trọng trong bài?**  
Vì nó xác nhận truy vấn SQL với accountId và isRead, ngoài fake UI filter.

**50. Nếu N01 được đánh dấu đã đọc trong Detail, Back vào unread list sẽ thế nào?**  
Theo policy dữ liệu cập nhật, N01 biến mất, chỉ còn N03; đây là ca khác timeline gốc.

**51. Domain verified nhưng App UI mở All là lỗi tầng nào?**  
Có thể parser/navigation/route/Repository; verification không bảo đảm filter đúng.

**52. App chạy Room offline có cần WorkManager ACK mới hiển thị list unread không?**  
Không nếu Room là local source of truth và data fixture đã có; sync là luồng riêng.

**53. Vì sao không đưa access token vào query của App Link?**  
URL có thể lộ qua browser history, logs, referrers và dễ bị sao chép; auth phải thông qua session an toàn.

**54. Vì sao không cho `next=https://evil.com` quyết định redirect sau Login?**  
Đó là nguy cơ open redirect/phishing; pending target phải nằm trong allowlisted destinations.

**55. Trong CI, làm sao test hai lượt U mà ít flaky?**  
Seed fake session/Room, gửi hai intents có kiểm soát, chờ UI bằng điều kiện, assert từng bước, không dùng sleep.

**56. Dữ kiện nào phải ghi để tái hiện Back bug?**  
URL, OS/targetSdk, manifest/domain state, launchMode/flags, Activity/task state, auth/account, filter, UI/Room result, từng thao tác Back.

**57. “Không có Login thứ hai” được chứng minh bằng gì?**  
Reducer test + Navigation stack test + E2E Back sequence; chỉ nhìn một màn Login không đủ vì Login bản sao có thể nằm phía dưới.

**58. Nếu reprocess intent sau Activity rotation có thể xảy ra gì?**  
Login/Notes bị đẩy thêm lần nữa hoặc pending bị xử lý hai lần.

**59. Nếu hai Activity instances khác nhau cùng nhận U, một reducer per Activity có đảm bảo global dedup không?**  
Không. Cần lựa chọn launch/task policy hoặc coordinator phù hợp và test riêng.

**60. Tiêu chuẩn đạt bài này là gì?**  
Hai U qua Login chỉ mở một Notes(unread); Back từ Detail giữ đúng N01/N03 và filter, Back tiếp không trở lại Login/bản sao; đồng thời kiểm domain, account isolation và lifecycle ở những tầng thích hợp.

## 27. Tài liệu tham khảo chính thức

### Android Developers — Android App Links và URI routing

- [About App Links](https://developer.android.com/training/app-links/about) — verified web links, Android App Links, Dynamic App Links trên Android 15+.
- [Add intent filters for App Links](https://developer.android.com/training/app-links/add-applinks) — `VIEW`/`DEFAULT`/`BROWSABLE`, HTTPS host/path, `autoVerify`.
- [Configure website associations and dynamic rules](https://developer.android.com/training/app-links/configure-assetlinks) — `assetlinks.json`, SHA-256 certificate fingerprints và dynamic rules.
- [Verify App Links](https://developer.android.com/training/app-links/verify-applinks) — `pm set-app-links`, `verify-app-links` và `get-app-links`.
- [Test App Links](https://developer.android.com/training/app-links/test-applinks) — kiểm thử domain association, OS resolver và troubleshooting.
- [Troubleshoot App Links](https://developer.android.com/training/app-links/troubleshoot) — verification failure và khác biệt giữa website rules và manifest.
- [Create deep links](https://developer.android.com/training/app-links/create-deeplinks) — `ACTION_VIEW`, URI routing và ADB test cơ bản.

### Navigation Compose, Back và lifecycle

- [Create a deep link for a destination](https://developer.android.com/guide/navigation/design/deep-link) — implicit/explicit deep links, task/back stack và `handleDeepLink`.
- [Conditional navigation](https://developer.android.com/guide/navigation/use-graph/conditional) — bảo vệ destination bằng login gate.
- [Navigation 3 — Conditional Navigation recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/conditional) — lưu intended destination và auth gating trong Navigation 3.
- [Navigation and the back stack](https://developer.android.com/guide/navigation/backstack) — `popUpTo`, `launchSingleTop`, save/restore state.
- [Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack) — `standard`/`singleTop`/`singleTask`, `onNewIntent` và Android task semantics.
- [Provide custom back navigation](https://developer.android.com/guide/navigation/custom-back) — BackHandler và Navigation integration.
- [Predictive Back](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture) — gesture progress/cancellation và callback policy.
- [SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate) — lưu UI state đủ nhỏ qua một số đường recreation.

### UI Automator, Compose tests và Room

- [Test Compose navigation](https://developer.android.com/guide/navigation/testing/compose) — `TestNavHostController`/`ComposeNavigator` và callbacks.
- [Test your Compose layout](https://developer.android.com/develop/ui/compose/testing) — `ComposeTestRule`, semantics, `onNodeWithTag` và synchronization.
- [Compose UI Automator interoperability](https://developer.android.com/develop/ui/compose/testing/interoperability) — `testTagsAsResourceId`.
- [UI Automator](https://developer.android.com/training/testing/other-components/ui-automator-legacy) — `UiDevice` và kiểm thử điều khiển ngoài app.
- [UiDevice reference](https://developer.android.com/reference/androidx/test/uiautomator/UiDevice) — `pressBack`, `wait` và các tác vụ device.
- [Test Room database](https://developer.android.com/training/data-storage/room/testing-db) — Room in-memory/instrumentation.
- [Room asynchronous queries](https://developer.android.com/training/data-storage/room/async-queries) — `Flow` từ DAO.
- [UI layer architecture](https://developer.android.com/topic/architecture/ui-layer) — ViewModel, StateFlow, unidirectional data flow.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room là nguồn sự thật, WorkManager sync khi có mạng.

### An toàn và kiểm thử phát hành

- [Android security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — xử lý đầu vào không tin cậy và access control.
- [Google Play Data safety](https://support.google.com/googleplay/android-developer/answer/10787469) — khai báo dữ liệu thực sự thu thập/chia sẻ khi áp dụng.

**Điều cần ghi nhớ:** **Kiểm thử mở cùng một App Link hai lần không chỉ là kiểm “màn hình có xuất hiện”.** Cần xác minh **hai intents**, **một đích chờ qua Login**, **một Notes(unread) sau khi đăng nhập**, và **Back từ Detail quay về đúng danh sách vẫn lọc N01/N03**, rồi Back tiếp không lộ Login hay Notes bản sao. **Tách App Link verification khỏi kiểm thử handler**, tách reducer khỏi NavController, tách UI label khỏi query Room, và phân biệt Back trong Navigation với Back của Android task. URL chỉ xác định **đích điều hướng**, không cấp quyền truy cập; giữ account isolation, giải phóng pending khi user hủy và kiểm lifecycle/launch flags trên thiết bị thật. Khi các assertion này được thực thi và ghi bằng chứng PASS/FAIL rõ ràng, mới có thể kết luận bộ lọc và back stack hoạt động đúng theo hợp đồng đã chọn.












