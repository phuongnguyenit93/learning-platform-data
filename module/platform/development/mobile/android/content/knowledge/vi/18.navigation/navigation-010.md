# Mở liên kết qua bước đăng nhập và hủy đích chờ khi người dùng đổi tài khoản

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **liên kết sâu (deep link)**, **đích điều hướng (navigation destination)** và **đích đang chờ xác thực (pending destination)** trong Android.
2. Thiết kế luồng **mở liên kết → kiểm tra phiên đăng nhập → đăng nhập nếu cần → xác minh quyền truy cập → điều hướng đúng ghi chú** bằng Kotlin và Navigation Compose.
3. Ràng buộc một đích chờ với **một lượt đăng nhập cụ thể**; hủy nó khi người dùng **đổi tài khoản, đăng xuất, hủy đăng nhập, mở liên kết mới hoặc quá hạn**.
4. Phân biệt kiểm tra hợp lệ của URL, xác thực người dùng, **ủy quyền truy cập đối tượng** và quản lý back stack: một liên kết có ID đúng chưa chứng minh người dùng có quyền mở ghi chú đó.
5. Kết nối **ViewModel + StateFlow**, Repository, Room và WorkManager mà không chuyển dữ liệu nhạy cảm qua route hoặc giữ đích chờ vô hạn.
6. Kiểm thử điều hướng khi ứng dụng đang chạy, mở từ ngoài ứng dụng, đăng nhập thất bại, chuyển tài khoản và các kết quả bất đồng bộ đến muộn.

## 1. Bài toán: người dùng mở liên kết khi chưa đăng nhập

Giả sử bạn xây dựng ứng dụng sổ tay Android bằng **Kotlin và Jetpack Compose**. Mỗi ghi chú có một ID; ghi chú đã lưu được đọc qua Repository/Room. Khi người dùng chia sẻ một ghi chú, họ có thể gửi liên kết như:

```text
https://notes.example.org/note/42
```

Đây là **địa chỉ minh họa**, không phải domain đã được cấu hình hoặc xác minh trong dự án.

Một người nhận bấm liên kết trong ứng dụng nhắn tin. Nếu ứng dụng chưa có phiên đăng nhập hợp lệ, ta muốn:

1. Nhận liên kết và **kiểm tra nó có thuộc phạm vi ứng dụng không**.
2. Lưu tạm **đích ghi chú 42** dưới dạng dữ liệu nhỏ, có giới hạn thời gian.
3. Mở màn hình đăng nhập.
4. Sau khi đăng nhập đúng luồng, **kiểm tra tài khoản vừa đăng nhập có quyền xem ghi chú 42 không**.
5. Nếu hợp lệ, điều hướng đến chi tiết; nếu không hợp lệ, hiển thị thông báo và đưa về nơi an toàn.

Nhưng có một trường hợp quan trọng hơn: **người dùng đổi tài khoản giữa các bước**. Ví dụ, liên kết đang chờ trong phiên xác thực của tài khoản A, nhưng người dùng chuyển sang tài khoản B. Không được tự dùng đích cũ để mở ghi chú bằng danh tính B.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Đã đăng nhập đúng tài khoản và có quyền | Mở ghi chú sau khi kiểm tra quyền. |
| Chưa đăng nhập | Giữ đích chờ gắn với lượt đăng nhập; mở màn hình đăng nhập. |
| Đăng nhập thành công cùng lượt, đích còn hạn | Kiểm tra quyền rồi mới mở. |
| Đang xác thực lại A nhưng đăng nhập thành B | **Hủy đích chờ**; không tự mở ghi chú. |
| Người dùng đổi A → B ở bất kỳ lúc nào | **Hủy mọi đích chờ của phiên cũ** và làm vô hiệu các kết quả điều hướng cũ. |
| Người dùng bấm Hủy đăng nhập | Xóa đích chờ; trở về màn hình an toàn. |
| Có liên kết mới trong khi đang chờ | Xác định chính sách; ví dụ **liên kết mới thay thế liên kết cũ**. |
| Không có quyền truy cập ghi chú | Không mở; hiển thị lỗi có thể hiểu được, không tiết lộ nội dung. |

**Quy tắc của bài:** không dùng thông báo “đăng nhập thành công” làm lý do để mở **bất kỳ đích chờ nào**. Một đích chỉ hợp lệ nếu nó thuộc đúng lượt xác thực, đúng ngữ cảnh tài khoản, chưa bị hủy và quyền truy cập được xác minh.

## 2. Ba lớp kiểm tra độc lập

Khi nhận một deep link, ứng dụng cần phân biệt ba câu hỏi:

**1. Liên kết có hợp lệ và được ứng dụng hỗ trợ?** Ví dụ chỉ hỗ trợ HTTPS trên host đã định nghĩa và đường dẫn `/note/{id}`. Một URL ngẫu nhiên hoặc ID không hợp lệ phải bị từ chối từ đầu.

**2. Người dùng đã được xác thực?** Một phiên đăng nhập hợp lệ phải được xác nhận bằng thành phần quản lý xác thực đáng tin cậy của ứng dụng. Không lấy `accountId` từ query parameter rồi coi như đã đăng nhập.

**3. Tài khoản có quyền truy cập ghi chú cụ thể?** Đây là kiểm tra **ủy quyền theo đối tượng** (*object-level authorization*). Một người đăng nhập thành công vẫn có thể không được phép mở ghi chú 42. Phía máy chủ phải kiểm tra quyền khi trả dữ liệu; nếu ứng dụng offline, phải dùng dữ liệu cục bộ đã được ràng buộc an toàn với tài khoản hiện hành và chính sách truy cập phù hợp.

```mermaid
flowchart TD
    L["Nhận deep link"] --> V{"URI hợp lệ, thuộc allowlist?"}
    V -->|Không| X["Từ chối, không điều hướng"]
    V -->|Có| A{"Phiên xác thực hợp lệ?"}
    A -->|Không| P["Tạo pending target<br/>và login attempt token"]
    P --> I["Màn hình đăng nhập"]
    I --> C{"Đúng attempt và tài khoản?"}
    C -->|Không hoặc bị hủy| X
    C -->|Có| Z["Kiểm tra quyền trên target"]
    A -->|Có| Z
    Z -->|Không| E["Báo không có quyền<br/>không tiết lộ nội dung"]
    Z -->|Có| R{"Phiên/tài khoản vẫn như cũ?"}
    R -->|Không| X
    R -->|Có| N["Điều hướng đến note/{id}"]
```

**Không đồng nhất kiểm tra URL với kiểm tra quyền.** App Links xác minh mối quan hệ giữa domain và ứng dụng; nó **không** chứng minh rằng người đang dùng ứng dụng được phép đọc tài nguyên.

## 3. Pending destination là gì và nên lưu những gì?

**Pending destination** là yêu cầu điều hướng chưa được thực hiện vì còn một điều kiện tiên quyết, ví dụ đăng nhập. Với ghi chú 42, không cần giữ toàn bộ URL, Intent hoặc nội dung ghi chú trong bộ nhớ chờ.

Một mô hình tối giản có thể gồm:

```kotlin
data class NoteTarget(val noteId: Long)

data class PendingNoteTarget(
    val target: NoteTarget,
    val loginAttemptId: Long,
    val expectedAccountId: String?,
    val createdAtElapsedMs: Long,
    val sessionRevision: Long
)
```

