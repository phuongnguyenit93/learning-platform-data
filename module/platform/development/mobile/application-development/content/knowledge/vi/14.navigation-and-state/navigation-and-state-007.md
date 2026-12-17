# Khôi phục luồng sau đăng nhập, xác thực hoặc quyền truy cập

Người dùng đang xem danh sách công việc, nhấn vào thông báo “Kiểm tra thiết bị”, nhưng phiên đăng nhập đã hết hạn. Ứng dụng chuyển đến màn hình đăng nhập. Khi xác thực thành công, **người dùng mong quay lại đúng công việc vừa định mở**, không phải bị đưa về trang chủ rồi tự tìm lại. Tình huống tương tự xảy ra khi mở một deep link lúc ứng dụng chưa chạy, hệ thống yêu cầu xác minh lại tài khoản, hoặc người dùng phải cấp quyền camera để tiếp tục thao tác chụp ảnh.

Đây là bài thuộc chương **Điều hướng và trạng thái** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, có phạm vi thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Chủ đề hiện tại là **khôi phục ý định điều hướng ban đầu sau một bước kiểm tra hoặc tương tác bắt buộc**, nhưng không đánh đổi bảo mật, quyền riêng tư, tính đúng của back stack hoặc dữ liệu chưa lưu.

**Nguyên tắc trung tâm:** lưu **đích đến hợp lệ và ý định của người dùng**, không tự động phát lại mọi hành động. Sau khi đăng nhập hoặc cấp quyền, ứng dụng phải **đánh giá lại các điều kiện** trước khi điều hướng. Một phiên đăng nhập hợp lệ chưa chứng minh người dùng được xem một công việc cụ thể; một quyền hệ điều hành được cấp cũng không thay thế phân quyền nghiệp vụ.

## 1. Mục tiêu và tình huống xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt **authentication**, **authorization**, **quyền hệ điều hành**, **xác minh tăng cường** và việc ứng dụng đang offline.
2. Mô hình hóa một yêu cầu điều hướng đang chờ (*pending navigation intent*) bằng route có kiểu, ID ổn định, nguồn phát sinh và chính sách hết hạn.
3. Thiết kế luồng khôi phục sau đăng nhập/MFA/reauthentication, sau quyền bị từ chối hoặc khi người dùng đổi tài khoản, tránh điều hướng lặp.
4. Dùng Android Navigation, `ViewModel`/`SavedStateHandle` và Compose; nhận biết cách tương ứng với SwiftUI `NavigationStack` và state điều phối trên iOS.
5. Kiểm soát dữ liệu nhạy cảm trong deep link, URI, navigation arguments, storage, logs và callback xác thực ngoài ứng dụng.
6. Kiểm thử rotation, process death, back stack, offline, permission, phiên hết hạn, deep link không hợp lệ và các thao tác gây side effect.

### Bài toán: Nhật ký công việc

Ứng dụng “Nhật ký công việc” hỗ trợ lưu công việc cục bộ, xem chi tiết, đánh dấu hoàn thành và đính kèm ảnh khi có quyền phù hợp. Hệ thống có thể gửi liên kết HTTPS trỏ đến công việc:

```text
https://app.example.invalid/tasks/CV-103
```

Đây là **địa chỉ minh họa không tồn tại**, dùng để mô tả cấu trúc liên kết. Giả sử người dùng nhấn liên kết khi chưa đăng nhập:

1. Ứng dụng nhận liên kết và phân tích thành đích `TaskDetail(taskId = "CV-103")`.
2. Ứng dụng thấy phiên chưa hợp lệ nên chuyển tới đăng nhập, **giữ lại đích** theo chính sách.
3. Người dùng đăng nhập, có thể phải vượt qua bước xác minh bổ sung.
4. Ứng dụng kiểm tra tài khoản hiện tại **thực sự có quyền xem CV-103**.
5. Nếu có quyền, ứng dụng mở CV-103 và đưa back stack về trạng thái hợp lý. Nếu không có quyền, hiển thị thông báo phù hợp, không mở nội dung chỉ vì ID đã có trong URL.

Kịch bản khác: người dùng đang sửa CV-103, nhấn “Chụp ảnh” nhưng chưa cấp quyền camera. Khi Android/iOS hiển thị yêu cầu quyền, **chỉ thao tác chụp ảnh** được chờ; dữ liệu form phải được giữ. Nếu người dùng từ chối, họ vẫn có thể lưu công việc **không kèm ảnh**. Nút chụp ảnh không được tự kích hoạt lại vô hạn sau mỗi lần render màn hình.

## 2. Phân biệt những “cổng” người dùng có thể đi qua

Trong lời nói thường ngày, “thiếu quyền” có thể chỉ nhiều điều khác nhau. Các điều kiện này **không tương đương**:

| Cổng kiểm tra | Câu hỏi cần trả lời | Nguồn quyết định | Ví dụ |
|---|---|---|---|
| **Authentication** | Người dùng đang là ai? Phiên có hợp lệ? | Hệ thống xác thực/session | Token hết hạn, chưa đăng nhập |
| **Reauthentication / step-up** | Với hành động nhạy cảm này, có cần xác minh lại không? | Chính sách bảo mật/xác thực | Xác nhận mật khẩu, sinh trắc học để mở vùng dữ liệu nhạy cảm theo cơ chế đã thiết kế |
| **Authorization** | Danh tính đó có quyền truy cập tài nguyên/hành động cụ thể không? | Backend và chính sách nghiệp vụ | Có được xem CV-103 hoặc sửa công việc của nhóm khác? |
| **OS runtime permission** | Ứng dụng có được dùng API/tài nguyên hệ điều hành không? | Android/iOS và quyết định của người dùng | Camera, location, thông báo |
| **Entitlement/capability** | Bản ứng dụng có cấu hình quyền nền tảng cần thiết không? | Signing/build và nền tảng | Một số khả năng push, background mode |
| **Điều kiện vận hành** | App có mạng, dữ liệu đã tải hay hỗ trợ API không? | Trạng thái thiết bị/app | Offline, tệp ảnh chưa được tải, phiên bản app cũ |

**Ví dụ phân biệt:** người dùng đã đăng nhập có thể được phép mở danh sách công việc nhưng không được đọc CV-103. Khi nhấn CV-103, không yêu cầu quyền camera hoặc “đăng nhập lại” như cách vượt qua authorization; phải có quyết định **từ chối truy cập** từ nghiệp vụ. Ngược lại, người dùng có quyền sửa CV-103 vẫn phải xử lý quyền camera nếu muốn chụp ảnh trực tiếp.

### Hai câu không được hoán đổi

- **“Phiên đã được xác thực”** không có nghĩa **“được phép mở tất cả route”**.
- **“Đã cấp runtime permission”** không có nghĩa **“được xem hoặc sửa dữ liệu bất kỳ”**.

Với API dữ liệu nhạy cảm, máy chủ **phải xác thực và phân quyền mỗi yêu cầu**. Kiểm tra trên client chỉ giúp UX và ngăn điều hướng vô ích; không phải hàng rào bảo mật duy nhất.

## 3. Phân rã luồng điều hướng: yêu cầu → cổng → đích

Một luồng điều hướng được khôi phục an toàn nên phân biệt **ba đối tượng**:

1. **Requested destination:** đích người dùng muốn đến, ví dụ `TaskDetail(CV-103)`.
2. **Current gate:** điều kiện chưa đạt, ví dụ đăng nhập, MFA, quyền OS hoặc tải dữ liệu.
3. **Resolved destination:** đích được phép mở **sau khi kiểm tra lại** bằng danh tính và trạng thái hiện tại.

```mermaid
flowchart TD
    IN["Nhấn liên kết / thông báo / nút mở"] --> PARSE["Phân tích route và kiểm tra định dạng"]
    PARSE -->|sai| REJECT["Thông báo không hợp lệ; không điều hướng"]
    PARSE -->|đúng| PENDING["Lưu pending destination có giới hạn"]
    PENDING --> AUTH{"Phiên đăng nhập hợp lệ?"}
    AUTH -->|không| LOGIN["Đăng nhập / xác minh bổ sung"]
    LOGIN -->|hủy hoặc lỗi| HOLD["Hủy hoặc giữ pending theo chính sách"]
    LOGIN -->|thành công| CHECK["Kiểm tra quyền và tính còn hiệu lực"]
    AUTH -->|có| CHECK
    CHECK -->|không được phép| DENIED["Không có quyền / không tìm thấy"]
    CHECK -->|cần quyền OS| PERM["Yêu cầu permission tại ngữ cảnh"]
    PERM -->|từ chối| FALLBACK["Giữ dữ liệu; fallback không dùng quyền"]
    PERM -->|được cấp| CHECK
    CHECK -->|hợp lệ| CONSUME["Đánh dấu pending đã tiêu thụ"]
    CONSUME --> NAV["Điều hướng một lần đến đích"]
```

