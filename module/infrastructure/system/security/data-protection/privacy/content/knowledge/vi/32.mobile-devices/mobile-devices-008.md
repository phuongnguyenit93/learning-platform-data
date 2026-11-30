# Xóa dữ liệu khi đăng xuất

> **Chương:** Ứng dụng di động và thiết bị  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đăng xuất**, **thu hồi phiên**, **xóa dữ liệu trên thiết bị** và **yêu cầu xóa dữ liệu cá nhân khỏi hệ thống**.
2. Kiểm kê dữ liệu thuộc một tài khoản trong ứng dụng di động: token, cơ sở dữ liệu, file, cache, hình ảnh, WebView, notification và dữ liệu do SDK khác tạo.
3. Thiết kế luồng đăng xuất an toàn cho cả **online, offline, nhiều tài khoản** và trường hợp ứng dụng đang có yêu cầu mạng hoặc tác vụ nền.
4. Thực hiện xóa dữ liệu đúng **phạm vi tài khoản** trên Android/iOS, giảm khả năng phục hồi dữ liệu sau đăng xuất.
5. Xử lý những giới hạn của backup, đồng bộ đám mây, khóa mã hóa và dữ liệu đã gửi tới bên thứ ba.
6. Viết tiêu chí kiểm thử chứng minh người dùng trước không còn dữ liệu trong ứng dụng sau khi đăng xuất hoặc chuyển tài khoản.

## 2. Hiểu đúng ý nghĩa của đăng xuất

Đăng xuất (*logout/sign-out*) là hành động **kết thúc quyền sử dụng một phiên trong ứng dụng**. Với thiết bị có thể được chia sẻ, bị thất lạc hoặc chuyển chủ, đăng xuất còn cần khiến dữ liệu cá nhân thuộc phiên cũ **không tiếp tục hiển thị hoặc truy cập được qua ứng dụng**.

Cần phân biệt bốn thao tác:

| Thao tác | Mục tiêu | Có xóa toàn bộ dữ liệu người dùng ở máy chủ không? |
|---|---|---|
| **Đăng xuất cục bộ** | Ngừng sử dụng tài khoản trên thiết bị; xóa hoặc vô hiệu dữ liệu phiên và bản sao cục bộ | Không |
| **Thu hồi phiên/token** | Máy chủ từ chối refresh token, session ID hoặc credential bị thu hồi theo chính sách | Không; chủ yếu thay đổi quyền xác thực |
| **Xóa dữ liệu cá nhân trên thiết bị** | Loại bỏ cache, database, file, khóa, thông báo và bản sao gắn với tài khoản | Không tự động |
| **Xóa tài khoản / thực hiện quyền xóa dữ liệu** | Xử lý dữ liệu trên backend, bên xử lý và các bản sao theo căn cứ, ngoại lệ và pháp luật áp dụng | Có thể bao gồm xóa, hạn chế hoặc giữ phần có căn cứ; cần quy trình riêng |

**Một lỗi thiết kế thường gặp:** chỉ xóa màn hình hoặc chuyển về trang đăng nhập rồi gọi đó là logout. Token vẫn còn trong `Keychain`, `SharedPreferences` hoặc cơ sở dữ liệu; cache vẫn có danh sách giao dịch và ảnh nhạy cảm; tác vụ nền có thể tiếp tục tải dữ liệu hoặc hiển thị push.

**Một nhầm lẫn khác:** “Đăng xuất” đồng nghĩa “xóa tài khoản”. Đây là hai chức năng có ý nghĩa khác nhau và phải được giải thích minh bạch trong giao diện, chính sách lưu giữ và hướng dẫn quyền chủ thể dữ liệu.

### 2.1. Ví dụ thực tế

Người A đăng nhập ứng dụng ngân hàng thử nghiệm trên một máy tính bảng dùng chung. Sau khi bấm Đăng xuất, ứng dụng trở về trang đăng nhập. Người B mở lại ứng dụng hoặc trình xem tệp cục bộ và thấy ảnh chứng từ, lịch sử giao dịch, thông báo cũ hoặc dữ liệu gợi ý tìm kiếm của A.

Mặc dù giao diện không còn đăng nhập, việc xử lý dữ liệu khi đăng xuất **chưa hoàn tất**. Yêu cầu của bài này là đánh giá dữ liệu qua **mọi nơi lưu và mọi luồng thực thi**, không chỉ trạng thái của một màn hình.

## 3. Mô hình đe dọa và phạm vi bảo vệ

Trước khi chọn API xóa, hãy xác định điều kiện cần bảo vệ:

- **Người dùng kế tiếp cùng thiết bị:** không thấy dữ liệu tài khoản trước qua UI, cache, lịch sử màn hình, file đã tải hoặc thông báo.
- **Ứng dụng bị đóng hoặc mất mạng khi logout:** sau khi khởi động lại, hệ thống không tự vào lại phiên cũ chỉ vì trạng thái chưa đồng bộ.
- **Yêu cầu mạng đến muộn:** response, callback và tác vụ nền thuộc phiên trước không ghi lại dữ liệu sau khi đã xóa.
- **Thiết bị bị mất hoặc người không có quyền truy cập:** giảm nguy cơ dùng lại token và đọc dữ liệu được lưu ở vùng ứng dụng.
- **Ứng dụng có nhiều tài khoản:** đăng xuất A không làm lộ A cho B, đồng thời không xóa dữ liệu hợp lệ của B nếu sản phẩm hỗ trợ nhiều tài khoản.
- **Dữ liệu đã tới backend và đối tác:** ứng dụng cần giới hạn kết nối và xử lý quyền của người dùng theo quy trình; xóa trên thiết bị không làm biến mất dữ liệu phía server.

Phạm vi an toàn còn tùy khả năng truy cập của đối tượng: người dùng thường, người có quyền hệ điều hành, thiết bị đã root/jailbreak, bản sao lưu hoặc công cụ phân tích pháp chứng. **Không cam kết xóa vật lý tuyệt đối khỏi mọi chip nhớ** nếu không có cơ chế và bằng chứng phù hợp. Mục tiêu thực tế là **loại bỏ dữ liệu qua API hệ thống được hỗ trợ, hủy khóa mã hóa khi thích hợp, thu hồi truy cập và kiểm soát bản sao**.

## 4. Kiểm kê dữ liệu thuộc một tài khoản

Dữ liệu có thể nằm ở nhiều lớp; xóa token là chưa đủ. Bảng sau giúp xác định nơi lưu và chủ chịu trách nhiệm.