Ý nghĩa:

- `noteId` là ID đã kiểm tra định dạng. Đây là **địa chỉ dữ liệu**, chưa phải quyền truy cập.
- `loginAttemptId` là định danh cho **một lần yêu cầu đăng nhập** cụ thể. Kết quả của lượt đăng nhập khác không được tiêu thụ target này.
- `expectedAccountId` dùng khi xác thực lại tài khoản đã biết; nếu kết quả là tài khoản khác, phải hủy.
- `createdAtElapsedMs` cho phép giới hạn thời gian chờ theo đồng hồ đơn điệu của tiến trình.
- `sessionRevision` là phiên bản ngữ cảnh xác thực; đổi tài khoản hoặc đăng xuất khiến kết quả cũ không còn hợp lệ.

**Không giữ trong pending:** password, access token, refresh token, object ghi chú đầy đủ, nội dung ghi chú có thể nhạy cảm, callback nắm giữ Activity, hoặc reference tới `NavController` không cần thiết.

### Vì sao cần phiên bản và mã lượt đăng nhập?

Giả sử người dùng mở liên kết A, sau đó mở liên kết B trước khi đăng nhập xong. Nếu bạn chỉ lưu biến `pendingNoteId`, một callback đăng nhập cũ có thể mở nhầm liên kết mới hoặc liên kết đã bị hủy.

Dùng `loginAttemptId` và cơ chế **lượt mới thay thế lượt cũ** giúp kết quả cũ không làm thay đổi điều hướng. Phiên bản xác thực còn giúp từ chối kết quả của công việc bất đồng bộ hoàn thành **sau khi người dùng đổi tài khoản**.

## 4. Định nghĩa bất biến (invariants) trước khi viết mã

Một cơ chế điều hướng qua đăng nhập nên tuân thủ:

1. **Mỗi thời điểm tối đa một đích chờ** theo chính sách bài này. Nhận liên kết mới vô hiệu mã lượt cũ.
2. **Mọi đích chờ phải thuộc một lượt đăng nhập cụ thể**. Chỉ kết quả mang đúng mã lượt mới được tiếp tục.
3. **Đổi tài khoản, đăng xuất hoặc hủy đăng nhập xóa đích chờ** và vô hiệu kết quả cũ.
4. **Đích chờ có thời hạn**. Quá thời hạn thì yêu cầu người dùng mở lại liên kết, không tiếp tục bằng dữ liệu cũ.
5. **Đăng nhập đúng chưa đủ**: phải xác minh quyền truy cập ghi chú theo tài khoản hiện tại.
6. **Ngay trước điều hướng phải kiểm tra lại tài khoản và phiên bản** vì một request kiểm tra quyền có thể hoàn tất muộn.
7. **Không tự động tái sử dụng đích chờ sau khi tiến trình bị hủy** nếu không có cơ chế khôi phục và đối chiếu ngữ cảnh an toàn.
8. **Navigation route không mang token xác thực hoặc nội dung bí mật**; truyền ID hợp lệ, sau đó tải dữ liệu ở destination.

Các bất biến sẽ được sử dụng lại trong test. Chúng quan trọng hơn việc chọn một API hiệu ứng hay số lượng màn hình đăng nhập.

## 5. Khai báo Android App Links cho liên kết HTTPS

Với liên kết mở từ trình duyệt/ứng dụng ngoài, Activity cần nhận Intent đúng loại. Ví dụ trích đoạn trong AndroidManifest:

```xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />

        <data
            android:scheme="https"
            android:host="notes.example.org"
            android:pathPrefix="/note/" />
    </intent-filter>

</activity>
```

Đây là **trích đoạn minh họa**; ứng dụng phải kết hợp vào cấu hình Activity/manifest hiện có, không tạo Activity trùng lặp. Tên domain cũng phải thay bằng domain mà dự án thật sự sở hữu.

### Cần phân biệt App Links và custom scheme

| Cơ chế | Mục đích | Giới hạn cần nhớ |
| --- | --- | --- |
| **Android App Links (HTTPS)** | Liên kết web thuộc domain có quan hệ được xác minh với ứng dụng | Cần cấu hình domain, chứng chỉ ký và Digital Asset Links phù hợp. |
| `myapp://...` custom scheme | Có thể chuyển vào ứng dụng qua scheme riêng | Scheme có thể bị ứng dụng khác đăng ký; không tự chứng minh nguồn đáng tin. |
| Route nội bộ `note/{noteId}` | Điều hướng trong `NavHost` | Không phải URL web được phép truy cập hay bằng chứng ủy quyền. |

Để Android **xác minh App Links**, domain cần phục vụ tệp Digital Asset Links tại đường dẫn quen thuộc:

```text
https://notes.example.org/.well-known/assetlinks.json
```

Tệp này phải chứa mối liên hệ đúng package/certificate fingerprint của ứng dụng theo tài liệu Android. Thuộc tính `autoVerify` không tự làm domain được xác minh nếu server chưa cấu hình.

**Vẫn phải tự kiểm tra Intent đầu vào.** Intent filter xác định URI nào hệ thống có thể gửi tới Activity; nó không thay thế parser và allowlist ở runtime. Một Activity xuất ra ngoài có thể nhận input không đáng tin, kể cả từ ứng dụng khác.

### Chỉ có một cơ chế xử lý deep link chủ đạo

Trong ví dụ của bài, **Activity gửi URI cho một coordinator**, sau đó coordinator phát yêu cầu điều hướng. Không đồng thời khai báo `navDeepLink` tự điều hướng thẳng tới ghi chú mà bỏ qua bước xác thực. Nếu dự án để Navigation tự xử lý deep link, phải đặt lớp kiểm tra xác thực/ủy quyền ở một điểm trước khi nội dung riêng tư được hiển thị và tránh xử lý cùng Intent hai lần.

## 6. Parse URI bằng allowlist, không điều hướng theo URL thô

Input từ ngoài ứng dụng phải được chuyển thành **target có kiểu rõ ràng**. Không dùng:

```kotlin
// KHÔNG làm:
navController.navigate(incomingUri.toString())
```

Thay vào đó, giới hạn chính xác kiểu URL hỗ trợ. Ví dụ chỉ chấp nhận `https://notes.example.org/note/42`:

```kotlin
import android.net.Uri

fun parseNoteTarget(uri: Uri?): NoteTarget? {
    if (uri == null) return null

    // Giới hạn độ dài đầu vào theo chính sách của ứng dụng.
    if (uri.toString().length > 256) return null

    // Exact authority loại bỏ port/user-info không mong muốn.
    if (!uri.scheme.equals("https", ignoreCase = true)) return null
    if (!uri.encodedAuthority.equals(
            "notes.example.org",
            ignoreCase = true
        )
    ) {
        return null
    }

    // Ví dụ chỉ hỗ trợ URL không có query/fragment.
    if (uri.encodedQuery != null || uri.encodedFragment != null) {
        return null
    }

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "note") return null

    val idText = segments[1]
    if (idText.isEmpty() || idText.any { !it.isDigit() }) {
        return null
    }

    val id = idText.toLongOrNull() ?: return null
    if (id <= 0L) return null

    return NoteTarget(noteId = id)
}
```

**Giả định của ví dụ:** note ID là `Long` dương và domain không dùng port tùy biến. Parser có thể nghiêm ngặt hơn hoặc khác về kiểu ID khi sản phẩm sử dụng UUID; nhưng phải có **danh sách scheme/host/path được cho phép** và giới hạn input.

