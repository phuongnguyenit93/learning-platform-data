# Mô hình hóa màn hình, luồng và điểm vào ứng dụng

## Mục tiêu và bối cảnh

Một ứng dụng di động không chỉ là tập hợp các màn hình nối với nhau bằng nút bấm. Người dùng có thể mở ứng dụng từ biểu tượng, nhấn một liên kết gửi qua tin nhắn, chạm thông báo đẩy, trở lại từ màn hình đăng nhập, khôi phục một tác vụ đang dở hoặc mở cùng ứng dụng trong hai cửa sổ trên iPad. Mỗi hành động đều đặt câu hỏi: **ứng dụng phải đến màn hình nào, với dữ liệu nào, theo điều kiện gì, và khi bấm Back thì đi đâu?**

Nếu điều hướng được cài bằng những lời gọi rời rạc như “từ màn hình A mở B”, ứng dụng dễ sinh lỗi: màn hình chi tiết hiện sai phiếu, một liên kết truy cập vượt qua đăng nhập, người dùng trở lại màn hình không còn hợp lệ, hai tab dùng chung back stack ngoài ý muốn, hoặc dữ liệu đang nhập bị mất sau khi tiến trình bị hệ điều hành thu hồi.

Bài thuộc chương **Điều hướng và trạng thái** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời xem xét lựa chọn đa nền tảng. Trọng tâm là **mô hình hóa đích điều hướng, luồng người dùng, điểm vào và mối quan hệ giữa navigation state với dữ liệu ứng dụng**, trước khi chọn API cụ thể của Android hoặc iOS.

Sau bài học, bạn có thể:

- Phân biệt **màn hình**, **đích (destination)**, **route**, **luồng (flow)**, **điểm vào (entry point)**, **back stack** và **trạng thái màn hình**.
- Vẽ sơ đồ các nhánh đăng nhập, danh sách, chi tiết, tạo phiếu, quét mã và xử lý xung đột.
- Thiết kế route chỉ mang dữ liệu cần để **xác định đích**, không chứa bản sao lớn hoặc dữ liệu nhạy cảm.
- Xử lý điểm vào từ launcher, deep link/App Link/Universal Link, thông báo, shortcut, widget và share intent.
- Phân biệt điều hướng do người dùng thực hiện với **yêu cầu điều hướng từ nguồn ngoài chưa được tin cậy**.
- Tổ chức back stack, navigation up, tab, modal, quá trình khôi phục và nhiều cửa sổ đúng ý định sản phẩm.
- Áp dụng các nguyên tắc cho **Jetpack Compose Navigation/Android intents** và **SwiftUI NavigationStack/UIKit**.
- Giữ dữ liệu ngoại tuyến và công việc đang chờ độc lập với vòng đời của màn hình; kiểm thử tình huống cold start, process death và quyền thay đổi.

## 1. Từ nhu cầu sản phẩm đến mô hình điều hướng

Trước khi viết `navController.navigate(...)` hoặc `NavigationLink`, hãy thống nhất ngôn ngữ mô tả ứng dụng.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ của ứng dụng kiểm kê |
|---|---|---|
| **Screen / màn hình** | Người dùng đang thấy và thao tác ở đâu? | Danh sách phiếu, chi tiết phiếu, màn quét mã |
| **Destination / đích** | Điểm được hệ thống navigation nhận diện là gì? | `InventoryList`, `FormDetail(formID)` |
| **Route** | Đích được biểu diễn và truyền qua hệ thống ra sao? | `forms/7f...e2` nội bộ hoặc liên kết HTTPS tới phiếu |
| **Navigation graph** | Những đích nào hợp lệ và nối với nhau như thế nào? | Danh sách → Chi tiết → Sửa hoặc tạo mới |
| **Flow / luồng** | Chuỗi bước có mục tiêu nghiệp vụ và điều kiện kết thúc nào? | Tạo phiếu → Quét/nhập tay → Kiểm tra → Lưu cục bộ |
| **Entry point / điểm vào** | Hành động nào khiến ứng dụng được mở hoặc chuyển hướng? | Launcher, thông báo, App Link, widget |
| **Back stack / navigation history** | Người dùng quay lại qua những điểm nào? | Chi tiết → Danh sách, hoặc quay về màn trước trong cùng tab |
| **UI state** | Màn hình hiện loading/content/error/draft nào? | `Loading`, `PendingSync`, `Conflict` |
| **App/session state** | Người dùng và ứng dụng đang ở điều kiện nào? | Chưa đăng nhập, đã đăng nhập, hết phiên, bị khóa |
| **Data state** | Sự thật nghiệp vụ được lưu ở đâu? | Phiếu trong database, outbox chờ đồng bộ |

**Route không phải màn hình được vẽ.** Hai route có thể dùng cùng một screen component với ID khác nhau; một screen có thể hiển thị nhiều UI state. **Màn hình không phải dữ liệu:** `FormDetail(formID)` chỉ xác định cần hiển thị phiếu nào, không bảo đảm phiếu tồn tại hoặc người dùng có quyền xem.

### 1.1. Mô hình ba lớp

```mermaid
flowchart TB
    ENTRY["Entry point: launcher / link / push / widget"] --> ROUTE["Route resolver và navigation state"]
    ROUTE --> AUTH["Điều kiện: phiên / quyền / trạng thái dữ liệu"]
    AUTH --> SCREEN["Screen: UIKit / SwiftUI / Compose"]
    SCREEN --> MODEL["ViewModel / presentation state"]
    MODEL --> DOMAIN["Use case / repository"]
    DOMAIN --> DATA["Database, outbox, API"]
    DATA --> MODEL
    SCREEN -->|"Sự kiện người dùng"| ROUTE
```

Mục đích của sơ đồ là **tách định tuyến và điều kiện truy cập khỏi phần hiển thị**. Route resolver biết phải mở destination nào; auth guard biết có được vào đó ngay không; repository mới cung cấp bản ghi thực tế. Nếu thiếu một bước, một liên kết ngoài có thể đưa người dùng vào một màn hình “trống” hoặc tạo cảm giác đã xem được dữ liệu khi chưa có quyền.

### 1.2. Ba nguyên tắc nền tảng

1. **Điều hướng diễn tả ý định:** mở phiếu có ID X, đi tới màn hình nhập mới, hoặc trở về danh sách. Đừng truyền trực tiếp một `Activity`, `UIViewController` hay đối tượng camera qua route.
2. **Dữ liệu có nguồn chân lý riêng:** màn hình được tạo lại phải có khả năng tải lại phiếu từ repository. Route chỉ cần mang khóa để xác định phiếu.
3. **Mọi điểm vào đều đi qua cùng điều kiện:** mở chi tiết bằng nút bấm, App Link hay notification đều phải kiểm tra đăng nhập, quyền sở hữu và sự tồn tại của phiếu.

## 2. Thiết kế danh mục màn hình trước khi vẽ các mũi tên

Giả sử ứng dụng **Kiểm Kê Nhanh** có tính năng: đăng nhập, xem danh sách phiếu, tạo phiếu mới, quét mã bằng camera hoặc nhập tay khi từ chối quyền, lưu phiếu ngoại tuyến, đồng bộ lên backend và xử lý xung đột.

### 2.1. Bảng kiểm kê màn hình

| Màn hình | Đích nội bộ minh họa | Input cần thiết | Quyền/điều kiện | Trạng thái cần xử lý |
|---|---|---|---|---|
| Khởi động | `LaunchGate` | Không | Đang kiểm tra phiên và cấu hình | Loading / ready / cần đăng nhập |
| Đăng nhập | `SignIn` | Return target tùy chọn ở điều phối, không đưa token vào URL | Chưa xác thực hoặc phiên hết hạn | Form / lỗi / đang xác thực |
| Danh sách phiếu | `InventoryList` | Filter tùy chọn | Tài khoản hợp lệ | Loading / empty / content / error |
| Tạo phiếu | `CreateForm` | Có thể nhận draft ID | Có quyền tạo | Draft / validation / saving |
| Chi tiết phiếu | `FormDetail(formID)` | ID ổn định | Có quyền đọc đúng phiếu | Loading / not found / forbidden / content |
| Sửa phiếu | `EditForm(formID)` | ID ổn định | Có quyền sửa, không xung đột | Draft / saving / conflict |
| Quét mã | `ScanCode` hoặc modal con của form | Context tác vụ/draft ID cần thiết | Camera permission và phần cứng | Checking / scanning / denied / unavailable |
| Hàng đợi đồng bộ | `SyncStatus` | Filter tùy chọn | Tài khoản hợp lệ | Pending / synced / needs attention |
| Giải quyết xung đột | `ResolveConflict(formID)` | ID ổn định | Có xung đột và quyền xử lý | Loading / conflict details / resolved |
| Cài đặt | `Settings` | Không | Tùy chính sách app | Preferences / session |