| Nơi lưu / kênh | Ví dụ dữ liệu | Cần làm gì khi đăng xuất? |
|---|---|---|
| Bộ nhớ ứng dụng (in-memory state) | Profile, đơn hàng, tìm kiếm gần đây, nội dung form | Xóa state và tham chiếu; chuyển UI tới trạng thái chưa xác thực |
| Vùng lưu thông tin xác thực | Access/refresh token, session ID, khóa bí mật, credential của SDK | Thu hồi phía server khi có thể; xóa đúng mục trong Android Keystore/Keychain hoặc kho tương ứng |
| Cấu hình cục bộ | `SharedPreferences`, Jetpack DataStore, `UserDefaults` | Xóa khóa gắn với tài khoản; giữ tùy chọn chung không nhạy cảm nếu thích hợp |
| Cơ sở dữ liệu | Room/SQLite, Core Data, SwiftData, Realm | Xóa các hàng thuộc tài khoản hoặc database riêng cho tài khoản; xử lý WAL/shm, bản sao và khóa |
| File riêng của ứng dụng | PDF, ảnh, video, file tạm, tài liệu tải xuống | Xóa theo namespace/account và kiểm tra file tạm/bản xuất |
| Cache | Ảnh, HTTP cache, thumbnail, offline pages, search cache | Xóa cache gắn với tài khoản; không để dữ liệu A hiển thị với B |
| WebView/embedded browser | Cookie, localStorage, IndexedDB, website data | Xóa session và dữ liệu site liên quan theo phạm vi; tính đến SSO và các origin khác |
| Công việc nền | Upload/download, đồng bộ, retry queue, background fetch | Hủy hoặc ngăn tác vụ tiếp tục dùng credential; chặn ghi lại dữ liệu sau logout |
| Thông báo | Nội dung push, local notification, badge, màn hình khóa | Hủy thông báo liên quan, làm sạch nội dung cũ và cập nhật ánh xạ push trên server |
| Dịch vụ/SDK bên thứ ba | Analytics ID, crash breadcrumbs, hỗ trợ khách hàng, chat, map | Gọi logout/reset nếu SDK hỗ trợ; tránh định danh cũ gắn với tài khoản mới |
| Bộ nhớ nằm ngoài vùng riêng ứng dụng | File chia sẻ, Downloads, media gallery, share sheet | Xác định quyền kiểm soát thật; dọn file do ứng dụng tạo trong phạm vi được cấp và giải thích giới hạn |
| Backup/sync | Cloud backup, backup hệ điều hành, bản sao do SDK tạo | Áp dụng quy tắc loại khỏi backup, mã hóa và xử lý restore khi có trạng thái logout |

**Quan trọng:** không có API “xóa sạch mọi dữ liệu của tài khoản A” dùng chung cho tất cả SDK và hệ điều hành. Phải quản lý **inventory dữ liệu** theo nền tảng, phiên bản ứng dụng và các tích hợp đang hoạt động.

### 4.1. Nhãn sở hữu và phạm vi xóa

Mỗi nhóm dữ liệu nên được phân loại:

- **`account-scoped`:** chỉ thuộc tài khoản hiện tại; xóa hoặc không cho đọc sau logout tài khoản đó.
- **`session-scoped`:** chỉ thuộc lần đăng nhập, ví dụ token, khóa tạm và trạng thái form; hủy khi phiên kết thúc.
- **`device-scoped`:** cấu hình giao diện không nhận dạng người dùng hoặc đăng ký thiết bị; chỉ giữ khi không làm lộ tài khoản.
- **`shared-but-sensitive`:** cache hoặc SDK có thể chứa dữ liệu nhiều tài khoản; cần xóa theo tài khoản hoặc thiết kế tách vùng từ đầu.
- **`server-retained`:** dữ liệu đã gửi lên backend có vòng đời và căn cứ riêng; không nằm trong hiệu lực của một lệnh xóa file local.

Một khóa tên `last_opened_profile` có thể nhìn giống device preference nhưng thật ra chứa ID và tên người dùng. **Phân loại theo nội dung và khả năng liên kết**, không theo tên khóa.

## 5. Thiết kế nguyên tắc cốt lõi cho logout

1. **Chặn truy cập ngay:** khi người dùng yêu cầu logout, chuyển trạng thái xác thực sang `logging_out` hoặc `signed_out` để UI không hiển thị dữ liệu mới.
2. **Ngắt đường tạo dữ liệu mới:** hủy hoặc cô lập request, stream, subscription và task nền của phiên cũ.
3. **Thu hồi quyền phía server:** gọi endpoint thu hồi phiên/refresh token khi có kết nối và thiết kế hỗ trợ.
4. **Xóa local theo phạm vi:** token, khóa, database, file, cache, WebView, notification và state thuộc tài khoản.
5. **Ngăn phục hồi ngoài ý muốn:** khi request cũ hoàn tất, không được ghi lại dữ liệu; khi app khởi động, không tự phục hồi tài khoản đã logout.
6. **Ghi nhận lỗi phù hợp:** nếu không thể thu hồi phiên phía server do offline, vẫn khóa và xóa dữ liệu local; thông báo chính xác về giới hạn thay vì tuyên bố đã thu hồi ở mọi thiết bị.
7. **Kiểm tra đường đi khác:** đổi tài khoản, phiên hết hạn, remote logout, vô hiệu tài khoản hoặc rút quyền cũng phải dùng cơ chế dọn dữ liệu tương đương.

### 5.1. Luồng tham khảo

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Ứng dụng/UI
    participant Session as Session Coordinator
    participant API as Backend Auth
    participant Local as Local Data Stores
    participant BG as Background Workers / SDK
    User->>UI: Nhấn Đăng xuất
    UI->>Session: logout(accountId)
    Session->>Session: Đánh dấu phiên cũ không còn hợp lệ
    Session->>UI: Xóa dữ liệu hiển thị, khóa màn hình riêng tư
    Session->>BG: Hủy/cô lập tác vụ và subscription
    Session->>API: Thu hồi phiên/token nếu có kết nối
    alt Server xác nhận
        API-->>Session: Phiên đã vô hiệu
    else Offline / lỗi mạng
        API--xSession: Chưa có xác nhận thu hồi
        Note over Session: Bảo đảm logout local, xử lý trạng thái server riêng
    end
    Session->>Local: Xóa credential, DB/cache/file/WebView liên quan
    Session->>BG: Reset định danh SDK, notification và mapping
    Session->>UI: Trạng thái chưa đăng nhập
```

**Thứ tự trong thực tế có thể khác.** Ví dụ sản phẩm cần gọi revoke khi token còn tồn tại, nhưng quá trình gọi mạng không được khiến UI tiếp tục đọc dữ liệu trong lúc đợi. Nếu network lỗi, phải hoàn thành **logout cục bộ** và quản lý rủi ro token server theo cơ chế hỗ trợ. Không giữ credential vô thời hạn để “thử lại lần sau”.

### 5.2. Invariant cần bảo đảm

Một bộ invariant tốt để kiểm thử:

- Sau thời điểm logout được chấp nhận, màn hình riêng tư **không hiển thị** dữ liệu của phiên trước.
- Mọi tác vụ của **generation/epoch phiên cũ** không còn quyền ghi vào vùng dữ liệu của tài khoản đang hoạt động.
- Sau khi dọn xong, không còn credential hợp lệ của tài khoản trong các kho local mà ứng dụng quản lý.
- Khi khởi động lại, app không tự đăng nhập bằng credential cũ.
- Khi đăng nhập tài khoản B, cache, ảnh, push và analytics identity của A không xuất hiện trong B.
- Endpoint server từ chối credential đã thu hồi khi thu hồi thành công.
- Lỗi xóa dữ liệu được phát hiện và xử lý có kiểm soát; ứng dụng không âm thầm báo “xong” khi vẫn giữ dữ liệu nhạy cảm.

## 6. Đăng xuất không chỉ là xóa access token

### 6.1. Access token, refresh token và session server

**Access token** thường có thời hạn ngắn và dùng để gọi API. **Refresh token** hoặc session có thể cấp token mới. Chỉ xóa access token trên thiết bị nhưng giữ refresh token thì ứng dụng vẫn có thể đăng nhập lại không mong muốn.

Cần xác định:

- Token nào nằm trong bộ nhớ và kho bền vững.
- Token được sao chép trong HTTP client/interceptor, WebView, nền tảng thông báo hoặc SDK không.
- Server có endpoint thu hồi refresh token/session không; token đã cấp có bị từ chối ngay hay chỉ hết hạn tự nhiên.
- Cách xử lý **nhiều phiên trên nhiều thiết bị**: logout trên thiết bị này hay “logout tất cả thiết bị” là hai phạm vi khác nhau.
- Phiên liên kết SSO/OIDC có cơ chế đăng xuất của nhà cung cấp danh tính riêng hay không.

Ví dụ API minh họa:

```http
POST /v1/sessions/revoke
Authorization: Bearer <session-revocation-credential>
Content-Type: application/json