Các URL sau bị từ chối theo chính sách minh họa:

```text
http://notes.example.org/note/42          # Không phải HTTPS
https://evil.example.org/note/42          # Host không được phép
https://notes.example.org/note/abc        # ID không hợp lệ
https://notes.example.org/note/-1         # ID không dương
https://notes.example.org/note/42/edit    # Thêm path segment
https://notes.example.org/note/42?user=B  # Query không được hỗ trợ
```

**Không đọc `user` hoặc `accountId` từ URL rồi tin đó là tài khoản đang đăng nhập.** Server mới là nơi xác nhận chủ thể của request và quyền xem ghi chú.

## 7. Mô hình xác thực và quyết định điều hướng

Bài toán này cần phân biệt **chưa đăng nhập**, **đã đăng nhập** và **cần xác thực lại tài khoản cũ**.

```kotlin
sealed interface AuthSnapshot {
    data object SignedOut : AuthSnapshot

    data class SignedIn(
        val accountId: String
    ) : AuthSnapshot

    data class NeedsReauth(
        val accountId: String
    ) : AuthSnapshot
}

sealed interface LinkDecision {
    data class StartLogin(
        val attemptId: Long
    ) : LinkDecision

    data class OpenNote(
        val target: NoteTarget,
        val accountId: String,
        val sessionRevision: Long
    ) : LinkDecision

    data object Ignore : LinkDecision
}
```

**`AuthSnapshot` là dữ liệu lấy từ AuthRepository đáng tin cậy**, không phải trạng thái tự suy đoán từ việc UI vừa mở màn hình đăng nhập.

- `SignedOut`: không có danh tính xác thực đang được sử dụng.
- `SignedIn(A)`: có phiên của A. Có thể tiến đến bước **kiểm tra quyền**, không tự động mở ghi chú.
- `NeedsReauth(A)`: đang xác thực lại phiên của A; nếu sau khi đăng nhập lại trở thành B, liên kết cũ phải bị hủy.

`LinkDecision.OpenNote` là **ứng viên điều hướng** sau khi qua điều kiện đăng nhập. Nó **chưa phải quyền truy cập cuối cùng**. Trước khi navigate cần kiểm tra quyền theo tài khoản và kiểm tra lại phiên.

## 8. Coordinator quản lý đích chờ và vô hiệu hóa khi đổi tài khoản

Mục tiêu của coordinator là nhận các sự kiện **tuần tự** và đưa ra quyết định thuần dữ liệu. Không giữ Activity, `NavController` hay thông tin xác thực trong đối tượng này.

```kotlin
class PendingLinkGate(
    private val elapsedRealtimeMs: () -> Long,
    private val ttlMs: Long = 5 * 60 * 1_000L
) {
    private data class Pending(
        val target: NoteTarget,
        val attemptId: Long,
        val expectedAccountId: String?,
        val createdAtMs: Long,
        val revision: Long
    )

    private var pending: Pending? = null
    private var lastAttemptId = 0L
    private var revision = 0L

    // Nhận target đã được parse từ một URL hợp lệ.
    fun onLink(
        target: NoteTarget,
        auth: AuthSnapshot
    ): LinkDecision {
        // Liên kết mới thay thế target chờ cũ.
        pending = null

        return when (auth) {
            is AuthSnapshot.SignedIn -> {
                LinkDecision.OpenNote(
                    target = target,
                    accountId = auth.accountId,
                    sessionRevision = revision
                )
            }

            AuthSnapshot.SignedOut,
            is AuthSnapshot.NeedsReauth -> {
                val attempt = ++lastAttemptId
                val expectedAccount =
                    (auth as? AuthSnapshot.NeedsReauth)?.accountId

                pending = Pending(
                    target = target,
                    attemptId = attempt,
                    expectedAccountId = expectedAccount,
                    createdAtMs = elapsedRealtimeMs(),
                    revision = revision
                )

                LinkDecision.StartLogin(attempt)
            }
        }
    }

    // Chỉ gọi cho kết quả của đúng lượt đăng nhập được yêu cầu.
    fun onLoginSucceeded(
        attemptId: Long,
        accountId: String
    ): LinkDecision {
        val candidate = pending ?: return LinkDecision.Ignore

        if (candidate.attemptId != attemptId) {
            return LinkDecision.Ignore
        }

        val expired = elapsedRealtimeMs() - candidate.createdAtMs >= ttlMs
        val wrongRevision = candidate.revision != revision
        val wrongAccount =
            candidate.expectedAccountId != null &&
                candidate.expectedAccountId != accountId

        // Dù bị từ chối cũng tiêu thụ target của lượt này.
        pending = null

        if (expired || wrongRevision || wrongAccount) {
            return LinkDecision.Ignore
        }

        return LinkDecision.OpenNote(
            target = candidate.target,
            accountId = accountId,
            sessionRevision = revision
        )
    }

    fun onLoginCancelled(attemptId: Long) {
        if (pending?.attemptId == attemptId) {
            pending = null
        }
    }

    // Gọi khi có logout/switch account hoặc thay đổi danh tính
    // KHÔNG thuộc chính kết quả login attempt đang hoàn tất.
    fun onAccountContextInvalidated() {
        pending = null
        revision += 1L
    }

    // Cần gọi lại trước khi điều hướng sau một suspend call.
    fun isCurrent(
        decision: LinkDecision.OpenNote,
        authenticatedAccountId: String?
    ): Boolean {
        return decision.sessionRevision == revision &&
            decision.accountId == authenticatedAccountId
    }

    fun hasPendingTarget(): Boolean = pending != null
}
```

### Đọc các nhánh quan trọng

**Đã đăng nhập:** nhận link khi `SignedIn(A)` trả ra một ứng viên `OpenNote` của A. Bước sau vẫn kiểm tra quyền.

**Chưa đăng nhập:** tạo `attemptId` mới, lưu `Pending` trong RAM, yêu cầu mở login. **Không điều hướng tới note ngay**.

**Cần xác thực lại A:** lưu `expectedAccountId = A`; nếu kết quả là B, `onLoginSucceeded` trả `Ignore`.

**Mở liên kết mới trong lúc đăng nhập:** `onLink` thay pending bằng target mới và attempt ID mới; callback của attempt cũ không còn quyền mở target.

**Hủy đăng nhập:** gọi `onLoginCancelled(attemptId)`; chỉ xóa target của lượt tương ứng.

**Đổi tài khoản/đăng xuất:** gọi `onAccountContextInvalidated()` để xóa pending và tăng `revision`. Một ứng viên điều hướng được tạo trước đó sẽ bị `isCurrent()` loại bỏ sau khi tài khoản đổi.

### Quy tắc phối hợp AuthRepository rất quan trọng

Trong mẫu này, **kết quả đăng nhập hợp lệ của đúng attempt** được xử lý qua `onLoginSucceeded(attemptId, accountId)`. **Đăng xuất, chuyển A → B, hoặc một lần đăng nhập không liên quan** phải được xử lý qua `onAccountContextInvalidated()`.

Phải để **một lớp điều phối duy nhất** phân loại chuyển đổi danh tính và cập nhật gate theo thứ tự nhất quán. Đừng để hai observer độc lập vừa “xóa pending khi auth đổi”, vừa “tiêu thụ pending sau đăng nhập” mà không có quy ước: nếu observer xóa trước, liên kết hợp lệ có thể bị mất; nếu observer phát lệnh điều hướng cũ trước, có thể điều hướng sai người dùng.