**Bảng này là hợp đồng thiết kế.** Nếu một đích không có ID hoặc điều kiện truy cập rõ ràng, nhóm phải làm rõ trước khi tạo nhiều link và notification tới đích ấy.

### 2.2. Đừng mô hình hóa mọi trạng thái như một màn hình mới

Ví dụ `FormDetail(formID)` có thể có các UI state:

```text
Loading
Content(form, syncStatus)
NotFound
AccessDenied
Error(retryable)
```

Những trạng thái này thường là **các cách hiển thị của cùng một destination**, không cần chuyển tới năm màn hình navigation khác nhau. Ngược lại, luồng yêu cầu người dùng **giải quyết xung đột** có thể cần một destination riêng, vì nó có form, hành động, quyền và chính sách Back khác biệt.

### 2.3. Phân biệt màn hình và flow

Màn hình quét mã là một destination hoặc modal phục vụ một bước. Luồng **Tạo phiếu** gồm nhiều bước hơn:

```mermaid
flowchart LR
    LIST["Danh sách phiếu"] --> CREATE["Tạo phiếu"]
    CREATE --> CHOICE{"Nhập mã bằng?"}
    CHOICE --> SCAN["Quét camera"]
    CHOICE --> MANUAL["Nhập thủ công"]
    SCAN --> VALIDATE["Kiểm tra thông tin"]
    MANUAL --> VALIDATE
    VALIDATE --> SAVE{"Ghi cục bộ thành công?"}
    SAVE -->|"Có"| PENDING["Phiếu đã lưu: chờ đồng bộ"]
    SAVE -->|"Không"| RETRY["Giữ draft và cho thử lại"]
    RETRY --> VALIDATE
    PENDING --> DETAIL["Chi tiết phiếu"]
```

Tính năng camera có thể bị từ chối quyền, nhưng **không nên chặn cả luồng tạo phiếu** nếu sản phẩm có phương án nhập tay. Việc lựa chọn màn hình hay modal là quyết định UX; tính đúng đắn của phiếu phải thuộc use case và data layer.

## 3. Mô hình hóa luồng như một máy trạng thái

Luồng giúp người dùng đạt một mục tiêu, còn **máy trạng thái** giúp xác định bước hợp lệ và điều kiện chuyển bước. Tư duy này tránh việc các callback độc lập cùng gọi navigate rồi tạo nhiều màn hình trùng.

### 3.1. Ví dụ trạng thái phiên đăng nhập

```mermaid
stateDiagram-v2
    [*] --> CheckingSession
    CheckingSession --> SignedIn: Phiên hợp lệ
    CheckingSession --> SignedOut: Chưa đăng nhập
    CheckingSession --> NeedsRecovery: Cấu hình hoặc dữ liệu cần xử lý
    SignedOut --> Authenticating: Người dùng gửi thông tin đăng nhập
    Authenticating --> SignedIn: Xác thực thành công
    Authenticating --> SignedOut: Sai thông tin / hủy
    SignedIn --> SignedOut: Đăng xuất
    SignedIn --> SignedOut: Phiên hết hạn cần đăng nhập lại
    NeedsRecovery --> CheckingSession: Thử lại / khôi phục
```

**Không xây flow bằng một boolean `isLoggedIn` đặt riêng trong từng màn hình.** Một trạng thái `CheckingSession` rõ ràng tránh việc app chớp hiện nội dung protected rồi lập tức chuyển tới SignIn khi vừa cold start.

### 3.2. Sự kiện, trạng thái và điều kiện bảo vệ

| Sự kiện | Trạng thái/điều kiện | Quyết định | Hành động UI |
|---|---|---|---|
| Mở ứng dụng từ icon | Đang kiểm tra phiên | Chưa quyết định destination cuối | Hiện launch gate |
| Nhấn link phiếu X | Chưa đăng nhập | Giữ target hợp lệ ở pending route | Hiện SignIn |
| Đăng nhập thành công | Có pending route X | Kiểm tra quyền và dữ liệu X | Mở X hoặc màn báo phù hợp |
| Nhấn link phiếu X | Đã đăng nhập nhưng không có quyền | Không mở dữ liệu X | Hiện AccessDenied/đích an toàn |
| Bấm Lưu phiếu | Validation hợp lệ, DB commit thành công | Phiếu tồn tại bền vững | Mở chi tiết phiếu hoặc báo SavedLocally |
| Tác vụ đồng bộ thất bại do mất mạng | Outbox còn pending | Không xóa phiếu | Ở màn hình hiện tại, cập nhật trạng thái |
| Người dùng đăng xuất | Có dữ liệu thuộc tài khoản cũ | Xóa scope điều hướng nhạy cảm, bảo vệ dữ liệu theo chính sách | Chuyển SignIn, không Back vào nội dung cũ |

Nếu hai nguồn cùng gửi sự kiện, ví dụ notification mở chi tiết và lifecycle restoration cũng muốn mở một destination, cần có **chính sách ưu tiên** rõ ràng. Không để thứ tự callback ngẫu nhiên quyết định màn hình xuất hiện.

### 3.3. Điều kiện (guard) khác điều hướng

Một `guard` trả lời **có được thực hiện hành động không**; navigation thực hiện **đi đâu nếu được phép**. Ví dụ:

```text
OpenForm(formID):
    parse and validate identifier
    if session checking:
        hold pending target
    else if signed out:
        remember intended target and show SignIn
    else:
        load form and check server-side authorization
        if allowed: show FormDetail(formID)
        if missing: show NotFound or safe fallback
        if denied: show AccessDenied
```

Đây là **giả mã kiến trúc**. Giao diện có thể navigate tới một `FormDetail` ở trạng thái Loading trước khi repository kiểm tra quyền; quan trọng là **không hiển thị nội dung nhạy cảm trước kiểm tra**, và backend luôn thực thi phân quyền thật. Không coi client-side guard là lớp bảo mật duy nhất.

## 4. Thiết kế route contract và dữ liệu truyền giữa màn hình

### 4.1. Route thường mang khóa, không mang cả bản ghi

Hai cách truyền dữ liệu:

```text
Không nên:
    Navigate(FormDetail, fullFormObjectIncludingPhotosAndTokens)

Nên:
    Navigate(FormDetail, formID = "d2bc...be91")
    FormDetail -> Repository.load(formID)
```

Truyền cả object khiến bản sao bị cũ khi người dùng sửa dữ liệu ở một scene khác, gây lỗi serialization khi restore và làm lộ dữ liệu không cần thiết qua intent/URL/log. ID ổn định giúp màn hình mới **khôi phục dữ liệu từ nguồn chân lý**.

### 4.2. Bảng hợp đồng route

| Route | Tham số | Kiểu và validation | Quy tắc truy cập | Back/Up |
|---|---|---|---|---|
| `inventory` | Không | — | SignedIn | Thoát hoặc về parent phù hợp |
| `forms/create` | Draft ID tùy chọn | UUID đã kiểm tra | Có quyền tạo | Về danh sách; cảnh báo draft chưa lưu nếu cần |
| `forms/{formID}` | `formID` | UUID hoặc ID chuẩn của hệ thống | Có quyền đọc phiếu | Về danh sách hoặc nguồn mở được thiết kế |
| `forms/{formID}/edit` | `formID` | ID ổn định | Có quyền sửa | Về chi tiết, giữ/cảnh báo draft |
| `sync` | Filter tùy chọn | Enum allowlist | SignedIn | Về tab trước |
| `conflicts/{formID}` | `formID` | ID ổn định | Có conflict và quyền xử lý | Về chi tiết/sync theo flow |

Một route **nội bộ** trong navigation graph không nhất thiết phải trùng đường dẫn **được xuất ra bên ngoài**. Ví dụ app dùng `forms/{formID}` cho navigation nội bộ, nhưng public link là `https://links.example.com/forms/{formID}`. Cần một lớp ánh xạ để không làm lộ toàn bộ graph nội bộ ra public URL.

### 4.3. Route kiểu dữ liệu có cấu trúc

Biểu diễn có kiểu giúp hạn chế lỗi dùng chuỗi rời rạc:

```kotlin
// Mẫu domain/presentation Kotlin, không phụ thuộc trực tiếp vào Compose.
sealed interface AppDestination {
    data object InventoryList : AppDestination
    data object CreateForm : AppDestination
    data class FormDetail(val formId: String) : AppDestination
    data class EditForm(val formId: String) : AppDestination
    data object SyncStatus : AppDestination
}
```