Sơ đồ chỉ nêu **trạng thái logic**. Đối với truy cập bản ghi có dữ liệu nhạy cảm, bước kiểm tra quyền phải do backend hoặc nguồn dữ liệu có cơ chế authorization thực sự quyết định. Không dùng một Boolean lưu trong local preferences làm căn cứ cho quyền máy chủ.

### Hợp đồng sau khi qua cổng

| Kết quả của cổng | Xử lý pending destination | Trải nghiệm nên có |
|---|---|---|
| Đăng nhập thành công, quyền hợp lệ | Tiêu thụ pending và mở đúng đích một lần | Người dùng tới CV-103; Back về danh sách hoặc nơi khởi đầu hợp lý |
| Đăng nhập thất bại | Không mở đích | Giữ màn hình đăng nhập, thông báo lỗi có thể hiểu |
| Người dùng hủy đăng nhập | Xóa hoặc giữ pending trong phiên theo chính sách đã xác định | Quay về vị trí an toàn; không tự mở lại login vô hạn |
| Xác minh tăng cường không đạt | Không thực hiện hành động nhạy cảm | Quay lại nội dung có thể dùng mà không cần bước xác minh |
| Không có quyền xem tài nguyên | Xóa pending, không tự đăng nhập lại để thử vượt quyền | Màn hình thông báo không có quyền hoặc không tìm thấy |
| Tài nguyên đã bị xóa | Xóa pending | Thông báo đã mất/tài nguyên không khả dụng |
| Permission OS bị từ chối | Tiêu thụ/hủy thao tác cần quyền; giữ form và dữ liệu | Có đường tiếp tục không dùng tính năng đó nếu sản phẩm cho phép |
| Mất mạng khi phải kiểm tra backend | Giữ pending có giới hạn hoặc thông báo không thể xác minh | Không tự tuyên bố có quyền khi chưa kiểm chứng |
| User đổi tài khoản trong lúc chờ | Vô hiệu hóa pending gắn tài khoản cũ, đánh giá lại route | Không lộ dữ liệu người dùng trước |
| Pending quá hạn hoặc bị thay thế | Hủy yêu cầu cũ | Không mở màn hình “bất ngờ” sau một lúc dài |

## 4. Thiết kế Pending Destination có kiểu và ranh giới rõ

Không lưu “mọi thứ sẽ làm sau login” thành một closure hoặc một chuỗi URL tùy ý. Nên mô tả **đích** bằng kiểu dữ liệu có danh sách allowlist, có ID và chính sách tiêu thụ.

### 4.1. Những trường thường cần có

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `requestId` | ID duy nhất cho một yêu cầu | Tránh xử lý hai lần cùng một yêu cầu |
| `destination` | `TaskDetail("CV-103")` | Không phụ thuộc vào raw URL từ bên ngoài |
| `source` | `deep_link`, `notification`, `in_app` | Điều tra UX và áp dụng policy khác nhau nếu có |
| `createdAt` | Thời điểm tạo request | Kiểm tra TTL/hết hạn |
| `expectedAccountId` | ID tài khoản nếu yêu cầu bắt đầu khi đã đăng nhập | Không chuyển dữ liệu giữa hai tài khoản |
| `requiredGate` | Đăng nhập / xác minh / quyền camera | Điều kiện chưa đáp ứng |
| `status` | Pending / Resolving / Consumed / Cancelled | Chống điều hướng và xử lý lặp |

**Không ghi vào pending:** mật khẩu, access token, refresh token, OTP, ảnh riêng tư, nội dung công việc nhạy cảm hoặc toàn bộ biểu mẫu đang nhập. Route chỉ cần **định danh tài nguyên** và metadata tối thiểu; nội dung được đọc lại qua repository sau khi xác thực/phân quyền.

### 4.2. Quy tắc TTL, thay thế và danh tính

- Với yêu cầu đi tới một màn hình, thường **chỉ giữ một pending destination hiện hành** cho mỗi luồng điều hướng, trừ khi sản phẩm có chính sách xếp hàng rõ.
- Khi người dùng mở liên kết thứ hai lúc đang login, xác định trước: dùng **yêu cầu mới nhất**, giữ yêu cầu đầu tiên hay hỏi lựa chọn. Không tự mở cả hai theo thứ tự bất định.
- Pending không nên tồn tại vô hạn: sau một khoảng phù hợp với UX/rủi ro, chuyển về điểm an toàn và yêu cầu người dùng mở lại.
- Nếu đã biết tài khoản tại thời điểm yêu cầu và tài khoản thay đổi, không tự mở tài nguyên của tài khoản cũ. Với deep link mở khi chưa đăng nhập, phải **kiểm tra quyền theo tài khoản vừa đăng nhập**, không suy rằng link gắn với tài khoản đó.
- Nếu app nhận một request mới trong lúc xử lý request cũ, dùng `requestId`/revision để bỏ **kết quả kiểm tra đến muộn** của request đã bị thay thế.

**Lưu ý thời gian:** đối với TTL chỉ nằm trong cùng process, clock đơn điệu hữu ích; nếu pending được khôi phục qua process death, cần thiết kế mốc thời gian bền vững và xử lý thay đổi giờ máy, thay đổi ngày, khởi động lại. Không dựa vào đồng hồ client làm bằng chứng bảo mật; token/session và authorization vẫn do nguồn tin cậy xác thực.

### 4.3. Không phát lại hành động gây side effect

| Ý định ban đầu | Có nên tự khôi phục? | Vì sao? |
|---|---|---|
| “Mở CV-103” | **Có thể**, sau khi kiểm tra lại | Điều hướng đến màn hình đọc dữ liệu |
| “Mở màn hình tạo mới” | **Có thể**, giữ nháp phù hợp | Không tự tạo bản ghi nếu chưa bấm Lưu |
| “Xem ảnh” | **Có thể**, sau quyền và kiểm tra file/tài khoản | Chỉ hiển thị, không tự upload |
| “Đánh dấu hoàn thành” | **Không tự phát lại** sau login nếu chưa có hợp đồng cụ thể | Có side effect, có thể đã thực hiện hoặc stale |
| “Xóa công việc” | **Không tự thực hiện lại** chỉ vì user vừa đăng nhập | Cần xác nhận hiện thời và kiểm tra quyền |
| “Thanh toán/gửi báo cáo” | **Không tự retry mù quáng** | Cần trạng thái transaction và idempotency phía backend |

Nếu sản phẩm cần tiếp tục một **workflow** có side effect sau reauth, bước đúng thường là **trở lại màn hình xác nhận với dữ liệu đã lưu**, rồi yêu cầu người dùng xác nhận lại; hoặc dùng một transaction ID/idempotency key có hợp đồng nghiệp vụ chặt chẽ. Không dùng cờ `hasNavigated = true` làm cách duy nhất ngăn gửi yêu cầu mạng trùng.

## 5. Tách state của navigation và nội dung

Một kiến trúc dễ kiểm soát:

```text
Deep link / notification / in-app action
   -> RouteParser (allowlist + định dạng)
   -> NavigationGateCoordinator (pending ID, gate, account)
   -> AuthSessionProvider (trạng thái đăng nhập thực)
   -> AuthorizationUseCase (quyền tài nguyên)
   -> NavigationOwner (NavController/NavigationStack)
   -> Screen ViewModel -> Repository -> Local DB / backend
```

**Navigation owner** điều khiển back stack, còn **repository** sở hữu dữ liệu. Không đặt toàn bộ `NavController`, `Fragment` hoặc `UIViewController` trong singleton session service. Khi cần điều hướng từ ViewModel, nó nên phát **ý định có kiểu** để UI/navigation owner nhận và thực hiện; tránh ViewModel giữ tham chiếu trực tiếp tới view tree.

### State tối thiểu của coordinator

```text
Idle
  -> Pending(route, requestId)
  -> WaitingForLogin / WaitingForVerification / WaitingForPermission
  -> ResolvingAuthorization
  -> Ready(route)
  -> Consumed

Các nhánh dừng:
  -> Cancelled
  -> Expired
  -> Denied
  -> NotFound
  -> UnavailableOffline
```

Chỉ một sự kiện **Ready** hợp lệ cho một `requestId` được phát tới navigation owner. Việc “đã tiêu thụ” phải được ghi theo ranh giới rõ ràng để một recomposition, một collector mới hoặc một callback lặp không khiến màn hình mở hai lần.

## 6. Android: parse deep link trước khi quyết định đăng nhập

Android có thể nhận `Intent.ACTION_VIEW` từ App Links hoặc các deep link được cấu hình trong manifest/navigation graph. Một đường vào từ bên ngoài là **dữ liệu không đáng tin**, kể cả khi URL có vẻ thuộc domain của tổ chức.

### 6.1. Parse thành route có kiểu

Ví dụ Kotlin thuần dùng Android `Uri`. Hàm chỉ cho phép scheme, host và đường dẫn đã biết:

```kotlin
sealed interface RequestedRoute {
    data object TaskList : RequestedRoute
    data class TaskDetail(val taskId: String) : RequestedRoute
}

fun parseTaskLink(uri: android.net.Uri?): RequestedRoute? {
    if (uri == null) return null
    if (!uri.scheme.equals("https", ignoreCase = true)) return null
    if (!uri.host.equals("app.example.invalid", ignoreCase = true)) return null
    if (uri.port != -1) return null
    if (uri.fragment != null) return null
    if (uri.encodedQuery != null) return null

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "tasks") return null

    val id = segments[1]
    if (id.isBlank() || id.length > 64) return null
    if (!id.all { c -> c.isLetterOrDigit() || c == '-' || c == '_' }) {
        return null
    }

    return RequestedRoute.TaskDetail(id)
}
```

**Giới hạn ví dụ:**

- `app.example.invalid` chỉ là host giả; với dev/staging/prod, parser phải dùng **host tin cậy từ cấu hình build** tương ứng, không lấy host tùy ý trong Intent làm endpoint mạng.
- `Uri.pathSegments` trả về các segment đã được decode. Nên xử lý nhất quán biểu diễn URI, encoding và các trường hợp ID không hợp lệ; validation này chỉ là bước đầu.
- URL không chứa token hoặc thông tin riêng tư. Nếu có signed invitation link, cần hợp đồng token riêng, thời hạn và xác minh backend; không đưa raw token vào pending/log tùy tiện.
- ID hợp lệ về cú pháp **không** có nghĩa người dùng được xem công việc có ID đó.

### 6.2. App Links và explicit intent

Để dùng HTTPS App Links ngoài thực tế, ứng dụng cần manifest intent filter và quan hệ website/app được xác minh bằng Digital Asset Links. Android có thể xử lý việc chọn ứng dụng mở link khác nhau theo phiên bản và cài đặt người dùng. **App Links đã xác minh giúp liên kết tới app đúng**, không thay thế kiểm tra đăng nhập và authorization bên trong app.

Khi app nhận liên kết ở lúc đang chạy, xử lý cả đường vào tạo Activity mới và `onNewIntent` theo launch mode/thiết kế của dự án. Không chỉ parse ở `onCreate` rồi bỏ sót liên kết thứ hai trong cùng phiên. Cần thống nhất ưu tiên khi hai link đến gần nhau và tránh chuyển hướng lặp.

## 7. Android: state machine cho yêu cầu điều hướng chờ

Dùng một route có kiểu giúp test độc lập với UI. Mẫu sau minh họa **logic điều phối**, không chứa SDK đăng nhập hoặc giả lập việc backend cấp quyền.

### 7.1. Mô hình và quy tắc

```kotlin
data class PendingNavigation(
    val requestId: String,
    val route: RequestedRoute,
    val createdAtEpochMillis: Long,
    val expectedAccountId: String? = null
)

sealed interface GateDecision {
    data object RequireLogin : GateDecision
    data class RequireVerification(val reason: String) : GateDecision
    data object ResolveAuthorization : GateDecision
    data class Denied(val reason: String) : GateDecision
}

data class AuthSnapshot(
    val isAuthenticated: Boolean,
    val accountId: String?
)

fun decideFirstGate(
    pending: PendingNavigation,
    auth: AuthSnapshot
): GateDecision {
    if (!auth.isAuthenticated || auth.accountId == null) {
        return GateDecision.RequireLogin
    }
    val expected = pending.expectedAccountId
    if (expected != null && expected != auth.accountId) {
        return GateDecision.Denied("Tài khoản đã thay đổi")
    }
    return GateDecision.ResolveAuthorization
}
```

Code này **chưa kết luận Ready**: `ResolveAuthorization` chỉ yêu cầu chạy bước tiếp theo. Với `TaskDetail`, cần tìm tài nguyên, xác nhận quyền truy cập qua nguồn dữ liệu đáng tin và kiểm tra trạng thái offline theo chính sách trước khi trả quyền điều hướng. Cú pháp `data object` yêu cầu phiên bản Kotlin hỗ trợ tính năng này (từ Kotlin 1.9); với dự án cũ có thể dùng `object` nếu không cần hành vi sinh tự động tương ứng.

### 7.2. Kiểm tra tính còn hiệu lực sau khi login

Một điều phối viên thực tế còn phải:

1. Kiểm tra pending còn là request hiện hành và chưa bị `Cancelled`/`Consumed`.
2. Kiểm tra TTL và account binding bằng trạng thái mới.
3. Nếu phiên vừa được refresh, xác nhận trạng thái phiên thực sự hợp lệ; không chỉ xem “login screen đã đóng”.
4. Nếu route là `TaskDetail`, gọi authorization use case; xử lý `Allowed`, `Denied`, `NotFound` và `UnavailableOffline` riêng.
5. Chỉ khi đủ điều kiện mới phát một quyết định `Ready(route, requestId)`.
6. Sau khi navigation owner thực thi thành công hoặc xác nhận tiêu thụ theo giao thức, loại pending ra khỏi trạng thái có thể phát lại.

Đặc biệt, **không gọi hai request authorization song song cho cùng một pending** mà không quản lý race. Nếu một yêu cầu mới xuất hiện, kết quả cũ phải được bỏ qua dù callback cũ trả về thành công sau đó.

### 7.3. Quy tắc nhất quán khi xử lý event

| Trường hợp | Bẫy dễ xảy ra | Cách tránh |
|---|---|---|
| Login callback gửi thành công hai lần | Điều hướng chi tiết hai lần | Khóa/tiêu thụ `requestId`, `launchSingleTop` chỉ là lớp phòng vệ bổ sung |
| Rotation khi đang login | Mất route hoặc điều hướng lại | ViewModel/saved state cho ID/route nhỏ, khôi phục theo policy |
| App nhận link B khi đang xử lý link A | Kết quả quyền A đến muộn và mở A | Kiểm tra request revision hiện hành trước khi xử lý callback |
| Người dùng Back khỏi login | Một collector tự mở login lại ngay | Ghi trạng thái Cancelled và chính sách quay về rõ ràng |
| Đăng xuất trong lúc request đang kiểm tra quyền | Cho phép mở màn hình tài khoản cũ | Kiểm tra lại auth snapshot/account trước Ready và khi gọi dữ liệu |
| Đường dẫn sai nhưng có `taskId` | Dùng dữ liệu chưa chuẩn hóa để mở | Parser allowlist, kiểm tra backend |
| Deep link lặp do `onNewIntent` | Tạo nhiều back stack entries | Định danh sự kiện, một navigation owner, test launch modes |

## 8. Android Navigation Compose: route và back stack sau xác thực

Trong Compose, `NavHost` mô tả destination, còn `NavController` sở hữu back stack của một navigation graph. Route nên mang **ID tối thiểu**, không mang cả object `Task` hoặc access token.

### 8.1. Ví dụ graph tối thiểu

```kotlin
@Composable
fun AppNavGraph(
    navController: NavHostController,
    onLoginFinished: () -> Unit
) {
    NavHost(
        navController = navController,
        startDestination = "gate"
    ) {
        composable("gate") {
            Text("Đang xác định phiên và đích điều hướng")
        }
        composable("login") {
            Button(onClick = onLoginFinished) {
                Text("Giả lập tín hiệu đăng nhập đã hoàn tất")
            }
        }
        composable("tasks") {
            Text("Danh sách công việc")
        }
        composable(
            route = "task/{taskId}",
            arguments = listOf(
                navArgument("taskId") { type = NavType.StringType }
            )
        ) { entry ->
            val taskId = entry.arguments?.getString("taskId")
            Text("Đang xem: " + (taskId ?: "không hợp lệ"))
        }
        composable("unavailable") {
            Text("Không mở được công việc này")
        }
    }
}
```

Đây là **mô hình bố cục graph, không phải một cơ chế login thật**. Nút giả lập chỉ phát event; trong app thật, event phải đi qua authentication provider rồi authorization use case, **không được điều hướng sau khi bấm nút mà chưa xác minh thành công**. Code cần dependency/import `androidx.navigation.compose`, `NavHostController`, `NavType` và Compose Material phù hợp.

### 8.2. Navigate sau khi đã có quyết định Ready

Ví dụ hàm tạo route từ ID đã được validate:

```kotlin
fun navigateToResolvedRoute(
    navController: NavHostController,
    destination: RequestedRoute
) {
    val path = when (destination) {
        RequestedRoute.TaskList -> "tasks"
        is RequestedRoute.TaskDetail ->
            "task/" + android.net.Uri.encode(destination.taskId)
    }
    navController.navigate(path) {
        launchSingleTop = true
    }
}
```