Trong ứng dụng thực, phần thay đổi phiên và quyết định điều hướng nên được tuần tự hóa trong ViewModel/coordinator hoặc bảo vệ bằng cơ chế đồng bộ phù hợp; ví dụ thu tất cả sự kiện vào một reducer/actor trên cùng luồng xử lý.

**Lưu ý về thời gian:** `elapsedRealtimeMs` nên nhận một đồng hồ đơn điệu như `android.os.SystemClock.elapsedRealtime()` trong tiến trình thật. Trong unit test, truyền một đồng hồ giả. TTL là **chính sách ví dụ**; không thể coi 5 phút là quy tắc của Android.

## 9. Xác minh quyền truy cập trước khi tới màn hình chi tiết

Sau `OpenNote`, vẫn chưa được điều hướng chỉ vì có một `accountId` và `noteId`:

```kotlin
interface NoteAccessRepository {
    /**
     * Kiểm tra quyền hiện hành theo accountId.
     * Phải dựa trên dữ liệu/phiên đáng tin, không dựa vào ID từ URL.
     */
    suspend fun canOpenNote(
        accountId: String,
        noteId: Long
    ): Boolean
}
```

Một coordinator xử lý tác vụ bất đồng bộ có thể thực hiện:

```kotlin
suspend fun checkBeforeNavigate(
    decision: LinkDecision.OpenNote,
    gate: PendingLinkGate,
    authRepository: AuthRepository,
    accessRepository: NoteAccessRepository
): LinkDecision.OpenNote? {
    if (!gate.isCurrent(decision, authRepository.currentAccountId())) {
        return null
    }

    val allowed = accessRepository.canOpenNote(
        accountId = decision.accountId,
        noteId = decision.target.noteId
    )

    // Không được bỏ qua lần kiểm tra thứ hai.
    // Người dùng có thể đổi tài khoản trong khi canOpenNote suspend.
    if (!gate.isCurrent(decision, authRepository.currentAccountId())) {
        return null
    }

    return if (allowed) decision else null
}

interface AuthRepository {
    fun currentAccountId(): String?
}
```

`currentAccountId()` minh họa một API đọc **snapshot phiên hiện tại**, không đại diện cho code xác thực đầy đủ. Trong ứng dụng thật, cần kiểm tra phiên còn hợp lệ và tránh các phép đọc từ nhiều nguồn bất nhất. Backend phải kiểm tra quyền trên **mọi request lấy dữ liệu**, không chỉ một lần trước điều hướng.

### Vì sao phải kiểm tra hai lần?

Giả sử:

1. Ứng viên mở `note/42` được tạo cho tài khoản A.
2. `canOpenNote(A, 42)` đang đợi mạng.
3. Người dùng đổi A → B.
4. Request của A trả `true` sau khi tài khoản đã đổi.

Nếu điều hướng ngay khi nhận `true`, ứng dụng có thể mở màn hình sai ngữ cảnh. Lần kiểm tra **`revision` và account hiện hành sau `suspend`** ngăn lệnh điều hướng cũ được sử dụng.

**Đừng biến kiểm tra local thành hàng rào bảo mật duy nhất:** ngay cả khi UI từ chối/cho phép điều hướng đúng, máy chủ vẫn phải kiểm soát quyền đọc, sửa, xóa ghi chú theo tài khoản của token đang được gửi.

## 10. Tổ chức Navigation Compose: đích đăng nhập và đích chi tiết

Một graph có thể chứa:

```text
app_graph
├── notes
├── sign_in
├── note/{noteId}
└── link_unavailable
```

Đoạn code minh họa cách tạo route, không thực hiện mọi phần xác thực:

```kotlin
import androidx.compose.runtime.Composable
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument

@Composable
fun NotebookNavHost(
    onLoginCompleted: (Long, String) -> Unit,
    currentLoginAttemptId: Long?
) {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "notes"
    ) {
        composable("notes") {
            NotesHomeScreen(
                onOpenNote = { noteId ->
                    // Chỉ dùng cho ghi chú đã qua guard bên trong app.
                    navController.navigate("note/" + noteId)
                }
            )
        }

        composable("sign_in") {
            SignInScreen(
                attemptId = currentLoginAttemptId,
                onSuccess = onLoginCompleted
            )
        }

        composable(
            route = "note/{noteId}",
            arguments = listOf(
                navArgument("noteId") {
                    type = NavType.LongType
                }
            )
        ) { entry ->
            val noteId = requireNotNull(
                entry.arguments?.getLong("noteId")
            )

            NoteDetailRoute(noteId = noteId)
        }

        composable("link_unavailable") {
            LinkUnavailableScreen()
        }
    }
}
```

Các composable `NotesHomeScreen`, `SignInScreen`, `NoteDetailRoute` và `LinkUnavailableScreen` là thành phần giả định của ứng dụng. `SignInScreen` phải có cách trả về **attempt ID gốc** cùng kết quả danh tính do AuthRepository xác nhận. Trong thực tế, không tin một chuỗi account ID do màn hình tự truyền nếu chưa được xác minh bằng AuthRepository.

**Lưu ý quan trọng:** đoạn `NotesHomeScreen` điều hướng trực tiếp chỉ hợp lệ nếu **tầng route nội bộ đã có guard**. Trong sản phẩm, mọi đường mở ghi chú (link ngoài, danh sách, notification, search) nên đi qua logic xác thực/ủy quyền thích hợp hoặc màn hình chi tiết phải kiểm tra lại quyền trước khi hiển thị dữ liệu.

### Không tự mở note ngay trong sign-in callback

Không nên:

```kotlin
// KHÔNG làm trong màn hình login:
onSuccess = {
    navController.navigate("note/42")
}
```

Vì nó bỏ qua attempt ID, việc đổi tài khoản, TTL, quyền truy cập và trạng thái đã có liên kết mới. Sign-in chỉ nên báo **kết quả xác thực** cho lớp điều phối; lớp điều phối mới xác định đích nào còn được phép mở.

### Làm sạch back stack sau khi đăng nhập

Nếu đang ở `sign_in` và đã được phép mở chi tiết, có thể điều hướng đồng thời loại màn hình đăng nhập khỏi back stack:

```kotlin
navController.navigate("note/" + noteId) {
    popUpTo("sign_in") {
        inclusive = true
    }
    launchSingleTop = true
}
```

Đây là một **nhánh điều hướng sau login** khi `sign_in` chắc chắn đang nằm trên stack. Với deep link nhận khi **đã đăng nhập**, đừng mặc định `sign_in` đang tồn tại; dùng điều hướng trực tiếp có guard hoặc một cấu hình `popUpTo` phù hợp với back stack thực tế.

Khi người dùng nhấn Back từ chi tiết, kết quả cần được thiết kế rõ: quay về danh sách, quay về ứng dụng nguồn, hay thoát tác vụ, tùy cách app được khởi chạy và chính sách điều hướng. Đừng để Back quay về màn hình đăng nhập đã hoàn tất chỉ vì quên dọn entry.

## 11. Nhận Intent ở Activity nhưng không xử lý cùng liên kết hai lần

