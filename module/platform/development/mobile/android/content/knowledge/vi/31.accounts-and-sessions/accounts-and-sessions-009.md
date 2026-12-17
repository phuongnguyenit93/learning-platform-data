# Chọn thời điểm yêu cầu xác thực lại khi phiên hết hạn hoặc người dùng đổi tài khoản

Một ứng dụng sổ tay Android cho phép người học dùng tài khoản **A** và **B** trên cùng thiết bị. Lúc 09:00 người học đang đọc ghi chú A đã lưu trong **Room**; sau đó access token A hết hạn. Đến 09:05 họ chuyển sang tài khoản B. Một Worker đồng bộ của A có thể được WorkManager kích hoạt vài phút sau, khi giao diện đã ở B. Nếu mọi tình huống đều được xử lý bằng cách “hiện màn đăng nhập ngay”, ứng dụng sẽ liên tục chặn người học dù vẫn còn cách làm mới phiên im lặng. Nếu mọi lỗi đều được xử lý bằng cách lấy token tài khoản đang mở, Worker của A có thể gửi thay đổi dưới danh tính B.

Vì thế, vấn đề không chỉ là **token hết hạn hay chưa** mà là **khi nào thật sự cần người dùng xác thực lại, xác thực cho tài khoản nào, và ai được phép khởi tạo luồng xác thực tương tác**.

Bài thuộc chương **Phiên và tài khoản** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức UI bằng **ViewModel và Flow**, lưu ghi chú bằng **Room**, đồng bộ khi mất mạng và chạy tác vụ nền bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Bài tập trung vào việc **quyết định thời điểm yêu cầu xác thực lại** với trải nghiệm rõ ràng và bảo vệ ranh giới giữa các tài khoản. Những đoạn mã là ví dụ kiến trúc; cơ chế token/OAuth thực phải tuân theo hợp đồng của nhà cung cấp danh tính và backend.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đăng nhập**, **phiên ứng dụng**, **access token**, **refresh token**, **reauthentication**, **authorization** và **mở khóa cục bộ**.
2. Xác định các mốc nên **làm mới token im lặng**, **chờ mạng**, **yêu cầu đăng nhập lại đúng tài khoản** hoặc **hỏi xác thực tăng cường cho thao tác nhạy cảm**.
3. Phân biệt **tài khoản UI đang chọn** với **tài khoản sở hữu dữ liệu và WorkRequest**; không dùng credential B cho tác vụ của A.
4. Thiết kế state machine phiên **theo từng account scope**, không dùng duy nhất một Boolean `isLoggedIn` cho toàn ứng dụng.
5. Triển khai logic Kotlin có kiểm soát để chỉ đưa trạng thái **NeedsReauth** ra UI khi làm mới phiên thất bại vĩnh viễn hoặc chính sách yêu cầu; không hiện prompt từ Worker.
6. Phân loại **401**, **403**, lỗi kết nối, token đã hết hạn theo đồng hồ, refresh credential bị thu hồi và lỗi xác thực tăng cường.
7. Giữ ghi chú/outbox trong **Room** khi phiên cần xác thực lại, đồng thời áp dụng chính sách bảo vệ dữ liệu cached của tài khoản đã đăng xuất.
8. Kiểm thử chuyển từ A sang B, mạng offline, refresh token rotation, race giữa refresh và logout, ACK đồng bộ đến muộn và màn Compose đổi account.
9. Lập ma trận quyết định **“lúc nào hỏi lại người dùng”** đủ rõ để sử dụng trong review UX, bảo mật và phát hành.

## 2. Tình huống mẫu và các giả định

Xét một ứng dụng ghi chú ngoại tuyến với hai profile giả định:

| Thuộc tính | Tài khoản A | Tài khoản B |
| --- | --- | --- |
| Scope ổn định trên thiết bị | `scope-A` | `scope-B` |
| Principal phía server | `account-A` | `account-B` |
| Ghi chú cục bộ | `note-17`: “Room và Flow” | `note-17`: “Lịch học Compose” |
| Phiên ở 09:00 | Access token gần hết hạn, refresh credential còn hiệu lực | Có thể còn hoặc không còn phiên |
| Outbox | `R1(A)` chờ đồng bộ | Rỗng |
| UI lúc 09:00 | Đang mở A | Chưa chọn |
| Worker nền | `sync-scope-A` | Không có |

**Timeline cơ sở** dùng để diễn giải, không phải một API thực:

~~~text
09:00  Người học mở sổ tay A.
       Room có note-17(A), còn outbox R1(A).

09:03  Access token A hết hạn.
       Refresh credential A vẫn hợp lệ.
       → Refresh A trong nền, không bắt đăng nhập lại.

09:05  Người học chọn tài khoản B.
       → Kiểm tra phiên B, không tái sử dụng token A.

09:06  Giả định trong ca cơ sở: refresh credential B bị thu hồi.
       → Hiển thị yêu cầu xác thực lại B khi người dùng
         muốn vào phần bảo vệ của B.
       → Không xóa dữ liệu A/B chỉ vì token hết hạn.

09:07  WorkManager chạy R1(A).
       → Dùng scope-A đã gắn lúc enqueue.
       → Nếu A được phép sync nền và credential A hợp lệ,
         chỉ gửi R1 với danh tính A.
       → Tuyệt đối không dùng credential đang chọn của B.
~~~

Trong ca cơ sở, **token A làm mới thành công**, nhưng **B cần xác thực lại**. Các bài mở rộng sẽ xét hai tình huống độc lập: mất Internet khi refresh và logout A trong lúc Worker đang chạy. Không cộng lẫn những giả định đó vào timeline cơ sở.

### Câu hỏi chính của bài

**Nút yêu cầu đăng nhập lại nên xuất hiện vào lúc nào?**

Đáp án không phải “cứ thấy access token hết hạn” hay “cứ mở app”. Người dùng chỉ nên bị yêu cầu tương tác khi **không còn cách tiếp tục phiên một cách hợp lệ, an toàn và không cần tương tác**, hoặc **một hành động cụ thể theo chính sách yêu cầu chứng minh lại danh tính**. Ngay cả khi phiên cần reauth, màn UI phải hiển thị đúng **tài khoản liên quan**, đúng phạm vi dữ liệu được phép xem và có đường quay lại/hủy rõ ràng.

## 3. Không nhầm bốn loại trạng thái

| Khái niệm | Ví dụ | Quyết định điều gì? |
| --- | --- | --- |
| **Access token** | Token A dùng để gọi `GET /notes` | Cho phép một request đã xác thực trong thời gian/điều kiện hiệu lực |
| **Refresh credential** | Cơ chế được cấp để lấy access token mới | Có thể duy trì phiên **không cần người dùng nhập lại thông tin** nếu còn hợp lệ |
| **App session/account profile** | Profile `scope-A` có owner và chính sách nền | Gắn dữ liệu, outbox, lựa chọn UI và quyền dùng phiên |
| **Local unlock** | BiometricPrompt để mở phần lưu riêng tư | Kiểm tra người đang cầm thiết bị; **không tự thay thế đăng nhập server** |
| **Step-up authentication** | Backend yêu cầu xác thực mạnh trước khi đổi email/xóa tài khoản | Chứng minh danh tính bổ sung cho một **hành động nhạy cảm** |
| **Authorization** | Server trả 403 cho tài nguyên không được phép | Quyền thực hiện hành động, **không nhất thiết được sửa bằng đăng nhập lại** |

Access token chỉ là một phần của phiên. Có thể token hết hạn theo `expiresAt` nhưng refresh credential còn tốt, có thể refresh credential đã bị vô hiệu hóa dù access token chưa hết giờ theo client, và có thể server từ chối vì **quyền truy cập tài nguyên** chứ không phải phiên.

**Không đưa token vào Compose state**, Navigation route, WorkManager `Data`, analytics hoặc Logcat. `scope-A` là mã định tuyến profile cục bộ; nó **không phải credential** và không đủ để lấy dữ liệu server nếu không có xác thực/ủy quyền.

### Phân biệt “không còn phiên server” với “không được xem cache”

Dữ liệu ghi chú lưu trong Room có thể vẫn tồn tại khi người dùng offline hoặc hết access token. Có cho xem tiếp hay không phụ thuộc chính sách an toàn của sản phẩm:

- **Cho đọc ngoại tuyến sau khi người dùng đã mở khóa hợp lệ:** có thể tiếp tục xem nội dung local đã được phép giữ, ghi thay đổi vào outbox và hiển thị “Chờ đồng bộ”.
- **Yêu cầu mở khóa local sau thời gian không hoạt động:** hiển thị màn khóa phù hợp; thao tác này **không tự tạo lại server access token**.
- **Logout/xóa tài khoản, thiết bị không còn được phép giữ dữ liệu:** phải áp dụng quy trình khóa/xóa/cache retention đã công bố. Không cho B nhìn thấy ghi chú A chỉ vì cả hai còn nằm chung trong Room.
- **Phía server thu hồi quyền của A:** cần thực thi chính sách dữ liệu đã được phê duyệt, không coi cache offline là quyền truy cập vô hạn.

Không có quy tắc chung rằng mọi dữ liệu đã cache luôn được mở khi token hết hạn; nhưng cũng không nên tự xóa dữ liệu chưa đồng bộ chỉ vì mất mạng.

## 4. Ma trận quyết định: hỏi lại ngay, tự làm mới hay chờ?