```swift
// Mẫu route Swift có thể dùng với NavigationStack.
enum InventoryDestination: Hashable {
    case inventoryList
    case createForm
    case formDetail(id: UUID)
    case editForm(id: UUID)
    case syncStatus
}
```

Hai ví dụ trên trình bày **mô hình hóa**, chưa phải setup navigation hoàn chỉnh. Mã nguồn sản phẩm nên thống nhất quy tắc ID, quyền truy cập, khả năng restore và chuyển đổi giữa route nội bộ với liên kết ngoài.

### 4.4. Điều hướng theo dữ liệu tạm khác điều hướng theo bản ghi đã lưu

Một form chưa lưu có thể có:

- **Draft ID** dùng để khôi phục hoặc auto-save bản nháp.
- **Form ID** cấp khi commit phiếu đã lưu.
- **Operation ID** của outbox để retry gửi lên server.

Chúng có **vai trò khác nhau**; không tái sử dụng một giá trị làm mọi loại ID chỉ vì đều là UUID. Route tới màn `CreateForm(draftID)` có thể mở nháp đang sửa, trong khi `FormDetail(formID)` chỉ đọc bản ghi đã commit. Khi server trả ID riêng, repository quản lý ánh xạ với ID nội bộ để navigation và offline state vẫn ổn định.

## 5. Back stack, Back, Up, tab và modal

### 5.1. Back khác Up

**Back** thường mang nghĩa quay lại lịch sử thao tác/ngăn xếp hiện tại hoặc thoát một lớp giao diện. **Up** thể hiện đi về **cấp cha logic** trong hệ phân cấp ứng dụng. Trong nhiều luồng chúng trùng nhau, nhưng không phải luôn vậy.

Ví dụ: người dùng mở chi tiết phiếu trực tiếp từ một notification khi ứng dụng chưa có danh sách trong back stack. Nhấn Back có thể trở về ứng dụng trước hoặc màn hình chính theo task được thiết kế. Nút Up của màn chi tiết có thể đưa về **Danh sách phiếu** theo quan hệ cha–con của sản phẩm.

Không tạo back stack giả tùy tiện nếu UX không yêu cầu. Với Android, task/back stack và hệ thống gesture/back handling có các quy tắc nền tảng; với iOS, `NavigationStack`, nút Back và dismiss của sheet có semantics riêng.

### 5.2. Một tab thường nên có lịch sử riêng

Ứng dụng có ba tab: Phiếu, Đồng bộ, Cài đặt. Người dùng mở **Chi tiết phiếu A** trong tab Phiếu, sang tab Đồng bộ rồi quay lại. Có hai lựa chọn:

- **Giữ history theo tab:** quay lại tab Phiếu vẫn ở chi tiết A.
- **Reset về root của tab:** quay lại tab Phiếu thấy danh sách.

Cả hai đều có thể đúng, nhưng phải là **quyết định sản phẩm được kiểm thử**. Đừng dùng một `popUpTo` hoặc một `NavigationPath` chung không chủ đích khiến tab này xóa history của tab khác.

### 5.3. Modal không phải mọi lúc là một route trên stack

Quét mã có thể được trình bày dạng sheet/modal trên màn Tạo phiếu. Khi người dùng quét xong:

1. Scanner trả kết quả `Scanned(code)` hoặc `Cancelled`.
2. Màn Tạo phiếu cập nhật draft/validation.
3. Modal được dismiss và tài nguyên camera được giải phóng.

Một màn hình `ScanCode` chỉ phục vụ một bước **không nên tự quyết định lưu phiếu lên server** hay giữ nhiệm vụ đồng bộ. Nếu người dùng từ chối quyền camera, scanner trả `PermissionDenied`; host có thể hiện đường nhập thủ công.

### 5.4. Back khi có dữ liệu đang sửa

Nếu form có thay đổi chưa commit, cần hợp đồng rõ:

```text
OnBackRequested:
    if draft is unchanged or safely auto-saved:
        navigate back
    else:
        show "Lưu nháp / Bỏ thay đổi / Tiếp tục sửa"
```

Phải xử lý đúng sự kiện Back của nền tảng, thao tác toolbar Up, vuốt pop/dismiss khi có thể và hành động đóng khác; tránh chỉ chặn một nút trong UI nhưng gesture hệ thống lại làm mất dữ liệu. Tuy nhiên, **không dùng Back handler để thay cho persistence** khi tiến trình bị kết thúc đột ngột.

## 6. Những điểm vào ứng dụng ngoài màn hình chính

Điểm vào là **cửa** để hệ điều hành hoặc người dùng đưa ứng dụng tới một mục tiêu. Không phải điểm vào nào cũng bảo đảm app đã có Activity/scene foreground hoặc user session hợp lệ.

| Điểm vào | Android | iOS | Điều kiện cần xử lý |
|---|---|---|---|
| Biểu tượng ứng dụng | Launcher activity/task | App/scene được mở | Session restore và root đích |
| Liên kết HTTPS đã liên kết với app | Android App Links / VIEW intent | Universal Links | Xác minh domain, parse path, quyền truy cập |
| Custom URL scheme | Intent filter tùy cấu hình | URL scheme đã đăng ký | Có nguy cơ scheme collision/hijacking; không coi như chứng thực |
| Notification do người dùng chạm | `PendingIntent` mở Activity phù hợp | UNUserNotificationCenter response | Payload không tin cậy, target hợp lệ, tránh điều hướng lặp |
| App shortcut | Static/dynamic shortcuts | Quick Actions phù hợp | Target và khả năng phục hồi session |
| Widget | PendingIntent/Deep link phù hợp | Widget URL / App Intent tùy phiên bản | Không nhét dữ liệu nhạy cảm vào URL |
| Chia sẻ nội dung từ app khác | `ACTION_SEND`/`ACTION_SEND_MULTIPLE` | Share Extension/điểm nhận phù hợp | Kiểm tra MIME/UTType, giới hạn kích thước, quyền URI |
| Khôi phục task/cửa sổ | Saved state và task stack | Scene restoration/state phù hợp | State nhỏ, database là nguồn chân lý |

**Tác vụ nền không phải giấy phép mở UI tùy tiện.** Worker, background task hoặc notification service extension thường nên lưu trạng thái/đăng thông báo phù hợp; việc hiển thị màn hình cần đúng điều kiện foreground và hành động người dùng theo chính sách nền tảng.

### 6.1. Cold start, warm start và tiếp tục từ ứng dụng đang mở

Một link có thể đến khi:

1. **Cold start:** tiến trình chưa có; cần khởi tạo app container, lấy session rồi mới điều hướng.
2. **Warm start:** app process còn nhưng không foreground; cần tìm đúng Activity/scene và xử lý callback.
3. **Đang foreground:** app đã có màn hình đang hiển thị, có thể chỉ cần thêm/thay destination.
4. **Nhiều cửa sổ:** cần chính sách xác định scene/cửa sổ nào nhận target, không tự ghi đè mọi cửa sổ.

Kiểm thử cả bốn hướng. Code hoạt động khi nhấn nút nội bộ chưa đủ chứng minh xử lý đúng notification lúc app chưa khởi chạy.

## 7. Điểm vào ngoài phải được chuẩn hóa thành một đích nội bộ

Một chiến lược chắc chắn là đưa mọi điểm vào qua một **entry resolver** chung:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant OS as Android/iOS
    participant ENTRY as EntryResolver
    participant GATE as Session/Access gate
    participant NAV as Router
    participant REPO as Repository
    U->>OS: Nhấn link / notification / shortcut
    OS->>ENTRY: URI hoặc payload
    ENTRY->>ENTRY: Parse + validate + normalize
    ENTRY->>GATE: EntryTarget có kiểu
    GATE->>GATE: Kiểm tra session / điều kiện truy cập
    alt Chưa đăng nhập
        GATE->>NAV: Mở SignIn, giữ target
    else Đã đăng nhập
        GATE->>NAV: Mở destination loading theo ID
        NAV->>REPO: Tải bản ghi, kiểm tra quyền
        REPO-->>NAV: Content / NotFound / Forbidden
    end