Liên kết có thể đến khi ứng dụng **đang đóng (cold start)** hoặc **đang chạy**. Một Activity có thể đọc URI trong `onCreate()` và nhận Intent mới qua `onNewIntent()`.

Mã dưới minh họa **điểm nhận**, không tự thực hiện navigation:

```kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {

    // Giả định linkViewModel lấy qua ViewModel factory/DI phù hợp.
    private val linkViewModel: LinkViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            NotebookApp(linkViewModel)
        }

        // Tránh xử lý lại một Intent cũ khi Activity được tái tạo.
        if (savedInstanceState == null) {
            linkViewModel.onExternalUri(intent?.data)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        linkViewModel.onExternalUri(intent.data)
    }
}
```

Các import `androidx.activity.viewModels` và Compose `setContent` cần được thêm theo dự án. `LinkViewModel` và `NotebookApp` là thành phần minh họa; ở Activity thật, bạn cần cung cấp factory/DI và tích hợp với activity hiện có.

**Không dùng `remember { intent.data }` trong Composable rồi phát navigate mỗi lần recomposition.** Một side effect điều hướng không được phụ thuộc số lần Compose dựng UI.

### Cần cân nhắc khi app có nhiều chế độ launch

`onNewIntent()` có thể được gọi tùy launch mode/flags; trong các cách khởi chạy khác, Activity mới có thể được tạo. Hãy kiểm thử cấu hình Activity thực tế thay vì giả định một callback luôn nhận mọi liên kết.

Nếu hệ thống hoặc Navigation đã tự xử lý Intent, phải tránh **tự điều hướng thêm lần nữa**. Có thể dùng bộ nhận sự kiện một lần, ID sự kiện hoặc một luồng điều phối duy nhất. `savedInstanceState == null` chỉ là quy tắc đơn giản cho cold start; với nhiều deep link, khôi phục task hoặc Activity nhiều instance, cần xem xét việc deduplicate sự kiện theo thiết kế thực tế.

## 12. Đưa quyết định từ ViewModel tới NavHost an toàn

ViewModel nên quản lý **link state, auth state và kết quả kiểm tra quyền**. `NavController` thuộc UI/navigation layer.

Một luồng tích hợp có thể là:

```mermaid
sequenceDiagram
    participant I as Intent
    participant VM as LinkViewModel / Gate
    participant Auth as AuthRepository
    participant Access as NoteAccessRepository
    participant UI as NavHost

    I->>VM: onExternalUri(uri)
    VM->>VM: Parse thành NoteTarget
    alt Chưa đăng nhập
        VM->>UI: Hiển thị sign_in cho attempt 7
        UI->>Auth: Đăng nhập
        Auth-->>VM: Thành công attempt 7, account A
        VM->>VM: Gate xác minh attempt/account
    else Đã đăng nhập A
        VM->>VM: Gate tạo ứng viên account A
    end
    VM->>Access: canOpenNote(A, 42)
    Access-->>VM: Cho phép
    VM->>VM: Kiểm tra lại revision và account A
    VM->>UI: Navigation effect: mở note/42
    UI->>VM: Kiểm tra snapshot còn hợp lệ
    UI->>UI: navController.navigate(note/42)
```

### Hạn chế của one-shot navigation events

Khi dùng `Channel` hoặc `SharedFlow` để gửi một sự kiện “Mở note/42”, sự kiện có thể nằm chờ và được collector xử lý **sau khi tài khoản đổi**. Vì thế sự kiện nên mang **account ID + session revision** (hoặc một request token hợp lệ), và UI phải kiểm tra lại thông tin hiện tại trước khi navigate.

Một data class minh họa:

```kotlin
data class OpenNoteEffect(
    val noteId: Long,
    val accountId: String,
    val sessionRevision: Long,
    val fromLoginScreen: Boolean
)
```

Chỉ tạo effect sau khi quyền truy cập đã được xác minh; khi nhận effect, UI kiểm tra lại revision, account và ngữ cảnh back stack. Nếu không còn phù hợp, **bỏ effect** thay vì cố đưa người dùng đến một route cũ.

**Lưu ý về tính nguyên tử:** kiểm tra phiên rồi navigate có thể có một khoảng thời gian rất nhỏ giữa hai thao tác. Để thực sự an toàn, màn hình chi tiết cũng phải áp dụng guard theo tài khoản và server/Repository phải bảo đảm quyền truy cập mỗi lần tải dữ liệu. Không lấy một hiệu ứng điều hướng đúng làm bằng chứng rằng không còn race condition nào.

## 13. Đổi tài khoản: phải hủy cả target chờ và công việc đã khởi chạy

Giả sử người dùng A đang xác thực lại một liên kết tới note/42, nhưng bấm **Đổi tài khoản** và đăng nhập B. Những việc cần làm:

1. **Vô hiệu đích chờ:** `gate.onAccountContextInvalidated()`.
2. **Vô hiệu kết quả kiểm tra quyền đang chạy:** tăng revision; có thể hủy `Job` tương ứng để tránh lãng phí, nhưng vẫn phải kiểm tra revision sau khi suspend.
3. **Làm sạch nội dung của tài khoản cũ:** không để UI B tiếp tục hiện ghi chú riêng tư của A.
4. **Chuyển tới màn hình an toàn:** ví dụ danh sách riêng của B sau khi AuthRepository xác nhận phiên mới.
5. **Không tự phát lại URL cũ**. Nếu người dùng thật sự muốn mở liên kết bằng B, họ phải mở lại nó hoặc có thao tác xác nhận riêng theo chính sách sản phẩm và vẫn phải kiểm tra quyền.

### Trạng thái dữ liệu Room theo tài khoản

Trong một ứng dụng có nhiều tài khoản, dữ liệu cục bộ phải được **ràng buộc với chủ thể**. Một số lựa chọn kiến trúc:

- Dùng database hoặc namespace riêng cho từng tài khoản, kèm chính sách xóa/đóng thích hợp khi đổi người dùng.
- Nếu dùng chung bảng, mọi truy vấn phải lọc theo **account ID đáng tin**, không chỉ theo note ID. Khóa chính và quan hệ phải tránh đụng ID giữa các tài khoản.
- Xóa hoặc cô lập bản ghi cache nhạy cảm theo yêu cầu bảo mật, quyền riêng tư và chính sách dữ liệu.
- Không để `StateFlow` của ViewModel cũ phát ghi chú A vào màn hình B sau switch.

**Ví dụ:** hai tài khoản A và B đều có bản ghi mang `noteId = 42`. Nếu Repository chỉ truy vấn `WHERE id = 42` trong database dùng chung, màn hình B có nguy cơ nhận nội dung A. Cần đối chiếu thêm owner/account, và server phải bảo vệ truy cập theo phiên.

### WorkManager khi đổi tài khoản

Ứng dụng có thể còn những work request đồng bộ ghi chú của A khi người dùng chuyển B. Worker không nên lấy token/phiên “đang đăng nhập” của B rồi gửi bản ghi chờ của A. Các lựa chọn an toàn gồm:

- Gắn work/bản ghi pending với **account ID** và kiểm tra ngữ cảnh trước khi chạy.
- Hủy hoặc dừng những job của tài khoản cũ nếu chính sách yêu cầu; cẩn trọng với các công việc đã bắt đầu.
- Dùng định danh unique work theo tài khoản khi phù hợp.
- Worker chỉ lấy token đúng chủ thể; nếu token không tồn tại hoặc tài khoản đổi, không thực hiện đồng bộ bằng danh tính sai.
- Chỉ xóa cờ `pendingSync` trong Room sau xác nhận thành công hợp lệ.