{
  "sessionId": "session_example_42",
  "reason": "user_logout"
}
```

Response thành công có thể chỉ cho biết **phiên được yêu cầu đã bị thu hồi**. Không nên ghi access token, refresh token hoặc credential trong log ứng dụng và log gateway.

**Không kết luận “logout toàn cầu”** nếu endpoint chỉ thu hồi đúng một session. Với bearer access token tự chứa, thiết kế cần cân nhắc thời hạn ngắn, kiểm tra trạng thái thu hồi khi cần và chính sách chấp nhận token phía server.

### 6.2. Biến thể: logout khi offline

Trong môi trường không có mạng, ứng dụng nên:

1. Ngay lập tức đóng quyền truy cập nội dung tài khoản trong UI và chặn hoạt động của phiên cũ.
2. Dừng worker/queue có khả năng dùng lại credential.
3. Xóa thông tin xác thực và dữ liệu local theo chính sách an toàn.
4. Không hiển thị xác nhận **“đã thu hồi phiên trên máy chủ”** khi chưa có phản hồi.
5. Dựa vào thời hạn token ngắn, khả năng revocation phía backend và quy trình ứng phó phù hợp để giới hạn rủi ro phần credential đã cấp.

Nếu thiết kế yêu cầu thử thu hồi sau khi có mạng, phải cân nhắc **làm sao thử lại mà không giữ bí mật có thể dùng để đăng nhập**. Có thể dùng một tác vụ thu hồi giới hạn bởi backend và dữ liệu tham chiếu phi bí mật đã được thiết kế riêng, nếu backend cho phép; không mặc định lưu refresh token trong queue chờ mạng sau khi người dùng logout.

## 7. Rủi ro bất đồng bộ: dữ liệu bị ghi trở lại sau khi xóa

Đây là một trong những lỗi khó thấy nhất:

1. Tại `t0`, ứng dụng bắt đầu `GET /me/orders`.
2. Tại `t1`, người dùng nhấn Đăng xuất; database và cache được xóa.
3. Tại `t2`, response cũ trả về.
4. Callback của request lưu lại đơn hàng vào database hoặc UI vì không kiểm tra phiên.

**Kết quả:** dữ liệu đã xóa lại xuất hiện; nếu người B đăng nhập ngay sau đó, B có thể thấy dữ liệu A.

### 7.1. Giải pháp: session generation và kho tách theo tài khoản

Mỗi phiên hoạt động có một **generation ID** hoặc số phiên nội bộ. Tác vụ phải mang generation này; trước khi cập nhật UI hay database, kiểm tra nó vẫn là phiên hiện hành.

```text
onLogin(account):
    currentGeneration = newRandomGeneration()
    currentAccount = account

fetchOrders():
    capturedAccount = currentAccount
    capturedGeneration = currentGeneration
    result = await api.fetchOrders(capturedAccount)

    if currentAccount != capturedAccount:
        return  // Có thể đã chuyển tài khoản
    if currentGeneration != capturedGeneration:
        return  // Kết quả thuộc phiên cũ

    accountScopedStore(capturedAccount).save(result)

logout():
    currentGeneration = newRandomGeneration()
    currentAccount = null
    cancelAccountScopedTasks()
    purgePreviousAccountData()