| Sự kiện | Có nên bật màn đăng nhập lại ngay? | Hành động trước tiên |
| --- | --- | --- |
| Access token A hết hạn nhưng refresh credential A còn tốt | **Không** | Silent refresh **đúng A**, rồi tiếp tục request |
| Access token sắp hết hạn theo đồng hồ | **Không** | Có thể refresh sớm trong phạm vi an toàn; server vẫn quyết định hiệu lực |
| HTTP 401 vì access token cũ, refresh A thành công | **Không** | Retry request **một cách có kiểm soát** bằng token A mới |
| Refresh token A bị thu hồi/`invalid_grant` | **Có, khi người dùng cần tác vụ được bảo vệ của A** | Chuyển A sang NeedsReauth, giữ outbox, yêu cầu tương tác từ UI |
| Không có mạng nên refresh không thực hiện được | **Không tự kết luận phiên bị thu hồi** | Giữ dữ liệu local theo policy; retry khi có mạng |
| HTTP 503/timeout khi refresh | **Không** | Trạng thái tạm thời, backoff và không xóa credential ngay |
| HTTP 403 truy cập tài nguyên | **Không mặc định** | Kiểm tra quyền, account và lỗi nghiệp vụ; reauth chỉ nếu hợp đồng nêu rõ |
| Người dùng chuyển A → B, credential B còn hợp lệ | **Không** | Dùng phiên B, không dùng token A |
| Chuyển A → B, B chưa đăng nhập hoặc phiên B bị thu hồi | **Có, cho B khi vào nội dung cần xác thực** | Hiển thị account-specific sign-in B |
| Người dùng chọn thao tác có yêu cầu “recent login” | **Có thể cần step-up** | Theo policy/response của server, không nhất thiết logout toàn app |
| Người dùng logout A rồi cố truy cập dữ liệu bảo vệ của A | **Có, nếu muốn đăng nhập lại A** | Bắt đầu luồng xác thực A, không fallback B |
| WorkManager của A chạy khi UI đang B, A cần reauth | **Không hiển thị prompt từ Worker** | Đánh dấu NeedsReauth(A) bền vững; UI A hiển thị khi phù hợp |
| Token không có trong kho bảo vệ sau restore/clear data | **Khi cần thao tác server được bảo vệ** | Xác thực lại đúng account; không suy luận từ selected account |
| Máy chủ yêu cầu MFA mới vì chính sách | **Có thể cần tương tác** | Hiển thị UI theo challenge hợp lệ cho đúng account/action |

**Quy tắc quan trọng:** *“Không hiển thị prompt ngay”* không có nghĩa *“tiếp tục gửi request trái phép”*. Khi credential không hợp lệ, các request cần xác thực phải dừng/đợi; giao diện được phép tiếp tục phần local chỉ trong giới hạn bảo mật đã thiết kế.

## 5. Sơ đồ lựa chọn thời điểm xác thực lại

~~~mermaid
flowchart TD
    A["Cần truy cập tài nguyên của account X"] --> B{"Có account X hợp lệ và được phép?"}
    B -->|Không| C["Dừng; xử lý account removed/needs sign-in"]
    B -->|Có| D{"Access token X còn hợp lệ?"}
    D -->|Có| E["Dùng token X; server kiểm quyền"]
    D -->|Không hoặc server 401| F{"Có refresh credential X hợp lệ?"}
    F -->|Có| G["Thử silent refresh X có kiểm soát"]
    F -->|Không| J["Persist NeedsReauth(X)"]
    G -->|Thành công| E
    G -->|Lỗi mạng/503| H["Giữ phiên chưa xác định; retry sau"]
    G -->|Thu hồi/invalid grant| J
    E --> K{"Server trả 403/step-up?"}
    K -->|403 thường| L["Xử lý permission, không login loop"]
    K -->|Step-up yêu cầu| M["UI tương tác đúng account/action"]
    K -->|Không| N["Tiếp tục"]
    J --> O{"Người dùng đang ở UI cần X?"}
    O -->|Có| P["Hiện hành động xác thực lại X"]
    O -->|Không, Worker chạy nền| Q["Không mở UI; giữ outbox X"]
~~~

Trong sơ đồ, trạng thái token **“còn hợp lệ”** theo đồng hồ chỉ là **dự đoán client**: server có thể thu hồi hoặc từ chối token sớm hơn. Bởi vậy vẫn phải xử lý HTTP 401 theo hợp đồng. Ngược lại, không nên dùng mỗi một lỗi kết nối để suy luận server đã revoke token.

## 6. Trạng thái phiên phải gắn với từng tài khoản

Một Boolean toàn cục như `isLoggedIn = true` không thể biểu đạt “A đã hết phiên nhưng B còn hợp lệ”, và một Boolean `showLoginDialog` cũng thiếu thông tin login **cho ai**.

Tách **account scope** khỏi **trạng thái phiên**:

~~~kotlin
sealed interface AccountSessionState {
    data object Unknown : AccountSessionState
    data object SignedOut : AccountSessionState
    data object Refreshing : AccountSessionState
    data object Authenticated : AccountSessionState
    data object TemporarilyUnavailable : AccountSessionState
    data object NeedsReauth : AccountSessionState
    data object LockedLocally : AccountSessionState
    data object Disabled : AccountSessionState
}

data class AccountSessionUi(
    val scopeKey: String,
    val state: AccountSessionState
)
~~~

**Các state được gắn cho một account cụ thể:**

| State | Ý nghĩa | UI có nên khởi tạo luồng đăng nhập? |
| --- | --- | --- |
| `Unknown` | Chưa nạp xong trạng thái profile/credential | Chưa; chờ state xác thực |
| `SignedOut` | Không có phiên được cấp phép | Nếu người dùng chọn truy cập tài khoản này |
| `Refreshing` | Đang thử silent refresh hợp lệ | Chưa; tránh popup trong lúc có thể xử lý nền |
| `Authenticated` | Có credential đang được sử dụng đúng phạm vi | Không cần, trừ step-up |
| `TemporarilyUnavailable` | Mạng/server lỗi, chưa thể xác định kết quả refresh | Không tự chuyển thành NeedsReauth |
| `NeedsReauth` | Credential không còn đủ để tiếp tục phiên server | Có thể yêu cầu khi UI cần account/action này |
| `LockedLocally` | App phải mở khóa dữ liệu cache theo policy | Dùng phương thức local unlock phù hợp, không nhầm với token refresh |
| `Disabled` | Tài khoản bị khóa/xóa/chặn sync theo policy | Không tự lặp màn đăng nhập; cần hành động được chỉ dẫn |

Cần một **state machine thực sự** thay vì xem mọi kết quả từ network là `NeedsReauth`. Ví dụ `Refreshing → TemporarilyUnavailable` khi timeout; `Refreshing → NeedsReauth` khi provider trả lỗi credential **vĩnh viễn** theo contract; `Refreshing → Authenticated` khi refresh hợp lệ.

### Phân biệt trạng thái UI với dữ liệu bảo mật

Những sealed states bên trên **không chứa token**. Token ở một `CredentialStore` được bảo vệ/ quản lý khóa; `AccountSessionUi` chỉ là **kết quả đã được phân loại** để ViewModel render. Đừng dùng `data class AccountSessionUi(val token: String)`, vì copy/debug/toString có thể làm lộ credential.

## 7. Gắn account scope vào mọi tác vụ, không đọc “current account” giữa chừng

Khi người học lưu note của A:

~~~mermaid
sequenceDiagram
    participant U as Compose UI
    participant V as ViewModel(A)
    participant R as Repository
    participant D as Room
    participant W as WorkManager
    participant S as ScopedSessionProvider
    participant API as Server

    U->>V: Save note-17 thuộc scope-A
    V->>R: save(scope-A, note-17)
    R->>D: Transaction: note + outbox R1(A)
    D-->>V: Đã lưu trên thiết bị
    R->>W: enqueue input scope-A
    U->>U: Chuyển UI sang B
    W->>S: resolve(scope-A), không dùng selectedScope
    alt A còn phiên hợp lệ
        S-->>W: Credential A
        W->>API: Gửi R1(A) bằng token A
        API-->>W: Receipt R1(A)
        W->>D: ACK chỉ scope-A, operation R1
    else A cần xác thực lại
        S-->>W: NeedsReauth(A)
        W->>D: Mark NEEDS_AUTH cho scope-A
    end
~~~

Worker của A được gắn với **scope-A ngay lúc enqueue**. Tại thời điểm thực thi, nó không được gọi `selectedAccountStore.currentScope()` để lấy scope; selected scope có thể đã đổi thành B. Có thể refresh credential A hợp lệ trong Worker nếu policy cho phép. Nếu A cần tương tác để đăng nhập lại, Worker **không mở Activity hoặc màn Credential Manager**; nó lưu trạng thái cần xử lý cho A và kết thúc lượt làm việc.

### Vì sao không lưu access token trong WorkRequest?

WorkManager lưu `Data` và WorkRequest để thực hiện về sau. Nếu đưa token vào đó, token có thể:

- còn nằm trong metadata tác vụ sau khi phiên bị revoke;
- khó refresh/rotate mà không sửa WorkRequest;
- tăng nguy cơ bị ghi ra diagnostics nếu công cụ không được cấu hình bảo mật;
- làm Worker dùng token đã cũ mà không hỏi policy/account registry.

Thay vào đó chỉ truyền **một `accountScopeKey` opaque, không phải email hay token**, và một ID thao tác nhỏ khi thật sự cần. Worker đọc outbox/credential **của scope đó** qua Repository.

## 8. Chọn nguồn dữ liệu cho session, selection và ghi chú

| Dữ liệu | Nơi lưu/giao diện truy cập | Không nên làm |
| --- | --- | --- |
| Selected account `scope-B` | Session holder hoặc DataStore Preferences nhỏ | Xem nó là chủ mọi Worker |
| Registry profile `scope-A`/`scope-B` | Kho account-scoped bền vững, có thể là Room | Dùng vị trí dropdown làm ID |
| Access/refresh credential | Credential store an toàn theo policy, scope theo account | Lưu trực tiếp trong WorkManager Data/Logcat |
| Trạng thái `NeedsReauth(A)` | Account-scoped state bền phù hợp, Flow ra UI | Giấu hoàn toàn hoặc ghi vào global bool |
| Ghi chú, revision, outbox | Room, có khóa/điều kiện lọc account | Cache chung trộn A/B |
| Tác vụ đồng bộ | WorkManager với input scope đã chốt | Lấy currentAccount khi Worker chạy |
| Trạng thái màn | ViewModel StateFlow, Compose thu thập theo vòng đời | Giữ token trong Compose snapshot |
| Tệp đính kèm chưa upload | App-specific persistent files + metadata Room | Dùng cacheDir như bản duy nhất |

**DataStore** phù hợp để lưu một lựa chọn giao diện đơn giản, không phải một cơ chế xác thực hay phân quyền. **Room** là nguồn đọc cục bộ của sổ tay nhưng phải phân vùng đúng account; nó không tự kiểm tra quyền server hoặc tự refresh token. **WorkManager** điều phối background work, không nên tự quyết định account owner từ lựa chọn UI gần nhất.