**Đích deep link chờ là state của điều hướng**, không phải công việc WorkManager; đừng lưu pending URL trong job để “tự mở màn hình” sau khi work hoàn tất. Điều hướng cần do UI/Navigation điều phối theo phiên hiện hành.

## 14. Phân biệt logout, switch account và kết quả login đúng lượt

Một nguồn lỗi phổ biến là lẫn **đăng nhập từ trạng thái chưa có tài khoản** với **đổi từ tài khoản A sang B**.

| Chuyển đổi | Có thể dùng pending cũ? | Hành động |
| --- | --- | --- |
| SignedOut → SignedIn(A), hoàn thành đúng attempt | **Có, có điều kiện** | Kiểm tra token, TTL, quyền, phiên trước khi mở. |
| NeedsReauth(A) → SignedIn(A), đúng attempt | **Có, có điều kiện** | Tiếp tục sau khi kiểm tra quyền. |
| NeedsReauth(A) → SignedIn(B) | **Không** | Hủy target do khác expectedAccountId. |
| SignedIn(A) → SignedIn(B) | **Không** | Tăng revision, dọn pending, loại kết quả cũ. |
| SignedIn(A) → SignedOut | **Không** | Hủy pending và dữ liệu UI nhạy cảm của A. |
| Người dùng hủy form đăng nhập | **Không** | Xóa target của attempt tương ứng. |
| SignedOut → SignedIn(B) từ một luồng login **không liên quan** | **Không** | Không tiêu thụ attempt cũ; hủy pending theo sự kiện đổi context ngoài luồng. |

Trong mẫu `PendingLinkGate`, ứng dụng phải phân biệt **login result đúng attempt** với **switch/logout độc lập**. Một auth observer có thể gửi mọi thay đổi vào một reducer để xác nhận đúng ngữ cảnh trước khi gọi gate.

**Không lấy việc người dùng đổi sang B làm bằng chứng rằng B có quyền xem note của A.** Dù B có quyền theo máy chủ, chính sách ở đây vẫn yêu cầu **hủy đích cũ** khi đổi tài khoản. Người dùng có thể mở lại liên kết trong phiên B và được kiểm tra quyền mới.

## 15. Hủy pending khi thất bại, quá hạn và process death

### Đăng nhập thất bại

Một lần nhập sai mật khẩu không nhất thiết phải hủy pending ngay; sản phẩm có thể cho thử lại **trong cùng attempt** và trong TTL. Nhưng nếu người dùng bấm **Hủy**, chuyển tài khoản hoặc thoát luồng, phải xóa target.

### Quá hạn

Nếu pending có TTL 5 phút, từ lúc tạo đến lúc đăng nhập đúng attempt đã quá 5 phút, gate từ chối. UI có thể thông báo:

> “Liên kết đang chờ đã hết hạn. Hãy mở lại liên kết để tiếp tục.”

Đừng tự phát lại nó mà không kiểm tra lại danh tính và quyền.

### Process death và khôi phục

Trong bài này pending được giữ **trong RAM** của coordinator/ViewModel. Khi tiến trình bị kết thúc, target cũ mất. Đây là chính sách **an toàn và đơn giản**: người dùng có thể mở lại liên kết.

`SavedStateHandle` có thể lưu ID nhỏ trong một số tình huống khôi phục task, nhưng **không nên tự phục hồi rồi điều hướng tới ghi chú nhạy cảm** nếu chưa kiểm tra lại:

- Phiên đăng nhập đang thuộc tài khoản nào?
- Lượt xác thực cũ còn hợp lệ hay phải tạo lượt mới?
- TTL/các chính sách bảo mật còn đáp ứng?
- Người dùng đã chủ động hủy/đổi tài khoản trước khi state được ghi chưa?
- Ghi chú còn tồn tại và tài khoản vẫn có quyền không?

Để đơn giản, bài này **không tự lưu pending qua process death**. Nếu nghiệp vụ bắt buộc phải khôi phục, thiết kế đó cần được đánh giá riêng và không được lưu token truy cập trong saved state.

### App mở lại từ launcher

Khi người dùng mở app từ launcher sau khi đã hủy login, màn hình danh sách không nên tự đọc một biến pending cũ để mở ghi chú. Chỉ **sự kiện link mới** hoặc **đúng login attempt còn hợp lệ** được quyền tiếp tục luồng.

## 16. Kiểm thử coordinator bằng thời gian giả và sự kiện tài khoản

Vì `PendingLinkGate` nhận đồng hồ qua constructor, có thể test mà không cần chờ thời gian thực.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PendingLinkGateTest {
    @Test
    fun correctLoginOpensPendingNote() {
        var nowMs = 1_000L
        val gate = PendingLinkGate(elapsedRealtimeMs = { nowMs })

        val start = gate.onLink(
            target = NoteTarget(42L),
            auth = AuthSnapshot.SignedOut
        ) as LinkDecision.StartLogin

        nowMs += 100L

        val result = gate.onLoginSucceeded(
            attemptId = start.attemptId,
            accountId = "A"
        )

        val open = result as LinkDecision.OpenNote
        assertEquals(42L, open.target.noteId)
        assertEquals("A", open.accountId)
        assertFalse(gate.hasPendingTarget())
    }

    @Test
    fun switchingAccountCancelsPendingAndOldDecision() {
        val gate = PendingLinkGate(elapsedRealtimeMs = { 1_000L })

        val start = gate.onLink(
            NoteTarget(42L),
            AuthSnapshot.NeedsReauth("A")
        ) as LinkDecision.StartLogin

        gate.onAccountContextInvalidated() // A -> B

        assertFalse(gate.hasPendingTarget())
        assertEquals(
            LinkDecision.Ignore,
            gate.onLoginSucceeded(start.attemptId, "A")
        )
    }

    @Test
    fun wrongAccountCannotConsumeReauthTarget() {
        val gate = PendingLinkGate(elapsedRealtimeMs = { 1_000L })

        val start = gate.onLink(
            NoteTarget(42L),
            AuthSnapshot.NeedsReauth("A")
        ) as LinkDecision.StartLogin

        assertEquals(
            LinkDecision.Ignore,
            gate.onLoginSucceeded(start.attemptId, "B")
        )
    }

    @Test
    fun expiredTargetCannotOpen() {
        var nowMs = 0L
        val gate = PendingLinkGate(
            elapsedRealtimeMs = { nowMs },
            ttlMs = 5_000L
        )

        val start = gate.onLink(
            NoteTarget(42L),
            AuthSnapshot.SignedOut
        ) as LinkDecision.StartLogin

        nowMs = 5_000L
        assertEquals(
            LinkDecision.Ignore,
            gate.onLoginSucceeded(start.attemptId, "A")
        )
    }

    @Test
    fun newerLinkReplacesOlderAttempt() {
        val gate = PendingLinkGate(elapsedRealtimeMs = { 0L })

        val first = gate.onLink(
            NoteTarget(42L),
            AuthSnapshot.SignedOut
        ) as LinkDecision.StartLogin

        val second = gate.onLink(
            NoteTarget(99L),
            AuthSnapshot.SignedOut
        ) as LinkDecision.StartLogin

        assertEquals(
            LinkDecision.Ignore,
            gate.onLoginSucceeded(first.attemptId, "A")
        )

        val open = gate.onLoginSucceeded(
            second.attemptId,
            "A"
        ) as LinkDecision.OpenNote

        assertEquals(99L, open.target.noteId)
    }

    @Test
    fun staleDecisionFailsFinalSessionCheck() {
        val gate = PendingLinkGate(elapsedRealtimeMs = { 0L })

        val decision = gate.onLink(
            NoteTarget(42L),
            AuthSnapshot.SignedIn("A")
        ) as LinkDecision.OpenNote

        assertTrue(gate.isCurrent(decision, "A"))

        gate.onAccountContextInvalidated() // A -> B

        assertFalse(gate.isCurrent(decision, "B"))
        assertFalse(gate.isCurrent(decision, "A"))
    }
}
```

Các bài test dùng **đồng hồ giả** để kiểm soát TTL, không dùng `Thread.sleep()`. Chúng kiểm tra hành vi pure gate, **chưa xác minh màn hình hoặc backend**.

### Test parser

Các trường hợp nên kiểm tra:

| URI | Kết quả |
| --- | --- |
| `https://notes.example.org/note/42` | `NoteTarget(42)` |
| `https://notes.example.org/note/0` | Từ chối |
| `https://notes.example.org/note/-1` | Từ chối |
| `https://notes.example.org/note/xyz` | Từ chối |
| `http://notes.example.org/note/42` | Từ chối |
| `https://evil.example.org/note/42` | Từ chối |
| `https://notes.example.org/note/42?account=B` | Từ chối theo chính sách ví dụ |
| `https://notes.example.org/note/42/extra` | Từ chối |