Hàm này chỉ thực hiện **navigation sau khi điều phối viên đã quyết định đủ điều kiện**. Nó không tự xóa login/gate khỏi back stack. Phải kết hợp với chính sách `popUpTo` phù hợp với **route đang thực sự có trong back stack**, ví dụ nếu quá trình bắt đầu ở `gate` và đi qua `login`, khi vào đích có thể bỏ các entry trung gian để Back không quay lại màn hình login:

```kotlin
// Chỉ minh họa khi "gate" thực sự thuộc back stack hiện tại.
navController.navigate("tasks") {
    popUpTo("gate") { inclusive = true }
    launchSingleTop = true
}
```

**Không dùng `popUpTo("gate")` vô điều kiện trong mọi luồng.** Nếu người dùng đang sửa form và một session hết hạn làm xuất hiện login, việc xóa toàn bộ back stack có thể làm mất nháp hoặc khiến họ không thể quay lại màn hình trước. Cần phân biệt login khi cold start với reauth nằm giữa một luồng đang dùng app, rồi quy định root destination, nháp và hành vi Back tương ứng.

### 8.3. Cẩn thận với `LaunchedEffect` và navigation event

**Phản ví dụ:**

```kotlin
@Composable
fun UnsafeRedirect(isLoggedIn: Boolean, nav: NavController) {
    if (isLoggedIn) {
        nav.navigate("tasks") // Sai: side effect ngay trong composition.
    }
}
```

Vì Compose có thể recomposition, lời gọi navigation không nên nằm trực tiếp trong nhánh render. Nên **điều phối sự kiện sau khi xác nhận Ready**, trong một effect hoặc event collector có vòng đời rõ và tiêu thụ event theo ID:

```kotlin
@Composable
fun ResolvedNavigationEffect(
    decision: ReadyNavigation?,
    onConsumed: (String) -> Unit,
    nav: NavHostController
) {
    LaunchedEffect(decision?.requestId) {
        val ready = decision ?: return@LaunchedEffect
        navigateToResolvedRoute(nav, ready.destination)
        onConsumed(ready.requestId)
    }
}

data class ReadyNavigation(
    val requestId: String,
    val destination: RequestedRoute
)
```

Ví dụ này minh họa **effect theo key `requestId`**, không phải mẫu production hoàn chỉnh. Cần điều phối thêm khi navigation thất bại, process death hoặc effect bị hủy trước khi `onConsumed`; nếu yêu cầu **exactly once** cho một side effect nghiệp vụ thì phải thiết kế idempotency ở tầng nghiệp vụ. Không dùng riêng `LaunchedEffect` hay `launchSingleTop` để bảo đảm mọi callback không bao giờ gây trùng. Vì thế, pending state phải có trạng thái `Resolving/Ready/Consumed` và một navigation owner duy nhất.

## 9. Android: `SavedStateHandle`, rotation và process death

### 9.1. State nào giữ ở đâu?

| Dữ liệu | Nơi nên giữ | Giới hạn |
|---|---|---|
| Ô đang focus, snackbar đang hiển thị | State UI cục bộ | Có thể mất khi view rời composition; xem yêu cầu UX |
| `requestId`, route ID nhỏ, thời điểm và gate của pending | ViewModel + `SavedStateHandle` khi cần khôi phục | Chỉ dữ liệu nhỏ/không nhạy cảm, vẫn phải revalidate |
| Session/tokens xác thực | Auth repository, lưu trữ bảo vệ phù hợp | Không lưu token trong navigation args hoặc saved UI state |
| Công việc đã lưu, bản nháp quan trọng | Room/database/repository bền vững | Phải bảo vệ theo tài khoản/quyền truy cập |
| Ảnh nguồn chưa sync | File storage phù hợp + bản ghi metadata | Không đặt bytes ảnh vào saved-state Bundle |
| Trạng thái work chờ đồng bộ | Repository/WorkManager theo nghiệp vụ | Không chỉ giữ trong một Activity/ViewModel |

**`SavedStateHandle` không bảo đảm phục hồi mọi trường hợp** (ví dụ người dùng force-stop, xóa dữ liệu app, hoặc hệ thống không lưu state theo đường đi đó). Nó giúp khôi phục **một lượng state UI nhỏ** trong các tình huống được Android hỗ trợ, không thay thế kho lưu bền vững và không phải nơi chứa secrets.

### 9.2. Ví dụ lưu route ID tối thiểu

```kotlin
class PendingRouteViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    var pendingTaskId: String?
        get() = savedStateHandle["pendingTaskId"]
        private set(value) {
            savedStateHandle["pendingTaskId"] = value
        }

    fun requestTask(id: String) {
        require(id.length in 1..64)
        pendingTaskId = id
    }

    fun clearPendingTask() {
        pendingTaskId = null
    }
}
```

Đoạn này **chỉ minh họa lưu ID nhỏ**; validation thực tế phải dùng cùng quy tắc với route parser và còn phải lưu/kiểm tra `requestId`, expiry, account binding nếu yêu cầu sản phẩm cần. Khi khôi phục, **không điều hướng ngay** chỉ vì thấy `pendingTaskId`; cần xác thực lại session và quyền hiện tại. Nếu pending liên quan nội dung nhạy cảm, xem xét chính sách không persist pending khi thiếu cơ chế bảo vệ cần thiết.

### 9.3. Mở lại sau process death

Khi tiến trình bị hệ điều hành kết thúc:

1. Android có thể khôi phục state/navigation trong phạm vi hỗ trợ, nhưng không bảo đảm các object cũ còn trong bộ nhớ.
2. Auth repository xác định session còn hợp lệ hay phải refresh/relogin.
3. Coordinator xác minh pending có đủ metadata và chưa hết hạn.
4. Repository tải lại dữ liệu theo tài khoản hiện hành.
5. Nếu quyền hợp lệ, tiếp tục điều hướng; nếu không, đưa về màn hình an toàn.

Không đặt phần lưu pending **chỉ** trong `Activity.onDestroy`: hệ thống không bảo đảm callback cuối này chạy khi process bị thu hồi. Với công việc người dùng đã nhấn Lưu, ghi local ngay lúc thao tác; không chờ luồng đăng nhập hoàn tất rồi mới quyết định có cần lưu nháp hay không.

## 10. Android: runtime permission chỉ sau hành động cần thiết

Giả sử màn hình chi tiết có nút bật thông báo nhắc việc. Đây là quyền **hệ điều hành** riêng với quyền xem CV-103. Trên các phiên bản Android/target SDK phù hợp, ứng dụng có thể yêu cầu `POST_NOTIFICATIONS` bằng Activity Result API.

### 10.1. Ví dụ Fragment đăng ký launcher một lần

```kotlin
class ReminderSettingsFragment : Fragment(R.layout.fragment_reminder_settings) {
    private val notificationPermissionLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            // Callback là một trạng thái mới; không tự bật mọi tác vụ nhắc
            // nếu user đã rời luồng hoặc tài khoản đã đổi.
            onNotificationPermissionDecision(granted)
        }

    private fun onEnableRemindersClicked() {
        if (Build.VERSION.SDK_INT >= 33) {
            notificationPermissionLauncher.launch(
                Manifest.permission.POST_NOTIFICATIONS
            )
        } else {
            // Ở API level khác, đánh giá quy tắc notification tương ứng.
            continueWithCurrentNotificationPolicy()
        }
    }

    private fun onNotificationPermissionDecision(granted: Boolean) {
        // Cập nhật UI và policy; không coi permission = authorization.
    }

    private fun continueWithCurrentNotificationPolicy() {
        // Kiểm tra khả năng gửi thông báo theo phiên bản đang chạy.
    }
}
```

Đây là **khung mô tả**: cần import AndroidX Fragment, Activity Result Contracts, `android.Manifest`, `android.os.Build` và layout thật. Thời điểm xin quyền phải xuất phát từ sự kiện người dùng yêu cầu bật nhắc việc, **không phát request trong `onResume` lặp lại hoặc mỗi lần Compose recomposition**. Trên các API/target khác nhau, thông báo có quy tắc riêng; một callback `granted` chưa chứng minh mọi channel, cài đặt hệ thống hoặc điều kiện hiển thị đã sẵn sàng.

### 10.2. Các nhánh sau hộp thoại quyền

- **Granted:** kiểm tra thao tác gốc còn hiện hành, màn hình/owner còn sống và tài khoản chưa đổi; tiếp tục bước hợp lệ.
- **Denied:** giữ nội dung công việc, tắt phần UI cần quyền hoặc hiển thị giải thích ngắn; nếu tính năng tùy chọn, cho người dùng tiếp tục công việc chính.
- **Đã chọn không hỏi lại/thiết lập hệ thống chặn:** không tạo vòng lặp prompt; nếu cần, hướng dẫn mở Settings với sự đồng ý của người dùng và kiểm tra lại sau khi quay về.
- **App vào background trong lúc prompt hiển thị:** xử lý kết quả qua owner hợp lệ; không phát lại yêu cầu chỉ vì view mới tạo.
- **Quyền bị thu hồi sau đó:** kiểm tra quyền tại **thời điểm sử dụng API**, không chỉ lúc lần đầu nhận callback.