```

**Chuẩn hóa** giúp một link, notification và nút bấm có thể cùng mở `FormDetail(id)` với một hợp đồng. Các bước parse/validate không tự cấp quyền, chỉ kiểm tra định dạng và loại target. Backend phải thực thi kiểm tra phân quyền để ngăn client bị sửa mã hay payload giả mạo.

### 7.1. Một kiểu EntryTarget không phụ thuộc SDK UI

```kotlin
sealed interface EntryTarget {
    data object Inventory : EntryTarget
    data class Form(val formId: String) : EntryTarget
    data object SyncStatus : EntryTarget
}
```

Đối với một deep link ngoài, entry resolver chỉ tạo các target đã có trong **allowlist**, không biến một chuỗi bất kỳ thành tên Activity/class để reflection. Những target chỉ dành cho nhân viên quản trị hoặc luồng nội bộ không được xuất công khai trừ khi có chủ đích.

### 7.2. Tại sao phải bảo vệ pending target?

Nếu link mở một phiếu khi user chưa đăng nhập, app có thể giữ **đích dự định** trong session routing state:

```text
external link -> ValidatedTarget.Form(formID)
             -> SessionChecking
             -> SignIn required
             -> login successful
             -> revalidate account authorization
             -> FormDetail(formID) or AccessDenied
```

Pending target **không** nên chứa token đăng nhập, nội dung nhạy cảm hay toàn bộ phiếu. Khi user hủy đăng nhập, chuyển sang tài khoản khác, hoặc target hết hạn/không còn quyền, phải xóa hoặc yêu cầu xử lý lại. Một pending target có thể được lưu dưới dạng ID nhỏ nếu UX cần tiếp tục sau recreation, nhưng không bảo đảm mọi tình huống process termination sẽ giữ nó; tính đúng đắn phải ưu tiên hơn khôi phục bằng mọi giá.

## 8. Android: thiết lập navigation graph trong Jetpack Compose

Trên Android hiện đại, app có thể dùng Jetpack Navigation với Compose để tổ chức destinations và back stack. Cơ chế API cụ thể có thể thay đổi theo phiên bản thư viện, nên ví dụ dùng **cách khai báo route chuỗi phổ biến** để minh họa hợp đồng.

### 8.1. Navigation graph tối thiểu

```kotlin
import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable

@Composable
fun InventoryNavHost(
    navController: NavHostController
) {
    NavHost(
        navController = navController,
        startDestination = "inventory"
    ) {
        composable("inventory") {
            InventoryListScreen(
                onOpenForm = { id ->
                    navController.navigate("forms/" + Uri.encode(id))
                },
                onCreateForm = {
                    navController.navigate("forms/create")
                }
            )
        }
        composable("forms/create") {
            CreateFormScreen(
                onBack = { navController.popBackStack() }
            )
        }
        composable("forms/{formId}") { entry ->
            val formId = entry.arguments?.getString("formId")
                ?: return@composable
            FormDetailScreen(
                formId = formId,
                onBack = { navController.popBackStack() }
            )
        }
    }
}
```

`InventoryListScreen`, `CreateFormScreen` và `FormDetailScreen` là **các composable cần định nghĩa ở UI layer**; code giả định đã cài đúng dependencies AndroidX Navigation Compose. Để tránh nhầm “create” là ID trong pattern `forms/{formId}`, bản production nên dùng **route tách biệt không chồng lấn** (ví dụ `new-form`) hoặc route có kiểu với kiểm tra tham số và mapping rõ; đừng dựa vào cơ chế ưu tiên match mà không có test.

Đầu vào `formId` phải được ViewModel/use case kiểm tra định dạng và quyền. `Uri.encode` giúp ký tự đặc biệt không phá route string, **không** làm ID trở thành đáng tin hay được phân quyền.

### 8.2. Tách Navigation controller khỏi ViewModel nghiệp vụ

Một ViewModel không cần cầm `NavController` để lưu phiếu. Nó có thể phát kết quả:

```kotlin
sealed interface SaveOutcome {
    data class SavedLocally(val formId: String) : SaveOutcome
    data object InvalidInput : SaveOutcome
    data object StorageFailed : SaveOutcome
}
```

UI/điều phối navigation nhận `SavedLocally(formId)` rồi quyết định mở `FormDetail(formId)`. Nếu kết quả đến sau khi màn hình tạo phiếu đã đóng, phải có chính sách tiêu thụ/khôi phục hợp lệ để **không tự mở một destination bất ngờ**.

Đừng phát một event `NavigateDetail` mãi trong `StateFlow` mà không định nghĩa cách đánh dấu đã xử lý; khi UI collect lại sau xoay màn hình, nó có thể điều hướng lặp. Cũng không nên đưa sự kiện vào một kênh mà hệ thống có thể bỏ mất nếu không có collector, nếu đó là điều kiện cần để xác nhận nghiệp vụ. **Dữ liệu đã lưu là state bền vững; animation/điều hướng là hiệu ứng của UI** và cần quy tắc riêng.

### 8.3. Điều hướng giữa tab và tránh trùng destination

Khi chuyển tab, app có thể cần `popUpTo`, `saveState`, `restoreState` và `launchSingleTop` theo cơ chế Navigation tương ứng để duy trì nhiều back stack. Không áp dụng một công thức copy–paste cho mọi app: cần kiểm tra ý định giữ lịch sử mỗi tab và tương thích phiên bản Navigation.

Ví dụ nguyên tắc:

```text
Chọn lại tab đang active:
    nếu UX muốn: pop về root tab
    nếu không: giữ màn hiện tại

Chọn tab khác:
    lưu history tab cũ nếu UX yêu cầu
    phục hồi history tab mới nếu có

Nhấn Android Back:
    quay về destination trước trong stack hiện hành
    hoặc xử lý root theo chính sách của hệ thống/app
```

Android có **system Back** (bao gồm gesture/predictive back trên thiết bị hỗ trợ), khác với một nút toolbar Up tùy thiết kế. Không chặn Back toàn ứng dụng nếu chỉ một form có draft chưa lưu; đặt hành vi ở đúng scope, tôn trọng API back handling hiện hành.

## 9. Android: App Links, intents và mở đích từ ngoài

### 9.1. Manifest cho liên kết HTTPS

Một app Android có thể khai báo intent filter nhận link thuộc miền do tổ chức sở hữu:

```xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="links.example.com"
            android:pathPrefix="/forms/" />
    </intent-filter>
</activity>
```

Đây là **đoạn bên trong AndroidManifest.xml** của module app với application/package/namespace phù hợp; `.MainActivity` là class thật phải tồn tại. Android App Links đã được xác minh còn cần tệp liên kết domain, thường **Digital Asset Links** tại đúng địa chỉ trên website, chứa **package name/application ID và fingerprint chứng chỉ ký** thích hợp. `android:autoVerify` không đủ chứng minh domain đã xác minh hoặc liên kết chắc chắn mở app trên mọi thiết bị.

**Lưu ý:** application ID có thể khác giữa staging và production; nếu cả hai nhận cùng miền, phải đăng ký và kiểm thử association tương ứng, xử lý sự lựa chọn app/hệ thống hợp lý. Đừng để staging vô tình nhận liên kết production chỉ vì đã copy intent filter.

### 9.2. Parse URI qua allowlist

```kotlin
import android.net.Uri
import java.util.UUID

fun parseInventoryLink(uri: Uri): EntryTarget? {
    if (uri.scheme != "https" || uri.host != "links.example.com") {
        return null
    }
    if (uri.port != -1) return null
    if (uri.query != null || uri.fragment != null) return null

    val parts = uri.pathSegments
    if (parts.size != 2 || parts[0] != "forms") return null
    val id = runCatching {
        UUID.fromString(parts[1]).toString()
    }.getOrNull() ?: return null

    return EntryTarget.Form(id)
}
```

Đây là ví dụ **parser chặt** cho duy nhất `https://links.example.com/forms/{uuid}`, cố ý không hỗ trợ query/fragment. Nếu sản phẩm cần marketing parameters, phải định nghĩa **allowlist tham số** và xử lý riêng, không nới lỏng vô điều kiện. `links.example.com` chỉ là miền minh họa, không phải miền đã được cấu hình thật.

Parser **không được tự mở DB hay Activity**. Sau parse phải kiểm tra session, quyền và sự tồn tại của phiếu. Nếu link không hợp lệ, có thể hiển thị màn an toàn hoặc thông báo rõ, không crash và không cố biến đường dẫn thành tên class.

### 9.3. `onCreate`, `onNewIntent` và tránh xử lý hai lần

Activity có thể nhận intent mở đầu trong `onCreate`; tùy launch mode và trạng thái task, một intent mới có thể tới `onNewIntent`. Khi dùng Navigation/Compose:

- Tách **parse intent → EntryTarget** khỏi điều hướng.
- Không điều hướng lại từ cùng một intent chỉ vì Activity/Composable được tạo lại.
- Khi có intent mới, cập nhật trạng thái/định tuyến ở đúng owner, theo chính sách nhận link.
- Nếu dùng API Navigation hỗ trợ deep link trực tiếp, vẫn phải kiểm tra auth và dữ liệu trong destination.
- Không cấu hình `singleTask`/task flags tùy tiện chỉ để sửa lỗi trùng; chúng còn thay đổi back stack và tác động lên các luồng khác.

Ví dụ một event `OpenForm(id)` đến hai lần: **điều hướng không nên tạo hai bản chi tiết X chồng nhau** nếu sản phẩm muốn chỉ một entry; nhưng không nên suy rằng mọi sự kiện đến hai lần luôn được phép bỏ qua. Định nghĩa event identity và chính sách `singleTop`/reuse theo nhu cầu thực tế.

### 9.4. Chạm notification

Notification do app tạo thường dùng `PendingIntent` tới Activity hoặc destination theo API Android phù hợp. Intent cần **flags và mutability rõ**, nội dung truyền qua extras tối thiểu, task stack hợp lý và hành vi với notification ID đã xử lý.

Không xem form ID từ notification là quyền truy cập; người dùng có thể đăng xuất hoặc mất quyền sau khi notification được tạo. Hãy đi qua resolver/guard như App Link. **Background worker không được tự hiển thị Activity bất chấp hạn chế khởi chạy từ nền**; nên thông báo để người dùng chủ động mở.

## 10. iOS: NavigationStack và route có kiểu trong SwiftUI

SwiftUI cung cấp `NavigationStack` để mô tả đường đi điều hướng dựa trên một path có thể được cập nhật bằng state. Với một ứng dụng mới sử dụng SwiftUI, mô hình route kiểu dữ liệu giúp cấu trúc luồng rõ hơn so với việc mỗi subview giữ một boolean điều hướng riêng.

### 10.1. Một graph nhỏ bằng NavigationStack

```swift
import SwiftUI

enum InventoryRoute: Hashable {
    case form(UUID)
    case createForm
    case syncStatus
}

struct InventoryRootView: View {
    @State private var path: [InventoryRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            InventoryListScreen(
                onOpenForm: { id in
                    path.append(.form(id))
                },
                onCreateForm: {
                    path.append(.createForm)
                },
                onOpenSync: {
                    path.append(.syncStatus)
                }
            )
            .navigationDestination(for: InventoryRoute.self) { route in
                switch route {
                case .form(let id):
                    InventoryFormDetailScreen(formID: id)
                case .createForm:
                    InventoryCreateScreen()
                case .syncStatus:
                    SyncStatusScreen()
                }
            }
        }
    }
}
```

`InventoryListScreen`, `InventoryFormDetailScreen`, `InventoryCreateScreen`, `SyncStatusScreen` là **các view dự án phải định nghĩa**. Đoạn mã minh họa truyền event qua closure và một `path` làm nguồn điều hướng. Với app dùng nhiều tab, mỗi tab có thể cần NavigationStack/path riêng theo chính sách giữ lịch sử.

**Đừng đặt network call trong `body` hoặc trong quá trình giải mã route.** View chi tiết nhận ID, dùng model/repository để tải và kiểm tra quyền. Khi user chuyển sang phiếu B, request phiếu A tới muộn không được ghi đè dữ liệu B.

### 10.2. Parser Universal Link theo host/path

```swift
import Foundation

enum ExternalEntry {
    case form(UUID)
}

enum ExternalLinkParser {
    static func parse(_ url: URL) -> ExternalEntry? {
        guard url.scheme?.lowercased() == "https",
              url.host?.lowercased() == "links.example.com",
              url.port == nil,
              url.user == nil,
              url.password == nil,
              url.query == nil,
              url.fragment == nil else {
            return nil
        }

        let parts = url.path.split(separator: "/")
        guard parts.count == 2,
              parts[0] == "forms",
              let id = UUID(uuidString: String(parts[1])) else {
            return nil
        }
        return .form(id)
    }
}
```

Parser trên chỉ minh họa **quy ước public link**. Với iOS Universal Links, ứng dụng còn cần **Associated Domains entitlement** và website có **apple-app-site-association** hợp lệ gắn với app identifier và đường dẫn phù hợp. Việc có `.onOpenURL` và parser không tự biến một URL thành Universal Link đã được OS xác minh.

### 10.3. Điểm nối `.onOpenURL`

```swift
// Đặt trong phạm vi SwiftUI view sở hữu điều phối điều hướng.
// entryRouter là dependency do root/scene tạo, không phải global tùy ý.
.onOpenURL { url in
    guard let target = ExternalLinkParser.parse(url) else {
        return
    }
    entryRouter.receive(target)
}
```

Đây là **mảnh modifier SwiftUI**, không phải file độc lập. `entryRouter.receive` nên xử lý **session checking, pending target và chọn path**, không vội append route protected ngay khi chưa xác thực. Với notification, shortcut hoặc app sử dụng UIKit lifecycle, hệ thống có thể giao dữ liệu qua những callback khác; cần chuyển về **cùng EntryTarget**.

### 10.4. NavigationStack khác modal presentation

Trên iOS, một flow quét mã thường được trình bày bằng `.sheet` hoặc `.fullScreenCover` tùy UX; path navigation thể hiện quan hệ phân cấp màn hình, còn sheet thể hiện một phiên modal.

Ví dụ giao tiếp:

```text
InventoryCreateScreen:
    state: isScannerPresented = true
    present ScannerSheet
    ScannerSheet trả Scanned("SP-001") hoặc Cancelled
    host cập nhật draft
    dismiss ScannerSheet
```

Nếu scanner cần `AVCaptureSession` hoặc UIKit controller từ SDK cũ, tạo **adapter/representable** có lifecycle và cleanup; modal dismiss không tự chứng minh phiếu đã lưu.

### 10.5. Khôi phục đường đi trên iOS

Đối với các route gồm kiểu `Codable`, ứng dụng có thể **serialize một navigation path nhỏ** theo scene khi cần, hoặc dùng cơ chế scene restoration được hỗ trợ. Tuy nhiên:

- Không serial hóa nguyên repository, view controller, session camera hay ảnh lớn.
- Không đưa token xác thực hoặc dữ liệu nhạy cảm vào route snapshot.
- Khi restore, phải **kiểm tra lại session và quyền**, rồi tải record từ repository.
- Một scene bị đóng hoặc người dùng force-quit không bảo đảm khôi phục path cũ.
- Nếu một link mới được chạm trong lúc restore, phải có chính sách ưu tiên giữa **target mới** và **path cũ**.

Với iPadOS hỗ trợ nhiều cửa sổ, navigation path thường cần thuộc **từng scene**, không phải một biến toàn cục để mọi cửa sổ cùng nhảy sang một phiếu.

## 11. UIKit: coordinator và UINavigationController

Trong dự án iOS dùng UIKit hoặc tích hợp SDK legacy, có thể tổ chức một **coordinator/router** để tránh mỗi view controller tự tạo mọi controller khác.

```swift
import UIKit

enum UIKitDestination {
    case inventory
    case formDetail(UUID)
}

@MainActor
final class InventoryCoordinator {
    private weak var navigationController: UINavigationController?

    init(navigationController: UINavigationController) {
        self.navigationController = navigationController
    }

    func open(_ destination: UIKitDestination) {
        guard let navigationController else { return }
        switch destination {
        case .inventory:
            let screen = InventoryListViewController()
            navigationController.setViewControllers(
                [screen], animated: false
            )
        case .formDetail(let formID):
            let screen = InventoryDetailViewController(formID: formID)
            navigationController.pushViewController(
                screen, animated: true
            )
        }
    }
}
```

Các controller ở đây là **kiểu minh họa** và cần inject repository/use case phù hợp trong dự án thật. `setViewControllers` thay toàn bộ stack nên **không được gọi tùy tiện mỗi lần người dùng quay về tab**; chỉ dùng khi luồng chủ đích yêu cầu reset. `pushViewController` thêm một entry, nên nếu xử lý cùng một link lặp lại phải có guard/tránh stack trùng.

**Coordinator không bỏ qua auth guard.** App-level entry resolver xác định target đã chuẩn hóa và điều kiện session; coordinator chỉ thực hiện điều hướng trong scene/navigation controller tương ứng. Không để một singleton giữ mạnh một controller đã bị hủy.

## 12. Khôi phục navigation và screen state khi vòng đời thay đổi

### 12.1. Ba trạng thái phải lưu riêng