Do parser sử dụng `android.net.Uri`, test trực tiếp nó trên **instrumentation/Robolectric** hoặc dưới một abstraction phù hợp; không giả định mọi thao tác `Uri` đều hoạt động ở plain JVM nếu chưa có Android test environment.

## 17. Kiểm thử Navigation Compose, đăng nhập và bảo mật

Test pure gate cần được bổ sung bằng **test luồng thực**:

1. **Cold start từ link:** app nhận URI, hiện login nếu chưa đăng nhập.
2. **Link đến khi app đang chạy:** Intent mới không tự tạo hai navigation events.
3. **Login đúng attempt:** sau khi AuthRepository báo xác thực thành công, access check thành công, mở đúng note.
4. **Login sai attempt:** bỏ kết quả, không tự mở note mới/cũ.
5. **Mở link khác trước login:** chính sách thay thế được tuân thủ, link cũ không mở.
6. **Đổi A → B trong lúc login:** đích chờ bị hủy, màn hình không hiển thị ghi chú A.
7. **Đổi A → B khi access check đang suspend:** response của A trả muộn không gây điều hướng.
8. **Tài khoản không có quyền:** không nhận nội dung note/42, thông báo an toàn.
9. **Hủy login, Back, hoặc quá hạn:** về nơi an toàn; launcher không tự phát lại đích.
10. **Đăng nhập thành công, nhấn Back:** không quay về form login đã hoàn tất nếu chính sách yêu cầu loại nó.
11. **Đóng màn hình chi tiết và mở note khác:** ViewModel theo destination đọc ID mới, không tái sử dụng dữ liệu nhạy cảm của note cũ.
12. **Room có cache tài khoản A, sau switch sang B:** các query không lấy nhầm bản ghi cùng note ID của A.
13. **WorkManager vẫn chờ đồng bộ:** không gửi dữ liệu A với token của B.
14. **Accessibility và trạng thái lỗi:** thông báo “Cần đăng nhập”, “Không có quyền” và “Liên kết hết hạn” có nhãn/CTA rõ ràng.

### Thiết kế các fake phục vụ test

- **FakeAuthRepository:** chuyển SignedOut → SignedIn(A), NeedsReauth(A) → SignedIn(A/B), SignedIn(A) → SignedIn(B), có sự kiện logout.
- **FakeNoteAccessRepository:** kết quả Allowed/Denied và chế độ trì hoãn cho phép kiểm tra callback trả muộn.
- **FakeClock:** tăng thời gian giả qua TTL.
- **TestNavHostController:** dùng trong kiểm thử Navigation Compose để xác nhận destination/back stack, không chỉ đếm số lần gọi `navigate`.

Không lấy một test UI “đã đến note/42” làm bằng chứng hoàn chỉnh cho bảo mật. Cần test lớp Repository/backend kiểm tra quyền theo **token thực** và các trường hợp truy cập chéo tài khoản.

## 18. Những lỗi thường gặp

| Sai lầm | Vì sao nguy hiểm hoặc không ổn định | Cách xử lý |
| --- | --- | --- |
| `navigate(uri.toString())` với input bên ngoài | Chưa parse allowlist, khó kiểm soát route | Parse thành `NoteTarget` kiểu rõ ràng |
| Mở note ngay sau bất kỳ login success | Không ràng buộc đúng lượt hoặc tài khoản | Dùng attempt token, expected account và revision |
| Chỉ có một biến `pendingNoteId` toàn cục | Kết quả cũ có thể mở nhầm target sau đổi account | Gate có chính sách thay thế và invalidation |
| Đổi tài khoản nhưng giữ pending | Dễ tự mở link của phiên cũ trong phiên mới | Xóa pending ngay khi switch/logout |
| Từ chối tất cả thay đổi auth kể cả login đúng attempt | Link hợp lệ bị mất sau login | Phân loại kết quả đúng attempt khác switch không liên quan |
| Dùng query `?account=A` như bằng chứng quyền | Input dễ giả mạo | Tin AuthRepository/server, không tin query |
| Chỉ kiểm tra quyền trước request suspend | Account có thể đổi khi request đang chạy | Kiểm tra revision/account **sau suspend** |
| Chỉ bảo vệ UI, backend trả mọi note theo ID | Lỗ hổng truy cập chéo tài khoản | Bắt buộc server kiểm tra object-level authorization |
| Deep link được Navigation mở tự động và Activity cũng mở lần nữa | Trùng destination, sai back stack | Một nguồn xử lý, dedupe intent |
| Đưa password/token vào route | Rò rỉ qua log, saved state hoặc deep link | Chỉ truyền ID không bí mật, token ở AuthRepository |
| Dùng ViewModel giữ pending vô hạn | Đích cũ có thể phát lại sau nhiều phiên | TTL và xóa đúng sự kiện |
| Lưu toàn bộ link nhạy cảm trong SavedStateHandle | Khôi phục sai tài khoản, dữ liệu quá nhiều | Chỉ lưu state tối thiểu nếu thật sự cần, kiểm tra lại |
| Dùng Room cache chung không phân biệt account | B hiển thị note của A | Cô lập hoặc lọc theo chủ thể đáng tin |
| Worker sync A dùng token B | Truyền dữ liệu sai tài khoản | Scope công việc và token theo account |
| WorkManager tự mở màn hình khi background task xong | Bỏ qua trạng thái UI/phiên hiện tại | Để UI điều phối navigation, worker chỉ cập nhật dữ liệu |
| Chỉ kiểm thử happy path login | Bỏ sót switch/logout và race condition | Test event cũ, login khác account và response muộn |

## 19. Bài thực hành: mở liên kết ghi chú qua đăng nhập

Giả sử ứng dụng có hai tài khoản **A** và **B**. Người dùng mở:

```text
https://notes.example.org/note/42
```