Nếu tính năng chỉ cần chọn ảnh do người dùng chọn, nên xem xét hệ thống photo picker phù hợp thay vì mặc định xin quyền truy cập toàn bộ thư viện. Nếu dùng camera trực tiếp, cần kiểm tra permission/capability theo API và phiên bản thực tế.

## 11. iOS: khôi phục route với SwiftUI `NavigationStack`

iOS có state/navigation khác Android. Với SwiftUI, `NavigationStack` có thể dùng một mảng path chứa các giá trị `Hashable` có kiểu rõ; điều phối viên quyết định khi nào thêm route sau xác thực.

### 11.1. Route có kiểu và coordinator

Ví dụ áp dụng cho một dự án dùng SwiftUI với `NavigationStack` trên phiên bản iOS được hỗ trợ:

```swift
import SwiftUI

enum AppRoute: Hashable {
    case tasks
    case taskDetail(id: String)
    case login
    case unavailable
}

@MainActor
final class AppNavigationCoordinator: ObservableObject {
    @Published var path: [AppRoute] = []
    @Published private(set) var pendingTaskID: String?

    func requestTask(id: String, isAuthenticated: Bool) {
        guard !id.isEmpty && id.count <= 64 else { return }
        pendingTaskID = id

        if isAuthenticated {
            // Phải xác minh quyền truy cập trước khi append detail.
            // Gọi use case authorization bất đồng bộ ở owner phù hợp.
        } else if path.last != .login {
            path.append(.login)
        }
    }

    func onAuthorized(taskID: String) {
        guard pendingTaskID == taskID else { return }
        pendingTaskID = nil
        path = [.tasks, .taskDetail(id: taskID)]
    }

    func onDenied() {
        pendingTaskID = nil
        path = [.tasks, .unavailable]
    }

    func cancelPending() {
        pendingTaskID = nil
        path = [.tasks]
    }
}
```

**Quan trọng:** code này chỉ minh họa **owner của pending và path**. `onAuthorized` phải được gọi **sau khi** session và quyền thật được xác minh bởi auth/authorization use case; không gọi phương thức này trực tiếp chỉ vì nút “Đăng nhập” được nhấn. Cần bổ sung `requestId`, TTL, account binding và bảo vệ kết quả đến muộn trong implementation thật. `pendingTaskID` chỉ sống trong bộ nhớ trong ví dụ; chưa có persistence qua process death.

### 11.2. NavigationStack tiêu thụ path từ owner

```swift
struct AppNavigationRoot: View {
    @StateObject private var coordinator = AppNavigationCoordinator()

    var body: some View {
        NavigationStack(path: $coordinator.path) {
            Text("Điểm khởi đầu ứng dụng")
                .navigationDestination(for: AppRoute.self) { route in
                    switch route {
                    case .tasks:
                        Text("Danh sách công việc")
                    case .taskDetail(let id):
                        Text("Chi tiết " + id)
                    case .login:
                        Text("Màn hình đăng nhập")
                    case .unavailable:
                        Text("Không mở được công việc")
                    }
                }
        }
    }
}
```

Đây là graph UI tối thiểu để minh họa path, **không phải ứng dụng có backend/login hoàn chỉnh**. `@StateObject` giữ coordinator cho identity của root View tương ứng; nếu app có nhiều scene/window, cần xác định coordinator theo **từng scene** hay dùng chung cấp app theo yêu cầu, tránh một cửa sổ tự thay path của cửa sổ khác.

### 11.3. Back stack và bước xác thực

Trong ví dụ, `onAuthorized` thay path thành `[.tasks, .taskDetail(id: taskID)]` nên màn hình login không còn là đích Back. Nhưng đây chỉ là chính sách cho **cold start**. Với reauthentication giữa lúc đang sửa form, thay toàn bộ path có thể xóa lịch sử điều hướng hoặc nháp. Khi sản phẩm yêu cầu giữ màn hình đang chỉnh sửa, hãy:

- Đặt bước reauth trong một modal/sheet hoặc một tầng điều phối phù hợp với navigation hiện có.
- Lưu bản nháp theo ID và owner trước khi mở màn hình xác minh.
- Sau reauth, xác minh lại quyền và quay về **ngữ cảnh trước đó**; không ép về root nếu không cần.
- Khi user hủy reauth, quay về màn hình an toàn và giữ/giải quyết nháp theo chính sách.

**Đừng lưu toàn bộ `NavigationPath` thành một nguồn bảo mật.** Dữ liệu path có thể hữu ích để khôi phục UX khi API hỗ trợ, nhưng vẫn phải revalidate session và quyền khi app trở lại; route không tự cho quyền đọc dữ liệu.

## 12. iOS: hệ thống quyền và đăng nhập ngoài ứng dụng

### 12.1. Permission iOS không phải session

Trên iOS, quyền camera, ảnh, location và notification có API và cách hiển thị riêng. Ví dụ yêu cầu quyền thông báo chỉ khi người dùng chọn bật nhắc việc:

```swift
import Foundation
import UserNotifications

func requestReminderPermission(
    completion: @escaping (Bool) -> Void
) {
    UNUserNotificationCenter.current().requestAuthorization(
        options: [.alert, .sound, .badge]
    ) { granted, error in
        DispatchQueue.main.async {
            completion(error == nil && granted)
        }
    }
}
```

Hàm minh họa này **chưa đặt lịch thông báo**. Khi người dùng đã từ chối và iOS không hiện lại prompt, ứng dụng phải hướng dẫn Settings khi thực sự cần, không gọi API liên tục trong `body`. Quyền camera/photo library cần API khác; với chọn ảnh người dùng chủ động chọn, có thể dùng `PhotosPicker` để tránh xin quyền thư viện ảnh rộng không cần thiết.

Kết quả permission cần quay về **event đang chờ** (ví dụ “bật nhắc việc cho CV-103”), sau đó xác định event vẫn hợp lệ. Nếu user đã chuyển sang CV-102 trong lúc prompt hiển thị, không tự bật nhắc việc cho CV-103 một cách bất ngờ.

### 12.2. Đăng nhập bằng hệ thống ngoài app

Ứng dụng di động có thể dùng provider OAuth/OIDC qua browser/session do nền tảng hỗ trợ; trên iOS có API như `ASWebAuthenticationSession`, Android có cơ chế trình duyệt phù hợp. Khi xử lý callback:

1. Dùng flow xác thực phù hợp, chẳng hạn **Authorization Code + PKCE** đối với public mobile client theo yêu cầu của provider.
2. Kiểm tra `state`, redirect URI, issuer/audience và các giá trị bảo mật liên quan theo giao thức/SDK được sử dụng.
3. Không coi mọi URI callback có định dạng hợp lệ là xác thực thành công; giao thức/server phải xác nhận exchange token đúng.
4. Chỉ sau khi auth repository xác nhận session hợp lệ mới chuyển coordinator từ `WaitingForLogin` sang bước kiểm tra authorization.
5. Bảo vệ thông tin xác thực bằng cơ chế lưu trữ được nền tảng hỗ trợ như **Keychain** trên iOS hoặc giải pháp sử dụng Android Keystore/credential storage phù hợp; không đặt access token ở query string của route nội bộ, logs hoặc saved state.
6. Chặn open redirect và callback của request cũ bằng cách liên kết với transaction/state đang chờ. Nếu người dùng đóng login/browser, xử lý như hủy hoặc thất bại, không tự phát lại luồng vô hạn.

**Xác thực sinh trắc học trên thiết bị** có thể là một bước mở khóa cục bộ/reauthentication, nhưng việc Face ID/Touch ID hoặc Android Biometrics thành công **không tự cấp quyền backend** đối với dữ liệu chưa được server cho phép. Cần gắn kết quả sinh trắc học với phiên và nghiệp vụ cụ thể theo chính sách.

## 13. Offline: khôi phục luồng mà không hứa quyền chưa kiểm tra

Ứng dụng “Nhật ký công việc” cho phép lưu công việc offline. Nhưng **lưu local** và **xem tài nguyên cần phân quyền từ server** là hai bài toán khác nhau.

### 13.1. Khi app đã có dữ liệu local

Ví dụ CV-101 đã được lưu và cho phép sử dụng ngoại tuyến theo chính sách sản phẩm; người dùng mở nó khi mạng tắt:

- Repository có thể hiển thị dữ liệu local **chỉ trong phạm vi chính sách truy cập offline đã xác định**, ví dụ dữ liệu thuộc tài khoản đã được xác thực gần đây và có khóa/protection thích hợp.
- Nếu app chưa thể xác minh tài khoản sau thời gian hết hạn quy định, phải hạn chế thao tác nhạy cảm theo policy; không tự mở dữ liệu của tài khoản khác chỉ vì file có trong database.
- UI hiển thị “Đã lưu trên thiết bị”, “Chưa đồng bộ” hoặc “Cần kết nối để kiểm tra quyền”, tùy sự thật.
- Khi mạng trở lại, revalidate session/quyền và cập nhật trạng thái; tránh tạo bản ghi trùng do retry.