```

Đoạn trên là **pseudocode về nguyên tắc**. Trong triển khai thực tế, thao tác kiểm tra phiên và ghi dữ liệu cần phối hợp an toàn trước cạnh tranh (*race*) — ví dụ dùng một session coordinator tuần tự, transaction phù hợp hoặc guard được kiểm tra tại đúng điểm commit. Chỉ kiểm tra một lần rồi chờ thêm một lệnh `await` trước khi ghi vẫn có thể bị race.

**Không dựa duy nhất vào hủy request.** Cancellation có thể đến sau khi response đã được xử lý, SDK có callback riêng hoặc worker đang ghi file. Kết hợp cancellation với generation guard và dữ liệu được phân vùng theo tài khoản.

### 7.2. Tác vụ nền và hàng đợi offline

Các nguồn cần rà soát:

- Android WorkManager/Foreground Service, periodic work, download manager, coroutine còn chạy.
- iOS BackgroundTasks, background URLSession, operation queue, Combine/async tasks còn tồn tại.
- Push callback, socket, SSE, WebSocket và database observer.
- Retry queue, upload ảnh, lịch đồng bộ, cache prefetch, tác vụ gửi analytics hoặc crash breadcrumbs.

Khi logout, **hủy đúng tác vụ của tài khoản** và chặn những callback đến muộn. Nếu một ứng dụng cho phép nhiều tài khoản, `cancelAllWork()` hoặc xóa cache toàn bộ ứng dụng có thể làm gián đoạn người dùng khác; ưu tiên **tên công việc và storage namespace theo account**.

## 8. Android: các nơi lưu và thao tác cần có

Android cung cấp nhiều lựa chọn lưu dữ liệu. Tên API bên dưới chỉ có tính định hướng; thiết kế thực tế phải xét phiên bản Android, thư viện và quyền của ứng dụng.

### 8.1. Bảng xử lý trên Android

| Thành phần | Ví dụ | Hướng xử lý |
|---|---|---|
| In-memory state / ViewModel | Thông tin profile trong `StateFlow`, ViewModel, singleton | Đặt trạng thái đã logout, hủy account scope, xóa state và tham chiếu |
| SharedPreferences / DataStore | Email đã dùng, metadata phiên, cài đặt của tài khoản | Xóa khóa theo tài khoản; giữ cài đặt chung nếu không nhạy cảm |
| Keystore / kho credential | Khóa mã hóa, secret được bảo vệ bởi khóa hệ thống | Xóa alias/entry đúng và material được mã hóa gắn với tài khoản; không xóa khóa toàn ứng dụng nếu còn user khác |
| Room/SQLite | Bản ghi offline, lịch sử tìm kiếm, giao dịch | Xóa hàng theo account hoặc database riêng; xử lý kết nối, WAL, file tạm |
| App-private files / cache | Ảnh hồ sơ, attachment, bản nháp | Xóa các file thuộc account, bao gồm thư mục tạm đã kiểm kê |
| WebView / CookieManager | Phiên web, localStorage trong trang nhúng | Xóa cookie và storage liên quan có kiểm soát; lưu ý cookie có thể dùng chung giữa các WebView |
| WorkManager | Đồng bộ nền, retry upload | Hủy công việc theo tag/unique work của tài khoản, kiểm tra trạng thái khi worker chạy |
| NotificationManager | Nội dung thông báo cũ trên thiết bị | Hủy thông báo liên quan tới tài khoản; dùng ID/tag để không ảnh hưởng tài khoản khác |
| External/shared storage | File do ứng dụng xuất sang Downloads/media | Dọn trong phạm vi quyền được cấp; không mặc định có quyền xóa file người dùng đã lưu/chia sẻ |
| Auto Backup / device transfer | Bản sao app data do hệ điều hành khôi phục | Loại dữ liệu nhạy cảm phù hợp khỏi backup, xem xét cấu hình backup/restore và phiên đăng nhập |

### 8.2. Ví dụ Kotlin: dọn vùng dữ liệu tài khoản

Ví dụ minh họa một **hàm dọn local**. Các hàm `cancelAccountWork`, `deleteAccountCredentials` và `closeAndDeleteAccountDatabase` là API do ứng dụng tự triển khai, cần đặt trong kiến trúc quản lý phiên của sản phẩm.

```kotlin
suspend fun clearAccountData(
    accountId: String,
    work: AccountWorkManager,
    credentials: AccountCredentialStore,
    database: AccountDatabaseManager,
    files: AccountFileStore,
    notifications: AccountNotificationStore,
) {
    // Coordinator cần đánh dấu account này đã logout
    // trước khi gọi hàm để chặn request đến muộn.
    work.cancelAccountWork(accountId)

    // Đóng database và ngăn writer cũ trước khi xóa.
    database.closeAndDeleteAccountDatabase(accountId)

    // Chỉ xóa file/cache nằm trong namespace của account.
    files.deleteAccountFilesAndCache(accountId)

    // Xóa credential/khóa sau khi đã dùng chúng cho thao tác cần thiết.
    credentials.deleteAccountCredentials(accountId)

    notifications.cancelForAccount(accountId)
}
```

**Đây là mẫu điều phối, không phải code có thể chạy độc lập:** các interface trong chữ ký là thành phần ứng dụng phải định nghĩa. Hàm gọi cần xử lý lỗi từng bước và kiểm tra hậu điều kiện; nếu một bước thất bại, không được khôi phục trạng thái đã đăng nhập hoặc bỏ qua dữ liệu còn sót.

**Lưu ý với SharedPreferences:** `edit().clear()` chỉ phù hợp nếu file preferences đó dành riêng cho tài khoản cần xóa. Nếu dùng chung, hãy xóa đúng key/namespace. Với DataStore, cập nhật dữ liệu theo transaction và bảo đảm worker khác không tái ghi dữ liệu.

**Lưu ý với database:** không xóa file SQLite khi kết nối/coroutine vẫn đang ghi; nên đóng các kết nối đúng cách và dùng cơ chế được thư viện hỗ trợ. Nếu dữ liệu nhiều tài khoản nằm trong một database, không xóa toàn bộ database khi chỉ logout một tài khoản.

### 8.3. Backup và restore trên Android

Ứng dụng có thể được hệ điều hành sao lưu/khôi phục theo cấu hình và điều kiện của thiết bị. Nếu lưu token hoặc cơ sở dữ liệu nhạy cảm trong vùng được đưa vào backup, dữ liệu có thể quay lại khi app được cài lại hoặc đổi thiết bị.

Cần:

- Rà soát cấu hình **backup/data extraction rules** theo các phiên bản Android được hỗ trợ.
- Không sao lưu credential có thể tái sử dụng hoặc dữ liệu phiên nhạy cảm chỉ vì nằm trong `SharedPreferences` hay thư mục database mặc định.
- Xác minh rằng cơ chế mã hóa và khóa còn hợp lệ sau restore; không dựa vào khả năng khôi phục khóa tùy tiện.
- Khi khởi chạy sau restore, kiểm tra trạng thái phiên phía server và **không tự mở dữ liệu nhạy cảm** nếu chưa xác thực lại.
- Thử kịch bản logout rồi backup/restore và restore một bản backup được tạo **trước logout**: dữ liệu không được tái sử dụng trái phép sau restore.

**Không chỉ dựa vào việc xóa file trên thiết bị gốc**; bản backup cũ có thể còn tồn tại theo chính sách nền tảng.

## 9. iOS/iPadOS: Keychain, UserDefaults, file và WebKit

### 9.1. Những thành phần cần rà soát

| Thành phần | Dữ liệu có thể nằm trong đó | Hướng xử lý |
|---|---|---|
| Keychain | Refresh token, credential, khóa đối xứng/khóa dùng chung | Xóa đúng item theo service/account/access group khi logout |
| UserDefaults | Cài đặt, account ID gần đây, state phiên | Xóa khóa gắn với tài khoản; tránh để token ở đây |
| Core Data / SwiftData / SQLite | Nội dung offline, hàng đã đồng bộ, profile | Xóa record/store theo tài khoản, xử lý context và cache |
| Documents / Library / Caches / tmp | File download, thumbnail, dữ liệu tạm | Xóa bản thuộc tài khoản, kiểm tra file đã export |
| URLCache / custom image cache | Response được cache, hình ảnh hoặc payload | Xóa cache riêng thuộc account hoặc thiết kế chia vùng |
| WKWebView / WKWebsiteDataStore | Cookie, LocalStorage, IndexedDB của trang nhúng | Xóa website data tương ứng; phân biệt kho persistent và nonpersistent |
| Background URLSession / BGTaskScheduler | Download/upload và tác vụ nền | Cancel/disable theo phiên, chặn callback đến muộn |
| UserNotifications | Nội dung thông báo cũ, badge | Hủy delivered/pending notifications liên quan tới tài khoản |
| Shared containers / App Groups | Dữ liệu chia sẻ với widget/extension | Dọn dữ liệu và khóa chung theo đúng phạm vi, đồng bộ extension |
| Backup/restore | Bản app data và một số item theo đặc tính hệ thống | Đánh giá chính sách, mã hóa, khả năng restore và trạng thái đăng nhập |

**Đặc biệt với Keychain:** item Keychain có thể có vòng đời khác file sandbox của ứng dụng; không nên dựa vào “gỡ ứng dụng rồi cài lại sẽ luôn xóa token”. Ứng dụng phải chủ động xóa đúng mục khi logout, và xử lý tình huống khôi phục/cài lại theo thiết kế bảo mật.

### 9.2. Swift: xóa Keychain item theo phạm vi

Mẫu Swift sử dụng `Security.framework`, minh họa xóa một item `kSecClassGenericPassword` gắn với service và account được biết trước:

```swift
import Security