| Loại state | Ví dụ | Nơi lưu thường phù hợp |
|---|---|---|
| **Navigation state** | Tab, stack, ID phiếu đang xem | Navigation owner / saved UI state nhỏ theo khả năng nền tảng |
| **Screen UI state** | Từ khóa tìm kiếm, trạng thái mở bộ lọc, vị trí cuộn | ViewModel, `SavedStateHandle`, `rememberSaveable` hoặc scene state thích hợp |
| **Business data state** | Phiếu đã lưu, outbox, quyền sửa theo dữ liệu thực | Database/repository/backend |

Trên Android, `ViewModel` thường giữ UI state qua configuration change nhưng **không sống qua process death**. `SavedStateHandle`/`rememberSaveable` giúp khôi phục **giá trị nhỏ** nếu hệ thống đã lưu saved state. Trên iOS, `@State` chỉ sống theo identity view, `@SceneStorage` có thể khôi phục một số state scene khi được hệ thống hỗ trợ; **không có cơ chế UI state nào thay thế transaction database**.

### 12.2. Route phải giải mã được dù màn hình chưa tồn tại

Ví dụ Android được mở từ link khi chưa có `InventoryList` trong stack; iOS được mở từ notification khi scene mới vừa tạo. Một route chứa `formID` có thể được **resolve không cần tham chiếu trực tiếp tới controller/view**. Đây là lý do không truyền object UI hoặc handle tới camera qua navigation.

Khi `FormDetail(formID)` được dựng:

```text
Loading -> Content(form, syncStatus)
        -> NotFound
        -> AccessDenied
        -> Error(retryable)
```

**Không tự động quay Back khi gặp NotFound** nếu người dùng đến từ một link ngoài không có parent trong stack. Có thể hiện thông báo và nút về Danh sách. Với AccessDenied, hiển thị thông tin an toàn; không tiết lộ dữ liệu của phiếu mà người dùng không được xem.

### 12.3. Giữ draft khác khôi phục điều hướng

Một màn Tạo phiếu có thể được khôi phục đúng route nhưng **mất 30 dòng nhập** nếu draft chỉ nằm trong biến RAM. Nếu yêu cầu sản phẩm không được mất dữ liệu đang nhập, cần autosave draft vào nơi lưu bền vững theo chính sách đã xác định. Navigation restoration chỉ cần giữ **draft ID**, từ đó đọc lại nội dung.

Không đợi `onStop`, `onDestroy`, `onDisappear` hay `deinit` để ghi lần đầu một bản ghi quan trọng. Những callback đó **không được đảm bảo** trên mọi đường kết thúc tiến trình.

## 13. Điều hướng và dữ liệu ngoại tuyến

### 13.1. Màn hình chi tiết phải hiểu trạng thái pending

Khi một phiếu được tạo offline, màn hình chi tiết vẫn phải mở được bằng **local ID** và hiển thị:

```text
FormDetail(localID)
    content: dữ liệu đã commit trong database
    syncStatus: PENDING
    banner: "Đã lưu trên thiết bị — Chờ đồng bộ"
```

Khi backend xác nhận, repository cập nhật trạng thái `SYNCED`; màn hình quan sát thay đổi và render lại. **Không cần navigate sang một bản sao màn hình mới chỉ để đổi trạng thái đồng bộ.**

### 13.2. Luồng outbox

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant FORM as CreateForm Screen
    participant UC as Save Use Case
    participant DB as Local Database
    participant Q as Outbox
    participant SYNC as Sync Worker/Service
    participant API as Backend
    U->>FORM: Nhập phiếu, bấm Lưu
    FORM->>UC: SaveDraft
    UC->>DB: Transaction: ghi form
    UC->>Q: Cùng transaction: ghi operationId
    DB-->>UC: Commit thành công
    UC-->>FORM: SavedLocally(formID)
    FORM-->>U: Điều hướng FormDetail(formID)
    Note over FORM,Q: Form vẫn được lưu dù screen biến mất
    SYNC->>Q: Đọc pending khi được chạy
    SYNC->>API: Gửi cùng operationId
    API-->>SYNC: ACK hoặc lỗi
    SYNC->>DB: Cập nhật syncStatus
```

Sơ đồ dùng hai participant DB và Q để giải thích vai trò, nhưng **phiếu và outbox phải nằm trong giao dịch nguyên tử thực sự** nếu hệ lưu trữ hỗ trợ; không phải hai hệ độc lập rồi coi tự động atomic. Khi server đã xử lý nhưng phản hồi mất, retry với **cùng operation ID** và backend xử lý idempotent để tránh phiếu trùng.

### 13.3. Navigation không phải scheduler nền

Trên Android, `WorkManager` có thể lập lịch công việc bền vững theo điều kiện. Trên iOS, `BGTaskScheduler` hoặc background transfer thích hợp có thể hỗ trợ một số loại tác vụ. **Không nền tảng nào hứa mọi tác vụ chạy đúng 5 phút sau khi màn hình đóng.**

Worker/service đọc outbox qua repository, không giữ Activity/ViewController và không tự mở UI ngoài giới hạn của hệ điều hành. Khi người dùng trở lại, màn hình đọc trạng thái đã lưu; nếu có conflict hoặc cần đăng nhập lại, hệ thống có thể hiện lời nhắc để người dùng chủ động mở flow xử lý.

## 14. Quyền truy cập và điều hướng tới tính năng phần cứng

Một route tới màn quét mã không đồng nghĩa app có quyền camera. Phần điều phối có thể mở screen trước rồi screen xin quyền qua host phù hợp; hoặc dùng một permission gate nếu UX yêu cầu. Trong mọi trường hợp:

- Android cần permission manifest và runtime permission khi API yêu cầu; sử dụng Activity/Fragment result contract phù hợp.
- iOS cần usage description thích hợp và request authorization qua API hệ thống phù hợp.
- Người dùng có thể từ chối, thu hồi trong Settings hoặc thiết bị không có phần cứng.
- Phải có luồng nhập thủ công nếu nghiệp vụ cho phép, không tạo vòng redirect “xin quyền → bị từ chối → xin lại”.
- Permission là **trạng thái của OS tại thời điểm dùng**, không phải boolean lấy từ route hoặc saved state cũ.

Ví dụ luồng:

```text
CreateForm -> ScanCode
    if camera allowed: scan session
    if permission notDetermined: ask through UI host
    if denied/restricted: offer ManualEntry
    if scan succeeds: return code to CreateForm
    if user cancels: return without changing draft