Trong sản phẩm nhiều tài khoản, cần thử trường hợp **A và B đều có `noteId = note-17`**. DAO, ACK và outbox phải được phân vùng theo scope hoặc dùng database riêng theo account; chỉ lọc ID note không đủ.

## 9. Khi nào hiện màn đăng nhập lại trên Compose?

Một chính sách UX dễ giải thích:

- **Không tự mở login dialog từ callback refresh timer** khi màn đang hiển thị dữ liệu cục bộ mà chưa cần server theo hợp đồng. Cập nhật trạng thái tài khoản và nhắc khi người dùng thực sự sử dụng tính năng được bảo vệ.
- **Khi người dùng chọn tài khoản B:** kiểm trạng thái **B**, không dùng A. Nếu B còn phiên thì vào bình thường; nếu B cần reauth, hiển thị màn đăng nhập hoặc nút “Đăng nhập lại tài khoản B”.
- **Khi người dùng bấm Đồng bộ/Chia sẻ/xem dữ liệu server yêu cầu phiên:** nếu account đã NeedsReauth, đề nghị đăng nhập lại trước thao tác đó.
- **Khi người dùng yêu cầu thao tác nhạy cảm:** xử lý step-up riêng theo policy, không logout toàn bộ account vô cớ.
- **Khi Worker phát hiện NeedsReauth(A):** cập nhật state/notification theo chính sách thông báo, **không tự mở cửa sổ xác thực khi B đang được dùng**.
- **Nếu app có local lock:** kiểm mở khóa trước khi hiển thị ghi chú theo privacy policy, độc lập với việc refresh access token có thể thực hiện hay không.

**Không được hiểu UX “không làm gián đoạn” thành quyền truy cập trái phép.** Khi policy bắt buộc xác thực lại để xem ngay dữ liệu riêng, UI phải khóa phần đó và yêu cầu đúng A; khi chỉ cần tải/đồng bộ server mà offline, dữ liệu local có thể vẫn hiển thị trong phạm vi đã được chấp nhận.

## 10. CredentialStore theo scope: không có token “đang mở” toàn cục

Một mẫu dễ mắc lỗi:

~~~kotlin
// PHẢN VÍ DỤ: không có chủ tài khoản.
object GlobalSession {
    var currentAccessToken: String? = null
}

suspend fun uploadPendingNote() {
    api.upload(GlobalSession.currentAccessToken.orEmpty())
}
~~~

Nếu UI đổi từ A sang B, token biến toàn cục có thể đổi theo, nhưng hàng outbox mà Worker đang xử lý vẫn thuộc A. Cần các interface yêu cầu account scope **tường minh**.

~~~kotlin
// Không phải data class: tránh toString() tự sinh token.
class StoredCredentials(
    val scopeKey: String,
    val principalId: String,
    val accessToken: String,
    val refreshToken: String?,
    val accessExpiresAtMillis: Long,
    val generation: Long
) {
    override fun toString(): String =
        "StoredCredentials(REDACTED)"
}

interface ScopedCredentialStore {
    suspend fun read(scope: String): StoredCredentials?

    // Ghi thay thế nguyên tử theo hợp đồng store,
    // nhất là khi refresh token rotation xảy ra.
    suspend fun replace(
        scope: String,
        value: StoredCredentials
    )

    // Xóa/vô hiệu hóa token đúng scope, đồng thời
    // lưu trạng thái NeedsReauth tương ứng.
    suspend fun markNeedsReauth(scope: String)

    suspend fun removeOnLogout(scope: String)
}

sealed interface RefreshResponse {
    class Tokens(
        val accessToken: String,
        val refreshToken: String?,
        val expiresAtMillis: Long,
        val principalId: String
    ) : RefreshResponse

    data object CredentialRejected : RefreshResponse
    data object TemporarilyUnavailable : RefreshResponse
}

interface ScopedRefreshEndpoint {
    suspend fun refresh(
        principalId: String,
        refreshToken: String
    ): RefreshResponse
}

sealed interface AccessResolution {
    class Ready(val token: String) : AccessResolution {
        override fun toString() = "AccessResolution.Ready(REDACTED)"
    }

    data object NeedsReauth : AccessResolution
    data object RetryLater : AccessResolution
}
~~~

Trong ví dụ, `StoredCredentials` giữ access/refresh token trong một abstraction. Code lưu thực tế phải áp dụng lưu credential an toàn theo threat model, account scope, mã hóa/quản lý khóa, khả năng backup và thu hồi. Không đặt `StoredCredentials` vào Room entity hay WorkData chỉ vì ví dụ interface sử dụng kiểu này. Việc refresh endpoint nhận refresh token thế nào phụ thuộc API/OAuth provider; một số backend không cho client trực tiếp giữ refresh token theo cùng cách.

### Tại sao cần principalId và scopeKey?

- `scopeKey` là định danh **cục bộ** để phân vùng outbox, Room và WorkRequest.
- `principalId` là định danh **đã được server xác thực** của profile tương ứng.
- Một response login/refresh trả về principal khác account đang xử lý **không được phép chuyển owner từ A sang B**.
- Nếu ứng dụng có luồng liên kết/thay đổi danh tính, đó là chức năng riêng có xác nhận và migration hợp lệ, không phải nhánh fallback bí mật trong Worker.

## 11. Silent refresh có đồng bộ: tránh refresh lặp và token rotation

Nhiều request HTTP của cùng account có thể cùng nhận thấy access token sắp hết hạn. Nếu cả năm coroutine đều gọi refresh bằng cùng refresh token, backend sử dụng **refresh token rotation** có thể chấp nhận lượt đầu và từ chối lượt sau. Vì vậy cần **single-flight refresh**: nhiều request của một credential version không tạo nhiều refresh trùng nhau.

Ví dụ sau sử dụng **một Mutex cho mọi thao tác đổi credential trong một process**. Nó dễ hiểu nhưng có thể nối hàng refresh A và B; production có thể dùng Mutex theo scope hoặc coordinator đa account được thiết kế cẩn thận.

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.io.IOException

class ScopedSessionCoordinator(
    private val store: ScopedCredentialStore,
    private val endpoint: ScopedRefreshEndpoint,
    private val nowMillis: () -> Long
) {
    private val mutex = Mutex()

    suspend fun acquire(
        scope: String,
        forceRefresh: Boolean = false
    ): AccessResolution = mutex.withLock {
        require(scope.isNotBlank())

        val current = store.read(scope)
            ?: return@withLock AccessResolution.NeedsReauth

        check(current.scopeKey == scope)

        // Đệm 60 giây chỉ là heuristic.
        // Server có thể từ chối token trước lúc này.
        if (
            !forceRefresh &&
            current.accessExpiresAtMillis > nowMillis() + 60_000L
        ) {
            return@withLock AccessResolution.Ready(
                current.accessToken
            )
        }

        val refreshToken = current.refreshToken
            ?: return@withLock AccessResolution.NeedsReauth

        val response = try {
            endpoint.refresh(
                principalId = current.principalId,
                refreshToken = refreshToken
            )
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            return@withLock AccessResolution.RetryLater
        }

        when (response) {
            is RefreshResponse.Tokens -> {
                if (
                    response.principalId != current.principalId ||
                    response.expiresAtMillis <= nowMillis()
                ) {
                    store.markNeedsReauth(scope)
                    AccessResolution.NeedsReauth
                } else {
                    // Token rotation: thay các giá trị liên quan
                    // bằng một update bền vững, không ghi lẻ.
                    val updated = StoredCredentials(
                        scopeKey = scope,
                        principalId = current.principalId,
                        accessToken = response.accessToken,
                        refreshToken = response.refreshToken
                            ?: current.refreshToken,
                        accessExpiresAtMillis =
                            response.expiresAtMillis,
                        generation = current.generation
                    )
                    store.replace(scope, updated)
                    AccessResolution.Ready(updated.accessToken)
                }
            }

            RefreshResponse.CredentialRejected -> {
                // Chỉ gọi khi provider cho biết refresh
                // credential bị từ chối vĩnh viễn.
                store.markNeedsReauth(scope)
                AccessResolution.NeedsReauth
            }

            RefreshResponse.TemporarilyUnavailable ->
                AccessResolution.RetryLater
        }
    }

    suspend fun logout(scope: String) {
        mutex.withLock {
            store.removeOnLogout(scope)
        }
    }
}
~~~

**Các giả định và giới hạn của ví dụ:**

- `Mutex` nằm trong **một coordinator instance, một process**. Nếu app có nhiều process hoặc code khác thay credential trực tiếp, cần đồng bộ/persisted generation fence; khóa RAM không bảo vệ race liên tiến trình.
- `logout` dùng cùng Mutex để tránh refresh trong coordinator ghi lại token sau logout. Production phải buộc tất cả đường đổi session, kể cả OAuth callback và account removal, qua cùng chính sách, đồng thời xác minh `generation` trước khi commit.
- Khi `forceRefresh = true`, ví dụ gọi refresh ngay dù một coroutine khác có thể đã làm mới token. Production nên truyền **credential version/token vừa bị 401**, kiểm lại trong Mutex: nếu đã có token mới hơn, dùng token đó và **không refresh lần nữa**.
- `response.refreshToken ?: current.refreshToken` chỉ thích hợp khi **hợp đồng provider** quy định thiếu trường refresh token nghĩa là giữ token cũ. Với provider bắt buộc rotation trả token mới, thiếu token mới phải là lỗi giao thức, không được giữ token đã bị vô hiệu.
- `CredentialRejected` chỉ dành cho lỗi chứng minh refresh credential không hợp lệ (ví dụ mã domain tương ứng `invalid_grant` theo OAuth contract), **không** phải IOException, HTTP 503 hay timeout.
- `store.replace` và `store.markNeedsReauth` có thể lỗi storage. Không coi lỗi ghi database/credential là bằng chứng phải đăng nhập lại.
- `AccessResolution.Ready` chứa token cho **network layer nội bộ**, không truyền vào Compose state, ViewModel public StateFlow, outbox hoặc logs.
- Trước khi gọi server, data layer còn kiểm tra **account còn tồn tại, background sync được cho phép và chủ command đúng scope**; không chỉ vì lấy được access token là được quyền gửi.
- Dùng một global Mutex giúp dễ học nhưng có thể làm A và B chờ nhau. Mutex per-account cần có cấu trúc quản lý vòng đời/thread-safe, không tự tạo một khóa mới cho từng request.