### 13.2. Khi deep link trỏ tới dữ liệu chưa có local

Nếu CV-103 chưa được tải về trước đó và app offline, không có căn cứ hiển thị nội dung. Có thể giữ **pending destination có hạn** và thông báo “Cần kết nối để mở công việc”, hoặc đưa người dùng tới danh sách local. Không hiển thị dữ liệu tùy ý từ cache của tài khoản khác để “đáp ứng” link.

### 13.3. Bản nháp trong luồng bị chặn

Giả sử người dùng đang sửa công việc, session hết hạn trong lúc họ nhấn Lưu:

1. Giữ nội dung nháp **trong owner phù hợp**, hoặc lưu bản nháp bền vững có chính sách bảo vệ dữ liệu khi sản phẩm yêu cầu.
2. Tách “cần xác thực lại” khỏi “bản nháp không hợp lệ”.
3. Sau xác thực, kiểm tra tài khoản và quyền sửa công việc.
4. Nếu vẫn có quyền, cho người dùng xác nhận tiếp tục hoặc gửi thao tác với idempotency theo hợp đồng.
5. Nếu tài khoản đã đổi/không còn quyền, không tự ghi nháp vào tài khoản mới; xử lý dữ liệu nháp theo chính sách riêng tư.

Không dựa vào việc người dùng “quay về đúng màn hình” để kết luận nội dung đã lưu. Điều hướng là một sự kiện UI; **commit dữ liệu** là một giao dịch nghiệp vụ độc lập.

## 14. Hành vi Back, cancel và điều hướng không gây bất ngờ

Một luồng login/permission có thể bị hủy. Điều này phải là **một kết quả hợp lệ**, không phải tình huống ngoại lệ không được thiết kế.

| Điểm người dùng nhấn Back/hủy | Chính sách nên xác định | Rủi ro nếu bỏ qua |
|---|---|---|
| Đang ở login do deep link | Xóa pending hoặc giữ tạm có giới hạn, về home an toàn | App tự ném user trở lại login mãi |
| Đang ở xác minh tăng cường | Giữ nội dung đang xem hợp lệ; không thực hiện hành động nhạy cảm | Tiếp tục thao tác dù verify thất bại |
| Trong permission prompt | Ghi quyết định permission; giữ form | Mất dữ liệu nháp hoặc hỏi permission lại |
| Sau login thành công | Bỏ login/gate khỏi back stack theo policy | Back quay lại màn hình đăng nhập đã hết ý nghĩa |
| Trong màn hình chi tiết mở từ link | Back về danh sách/root hợp lý theo entry point | Back mở lại login hoặc dẫn đến màn hình trắng |
| Đang chờ mạng để kiểm tra quyền | Có Retry/Cancel, không chặn vô hạn | Người dùng kẹt spinner không có đường thoát |
| Đăng xuất khi đang có pending | Xóa pending liên quan account và thông tin nhạy cảm | Mở nội dung của tài khoản cũ sau login tài khoản mới |

Không dùng `popBackStack()` tùy tiện nhiều lần chỉ để “quay về nơi cũ”. Hãy thiết kế **back-stack invariant**, chẳng hạn sau cold-start login từ deep link, Back từ chi tiết đưa về danh sách; sau reauth tạm thời, Back về ngữ cảnh trước đó nếu quyền còn hợp lệ.

### Hệ quả cho Android và iOS

- **Android:** Navigation Component/Compose Navigation có back stack và hành vi Back theo graph; cần xác định destination gốc, `popUpTo`, `launchSingleTop` và cử chỉ predictive Back trong phạm vi phiên bản hỗ trợ.
- **iOS:** SwiftUI `NavigationStack` có path; modal login thường có chính sách dismiss riêng; không tự đẩy hai màn hình login vì nhiều callback trùng.
- **Cả hai:** pending navigation là state của luồng, còn back stack là cấu trúc điều hướng. Chúng liên hệ nhưng **không nên nhập thành một biến Boolean `shouldGoToDetail`**.

## 15. Bảo mật và quyền riêng tư khi khôi phục điều hướng

### 15.1. Dữ liệu ở mỗi ranh giới phải được kiểm tra lại

| Ranh giới | Rủi ro | Kiểm soát |
|---|---|---|
| Deep link/Intent/Universal Link | ID/URL giả, sai định dạng, open redirect | Allowlist host/route, parse và giới hạn input |
| Auth callback | Callback replay, request sai, token bị lộ | PKCE/state, xác minh redirect, bảo vệ session |
| Navigation arguments | Lộ token/PII qua state, log, analytics | Chỉ truyền ID tối thiểu, không truyền secrets |
| Đổi tài khoản | Mở dữ liệu account cũ trong UI account mới | Xóa/khóa pending, cách ly cache, authorization lại |
| Local cache/offline | Dữ liệu tồn tại sau logout hoặc quyền bị thu hồi | Chính sách xóa/khóa dữ liệu local, lưu trữ có bảo vệ |
| Permission OS | App gọi API sau khi permission bị từ chối/thu hồi | Kiểm tra tại thời điểm sử dụng và fallback |
| Backend authorization | Client bypass UI hoặc tự gọi API | Server xác thực/phân quyền cho mỗi thao tác |
| Telemetry | Logs chứa URL đầy đủ hoặc dữ liệu công việc | Chỉ ghi mã route/status không nhạy cảm, loại token/PII |

Một pending request **không phải capability token**. Chỉ biết `taskId` không cho phép truy cập. Ngay cả với deep link được mở qua App Links/Universal Links đã xác minh, backend vẫn quyết định tài khoản nào có thể đọc bản ghi.

### 15.2. Đăng xuất và quyền bị thu hồi giữa luồng

Nếu user đăng xuất hoặc backend thu hồi quyền khi app đang mở màn hình:

- Ngừng hiển thị dữ liệu không còn được phép theo policy, xóa state nhạy cảm khỏi UI.
- Vô hiệu hóa pending gắn tài khoản cũ và hủy request authorization đang chờ nếu hợp lý.
- Không giữ nguyên back stack chi tiết của người dùng cũ cho lần đăng nhập tài khoản mới.
- Khi backend phản hồi 401/403, phân biệt **401/session không hợp lệ** với **403/không đủ quyền** trong kiến trúc có dùng HTTP semantics tương ứng; không tự giả định mọi 403 đều cần login.
- Xử lý dữ liệu ngoại tuyến và queue đồng bộ của account cũ theo chính sách bảo mật và nghiệp vụ, không gửi bằng credential của người dùng mới.

## 16. Kiểm thử luồng khôi phục theo ma trận trạng thái

Điều hướng có nhiều biến: cách mở app, session, tài khoản, quyền, mạng, vòng đời, destination và hành động Back. Không cần chạy tất cả tổ hợp vô hạn, nhưng phải chọn **những ranh giới rủi ro cao** và ghi chính xác điều kiện. Các ca dưới đây là **đề xuất test**, không phải kết quả đã chạy.