```

Đừng để repository tự điều hướng sang Settings hoặc mở permission dialog trong Worker. Repository nên trả lỗi/trạng thái có nghĩa, còn UI điều phối quyết định lời nhắc và đường đi.

## 15. Bảo mật mọi entry point và route

Một đường dẫn trông hợp lệ **không phải bằng chứng được quyền truy cập**. Link và notification có thể được chia sẻ, giả mạo hoặc trở nên lỗi thời. Bảo mật cần nhiều lớp:

| Rủi ro | Biện pháp |
|---|---|
| Link trỏ đến bản ghi của tài khoản khác | Kiểm tra auth và authorization ở backend; UI chỉ hiện dữ liệu được phép |
| Custom scheme bị ứng dụng khác tranh chấp | Ưu tiên HTTPS App Links/Universal Links được OS xác minh khi phù hợp |
| Route chứa token, email, ảnh hoặc dữ liệu cá nhân | Chỉ truyền ID tối thiểu; không để secret trong URL/log/notification |
| Route có tham số bất hợp lệ hoặc path traversal | Parse theo allowlist; validate kiểu và giới hạn kích thước |
| Sau logout, Back còn đưa về màn protected | Xóa/đặt lại stack theo scope phù hợp, invalidation và auth gate lại |
| Link cũ mở thông tin đã bị xóa | Trả NotFound/đường trở về an toàn, không crash |
| Callback mở link chạy hai lần | Xử lý event identity, chọn singleTop/reuse hoặc merge có chủ đích |
| App chuyển sang tài khoản B nhưng còn pending target của A | Xóa hoặc revalidate; không tự hiển thị bản ghi A |
| Payload notification có dữ liệu nội bộ nhạy cảm | Tối thiểu hóa thông tin; tải nội dung sau khi xác thực |
| Màn hình admin được gọi qua route nhập tay | Điều kiện truy cập không được phụ thuộc việc ẩn nút; backend thực thi quyền |

### 15.1. Link verification không thay authorization

Verified App Link/Universal Link giúp hệ điều hành xác định **ứng dụng nào được liên kết với domain**, không chứng minh người đang cầm máy được xem mọi phiếu trên domain. Ngay cả khi link đi tới app chính thức, backend vẫn phải kiểm tra session, quyền sở hữu và chính sách chia sẻ.

### 15.2. Không phản xạ đường dẫn ngoài thành navigation không kiểm soát

Không làm:

```text
incomingUrl.path -> className -> reflectively instantiate screen
incomingUrl.next -> arbitrary WebView/URL redirect
```

Thay vào đó, dùng một **bảng ánh xạ hữu hạn** từ các pattern hợp lệ sang các `EntryTarget` đã biết. Nếu cần mở URL ngoài, validate scheme/domain và dùng cơ chế nền tảng phù hợp; không biến các tham số `returnTo` hoặc `next` không kiểm tra thành open redirect.

## 16. Thiết kế cho hai scene/cửa sổ và nhiều account

Trên iPad có thể có nhiều cửa sổ/scene. Trên Android, multi-window và nhiều task có thể làm cấu trúc hoạt động phức tạp hơn một Activity duy nhất. Vì vậy:

- **Navigation state:** thường thuộc từng cửa sổ/task. Cửa sổ A ở chi tiết phiếu X không buộc cửa sổ B cũng chuyển tới X.
- **Dữ liệu đã lưu:** cả hai dùng repository/database chung có phân quyền và transaction.
- **Session thay đổi:** app-level auth state phát thông tin cần thiết cho các màn hình, nhưng mỗi scene tự xử lý điều hướng về SignIn theo scope.
- **Link mới:** app cần chính sách mở trong scene đang active hay tạo scene mới khi nền tảng/UX cho phép.
- **Camera/BLE:** tài nguyên phần cứng chung có thể cần coordinator; không để hai scene tranh nhau mà không báo cho người dùng.

Một **singleton `currentScreen`** toàn app là dấu hiệu rủi ro trong mô hình đa cửa sổ: nó không đại diện cho mọi scene và dễ tạo điều hướng sai. Cố gắng giữ một router/nav owner **theo scene** hoặc task, còn shared services nằm ở lớp dữ liệu.

### 16.1. Cùng một phiếu được sửa từ hai cửa sổ

Nếu A và B cùng mở `EditForm(X)`, cả hai có thể có draft riêng, nhưng database giữ **bản ghi đã commit**. Khi A lưu, B cần được biết dữ liệu gốc đã đổi và áp dụng chính sách:

- Cảnh báo có phiên bản mới và yêu cầu tải lại.
- Cho phép merge theo trường có kiểm soát.
- Khóa sửa theo chính sách nghiệp vụ nếu hợp lý.

Không giải quyết xung đột bằng cách tự navigate cả hai scene về danh sách hoặc ghi đè im lặng. Đó là **bài toán dữ liệu**, không phải chỉ là lỗi back stack.

## 17. Quan sát và chẩn đoán điều hướng

Các lỗi navigation thường khó tái hiện vì phụ thuộc thứ tự event. Nên ghi nhận ở mức **không nhạy cảm**:

| Thông tin quan sát | Giá trị sử dụng | Không nên ghi |
|---|---|---|
| Loại entry point | Launcher / verified link / notification / shortcut | Toàn bộ URI chứa query nhạy cảm |
| Loại route và kết quả resolver | `FormDetail`, `RejectedUnknownPath`, `NeedsSignIn` | Raw token, mã cá nhân, ảnh |
| Trạng thái session khi nhận entry | Checking / signed out / signed in | Access token, refresh token |
| Kết quả truy cập | Allowed / Forbidden / NotFound | Nội dung của phiếu không có quyền |
| Kết quả restore | Restored / fallback-to-root | Serialized draft lớn hoặc dữ liệu bí mật |
| Navigation action | Push / pop / replace / dismiss và lý do | ID nhạy cảm không được mã hóa/anonymize phù hợp |

Khi chẩn đoán, dựng **event timeline**:

```text
10:00:00 app cold start
10:00:01 link target parsed: FormDetail
10:00:01 session state: Checking
10:00:02 session state: SignedOut
10:00:02 show SignIn, pending target kept
10:00:10 sign in success
10:00:11 target authorization: Allowed
10:00:11 navigate FormDetail
```

Đây là mốc thời gian **minh họa** cho việc đọc log, không phải cam kết về độ trễ. Dùng timestamp, correlation ID không nhạy cảm và tên event ổn định để phân biệt cùng một entry được nhận hai lần với hai hành động khác nhau. Telemetry phải tuân theo chính sách riêng tư, thu thập tối thiểu.

## 18. Kiểm thử theo màn hình, luồng và điểm vào

### 18.1. Ma trận kiểm thử

| Mã | Kịch bản | Kết quả cần chứng minh |
|---|---|---|
| NAV-01 | Mở từ launcher khi chưa đăng nhập | Thấy SignIn; không lộ nội dung protected |
| NAV-02 | Mở từ launcher khi đã có session hợp lệ | Đến root phù hợp, không flash SignIn ngoài ý muốn |
| NAV-03 | Mở App Link phiếu X khi app cold start | Parse đúng, auth gate, tải lại X theo ID |
| NAV-04 | Mở cùng link khi app foreground | Không tạo chi tiết trùng ngoài chính sách |
| NAV-05 | Link sai host, sai scheme hoặc ID lỗi | Resolver từ chối an toàn, không crash |
| NAV-06 | Link X khi chưa đăng nhập, sau đó đăng nhập | Có pending target, revalidate rồi mở X |
| NAV-07 | Link X khi user không có quyền | Không thấy dữ liệu X, trả AccessDenied |
| NAV-08 | Link tới phiếu đã bị xóa | Hiện NotFound và đường trở về |
| NAV-09 | Chạm notification sau khi đã logout | Bắt buộc đi qua auth gate lại |
| NAV-10 | Chạm notification hai lần nhanh | Stack không trùng nếu UX yêu cầu single destination |
| NAV-11 | Tạo phiếu offline rồi bấm Lưu | DB+outbox commit trước khi mở FormDetail |
| NAV-12 | Server nhận phiếu nhưng ACK mất | Retry operationId ổn định, không tạo trùng |
| NAV-13 | Bấm Back trong editor có draft chưa lưu | Cảnh báo/lưu nháp theo chính sách, không mất dữ liệu |
| NAV-14 | Đổi tab và quay lại | History theo từng tab đúng thiết kế |
| NAV-15 | Xoay Android hoặc recreate Activity | Route/UI state được restore khi khả dụng, dữ liệu từ repo |
| NAV-16 | App bị hệ thống thu hồi tiến trình khi nền | Phiếu đã lưu còn; đường UI restore/fallback an toàn |
| NAV-17 | Người dùng force-stop/force-quit rồi mở | Không hứa tự restore mọi pending UI event |
| NAV-18 | Thu hồi camera permission rồi mở scanner | Không mở session sai; có nhập thủ công |
| NAV-19 | Hai scene iPad cùng mở hai phiếu | Navigation độc lập, dữ liệu dùng chung nhất quán |
| NAV-20 | Chuyển tài khoản trong khi còn pending target | Không mở dữ liệu của tài khoản cũ |
| NAV-21 | Link vào màn chi tiết rồi nhấn Up/Back | Hành vi phù hợp khi chưa có parent trong stack |
| NAV-22 | Build staging và production | Domain association/URL dispatch đúng app, không nhầm backend |

### 18.2. Kiểm thử resolver như một hàm thuần

Resolver nên được thiết kế để test **không cần khởi chạy toàn bộ giao diện**:

```kotlin
@Test
fun httpsFormLink_mapsToTypedTarget() {
    val id = "123e4567-e89b-12d3-a456-426614174000"
    val target = parseInventoryLink(
        Uri.parse("https://links.example.com/forms/" + id)
    )
    assertEquals(EntryTarget.Form(id), target)
}

@Test
fun foreignHost_isRejected() {
    val target = parseInventoryLink(
        Uri.parse("https://attacker.example/forms/123e4567-e89b-12d3-a456-426614174000")
    )
    assertNull(target)
}
```

Đây là **mảnh unit test minh họa** dùng các import JUnit và Android Uri phù hợp; khi chạy trong pure JVM có thể cần giải pháp Android test runtime/adapter parse URL không phụ thuộc Android, còn instrumentation test có đầy đủ API Android. Tách parser platform-independent càng giúp unit test nhanh và rõ hợp đồng.

### 18.3. Kiểm thử bằng công cụ nền tảng

Android, trong môi trường phát triển đã cài SDK và ứng dụng:

```bash
adb shell am start -a android.intent.action.VIEW \
  -d "https://links.example.com/forms/123e4567-e89b-12d3-a456-426614174000"
```

iOS simulator, trong môi trường macOS có Xcode:

```bash
xcrun simctl openurl booted \
  "https://links.example.com/forms/123e4567-e89b-12d3-a456-426614174000"