func deleteRefreshToken(accountKey: String) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.example.app.refresh-token",
        kSecAttrAccount as String: accountKey
    ]

    let status = SecItemDelete(query as CFDictionary)
    if status != errSecSuccess && status != errSecItemNotFound {
        throw NSError(
            domain: NSOSStatusErrorDomain,
            code: Int(status),
            userInfo: nil
        )
    }
}
```

**Giới hạn:** chỉ xóa item khớp query, không tự xóa access token trong memory, credential SDK khác, file được mã hóa bằng khóa khác hoặc session trên server. Sản phẩm cần kiểm tra **Keychain access group** nếu ứng dụng và extension chia sẻ credential. Không xóa toàn bộ Keychain nếu ứng dụng hỗ trợ nhiều tài khoản hoặc nhiều mục đích sử dụng.

### 9.3. Dữ liệu WebView trên iOS

`WKWebView` có thể lưu cookie và dữ liệu website độc lập với kho Keychain của ứng dụng. Một ứng dụng kết hợp native login và website đăng nhập có thể phải logout **cả hai ngữ cảnh**.

Khi dọn `WKWebsiteDataStore`, hãy xác định:

- Origin nào là trang đăng nhập hoặc dữ liệu tài khoản.
- Cookie nào là phiên và cookie nào phục vụ chức năng khác.
- Store đang persistent hay nonpersistent.
- WebView/extension nào dùng chung store.
- Việc xóa toàn bộ website data có làm hỏng phiên của tài khoản khác hay chức năng hợp lệ không.

**SSO:** đăng xuất ở app không mặc nhiên đăng xuất khỏi phiên trình duyệt hệ thống hoặc nhà cung cấp định danh ngoài. Nếu sản phẩm yêu cầu end-session liên kết, cần thực hiện luồng hỗ trợ của nhà cung cấp theo thiết kế và mô tả đúng phạm vi logout cho người dùng.

## 10. Ảnh, tài liệu, thông báo và dữ liệu không nằm trong database chính

### 10.1. Ảnh và file tải về

Dữ liệu nhạy cảm có thể xuất hiện ở:

- Ảnh hồ sơ và thumbnail được tải và cache bởi thư viện UI.
- Hóa đơn PDF, ảnh chụp giấy tờ hoặc file đính kèm đã tải.
- Bản nháp chờ upload và file chuyển đổi/thu nhỏ ảnh trong thư mục tạm.
- File chia sẻ qua ứng dụng khác hoặc người dùng lưu vào Downloads/Photos.
- File mà SDK hoặc WebView lưu trong vùng riêng của mình.

**Thiết kế tốt:** namespace file theo account, ví dụ `private/account-A/documents/` thay vì `private/recent/`; dùng API lưu trữ an toàn, mã hóa khi phù hợp và TTL rõ ràng. Dọn đúng namespace khi logout, tránh xóa mất dữ liệu của tài khoản B.

Nếu người dùng đã chủ động chia sẻ file sang ứng dụng khác hoặc thư mục do họ quản lý, app thường **không có quyền bảo đảm thu hồi mọi bản sao**. Cần truyền thông rõ ràng và tránh tuyên bố “mọi dữ liệu đã bị xóa khỏi thiết bị” khi chưa chứng minh được phạm vi đó.

### 10.2. Notification và push token

Token push như APNs/FCM thường xác định **đích nhận thông báo của ứng dụng/thiết bị**, không phải credential đăng nhập người dùng. Cần phân biệt:

1. **Thông báo đã hiển thị:** xóa/hủy những notification chứa thông tin của tài khoản logout.
2. **Đăng ký phía server:** gỡ liên kết giữa tài khoản A và đích push của thiết bị, tránh đẩy dữ liệu của A cho thiết bị đã logout.
3. **Lệnh gửi đang chờ:** quản lý sự kiện push đã queue, độ trễ và phản hồi; chỉ hủy local notification không chặn được mọi push từ server.
4. **Nhiều tài khoản:** nếu B tiếp tục dùng app trên cùng thiết bị, không mặc định xóa token push của cả ứng dụng; cập nhật mapping account–device theo thiết kế.

Một thông báo kiểu “Bạn vừa nhận kết quả xét nghiệm...” có thể lộ thông tin trên màn hình khóa **ngay cả khi app đã logout** nếu hệ thống chưa hủy thông báo trước đó hoặc backend vẫn gửi thông báo mới. Cân nhắc **nội dung push tối thiểu** và yêu cầu xác thực lại trước khi mở chi tiết.

### 10.3. Recent apps, screenshot và bàn phím

Logout có thể dọn dữ liệu trong app nhưng ảnh chụp màn hình trong giao diện tác vụ gần đây vẫn còn hình ảnh của màn hình cũ trong một số ngữ cảnh. Ứng dụng cần thiết kế màn hình riêng tư, chính sách snapshot/blur khi chuyển nền phù hợp và ẩn dữ liệu trước khi chuyển tới trạng thái đăng nhập.

Không thể mặc định app xóa được:

- Screenshot người dùng đã chủ động chụp và lưu vào thư viện.
- Nội dung đã được người dùng sao chép sang ứng dụng khác.
- Dữ liệu bộ gõ, autofill hoặc clipboard do hệ thống/ứng dụng khác quản lý ngoài phạm vi quyền.
- Tệp đã được chia sẻ cho bên thứ ba.

Hãy **giảm phát tán từ đầu** và minh bạch về giới hạn kiểm soát.

## 11. Thiết kế lưu trữ để việc xóa khả thi

Nếu dữ liệu của nhiều tài khoản bị trộn trong một cơ sở dữ liệu, cache hay tên file không phân loại, logout sẽ tốn nhiều bước và dễ bỏ sót. Khả năng xóa nên được thiết kế **khi xây luồng lưu trữ**, không chờ tới lúc người dùng bấm đăng xuất.

### 11.1. Phân vùng theo tài khoản

Mô hình tham khảo:

```text
private-app-storage/
  device-preferences/
    theme.json
  accounts/
    account-A/
      local-db/
      attachments/
      image-cache/
    account-B/
      local-db/
      attachments/
      image-cache/