| Mã | Tiền điều kiện / thao tác | Kết quả mong đợi | Lớp kiểm thử |
|---|---|---|---|
| **NAV-01** | Đã đăng nhập, nhấn CV-103 trong danh sách | Mở chi tiết một lần, Back hợp lý | UI/integration |
| **NAV-02** | Chưa đăng nhập, mở deep link hợp lệ tới CV-103 | Đến login; sau xác thực và có quyền mở đúng CV-103 | Android/iOS E2E |
| **NAV-03** | Login thất bại | Không mở CV-103; pending theo policy, lỗi rõ | Auth stub + UI |
| **NAV-04** | Hủy login/nhấn Back | Không lặp login vô hạn; đưa về nơi an toàn | UI/back stack |
| **NAV-05** | Login thành công nhưng backend trả không có quyền | Không hiển thị nội dung CV-103; xóa pending | Authorization integration |
| **NAV-06** | Task ID hợp lệ nhưng bản ghi không tồn tại | Màn hình không tìm thấy; không crash | Repository/UI |
| **NAV-07** | Deep link sai scheme/host/path hoặc ID quá dài | Bị từ chối trước khi mở route | Parser unit |
| **NAV-08** | Link A rồi link B khi đang login | Áp dụng chính sách chọn pending đã chốt, không mở cả hai bất ngờ | Coordinator unit |
| **NAV-09** | Kết quả authorization A về sau khi đã thay bằng B | Bỏ kết quả A cũ; chỉ xử lý request hiện hành | Concurrency test |
| **NAV-10** | Login callback bị phát hai lần | Không tạo hai back-stack entries hoặc replay hành động | Event/integration |
| **NAV-11** | Xoay màn hình khi login đang mở | Pending nhỏ được giữ/khôi phục theo policy, không mất nháp | Android lifecycle |
| **NAV-12** | Process death khi đang chờ login rồi mở lại | Không tin state cũ; khôi phục có giới hạn và xác minh lại | Device test |
| **NAV-13** | Pending quá hạn trước khi login xong | Hủy pending, báo trạng thái phù hợp | Clock/TTL unit |
| **NAV-14** | Người dùng đổi tài khoản khi có pending | Không mở dữ liệu tài khoản trước; kiểm tra lại quyền | Security integration |
| **NAV-15** | Session hết hạn khi đang sửa form chưa lưu | Nháp được giữ theo policy; không báo lưu thành công giả | Persistence/UX |
| **NAV-16** | Permission camera bị từ chối khi đang chỉnh sửa | Giữ form; có đường tiếp tục không dùng camera | Android/iPhone |
| **NAV-17** | Permission được cấp nhưng user đã rời màn hình | Không tự bật tác vụ cũ bất ngờ, owner an toàn | Lifecycle/UI |
| **NAV-18** | Mạng tắt, CV-103 chưa có local | Không mở dữ liệu giả; thông báo không thể xác minh/tải | Offline integration |
| **NAV-19** | Mạng tắt, CV-101 đã được lưu hợp lệ offline | Hiển thị theo chính sách offline của tài khoản, không tuyên bố sync | Device/offline |
| **NAV-20** | Đăng xuất trong lúc đang resolve quyền | Không mở chi tiết sau logout; không dùng cache account cũ | Concurrency/security |
| **NAV-21** | Reauth xong, nhấn Back từ đích | Không quay lại login vô nghĩa hoặc mất ngữ cảnh ngoài policy | Navigation UI |
| **NAV-22** | Deep link/notification khi app đang foreground và nhận lại Intent | Không tạo route trùng, xử lý liên kết mới đúng | Android lifecycle |
| **NAV-23** | OAuth/OIDC callback sai state hoặc redirect không hợp lệ | Không tạo session, không mở pending | Security/auth integration |
| **NAV-24** | Hành động “Xóa” cần reauth | Không tự xóa chỉ vì login thành công; cần confirm/transaction hợp lệ | Business test |
| **NAV-25** | Bản build release, phiên bản iOS/Android thực | App/Universal Links, permissions và back stack đúng theo cấu hình phát hành | Thiết bị thật |

Với `NAV-23`, sử dụng **test provider/mock hoặc môi trường xác thực được phép**. Không thử vượt bảo mật hệ thống người khác. Với ca permission, ghi rõ API và trạng thái quyền thực tế; nếu feature không tồn tại, đánh dấu `N/A` có lý do, không tự báo PASS.

### 16.1. Unit test điều phối cổng

Ví dụ Kotlin dùng JUnit và `decideFirstGate` ở mục 7:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PendingNavigationGateTest {
    private val pending = PendingNavigation(
        requestId = "req-101",
        route = RequestedRoute.TaskDetail("CV-103"),
        createdAtEpochMillis = 1_000L,
        expectedAccountId = "account-A"
    )

    @Test
    fun notAuthenticatedRequiresLogin() {
        val decision = decideFirstGate(
            pending,
            AuthSnapshot(isAuthenticated = false, accountId = null)
        )
        assertEquals(GateDecision.RequireLogin, decision)
    }

    @Test
    fun wrongAccountCannotReusePending() {
        val decision = decideFirstGate(
            pending,
            AuthSnapshot(isAuthenticated = true, accountId = "account-B")
        )
        assertEquals(
            GateDecision.Denied("Tài khoản đã thay đổi"),
            decision
        )
    }

    @Test
    fun correctAccountStillNeedsAuthorization() {
        val decision = decideFirstGate(
            pending,
            AuthSnapshot(isAuthenticated = true, accountId = "account-A")
        )
        assertEquals(GateDecision.ResolveAuthorization, decision)
    }
}
```

Các test này chứng minh **logic cổng đầu tiên**, không chứng minh token hợp lệ, quyền backend, TTL hoặc process death. Phải test bổ sung authorization use case và E2E với session test hợp lệ. `createdAtEpochMillis` trong ví dụ là dữ liệu giả định, không phải mốc thời gian hiện hành.

### 16.2. Mẫu biên bản một ca end-to-end

```text
Case: NAV-02
App/build: [bundle/application ID, version, build number thực tế]
Nền tảng: Android / iOS, model + OS version
Khởi chạy: app chưa chạy / app foreground / app background
Link: https://app.example.invalid/tasks/CV-103 (placeholder)
Auth ban đầu: chưa đăng nhập
Tài khoản đăng nhập: [mã thử không nhạy cảm]
Quyền backend sau login: Allowed / Denied / NotFound
Các bước:
  1. Mở liên kết bằng cơ chế test phù hợp.
  2. Quan sát màn hình login và route pending.
  3. Đăng nhập bằng tài khoản thử hợp lệ.
  4. Quan sát chi tiết và nhấn Back.