```

Đây là ví dụ **khởi phát URL**, không phải bằng chứng App Links/Universal Links đã xác minh domain, app đã được chọn làm handler, hoặc backend có bản ghi đó. Trên Android cần kiểm tra trạng thái verified links và routing thực trên thiết bị/kênh phân phối; trên iOS cần kiểm tra Associated Domains và tệp association trên domain, và thử trên thiết bị thật. Các lệnh có thể mở trình duyệt hoặc không điều hướng vào app nếu association chưa hoàn chỉnh.

### 18.4. Các lớp test bổ sung

- **Unit:** parse/validate route, session state machine, quyền truy cập và cách giữ pending target.
- **Navigation UI:** tap List → Detail → Back, tab histories, sheet dismiss và flow đăng nhập.
- **Integration:** route ID → repository → Content/NotFound/Forbidden, lưu offline → reopen detail.
- **System entry:** notification, link, shortcut, share, cold/warm start và kiểm thử đa task/scene.
- **Lifecycle:** Activity recreation, iOS scene restoration khi có, process death và force-stop/force-quit **thử riêng**.
- **Security:** ID không thuộc tài khoản, link host giả, payload bị sửa, token hết hạn, target không còn quyền.

Snapshot giao diện **không thể** chứng minh các nhánh auth, back stack và xử lý điểm vào chạy đúng. Cần chạy event/timeline tests với trạng thái session và dữ liệu được kiểm soát.

## 19. Bài thực hành: thiết kế lại luồng kiểm kê từ nhiều điểm vào

### Đề bài

Nhóm Mobile đang xây ứng dụng **Kiểm Kê Nhanh** chạy trên Android và iOS. Ứng dụng có những yêu cầu:

- Người dùng có thể xem **Danh sách phiếu**, tạo/sửa phiếu, quét mã bằng camera hoặc nhập tay.
- Phiếu đã lưu khi offline có trạng thái **Chờ đồng bộ**; mọi thao tác chờ nằm trong outbox.
- Trang chi tiết có thể được mở từ **nút trong danh sách**, **App Link/Universal Link** và **notification**.
- Nếu chưa đăng nhập, phải đăng nhập trước rồi mới tiếp tục tới phiếu dự định, nếu còn quyền truy cập.
- Một phiếu có thể đã bị xóa, bị chuyển quyền hoặc thuộc tài khoản khác.
- Người dùng có thể đang sửa nháp rồi bấm Back hoặc đổi tab.
- Android cần xử lý nút/gesture Back; iOS cần navigation back, sheet và cảnh iPad nhiều cửa sổ.
- Người dùng có thể thu hồi quyền camera trong Settings; nhánh nhập tay vẫn phải sử dụng được.
- App có hai môi trường `staging` và `production`, có bundle/package ID và domain/backend liên kết đúng môi trường.

Hãy thực hiện:

1. **Lập screen inventory** cho ít nhất tám đích: LaunchGate, SignIn, InventoryList, CreateForm, FormDetail, EditForm, ScanCode, SyncStatus, và thêm ResolveConflict nếu cần.
2. Vẽ một **navigation graph** và một flow **Tạo phiếu offline** tách khỏi graph. Phân biệt navigation transition với UI state transition.
3. Định nghĩa route có kiểu cho `FormDetail(formID)`, `CreateForm`, `SyncStatus`; nêu kiểu dữ liệu, điều kiện truy cập và quy tắc Back/Up.
4. Xây entry resolver cho `https://links.example.com/forms/{uuid}`, chỉ chấp nhận HTTPS/host/path/ID hợp lệ.
5. Mô tả **cold start qua notification** khi user chưa đăng nhập và **warm start qua link** khi user đang mở một phiếu khác.
6. Định nghĩa cách giữ pending target khi đăng nhập, và điều gì xảy ra nếu user đổi tài khoản hoặc ID không còn quyền.
7. Thiết kế đường xử lý **SavedLocally → PendingSync → Synced/Conflict**, bảo đảm outbox idempotent và route chi tiết vẫn dùng được khi offline.
8. Quy định khi nào tab giữ history riêng, khi nào reset stack, và hành vi nếu Back gặp draft chưa commit.
9. Mô tả việc khôi phục route và draft sau process death, đồng thời nêu điều không được hứa với saved state.
10. Đề xuất **ba unit test, ba integration test, sáu UI/device tests**, gồm ít nhất một ca bảo mật và một ca đa cửa sổ hoặc đa task.

### Gợi ý tự đối chiếu

**Mô hình route:** `InventoryList`, `CreateForm(draftID?)`, `FormDetail(formID)`, `EditForm(formID)`, `SyncStatus` và `ResolveConflict(formID)`. Các ID phải được kiểm tra định dạng, **không** tự mang quyền truy cập.

**Luồng notification khi chưa đăng nhập:**

```text
Notification tapped
    -> parse EntryTarget.Form(id)
    -> CheckingSession
    -> SignedOut
    -> store pending target
    -> SignIn
    -> authentication succeeded
    -> re-check target and permissions
    -> FormDetail(id) or safe error/fallback
```

**Luồng phiếu offline:** form được ghi cục bộ cùng outbox trong một transaction; UI được báo `SavedLocally` sau commit; màn `FormDetail(localID)` đọc database; scheduler gửi outbox với operation ID ổn định khi được hệ điều hành cho phép. Đồng bộ không phụ thuộc việc màn chi tiết còn mở.

**Hành vi Back và restore:** form chưa lưu phải có chính sách giữ nháp/cảnh báo; navigation path là **trạng thái UI có thể khôi phục**, không thay dữ liệu bền vững; khi scene/task bị kết thúc không bảo đảm mọi path đều được restore. Khi đăng xuất hoặc đổi tài khoản, phải làm sạch history và pending target nhạy cảm.

**Kiểm thử tối thiểu gợi ý:** unit test parser host/UUID, state machine session, pending target; integration test authorization theo formID, transaction outbox, mất ACK; UI/device test link cold/warm, notification sau logout, quyền camera bị thu hồi, Back draft, hai cửa sổ/tab, process death và phân biệt staging/production association.

## 20. Checklist và kết luận

Trước khi chốt một hệ thống điều hướng, hãy kiểm tra:

1. **Danh mục màn hình rõ:** mỗi destination có mục đích, ID và UI states đã được mô tả?
2. **Flow có điểm kết thúc:** tạo phiếu, xác thực, quét mã và xử lý xung đột có điều kiện chuyển bước rõ?
3. **Route đủ nhỏ:** chỉ truyền ID/tham số tối thiểu; không chứa token, ảnh, controller hoặc object nghiệp vụ lớn?
4. **Entry points được chuẩn hóa:** launcher, link, notification, shortcut và share cùng qua resolver/guard?
5. **Quyền truy cập đúng:** mỗi lần mở form protected đều kiểm tra session và phân quyền, không chỉ ẩn nút?
6. **Back/Up/modal rõ:** không tạo màn hình trùng, không vô tình xóa history tab khác hoặc draft chưa lưu?
7. **Có chính sách sau sign-in:** pending target được revalidate rồi dùng một lần, không rò giữa tài khoản?
8. **Có fallback an toàn:** link sai, form bị xóa, bị từ chối quyền, không có camera hoặc không có mạng không làm crash?
9. **Dữ liệu bền vững:** nội dung đã lưu và outbox không phụ thuộc path, ViewModel, Activity hay scene còn sống?
10. **Phục hồi có giới hạn:** route/screen state nhỏ có thể restore khi OS hỗ trợ; database là nguồn chân lý?
11. **Nhiều cửa sổ/task đúng:** navigation độc lập, dữ liệu chia sẻ qua repository, hardware có điều phối khi cần?
12. **App associations và phát hành đúng:** domain, package/bundle ID, signing/capability, staging/production được kiểm tra trên artifact thực?
13. **Có test và quan sát:** cold/warm start, link giả, notification, login, process death, Back, offline và analytics không lộ dữ liệu nhạy cảm?

**Điểm cần nhớ:** Một màn hình là nơi hiển thị; một **route** là hợp đồng nhận diện đích; một **flow** là chuỗi hành động có điều kiện; một **entry point** là cách người dùng/hệ thống bước vào ứng dụng. Khi mô hình hóa rõ bốn lớp này, xây navigation graph và guard thống nhất, giữ state giao diện tách khỏi dữ liệu nghiệp vụ bền vững, ứng dụng Android/iOS có thể xử lý điều hướng trong app, link, notification, đăng nhập và khôi phục một cách dễ hiểu, an toàn và kiểm thử được.