```

**Không dùng ID người dùng chưa được kiểm tra làm path trực tiếp.** Tên thư mục phải được chuyển sang định danh nội bộ an toàn và có mapping được kiểm soát, tránh traversal hoặc đụng đường dẫn. Nếu ứng dụng chỉ hỗ trợ một tài khoản tại một thời điểm, vẫn cần gắn metadata của cache với phiên để không bị dùng lại khi đăng nhập tài khoản khác.

### 11.2. Mã hóa dữ liệu và hủy khóa

Với dữ liệu cục bộ nhạy cảm, có thể mã hóa bằng **khóa riêng theo tài khoản** được lưu/bao bọc trong cơ chế bảo mật nền tảng. Khi logout:

1. Chặn truy cập và ngừng tác vụ nền.
2. Xóa file/cache/database thuộc tài khoản hoặc đặt không thể truy cập.
3. Hủy khóa có quyền giải mã dữ liệu liên quan khi phù hợp.
4. Đảm bảo không còn bản khóa khả dụng trong memory, backup, extension hoặc ở server làm vô hiệu mục tiêu hủy khóa.
5. Kiểm tra restore/reinstall và đường phục hồi được thiết kế.

**Crypto-erasure** (hủy khóa mã hóa) có thể làm dữ liệu mã hóa không thể đọc bằng khóa đã hủy, nhưng chỉ khi **mọi bản sao còn lại đều được mã hóa đúng và không có khóa thay thế**. Nó không xóa bản plaintext trong file tạm, screenshot, log hoặc tài liệu đã xuất.

**Xóa file thông thường** không nhất thiết đảm bảo mọi byte trên flash/backup bị ghi đè và không thể phục hồi bằng kỹ thuật pháp chứng. Vì vậy, không hứa “xóa vật lý vĩnh viễn khỏi mọi nơi” trừ khi tổ chức có cơ chế bảo đảm phù hợp.

### 11.3. Phân biệt cache chung và cache riêng

Cache HTTP hoặc ảnh có thể dùng khóa chỉ là URL. Nếu hai tài khoản cùng gọi `/users/me/avatar` và thư viện dùng URL làm khóa, B có thể thấy ảnh A sau khi đổi tài khoản.

Giải pháp có thể gồm:

- Tránh cache payload nhạy cảm không cần thiết.
- Gắn **account/session namespace** vào cache key một cách an toàn.
- Không sử dụng cache giữa các principal có quyền khác nhau.
- Xóa đúng cache sau logout hoặc khi thay tài khoản.
- Kiểm tra response headers, SDK, browser cache và CDN khi nội dung có thể riêng tư.

Không đưa raw access token, email hoặc số giấy tờ vào cache key/log.

## 12. Multi-account, shared device và remote logout

### 12.1. Khi ứng dụng hỗ trợ nhiều tài khoản

Một số ứng dụng cho phép A và B cùng đăng nhập và chuyển nhanh. Cần xác định rõ hai hành động:

- **Logout A:** chỉ xóa credential/dữ liệu và vô hiệu phiên của A; vẫn giữ B nếu sản phẩm hỗ trợ.
- **Remove all accounts:** xóa hết dữ liệu account-scoped và credential tương ứng theo phạm vi yêu cầu.

Thiết kế phải kiểm soát việc chuyển tài khoản khi:

- Request của A trả về sau khi B đã được chọn.
- SDK analytics/crash report chưa reset `userId` của A.
- Push B tới khi A còn màn hình cũ, hoặc push A đến trên thiết bị sau khi logout.
- Cache key chung khiến B thấy tài liệu/ảnh A.
- Widget, notification và app extension vẫn giữ nội dung người dùng cũ.

### 12.2. Shared device và kiosk

Với máy dùng chung, logout nên đồng thời đưa UI về **màn hình không hiển thị dữ liệu của người trước**. Đánh giá việc nhớ tên tài khoản gần đây: ở thiết bị cá nhân có thể thuận tiện, ở thiết bị dùng chung có thể lộ danh tính.

Khi có tính năng khóa ứng dụng bằng sinh trắc học, **khóa màn hình ứng dụng không đồng nghĩa logout**. Sinh trắc học có thể chỉ mở lại một session vẫn hợp lệ. Cần thiết kế và mô tả riêng các chức năng **khóa ứng dụng**, **đăng xuất** và **xóa dữ liệu tài khoản**.

### 12.3. Remote logout

Nếu server thu hồi phiên từ thiết bị khác, lần kiểm tra phiên tiếp theo hoặc một tín hiệu push/real-time có thể khiến app dọn local. Cần có cơ chế khi thiết bị **offline**: nếu dữ liệu đã được cache, nó có thể vẫn còn ở máy cho tới khi app nhận biết hoặc tới khi có chính sách hết hạn local. Với dữ liệu rủi ro cao, cân nhắc yêu cầu xác thực lại sau một thời gian offline và giới hạn truy cập offline.

## 13. Dữ liệu phía server, đối tác và quyền chủ thể dữ liệu

Xóa khi đăng xuất chỉ xử lý **một phần vòng đời dữ liệu**. Backend vẫn có thể giữ hồ sơ, đơn hàng, dữ liệu hỗ trợ, log, analytics và backup theo mục đích hợp lệ.

| Câu hỏi | Quyết định cần rõ |
|---|---|
| Dữ liệu nào được lưu trên thiết bị, dữ liệu nào trên server? | Data inventory, nơi có bản sao, thời hạn và trách nhiệm |
| Logout có thu hồi phiên nào? | Phiên hiện tại, mọi thiết bị hoặc chỉ credential của ứng dụng |
| Có vô hiệu hóa đăng ký push của tài khoản không? | Mapping thiết bị–tài khoản và các hàng đợi gửi |
| SDK analytics/chat có nhận dạng người dùng không? | Cần reset/logout identity, kiểm tra tài khoản mới |
| Người dùng muốn xóa toàn bộ tài khoản thì sao? | Quy trình quyền chủ thể riêng, xác thực yêu cầu, căn cứ giữ/xóa và xử lý đối tác |
| Bản sao lưu được xử lý thế nào? | Backup retention, điều kiện restore, ngăn tái xuất dữ liệu |
| Có cần đánh giá tác động quyền riêng tư không? | Phụ thuộc tính nhạy cảm, quy mô, công nghệ, rủi ro và quy định áp dụng |

**Minh bạch:** nút “Đăng xuất” nên thể hiện tác dụng đúng phạm vi, ví dụ “Kết thúc phiên trên thiết bị này”. Nếu người dùng muốn **xóa dữ liệu khỏi hệ thống**, sản phẩm cần đường dẫn yêu cầu tương ứng và thông tin về quyền chủ thể dữ liệu theo chính sách/pháp luật áp dụng.

**Không giữ bản sao vì tiện:** log đăng xuất, crash report và hệ thống chống gian lận cần **tối thiểu hóa** trường dữ liệu, bảo vệ quyền truy cập và thời hạn lưu rõ. Không log refresh token hoặc payload nhạy cảm để “debug lỗi logout”.

## 14. Thiết kế xử lý lỗi và tính nhất quán

Một luồng logout nhiều bước có thể thất bại một phần. Ví dụ server đã thu hồi nhưng file local không xóa được; hoặc local đã xóa nhưng mạng không khả dụng.

### 14.1. Ma trận xử lý

| Tình huống | Hành động ưu tiên | Không nên làm |
|---|---|---|
| Server revoke thành công, xóa local thất bại | Giữ trạng thái logged-out, hạn chế truy cập dữ liệu, retry/quy trình xử lý an toàn và ghi nhận lỗi | Đăng nhập lại để “trở về trạng thái bình thường” |
| Server revoke thất bại do offline, local xóa thành công | Hoàn thành logout local và mô tả đúng giới hạn phía server; dùng chính sách token ngắn hạn/thu hồi phù hợp | Giữ refresh token trong cache không hạn để chờ |
| Worker cũ hoàn tất sau logout | Kiểm tra generation và bỏ kết quả; chặn ghi và dọn dữ liệu nếu cần | Ghi vào database chung hoặc UI của phiên mới |
| Xóa data A nhưng user B đang hoạt động | Tách account namespace và tránh tác động B | Xóa toàn bộ file/preference/cookie bất kể phạm vi |
| App bị kill giữa quá trình dọn | Khởi động lại ở trạng thái chưa xác thực, hoàn thành cleanup còn thiếu theo dấu trạng thái phi bí mật | Dùng dữ liệu credential cũ để tự khôi phục phiên |
| SDK không hỗ trợ reset identity đúng cách | Tắt/khởi tạo lại theo API hỗ trợ hoặc thay SDK/thiết kế; đánh giá đường truyền dữ liệu | Tuyên bố đã xóa ID dù SDK vẫn gửi ID cũ |

### 14.2. Cleanup có thể tiếp tục sau crash

Nên thiết kế **trạng thái logout có thể phục hồi**:

```text
state = LOGGING_OUT
sessionGeneration = newGeneration
activeAccount = NONE