**Mục tiêu của demo:** Token A hết hạn nhưng refresh tốt thì silent refresh A; refresh bị thu hồi thì chuyển `NeedsReauth(A)`; mất mạng thì `RetryLater`, không đột ngột lấy credential B.

## 12. Phân loại 401, 403 và lỗi kết nối trước khi bật reauth

### 12.1. Access token hết hạn theo đồng hồ

Khi `accessExpiresAtMillis` đã qua hoặc sắp đến, app có thể refresh **trước** request. Nhưng đồng hồ thiết bị có thể lệch, server có thể thu hồi token sớm, và access token đôi khi bị từ chối dù client thấy nó “còn hạn”.

Do đó 401 phải được xử lý theo **hợp đồng backend**, không chỉ so đồng hồ thiết bị.

### 12.2. HTTP 401

Quy trình:

~~~text
Request của account A nhận 401
    ↓
Request đã thử refresh/retry chưa?
    ├─ Rồi → Dừng retry tự động; phân loại lỗi.
    └─ Chưa
        ↓
      CredentialStore(A) đã có token mới hơn token request?
        ├─ Có → Retry có kiểm soát với token A mới.
        └─ Chưa → Single-flight refresh A.
              ├─ Thành công → Retry tối đa một lần.
              ├─ Lỗi mạng → RetryLater.
              └─ Credential bị thu hồi → NeedsReauth(A).
~~~

**Không nên** viết interceptor gặp 401 là refresh vô hạn. Nhiều requests song song sẽ gây vòng lặp và có thể hỏng refresh token rotation.

Khi retry một request **thay đổi dữ liệu** (POST/PATCH/DELETE), cần **idempotency key, payload bất biến hoặc hợp đồng server tương đương**. Không tạo lệnh đồng bộ mới khi kết quả của lệnh cũ còn chưa xác định. WorkManager/outbox giữ cùng operation ID khi retry, và chỉ ACK khi có xác nhận hợp lệ của server.

### 12.3. HTTP 403

`403 Forbidden` thường có nghĩa principal đã được xác thực **không có quyền** vào tài nguyên hoặc hành động:

- Tài khoản A đã bị loại khỏi nhóm có quyền xem note.
- Backend từ chối thao tác bị hạn chế.
- Scope/role của account không cho phép sửa ghi chú.

**Không chuyển mọi 403 thành NeedsReauth.** Chỉ khi backend có **mã challenge rõ** như `STEP_UP_REQUIRED` và luồng step-up đã được định nghĩa, UI mới dẫn người dùng xác thực bổ sung. Permission denied thông thường cần được xử lý theo chính sách quyền, không tạo vòng lặp đăng nhập.

### 12.4. Mất mạng, timeout hoặc HTTP 5xx

Không có đủ bằng chứng để kết luận refresh token đã bị thu hồi. Trạng thái đúng là **tạm thời không xác thực được với server**; Worker retry với backoff, Room giữ pending, UI hiển thị tình trạng mạng cho hành động yêu cầu server. Nội dung local có thể tiếp tục hiển thị **nếu chính sách bảo mật cho phép**.

**Đừng gọi `CredentialStore.clearAll()` trong `catch(IOException)`.** Làm vậy biến gián đoạn mạng tạm thời thành logout của mọi tài khoản.

## 13. Đổi tài khoản: kiểm B chứ không lấy phiên A

Chuyển A sang B là thay **chủ sở hữu nội dung hiển thị**, không có nghĩa phải đăng nhập lại cả hai tài khoản. Có ba kết quả:

1. **B còn phiên hợp lệ:** vào B, không hỏi mật khẩu.
2. **B có access token cũ nhưng refresh credential hợp lệ:** silent refresh **B**, trong khi chờ không render ghi chú A như ghi chú B.
3. **B chưa đăng nhập hoặc refresh đã bị thu hồi:** hiển thị hành động **“Đăng nhập lại tài khoản B”**, không tự mượn A.

### Cùng noteId nhưng khác chủ

Giả sử cả A lẫn B đều có `note-17`. Truy vấn chỉ bằng noteId không an toàn:

~~~sql
-- PHẢN VÍ DỤ: không biết đang đọc tài khoản nào.
SELECT * FROM notes WHERE noteId = 'note-17';
~~~

Query đúng cần scope rõ:

~~~sql
SELECT *
FROM notes
WHERE accountScopeKey = :selectedScope
  AND noteId = :noteId;
~~~

Xóa outbox, tải ghi chú, ACK và merge response server cũng cần account scope. **Đổi tài khoản trên UI không bao giờ đổi owner của WorkRequest đã enqueue.**

### Nếu người dùng chưa muốn đăng nhập lại B

Khi B ở trạng thái NeedsReauth và chính sách không cho xem nội dung bảo vệ, UI có thể hiện màn/nút đăng nhập B, kèm lựa chọn quay lại A hoặc tài khoản khác. Tránh hộp thoại liên tục bật lại sau khi người dùng bấm Hủy.

Nếu app cho phép **đọc cache B ngoại tuyến sau mở khóa local hợp lệ**, cần ghi rõ đây là **quyền đọc nội dung cục bộ theo policy**, không tuyên bố B vừa được server xác thực. Khi server báo thu hồi quyền, app phải xử lý cached data theo yêu cầu bảo mật, không duy trì quyền truy cập vô hạn.

## 14. Credential Manager, passkeys và OAuth không phải cùng một nút “refresh”

Android **Credential Manager** có thể hỗ trợ các trải nghiệm đăng nhập tương tác, gồm passkeys và các credential providers tương thích. Nhưng:

- Credential Manager là **một điểm vào từ Activity/UI**, thường khi người dùng chọn đăng nhập lại. **Worker không được tự mở picker trong nền**.
- Credential Manager **không tự cấp access token của mọi backend**. Với passkey, app/backend phải hoàn tất challenge WebAuthn và kiểm chữ ký; backend mới phát hành phiên theo hợp đồng.
- Với OAuth 2.0/OIDC, ưu tiên **Authorization Code + PKCE**, redirect URI đã đăng ký và luồng trong browser/authorization agent phù hợp; không tự xây WebView nhập mật khẩu của provider.
- Khi người dùng xác thực lại B, backend phải xác minh principal trả về **đúng profile B**. Nếu người dùng chọn nhầm A trong hệ thống, không âm thầm gán credential A vào profile B.
- **BiometricPrompt để mở khóa local** khác với reauth server. Nó chỉ đáp ứng challenge server nếu giao thức backend thực sự thiết kế/công nhận chứng cứ đó.
- Nếu backend yêu cầu step-up cho hành động nhạy cảm, prompt phải gắn với **đúng tài khoản và hành động**; không nhất thiết đăng xuất cả phiên.

~~~text
UI scope-B = NeedsReauth
    ↓ Người dùng chủ động chọn "Đăng nhập lại B"
Activity/Controller mở Credential Manager hoặc OAuth
    ↓ Nhà cung cấp danh tính xác minh credential
Backend trao đổi/chứng thực và trả verified principal
    ↓
verifiedPrincipal == mapping của scope-B?
    ├─ KHÔNG → từ chối bind token vào B
    └─ ĐÚNG → lưu credential B an toàn/atomically
                → AccountSession(B)=Authenticated
                → resume outbox B và schedule Worker B
                → UI B thu thập Room Flow(B)
~~~

**Hủy màn xác thực** không phải lỗi mạng. Nếu người dùng bấm Hủy, giữ state NeedsReauth cho B và trở lại màn phù hợp. Không tự mở lại picker trong một vòng `LaunchedEffect` mỗi khi UI render.

## 15. WorkManager khi phiên của account A hết hạn

WorkManager có thể chạy sau khi Activity đóng, giao diện đã ở B hoặc app bị kill. Worker **không được lấy `currentAccount` để định danh tác vụ**.

### WorkRequest gắn scope lúc enqueue

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

private const val KEY_SCOPE = "account_scope_key"

class NotesSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync(scope: String) {
        require(scope.isNotBlank())

        val request = OneTimeWorkRequestBuilder<NotesSyncWorker>()
            .setInputData(workDataOf(KEY_SCOPE to scope))
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .build()