Quy tắc nghiệp vụ:

- Một URL chỉ hợp lệ khi **HTTPS**, host `notes.example.org`, path `/note/{id}` với ID dương.
- Mỗi lúc chỉ có **một pending destination**.
- Nếu chưa đăng nhập, phải giữ pending với attempt ID và mở login.
- Nếu đang xác thực lại A, chỉ kết quả xác thực lại **A** có thể tiếp tục pending.
- Nếu người dùng **chuyển tài khoản hoặc đăng xuất**, pending bị hủy ngay.
- Pending hết hạn sau **5 phút** tính từ khi nhận link (giả định thực hành).
- Mở ghi chú chỉ khi account hiện tại có quyền; kiểm tra lại phiên sau khi Repository trả kết quả.
- Ghi chú đã lưu trong Room có owner account riêng; WorkManager đồng bộ theo account.

### Câu A — phân tích trình tự

Thiết bị chưa đăng nhập. Link note/42 được nhận lúc `t=0`, gate tạo attempt **7**. Login attempt 7 thành công với account A ở `t=30.000 ms`. Quyền A xem note 42 được xác nhận và phiên vẫn là A. Điều hướng sẽ xảy ra không? Những điều kiện đã được kiểm tra?

### Câu B — đổi tài khoản trong lúc xác thực lại

Thiết bị cần xác thực lại **A** để mở note/42. Gate tạo attempt **8**, `expectedAccountId=A`. Nhưng người dùng chọn tài khoản **B** và đăng nhập. Có được mở note/42 không, kể cả nếu B tình cờ có quyền trên server?

### Câu C — callback đến muộn

Tài khoản A đã đăng nhập; việc kiểm tra `canOpenNote(A,42)` đang đợi mạng. Người dùng chuyển A → B trước khi request trả `true`. Cần làm gì với kết quả `true` đó?

### Câu D — liên kết mới thay thế

Chưa đăng nhập, liên kết note/42 tạo attempt 9. Trước khi xong login, link note/99 tạo attempt 10. Callback login của attempt 9 đến trước, callback attempt 10 đến sau. Đích nào có thể được xem xét mở?

### Câu E — offline và cache

Room đang chứa note ID 42 của A. Người dùng chuyển sang B khi offline. Nếu tìm thấy hàng `id=42` trong cache chung, có được hiển thị nội dung ngay không? Vì sao?

### Câu F — khôi phục và UX

Ứng dụng bị hệ thống kết thúc khi đang chờ login. Theo thiết kế của bài, đích chờ còn không? Nút hay thông báo nào sẽ giúp người dùng tiếp tục an toàn?

### Đáp án tự đối chiếu

**A.** Có thể mở **sau** khi parser xác nhận URL, gate đối chiếu attempt 7 chưa quá hạn và không bị hủy, AuthRepository xác nhận A, Repository xác minh quyền A xem note 42, rồi kiểm tra lại account/revision trước khi điều hướng. `30.000 ms` nằm trong TTL 5 phút.

**B.** **Không.** Pending có `expectedAccountId=A`; kết quả B không khớp. Theo chính sách bài này, khi đổi tài khoản còn phải xóa pending. Nếu B muốn mở ghi chú, người dùng có thể mở lại liên kết trong phiên B và được kiểm tra quyền mới.

**C.** **Bỏ kết quả cũ.** Khi switch, revision thay đổi và mọi ứng viên điều hướng cũ bị vô hiệu. Không dùng `canOpenNote(A,42)=true` để điều hướng khi account hiện hành là B.

**D.** Chỉ note **99** của attempt 10 có thể được xét tiếp. Attempt 9 cũ phải bị bỏ qua. Note 99 vẫn cần kiểm tra account/quyền sau đăng nhập.

**E.** **Không.** ID không đủ đại diện quyền sở hữu. Phải lọc cache theo account B hoặc dùng kho dữ liệu B; khi offline không thể tự coi dữ liệu cache của A là thuộc B. Backend vẫn phải kiểm tra quyền ở request tiếp theo.

**F.** Theo thiết kế pending chỉ nằm trong RAM, nên **không còn** sau process death. Giao diện có thể hiện danh sách hoặc trang login an toàn và hướng dẫn **“Hãy mở lại liên kết để tiếp tục”**. Không tự điều hướng bằng target cũ chưa gắn với phiên đã được xác minh.

### Bài tập mở rộng

Bổ sung sự kiện **người dùng hủy đăng nhập** và **login success đến sau khi hủy** vào unit test:

1. Tạo pending attempt 11.
2. Gọi `onLoginCancelled(11)`.
3. Gọi `onLoginSucceeded(11, "A")`.
4. Xác nhận kết quả là `LinkDecision.Ignore` và không có target chờ.
5. Sau đó tạo một pending mới, chuyển tài khoản và thử tiêu thụ callback cũ; xác nhận quyết định vẫn bị bỏ qua.

Nâng cao hơn, viết test để `canOpenNote` tạm dừng, gọi `onAccountContextInvalidated()`, rồi cho request hoàn thành; chứng minh không có navigation effect hợp lệ được phát.

## 20. Ghi nhớ

- **Deep link là yêu cầu mở nội dung, không phải quyền truy cập.** Phải parse/allowlist trước, xác thực và **ủy quyền theo note** sau.
- **Pending destination** chỉ là target tạm thời, nên lưu ID tối thiểu, attempt ID, expected account, revision và TTL.
- **Đăng nhập đúng lượt** có thể tiếp tục target chờ; **đổi tài khoản, logout, hủy login hoặc hết hạn** phải vô hiệu target cũ.
- **Liên kết mới thay thế liên kết cũ** theo chính sách ví dụ; callback cũ không được mở target mới hoặc target đã hủy.
- **Kiểm tra account/revision cả sau mọi `suspend`**; một kết quả quyền của A không còn hợp lệ để điều hướng khi người dùng đã chuyển B.
- **Navigation Compose** nhận effect hợp lệ và điều chỉnh back stack; ViewModel/coordinator quản lý trạng thái xác thực, không giữ `NavController` như tài nguyên nghiệp vụ.
- **Room/Repository** phải cô lập dữ liệu theo tài khoản; **WorkManager** đồng bộ theo owner, không dùng token tài khoản mới cho dữ liệu cũ.
- **SavedStateHandle** không tự làm deep link chờ an toàn qua process death; thiết kế cơ bản chỉ giữ pending trong RAM và yêu cầu mở lại link nếu bị mất.
- Cần kiểm thử cả **cold start, Intent mới, đăng nhập, đổi tài khoản, quyền truy cập, callback muộn, TTL và back stack** trước khi phát hành qua Google Play.

### Tài liệu tham khảo

- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): NavHost, back stack và điều hướng dựa trên destination.
- [Android Developers — Create deep links](https://developer.android.com/guide/navigation/design/deep-link): nguyên tắc deep link trong Navigation.
- [Android Developers — Verify Android App Links](https://developer.android.com/training/app-links/verify-android-applinks): khai báo domain và Digital Asset Links.
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): phạm vi state và vòng đời.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): UI state, events và StateFlow.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): nguồn dữ liệu lưu trên thiết bị.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): điều phối đồng bộ nền.
- [OWASP — Insecure Direct Object Reference](https://owasp.org/www-community/attacks/Insecure_Direct_Object_Reference): nguyên tắc phân quyền theo đối tượng.