cancelAccountOperations()
attemptServerRevocationIfPossible()
wipeAccountLocalData()
verifyLocalPostconditions()

if allLocalPostconditionsPass:
    state = SIGNED_OUT
else:
    state = LOGOUT_CLEANUP_REQUIRED
    blockSensitiveAccountAccess()
    retryOrEscalateCleanup()
```

Trạng thái “cleanup required” phải lưu bằng **metadata không chứa credential** và không tạo đường để đăng nhập lại phiên cũ. Khi ứng dụng khởi động, trạng thái này buộc hoàn thành dọn dữ liệu trước khi cho phép sử dụng các vùng có dữ liệu nhạy cảm.

**Tính idempotent:** xóa một file đã được xóa hoặc thu hồi một session đã bị thu hồi nên được xử lý theo cách không làm hỏng quy trình; thiết kế phù hợp với khả năng retry và crash.

## 15. Kiểm thử: chứng minh dữ liệu không bị lộ sau logout

Không chỉ kiểm tra “đã hiện màn hình đăng nhập”. Cần thử **từng nguồn dữ liệu và những tình huống cạnh tranh**.

### 15.1. Ma trận kiểm thử

| Kịch bản | Kỳ vọng |
|---|---|
| Đăng nhập, tải profile/ảnh/file rồi logout | Không hiển thị lại dữ liệu người cũ khi mở app, điều hướng ngược hoặc xem cache |
| Kill app giữa logout và mở lại | App vào trạng thái chưa xác thực hoặc dọn tiếp, không tự vào lại phiên cũ |
| Offline trước khi logout | UI và dữ liệu local được dọn; thông báo đúng về khả năng server revoke |
| Request dữ liệu trả về sau logout | Không lưu dữ liệu phiên cũ vào DB/cache/UI |
| Đang upload/download trong nền | Tác vụ được hủy/cô lập; không khôi phục nội dung sau logout |
| Logout A rồi login B | Không có hồ sơ, ảnh, thông báo, SDK identity, cache và dữ liệu A trong B |
| Chuyển tài khoản nhiều lần | Không dùng lại credential hoặc repository state sai account |
| Server revoke thành công | Credential bị thu hồi không còn gọi API thành công theo hợp đồng |
| Token còn sống trong HTTP client interceptor | Client không thể âm thầm tái xác thực hoặc retry cho phiên cũ |
| WebView có phiên web | Không còn quyền sử dụng phiên cũ trong WebView theo phạm vi logout |
| Push từ tài khoản cũ | Không hiển thị nội dung nhạy cảm A sau khi gỡ mapping server; kiểm tra push đang queue |
| File đã tải, export, thumbnail | File trong vùng ứng dụng và cache thuộc A bị xóa; ghi nhận giới hạn file đã chia sẻ bên ngoài |
| Backup/restore và cài lại app | Không tự khôi phục dữ liệu phiên đã logout trái kỳ vọng |
| Thiết bị dùng chung | Recent apps, notification và những trang mở lại không tiết lộ thông tin người trước |
| Lỗi một bước dọn | Có trạng thái an toàn và đường xử lý lỗi; không báo hoàn tất sai |

### 15.2. Kiểm thử cạnh tranh (*race test*)

Pseudocode để kiểm chứng yêu cầu đến muộn:

```text
given account A logged in
and API /orders(A) is paused before responding

start fetching /orders(A)
logout A and finish local cleanup
login B
release paused /orders(A) response