        workManager.enqueueUniqueWork(
            "notes-sync-$scope",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

`scope` phải là opaque stable identifier, không phải token, email hay tên người học. `Data` chỉ chứa tham số nhỏ; nội dung ghi chú, payload đồng bộ và attachment nằm ở Room/app-specific persistent storage có chính sách riêng.

### Worker chỉ xử lý scope đã giao

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

sealed interface SyncOnceResult {
    data object AllAcknowledged : SyncOnceResult
    data object RetryLater : SyncOnceResult
    data object NeedUserSignIn : SyncOnceResult
    data object Paused : SyncOnceResult
}

interface AccountBoundSyncEngine {
    suspend fun runOnce(scope: String): SyncOnceResult
}

class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: AccountBoundSyncEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val scope = inputData.getString(KEY_SCOPE)
            ?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        return try {
            when (engine.runOnce(scope)) {
                SyncOnceResult.AllAcknowledged -> Result.success()
                SyncOnceResult.RetryLater -> Result.retry()
                SyncOnceResult.NeedUserSignIn,
                SyncOnceResult.Paused -> Result.success()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            Result.retry()
        }
    }
}
~~~

Mã minh họa cần **WorkerFactory/DI** để WorkManager cung cấp `AccountBoundSyncEngine` cho constructor tùy biến; thư viện mặc định không tự tạo nó. Trong codebase, chỉ khai báo `KEY_SCOPE` một lần và dùng chung Scheduler/Worker.

**`Result.success()` khi NeedUserSignIn không có nghĩa dữ liệu đã sync!** Nó chỉ dừng retry vô nghĩa trong lượt Worker. Engine phải persist trạng thái `NEEDS_AUTH(scope)` ở data layer, giữ outbox của A, và schedule lại khi A thực sự được đăng nhập lại. WorkInfo là trạng thái lập lịch, **không phải ACK server**.

### A cần reauth nhưng UI đang B

Worker A không mở Activity/Credential Manager đè lên giao diện B. Đúng hơn:

- Lưu “A cần xác thực lại” theo scope A, cho ViewModel của A quan sát khi màn A được chọn.
- Khi account A có credential hợp lệ trở lại, resume outbox A, enqueue Worker **cho A**.
- Không dùng token B hoặc xóa pending A để thoát khỏi retry.
- Nếu chính sách thông báo nền cho phép, có thể đề nghị nhắc người dùng theo cách không rò thông tin; không tự khởi chạy màn login.
- `ExistingWorkPolicy.KEEP` giảm work trùng nhưng có race khi công việc mới enqueue đúng lúc worker cũ sắp hoàn tất. Cần quét lại Room outbox/scheduling bù.

## 16. Logout, switch, revoke và refresh-race không phải một sự kiện

### 16.1. Chỉ đổi selected account A → B

- Có thể giữ session A để sync nền nếu người dùng đồng ý và sản phẩm hỗ trợ.
- Không revoke credential A chỉ vì đổi tab nếu chính sách không yêu cầu.
- Không đổi owner của Worker A.
- UI chuyển sang Room Flow của B, không giữ list A trong state của B.

### 16.2. Logout A

- Revoke/xóa credential A đúng scope theo chính sách; vô hiệu hóa request mới của A.
- Cancel/pause unique work A, **không gọi `cancelAllWork()`** khiến B và các work khác bị hủy.
- Giữ, khóa hoặc xóa dữ liệu A theo policy và lựa chọn người dùng; **cảnh báo dữ liệu chưa sync có thể mất** nếu được xóa.
- Khi A đăng nhập lại, reconcile pending của A; **không đem outbox A sang B**.

### 16.3. Token bị thu hồi khi HTTP đang bay

Nếu request A đã rời điện thoại, `cancelUniqueWork` và logout **không thể bảo đảm server chưa commit**. Phải dựa vào idempotency key, receipt và reconciliation khi A được phép trở lại. Không tạo R2 dưới B chỉ vì ACK R1(A) bị mất.

### 16.4. Refresh hoàn tất sau lệnh logout A

~~~text
09:00  Coroutine 1 bắt đầu refresh A.
09:00+ Người dùng nhấn logout A.
09:01  Refresh endpoint trả credential A mới.
~~~

Nếu code không kiểm phiên hoặc điều phối store, token mới có thể ghi đè logout và **làm sống lại một phiên người dùng đã đóng**.

Hướng bảo vệ:

1. Mọi đường thay credential A (refresh, login, logout, revoke) có **coordinator/transaction** được định nghĩa rõ.
2. Mỗi profile có **sessionGeneration** hoặc version tăng/thay khi logout.
3. Refresh giữ generation ban đầu; trước commit, kiểm account còn và generation không đổi.
4. Nếu generation đã đổi, **bỏ kết quả refresh**, không restore credential.
5. Nếu multi-process, một Mutex trong RAM **không đủ**; cần atomic compare-and-set/generation fence ở kho bền vững.

### 16.5. 401 sau khi request khác đã refresh

~~~text
Request X dùng token version v7 → nhận 401.
Request Y vừa làm mới A thành v8.
CredentialStore(A) đang có v8.
→ Retry X với v8 (nếu hợp đồng/idempotency cho phép).
→ KHÔNG mặc định gọi refresh lần nữa.
~~~

Kiểm token version cũ và version mới **trong cùng cơ chế single-flight** để tránh refresh lặp khi provider dùng rotation. Không retry vô hạn nếu server liên tiếp trả 401.

### 16.6. Step-up chỉ dành cho hành động cần bảo đảm mạnh hơn

Ví dụ đổi mật khẩu, xóa tài khoản, thay thiết bị tin cậy:

- Chỉ hỏi khi **người dùng yêu cầu hành động** hoặc backend trả challenge hợp lệ cho nó.
- Giữ account owner và action context; không chuyển sang token tài khoản đang mở khác.
- Không buộc toàn bộ phiên thành SignedOut nếu chỉ cần xác minh bổ sung cho một thao tác.
- Nếu người dùng Hủy, dừng thao tác nhạy cảm, không xóa ghi chú/outbox khác.
- Tiếp tục action chỉ sau khi server công nhận challenge theo chính sách.

**Reauth để tiếp tục phiên server** và **step-up cho một thao tác nhạy cảm** cần hai đường xử lý riêng, dù cả hai có thể gọi một màn xác thực.

## 17. ViewModel/Compose: yêu cầu xác thực lại đúng lúc, đúng scope

Màn Compose có thể thu thập **selected account** và **session state của account đó** qua Flow. Lưu ý: nếu dùng `stateIn`, StateFlow có thể vẫn giữ snapshot của A trong một khoảnh khắc sau khi người dùng chọn B. Vì vậy, mô hình UI cần gắn scope vào state và **so scope trước khi render nội dung bảo vệ**.

### Hợp đồng của data/session layer

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow

interface SelectedAccountStore {
    val selectedScope: StateFlow<String>
}

interface AccountSessionReader {
    fun observeSession(scope: String): Flow<AccountSessionState>
}

data class ScopedSessionGate(
    val scope: String,
    val state: AccountSessionState
)
~~~

### ViewModel tự chuyển Flow theo account đang chọn

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

@OptIn(ExperimentalCoroutinesApi::class)
class AccountGateViewModel(
    selectedStore: SelectedAccountStore,
    private val sessionReader: AccountSessionReader
) : ViewModel() {

    val selectedScope: StateFlow<String> =
        selectedStore.selectedScope

    val gate: StateFlow<ScopedSessionGate> =
        selectedScope
            .flatMapLatest { scope ->
                sessionReader.observeSession(scope)
                    .map { authState ->
                        ScopedSessionGate(scope, authState)
                    }
                    .onStart {
                        emit(
                            ScopedSessionGate(
                                scope,
                                AccountSessionState.Unknown
                            )
                        )
                    }
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                ScopedSessionGate(
                    selectedScope.value,
                    AccountSessionState.Unknown
                )
            )
}
~~~

`flatMapLatest` hủy collection của scope cũ khi selected account đổi. Việc hủy này **không đồng nghĩa hủy Worker của account A**: nó chỉ chuyển nguồn mà màn UI đọc. WorkManager của A vẫn quyết định theo WorkRequest owner và chính sách đăng nhập nền của A.

### Compose render theo state, không tự đăng nhập trong recomposition

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun AccountGateRoute(
    viewModel: AccountGateViewModel,
    onReauthenticate: (scope: String) -> Unit,
    onUnlockLocal: (scope: String) -> Unit,
    onOpenNotebook: (scope: String) -> Unit
) {
    val selected by viewModel.selectedScope
        .collectAsStateWithLifecycle()
    val gate by viewModel.gate
        .collectAsStateWithLifecycle()

    // selectedScope có thể đổi trước khi gate Flow phát B.
    // Tuyệt đối không render ghi chú A như ghi chú B.
    if (gate.scope != selected) {
        Text("Đang chuyển tài khoản")
        return
    }

    when (gate.state) {
        AccountSessionState.Unknown,
        AccountSessionState.Refreshing ->
            Text("Đang kiểm tra phiên của tài khoản")

        AccountSessionState.Authenticated ->
            Button(onClick = { onOpenNotebook(selected) }) {
                Text("Mở sổ tay")
            }

        AccountSessionState.NeedsReauth,
        AccountSessionState.SignedOut ->
            Button(onClick = { onReauthenticate(selected) }) {
                Text("Đăng nhập lại tài khoản này")
            }

        AccountSessionState.TemporarilyUnavailable ->
            Text("Chưa kết nối được máy chủ. Dữ liệu đã lưu có thể khả dụng theo chính sách ngoại tuyến.")

        AccountSessionState.LockedLocally ->
            Button(onClick = { onUnlockLocal(selected) }) {
                Text("Mở khóa ghi chú trên thiết bị")
            }

        AccountSessionState.Disabled ->
            Text("Tài khoản hiện không thể sử dụng")
    }
}
~~~

**Đây là màn gate minh họa**, không phải kiến trúc Navigation hay chính sách đọc offline hoàn chỉnh. `onOpenNotebook` phải kiểm lại quyền/trạng thái trong tầng phù hợp; đừng xem việc nút xuất hiện là một authorization check. Với UX offline-first, có thể bổ sung nhánh “Xem ghi chú đã lưu” tại `TemporarilyUnavailable` hoặc `NeedsReauth` **nếu chính sách bảo vệ cache cho phép**, sau khi thực hiện local unlock khi cần.

**Quan trọng:**

- `onReauthenticate` chạy từ **sự kiện người dùng** hoặc điều hướng có kiểm soát của foreground, không trong thân `@Composable`, không từ Worker.
- Các nhãn UI nên đưa vào `stringResource`, bổ sung TalkBack semantics, font scale và trạng thái chuyển tài khoản rõ ràng.
- Nếu ứng dụng có cơ chế tự điều hướng tới màn xác thực khi session yêu cầu, cần bảo đảm **mỗi chuyển trạng thái chỉ mở một lần**, có nút Hủy/quay lại, và không mở với scope không còn được chọn.
- Cần phân biệt **session expiry** với **storage error**. Nếu Room/credential store không đọc được, không thể tự suy ra account đã SignedOut hoặc xoá credential.
- `Authenticated` trong UI chỉ có nghĩa có trạng thái phiên được xác nhận theo contract. Server vẫn phải kiểm permission với từng tài nguyên; local unlock/cache policy là trách nhiệm riêng.

### Đừng viết một LaunchedEffect mở login picker vô hạn

~~~kotlin
// PHẢN VÍ DỤ UX: UI state vẫn NeedsReauth sau khi Hủy,
// mỗi lần route được tạo lại có thể tự bật picker.
LaunchedEffect(sessionState) {
    if (sessionState == AccountSessionState.NeedsReauth) {
        launchInteractiveLogin()
    }
}
~~~

Một UX đúng có thể cho nút người dùng chủ động, hoặc một bộ điều phối **foreground navigation event** có tiêu chí mở một lần và không đẩy người dùng vào vòng lặp khi họ đóng màn. Đặc biệt không để một event `NeedsReauth(A)` của Worker làm màn B đang mở bị thay bởi màn login A.

## 18. Room và dữ liệu ngoại tuyến trong lúc chờ xác thực lại

Access token hết hạn **không làm dữ liệu Room tự mất**. Trong ứng dụng offline-first, cần giữ bất biến: **đã lưu ghi chú trên thiết bị** khác **đã đồng bộ lên server**.

Ví dụ outbox:

~~~text
notes:
  (scope-A, note-17)
  content = "Kotlin Flow"
  localRevision = 7
  syncedLocalRevision = 6

note_outbox:
  (scope-A, R1)
  state = PENDING

account_session:
  scope-A = NeedsReauth
~~~

Sau khi Worker phát hiện refresh credential A bị thu hồi, nó không xóa ghi chú hay R1. Theo policy, có thể đổi trạng thái outbox sang `NEEDS_AUTH` để dừng retry và hiển thị:

> **“Thay đổi đã được lưu trên thiết bị. Đăng nhập lại tài khoản này để tiếp tục đồng bộ.”**

Nếu người dùng đang ở tài khoản B, banner đó chỉ được hiển thị khi họ xem tình trạng A hoặc một khu vực quản lý tài khoản được cho phép — không làm lộ nội dung note A cho B.

### Khôi phục sau khi xác thực thành công

~~~text
1. Foreground auth hoàn tất cho scope-A.
2. Kiểm backend principal == account-A đã bind với scope-A.
3. CredentialStore lưu credential mới cho A an toàn.
4. AccountSessionState(A) → Authenticated.
5. Trong data layer: chuyển NEEDS_AUTH(A) phù hợp → PENDING(A),
   không động tới outbox của B.
6. Schedule WorkRequest input scope-A.
7. Worker A gửi lại đúng operation R1 bằng credential A.
8. Server ACK đúng R1/revision.
9. Room cập nhật local sync state của A.
10. ViewModel/Compose của A thu thập Flow và hiển thị trạng thái.
~~~

**Lưu ý idempotency:** Nếu R1 đã được server commit trước khi client mất phiên hoặc ACK bị mất, khi A đăng nhập lại cần **retry cùng R1/payload** hoặc đối chiếu receipt, không tạo R2 cho cùng thao tác để “thử gửi lại”.

### ACK và account switch

Nếu A đang xử lý R1 còn UI chọn B, receipt R1 chỉ được áp dụng cho `scope-A` và revision được gửi. Tốt nhất mọi DAO `SELECT/UPDATE/DELETE` đều nhận account scope tường minh hoặc database được phân vùng theo profile. Một response server của A không nên ghi đè state B khi B cũng có `note-17`.

**Không báo “Đã đồng bộ” chỉ từ `WorkInfo.SUCCEEDED`.** Worker có thể kết thúc thành công về mặt điều phối vì tài khoản cần người dùng xử lý, trong khi outbox vẫn pending/NEEDS_AUTH. Trạng thái synced phải gắn với ACK server hợp lệ và Room commit.

## 19. Unit test: quyết định reauth không dựa vào một Boolean

Có thể tách một **hàm quyết định thuần Kotlin** ra khỏi Android UI để test nhanh khi nào tiếp tục, refresh, chờ hay yêu cầu tương tác.

~~~kotlin
enum class AuthSignal {
    ACCESS_EXPIRED_REFRESH_AVAILABLE,
    REFRESH_CREDENTIAL_REVOKED,
    REFRESH_NETWORK_UNAVAILABLE,
    SELECT_ACCOUNT_WITH_VALID_SESSION,
    SELECT_ACCOUNT_WITHOUT_VALID_SESSION,
    FORBIDDEN_NO_STEP_UP,
    STEP_UP_CHALLENGE
}

enum class AuthNext {
    SILENT_REFRESH,
    NEEDS_REAUTH,
    RETRY_LATER,
    CONTINUE,
    PERMISSION_DENIED,
    STEP_UP
}

fun decideNext(signal: AuthSignal): AuthNext =
    when (signal) {
        AuthSignal.ACCESS_EXPIRED_REFRESH_AVAILABLE ->
            AuthNext.SILENT_REFRESH

        AuthSignal.REFRESH_CREDENTIAL_REVOKED,
        AuthSignal.SELECT_ACCOUNT_WITHOUT_VALID_SESSION ->
            AuthNext.NEEDS_REAUTH

        AuthSignal.REFRESH_NETWORK_UNAVAILABLE ->
            AuthNext.RETRY_LATER

        AuthSignal.SELECT_ACCOUNT_WITH_VALID_SESSION ->
            AuthNext.CONTINUE

        AuthSignal.FORBIDDEN_NO_STEP_UP ->
            AuthNext.PERMISSION_DENIED

        AuthSignal.STEP_UP_CHALLENGE ->
            AuthNext.STEP_UP
    }
~~~

Hàm này chỉ diễn đạt **policy của bài học**. Ở hệ thống thật, việc biết refresh token đã bị revoke hay backend có step-up challenge phải dựa trên **response có cấu trúc đã kiểm chứng**, không suy ra từ exception message hoặc số lần gọi thất bại.

Ví dụ JUnit 4:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ReauthDecisionTest {

    @Test
    fun expiredAccessTokenWithRefreshDoesNotPromptUser() {
        assertEquals(
            AuthNext.SILENT_REFRESH,
            decideNext(
                AuthSignal.ACCESS_EXPIRED_REFRESH_AVAILABLE
            )
        )
    }

    @Test
    fun revokedRefreshCredentialRequiresReauth() {
        assertEquals(
            AuthNext.NEEDS_REAUTH,
            decideNext(
                AuthSignal.REFRESH_CREDENTIAL_REVOKED
            )
        )
    }

    @Test
    fun offlineRefreshMustNotBeTreatedAsRevocation() {
        assertEquals(
            AuthNext.RETRY_LATER,
            decideNext(
                AuthSignal.REFRESH_NETWORK_UNAVAILABLE
            )
        )
    }

    @Test
    fun accountSwitchWithValidBSessionNeedsNoPrompt() {
        assertEquals(
            AuthNext.CONTINUE,
            decideNext(
                AuthSignal.SELECT_ACCOUNT_WITH_VALID_SESSION
            )
        )
    }

    @Test
    fun forbiddenWithoutStepUpIsNotAnotherLogin() {
        assertEquals(
            AuthNext.PERMISSION_DENIED,
            decideNext(
                AuthSignal.FORBIDDEN_NO_STEP_UP
            )
        )
    }

    @Test
    fun stepUpIsDifferentFromFullReauth() {
        assertEquals(
            AuthNext.STEP_UP,
            decideNext(AuthSignal.STEP_UP_CHALLENGE)
        )
    }
}
~~~

Đây là **unit test cho chính sách quyết định**, không kiểm API refresh, Room hoặc WorkManager. Không thể lấy sáu assertions rồi kết luận luồng đăng nhập/đồng bộ nhiều tài khoản đã an toàn.

### Kiểm thử đường chọn credential theo account

Một fake đơn giản giúp xác nhận Worker của A **không được mượn credential B**:

~~~kotlin
class FakeScopedCredentialLookup(
    private val available: Map<String, String>
) {
    fun findFor(workOwner: String): String? =
        available[workOwner]
}

fun shouldSendCommand(
    workOwner: String,
    outboxOwner: String,
    tokenOwner: String?
): Boolean =
    workOwner == outboxOwner &&
    workOwner == tokenOwner
~~~

Test:

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AccountBindingTest {
    @Test
    fun workerAWithTokenBMustNotSend() {
        assertFalse(
            shouldSendCommand(
                workOwner = "scope-A",
                outboxOwner = "scope-A",
                tokenOwner = "scope-B"
            )
        )
    }

    @Test
    fun workerAWithTokenAOnlyMaySendACommand() {
        assertTrue(
            shouldSendCommand(
                workOwner = "scope-A",
                outboxOwner = "scope-A",
                tokenOwner = "scope-A"
            )
        )
    }
}
~~~

**Đừng diễn giải `shouldSendCommand` thành authorization thực.** Backend vẫn phải xác thực token, kiểm principal và quyền truy cập note. App production cũng cần kiểm session state, thời điểm token, account registry, command ID/revision và chính sách đồng bộ trước HTTP.

## 20. Ma trận kiểm thử thời điểm xác thực lại

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | A access token vừa hết hạn, refresh A hợp lệ | Silent refresh A; không hiện login |
| T02 | A access còn hạn nhưng server thu hồi, trả 401 | Refresh A một lần theo contract, không vòng lặp |
| T03 | Hai request A cùng cần refresh | Single-flight; không dùng đồng thời refresh token đã rotation |
| T04 | A refresh thành công, nhận access token mới | Credential store cập nhật bền, request tiếp tục với A |
| T05 | Refresh A trả credential bị thu hồi | A chuyển NeedsReauth; không xóa dữ liệu Room |
| T06 | Refresh A timeout/503 | TemporarilyUnavailable/RetryLater; không logout A/B |
| T07 | Device hoàn toàn offline nhưng có cache A | Có thể xem theo policy local, không báo phiên đã bị thu hồi |
| T08 | A nhận 403 do thiếu quyền note | Permission denied; không tự mở login loop |
| T09 | Backend trả step-up challenge hợp lệ | UI hỏi step-up đúng A/action |
| T10 | UI đổi A→B, B credential còn hợp lệ | Không buộc login B; DAO B được chọn |
| T11 | UI đổi A→B, refresh B bị revoke | Hiện CTA xác thực B khi cần bảo vệ B |
| T12 | B chưa hoàn tất session nhưng A có cache | Không render ghi chú A trong màn B |
| T13 | B đăng nhập lại nhưng provider trả principal A | Không bind token A vào scope-B |
| T14 | Người dùng Hủy màn login B | Không mở lại liên tục; giữ trạng thái B rõ |
| T15 | Worker R1(A) chạy lúc UI đang B, A vẫn hợp lệ | Gửi đúng R1 bằng token A |
| T16 | Worker R1(A) chạy lúc UI B, A NeedsReauth | Không tự mở UI; persist pending/NEEDS_AUTH(A) |
| T17 | A reauth thành công | Resume chỉ outbox A, không ảnh hưởng B |
| T18 | A logout trong lúc refresh | Không ghi lại token sau logout; có generation check |
| T19 | A logout sau khi HTTP R1 đã được gửi | ACK có thể mất; reconcile idempotent khi được phép |
| T20 | Worker A chỉ thấy token B | Không gửi request |
| T21 | A/B có cùng noteId | DAO/ACK theo account scope, không lẫn |
| T22 | Request cũ 401 sau khi request khác đã refresh A | Dùng token A mới; không refresh lặp vô cớ |
| T23 | Retry POST sau lỗi auth/mạng | Giữ operationId và payload theo idempotency contract |
| T24 | Access token trong WorkManager Data | Test/lint phát hiện vi phạm, không được có |
| T25 | Access token xuất hiện trong toString/log | Không ghi token; dùng redaction và policy telemetry |
| T26 | Room/credential store I/O lỗi | Không suy sai thành refresh revoked hoặc signed out |
| T27 | Process kill/reboot rồi Worker chạy lại | Input scope cố định, account registry được đối chiếu |
| T28 | Restore app nhưng không có credential | Reauth đúng profile khi cần server; không tự đổi owner |
| T29 | Font scale lớn/TalkBack | CTA nêu rõ tài khoản, hủy được, có accessibility |
| T30 | Account bị xóa khỏi registry nhưng Work A còn | Dừng an toàn, không fallback sang B |
| T31 | WorkInfo báo SUCCEEDED, outbox A NEEDS_AUTH | UI không báo “Đã đồng bộ” |
| T32 | Local unlock thành công nhưng server credential đã revoke | Không coi local unlock là server reauth |

### Tách test theo lớp

- **Unit test:** hàm quyết định reauth, xử lý response typed, account scope checks, single-flight logic với fake clock/credential store.
- **Repository/Room instrumentation test:** outbox `NEEDS_AUTH` tồn tại qua lỗi/logout theo policy, chỉ resume đúng scope, ACK không lẫn A/B.
- **Retrofit/MockWebServer test:** 401 rồi refresh một lần, 403 không tự login, 503 retry, header dùng đúng token canary A chứ không phải B; không log request chứa credential thật.
- **WorkManager test:** enqueue A → UI switch B → Worker chạy A; token A revoked thì không mở Activity, công việc dừng hợp lệ và giữ outbox.
- **Compose UI test:** B NeedsReauth chỉ hiện CTA B; Hủy không bật lại; đổi account không lóe nội dung của scope trước; accessible text và focus order.
- **Thiết bị thật:** màn unlock/reauth sau resume, process death, app background, offline/captive portal, đồng hồ thiết bị lệch, nhiều tài khoản và token rotation.

**Một thử nghiệm “login trả 200” không chứng minh đúng thời điểm hỏi lại.** Cần kiểm cả những lần **không nên bật UI** (refresh thành công, HTTP 503, 403 thông thường, Worker đang chạy nền) và những lần **phải chặn tác vụ bảo vệ** (refresh revoke, step-up, chưa xác thực B).

## 21. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Token A hết hạn là lập tức mở màn đăng nhập | Làm gián đoạn dù refresh A còn hợp lệ | Thử silent refresh theo contract trước |
| Coi mất mạng như refresh credential bị revoke | Bắt đăng nhập lại khi người dùng không có mạng | Phân loại lỗi tạm, giữ session/outbox |
| Gặp HTTP 403 luôn mở login | Tạo vòng lặp khi lỗi thật là thiếu quyền | Xử lý authorization; step-up chỉ theo challenge |
| Mỗi request 401 gọi refresh riêng | Refresh token rotation bị race | Single-flight theo account/token version |
| Retry request 401 vô hạn | Tốn pin, gây lockout hoặc vòng lặp | Giới hạn retry, xác định kết quả cuối |
| Refresh A lỗi thì lấy token B | Gửi dữ liệu sai danh tính | Resolve chỉ theo scope A, dừng nếu A không hợp lệ |
| Worker đọc `currentAccount` lúc chạy | Work A bị biến thành work B khi UI switch | Gắn `scope-A` lúc enqueue |
| Đưa access token vào WorkData | Credential tồn tại dài, nguy cơ rò rỉ | Chỉ dùng scope key opaque |
| Lưu toàn bộ credential vào Compose state | Rò qua state/toString/debug | UI chỉ nhận trạng thái phiên không có token |
| Selected account lưu trong DataStore bị xem là chủ mọi outbox | A/B ghi chú và task trộn nhau | Outbox/DAO có owner cố định |
| Coi BiometricPrompt mở khóa local là OAuth login | Server chưa xác thực phiên | Phân biệt local unlock và server auth |
| Login provider trả account A nhưng app bind vào B | Chiếm sai profile, lộ dữ liệu | Kiểm principal từ backend khớp owner |
| Sau logout A, refresh muộn ghi lại token | A bị đăng nhập lại trái ý muốn | Mutex/generation fence/atomic store |
| Logout A gọi `cancelAllWork()` | Hủy cả work của B và tác vụ khác | Hủy/pause work A theo scope |
| Worker NeedsSignIn tự mở Activity | UI không phù hợp nền và lệch tài khoản đang mở | Persist NeedsReauth(A), đợi foreground |
| WorkInfo SUCCEEDED là đánh dấu note synced | Outbox có thể vẫn chờ auth/ACK | Dựa vào Room và receipt server |
| Token hết hạn là xóa ghi chú chưa sync | Mất dữ liệu người dùng | Giữ/chặn/xóa theo policy có xác nhận |
| Truy vấn note chỉ theo `noteId` | Trùng ID giữa A/B làm lộ dữ liệu | Query/ACK theo `(scope, noteId)` |
| UI chọn B nhưng vẫn render list A lúc chuyển | Lộ cache sai tài khoản trong một khung hình | State có owner scope và guard |
| Hủy login xong lại hiện ngay vì `LaunchedEffect` | Popup loop | CTA foreground hoặc one-shot event |
| Đổi schema Room và dùng destructive fallback | Có thể xóa outbox/session metadata | Migration có test toàn vẹn owner |
| Log token hoặc lỗi refresh raw | Lộ credential, URL hoặc định danh | Safe errors và redacted telemetry |
| Nhận một lần refresh thất bại do lỗi store là revoked | Đánh sai trạng thái auth | Phân loại storage error riêng |
| Step-up cho một action nhưng logout cả ứng dụng | Mất phiên UX không cần thiết | Challenge gắn action và đúng account |

### Những câu hỏi review nên hỏi nhóm phát triển

1. **“Tài khoản nào?”** có mặt rõ trong mỗi work item, API request, DAO query và auth event không?
2. **“Lỗi này chứng minh điều gì?”** — 401, 403, timeout, refresh revoked hay credential store error?
3. **“Đã thử đường không tương tác hợp lệ chưa?”** — silent refresh và token rotation có an toàn?
4. **“Ai được mở UI?”** — Activity/Compose foreground hay background Worker?
5. **“Nếu người dùng Hủy?”** — có thể quay lại, giữ dữ liệu, không vào vòng lặp?
6. **“Nếu mạng không bao giờ trở lại?”** — dữ liệu offline/outbox và privacy policy ra sao?
7. **“Nếu A logout lúc refresh/ACK đang chạy?”** — credential có thể bị khôi phục ngoài ý muốn không?
8. **“Trạng thái đã đồng bộ dựa trên gì?”** — server receipt + Room, hay chỉ WorkInfo?
9. **“Khi server trả sai principal?”** — app có chặn bind token chéo tài khoản không?
10. **“Khi chuẩn bị phát hành?”** — test đã bao phủ thiết bị thật, chuyển tài khoản, offline, reauth và migration chưa?

## 22. Bài thực hành: chọn chính xác thời điểm hiện xác thực lại

**Bối cảnh:** ứng dụng Study Notes lưu dữ liệu trong Room và có WorkManager đồng bộ theo account scope. Hai tài khoản:

| Thuộc tính | A | B |
| --- | --- | --- |
| Scope | `scope-A` | `scope-B` |
| Principal | `account-A` | `account-B` |
| Ghi chú cục bộ | `note-17` “Room và Flow” | `note-17` “Compose Material” |
| Outbox đầu bài | `R1(A)` còn chờ | Không có |
| Chính sách offline | Cho xem ghi chú đã lưu sau local unlock hợp lệ | Cho xem ghi chú đã lưu sau local unlock hợp lệ |
| Chính sách sync nền | A và B được phép nếu mỗi account có credential phù hợp | Tương tự |

**Timeline cơ sở — các sự kiện đã cho:**

| Thời điểm | Sự kiện |
| --- | --- |
| **09:00** | UI ở A; access token A còn hiệu lực; B chưa được chọn |
| **09:03** | Access token A hết hạn; refresh credential A **vẫn hợp lệ** |
| **09:04** | Một request của A cần server; silent refresh A **thành công**, access token A mới được lưu |
| **09:05** | Người dùng chuyển từ A sang B |
| **09:06** | Refresh credential B được xác nhận **đã bị thu hồi** theo hợp đồng server |
| **09:07** | UI B hiện CTA “Đăng nhập lại tài khoản này”; người dùng **chưa nhấn** |
| **09:08** | WorkManager chạy `R1(A)` với input `scope-A`; credential A còn hiệu lực, sync nền A được phép |
| **09:09** | Server xác nhận `R1(A)` bằng receipt hợp lệ; Room ACK cho A |
| **09:10** | Người dùng chọn nút đăng nhập lại B; backend trả verified principal `account-B` và phiên B mới hợp lệ |

Giả định tất cả các lệnh ghi Room/ACK trong timeline cơ sở thành công; không có thao tác sửa R2 xen giữa. Không có sự kiện logout trong ca cơ sở. Hai biến thể bên dưới là **độc lập**, không cộng gộp vào timeline này.

### Câu hỏi

1. **09:03:** Có nên mở login UI A ngay khi access token hết hạn không? Vì sao?
2. **09:04:** Refresh A thành công rồi thì request A có được tiếp tục không? Token nào được phép dùng?
3. **09:05–09:06:** B cần reauth nhưng A còn hợp lệ; màn phải yêu cầu đăng nhập lại **ai**?
4. Khi người dùng chưa nhấn CTA ở 09:07, Worker R1(A) có phải dừng chỉ vì UI đang B không?
5. **09:08:** Worker lấy account owner từ đâu? Có được đọc `selectedScope` rồi dùng token B không?
6. **09:09:** Receipt R1(A) tác động vào outbox/ghi chú của account nào? Màn B có được nhận nội dung A không?
7. **09:10:** Nếu credential chooser trả principal A thay vì B, hệ thống phải làm gì?
8. Nếu một callback login B trả về **khi UI đã đổi sang A**, có được tự hiển thị dữ liệu B trên màn A không?
9. Nếu server trả **403 vì A không có quyền sửa note**, có nên tự động bật reauth A như trường hợp refresh revoked không?
10. Nếu network timeout lúc refresh B, có được kết luận refresh token B đã bị revoke không?
11. Với chính sách offline ở trên, người dùng có thể xem ghi chú cache B sau local unlock khi không có mạng không? Có được tuyên bố phiên server B đã xác thực mới không?
12. Viết ít nhất năm test bao phủ silent refresh, revocation, account switch, Worker A khi UI B và cancellation của login UI.
13. Tại sao WorkManager `Result.success()` khi A bị NeedsReauth vẫn **không** có nghĩa R1 đã đồng bộ?
14. Nêu đường phục hồi khi app bị kill sau Room commit R1(A) nhưng trước `enqueueUniqueWork`.
15. Chỉ ra dữ liệu nào không được đưa vào WorkData, URL navigation, Logcat và crash telemetry.

### Tự đối chiếu: lời giải ca cơ sở

| Thời điểm | Account đang chọn | State A | State B | Cách xử lý đúng |
| --- | --- | --- | --- | --- |
| 09:00 | A | Authenticated | Chưa sử dụng | Hiển thị A theo scope A |
| 09:03 | A | Access expired, refresh được | Không đổi | **Silent refresh A**, chưa mở login |
| 09:04 | A | Authenticated sau refresh | Không đổi | Tiếp tục request A với token A mới |
| 09:05 | B | Còn hợp lệ | Đang xác minh B | Chỉ đọc UI dữ liệu B, không lóe A |
| 09:06 | B | Còn hợp lệ | NeedsReauth | Có thể đề nghị đăng nhập lại **B** |
| 09:07 | B | Còn hợp lệ | NeedsReauth | CTA B, chưa khởi chạy auth nếu chưa có action |
| 09:08 | B | Credential A dùng được | NeedsReauth | Worker A xử lý R1(A) bằng A |
| 09:09 | B | R1(A) được ACK | NeedsReauth | Chỉ Room/ACK của A thay đổi, B không bị lộ |
| 09:10 | B | Không đổi | Authenticated | Bind token với verified principal B, vào B |

**Giải thích cốt lõi:**

- Access token A hết hạn ở 09:03 **không đồng nghĩa cần nhập lại mật khẩu**. Refresh credential A còn tốt, nên lần cần server dùng silent refresh A.
- B bị thu hồi refresh credential là **vấn đề của B**, không làm A bị logout.
- Worker R1(A) thuộc A vì WorkData đã chốt scope-A lúc enqueue. B đang được chọn trên UI **không thay đổi owner**. Worker chỉ dùng credential A, chỉ đọc Room của A và chỉ ACK outbox A.
- Nếu khi đăng nhập lại B, backend trả principal A, **không gán credential A vào profile B**; yêu cầu chọn/đăng nhập đúng B hoặc xử lý account selection theo chính sách.
- HTTP 403 thông thường là authorization, không phải lệnh login lại. Timeout refresh là **kết quả tạm thời không xác định**, không phải bằng chứng token bị revoke.
- Local cache B có thể xem sau local unlock theo **giả định chính sách của bài**, nhưng điều đó **không chứng minh** phiên server B đang hoạt động.
- Nếu WorkManager kết thúc khi không thể sync do auth, Room vẫn phải giữ outbox/`NEEDS_AUTH`. Trạng thái synced chỉ đến sau receipt và local ACK.
- Không đưa Bearer token, refresh token, nội dung ghi chú, email, raw URI, nguyên request body hay dữ liệu bí mật vào WorkData/log/analytics.

### Biến thể độc lập A: B không bị thu hồi mà chỉ mất mạng

Giữ các dữ kiện khác nhưng **thay sự kiện 09:06** bằng:

~~~text
09:06  App đang refresh B thì mất Internet.
       Không có response chứng minh refresh bị thu hồi.
~~~

**Đáp án:** B chuyển `TemporarilyUnavailable/RetryLater`, **không tự chuyển NeedsReauth chỉ vì timeout**. Khi có mạng, thử lại đúng B; dữ liệu cache được phép xem theo local-unlock policy đã cho. Không lấy token A để thay cho B.

### Biến thể độc lập B: A logout khi refresh đang diễn ra

Biến thể này **khác cả tình huống cơ sở và biến thể A**:

~~~text
09:03  A bắt đầu silent refresh.
09:03+ Người học logout A.
09:04  Endpoint trả token A mới.
~~~

**Đáp án:** Coordinator/kho credential phải kiểm generation hoặc dùng cơ chế đồng bộ update/logout; token A mới **không được ghi phục hồi sau logout**. Worker của A không tiếp tục chạy dưới B. Nếu A còn ghi chú chưa sync, xử lý giữ/khóa/xóa theo policy và quyết định người dùng, không tự xóa hoặc đổi chủ.

### Biến thể độc lập C: thao tác cần xác thực tăng cường

Giữ A authenticated bình thường nhưng tại 09:11 người học chọn **xóa toàn bộ ghi chú server** và backend trả challenge có mã `STEP_UP_REQUIRED`.

**Đáp án:** Bắt đầu **step-up gắn đúng account và action xóa**, không tự logout hoặc bắt nhập lại mọi màn chỉ vì HTTP 403 thông thường. Nếu người dùng Hủy, **không thực hiện xóa**, nhưng những ghi chú/outbox khác vẫn tuân theo chính sách giữ dữ liệu.

## 23. Checklist review trước khi phát hành

| Hạng mục | Câu hỏi quyết định | Dấu hiệu đạt |
| --- | --- | --- |
| Access expiry | Có phân biệt hết hạn access với hết phiên? | Có |
| Silent refresh | Đã thử refresh hợp lệ trước interactive auth? | Có |
| Single-flight | Hai request A không rotate refresh token đồng thời? | Có |
| Refresh rotation | Token mới được lưu an toàn/atomically? | Có |
| 401 | Chỉ retry có kiểm soát và đúng account? | Có |
| 403 | Không gây login loop khi thiếu quyền? | Có |
| Temporary failure | Timeout/5xx không tự logout? | Có |
| Session scope | Mỗi tài khoản có state riêng? | Có |
| UI selection | Account switch không render lẫn ghi chú? | Có |
| Owner binding | Worker dùng scope lúc enqueue? | Có |
| Credential binding | Worker A không dùng credential B? | Có |
| Background reauth | Worker lưu NEEDS_AUTH, không mở UI? | Có |
| Account principal | Login result được đối chiếu đúng profile? | Có |
| Step-up | Phân biệt với reauth toàn phiên? | Có |
| Logout race | Refresh muộn không khôi phục phiên đã logout? | Có |
| Offline cache | Chính sách xem/khóa/xóa được nêu rõ? | Có |
| Outbox | Pending không mất khi session hết hạn? | Có |
| WorkInfo | Không nhầm Result.success với server ACK? | Có |
| Token privacy | Không chứa token trong WorkData, log hay UI state? | Có |
| Credential storage | Có threat model, rotation/revoke/backup policy? | Có |
| Room migration | Dữ liệu và owner account còn nguyên? | Có |
| Accessibility | CTA reauth rõ account, hỗ trợ TalkBack/Hủy? | Có |
| Tests | Có fake clock, 401/403, logout race và A→B? | Có |
| Release | Kiểm thử nhiều API, thiết bị, mạng và process death? | Có |

## 24. Tài liệu tham khảo và tổng kết

- [Android Developers — App architecture: UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và ranh giới giao diện.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): Repository, data source và trạng thái dữ liệu.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn đọc cục bộ, đồng bộ khi mất mạng và outbox.
- [Android Developers — Credential Manager](https://developer.android.com/identity/sign-in/credential-manager): đăng nhập tương tác, passkeys và trải nghiệm credential.
- [Android Developers — Sign-in with passkeys](https://developer.android.com/identity/passkeys): cách tích hợp xác thực dựa trên passkey với server.
- [Android Developers — Authenticate users](https://developer.android.com/identity): hướng dẫn danh tính và đăng nhập.
- [Android Developers — Biometric authentication](https://developer.android.com/identity/sign-in/biometric-auth): local user verification và các giới hạn của BiometricPrompt.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững và retry.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu và outbox cục bộ.
- [Android Developers — Preferences DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu lựa chọn giao diện nhỏ bằng Flow.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): quyền riêng tư, bảo vệ credential và dữ liệu.
- [OAuth 2.0 for Native Apps — RFC 8252](https://www.rfc-editor.org/rfc/rfc8252): browser-based authorization và PKCE cho native apps.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): các thực hành bảo mật OAuth hiện đại.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): mô hình xác thực và danh tính của OIDC.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/): vòng đời HTTP request và xử lý lỗi truyền tải.

**Tổng kết:** Hãy **yêu cầu xác thực lại chỉ khi không còn phiên hợp lệ có thể duy trì an toàn bằng con đường không tương tác, hoặc khi một hành động cần step-up theo chính sách**. Access token hết hạn thường nên thử **silent refresh đúng tài khoản**; lỗi mạng không phải thu hồi phiên; 403 thông thường không đồng nghĩa phải đăng nhập lại. Khi người dùng chuyển từ **A sang B**, kiểm phiên **B** và chỉ hiển thị xác thực lại cho **B** nếu cần. WorkManager đã được giao cho **A** phải giữ owner A, không đọc selected account B hay mượn token B; nếu A không thể xác thực, giữ outbox và chờ UI A xử lý. Nhờ phân tách **Room/Repository, CredentialStore, WorkManager và ViewModel/Compose** theo scope rõ ràng, ứng dụng giữ được ghi chú ngoại tuyến, tránh popup đăng nhập gây phiền và không trộn dữ liệu giữa các tài khoản.