Expected: chỉ mở CV-103 sau khi có quyền; login không còn vô nghĩa trong Back.
Actual: [điền kết quả quan sát]
RequestId/route status: [mã nội bộ, không ghi access token]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [ảnh/log đã bỏ dữ liệu riêng tư]
```

Đây là **mẫu** để người học điền, không phải kết quả đã kiểm thử. Trong một app thật, không đưa full access token, OAuth authorization code, OTP, ảnh hoặc nội dung công việc riêng tư vào báo cáo.

## 17. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Phương án kiểm tra/chỉnh |
|---|---|---|
| Sau login luôn trở về Home | Chỉ lưu Boolean `isLoggedIn`, không lưu pending destination | Lưu route tối thiểu và resolve lại sau auth |
| Login thành công nhưng mở màn hình không có quyền | Coi authentication là authorization | Backend/use case kiểm tra theo tài nguyên |
| Back quay lại login sau khi đã vào chi tiết | Không dọn route login/gate theo policy | Thiết kế lại back stack, `popUpTo`/path |
| App chuyển login liên tục | Gate không có trạng thái Cancelled/Consumed | State machine và event một lần |
| Mở hai màn hình chi tiết | Callback đôi, onNewIntent lặp, effect chạy lại | Request ID, navigation owner và kiểm thử duplicate |
| User đổi account nhưng vẫn thấy task cũ | Pending/cache không gắn account hoặc không reauthorize | Reset/cách ly state, kiểm tra lại theo account |
| Deep link sai URL vẫn đi vào màn hình | Parser lấy substring đơn giản, thiếu allowlist | Kiểm tra URI toàn phần và route schema |
| Rotation làm mất đích chờ | Pending chỉ ở local view state | ViewModel/SavedStateHandle hoặc cơ chế khôi phục phù hợp |
| Process death làm lộ màn hình trước login | Tin path được restore và chưa kiểm tra phiên | Splash/gate xác minh lại auth/authorization |
| Xin permission liên tục | Gọi launcher trong render/onResume | Chỉ hỏi theo sự kiện và trạng thái quyền |
| Từ chối camera làm mất bản nháp | Trộn permission với state form | Tách event camera và dữ liệu nhập |
| Offline nhưng app báo đã sync | Gắn kết quả lưu local với backend state | Trạng thái local và sync tách riêng |
| Mạng chậm làm route cũ mở sau route mới | Không kiểm tra request revision khi callback đến | Hủy/bỏ kết quả stale; kiểm tra requestId |
| Bấm Xóa trước reauth, login xong tự xóa | Phát lại side effect không có xác nhận | Trở về màn hình confirm/idempotent workflow |
| OAuth callback mở được màn hình nhưng không có session | Chỉ kiểm tra URL callback, chưa validate giao thức | PKCE/state/token exchange qua auth provider |
| Một ViewModel giữ NavController/Fragment | Owner UI bị giữ quá lâu, khó test | Event/route typed; UI sở hữu navigation |

## 18. Quy trình triển khai trong dự án thật

Một kế hoạch có thể triển khai theo thứ tự:

**Bước 1 — Kiểm kê các entry point.** Liệt kê mở từ menu, thông báo, deep link, App Links/Universal Links, widget, shortcut và callback từ đăng nhập ngoài ứng dụng. Ghi app hỗ trợ cold start hay foreground cho từng loại.

**Bước 2 — Định nghĩa route schema.** Sử dụng route có kiểu, ID ổn định, allowlist đường dẫn, kiểm tra URI và xác định dữ liệu không được đưa vào navigation args.

**Bước 3 — Định nghĩa gates.** Với mỗi route, phân biệt cần session, cần step-up, cần authorization cụ thể, có cần OS permission hay không. Không xin permission không liên quan chỉ để mở màn hình đọc dữ liệu.

**Bước 4 — Chọn owner và persistence.** Navigation coordinator giữ pending tối thiểu, UI nav owner giữ back stack, auth repository giữ session, repository giữ dữ liệu/nháp. Ghi rõ pending có sống qua rotation/process death không và TTL.

**Bước 5 — Xác định policy cho cancel, failure và account switch.** Với mỗi gate, chọn một màn hình an toàn và đường Retry/Cancel có giới hạn. Không để pending vô hạn hoặc stale route bị mở sau khi đã đổi tài khoản.

**Bước 6 — Tích hợp một lần giữa auth và navigation.** Callback auth chỉ cập nhật session/transaction; coordinator re-evaluate quyền và phát Ready một lần. Không để từng màn hình tự “nếu logged in thì navigate” độc lập.

**Bước 7 — Giữ dữ liệu nghiệp vụ độc lập.** Một tác vụ Lưu hoặc sync phải có commit/transaction/idempotency; route được khôi phục không đồng nghĩa giao dịch đã thành công.

**Bước 8 — Kiểm thử các biến thể.** Unit test parser/state machine, integration auth+authorization, UI/back-stack test, thiết bị thật và build release. Ghi điều kiện và kết quả; đừng đánh dấu PASS cho ca chưa chạy.

**Bước 9 — Theo dõi vận hành không lộ bí mật.** Có thể ghi loại route, loại gate, kết quả Denied/Expired/Consumed, thời gian xử lý và lỗi UX theo policy. Không log token, raw authorization code, URL có dữ liệu cá nhân hoặc payload công việc.

## 19. Bài tập: khôi phục đúng công việc sau xác thực và quyền

### Đề bài

Ứng dụng Nhật ký công việc có ba route: **danh sách**, **chi tiết công việc** và **biểu mẫu sửa**. Dữ liệu thử:

| ID | Tên công việc | Khả năng truy cập theo tài khoản thử |
|---|---|---|
| `CV-101` | Gọi khách hàng | Tài khoản A xem được; có bản lưu offline hợp lệ |
| `CV-102` | Gửi báo cáo | Tài khoản A xem và sửa được |
| `CV-103` | Kiểm tra thiết bị | Tài khoản A xem được, tài khoản B không được xem |

Các URL ví dụ dùng host `app.example.invalid`. Ứng dụng có màn hình login, một dịch vụ giả lập `AuthSessionProvider` và một authorization use case có thể trả `Allowed/Denied/NotFound/UnavailableOffline`. Tính năng chụp ảnh tùy chọn yêu cầu quyền hệ điều hành khi dùng API camera trực tiếp. Người học **không cần kết nối hệ thống đăng nhập production thật**; dùng môi trường test hoặc fake có hợp đồng rõ.

**Yêu cầu:**

1. Vẽ state diagram cho luồng “mở `CV-103` → login → authorize → chi tiết”, gồm cancel, denied, expired và offline.
2. Định nghĩa `RequestedRoute`, `PendingNavigation` và `requestId`; giải thích vì sao không lưu toàn bộ raw URL hoặc token.
3. Thiết kế parser chỉ nhận HTTPS, host và đường dẫn cho phép; viết test URL sai/sai ID.
4. Trên Android, dùng Navigation Compose hoặc Fragment Navigation với một owner back stack; chỉ navigate khi coordinator trả Ready. Nếu dùng SwiftUI, mô tả path với `NavigationStack`.
5. Thực hiện luồng login khi chưa có session; sau login tài khoản A phải kiểm tra quyền của CV-103 rồi mới mở. Với tài khoản B, phải từ chối, không leak dữ liệu.
6. Thử hai deep link A và B gần nhau khi login đang mở; chỉ rõ chính sách “mới nhất thắng” hoặc policy khác và test callback stale.
7. Thử mở form CV-102, sửa nội dung, session hết hạn. Sau reauth phải giữ nháp theo policy, không tự gọi Lưu lại nếu chưa có xác nhận hợp lệ.
8. Thử nút Chụp ảnh bị từ chối quyền; bảo đảm vẫn lưu CV-102 không ảnh nếu sản phẩm cho phép.
9. Mô tả và nếu có thể thực thi `NAV-02`, `NAV-04`, `NAV-05`, `NAV-09`, `NAV-11`, `NAV-14`, `NAV-16`, `NAV-18`, `NAV-20` và `NAV-24`. Ghi `BLOCKED` khi thiếu thiết bị hoặc môi trường, không suy kết quả từ kịch bản.
10. Nộp bảng expected/actual có thiết bị, OS, app build, account test, kết quả gate, pending ID và màn hình cuối; không đưa token/OTP lên ảnh chụp hoặc log.

### Bảng tự đối chiếu thiết kế

| Thành phần | Owner | Tiêu chí an toàn |
|---|---|---|
| Parser deep link | Entry point của app | Allowlist host/route; không đọc dữ liệu trước xác thực |
| Pending destination | Navigation coordinator | Typed, có requestId, TTL, account policy, consume một lần |
| Auth session | Auth repository/provider | Lưu credentials bằng cơ chế bảo vệ; callback xác minh đúng |
| Authorization | Backend/use case | Kiểm tra tài nguyên theo người dùng hiện tại |
| Back stack | NavController/NavigationStack | Không đưa user trở lại login vô nghĩa |
| OS permission | API hệ điều hành + owner event | Hỏi đúng lúc, từ chối có fallback |
| Bản nháp đang sửa | Form owner + repository nếu cần bền vững | Không mất khi reauth/rotation trái hợp đồng |
| Công việc đã lưu | Repository/database | Độc lập việc màn hình login/route có mở hay không |
| Hàng đợi sync | Hạ tầng background/repository | Không gửi nhầm dữ liệu tài khoản cũ |

### Checklist trước khi nộp

- [ ] Có phân biệt authentication, authorization và OS permission trong thiết kế.
- [ ] Pending chỉ chứa route ID và metadata tối thiểu, không chứa token hoặc nội dung nhạy cảm.
- [ ] Route đến từ deep link được parse theo allowlist, không được tin chỉ vì URL hợp định dạng.
- [ ] Sau login có kiểm tra authorization và kiểm tra lại account/TTL/requestId.
- [ ] Callback lặp, result đến muộn, rotation và process death không tự mở sai màn hình.
- [ ] Cancel/Back không tạo vòng lặp đăng nhập hoặc mở lại hành động bị hủy.
- [ ] Permission từ chối không làm mất form; không có vòng lặp permission prompt.
- [ ] Chỉ thực thi side effect nghiệp vụ theo hợp đồng; không tự xóa/gửi thanh toán khi login thành công.
- [ ] Dữ liệu offline và pending sync không bị nhầm với navigation state.
- [ ] Có kiểm thử bằng account A và B; quyền backend được thực thi thật hoặc fake hợp đồng rõ.
- [ ] Báo cáo có expected/actual thật, PASS/FAIL/BLOCKED/N/A và không lộ credentials.

### Câu hỏi tự kiểm tra

1. Vì sao lưu `isLoggedIn = true` là chưa đủ để quay lại đúng công việc sau login?
2. Vì sao sau khi đăng nhập thành công vẫn phải kiểm tra quyền xem CV-103 từ nguồn nghiệp vụ?
3. Nếu người dùng đổi sang tài khoản B, có được tự khôi phục pending CV-103 của tài khoản A không?
4. Vì sao việc khôi phục một màn hình chi tiết khác với phát lại lệnh “Xóa công việc”?
5. Khi auth callback đến sau khi người dùng mở một link khác, cần dùng thông tin gì để bỏ callback stale?
6. `SavedStateHandle`, `rememberSaveable` và SwiftUI path có thay thế database và auth repository không?
7. Vì sao ứng dụng có thể mở CV-101 offline nhưng không nhất thiết được mở CV-103 chưa từng tải, dù cả hai ID đều hợp lệ?
8. Sau khi từ chối quyền camera, đâu là trải nghiệm hợp lý để không làm mất bản nháp đang sửa?
9. Tại sao route parser đúng và App Links/Universal Links verified vẫn chưa đủ để bảo vệ API backend?
10. Khi login đã thành công, phải thay đổi back stack như thế nào để Back không quay lại màn hình login mà vẫn tôn trọng trường hợp reauth giữa form?

**Kết luận:** khôi phục luồng sau đăng nhập, xác thực hoặc quyền truy cập là bài toán **quản lý ý định, danh tính, trạng thái và back stack**, chứ không chỉ gọi `navigate()` sau một callback thành công. Hãy lưu đích đến có kiểu và giới hạn, kiểm tra lại session/quyền theo tài khoản hiện tại, xử lý cancel/expiry và quyền hệ điều hành riêng, tránh phát lại side effect, rồi bảo toàn dữ liệu đã lưu và bản nháp trong điều kiện offline, rotation hoặc process death. Một luồng tốt đưa người dùng về **đúng nơi họ được phép đến** mà không đánh mất ngữ cảnh hoặc mở ra đường truy cập trái phép.