assert currentAccount == B
assert ordersShownOnScreen do not contain A
assert accountStore(B) contains no data from A
assert no accountStore(A) was recreated
```

Test bổ sung: để response về **đúng lúc** database đang bị đóng hoặc xóa, và để worker cũ chạy sau khi logout. Dùng tài khoản thử và dữ liệu giả, không dùng credential hoạt động trong log test.

### 15.3. Test quyền riêng tư theo vòng đời

- Kiểm tra danh sách dữ liệu cục bộ trước/sau logout theo từng phiên bản ứng dụng.
- Kiểm tra SDK và mạng: analytics/crash/support có còn gửi định danh A sau khi B đăng nhập?
- Kiểm tra backup và restore với bản backup được tạo **trước khi logout**, vì dữ liệu sau logout có thể sạch nhưng dữ liệu backup cũ vẫn còn.
- Kiểm tra thông báo đã hiển thị và push server đang queue.
- Kiểm tra logout từ xa và hết hạn phiên trong thời gian offline.
- Đối chiếu kết quả với **data inventory** và thời hạn lưu; ghi nhận ngoại lệ có căn cứ.

Để đánh giá điều kiện xóa dữ liệu trên lưu trữ flash, không suy từ việc một truy vấn SQLite trả 0 hàng rằng byte đã được loại khỏi mọi snapshot, WAL hoặc backup. Đánh giá cơ chế xóa và mã hóa theo mô hình đe dọa đã chọn.

## 16. Tình huống thực hành: ứng dụng y tế trên máy tính bảng gia đình

**Bối cảnh:** ứng dụng hiển thị lịch khám và kết quả xét nghiệm. Hai người trong gia đình cùng dùng một máy tính bảng. Ứng dụng có đăng nhập bằng email, hiển thị file PDF, cache ảnh và push thông báo lịch hẹn.

**Thiết kế ban đầu:** nút Đăng xuất chỉ xóa `isLoggedIn=true`. API client vẫn giữ refresh token; file PDF nằm trong thư mục `documents/recent/`; thông báo có nội dung chi tiết. Sau logout tài khoản A, người B đăng nhập và có thể mở PDF của A trong mục “gần đây”.

**Cách cải thiện:**

1. Xác định dữ liệu nhạy cảm cần bảo vệ và người nào được dùng thiết bị.
2. Dùng kho xác thực được hệ điều hành bảo vệ và cơ chế thu hồi session server; không lưu token trong preference thông thường.
3. Phân vùng database, file và image cache theo account; hạn chế dữ liệu offline nếu không cần.
4. Khi logout, chặn UI, hủy tác vụ nền, reset state, thu hồi phiên trong khả năng, xóa token, dữ liệu offline và file/thumbnail của account.
5. Gỡ liên kết push của A trên server và hủy notification local liên quan; tối thiểu hóa nội dung nhạy cảm trên màn hình khóa.
6. Chặn callback phiên A dùng lại repository của B; đảm bảo logout vẫn an toàn nếu mất mạng hoặc app bị kill.
7. Kiểm thử đổi tài khoản, restore từ backup và tải response đến muộn.
8. Giải thích trong giao diện rằng logout kết thúc phiên và xóa bản sao cục bộ theo chính sách; chức năng yêu cầu xóa hồ sơ y tế trên hệ thống là quy trình riêng có điều kiện pháp lý.

**Kết quả mong đợi:** dữ liệu A không còn truy cập được qua ứng dụng khi B dùng thiết bị; hệ thống vẫn có thể giữ thông tin y tế trên server theo căn cứ áp dụng, với phân quyền và vòng đời riêng.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Ẩn màn hình profile là đã logout.” | Token, cache, DB, file và worker vẫn có thể hoạt động. |
| “Xóa access token là đủ.” | Refresh token, session server, WebView và SDK có thể vẫn giữ quyền. |
| “Đăng xuất tức là xóa hồ sơ trên server.” | Logout, thu hồi phiên và quyền xóa dữ liệu là các quy trình khác nhau. |
| “Chỉ cần hủy request đang chạy.” | Callback có thể đến muộn; cần session generation guard tại điểm ghi. |
| “Xóa file là không thể phục hồi về mặt vật lý.” | Flash storage, snapshot và backup có đặc tính khác; mã hóa và hủy khóa cần được đánh giá. |
| “Gỡ ứng dụng sẽ luôn xóa mọi Keychain/backup.” | Vòng đời Keychain và bản backup không giống vùng app sandbox; phải kiểm thử thực tế. |
| “Đăng xuất thì luôn xóa sạch mọi dữ liệu toàn ứng dụng.” | Ứng dụng nhiều tài khoản cần xóa theo phạm vi, tránh ảnh hưởng tài khoản khác. |
| “Xóa local notification là push ngừng gửi.” | Cần cập nhật đăng ký push phía server và xét thông báo đang queue. |
| “Logout offline luôn thu hồi server ngay.” | Offline có thể chỉ bảo đảm logout local; phải báo trạng thái đúng và thiết kế giới hạn rủi ro. |
| “Xóa DB chính là xóa mọi thông tin.” | Thumbnail, export, log, SDK, WebView, App Groups, cache và backup cũng cần rà soát. |

## 18. Checklist trước khi phát hành

- [ ] Đã xác định ý nghĩa và **phạm vi** nút Đăng xuất: thiết bị hiện tại hay tất cả thiết bị.
- [ ] Đã liệt kê dữ liệu trong memory, secure storage, DB, file, cache, WebView, SDK, push, backup.
- [ ] Đã tách `account-scoped`, `session-scoped` và `device-scoped`; có namespace tránh lẫn tài khoản.
- [ ] UI được khóa khỏi dữ liệu nhạy cảm **ngay khi bắt đầu logout**.
- [ ] Refresh token/session/các credential liên quan được thu hồi/xóa theo thiết kế; server không chấp nhận phiên đã thu hồi.
- [ ] Background worker, stream, queue, callback và request cũ không thể ghi trở lại dữ liệu phiên trước.
- [ ] Dữ liệu offline, tệp đính kèm, thumbnail và cache đúng tài khoản bị xóa/hạn chế.
- [ ] WebView, SSO và SDK liên quan được logout/reset phù hợp; không còn định danh A trong B.
- [ ] Đăng ký push phía server và notification chứa dữ liệu của tài khoản logout được xử lý.
- [ ] App an toàn khi offline, bị kill giữa chừng, lỗi xóa hoặc nhận event cũ sau logout.
- [ ] Backup/restore, đổi thiết bị, cài lại và dữ liệu extension đã được kiểm thử theo mô hình đe dọa.
- [ ] Dữ liệu và quyền chủ thể phía server được quản lý độc lập với thao tác logout local.
- [ ] Thông báo, lựa chọn, lưu giữ và đánh giá tác động quyền riêng tư được rà soát theo mục đích xử lý.
- [ ] Có test tự động hoặc kiểm tra có bằng chứng cho các đường dữ liệu quan trọng; sai sót được theo dõi để khắc phục.

## 19. Tự kiểm tra

**Câu 1.** Ứng dụng Android đăng xuất bằng `prefs.edit().remove("access_token")`, nhưng refresh token vẫn nằm trong Keystore-backed store. Điều gì có thể xảy ra?

**Gợi ý:** Ứng dụng hoặc SDK có thể cấp access token mới và tái đăng nhập. Cần thu hồi phiên phù hợp và xóa mọi credential liên quan trong kho được bảo vệ.

**Câu 2.** Sau logout A và login B, callback `GET /profile(A)` trả về và cập nhật màn hình B. Phòng vệ nào còn thiếu?

**Gợi ý:** Chặn kết quả của phiên cũ bằng generation/epoch guard, tách dữ liệu theo account và kiểm tra an toàn tại điểm ghi, đồng thời hủy request/worker khi có thể.

**Câu 3.** Vì sao xóa file SQLite không đủ để tuyên bố “mọi dữ liệu cá nhân đã bị xóa khỏi thiết bị”?

**Gợi ý:** Có thể còn cache, WAL, file tạm, ảnh, WebView, thông báo, backup, bản xuất và dữ liệu trong SDK. Khả năng phục hồi trên flash còn tùy lưu trữ và mã hóa.

**Câu 4.** Người dùng logout khi offline. Ứng dụng có nên giữ refresh token để đợi mạng rồi thu hồi không?

**Gợi ý:** Không mặc định. Cần kết thúc phiên cục bộ, xóa credential an toàn, quản lý rủi ro token chưa thu hồi với thời hạn/phương án backend phù hợp. Việc giữ bí mật để retry phải được đánh giá rất chặt.

**Câu 5.** Ứng dụng có A và B cùng đăng nhập; logout A gọi hàm xóa toàn bộ dữ liệu ứng dụng. Vấn đề gì xảy ra?

**Gợi ý:** Có thể xóa dữ liệu hợp lệ của B và làm hỏng session. Cần namespace theo account và kiểm soát phạm vi xóa. Nếu sản phẩm cố ý chỉ hỗ trợ một tài khoản, phạm vi logout phải được thiết kế rõ.

**Câu 6.** Xóa notification local nhưng máy chủ vẫn ánh xạ push token với A. Khi B dùng thiết bị, điều gì có thể xảy ra?

**Gợi ý:** Máy vẫn nhận push dành cho A, có thể lộ dữ liệu. Cần hủy ánh xạ tài khoản–thiết bị và kiểm soát nội dung/thông báo đang chờ.

**Câu 7.** Sau khi logout, người dùng yêu cầu xóa tài khoản và lịch sử bệnh án trên server. Có thể lấy xác nhận logout làm bằng chứng đã thực hiện yêu cầu xóa không?

**Gợi ý:** Không. Phải có quy trình xác minh và xử lý quyền chủ thể dữ liệu riêng, đánh giá căn cứ lưu giữ hợp lệ, dữ liệu tại bên nhận và bản sao theo quy định áp dụng.

### Ghi nhớ cốt lõi

**Xóa dữ liệu khi đăng xuất** là một luồng quản lý phiên và dữ liệu xuyên suốt ứng dụng: **chặn truy cập ngay, ngừng tác vụ cũ, thu hồi quyền khi có thể, dọn credential và bản sao cục bộ đúng tài khoản, ngăn dữ liệu hồi sinh, kiểm chứng kết quả**. Đăng xuất trên thiết bị là một phần của Privacy by Design, có quan hệ với nhưng **khác** quyền xóa dữ liệu cá nhân trên hệ thống. Chất lượng triển khai được đánh giá bằng việc **người dùng kế tiếp không thể xem dữ liệu phiên trước và hệ thống xử lý đúng mọi đường lưu, gửi, khôi phục và chia sẻ dữ liệu**.
