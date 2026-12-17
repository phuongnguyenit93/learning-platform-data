# Kiểm thử chuyển tài khoản, thu hồi quyền và khôi phục phiên

> **Chương:** Danh tính và phiên  
> **Phạm vi:** Thiết kế và kiểm thử vòng đời xác thực, quyền truy cập và dữ liệu phiên trong ứng dụng Android/iOS: đăng nhập, chuyển tài khoản, đổi tổ chức, đăng xuất, thu hồi quyền, làm mới token, khôi phục phiên, đồng bộ ngoại tuyến và thực thi công việc nền. Ví dụ sử dụng Kotlin/Jetpack, Swift/SwiftUI/UIKit và backend API; các lựa chọn đa nền tảng được đánh giá theo ranh giới bảo mật của hệ điều hành.

Một ứng dụng di động có thể hoạt động đúng trong thử nghiệm “đăng nhập rồi xem trang chủ” nhưng vẫn mắc lỗi nghiêm trọng khi người dùng **chuyển từ tài khoản A sang B**, quản trị viên **thu hồi quyền xem biên bản** hoặc hệ điều hành **kết thúc tiến trình rồi mở lại**. Một request của tài khoản A có thể trả về sau khi B đăng nhập; một worker có thể lấy hàng đợi dữ liệu A nhưng dùng access token của B; một màn hình có thể khôi phục được giao diện cũ trong khi phiên xác thực thực sự đã hết hạn.

Những tình huống đó không thể kiểm tra chỉ bằng việc nút “Đăng xuất” đưa người dùng về màn hình đăng nhập. Cần xác định **nguồn sự thật của phiên, phạm vi dữ liệu theo tài khoản/tổ chức, quyền do backend quyết định, hạn dùng token, cơ chế thu hồi và chính sách truy cập ngoại tuyến**. Sau đó thiết kế các kịch bản có khả năng làm sai thứ tự sự kiện một cách có kiểm soát, kiểm tra kết quả ở cả UI, kho lưu trữ cục bộ, tác vụ nền và server.

Ứng dụng giả định **FieldNotes** cho phép kỹ thuật viên xem và tạo biên bản kiểm định thiết bị, đính kèm ảnh, lưu ngoại tuyến và đồng bộ khi có mạng. Trong các ví dụ, **A và B là tài khoản thử**, **T1 và T2 là tổ chức/tenant giả**, **R-101 là biên bản giả**; không có mật khẩu, token, ảnh hoặc dữ liệu khách hàng thật. Một số đoạn mã là khung minh họa có kiểu/adapter giả định; người học phải gắn vào các API, phiên bản SDK và hợp đồng backend của dự án trước khi dùng trong sản phẩm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **danh tính đã được xác thực, tài khoản đang hoạt động, tenant, session, access token, refresh token và quyền trên từng tài nguyên**.
2. Mô hình hóa các trạng thái **không có phiên, đang khôi phục, đã xác thực, cần xác thực lại, bị thu hồi và đang chuyển tài khoản**.
3. Đặt ra và kiểm thử các bất biến chống **lộ dữ liệu chéo tài khoản/tenant**, kể cả khi callback đến muộn, ứng dụng có nhiều cửa sổ hoặc có hàng đợi đồng bộ.
4. Kiểm thử **thu hồi phiên** và **thu hồi quyền nghiệp vụ** ở backend, hiểu vì sao việc xóa token trên một thiết bị không đủ để vô hiệu hóa token đã phát hành.
5. Xử lý **làm mới token, token rotation, các request HTTP 401/403, retry** và nhiều yêu cầu refresh đồng thời mà không dùng token của phiên khác.
6. Khôi phục phiên đúng cách sau **Activity recreation, process death, app relaunch, background/foreground**, theo kho lưu trữ bảo vệ và chính sách ngoại tuyến.
7. Thiết kế bài kiểm thử Android/iOS với **fake clock, barrier/deferred, fake auth server, device instrumentation** và bằng chứng server-side.
8. Phân biệt các kết luận đã được chứng minh bởi unit test, integration test, thiết bị thật và chính sách backend; không gán PASS cho các ca chưa chạy.

## 1. Mô hình miền: xác thực không đồng nghĩa có quyền xem mọi dữ liệu

### 1.1. Sáu khái niệm phải tách biệt

| Khái niệm | Ý nghĩa | Ví dụ FieldNotes |
| --- | --- | --- |
| **Identity / principal** | Người dùng hoặc thực thể đã được xác minh qua cơ chế đăng nhập. | Kỹ thuật viên A, định danh server là user-A. |
| **Account đang hoạt động** | Danh tính được ứng dụng sử dụng cho những thao tác hiện tại. | A đang chọn, B chưa được chọn. |
| **Tenant / organization context** | Phạm vi tổ chức mà phiên/nghiệp vụ đang thao tác. | A thuộc T1 và có thể cũng thuộc T2 theo quyền. |
| **Session** | Trạng thái xác thực tại backend, có vòng đời, thiết bị, khả năng thu hồi. | Session S-A-1 có hạn và được server quản lý. |
| **Access/refresh credential** | Vật mang khả năng truy cập hoặc xin credential mới theo hợp đồng. | Access token ngắn hạn và refresh token có rotation. |
| **Authorization / resource permission** | Quyết định hành động nào được phép trên đối tượng cụ thể tại thời điểm request. | A có thể đọc R-101 thuộc T1 nhưng không được xóa R-202 của T2. |

**Đăng nhập thành công** chỉ xác định một danh tính/phiên theo backend. Một API vẫn phải quyết định **ai được đọc/sửa/xuất bản từng report, ảnh hoặc tenant**. UI giấu nút “Xóa” không phải cơ chế bảo vệ API xóa; ID đoán được hoặc xuất hiện trong cache không trao quyền truy cập.

### 1.2. Token là bằng chứng mang theo, không phải quyền bất biến

- **Access token:** thường sống ngắn, được client gửi cho API theo hợp đồng (ví dụ bearer token trong Authorization header).
- **Refresh token:** có thể dùng xin access token mới; cần bảo vệ kỹ, có hạn dùng, rotation và khả năng thu hồi theo chính sách.
- **Session ID/reference token:** có thể cho phép backend tra trạng thái hiện tại; chi tiết phụ thuộc kiến trúc.
- **JWT tự chứa:** API có thể xác minh chữ ký và claims mà không tra trạng thái phiên mỗi request. Điều này **không tự đem lại thu hồi tức thì**: token có thể còn hợp lệ tới khi hết hạn nếu backend không có kiểm tra bổ sung.
- **Passkey/biometric unlock:** cách xác thực hoặc kiểm tra sự hiện diện người dùng; không đồng nghĩa một access token đang hợp lệ hoặc dữ liệu offline được phép mở.

Trong code và tài liệu, đừng dùng một biến **isLoggedIn** duy nhất để thay thế cho **session validity, current account, current tenant và permission snapshot**. Những thứ này thay đổi ở thời điểm khác nhau.

### 1.3. Sơ đồ quyền và dữ liệu

~~~mermaid
flowchart LR
    USER["Người dùng chọn A hoặc B"] --> AUTH["Auth / Session Coordinator"]
    AUTH --> SESSION["Session bảo vệ, có generation"]
    SESSION --> API["API yêu cầu xác thực và phân quyền"]
    API --> SERVER["Server: account + tenant + resource authorization"]
    SESSION --> REPO["Account-scoped Repository"]
    REPO --> DB["Local records / files / outbox"]
    SERVER --> REPO
    REPO --> UI["UI chỉ hiển thị dữ liệu đúng scope"]
~~~

**Ranh giới quan trọng:** kiểm tra tại client giúp tránh hiện dữ liệu sai và tổ chức trải nghiệm; **kiểm tra tại server mới là nơi quyết định quyền truy cập dữ liệu từ xa**. Hệ thống không nên tin một tenantId do client gửi nếu danh tính/token không có quyền đối với tenant đó.

### 1.4. Các bất biến bảo mật xuyên suốt

Đặt trước khi viết test:

- **I1 — Không hiển thị chéo:** sau khi chuyển sang B, không được xuất hiện tên, ảnh, ghi chú, report list hoặc draft chỉ thuộc A trên UI của B.
- **I2 — Không gửi chéo:** outbox của A không bao giờ được gửi bằng session/token của B.
- **I3 — Không nâng quyền bằng UI:** dù nút bị ẩn/hiện sai, backend vẫn chặn thao tác không được cấp phép.
- **I4 — Không khôi phục phiên từ ký ức UI:** navigation state cũ không được tự tạo phiên đã xác thực nếu credential/session không còn hợp lệ.
- **I5 — Không chấp nhận kết quả cũ:** callback/refresh/ACK bắt đầu dưới generation A không được ghi đè session hoặc UI khi generation đã chuyển sang B.
- **I6 — Không tự tuyên bố thu hồi tức thời:** thông báo “đã thu hồi” phải khớp với cơ chế vô hiệu hóa token/session và mức nhất quán mà backend bảo đảm.
- **I7 — Không mất dữ liệu đã hứa lưu:** logout/switch không âm thầm chuyển/xóa draft ngoại tuyến khi chính sách yêu cầu lưu hoặc phải cảnh báo trước.
- **I8 — Không rò secret:** access/refresh token, mật khẩu, passkey assertion và dữ liệu người dùng không xuất hiện trong Logcat, os_log, analytics hoặc báo cáo kiểm thử.

## 2. State machine của phiên và tài khoản

### 2.1. Trạng thái miền nên đủ biểu đạt

~~~mermaid
stateDiagram-v2
    [*] --> Restoring: App khởi động
    Restoring --> SignedOut: Không có credential hợp lệ
    Restoring --> Active: Có session đã xác minh
    Restoring --> OfflineLimited: Offline và policy cho phép local access
    Restoring --> ReauthRequired: Credential không thể làm mới
    SignedOut --> Authenticating: Người dùng bắt đầu login
    Authenticating --> Active: Backend chấp nhận
    Authenticating --> SignedOut: Hủy hoặc thất bại
    Active --> Switching: Chọn tài khoản/tenant khác
    Switching --> Active: Xác minh context mới thành công
    Switching --> SignedOut: Thoát hoặc chính sách buộc sign-out
    Active --> ReauthRequired: Refresh thất bại hoặc bị thu hồi
    Active --> AccessRestricted: Quyền trên tài nguyên bị giảm
    AccessRestricted --> Active: Có context/quyền hợp lệ khác
    ReauthRequired --> Authenticating: User đăng nhập lại
    Active --> SignedOut: Logout local/remote theo policy
    OfflineLimited --> ReauthRequired: Hết cửa sổ offline hoặc policy đổi
    OfflineLimited --> Active: Kết nối và xác minh hợp lệ
~~~

Đây là **state machine minh họa**, không phải mọi trạng thái chỉ có một cạnh chuyển. Ví dụ khi khởi động không thể xác minh vì offline, ứng dụng có thể **khóa toàn bộ dữ liệu nhạy cảm** thay vì OfflineLimited; lựa chọn này phải được nêu thành **offline access policy**, không suy ra từ việc còn refresh token trong Keychain/Keystore.

### 2.2. Tách ba chiều trạng thái

| Chiều | Ví dụ giá trị | Nguồn sự thật |
| --- | --- | --- |
| **Authentication** | signed_out, restoring, authenticated, reauth_required | Auth/session coordinator và phản hồi backend. |
| **Authorization** | canReadReport, canEditReport, roleRevision, accessRestricted | Backend hoặc capability snapshot có hạn sử dụng; kiểm tra lại khi request. |
| **Offline sync** | local_saved, queued, uploading, synced, conflict, auth_required | Repository/outbox và server ACK hợp lệ. |

Nếu worker nhận **HTTP 401** khi đồng bộ, outbox có thể chuyển **AUTH_REQUIRED** nhưng biên bản vẫn **đã được lưu trên thiết bị**. Không xóa bản nháp chỉ vì phiên mạng hết hạn. Ngược lại, nếu **HTTP 403** do quyền trên biên bản đã bị thu hồi, đừng retry vô hạn như lỗi kết nối; xử lý theo chính sách thu hồi/quản lý dữ liệu.

### 2.3. Session generation để chống callback đến muộn

Một **session generation** là số hoặc ID chỉ tăng/thay đổi khi **phiên, account hoặc tenant đang hoạt động** đổi. Tác vụ ghi nhớ generation lúc bắt đầu; sau khi chờ network/DB, nó chỉ được áp kết quả nếu **generation hiện tại vẫn khớp**, ngoài kiểm tra resource ID.

~~~text
T0: active=A/T1, generation=10, gửi request lấy ảnh R-101.
T1: người dùng chuyển sang B/T2, generation=11.
T2: response R-101/A của generation=10 trở về.
T3: client bỏ response cũ cho UI B; không merge cache A vào namespace B.
~~~

**Generation chỉ ngăn logical race tại ứng dụng**, không thay thế quyền truy cập backend. Nếu đã gửi request A trước khi switch, server có thể đã xử lý theo quyền A; app phải xử lý side effect/bất biến nghiệp vụ và khả năng thu hồi phù hợp.

### 2.4. Nguồn sự thật và thứ tự cập nhật

Không nên có năm biến độc lập như **selectedAccountId** trong navigation, **currentUserEmail** trong singleton, **accessToken** trong preferences, **tenantId** trong worker và **accountId** trong repository rồi hy vọng chúng luôn nhất quán.

Thiết kế một **AuthCoordinator/session store** phát **immutable AuthSnapshot** gồm identity scope, trạng thái, generation và metadata không nhạy cảm. Credential thật ở tầng bảo vệ riêng. UI, repository và worker phải dựa vào **snapshot phiên cùng nguồn** và kiểm tra generation tại điểm commit quan trọng. Backend vẫn là nguồn quyết định quyền.

## 3. Chuyển tài khoản: bài toán dữ liệu trước khi là bài toán navigation

### 3.1. Chuyển từ A sang B cần đổi những gì?

Một luồng chuyển tài khoản đáng tin không đơn thuần là cập nhật avatar:

1. Người dùng chọn **B** (hoặc chọn tổ chức T2).
2. Hệ thống kiểm tra B có **phiên hợp lệ** hoặc yêu cầu xác thực theo chính sách; không tự lấy mật khẩu của B từ cache do app tự lưu.
3. Chuyển trạng thái sang **Switching**, chặn các thao tác ghi mới không còn phù hợp của screen A.
4. Tăng **session generation** và tách state của A khỏi vùng UI chung.
5. Hủy hoặc bỏ kết quả mạng chỉ phục vụ màn hình A; xử lý các yêu cầu **đã gửi** theo hợp đồng thay vì giả định hủy là rollback.
6. Đóng/khóa cache của A hoặc chuyển repository sang **account/tenant namespace** mới; không tái sử dụng list đang giữ ảnh của A cho B.
7. Cập nhật các worker/outbox theo chính sách: **queue A ở lại namespace A**, không tự chạy bằng session B.
8. Đọc lại dữ liệu được B cho phép; hiển thị danh tính và tenant B rõ ràng sau khi xác minh thành công.

**Đừng vội xóa dữ liệu ngoại tuyến của A nếu còn bản nháp chưa đồng bộ** và chính sách yêu cầu giữ lại. Trước khi chuyển, UI có thể cảnh báo và đưa lựa chọn phù hợp; nếu chính sách bảo mật buộc xóa, phải diễn đạt rõ hậu quả và có cơ chế dữ liệu thích hợp.

### 3.2. Ba loại chuyển ngữ cảnh khác nhau

| Hoạt động | Ví dụ | Hệ quả bắt buộc |
| --- | --- | --- |
| **Đổi account** | A logout/login B. | Đổi principal/session, cache/outbox/permissions hoàn toàn tách biệt. |
| **Đổi tenant trong cùng account** | A đổi T1 → T2. | Dù principal giống, quyền và dữ liệu vẫn khác; query và scope phải đổi. |
| **Thay màn hình trong cùng phiên** | A từ R-101 → R-102. | Cần kiểm tra report ID/cancellation, nhưng session/account có thể giữ nguyên. |

Một **tenant selector** trên UI không cấp quyền đối với tenant. Mỗi request phải mang/được backend suy ra context mà A được phép sử dụng; server xác minh membership, role và resource scope phù hợp.

### 3.3. Ranh giới cache cục bộ

Với local storage, có thể:

- Dùng **database riêng theo account/tenant** nếu threat model và quy mô phù hợp.
- Dùng **một database có cột accountId/tenantId** trên mọi bảng nhạy cảm, query/foreign key/index được thiết kế để không truy vấn chéo.
- Mã hóa các tệp/khóa theo scope khi chính sách yêu cầu và có cơ chế bảo vệ/xóa khóa.
- Tách **image thumbnails, cache HTTP, file names, URI grants, draft, search index và outbox**, không chỉ bảng reports.

Ví dụ query đúng hướng:

~~~kotlin
@Dao
interface ReportDao {
    @Query(
        """
        SELECT * FROM reports
        WHERE accountId = :accountId
          AND tenantId = :tenantId
        ORDER BY updatedAt DESC
        """
    )
    fun observeForScope(
        accountId: String,
        tenantId: String
    ): Flow<List<ReportEntity>>
}
~~~

**ReportEntity/updatedAt** là các field giả định. Cột accountId/tenantId được lấy từ **active authenticated scope**, không từ một text field người dùng có thể gõ tự do. Cần xử lý migration từ schema chưa có scope, khóa ngoại và cache ảnh ngoài Room. **Query cục bộ theo scope không thay thế kiểm tra quyền trên API.**

### 3.4. Cache và HTTP client cũng có thể rò dữ liệu

Một lỗi thường bị bỏ qua: người dùng B đăng nhập nhưng màn hình lập tức hiện **response HTTP cached dưới URL giống của A**, ví dụ GET /reports, vì cache key không phân biệt identity hoặc cache policy sai. Cần kiểm tra:

- **HTTP cache headers** của server cho dữ liệu riêng tư (Cache-Control phù hợp), response từ cache/proxy, token/cookie binding.
- **Memory cache** của image loader có key đủ tách scope hoặc bị clear khi switch.
- Repository in-memory, StateFlow replay, search filters và navigation/back stack.
- WebView/cookie jar/session của trình duyệt nhúng hoặc hệ thống nếu sản phẩm dùng hybrid/SSO.
- Push notification, notification content và deep link **không mở dữ liệu của A sau khi B đang hoạt động**.

Không khắc phục bằng cách disable mọi HTTP cache vô điều kiện: điều quan trọng là **thiết kế cache semantics và identity isolation đúng**; dữ liệu public và dữ liệu authenticated có thể có policy khác nhau.

### 3.5. Race giữa switch và request đang bay

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Report UI
    participant Auth as AuthCoordinator
    participant API as Backend
    participant Repo as Repository
    User->>UI: Xem R-101 của A
    UI->>API: Request với session A, generation 7
    User->>Auth: Chuyển sang B
    Auth->>Auth: generation 8, activate B
    Auth->>UI: Snapshot B
    API-->>UI: Kết quả R-101/A, generation 7
    UI->>UI: Bỏ kết quả vì generation sai
    UI->>Repo: Load list cho B/tenant mới
    Repo-->>UI: Dữ liệu đúng B
~~~

**Không chỉ kiểm tra reportId**: cùng một ID có thể xuất hiện ở nhiều tenant hoặc response có thể thuộc quyền A nhưng không thuộc B. Nên gắn request context với **accountId, tenantId, generation và resource ID**, đồng thời kiểm tra nguồn kết quả trước khi lưu vào cache.

### 3.6. Chuyển tenant khi có editor chưa lưu

Khi người dùng đang sửa draft R-101 trong T1 rồi chuyển sang T2:

1. Xác định thay đổi đang ở **UI memory**, đã **commit local** hay đã **đồng bộ**.
2. Với dữ liệu chưa commit, cho người dùng chọn **Lưu nháp hoặc bỏ thay đổi** nếu chính sách cho phép.
3. Với draft đã commit, để trong **outbox của T1**, không tự đổi tenantId.
4. Khi T1 bị thu hồi hoàn toàn, áp chính sách cấm đọc/xuất dữ liệu T1, bảo vệ phần local theo yêu cầu.
5. Khi mở T2, không dùng lại form state/navigation arguments có nội dung T1.

Chỉ việc clear một RecyclerView/List trên màn hình không chứng minh cache, tệp đính kèm và worker đã cô lập.

## 4. Thu hồi quyền khác với thu hồi phiên

### 4.1. Các hành động quản trị khác nhau

| Sự kiện | Thay đổi thực tế | Điều cần kiểm thử |
| --- | --- | --- |
| **Xóa quyền EDIT_REPORT** | User có thể vẫn đăng nhập, nhưng không còn được sửa biên bản. | Backend từ chối thao tác ghi dù UI chưa cập nhật. |
| **Bỏ membership T1** | User có thể tiếp tục dùng T2, nhưng không được xem T1. | Không đọc/write/list T1; cache T1 được khóa/xử lý theo policy. |
| **Vô hiệu hóa account** | User không còn được sử dụng dịch vụ theo quyết định server. | Session/refresh/API bị hạn chế, kể cả trên thiết bị khác. |
| **Revoke một device session** | Session trên thiết bị đó mất hiệu lực. | Thiết bị bị revoke không thể refresh hoặc truy cập sau mốc bảo đảm. |
| **Revoke tất cả sessions** | Các phiên liên quan tới account bị thu hồi. | Mọi thiết bị đã đăng nhập phải bị hạn chế theo cơ chế server. |
| **Thay đổi password** | Credential dài hạn đổi; việc invalidate sessions tùy policy. | Không tự suy rằng token cũ bị thu hồi nếu backend không triển khai. |
| **Xóa passkey** | Một credential xác thực bị xóa/thu hồi. | Không tự suy rằng session đang tồn tại cũng hết hiệu lực. |

Một quản trị viên có thể **thu hồi quyền của A đối với R-101** nhưng vẫn cho A dùng ứng dụng. Vì vậy không chuyển mọi HTTP 403 thành “phiên hết hạn” rồi yêu cầu đăng nhập liên tục.

### 4.2. HTTP 401, 403 và lỗi phiên

| Phản hồi | Cách diễn giải thường gặp | Hành động phù hợp |
| --- | --- | --- |
| **401 Unauthorized** | Credential thiếu/không hợp lệ, có thể hết hạn. | Theo cơ chế auth, thử refresh có giới hạn nếu được phép; nếu thất bại yêu cầu đăng nhập lại. |
| **403 Forbidden** | Đã nhận yêu cầu nhưng không được phép theo chính sách. | Không tự refresh vô hạn; cập nhật quyền/UI, xử lý dữ liệu bị hạn chế. |
| **404 Not Found** | Tài nguyên không tồn tại hoặc server cố tình che sự tồn tại. | Không lấy 404 làm bằng chứng user không có quyền, đối chiếu contract. |
| **409 Conflict / 412 Precondition Failed** | Phiên bản dữ liệu không còn phù hợp. | Giải quyết conflict theo revision/ETag, không tự nâng quyền. |
| **429 Too Many Requests** | Rate limit/abuse policy. | Tôn trọng backoff/Retry-After; không biến thành lỗi đăng nhập tùy tiện. |
| **Timeout/5xx** | Không có xác nhận thành công hợp lệ. | Retry theo idempotency và policy, không xóa phiên vì một timeout đơn lẻ. |

Đây là **hướng phân loại**, không phải thay thế hợp đồng API. Backend có thể trả error code rõ hơn cho trường hợp **ACCOUNT_DISABLED, SESSION_REVOKED, TENANT_ACCESS_REVOKED, REAUTH_REQUIRED**; các mã phải được xác thực/tin cậy qua response server, không dựa vào chuỗi tự do chứa thông tin nhạy cảm.

### 4.3. JWT không tự có “nút xóa” ngay lập tức

Nếu API chỉ kiểm tra **chữ ký JWT và exp**, access token đã cấp có thể vẫn được chấp nhận cho tới khi hết hạn, ngay cả khi refresh token đã bị thu hồi. Muốn thu hồi gần tức thời, hệ thống có thể:

- Dùng **reference token/introspection** tới auth server.
- Kiểm tra **session revocation/version** hoặc trạng thái account theo policy ở API/gateway.
- Dùng **denylist theo token identifier** với hạn lưu phù hợp.
- Dùng **access tokens sống ngắn**, giảm khoảng chờ tới hết hạn, kết hợp revoke refresh.
- Với quyền trên resource, **query quyền tại backend** thay vì chỉ tin role claim cũ.

Mỗi lựa chọn có **độ trễ, khả năng sẵn sàng và consistency trade-off**. Khi test “revoke hiệu lực ngay”, phải định nghĩa **SLA/mốc thời gian** cụ thể của backend; không hứa tức thời nếu cơ chế chỉ dựa vào TTL.

### 4.4. Push/WebSocket có thể báo quyền thay đổi, nhưng không là nguồn cấp quyền

Ứng dụng có thể nhận một sự kiện **permissions_changed** từ push hoặc WebSocket, rồi invalidate local capabilities, đóng màn hình liên quan và yêu cầu đọc lại quyền. Nhưng:

- Push có thể đến muộn, mất hoặc bị hạn chế khi app ở nền.
- WebSocket có thể mất kết nối, không có bảo đảm event được xử lý một lần duy nhất.
- Thiết bị offline không nhận được cập nhật từ server ngay.
- Client độc hại có thể bỏ qua event nếu backend vẫn cho phép request.

**Server phải từ chối thao tác không còn quyền** ngay tại API theo policy, độc lập với việc push có tới không. Client dùng sự kiện để cập nhật UX và giảm thời gian hiển thị thông tin stale.

### 4.5. Phân biệt thu hồi access và xóa dữ liệu local

Khi mất quyền đọc một biên bản, sản phẩm cần quyết định xử lý **bản sao đã tải về**:

- Có bắt buộc **xóa/khóa cache** khi online nhận thu hồi không?
- Có cần vô hiệu hóa **xuất PDF, chia sẻ tệp, screenshot hoặc clipboard** theo threat model?
- Nếu đang offline, chính sách cho phép dữ liệu đã được cấp trước đó còn mở bao lâu?
- Có yêu cầu **remote wipe/MDM**, khóa mã hóa hoặc expiration của dữ liệu?
- Draft chưa đồng bộ của người dùng có thể giữ ở vùng cách ly để xử lý sau, hay phải xóa theo hợp đồng?

**Không thể thu hồi tuyệt đối dữ liệu đã bị người dùng sao chép ra bên ngoài thiết bị** chỉ bằng một callback. Hệ thống cần công bố giới hạn của offline access và áp dụng biện pháp thích hợp từ thiết kế. Nếu dữ liệu nhạy cảm đòi hỏi không được xem khi offline sau revoke, giải pháp có thể phải **không hỗ trợ offline cho dữ liệu đó** hoặc yêu cầu cơ chế local access có hạn và điểm kiểm tra lại server.

### 4.6. Kiểm thử thu hồi đa thiết bị

Giả sử A đăng nhập trên Android D1 và iPhone D2. Quản trị viên revoke session D1:

~~~text
T0: D1 và D2 đều có session.
T1: Admin thu hồi riêng D1 tại server.
T2: D1 gửi request đọc/ghi tài nguyên.
T3: D1 thử refresh.
T4: D2 gửi request hợp lệ.
~~~

Kết quả mong đợi phụ thuộc chính sách:

- **D1:** Không được tiếp tục dùng session sau mốc hiệu lực đã cam kết; refresh cũng phải bị từ chối.
- **D2:** Nếu chỉ revoke D1, có thể vẫn hoạt động theo quyền bình thường.
- **Cả hai:** Nếu admin revoke all/account-disabled, cả D1 và D2 cần bị ảnh hưởng theo contract.

Kiểm chứng bằng **server responses và session records**, không chỉ kiểm tra D1 có hiện màn hình login.

## 5. Khôi phục phiên: từ mở app đến xác nhận quyền sử dụng

### 5.1. Khôi phục giao diện khác với khôi phục phiên

Android có thể phục hồi navigation back stack hoặc state sau configuration change; iOS có thể phục hồi scene/navigation state. Nhưng một route **/report/R-101** được khôi phục không chứng minh:

- User A vẫn còn phiên hợp lệ.
- A vẫn có quyền với R-101.
- Tenant T1 vẫn đang được chọn theo chính sách.
- Access token còn hạn hoặc refresh token chưa bị thu hồi.
- Dữ liệu local chưa bị khóa/xóa theo chính sách mới.

**Khởi động an toàn:** vào trạng thái **Restoring**, không render nội dung bảo vệ chỉ từ navigation state. Đọc auth metadata/token từ storage phù hợp, kiểm tra khả năng sử dụng theo chính sách, rồi mới mở dữ liệu đúng identity scope. Nếu phải online revalidate nhưng không có mạng, áp dụng **offline policy** rõ ràng.

### 5.2. Những loại “khởi động lại” phải kiểm thử riêng

| Tình huống | Có thể giữ trong RAM? | Điều phải kiểm chứng |
| --- | --- | --- |
| **Android Activity recreation** | ViewModel đôi khi tồn tại qua configuration change. | Không nhân đôi login/refresh/observer; UI gắn với owner mới. |
| **Android process death rồi mở lại** | Không giữ state memory. | Đọc từ storage bảo vệ; xác minh session và local data theo policy. |
| **iOS Scene reconnect/multiple scenes** | Có thể còn app process và nhiều scene. | Không áp session/navigation của scene A sai sang scene B; auth policy đồng nhất. |
| **iOS app relaunch sau termination** | Task/UI object cũ không còn. | Keychain/session restore; request chưa hoàn tất được xử lý lại theo contract. |
| **App update/migration** | Storage có thể còn. | Schema/key/token migration và invalid sessions không bị bypass. |
| **Logout rồi mở lại** | Storage phải phản ánh logout. | Không tự phục hồi phiên cũ từ prefs, backup hoặc callback muộn. |
| **Uninstall/reinstall/restore backup** | Tùy nền tảng và cơ chế lưu. | Không suy đoán storage đã xóa hoặc còn; phải kiểm tra security policy. |
| **Mất kết nối khi mở lại** | Không thể lấy xác nhận backend mới. | Khóa màn hình hoặc local limited access theo chính sách, không tự coi authenticated online. |

**Không dùng Activity.recreate() làm bằng chứng đã thử process death.** Tương tự, đóng một SwiftUI View rồi mở lại không tương đương app termination.

### 5.3. Quy trình restore khuyến nghị

~~~mermaid
flowchart TD
    START["App/scene khởi động"] --> AUTH["State = RESTORING; đọc secure session metadata"]
    AUTH --> HAS{"Có credential/session local?"}
    HAS -->|Không| OUT["SIGNED_OUT"]
    HAS -->|Có| VALID{"Hạn dùng và local policy"}
    VALID -->|Không đạt| REAUTH["REAUTH_REQUIRED"]
    VALID -->|Có thể kiểm tra online| API["Refresh/revalidate với backend"]
    API --> OK{"Server chấp nhận?"}
    OK -->|Có| ACTIVE["ACTIVE đúng account/tenant"]
    OK -->|Từ chối/revoked| REAUTH
    VALID -->|Không có mạng| OFF{"Offline policy cho phép?"}
    OFF -->|Không| REAUTH
    OFF -->|Có| LIMITED["OFFLINE_LIMITED: chỉ local data được phép"]
    ACTIVE --> RESOURCE["Đọc lại permissions/resource, render UI"]
    LIMITED --> RESOURCE
~~~

Khi backend không truy cập được, ứng dụng **không thể biết chắc quyền có bị thu hồi lúc offline hay không**. Nếu offline limited access được cho phép, phải mô tả mức bảo đảm và thời hạn, ví dụ “cho mở bản nháp đã được mã hóa và cấp trước đó trong thời hạn X” theo **chính sách sản phẩm**. X ở đây là tham số do tổ chức quyết định, không có mặc định phổ quát.

### 5.4. Lưu token trong kho phù hợp, không trong UI state

Trên Android:

- **Android Keystore** có thể quản lý khóa mật mã và các thuộc tính bảo vệ theo thiết bị; thiết kế lưu token có thể dùng mã hóa phù hợp bằng khóa được bảo vệ, kết hợp file/preferences/storage đúng chính sách.
- **DataStore/SharedPreferences** không tự mã hóa token chỉ vì là storage của Android; không lưu refresh token dạng plaintext trong đó.
- Một số giải pháp AndroidX hoặc thư viện bảo mật có **trạng thái hỗ trợ/deprecation khác nhau theo phiên bản**, nên phải đánh giá SDK thực tế thay vì mặc định mọi “Encrypted...” library đều còn được khuyến nghị.
- Backup/restore có thể khiến ciphertext không còn giải mã được khi khóa Keystore không được chuyển; phải kiểm tra quy tắc Auto Backup/data extraction cho secret.

Trên iOS:

- **Keychain Services** cung cấp cơ chế bảo vệ bí mật theo accessibility/access group phù hợp; cần chọn thuộc tính **khi nào có thể truy cập**, và có được chuyển sang thiết bị khác hay không theo threat model.
- **UserDefaults, SceneStorage, URL query hoặc file log** không phải nơi lưu refresh token.
- Không giả định Keychain chắc chắn bị xóa khi uninstall hoặc luôn được chuyển khi backup: các trường hợp thực tế phụ thuộc cấu hình, phiên bản và loại item. Thiết kế **logout/reinstall/account binding** phải được kiểm thử.
- Nếu Keychain item không đọc được do thiết bị đang khóa, không coi đó là “token không tồn tại” rồi xóa session vội; xử lý tình huống **temporarily unavailable**.

**Kho lưu bí mật không tự quyết định phiên hợp lệ.** Backend phải có expiry/revocation, còn client phải thực hiện kiểm tra quyền và phân vùng dữ liệu.

### 5.5. Lưu session và local unlock là hai quyết định

Sinh trắc học hoặc PIN cục bộ có thể được dùng để **mở một khóa dữ liệu trên thiết bị**, nhưng điều đó không tương đương một bước **server reauthentication**. Với dữ liệu FieldNotes nhạy cảm, có thể yêu cầu local user presence trước khi giải mã cache; nếu mạng hoạt động, vẫn phải kiểm tra access quyền với server.

Nếu user B dùng cùng điện thoại sau khi A khóa màn hình, việc máy đã được mở khóa bằng biometrics của thiết bị **không mặc nhiên xác nhận B là A**; đây là vấn đề thiết kế danh tính/người sở hữu thiết bị, không chỉ API BiometricPrompt/LocalAuthentication.

### 5.6. Deep link và push trong quá trình restore

Một push/deep link trỏ tới **R-101 thuộc T1** có thể tới trước khi restore hoàn tất. Trình tự nên là:

1. Parse link thành **destination intent** với ID được kiểm tra; không xem link là bằng chứng phân quyền.
2. Đợi AuthCoordinator hoàn tất quyết định phiên/offline.
3. Xác định active account/tenant và server authorization cho resource.
4. Nếu hợp lệ, điều hướng và tải dữ liệu trong đúng scope.
5. Nếu sai account hoặc đã bị thu hồi, thông báo có thể hiểu được, **không hiển thị cache R-101 cũ**.

Tránh giữ nội dung báo cáo/URL chứa token trong SavedStateHandle, notification extras hoặc analytics chỉ để “khôi phục deep link”.

## 6. Đăng xuất, xóa dữ liệu và thu hồi ở server

### 6.1. Local logout, remote revoke và IdP logout

Ba hành động không đồng nghĩa:

| Hành động | Điều ứng dụng có thể kiểm soát | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Local logout** | Ngừng dùng session trên thiết bị, xóa credential local/cache theo policy, UI về signed out. | Access token đã phát hành trên server có thể vẫn còn hợp lệ. |
| **Remote session/token revocation** | Gửi yêu cầu revoke tới auth server, nhận kết quả và ghi nhận. | Không tự vô hiệu hóa mọi self-contained access token nếu API không kiểm tra trạng thái. |
| **Identity provider/SSO logout** | Kết thúc phiên ở IdP theo giao thức hỗ trợ, có thể qua system browser. | Không chắc kết thúc mọi phiên ứng dụng hoặc mọi cookie trên toàn bộ browser/device. |

Với OAuth/OIDC, đăng xuất app có thể cần cả **revoke token ở authorization server** và **kết thúc login session ở IdP** nếu sản phẩm yêu cầu. Không xóa cookie hệ thống bừa bãi hoặc giả định một API login thứ ba hỗ trợ “global logout” tuyệt đối.

### 6.2. Thứ tự logout an toàn

Một quy trình có thể là:

1. Người dùng xác nhận logout, nếu có draft/outbox chưa đồng bộ thì thông báo hậu quả theo policy.
2. **Vô hiệu hóa phiên trong app ngay**: tăng generation, chuyển state, ngừng phát request mới từ UI.
3. Hủy/bỏ các callback cũ, đóng màn hình có nội dung nhạy cảm, vô hiệu các key scope đang dùng.
4. Xóa/khóa token local, dữ liệu session memory và phân vùng local data theo chính sách.
5. Nếu mạng có và remote revoke được yêu cầu, gọi endpoint revocation an toàn; nếu không có mạng, **không nói “đã revoke trên server” khi chưa có ACK**.
6. Với remote revoke chưa xác nhận, áp policy **pending revocation** hoặc giải pháp backend tương ứng, không giữ token thô trong hàng đợi dễ truy cập.
7. Điều hướng tới màn hình signed out; khi khởi động lại không khôi phục phiên trước đó.

**Có căng thẳng thiết kế:** để gọi remote revoke cần một credential; nhưng không nên để một token còn dùng được ở vùng UI sau logout. Có thể sử dụng một **revoke operation ngắn hạn trong auth service** với secret bảo vệ phù hợp, hoặc chấp nhận local logout ngay và sử dụng TTL/revoke khi online theo hợp đồng. Không khẳng định local logout lúc offline đã chặn server API từ một access token bị lộ ở nơi khác.

### 6.3. Logout khi đang có request ghi

~~~text
T0: A gửi POST sửa R-101.
T1: A nhấn Logout; UI A bị vô hiệu, generation tăng.
T2: Server có thể đã xử lý POST của A.
T3: Callback tới khi app đang signed-out hoặc B đã login.
~~~

Tại T3, app không được áp callback vào UI B, không đánh dấu outbox B đã gửi. Nhưng **không thể coi POST chưa xảy ra** chỉ vì A đã logout ở T1. Nếu cần xác minh, client có thể dùng outbox/requestId đúng scope A khi được xác thực lại; backend xử lý idempotency, audit và authorization tại thời điểm request.

### 6.4. Xóa cache theo chính sách phải bao phủ hơn một bảng

Rà soát những nguồn có thể còn dữ liệu:

- Room/SQLite/SwiftData/Core Data và database journals/temp files/backup theo mô hình nền tảng.
- Ảnh gốc, thumbnail, tệp xuất chia sẻ, các URI/tệp cache, WebView storage.
- Image loader cache, HTTP response cache, memory singletons, clipboard/notifications nếu ứng dụng có đưa dữ liệu vào đó.
- Outbox events, worker input, failed attachment retries.
- Logs và analytics đã phát; logout không tự xóa dữ liệu đã gửi tới vendor.
- App extensions, widgets, shared containers và nhiều scene nếu có.

**Không cần xóa mọi dữ liệu công khai/không nhạy cảm**, nhưng dữ liệu bảo vệ phải có chính sách rõ khi đổi account/logout/revoke. Xóa khỏi màn hình mà không xóa/khóa persistent cache là chưa đủ.

### 6.5. Dữ liệu chưa đồng bộ khi logout

Các chính sách khả dĩ:

| Chính sách | Ưu điểm | Rủi ro và điều kiện |
| --- | --- | --- |
| **Giữ cách ly draft theo A** | Không mất công việc người dùng. | Phải khóa dữ liệu A, không gửi dưới B; có đường A đăng nhập lại để tiếp tục. |
| **Bắt buộc đồng bộ trước logout** | Giảm hàng đợi treo. | Không hoạt động khi offline; không được khóa user vĩnh viễn. |
| **Xóa draft sau xác nhận rõ ràng** | Giảm dữ liệu còn lại trên máy chia sẻ. | Có thể mất dữ liệu; phải diễn đạt và tuân thủ retention/quyền. |
| **Quản trị từ xa khóa/xóa cache** | Hữu ích trong môi trường doanh nghiệp. | Cần cơ chế MDM/backend và giới hạn offline, có thể không tức thời. |

Không có quy tắc chung luôn “giữ” hoặc luôn “xóa”. Bài kiểm thử phải dùng **chính sách đã được sản phẩm phê duyệt**, đồng thời chứng minh không lộ dữ liệu chéo.

## 7. Android: thiết kế SessionCoordinator và account-scoped UI

### 7.1. Dùng trạng thái bất biến không mang secret

Ví dụ Kotlin:

~~~kotlin
data class AccountScope(
    val accountId: String,
    val tenantId: String
)

sealed interface AuthUiState {
    data object Restoring : AuthUiState
    data object SignedOut : AuthUiState
    data class Active(
        val scope: AccountScope,
        val generation: Long
    ) : AuthUiState
    data class ReauthRequired(
        val reason: String
    ) : AuthUiState
    data class OfflineLimited(
        val scope: AccountScope,
        val generation: Long
    ) : AuthUiState
}

class AuthStateHolder {
    private val _state =
        MutableStateFlow<AuthUiState>(AuthUiState.Restoring)
    val state: StateFlow<AuthUiState> = _state.asStateFlow()

    private var generation = 0L

    // Chỉ gọi từ một owner/dispatcher được kiểm soát,
    // sau khi backend xác nhận session và scope.
    fun activateVerified(scope: AccountScope) {
        generation += 1
        _state.value = AuthUiState.Active(scope, generation)
    }

    fun signOutLocally() {
        generation += 1
        _state.value = AuthUiState.SignedOut
    }
}
~~~

**Đây là kiểu minh họa**, không phải SessionCoordinator production: các method trên giả định chỉ được gọi trong **một actor/dispatcher owner có serialization**, nếu nhiều threads gọi thì cần Mutex/atomic bảo vệ generation và state transition. **Không đưa access token vào AuthUiState** vì state có thể bị collect, debug hoặc lưu trong UI inspection tools. Session secret nằm ở auth layer/store riêng.

Trong sản phẩm, state transition cần phối hợp **secure token storage, account-scoped data access, worker cancellation/scheduling và back-stack clearing**; không tự coi gọi activateVerified là một bước xác thực server.

### 7.2. Compose chỉ render dữ liệu đúng account scope

~~~kotlin
@Composable
fun AccountScreen(
    authState: AuthUiState,
    onLoginRequested: () -> Unit,
    onReauthRequested: () -> Unit,
    onOpenReports: (AccountScope) -> Unit
) {
    when (authState) {
        AuthUiState.Restoring ->
            CircularProgressIndicator()
        AuthUiState.SignedOut ->
            Button(onClick = onLoginRequested) {
                Text("Đăng nhập")
            }
        is AuthUiState.ReauthRequired ->
            Button(onClick = onReauthRequested) {
                Text("Đăng nhập lại")
            }
        is AuthUiState.OfflineLimited ->
            Text("Đang ở chế độ ngoại tuyến giới hạn")
        is AuthUiState.Active ->
            Button(
                onClick = { onOpenReports(authState.scope) }
            ) {
                Text("Xem biên bản được phép")
            }
    }
}
~~~

**Snippet UI** cần có imports Compose và owner thực cho navigation. **onOpenReports** không được biến accountId/tenantId truyền từ UI thành quyền server; repository phải sử dụng context phiên đã được xác nhận và backend kiểm tra quyền. Tình huống OfflineLimited cần một luồng UI riêng: **chỉ mở các tài nguyên mà offline policy cho phép**, không dùng button trên làm bằng chứng.

### 7.3. Chuyển tài khoản và Flow danh sách

~~~kotlin
data class ScopedReports(
    val scope: AccountScope?,
    val generation: Long?,
    val reports: List<ReportSummary>
)

val reportsForCurrentAccount: Flow<ScopedReports> =
    authStateHolder.state.flatMapLatest { auth ->
        when (auth) {
            is AuthUiState.Active ->
                reportRepository.observeReports(auth.scope)
                    .map { items ->
                        ScopedReports(
                            auth.scope,
                            auth.generation,
                            items
                        )
                    }
            else ->
                flowOf(ScopedReports(null, null, emptyList()))
        }
    }
~~~

**ReportSummary/reportRepository** là các kiểu giả định. **flatMapLatest** chuyển nguồn dữ liệu khi account đổi; màn hình chỉ render snapshot khớp current generation. Nếu callback sử dụng API cũ không hợp tác cancellation, kiểm tra generation tại callback và điểm ghi cache. Repository phải có query phân vùng theo **account/tenant**, không chỉ lọc ở UI sau khi đã tải toàn bộ dữ liệu.

### 7.4. Lifecycle-aware collection trên Android

Với Fragment:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

Với Compose có thể dùng **collectAsStateWithLifecycle()** ở nơi render. Nhưng lifecycle-aware collection **không tự giải quyết quyền truy cập**: nếu một ViewModel cũ giữ dữ liệu A trong state và người dùng đã đổi sang B, nó vẫn có thể phát ảnh/tên A khi được collect lại. State holders phải **reset/re-scope** theo session generation và tách navigation back stack hoặc view models theo yêu cầu bảo mật.

### 7.5. Session bảo vệ và KeyStore

Sơ đồ tầng đề xuất:

~~~text
Android UI / ViewModel
    -> AuthCoordinator (state, generation)
        -> Auth API / credential provider
        -> ProtectedTokenStore (Keystore-based design)
    -> AccountScopedRepository
        -> Room tables + encrypted attachments (theo policy)
        -> WorkManager outbox
~~~

**Không dùng rememberSaveable, SavedStateHandle, Bundle, Intent extras hay WorkManager Data để mang refresh token**. Trong cấu trúc ứng dụng, token có thể được đọc từ store bảo vệ trong đúng auth service khi gửi request; tên account/tenant, generation và trạng thái UI không nhạy cảm bằng token nhưng vẫn cần giảm thu thập/log.

### 7.6. Kiểm thử khôi phục trên Android

Tối thiểu cần:

- **Activity recreation:** màn hình không gửi lại login/refresh vô điều kiện khi đổi orientation.
- **Fragment view recreation:** binding cũ không còn, collector mới render đúng state.
- **Process death:** xóa state memory thật và khởi chạy lại; token được đọc hoặc bị từ chối theo secure store/offline policy.
- **Restore khi token hết hạn:** refresh có kiểm soát hoặc vào ReauthRequired, không tự render cache bảo vệ.
- **Logout rồi relaunch:** secure store không còn secret phiên đã logout và UI không tự Active.
- **Đổi A→B khi worker chạy:** worker cũ không dùng active token B cho queue A.
- **Backup/restore hoặc khóa Keystore không khả dụng:** không crash hoặc tự bypass bảo vệ.

Với mỗi ca ghi rõ sử dụng emulator/device nào, cấu hình OS, app signing, loại thao tác đã thực hiện và bằng chứng DB/session/server, không chỉ screenshot màn hình đăng nhập.

## 8. Android: race khi refresh token và retry API

### 8.1. Vì sao có thể refresh hai lần?

~~~text
T0: Access token A hết hạn.
T1: GET /reports và GET /photos cùng trả 401.
T2: Request 1 bắt đầu refresh với refresh token R1.
T3: Request 2 cũng bắt đầu refresh với R1.
T4: Server áp dụng refresh token rotation, R1 chỉ dùng hợp lệ một lần.
T5: Request 2 bị từ chối; client có thể lầm tưởng phiên đã bị thu hồi.
~~~

Với rotation có cơ chế phát hiện reuse, một refresh trùng có thể bị đánh giá là dấu hiệu xâm phạm và **thu hồi token family** tùy policy. Do đó cần một cơ chế **single-flight refresh** theo phiên, đồng thời backend phải có hợp đồng rõ về reuse/grace/revocation.

### 8.2. Một cách mô hình hóa refresh có Mutex

~~~kotlin
class SessionRefreshCoordinator(
    private val store: ProtectedSessionStore,
    private val authApi: AuthApi
) {
    private val refreshMutex = Mutex()

    suspend fun refreshIfStillCurrent(
        observed: SessionSnapshot
    ): SessionSnapshot? {
        refreshMutex.lock()
        try {
            val latest = store.read() ?: return null

            // Nếu account đã đổi/logout, không refresh session cũ.
            if (latest.generation != observed.generation ||
                latest.scope != observed.scope
            ) {
                return null
            }

            // Một request khác đã refresh rồi.
            if (latest.accessTokenVersion > observed.accessTokenVersion) {
                return latest
            }

            val rotated = authApi.refresh(latest.refreshToken)

            // Sau network await phải kiểm tra lại trạng thái có thể
            // bị logout/switch bởi các đường không dùng mutex.
            return store.replaceIfGenerationMatches(
                expected = observed.generation,
                newSession = rotated
            )
        } finally {
            refreshMutex.unlock()
        }
    }
}
~~~

**Mã minh họa hợp đồng**, giả định ProtectedSessionStore, AuthApi, SessionSnapshot và compare-and-replace được xây dựng. Tất cả **logout/switch/session write** phải phối hợp với cùng cơ chế đồng bộ hoặc atomic generation check ở secure store; nếu không, chỉ khóa refreshMutex mà bỏ qua writer khác là chưa đủ.

**Giới hạn:** đoạn này giữ Mutex trong khi gọi network, nên các refresh cùng phiên phải đợi nhau. Cần timeout/cancellation hợp lý, không giữ mutex trên main thread bằng blocking wait. Với throughput cao có thể dùng **shared in-flight Deferred/Task** hoặc cơ chế single-flight không khóa lâu; nhưng vẫn phải xử lý logout, lỗi, token rotation và lỗi refresh bị hủy. **Một Mutex process không thay thế cơ chế rotation/replay prevention ở server**, đặc biệt nếu nhiều process/thiết bị cùng dùng credential.

### 8.3. Không retry mọi 401 vô hạn

Quy trình interceptor/authenticator ở tầng HTTP cần có giới hạn:

~~~text
API request -> 401
   -> Nếu request chưa thử refresh và session còn cùng generation:
        single-flight refresh
        nếu refresh thành công -> thử lại có giới hạn
        nếu refresh bị revoke/invalid -> ReauthRequired
   -> Nếu vẫn 401 -> dừng retry, phát lỗi đúng policy
~~~

Nếu một HTTP client dùng **OkHttp Authenticator**, cần tránh:

- Gọi **runBlocking trên UI**; Authenticator là đường network callback, vẫn cần kiểm soát thread.
- Dùng token mới của B để replay request tạo dưới A.
- Ghi Authorization/refresh token vào network logs hoặc crash telemetry.
- Gọi lại API vô hạn vì server trả 401 liên tục.
- Để nhiều request cùng dùng một refresh token bị rotate.

**Không xử lý 403 bằng cách refresh token lặp lại** nếu 403 thể hiện quyền đã bị thu hồi; backend phải có error contract đủ phân biệt.

### 8.4. Worker là người dùng phiên, không phải chủ phiên

Một **CoroutineWorker** xử lý event E-A-T1-R101 cần lấy authorization context phù hợp với **scope của event**. Ví dụ khung:

~~~kotlin
suspend fun syncOne(event: OutboxEvent): SyncOutcome {
    val session = sessionProvider.validSessionFor(event.scope)
        ?: return SyncOutcome.AuthRequired

    if (session.scope != event.scope) {
        return SyncOutcome.AuthRequired
    }

    val response = api.sync(
        authorization = session.accessToken,
        event = event
    )

    return repository.applyServerResultIfScopeAndRevisionMatch(
        event = event,
        sessionGeneration = session.generation,
        response = response
    )
}
~~~

**Kiểu OutboxEvent/SyncOutcome/sessionProvider/api là giao diện minh họa.** Một event có thể tồn tại sau khi A logout hoặc A mất quyền: tùy chính sách phải **giữ ở AUTH_REQUIRED/ACCESS_REVOKED**, không lấy phiên B hiện tại rồi gửi. Để xử lý nhiều account nền, cần thiết kế chủ động cho từng account và sự cho phép của người dùng; không tự giữ mọi refresh token sau logout.

### 8.5. Idempotency và thu hồi phải kiểm tra ở server

Nếu worker đã gửi request A trước khi revoke, nhưng server commit sau khi admin thay quyền, việc có được commit hay không phụ thuộc **thời điểm server thực hiện authorization/transaction**. Hãy thiết kế bài test:

1. Worker giữ request trước gateway.
2. Admin revoke role.
3. Thả request và xem server authorization tại điểm xử lý.
4. Kiểm tra DB/audit và response.
5. Nếu request đã được ủy quyền/commit trước revoke, định nghĩa rõ semantics; không tạo ra yêu cầu “quay ngược thời gian” mâu thuẫn.

**Server luôn là nguồn xác nhận hiệu ứng ghi và quyền.** Client token cache, UI visibility và worker retry đều không thể chứng minh một tác vụ đã được thực thi trong phạm vi cho phép nếu thiếu kiểm tra backend.

## 9. iOS: actor, MainActor, Keychain và nhiều scene

### 9.1. Một SessionCoordinator dùng Swift actor

Swift **actor** giúp cô lập state đang thay đổi, còn **@MainActor** phù hợp với state hiển thị của SwiftUI/UIKit. Ví dụ thiết kế:

~~~swift
import Foundation

struct IdentityScope: Sendable, Equatable {
    let accountID: String
    let tenantID: String
}

struct ActiveIdentity: Sendable {
    let scope: IdentityScope
    let generation: UInt64
}

struct SessionSecret: Sendable {
    let accessToken: String
    let refreshToken: String
}

struct StoredSession: Sendable {
    let scope: IdentityScope
    let secrets: SessionSecret
}

enum SessionProblem: Error {
    case missingSession
    case superseded
}

protocol RefreshService: Sendable {
    func rotate(_ secret: SessionSecret) async throws -> SessionSecret
}

actor SessionCoordinator {
    private var generation: UInt64 = 0
    private var current: StoredSession?

    // Chỉ gọi với phiên đã được backend xác minh.
    func activateVerified(_ session: StoredSession) -> ActiveIdentity {
        generation += 1
        current = session
        return ActiveIdentity(
            scope: session.scope,
            generation: generation
        )
    }

    func signOutLocally() {
        generation += 1
        current = nil
    }

    func currentIdentity() -> ActiveIdentity? {
        guard let current else { return nil }
        return ActiveIdentity(
            scope: current.scope,
            generation: generation
        )
    }

    func refresh(using service: any RefreshService) async throws {
        guard let previous = current else {
            throw SessionProblem.missingSession
        }
        let expectedGeneration = generation

        let newSecret = try await service.rotate(previous.secrets)

        // Actor có thể nhận sự kiện logout/switch trong lúc await.
        guard generation == expectedGeneration,
              current?.scope == previous.scope else {
            throw SessionProblem.superseded
        }
        current = StoredSession(
            scope: previous.scope,
            secrets: newSecret
        )
    }
}
~~~

**Đây là ví dụ state trong memory, chưa phải implementation production.** SessionSecret chứa bí mật chỉ nên được dùng bên trong auth layer, **không gửi tới SwiftUI view, UserDefaults, os.Logger hoặc analytics**. Production cần Keychain storage, token rotation atomic, chính sách logout/restore và error handling. **Actor vẫn có reentrancy tại await**; guard generation ngăn kết quả refresh A ghi đè B, nhưng nhiều lời gọi refresh **cùng generation** vẫn có thể chạy xen nhau. Cần **single-flight in-flight Task** hoặc coordination policy, cùng backend rotation/reuse detection.

### 9.2. State UI của SwiftUI nên không chứa token

~~~swift
import SwiftUI

enum AuthPresentation: Equatable {
    case restoring
    case signedOut
    case active(accountLabel: String)
    case offlineLimited
    case reauthRequired
}

@MainActor
final class AuthScreenModel: ObservableObject {
    @Published private(set) var presentation: AuthPresentation = .restoring

    func showSignedOut() {
        presentation = .signedOut
    }

    func showVerifiedAccount(label: String) {
        presentation = .active(accountLabel: label)
    }
}

struct RootView: View {
    @ObservedObject var model: AuthScreenModel

    var body: some View {
        Group {
            switch model.presentation {
            case .restoring:
                ProgressView("Đang kiểm tra phiên")
            case .signedOut:
                Text("Cần đăng nhập")
            case .active(let label):
                Text("Tài khoản: " + label)
            case .offlineLimited:
                Text("Chỉ truy cập nội dung ngoại tuyến được phép")
            case .reauthRequired:
                Text("Phiên cần được xác thực lại")
            }
        }
    }
}
~~~

**Đây là code trình bày**, không tự xác minh backend. **showVerifiedAccount** chỉ được gọi sau khi auth layer đã có phiên được chấp nhận và active scope đúng. Một nhãn tài khoản có thể là dữ liệu cá nhân; không dùng nó như log hoặc ID phân quyền.

### 9.3. URLSession callback đến sau khi người dùng đổi account

~~~swift
@MainActor
func applyReportResponse(
    reportID: String,
    responseScope: IdentityScope,
    expected: ActiveIdentity,
    result: ReportSummary
) {
    // activeIdentity và selectedReportID thuộc cùng owner MainActor.
    guard activeIdentity?.generation == expected.generation,
          activeIdentity?.scope == expected.scope,
          responseScope == expected.scope,
          selectedReportID == reportID else {
        return
    }
    displayedReport = result
}
~~~

**Snippet giả định** các thuộc tính activeIdentity/selectedReportID/displayedReport tồn tại trong owner UI và ReportSummary thuộc scope xác định. Do không có suspension trong vùng check-then-assign trên MainActor, callback cũ không thể chen vào giữa phép so generation và cập nhật view state trong cùng actor execution. **Repository vẫn phải phân vùng cache/kiểm tra scope**; phía server vẫn thực thi authorization. Không tự chuyển một DTO của account A sang B chỉ bằng cách gán reportID mới.

### 9.4. Keychain: lưu credential và các điều kiện không khả dụng

Ví dụ thao tác lưu một secret thử (đã được cấp bởi backend) vào Keychain:

~~~swift
import Security
import Foundation

func saveSessionSecret(
    service: String,
    account: String,
    tokenData: Data
) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: service,
        kSecAttrAccount as String: account
    ]

    // Minh họa upsert: xóa item cũ theo đúng key riêng của app.
    let existing = SecItemDelete(query as CFDictionary)
    guard existing == errSecSuccess ||
          existing == errSecItemNotFound else {
        throw NSError(domain: NSOSStatusErrorDomain, code: Int(existing))
    }

    var attributes = query
    attributes[kSecValueData as String] = tokenData
    attributes[kSecAttrAccessible as String] =
        kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly

    let status = SecItemAdd(attributes as CFDictionary, nil)
    guard status == errSecSuccess else {
        throw NSError(domain: NSOSStatusErrorDomain, code: Int(status))
    }
}
~~~

**Chỉ minh họa API Keychain**, không phải thiết kế upsert giao dịch hoàn hảo: xóa rồi thêm có một khoảng trống nếu ghi mới thất bại; production có thể dùng **SecItemUpdate/logic phiên bản, migration và xử lý lỗi** phù hợp. **AfterFirstUnlockThisDeviceOnly** là ví dụ thuộc tính khả dụng; nó có trade-off giữa background access và bảo vệ dữ liệu khi thiết bị chưa mở khóa, không thích hợp cho mọi threat model. **service/account phải thuộc namespace ứng dụng được xác minh**, không lấy tùy ý từ server response làm khóa phân vùng.

**Không dùng account là email đầy đủ trong logs** khi báo lỗi Keychain. Một số lỗi truy cập Keychain là do trạng thái khóa thiết bị, entitlement hoặc migration, không phải bằng chứng session đã bị thu hồi trên server.

### 9.5. Multiple scenes và UIKit

Trên iPad, scene A có thể mở R-101 thuộc T1, scene B mở dashboard T2. Nếu người dùng đổi **active account toàn app**, cần xác định:

- App cho phép **mỗi scene một account riêng** hay chỉ có một account toàn app?
- Các SessionCoordinators/Keychain và repository scopes tương ứng có tách không?
- Khi account toàn app đổi, scene còn lại có được **invalidate** và trở về trạng thái an toàn không?
- Một callback tải ảnh từ scene A có thể ghi vào shared singleton/currentReport của B không?
- Scene storage chứa route cũ có được mở lại trước auth restore không?

**Không giữ một UINavigationController/ViewController hoặc UIWindowScene cũ trong auth singleton** để điều hướng sau logout. Dùng state events và owner scene hiện tại, hoặc một root coordinator đã được thiết kế cho multi-scene.

### 9.6. iOS background URLSession và app extension

Upload ảnh có thể tiếp tục trong bối cảnh **background URLSession** theo hợp đồng OS. Callback hoàn tất sau khi người dùng đã logout/đổi tenant không được đánh dấu ảnh của B đã đồng bộ. Gắn task với **outbox event, account scope, revision/requestId** trong persistent store, kiểm tra lại lúc xử lý callback.

Nếu app dùng widget, Share Extension hoặc App Group shared storage, cần xem **Keychain access groups, shared containers và security boundaries**. Không giả định mọi extension được phép dùng refresh token giống app chính; chỉ cấp đúng quyền và phạm vi cần thiết.

## 10. Đăng nhập mới, OAuth/OIDC và SSO khi chuyển tài khoản

### 10.1. Đừng đồng nhất account chooser với authorization

Password AutoFill/Android Credential Manager/iOS AuthenticationServices có thể giúp người dùng chọn mật khẩu, passkey hoặc phương thức đăng nhập. Nhưng sau khi một credential được chọn, backend vẫn phải **xác minh** và cấp session đúng account/tenant. Khi chuyển sang B, app không được tự gán B chỉ vì người dùng bấm một ô trong danh sách account nếu provider thực tế trả credential của A.

Với passkey, server phải xác minh **WebAuthn assertion/challenge/origin/relying party**, rồi xác định subject. Với password, server phải xác minh password và các bước MFA theo chính sách. **Local biometric unlock** không tự là đăng nhập online.

### 10.2. App dùng OAuth 2.0 / OpenID Connect

Nếu FieldNotes đăng nhập qua một identity provider bên ngoài, ứng dụng native thường dùng **Authorization Code Flow với PKCE** qua user agent/system browser thích hợp (chẳng hạn Android Custom Tabs/giải pháp AppAuth, iOS ASWebAuthenticationSession) theo khuyến nghị hiện hành, kết hợp:

- **state** chống CSRF/nhầm authorization response.
- **PKCE code verifier/challenge** ràng buộc authorization code với phiên đăng nhập khởi tạo.
- **nonce** và ID token validation đúng OIDC khi sử dụng.
- **Redirect URI** được đăng ký và kiểm tra scheme/host/path, không đưa token thô vào telemetry/deep link logs.
- **Issuer/audience/expiry/signature** được backend/client xác minh theo loại token và trust model.
- **Account binding**: subject được trả về phải là danh tính được phép trở thành active account sau khi hoàn tất switch.

**Không tự sửa một OAuth redirect để “nhảy thẳng vào B”** nếu IdP vẫn còn phiên SSO của A. Trong trường hợp provider hỗ trợ, có thể yêu cầu lựa chọn tài khoản/re-authentication theo tham số chuẩn được IdP thực thi; nhưng **prompt behavior không giống nhau giữa providers**. App vẫn phải xác minh subject thực tế sau callback.

### 10.3. Multi-account và SSO cookie

Một người dùng có thể:

1. Đăng nhập A qua browser SSO.
2. Logout khỏi FieldNotes nhưng browser vẫn còn IdP session A.
3. Bấm “Thêm tài khoản B”.
4. IdP tự đăng nhập lại A do cookie/session còn hiệu lực.

Nếu app chỉ xem việc callback thành công là “B đã thêm”, sẽ trộn dữ liệu. Cần so **subject/account identity** từ kết quả đã xác minh, và yêu cầu người dùng lựa chọn lại khi kết quả không khớp ý định. Logout local không mặc định xóa session ở system browser, và app không nên xóa cookie của ứng dụng khác.

### 10.4. Step-up authentication và quyền nhạy cảm

Một thao tác như **xuất toàn bộ biên bản, chuyển quyền quản trị hoặc đổi thông tin bảo mật** có thể cần xác thực lại/step-up theo chính sách. UI có thể yêu cầu passkey/MFA/credential, nhưng kết quả chỉ có giá trị khi backend **xác minh sự kiện step-up và quyết định scope/thời hạn**.

Không dùng một biến **biometricSucceeded=true** trong view model để vượt qua API authorization. Nếu có token/claim mới cho step-up, quản lý lifetime, audience và không gửi nó vào log.

### 10.5. Thu hồi quyền có thể xảy ra ngay trong luồng OAuth

Một login mới có thể thành công ở IdP nhưng backend FieldNotes từ chối membership T1 vì quản trị viên vừa thu hồi. Khi đó:

- Không hiển thị danh sách R-101 đã cache.
- Không tự xem user có account IdP là đủ để vào tenant T1.
- Nếu user vẫn thuộc T2, có thể cho chọn T2 theo business policy.
- Nếu không có quyền tenant nào, hiển thị trạng thái **access restricted** kèm hướng hỗ trợ, không lặp login vô hạn.

## 11. Backend contract: nơi kiểm chứng thu hồi và phân quyền

### 11.1. Những API cần có hợp đồng kiểm thử rõ

Một hệ thống có thể định nghĩa các API **minh họa**, không phải chuẩn bắt buộc:

| API/hoạt động | Đầu vào chính | Đầu ra/điều kiện cần thiết |
| --- | --- | --- |
| **Login/token exchange** | Credential đã được xác thực, PKCE/code hoặc proof phù hợp. | Session gắn subject, device/tenant theo policy, hạn dùng và quyền tối thiểu. |
| **Refresh** | Refresh credential hợp lệ cho một session. | Token rotation/expiry và phản hồi theo policy nếu bị revoke/reuse. |
| **Current session** | Access token hoặc session cookie hợp lệ. | Account, tenant context cho phép, trạng thái phiên, thời hạn/capabilities tối thiểu. |
| **Current permissions** | Subject/tenant/resource theo auth context. | Capabilities có phiên bản/thời điểm; không tiết lộ dữ liệu tenant khác. |
| **Resource GET/PATCH/DELETE** | Credential và resource ID/revision. | Backend thực thi object-level authorization ở từng request. |
| **Revoke session(s)** | Yêu cầu từ người có quyền/admin. | Xác nhận revoke và mốc hiệu lực theo SLA, có audit. |
| **Change membership/role** | Admin có quyền cùng tài nguyên mục tiêu. | Permission revision tăng, các request tiếp theo bị điều chỉnh. |
| **Sync status/idempotency lookup** | RequestId được xác thực với đúng user/tenant. | Kết quả xử lý trong phạm vi và quyền, không cho tra ID của người khác. |

**Không hiển thị refresh token hay account secrets trong response debug hoặc log**. Các mã trạng thái/error code nên đủ để client phân biệt **session_rejected, permission_revoked, conflict và transient_failure** mà không tiết lộ cấu trúc nội bộ.

### 11.2. Object-level authorization là điểm kiểm tra quan trọng nhất

Giả sử R-101 thuộc tenant T1. Những trường hợp backend phải từ chối:

~~~text
Authenticated A/T2 -> GET /reports/R-101    [không có quyền T1]
Authenticated B/T1 -> GET /reports/R-101    [không có quyền resource]
Authenticated A/T1 -> PATCH /reports/R-101  [đã bị thu hồi EDIT]
Authenticated A/T1 -> GET /photos/P-01     [photo thuộc report không được xem]
~~~

**Không chỉ bảo vệ /reports rồi bỏ quên /photos, /exports, /search, /download, /sync-status**. Nếu một ảnh được tải qua signed URL, URL đã phát có thể còn khả năng truy cập cho tới khi hết hạn hoặc bị thu hồi theo object-storage policy. Cần kiểm thử cả khả năng thu hồi **đường dẫn tải tệp** chứ không chỉ API tạo URL.

### 11.3. Quyền có thể thay đổi trong lúc request đang chạy

~~~mermaid
sequenceDiagram
    actor A as Người dùng A
    participant API as API Server
    participant ADMIN as Admin
    participant DB as Database
    A->>API: PATCH R-101 với session hợp lệ
    API->>DB: Bắt đầu xử lý / kiểm tra quyền
    ADMIN->>DB: Thu hồi quyền EDIT của A
    DB-->>API: Trạng thái quyền/version mới
    API->>DB: Kiểm tra điều kiện commit theo contract
    DB-->>API: Commit hoặc từ chối có kiểm soát
    API-->>A: ACK/403/409 theo kết quả thực
~~~

Mức bảo đảm phụ thuộc nơi ứng dụng **kiểm tra quyền trong transaction**, hiệu lực revocation và cơ chế consistency giữa các service. Nếu policy yêu cầu “mọi commit sau revoke phải bị chặn”, cần thiết kế **serialization/version check** tại điểm commit; kiểm tra một lần lúc request bắt đầu rồi chờ 30 giây có thể chưa đủ.

**Kiểm thử phải chỉ rõ mốc thời gian**: quyền bị thu hồi lúc nào, request vượt qua bước authorization lúc nào và transaction commit lúc nào. Không mô tả “đã revoke trước khi response về” như bằng chứng request chắc chắn trái phép.

### 11.4. Quyền từ token claims có thể stale

Nếu token chứa role=EDITOR tới 10 phút nữa nhưng admin vừa chuyển A thành VIEWER:

- Backend chỉ tin **role claim cũ** có thể vẫn cho sửa trong cửa sổ đó.
- Backend query **role/membership hiện hành** hoặc version/capability store có thể chặn sớm hơn.
- Cache permission trong service có TTL/invalidation; cần xác định **độ trễ thu hồi tối đa**.
- Client cập nhật UI sau push/revalidation, nhưng không quyết định quyền backend.

Một yêu cầu kiểm thử nên nêu:

~~~text
Given A has EDIT_REPORT at t0.
When admin revokes EDIT_REPORT at t1.
Then PATCH R-101 after effective revocation deadline
must be rejected even with a previously valid access token.
~~~

Nếu backend chưa có deadline/contract, đây là **khoảng trống yêu cầu**, không thể đóng bằng UI test.

### 11.5. Session revocation và session list

Một chức năng **Quản lý thiết bị đã đăng nhập** thường cần danh sách session với metadata vừa đủ: thời điểm gần đây, loại thiết bị ở mức cần thiết và thao tác revoke. Không dùng danh sách này để lộ IP/vị trí chính xác tùy tiện.

Khi user revoke D1 từ D2, test:

1. D2 có quyền gọi revoke D1.
2. D1 không thể refresh kể từ mốc hiệu lực.
3. API protected trên D1 bị chặn theo cơ chế access-token/session.
4. D2 còn hoạt động nếu không có chính sách revoke-all.
5. Bản ghi session/audit server phản ánh đúng thao tác.
6. D1 không tự mở lại quyền từ session local cũ sau process death.

### 11.6. Rate limit, audit và quyền của quản trị viên

Các endpoint login/refresh/revoke/admin đều cần **rate limit, abuse protections, audit có phân quyền và cơ chế chống enumerate** phù hợp. Một người dùng bình thường không được revoke session của người khác bằng cách đổi một ID trong URL; admin cũng cần được xác minh thẩm quyền với tenant mục tiêu.

Audit có thể cần user ID/session ID để phục vụ điều tra, nhưng phải là **kho audit được bảo vệ riêng**, không trộn token thô hoặc dữ liệu khách hàng vào network debug logs. Một request ID ngẫu nhiên không thay thế kiểm toán quyền.

## 12. Offline-first: giữ dữ liệu đã lưu nhưng không vượt quyền đã bị thu hồi

### 12.1. Ba trạng thái ngoại tuyến khác nhau

| Trạng thái | Có thể cho phép | Không được suy diễn |
| --- | --- | --- |
| **Phiên online hợp lệ, tạm offline** | Lưu local draft và xem cache đã cấp theo chính sách. | Không mặc định mọi cache có quyền truy cập vô hạn. |
| **Session online hết hạn nhưng offline policy còn hợp lệ** | Có thể mở bản dữ liệu được phép theo điều kiện/khóa cục bộ. | Không coi local unlock là refresh server token. |
| **Đã nhận revoke quyền hoặc account-disabled** | Khóa/xóa nội dung liên quan theo policy, báo trạng thái thích hợp. | Không giữ UI “vẫn có quyền” chỉ vì token chưa hết hạn. |

**Trường hợp nguy hiểm:** thiết bị offline không thể biết server vừa thu hồi quyền. Không có thiết kế nào bảo đảm tuyệt đối **thu hồi tức thì khi không có liên lạc** với một bản sao dữ liệu mà ứng dụng đã cấp trước đó. Muốn giới hạn rủi ro, đặt **offline lease/expiry có policy**, mã hóa dữ liệu và yêu cầu revalidation định kỳ; hoặc không cung cấp dữ liệu nhạy cảm đó ngoại tuyến.

### 12.2. Đặt ra offline access policy tường minh

Một chính sách có thể nêu:

~~~text
Eligible data: chỉ draft/reports đã được cấp và lưu local.
Bound identity: account A + tenant T1 + thiết bị/app installation.
Local unlock: theo mức dữ liệu và chính sách tổ chức.
Maximum offline window: do sản phẩm/security quy định.
On window expiry: khóa dữ liệu tới khi online revalidate.
On known revocation: hạn chế ngay theo policy.
On process restart: đọc policy/secret từ bảo vệ local, không lấy từ UI.
~~~

**Tham số thời gian không được tự bịa**: nếu đội bảo mật chưa quyết định cửa sổ offline, hãy ghi yêu cầu còn mở, không mặc định 7/30 ngày hoặc “vô hạn”. Nếu có nguy cơ người dùng chỉnh giờ máy, cần đánh giá **clock rollback, monotonic time khi còn process, last-seen server time và chống thao túng** theo threat model; đồng hồ trên một thiết bị do người dùng kiểm soát không đủ chứng minh mọi trường hợp chống rollback.

### 12.3. Outbox phải có owner bất biến

~~~text
OutboxEvent:
  eventId: random opaque
  ownerAccountId: A
  tenantId: T1
  localReportId: local-R101
  revision: 7
  idempotencyKey: stable opaque
  status: QUEUED | IN_FLIGHT | AUTH_REQUIRED | ACCESS_REVOKED | ACKED
~~~

**Không thay ownerAccountId/tenantId theo active account mới**. Nếu A logout/B login, event vẫn thuộc A/T1. Một worker chỉ lấy session A có hiệu lực theo policy mới được gửi. Nếu A đã mất quyền, server có thể trả 403; worker không tạo vòng retry vô hạn, và xử lý bản nháp theo hợp đồng (cách ly, khóa, cho export bởi người có quyền hoặc xóa).

### 12.4. ACK cũ không làm mất phiên bản mới

~~~text
T0: R-101 revision 7, worker gửi upload v7 dưới session A/T1.
T1: User sửa thành revision 8, repository commit và queue v8.
T2: Admin thu hồi quyền EDIT_REPORT.
T3: Server trả ACK v7 hoặc 403 cho v8 tùy thời điểm xử lý.
T4: Worker phải kiểm tra event/revision/permission trước khi cập nhật.
~~~

Không đặt trạng thái R-101 là SYNCED chỉ vì nhận ACK v7 khi revision 8 chưa được xác nhận. **Server ACK đúng revision và hiệu ứng nghiệp vụ** là nguồn xác nhận; client không thể biến 403 của v8 thành “đã đồng bộ” để xóa hàng đợi.

### 12.5. Lưu ảnh và tệp sau khi đổi account

Ảnh FieldNotes không chỉ nằm trong database:

- **URI/file path** có thể được người dùng chia sẻ hoặc cấp temporary URI permission.
- **Thumbnails** có thể nằm trong cache của Coil/Glide/Kingfisher/URLCache.
- **Metadata/EXIF** có thể mang tọa độ hoặc tên thiết bị.
- **Signed download URL** có thể còn hiệu lực sau khi quyền trong app bị thu hồi.
- **Background upload task** có thể tiếp tục khi màn hình đã đóng.

Khi chuyển A→B, cần thử **mở trực tiếp ảnh bằng URI/cache key cũ**, widget/notification, file provider, và các tác vụ background. Không chỉ thử màn hình danh sách.

### 12.6. Tình huống quyền bị thu hồi khi đang offline

**Kịch bản có mốc thời gian rõ:**

~~~text
t0: A/T1 tải R-101, được quyền đọc và lưu offline.
t1: D1 mất kết nối.
t2: Admin revoke quyền đọc R-101 tại server.
t3: D1 vẫn offline và có bản sao được cấp trước t2.
t4: D1 kết nối lại; refresh/permission revalidation thực hiện.
t5: D1 thử xem và gửi dữ liệu của R-101.
~~~

Điều cần kiểm chứng:

- Tại **t3**, hành vi phụ thuộc offline policy: khóa sớm theo offline lease hoặc vẫn cho xem bản dữ liệu được phép trong khoảng giới hạn; không thể giả vờ D1 đã nhận revoke.
- Sau **t4**, quyền phải được cập nhật và dữ liệu local bị xử lý theo policy.
- Tại **t5**, backend phải từ chối API không còn quyền; UI không được hiển thị dữ liệu cũ như đã xác nhận quyền mới.
- Nếu có **outbox ghi chưa gửi**, giữ trạng thái/khóa hoặc xử lý theo hợp đồng, không âm thầm gửi bằng B.

## 13. Tương tác đa nền tảng và bridge authentication

### 13.1. Flutter và React Native

Ứng dụng đa nền tảng có thể có **AuthProvider/session store chung**, nhưng Android và iOS vẫn có:

- Cách bảo vệ token khác nhau (**Keystore/Keychain**, backup/accessibility).
- Hạn chế **background execution** khác nhau (WorkManager/BGTask/background URLSession).
- **OAuth redirects/SSO browser sessions** và passkey UI theo hệ điều hành.
- Lifecycle/screen stack khác nhau khi app được khôi phục.
- Tương tác với hệ thống **push, notification, storage, widget/extension** khác nhau.

Không chỉ test một màn hình Flutter/RN ở Android rồi tuyên bố Keychain và iOS scene restore an toàn. Một plugin lưu token cần được review theo **cấu hình iOS/Android thực**, cách mã hóa/lưu, backup, logout và tình huống khóa thiết bị.

### 13.2. Session generation trong state manager

Mẫu logic framework-agnostic:

~~~text
onVerifiedLogin(subject, tenant, session):
    generation += 1
    replace protected session
    invalidate previous account UI controllers/queries
    publish Active(subject, tenant, generation)

onLogoutOrSwitch():
    generation += 1
    stop privileged UI operations in previous scope
    clear/lock session and data by policy
    publish SignedOut/Switching

onAsyncResult(result, expectedGeneration, expectedScope):
    if current.generation != expectedGeneration: ignore for UI
    if current.scope != expectedScope: ignore for UI
    otherwise pass to scoped repository/state owner
~~~

Trong React Native, **Promise/fetch** có thể trả sau khi component unmount; trong Flutter, **Future** có thể hoàn tất sau dispose. Cần kiểm tra owner còn sống, generation/scope và trạng thái storage. **AbortController/Future cancellation nếu hỗ trợ không chứng minh server chưa xử lý request ghi**.

### 13.3. WebView và cookies

Một ứng dụng hybrid có thể đăng nhập bằng web session trong WebView và native token riêng cho API. Nếu đổi B:

1. WebView có còn **cookie A** không?
2. Native API token có thuộc **B** không?
3. Nếu WebView mở lại route cũ, backend có kiểm tra đúng session web không?
4. Thoát web có làm native API logout không, và ngược lại?
5. Có một luồng SSO khiến tài khoản A tự được chọn lại ngoài ý định người dùng không?

Cần một **hợp đồng đăng nhập/đăng xuất nhất quán** giữa web/native, tránh truyền password qua bridge chỉ để đồng bộ. Nếu dùng OAuth, tuân thủ quy tắc user agent/redirect của provider và không đặt token trong JavaScript bridge/log nếu không cần thiết.

### 13.4. KMP: chia sẻ policy, giữ adapter nền tảng

Kotlin Multiplatform có thể chia sẻ **AuthState, session generation, permission decision mapping, outbox scope và unit tests**. Nhưng implement secure storage, browser authentication, background scheduling và UI routing cần adapter native phù hợp. Không truyền **Android Activity, iOS UIViewController, Keychain raw token** vào shared ViewModel như đối tượng có thể phục hồi tự động.

**Tiêu chí chọn giải pháp đa nền tảng:** không phải “framework có plugin login hay không”, mà là có kiểm thử được **revocation, account/tenant isolation, restore sau process death, secure storage, pending background work và multi-window** trên cả hai OS hay không.

## 14. Phương pháp kiểm thử: đặt bất biến rồi chủ động điều khiển thời gian

### 14.1. Các lớp test và giới hạn của từng lớp

| Lớp kiểm thử | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| **Unit state machine** | Chuyển trạng thái, generation, phân loại 401/403, reset khi đổi account. | Token đã thực sự bị server thu hồi hoặc Keychain/Keystore an toàn. |
| **Repository/DB integration** | Query theo account/tenant, transaction, outbox ownership và cache cleanup. | API backend từ chối một người dùng không có quyền. |
| **Auth API contract test** | Login/refresh/revoke/permission response với fake hoặc staging server. | Mọi cluster server production có cùng thời điểm thu hồi. |
| **Backend authorization/security test** | BOLA/IDOR, token revocation, role change, session list, idempotency. | Navigation mobile đã xóa dữ liệu A trên mọi màn hình. |
| **Android UI/instrumentation** | Activity lifecycle, UI visibility, navigation, storage trên thiết bị test. | iOS scene/Keychain và server khi test chỉ dùng fake. |
| **iOS XCUITest/device test** | SwiftUI/UIKit flow, relaunch, Keychain behavior theo điều kiện, multi-scene. | Android WorkManager/Keystore và hệ thống revoke server. |
| **End-to-end đa thiết bị** | A/B trên D1/D2, revoke remote, mất mạng/khôi phục và quyền tài nguyên thực. | Mọi kịch bản có thể xảy ra nếu chưa điều khiển thứ tự sự kiện. |
| **Security/privacy review** | Secret không nằm ở các sink được kiểm tra, entitlement/backup/threat model. | “Không bao giờ lộ” ở một SDK chưa được thử. |

**Không dùng unit fake token store để gắn nhãn “đã kiểm thử Keychain an toàn”.** Unit test có ích vì nhanh và điều khiển được lỗi; các tuyên bố về OS storage và remote revocation đòi hỏi kiểm chứng thêm ở đúng tầng.

### 14.2. Thiết lập bộ dữ liệu thử

Một fixture có hai account và hai tenant:

| Đối tượng | Giá trị thử | Quyền ban đầu |
| --- | --- | --- |
| **A** | user-A | MEMBER T1, có READ/EDIT R-101; có thể READ T2 nếu cấu hình. |
| **B** | user-B | MEMBER T2, không có quyền đối với R-101/T1. |
| **D1** | Android test device | Session S-A-D1 của A. |
| **D2** | iPhone test device | Session S-A-D2 của A. |
| **R-101** | Report thuộc T1, revision 7 | A được phép theo policy lúc bắt đầu. |
| **P-01** | Ảnh thuộc R-101 | Cùng ranh giới quyền của R-101. |
| **E-7** | Outbox event cho revision 7 | Thuộc A/T1, chưa ACK. |
| **S-B** | Session riêng của B trên D1 | Không kế thừa quyền/cached data của A. |

**Tất cả là ID giả trong bộ test**. Dữ liệu thực tế và quyền cần được tạo bởi auth test server/staging có thể đặt lại trạng thái. Không dùng tài khoản người dùng thật, token thật, ảnh khách hàng hay một tenant sản xuất để gây revoke.

### 14.3. Đồng hồ giả và deadline thu hồi

Với token expiry, refresh TTL, offline lease và revocation SLA, thay vì **Thread.sleep(10 phút)**:

- Inject **Clock/TimeProvider** ở nơi tính expiry trong ứng dụng.
- Sử dụng **virtual clock** trên fake backend khi có thể.
- Cố định **server revokedAt**, effectiveAt, token issuedAt/expiry và policy window.
- Test thời điểm **ngay trước, đúng ranh giới và sau deadline**.
- Tách wall-clock dùng cho thời gian server với monotonic clock khi đo duration.

**Không tự ý để client clock quyết định quyền thật**: backend phải xác minh session/token; offline local policy có trade-off về đồng hồ thiết bị bị chỉnh. Kết quả với fake clock chứng minh nhánh code tương ứng, không tự chứng minh chống sửa giờ hệ thống.

### 14.4. Barrier/deferred cho callback cũ

Một cách test có chủ đích:

~~~text
1. Set authenticated account=A, generation=7.
2. Bắt đầu GET R-101, giữ response chưa hoàn tất.
3. Chuyển sang B/T2, generation=8, render dữ liệu B.
4. Cho response GET R-101/A trả về sau.
5. Kiểm tra UI B, local repository B, media cache B vẫn không có dữ liệu A.
6. Đảm bảo request log không chứa token/password/ảnh thật.
~~~

Sử dụng **CompletableDeferred/TestDispatcher** ở Kotlin, **continuation/fake async service** ở Swift hoặc server proxy test điều khiển response. Đừng dùng sleep ngẫu nhiên rồi xem 10 lần không lỗi là đủ; một race 1/10.000 vẫn tồn tại.

### 14.5. Test refresh rotation đồng thời

~~~text
Access token hết hạn.
GET /reports và GET /photos cùng nhận 401.
Cả hai cùng yêu cầu SessionRefreshCoordinator.
Fake auth server chỉ chấp nhận refresh token R1 một lần.
Kỳ vọng: chỉ một refresh request thực hoặc contract an toàn tương đương.
Hai request tiếp tục dưới cùng phiên đã được xác minh.
~~~

Biến thể khó:

~~~text
1. Refresh A bắt đầu nhưng chưa trả kết quả.
2. Người dùng logout A, login B.
3. Auth server trả access/refresh token mới cho A.
4. Client KHÔNG được lưu token A đè lên secure token B.
5. UI/worker B không gửi request với session A.
~~~

Đây là chỗ **session generation + atomic compare-and-replace** quan trọng hơn việc chỉ dùng Mutex cho mỗi lời gọi. Nếu backend thực sự triển khai rotation reuse detection, test thêm lỗi **reuse** và policy thu hồi family/device.

### 14.6. Test server revoke theo mốc hiệu lực

Ví dụ:

~~~text
At t0: A có role EDIT_REPORT và access token còn hạn.
At t1: Admin revoke EDIT_REPORT; backend xác nhận version/commit.
At t2: A dùng chính access token cũ PATCH R-101.
At t3: A refresh (nếu chính sách còn cho phép).
Expected:
  PATCH bị từ chối sau deadline thu hồi theo contract.
  Refresh không giúp lấy lại EDIT_REPORT đã bị xóa.
  GET chỉ còn được phép nếu READ vẫn hợp lệ.
~~~

Kiểm tra response, DB cuối cùng, audit record và phiên bản quyền; **không chỉ xem nút Sửa biến mất**. Khi một user không có quyền đổi tenantId trong request, server phải từ chối thay vì tin tenantId do client gửi.

### 14.7. Khác nhau giữa UI recreation và process death

Android:

~~~text
Activity.recreate()          ≠ kill app process
Fragment.onDestroyView()     ≠ logout
App in background            ≠ Worker chắc chắn chạy ngay
Force stop                   ≠ OS process death thông thường
~~~

iOS:

~~~text
SwiftUI view recreated       ≠ app process terminated
scene disconnected           ≠ mọi scene đã đóng
task cancelled               ≠ server đã rollback request
app relaunched               ≠ Keychain item chắc chắn đọc được
~~~

Để test **process death thực**, cần môi trường instrumentation phù hợp, xác nhận tiến trình đã thay đổi và kiểm tra dữ liệu/phiên sau cold start; đừng suy diễn chỉ từ một screenshot. Với iOS, phân biệt terminate qua test automation, app suspend, device lock và trường hợp background URLSession có callback.

### 14.8. Bằng chứng tối thiểu cho kết quả PASS

Một ca revoke hoặc chuyển tài khoản nên có **ba nhóm bằng chứng**:

1. **UI:** account label/tenant, route, list, ảnh và nút/biểu mẫu không lộ dữ liệu hoặc quyền sai.
2. **Client repository/session:** active scope/generation, encrypted store state theo adapter test, cache/outbox thuộc đúng owner; không cần in token.
3. **Backend:** session/role revision, API status, resource state và audit event đã được làm sạch.

Nếu chỉ kiểm tra nhóm (1), hãy ghi **UI_PASS_ONLY** hoặc PASS trong phạm vi test UI, không tự kết luận toàn hệ thống đã an toàn.

## 15. Ma trận kiểm thử tài khoản, thu hồi và khôi phục phiên

Ma trận dưới đây là **đề xuất test cases**, không phải kết quả đã chạy. Mỗi ca cần có **precondition, hành động, expected, actual, bằng chứng và PASS/FAIL/NOT RUN**. Dùng fixture A/B/T1/T2 ở mục 14; với test thật cần cập nhật theo contract/backend/offline policy cụ thể.

### 15.1. Chuyển tài khoản và ngăn rò dữ liệu

| Mã | Tiền điều kiện và hành động | Kết quả mong đợi |
| --- | --- | --- |
| **S01** | A/T1 đã xem R-101; chuyển B/T2. | UI B không hiện list, ghi chú, thumbnail, ảnh hoặc thông tin A. |
| **S02** | A có T1 và T2; đổi T1 → T2 khi chưa đổi user. | Repository query scope T2; không hiển thị dữ liệu T1 nếu không có quyền. |
| **S03** | Request R-101/A đang chờ; chuyển B; thả response A. | Generation/scope chặn response cũ; B không thấy R-101. |
| **S04** | Outbox E-7 thuộc A/T1; B đăng nhập khi Worker sắp gửi. | Worker không dùng token B; E-7 giữ owner A/T1. |
| **S05** | A có draft/ảnh chưa sync; nhấn chuyển B. | Hành vi cảnh báo/giữ/xóa theo offline policy, không mất dữ liệu trái cam kết. |
| **S06** | GET /reports của A được cache; B gọi cùng endpoint. | Cache HTTP/memory phân biệt auth scope; B không nhận response A. |
| **S07** | Push/deep link R-101 tới trong phiên B. | Kiểm tra auth/scope; không mở ảnh/ghi chú A, có thông báo phù hợp. |
| **S08** | iPad có hai scenes đang hiển thị T1/T2, app đổi account. | Scene policy nhất quán; không có scene giữ dữ liệu không còn được phép. |
| **S09** | Login B qua SSO nhưng IdP cookie vẫn thuộc A. | Client đối chiếu subject đã xác minh; không tự coi A là B. |
| **S10** | Account A/T1 đổi tenant, một callback ảnh T1 trả muộn. | Photo cache/URI được gắn scope; không hiện vào màn hình T2. |

### 15.2. Thu hồi quyền và phiên

| Mã | Tiền điều kiện và hành động | Kết quả mong đợi |
| --- | --- | --- |
| **S11** | Admin revoke EDIT_REPORT của A; A thử PATCH R-101 với token còn hạn. | Server từ chối sau effective deadline; UI không tự hiện đã lưu remote. |
| **S12** | Admin revoke READ_REPORT; A thử GET R-101/ảnh P-01. | Tất cả API được bảo vệ từ chối theo policy, không chỉ route reports. |
| **S13** | A bị bỏ membership T1 nhưng vẫn có T2. | T1 bị khóa/từ chối; T2 vẫn dùng được nếu session còn hợp lệ. |
| **S14** | Revoke riêng session D1 trên Android từ D2. | D1 không refresh/truy cập sau SLA, D2 không bị ảnh hưởng nếu không revoke-all. |
| **S15** | Admin chọn revoke-all hoặc disable account A. | Mọi session liên quan bị chặn theo contract, kể cả D2/relaunch. |
| **S16** | App đang offline không nhận push revoke. | Backend vẫn chặn khi có request; offline UI theo lease/policy, không hứa tức thì. |
| **S17** | PATCH bắt đầu trước khi admin revoke, commit được trì hoãn. | Kết quả khớp semantics authorization tại điểm commit và mốc SLA. |
| **S18** | Self-contained JWT còn hạn sau khi refresh token bị revoke. | Hành vi access token đúng cơ chế introspection/denylist/TTL đã công bố. |
| **S19** | User A không có quyền với ID của B, tự thay reportId/tenantId. | Backend trả từ chối/che sự tồn tại, không có BOLA/IDOR. |
| **S20** | Signed URL ảnh đã cấp trước revoke còn sống. | Test access theo object-store TTL/revocation policy; không giả định API 403 đã vô hiệu URL. |

### 15.3. Refresh, logout và khôi phục

| Mã | Tiền điều kiện và hành động | Kết quả mong đợi |
| --- | --- | --- |
| **S21** | Hai API cùng nhận 401 từ session A, refresh token có rotation. | Single-flight hoặc cơ chế tương đương tránh refresh trùng không hợp lệ. |
| **S22** | Refresh A đang chờ; logout A và login B; refresh A trả về. | Token A không được ghi đè session B/secure store. |
| **S23** | API trả 403 do revoke quyền; client có refresh interceptor. | Không lặp refresh/HTTP retry vô hạn; hiển thị đúng AccessRestricted. |
| **S24** | Logout local thành công khi online, revoke remote trả lỗi mạng. | UI signed-out, không nói “revoke server đã xác nhận”; xử lý theo policy. |
| **S25** | Android Activity recreation trong lúc restoring/refresh. | Không nhân đôi prompt/refresh hoặc render dữ liệu trước xác minh. |
| **S26** | Android process bị hệ điều hành kết thúc, relaunch có secret còn hợp lệ. | Khôi phục auth theo secure store/backend, đúng scope và quyền hiện hành. |
| **S27** | Relaunch với refresh token đã bị server revoke. | Vào ReauthRequired/SignedOut; không khôi phục từ navigation state cũ. |
| **S28** | App mở khi offline, còn offline lease theo policy. | Chỉ local data được phép, trạng thái OfflineLimited rõ, không giả online auth. |
| **S29** | Offline lease hết hạn khi vẫn không có mạng. | Dữ liệu bị khóa/giới hạn theo policy, không tự gia hạn từ UI clock không tin cậy. |
| **S30** | iOS Keychain item tạm không khả dụng khi device locked. | Không coi lỗi đọc là revoke; có xử lý retry/khóa UI theo điều kiện. |
| **S31** | iOS app relaunch/scene restore với route R-101 cũ. | Restore phiên/quyền trước khi mở R-101; không lộ qua scene state. |
| **S32** | Uninstall/reinstall hoặc backup/restore theo chính sách. | Session/data behavior đúng với Keychain/Keystore/backup config đã chọn. |

### 15.4. Đồng bộ nền, bảo mật và khả dụng

| Mã | Tiền điều kiện và hành động | Kết quả mong đợi |
| --- | --- | --- |
| **S33** | Worker gửi v7, user lưu v8, ACK v7 đến muộn. | v8 không bị đánh dấu SYNCED; outbox v8 còn nguyên. |
| **S34** | Server commit ghi v7 nhưng response bị mất; worker retry. | Cùng idempotency key, server không tạo hiệu ứng trùng. |
| **S35** | Worker gặp 401 sau A logout/B login. | Không tự lấy token B cho event A; event AUTH_REQUIRED/blocked. |
| **S36** | iOS background upload callback về sau khi app chuyển account. | ACK gắn đúng event A, không merge vào UI/cache B. |
| **S37** | Admin revoke session lúc đang có request tải file. | Response/cache/file handling đúng policy và server/object-store authorization. |
| **S38** | Session/tenant đổi, app có widget/notification/shortcut. | Surface ngoài màn hình chính không hiển thị nội dung A trái quyền. |
| **S39** | Thử đọc/ghi token qua logs, analytics, SavedState, UserDefaults. | Không có secret trong kênh không được phép; test với canary giả. |
| **S40** | Server bị lỗi 500/timeout khi kiểm tra quyền. | Không chuyển thành quyền được cấp; xử lý unavailable/retry có giới hạn. |

### 15.5. Phân bổ test theo môi trường

| Nhóm mã | Nơi cần chạy ưu tiên | Vì sao |
| --- | --- | --- |
| S01–S10 | UI + repository integration trên Android/iOS. | Chứng minh identity scope/callback/cache isolation. |
| S11–S20 | Auth/backend test server, API security, đa thiết bị. | Chứng minh quyền thật và revocation semantics. |
| S21–S24 | Fake clock/network + refresh integration/server. | Ép refresh races, tránh token rollback và phát hiện logout sai. |
| S25–S32 | Android instrumentation/iOS device + secure store. | Khác biệt giữa lifecycle, process death, Keychain/Keystore, offline. |
| S33–S36 | Durable queue + background scheduler + server idempotency. | Đảm bảo không gửi sai account/không ACK sai revision. |
| S37–S40 | Security/privacy + API + system integration. | Xác thực các đường ngoài UI và khi backend không khả dụng. |

Một team có thể dùng **fake auth server** cho phần lớn kịch bản, nhưng **revoke nhiều thiết bị thật, Keychain khóa thiết bị, backup/restore và background restrictions** vẫn cần test ở môi trường thực tương ứng. **Không đánh dấu S14/S32 PASS chỉ vì một unit fake thay state bằng tay.**

### 15.6. Mẫu báo cáo test

~~~text
Test ID: S22
Platform: Android/iOS, OS, app build/version
Identity setup: A/T1 generation=7; B/T2 generation=8
Auth backend: fake/staging, refresh token rotation enabled
Interleaving:
  1. Start refresh A and hold response
  2. Logout A and login B
  3. Release refresh result of A
Expected:
  currentSession=B/T2
  storedSecret belongs only to B per policy
  callback A ignored for UI and does not overwrite B
Actual:
  ...
Evidence:
  secure-store adapter assertions, API trace IDs,
  UI account scope, sanitized backend logs
Status: PASS | FAIL | NOT RUN
~~~

Chỉ kết luận PASS khi **kết quả thực** khớp expected và evidence phù hợp. Nếu chỉ dùng fake secure-store, ghi rõ **chưa kiểm thử Keychain/Keystore thật**. Không đính kèm refresh token, access token, session cookies hoặc ảnh riêng tư vào báo cáo test.

## 16. Ví dụ kiểm thử tự động và cách đọc kết quả

### 16.1. Kotlin: thử callback cũ sau khi chuyển account

Ví dụ thu gọn dưới đây mô phỏng **logic UI state**. Nó sử dụng **fake generation** để chứng minh kết quả từ A không được gắn vào B, không cần một server thật:

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

data class TestScope(
    val account: String,
    val tenant: String
)

class FakeScopedScreen {
    private var generation = 0L
    private var current: TestScope? = null
    var displayedReport: String? = null
        private set

    fun activate(scope: TestScope): Long {
        generation++
        current = scope
        displayedReport = null
        return generation
    }

    fun accept(
        expectedGeneration: Long,
        expectedScope: TestScope,
        report: String
    ) {
        if (generation != expectedGeneration) return
        if (current != expectedScope) return
        displayedReport = report
    }
}

class SwitchAccountRaceTest {
    @Test
    fun lateResultFromAIsNotShownToB() = runTest {
        val screen = FakeScopedScreen()
        val accountA = TestScope("A", "T1")
        val accountB = TestScope("B", "T2")
        val oldGeneration = screen.activate(accountA)
        val delayedResult = CompletableDeferred<String>()

        val pending = async {
            val report = delayedResult.await()
            screen.accept(oldGeneration, accountA, report)
        }

        screen.activate(accountB)
        delayedResult.complete("R-101 của A")
        pending.await()

        assertNull(screen.displayedReport)
        assertEquals(
            "B",
            accountB.account
        )
    }
}
~~~

**Giới hạn của phép thử:** state holder giả được thao tác trong một test coroutine context. Test chưa kiểm tra **đa thread memory races, Android real lifecycle, database partition hoặc quyền backend**. Assertion accountB.account ở cuối chỉ mô tả fixture; một test thực nên kiểm tra **active scope của session coordinator** và repository B cùng kết quả UI, không tự coi dòng này là bằng chứng auth thật.

Nếu một phiên được lưu trong protected token store, thêm test phối hợp **atomic replace nếu generation khớp** để chống refresh A về muộn rồi ghi đè token B.

### 16.2. Kotlin: khôi phục sau logout

Một fake token store giúp xác minh logic:

~~~kotlin
interface SessionStore {
    suspend fun load(): StoredAuthSession?
    suspend fun save(session: StoredAuthSession)
    suspend fun clear()
}

data class StoredAuthSession(
    val accountId: String,
    val tenantId: String,
    val expiresAtMillis: Long
)

class FakeSessionStore : SessionStore {
    private var value: StoredAuthSession? = null

    override suspend fun load(): StoredAuthSession? = value

    override suspend fun save(session: StoredAuthSession) {
        value = session
    }

    override suspend fun clear() {
        value = null
    }
}
~~~

Đây là **store dùng test**; thực tế session store còn có credential và generation được bảo vệ ngoài UI. Bài test:

~~~text
1. FakeStore.save(session A/T1).
2. AuthCoordinator restore -> Active sau mock backend success.
3. Logout -> FakeStore.clear(), generation tăng.
4. Tạo AuthCoordinator mới như app relaunch.
5. Restore -> SignedOut; không có screen R-101.
~~~

**Test này chứng minh logic restore**, không chứng minh rằng dữ liệu Keychain/Keystore đã thực sự bị xóa, app backup không phục hồi credential hoặc server đã revoke access token. Những điều đó cần test riêng.

### 16.3. Swift XCTest: từ chối response sai generation

~~~swift
import XCTest

@MainActor
final class FakeReportPresentation {
    private(set) var generation = 0
    private(set) var scope = ""
    private(set) var title: String?

    func activate(_ scope: String) -> Int {
        generation += 1
        self.scope = scope
        title = nil
        return generation
    }

    func apply(
        title: String,
        expectedGeneration: Int,
        expectedScope: String
    ) {
        guard generation == expectedGeneration,
              scope == expectedScope else {
            return
        }
        self.title = title
    }
}

@MainActor
final class SessionPresentationTests: XCTestCase {
    func testOldAccountResultIsDiscarded() {
        let model = FakeReportPresentation()
        let generationOfA = model.activate("A/T1")
        model.activate("B/T2")

        model.apply(
            title: "R-101 của A",
            expectedGeneration: generationOfA,
            expectedScope: "A/T1"
        )

        XCTAssertEqual(model.scope, "B/T2")
        XCTAssertNil(model.title)
    }
}
~~~

**Ví dụ XCTest model-level**, giả định compiler/SDK cho phép annotation trên lớp XCTest theo target. Test không chạy URLSession, Keychain hoặc server và **không chứng minh revocation**. Với async URLSession thật, fake service có thể giữ kết quả A, đổi scope rồi phát kết quả; cần kiểm tra cả **Core Data/SwiftData/repository** không lưu nhầm snapshot A vào B.

### 16.4. Integration test API thu hồi quyền

Ví dụ kế hoạch test độc lập framework:

~~~text
SETUP:
  create account A/T1 with EDIT_REPORT on R-101
  authenticate A and obtain test access credential
  record report revision=7
ACTION:
  admin revokes EDIT_REPORT, wait for acknowledged effectiveAt
  send PATCH R-101 using the SAME previously-issued access credential
ASSERT:
  response denied according to backend contract
  report revision still 7
  audit shows revoke and denied action, no raw credential in logs
CONTROL:
  GET R-101 may succeed if READ_REPORT was not removed
~~~

Test này kiểm tra **sự khác nhau giữa quyền EDIT và READ**, không mặc định revoke một quyền là revoke toàn bộ session. Nếu API sử dụng JWT tự chứa và contract cho phép token cũ tới expiry, phải ghi kết quả theo **SLA/expiry thực**; không ngầm sửa expected thành tức thời rồi tuyên bố đã lỗi nếu yêu cầu chưa xác định.

### 16.5. Test refresh rotation với barrier

Một fake auth service có thể:

1. Cấp access token A hết hạn và refresh token R1.
2. Giữ request refresh đầu tại một barrier.
3. Khi hai HTTP calls cùng yêu cầu refresh, ghi **số request thực** tới auth service.
4. Thả barrier, cấp R2 và vô hiệu R1.
5. Assert **single-flight refresh**, token mới chỉ dành cho A và hai request được retry tối đa theo policy.
6. Tạo biến thể **logout A/login B giữa các bước**, assert R2 của A không được ghi vào store B.

Không log R1/R2 thật; test dùng các chuỗi giả hoặc ID loại **testToken1/testToken2**. Với server production-like, kiểm tra reuse detection và thu hồi token family theo contract thay vì chỉ đếm một biến trong fake.

### 16.6. Test end-to-end đa thiết bị

Kịch bản D1 Android + D2 iOS:

~~~text
1. A đăng nhập cả D1 và D2.
2. D1 lưu R-101 offline, tạo event E-7.
3. Trên D2, A thu hồi riêng session D1.
4. D1 vẫn offline; ghi hành vi local theo policy.
5. D1 kết nối lại; thử refresh, GET R-101 và sync E-7.
6. D2 thử GET R-101 theo quyền hiện tại.
7. Kiểm tra session registry, audit, API responses, local UI/queue.
~~~

Nếu revoke chỉ áp dụng D1, D2 có thể còn quyền đọc. Nếu lựa chọn là **revoke-all**, cả hai phải bị hạn chế. Với outbox E-7, **không gửi bằng session B** và không tự coi event đã được server xác nhận. **Tách expectation theo loại revoke**, không dùng cùng một câu assert cho hai chính sách khác nhau.

### 16.7. Khi nào cần test bằng thiết bị thật?

Một số hành vi khó chứng minh trên fake/emulator:

- Khả năng đọc Keychain khi thiết bị iOS bị khóa và background transfer đang chạy.
- Android Keystore sau backup/restore, thiết bị bảo mật phần cứng khác nhau.
- Process death/background scheduling với giới hạn pin và mạng thực tế.
- SSO qua browser trên thiết bị đã có account của người dùng thử.
- Multi-scene thực trên iPad, deep link/notification sau account switch.
- MDM managed app, remote lock/wipe khi sản phẩm áp dụng.

Không bắt buộc mọi ca unit test chạy trên thiết bị thật, nhưng **bằng chứng tổng thể phải bao phủ các giả định có phụ thuộc OS**. Với trường hợp không thể thử do thiếu thiết bị/quyền admin, ghi **NOT RUN** và rủi ro còn mở.

## 17. Bài thực hành FieldNotes: chuyển A → B, thu hồi quyền, khôi phục đúng phiên

### 17.1. Đề bài và dữ kiện giả định

Ứng dụng FieldNotes hỗ trợ **Android và iOS**, xác thực qua backend, cho phép lưu nháp/ảnh ngoại tuyến và đồng bộ khi mạng trở lại. Dữ kiện thực hành:

| Đối tượng | Giá trị | Giả định |
| --- | --- | --- |
| **Account A** | user-A | Thuộc tenant T1, ban đầu có READ/EDIT report R-101. |
| **Account B** | user-B | Thuộc tenant T2, không được phép xem R-101 của T1. |
| **Android D1** | Session S-A-D1 | Ban đầu đang đăng nhập A/T1. |
| **iPhone D2** | Session S-A-D2 | Cùng account A nhưng session khác, dùng để thử revoke một thiết bị. |
| **Biên bản** | R-101 | Local ID local-R101, revision 7, thuộc T1. |
| **Ảnh** | P-01 | Chỉ được xem trong scope có quyền với R-101. |
| **Outbox event** | E-7 | Thuộc A/T1, revision 7, trạng thái QUEUED. |
| **Access credential** | Access-A-1 (mã giả) | Được test server cấp, sẽ hết hạn trong kịch bản. |
| **Refresh credential** | Refresh-A-1 (mã giả) | Có rotation khi refresh, có thể bị revoke. |
| **Switch generation** | 10 → 11 | Phiên A là generation 10; B sau switch là 11. |
| **Revocation** | Admin bỏ EDIT_REPORT của A | Quyền READ còn lại nếu không có sự kiện khác. |
| **Mạng** | Online → offline → online | Không có giả định thời gian cụ thể ngoài trình tự. |

**Đây là dữ liệu giả**, không phải dữ liệu thực hay thông số bắt buộc cho mọi bài. Không có một **PRACTICE_CONTEXT** cụ thể bổ sung từ Prime; các giá trị trên chỉ là dữ kiện tự chứa của ví dụ. Thời hạn offline, độ trễ hiệu lực revoke và chính sách lưu/xóa draft là **tham số do người học phải nêu giả định** nếu chưa có yêu cầu sản phẩm; không tự khẳng định một TTL cố định là chuẩn.

### 17.2. Chuỗi sự kiện cố ý tạo xung đột

~~~text
T0  A/T1 đang xem R-101 trên D1, generation 10.
T1  D1 offline; A sửa ghi chú và lưu local revision 7, queue E-7.
T2  Mạng trở lại; worker chuẩn bị gửi E-7.
T3  Admin thu hồi EDIT_REPORT của A, READ vẫn còn.
T4  D1 nhận kết quả HTTP 403 cho hành động sửa R-101.
T5  A chọn chuyển sang B/T2; active generation thành 11.
T6  Một response GET R-101 từ generation 10 mới trở về.
T7  Worker cũ nhận tín hiệu retry E-7.
T8  App bị kết thúc tiến trình; khi mở lại vẫn đang chọn B.
T9  Trên D2, admin hoặc A thu hồi session S-A-D1.
T10 D1 thử đăng nhập lại A hoặc tiếp tục E-7 theo chính sách.
~~~

**Không cộng gộp trạng thái không tương thích:** T3 chỉ revoke **EDIT**, chưa revoke toàn account; T9 revoke **session D1**, chưa revoke mọi session. Nếu muốn test hai tình huống độc lập như revoke-all và delete account, tạo **fixture riêng hoặc reset trạng thái server**, không tự xem chúng cùng xảy ra trong chuỗi trên.

### 17.3. Nhiệm vụ A — Vẽ các ranh giới bảo mật

Hãy vẽ sơ đồ gồm:

1. **AuthCoordinator** nắm session snapshot, generation và trạng thái.
2. **ProtectedTokenStore** dùng thiết kế theo Android/iOS.
3. **AccountScopedRepository** chứa các query ảnh/report theo A/T1 hoặc B/T2.
4. **Durable outbox** chứa E-7 và session ownership.
5. **WorkManager hoặc iOS background service** đọc queue đúng owner.
6. **Backend Auth/Authorization** kiểm tra session, tenant, role/resource và revocation.
7. **UI navigation** chỉ mở dữ liệu khi active scope hợp lệ.

Với mỗi mũi tên, ghi **dữ liệu truyền, ai có quyền, điểm kiểm tra generation, điểm commit, có tồn tại sau process death không**. Chỉ rõ access token không được lưu trong UI state.

### 17.4. Nhiệm vụ B — Xây state machine

Tạo state cho:

~~~text
RESTORING
SIGNED_OUT
AUTHENTICATING
ACTIVE(A/T1, generation=10)
OFFLINE_LIMITED(A/T1)
SWITCHING
ACTIVE(B/T2, generation=11)
ACCESS_RESTRICTED(A/T1/R-101)
REAUTH_REQUIRED
~~~

Giải thích:

- Tại sao **ACCESS_RESTRICTED** có thể xảy ra mà **session vẫn còn hợp lệ**?
- Nếu admin chỉ bỏ quyền EDIT, UI còn được xem R-101 không?
- Nếu mạng không có, ứng dụng có thể tự xác nhận một revoke mới không?
- Khi user chọn B nhưng backend trả về credential A qua SSO, trạng thái nào được phép trở thành Active?

**Yêu cầu:** state chuyển dựa trên **kết quả xác thực/quyền thật**, không chỉ nút người dùng bấm hoặc cache UI cũ.

### 17.5. Nhiệm vụ C — Tách dữ liệu A/B và tenant

Triển khai hoặc mô tả:

- Query DB có accountId/tenantId; không query toàn bảng rồi chỉ lọc ở UI.
- Cache ảnh/thumbnails và file URI thuộc scope rõ.
- Notification/deep link R-101 không tự mở dữ liệu dưới B.
- Form draft R-101 của A không bị tự chuyển thành draft của B.
- Outbox E-7 giữ owner A/T1; không gửi dưới B khi A logout.
- Navigation state cũ bị invalidated khi generation đổi.

Hãy thử **hai bản ghi có cùng mã hiển thị** nhưng thuộc hai tenant khác nhau: dự án cần dùng **khóa nội bộ duy nhất theo scope**, không dựa vào mã hiển thị R-101 để phân biệt mọi đối tượng.

### 17.6. Nhiệm vụ D — Thu hồi quyền và xử lý 401/403

Giả lập:

~~~text
Before revoke:
  GET R-101 -> 200
  PATCH R-101 -> 200/expected ACK

After revoke EDIT_REPORT:
  GET R-101 -> còn được phép nếu READ vẫn còn
  PATCH R-101 -> 403 hoặc kết quả từ chối theo contract

After session S-A-D1 revoked:
  refresh S-A-D1 -> bị từ chối
  protected API S-A-D1 -> bị chặn sau mốc hiệu lực
~~~

Tài liệu bài làm cần:

1. Giải thích backend kiểm tra **resource-level permission** ở API nào.
2. Nêu **thời điểm quyền mới có hiệu lực** và hành vi request đang chạy.
3. Giải thích vì sao không refresh token vô hạn khi có 403.
4. Cho UI thông báo phù hợp, không xóa draft E-7 một cách âm thầm.
5. Kiểm tra D2 còn sử dụng được nếu chỉ revoke D1; không dùng dữ liệu D2 để kết luận D1 đã bị revoke.

### 17.7. Nhiệm vụ E — Khôi phục phiên sau process death

Hãy thử ba tình huống độc lập:

**E1: Session còn hợp lệ**

~~~text
App B/T2 bị kill rồi mở lại.
Secure store còn session B hợp lệ.
Backend xác minh session B.
Expected: render B/T2, không xuất hiện R-101/A.
~~~

**E2: Refresh bị revoke**

~~~text
App A/T1 bị kill.
Admin revoke session A trên server.
Mở lại app; refresh bị từ chối.
Expected: ReauthRequired/SignedOut, không mở R-101 bằng back stack.
~~~

**E3: Offline và policy hạn chế**

~~~text
App A/T1 đã từng được cấp cache, rồi offline và bị kill.
Mở lại khi chưa có mạng.
Expected: chỉ những dữ liệu offline policy còn cho phép,
không phát biểu rằng server vừa xác thực mới.
~~~

**Phải ghi rõ E1/E2/E3 là các fixture tách biệt**, tránh diễn giải một session vừa được revoke vừa còn hợp lệ trong cùng mốc thời gian. E3 yêu cầu người học nêu **offline lease policy**; nếu không có chính sách cho offline access, kỳ vọng là **khóa dữ liệu chờ xác thực**, không tự cho xem.

### 17.8. Nhiệm vụ F — Test race có điều khiển

Sử dụng fake service/barrier:

1. Giữ response GET R-101 bắt đầu từ A/generation 10.
2. Chuyển sang B/generation 11 và chờ UI B render.
3. Thả response GET R-101/A, assert không ảnh hưởng B.
4. Giữ refresh token rotation của A đang chạy, logout A/login B, rồi thả refresh A.
5. Assert token store hiện tại vẫn thuộc B, không phát hiện A trong các request của B.
6. Cho worker cố xử lý E-7 thuộc A khi B đang active, assert không gửi bằng B.
7. Ghi evidence cả **UI state, store generation, DB/outbox và fake server calls**.

**Không dùng Thread.sleep ngẫu nhiên làm phương pháp chính**. Test nên tái hiện được lỗi theo thứ tự định trước.

### 17.9. Nhiệm vụ G — Kiểm thử trên Android và iOS

Trên **Android**, tối thiểu kiểm tra:

- Activity recreation và **process death thật**.
- Token store/Keystore sau relaunch trong cấu hình thích hợp.
- Fragment View lifecycle, Compose state không giữ dữ liệu A.
- WorkManager xử lý event của A khi B đang active.
- Notification/deep link, cache ảnh và tình huống không có mạng.

Trên **iOS**, tối thiểu kiểm tra:

- SwiftUI scene/task restoration, UIKit navigation hoặc multi-scene khi hỗ trợ.
- Keychain access sau relaunch và device lock theo accessibility policy.
- URLSession callback/background upload tới sau switch.
- SSO browser session A khi muốn chọn B.
- Ảnh/attachments cache và quyền đọc dữ liệu đã bị thu hồi.

Nếu chỉ triển khai một nền tảng, có thể viết **bảng đối chiếu và thiết kế test** cho nền tảng còn lại, nhưng phải ghi **NOT RUN** cho những ca chưa chạy. Không tự nhận đã kiểm chứng OS khác.

### 17.10. Nhiệm vụ H — Ma trận kết quả và tài liệu bàn giao

Chọn **ít nhất mười ca** trong S01–S40, bắt buộc có:

- Chuyển A→B với dữ liệu/cache/ảnh R-101.
- Callback của A đến muộn sau generation đổi.
- Worker của A không dùng phiên B.
- Thu hồi EDIT_REPORT nhưng READ vẫn tồn tại.
- Thu hồi riêng một device session; kiểm tra D2 là đối chứng.
- Hai request refresh trùng và token rotation.
- Refresh A hoàn tất sau B login.
- Restore sau process death với session hợp lệ.
- Restore sau revoke hoặc offline theo policy.
- Đăng xuất/đổi account khi còn draft offline.
- Kiểm tra không lộ token trong log/telemetry.

Mỗi ca có:

| Trường | Ý nghĩa |
| --- | --- |
| **Test ID** | Mã Sxx, liên hệ bất biến I1–I8. |
| **Platform/Build** | Android/iOS version, device/emulator, signing, app build. |
| **Server config** | Fake/staging/prod-safe lab, JWT/ref token, rotation và SLA revoke. |
| **Precondition** | Session, account/tenant, quyền, local data và network state. |
| **Action/Interleaving** | Từng bước và thời điểm server commit/revoke/callback. |
| **Expected** | UI + session scope + repository/outbox + server response. |
| **Actual** | Kết quả quan sát được, không suy đoán. |
| **Evidence** | Assertions, sanitized trace, DB/audit snapshot, screen recording dùng dữ liệu giả. |
| **Status** | PASS, FAIL hoặc NOT RUN; lý do nếu bị chặn. |

### 17.11. Gợi ý tự đối chiếu

Một bài làm đạt về mặt thiết kế thường có:

- **Không một request/callback nào được áp cho account B nếu sinh từ A**, kể cả khi response thành công về mặt HTTP.
- **Thu hồi role** được server cưỡng chế độc lập với UI; thu hồi session cũng có server-side verification.
- **Refresh race** không ghi token cũ đè token của phiên mới.
- **Khôi phục phiên** yêu cầu secure store + policy/backend; không dựa vào saved navigation state.
- **Offline policy** nói rõ những gì được mở khi không thể kiểm tra quyền mới.
- **Outbox E-7 giữ owner A/T1** và được xử lý theo quyền/thời hạn phù hợp.
- **Dữ liệu đã commit** và quyền bảo vệ dữ liệu không bị trộn; trường hợp xóa phải theo chính sách và có trải nghiệm rõ.
- Test được ép thứ tự, có bằng chứng nhiều lớp và giới hạn phạm vi được mô tả trung thực.

Một lời giải **chưa đạt** là chuyển avatar sang B, clear list, rồi giữ singleton access token A và để worker gửi E-7 dưới token đang active. Một lời giải khác cũng chưa đạt là dùng JWT còn hạn như bằng chứng backend đã áp dụng ngay thay đổi quyền mà không kiểm tra cơ chế thu hồi thực.

## 18. Chẩn đoán sự cố và quy trình ứng phó

### 18.1. Cây quyết định khi một phiên hoặc quyền hiển thị sai

~~~mermaid
flowchart TD
    BUG["Phản hồi sai tài khoản / mất phiên / quyền sai"] --> K{"Nhóm triệu chứng"}
    K -->|UI thấy A sau khi login B| UI["Generation, scene, cache, back stack, late callback"]
    K -->|API vẫn cho thao tác sau revoke| API["Backend enforcement, JWT TTL, permission cache, SLA"]
    K -->|App tự logout ngẫu nhiên| REF["Refresh rotation, concurrent 401, Keychain/Keystore"]
    K -->|Relaunch mở dữ liệu sai| REST["Secure session restore, offline policy, navigation"]
    K -->|Worker gửi dưới user khác| WORK["Outbox owner, session scope, auth-required state"]
    K -->|Lộ secret| SEC["Logging, telemetry SDK, storage, incident response"]
    UI --> CHECK["Thu bằng chứng an toàn và ép đúng interleaving"]
    API --> CHECK
    REF --> CHECK
    REST --> CHECK
    WORK --> CHECK
    SEC --> CHECK
    CHECK --> FIX["Sửa đúng tầng và chạy regression"]
~~~

### 18.2. Triệu chứng và điều cần kiểm tra

| Triệu chứng | Những giả thuyết hợp lý | Bằng chứng cần thu |
| --- | --- | --- |
| **B thấy ghi chú của A trong vài giây** | StateFlow/Observable cũ replay, memory/image cache không tách scope, navigation còn ViewModel A. | Scope/generation, UI events và cache keys đã làm sạch. |
| **API 403 sau khi chuyển tenant nhưng UI vẫn cho sửa** | Capability snapshot stale; UI chưa cập nhật role; server đúng khi từ chối. | Server permission revision, UI state, response 403. |
| **Sau revoke, access token cũ vẫn được chấp nhận** | JWT self-contained chưa hết hạn, cache introspection chậm, revocation event bị trễ. | IssuedAt/expiry dạng metadata, revoke effectiveAt, API enforcement path. |
| **Mở lại app thấy trang R-101 dù đã logout** | Saved navigation state được dùng trước restore, Keychain item chưa xóa, local token store khác. | Restore state transitions, protected store status, route guard. |
| **Hai API cùng 401 làm user bị logout** | Refresh rotation race và token reuse detection. | Số refresh attempts, generation, server token-family outcome; không in token. |
| **Worker tiếp tục upload sau account switch** | Queue không gắn owner, worker dùng global active token, logout không invalidate background context. | Event owner/scope, session generation và server request principal. |
| **D2 bị logout khi chỉ revoke D1** | Server thiết kế revoke-all nhầm, token family chung, client dùng chung refresh credential. | Session registry, revoke action scope, token family policy. |
| **iOS không đọc được Keychain lúc background** | Accessibility class và trạng thái khóa máy, entitlement hoặc item migration. | OSStatus code, device lock state, Keychain item policy không chứa secret. |
| **Android lỗi giải mã token sau restore backup** | Keystore key không được chuyển cùng ciphertext, backup policy chưa đúng. | Backup/restore config, secure store failure category, app version. |
| **Offline vẫn cho mở R-101 đã bị revoke hôm qua** | Không có offline expiry, app không nhận event, server chưa revalidate. | Last verified time, policy, network state và revoke timeline. |
| **SSO cứ đăng nhập lại A khi muốn thêm B** | IdP browser cookie vẫn giữ A; app không so subject với ý định chọn. | OIDC validated subject, account chooser flow, session browser state test. |
| **Logcat hoặc support bundle có refresh token** | Raw interceptor/exception/crash breadcrumbs hoặc debug export. | Synthetic canary test và inventory các sinks, áp runbook bảo mật. |

### 18.3. Không ghi token hoặc dữ liệu nhạy cảm để debug

Ví dụ log giả **được phép theo allowlist**:

~~~text
event=auth.restore.start platform=android account_scope=opaque-test-id
event=auth.refresh.requested generation=7
event=auth.refresh.superseded old_generation=7 new_generation=8
event=account.switch.completed account_scope=opaque-test-id-B
event=report.request.ignored reason=STALE_SESSION_GENERATION
event=sync.blocked reason=AUTH_REQUIRED
~~~

Các ID trong ví dụ **chỉ là chuỗi thử**; trong hệ thống thật cần cân nhắc log account_scope có khả năng định danh/liên kết và không dùng email hoặc tenant name thật. Tránh ghi:

~~~text
Authorization: Bearer <actual-token>
refreshToken=<actual-token>
userEmail=<actual-email>
note="Báo cáo có địa chỉ và ảnh..."
passkeyAssertion=<raw-data>
~~~

Với sự cố cần đối chiếu client–backend, dùng **request/trace ID ngẫu nhiên, event type, status code và generation** theo retention/access policy. Không gửi database/Keychain dump vào ticket để “thấy session rõ hơn”.

### 18.4. Runbook khi phát hiện lộ dữ liệu qua đổi account

Nếu B có thể xem dữ liệu của A, phải xem đó là **sự cố bảo vệ dữ liệu**, không chỉ lỗi giao diện:

1. **Giảm thiểu ngay:** tắt hoặc giới hạn đường lỗi (feature flag/rollback) nếu có thể, không thực hiện thay đổi phá dữ liệu khi chưa hiểu phạm vi.
2. **Khoanh phạm vi:** account/tenant/build/OS, các API, cache, ảnh, push/widget, thời gian và đối tượng bị ảnh hưởng.
3. **Đánh giá phía server:** có BOLA/IDOR hoặc trả dữ liệu A cho B không, hay chỉ cache local đã có từ A? Hai trường hợp khác nhau nhưng đều cần xử lý.
4. **Bảo vệ session và cache:** revoke phiên hoặc vô hiệu chức năng theo yêu cầu; xóa/khóa dữ liệu đã lộ theo policy, kiểm soát signed URLs và background requests.
5. **Giữ bằng chứng an toàn:** lưu sanitized traces và server audit, hạn chế ai được xem, không đưa ảnh/secret thật vào kênh kỹ thuật chung.
6. **Đánh giá nghĩa vụ thông báo:** phối hợp security/privacy/legal, không tự suy luận yêu cầu pháp lý cho mọi nơi.
7. **Sửa và hồi quy:** thêm test generation race, cross-account cache, tenant tampering, worker ownership, restore sau logout.

**Một bản vá chỉ clear RecyclerView có thể che triệu chứng UI mà không sửa cache hoặc backend authorization.** Cần xác định được đường dữ liệu đã đi qua ranh giới quyền nào.

### 18.5. Runbook khi session bị thu hồi nhưng vẫn dùng được

1. Xác nhận **loại revoke** (device, all sessions, role, tenant, account) và mốc server commit.
2. Kiểm tra **access-token verification path**: reference token/introspection, JWT expiry, denylist, session version, permission cache.
3. Kiểm tra yêu cầu **revocation SLA** hoặc xác định đây là khoảng trống trong hợp đồng.
4. Thử với **token đã phát hành trước revoke** sau effective deadline; không chỉ thử login mới.
5. Kiểm tra API bảo vệ cả reports/photos/download/exports/administrative actions.
6. Nếu có lộ quyền, đánh giá sessions/credentials cần thu hồi, ảnh/URL đã cấp và rủi ro liên quan.
7. Thêm test server-side bắt buộc, quan sát hệ thống sau khi sửa.

Nếu một **self-contained JWT còn hiệu lực theo thiết kế tới exp**, không thể kỳ vọng client xóa local JWT sẽ thu hồi một bản sao token đã lọt ra ngoài. Giải pháp nằm ở **cơ chế xác minh/thời hạn/thu hồi tại backend**.

### 18.6. Runbook khi người dùng mất nháp sau logout

1. Xác định draft đã **commit local** hay chỉ nằm trong form memory.
2. Kiểm tra thao tác logout/switch đã có **cảnh báo/xác nhận xóa** hay không.
3. Kiểm tra DB/outbox account partition, image files và backup policy.
4. Nếu dữ liệu vẫn còn, chỉ phục hồi qua **đúng tài khoản và quyền**; không mở cho B để khôi phục giúp A.
5. Nếu chính sách yêu cầu xóa, kiểm tra logic xóa có được thực thi đúng và có chứng cứ liên quan.
6. Phân biệt **mất dữ liệu local** với **server chưa ACK sync**.
7. Cập nhật test offline + logout + process death, không chỉ thêm một Toast.

Không nên tuyên bố đã khôi phục được nháp chỉ vì một row còn trong DB nếu ảnh P-01 đã mất hoặc không giải mã được. Cần kiểm tra toàn bộ bất biến của biên bản.

### 18.7. Những “cách sửa nhanh” không nên áp dụng

| Workaround | Vì sao rủi ro | Cách xử lý |
| --- | --- | --- |
| **Chỉ clear màn hình khi đổi A→B** | Cache/file/worker vẫn giữ A. | Session generation + scope ở repository/cache/outbox. |
| **Cho worker dùng token đang active bất kỳ** | Có thể gửi dữ liệu A dưới B. | Event owner bất biến, session lookup theo scope. |
| **Refresh token sau mọi 403** | Có thể lặp vô hạn khi quyền đã bị thu hồi. | Phân loại lỗi, backend capability/revocation. |
| **Đặt isLoggedIn=true khi có chuỗi token trong storage** | Token có thể hết hạn/revoked/không đọc được. | Restore state + validation/refresh + offline policy. |
| **Bỏ qua cảnh báo race bằng synchronized quanh UI state** | Không giải quyết callback cũ từ account khác/backend. | Generation và contract check tại điểm commit. |
| **Xóa mọi draft ngay khi mất mạng** | Mất dữ liệu nghiệp vụ, không liên quan quyền. | Queued/AuthRequired theo chính sách và local commit. |
| **Cho phép offline vô hạn vì token đã lưu** | Thu hồi không thể có hiệu lực khi device offline. | Offline lease/threat model/revalidation. |
| **Chỉ ẩn nút Sửa khi revoke** | API vẫn có thể bị gọi trực tiếp. | Server authorization trên từng resource/action. |
| **Chỉ xóa token local rồi báo “đã revoke mọi thiết bị”** | Session còn lại ở backend/IdP. | Revoke API và xác nhận scope/effective time. |
| **In token ra log để so sánh refresh** | Tạo rò rỉ credential mới. | Event IDs/versions không nhạy cảm và canary tests. |

### 18.8. Hành vi cần ưu tiên kiểm tra về trải nghiệm người dùng

Một ứng dụng an toàn nhưng khó dùng có thể khiến người dùng bỏ dở công việc:

- Trạng thái **Đang khôi phục phiên** có thông báo phù hợp, không màn hình trắng vô hạn.
- Khi mất quyền EDIT nhưng còn READ, hiển thị rõ **chỉ đọc** thay vì ép login lại liên tục.
- Khi cần đăng nhập lại, giải thích **phiên hết hạn** khác **tài khoản bị khóa/không có quyền** mà không rò rỉ dữ liệu nội bộ.
- Khi logout có draft chưa đồng bộ, cảnh báo hậu quả theo policy và không đánh tráo “Đã lưu local” thành “Đã gửi thành công”.
- Form đăng nhập hỗ trợ **autofill/password manager/passkey**, cỡ chữ lớn, TalkBack/VoiceOver, bàn phím và đường khôi phục tài khoản.
- Đổi account trên thiết bị chung phải **hiển thị danh tính đang hoạt động rõ** và tránh để dữ liệu tenant cũ trong back stack.

Một test bảo mật nên kiểm tra cả **truy cập trái phép bị chặn** và **người được cấp quyền vẫn hoàn thành được tác vụ**. Không biến mọi 403 thành màn hình khóa toàn ứng dụng nếu chỉ một tài nguyên bị hạn chế.

## 19. Checklist triển khai và bàn giao

### 19.1. Kiến trúc danh tính, scope và phiên

- [ ] Có định nghĩa rõ **principal/account, tenant, session, access token, refresh token, resource permissions**; không gộp vào một isLoggedIn.
- [ ] **AuthCoordinator** là nguồn snapshot phiên, mọi screen/worker dùng scope và generation nhất quán.
- [ ] Token không nằm trong UiState, navigation arguments, SavedStateHandle, Bundle, URL query, analytics hoặc logs.
- [ ] Account switch tăng generation, ngăn request/callback cũ cập nhật phiên mới.
- [ ] Auth state phân biệt **Restoring, Active, OfflineLimited, ReauthRequired, AccessRestricted, SignedOut** theo policy.
- [ ] Luồng OAuth/OIDC nếu có dùng authorization code với PKCE, state/nonce/redirect validation phù hợp.
- [ ] Kết quả SSO/passkey/password được backend xác minh và ánh xạ đúng subject/account định chọn.
- [ ] Không coi local biometric unlock là server reauthentication hoặc quyền truy cập dữ liệu từ xa.

### 19.2. Dữ liệu, cache và chuyển account

- [ ] Reports/ảnh/metadata/DB queries được phân vùng theo account/tenant và kiểm tra quyền.
- [ ] HTTP cache/image cache/thumbnail/file URI/search index không rò A sang B.
- [ ] Outbox events có **owner account/tenant bất biến**, không đọc token active bất kỳ để gửi.
- [ ] Pending draft có chính sách **giữ cách ly, cảnh báo hoặc xóa có kiểm soát** khi logout.
- [ ] Deep links/push/notifications/widgets/extensions không mở nội dung chưa được phép sau switch/restore.
- [ ] Cả **màn hình chính, modal, navigation back stack và nhiều scene/window** đều phản ứng đúng khi session thay đổi.
- [ ] Callback download/upload/camera/permission trả về muộn được gắn đúng ID, scope, generation.
- [ ] Dữ liệu đã commit local không bị nhầm với dữ liệu đã được server ACK.
- [ ] Tệp tạm/backup/cache ngoài database được đưa vào quy trình làm sạch hoặc khóa theo chính sách.

### 19.3. Thu hồi và authorization tại backend

- [ ] Backend thực thi **object-level/tenant-level authorization** trên mọi API reports, photos, exports, search, sync.
- [ ] Định nghĩa rõ **revoke role, tenant membership, device session, all sessions, account disabled**.
- [ ] Có **mốc hiệu lực/SLA** cho revoke, tài liệu hóa JWT/access-token TTL/introspection/cache policy.
- [ ] Quyền thay đổi được cưỡng chế cả với **access token đã cấp trước đó** theo contract.
- [ ] Refresh token rotation/reuse detection có policy và được kiểm thử nhiều request đồng thời.
- [ ] API 401/403/409/412/429/5xx được phân loại đúng, không refresh hoặc retry vô hạn.
- [ ] Request đang chạy lúc revoke có semantics rõ tại **điểm commit**, có test cạnh tranh thời điểm.
- [ ] Session management API không cho user này xem/revoke session của user khác.
- [ ] Signed URLs và object storage có policy expiry/thu hồi riêng, không suy rằng API 403 đã vô hiệu mọi URL từng cấp.
- [ ] Log/audit có quyền truy cập, không chứa token/password/ảnh hoặc dữ liệu cá nhân ngoài mục đích đã duyệt.

### 19.4. Android/iOS lifecycle và secure storage

- [ ] Android dùng Keystore/protected storage theo threat model; có chiến lược khi key/secret không khả dụng hoặc backup restore.
- [ ] iOS dùng Keychain accessibility/access group phù hợp; kiểm tra lock/background/relaunch/backup/uninstall behavior.
- [ ] Đã thử **Activity/Fragment recreation, Android process death**, không nhầm với force stop.
- [ ] Đã thử **SwiftUI/UIKit scene restore, iOS app relaunch** và nhiều scene khi sản phẩm hỗ trợ.
- [ ] Refresh coordination có kiểm soát race; kết quả A đến sau switch không được ghi token đè B.
- [ ] WorkManager/BGTask/background URLSession gắn event owner, không dựa vào View/Controller hoặc token của account vừa chọn.
- [ ] Logout local không tự được mô tả là remote revoke thành công nếu không có xác nhận.
- [ ] Không lưu plain refresh token vào UserDefaults, DataStore/SharedPreferences không bảo vệ, WorkManager Data hoặc tệp export.
- [ ] Mọi tác vụ nền tôn trọng **session expiry, auth-required và offline policy**, không tự hiện login UI ở background.

### 19.5. Kiểm thử, observability và xử lý sự cố

- [ ] Test fake clock + barrier cho refresh race và callback đến muộn sau switch.
- [ ] Test server-side revoke, permission change và API object-level authorization; không chỉ test ẩn nút UI.
- [ ] Test một thiết bị bị revoke nhưng thiết bị đối chứng còn hoạt động khi policy cho phép.
- [ ] Test access token cũ với role stale và deadline revoke đúng backend.
- [ ] Test offline lease, session expiry và khôi phục sau process death/termination.
- [ ] Test outbox không gửi sai account, ACK cũ không ghi đè revision mới, retry có idempotency.
- [ ] Test Android/iOS cache/thumbnail/files/notifications/deep links/web session theo phạm vi ứng dụng.
- [ ] Test dữ liệu có thể xem khi offline **chỉ trong phạm vi đã phê duyệt**, không tự bảo đảm revoke tức thì trên máy đang offline.
- [ ] Kiểm tra logs/crash/analytics bằng **synthetic secrets**, không đính kèm credential thật vào evidence.
- [ ] Có runbook khi **rò dữ liệu chéo account, token chưa bị revoke hoặc mất draft sau logout**.
- [ ] Mỗi kết quả nêu môi trường, precondition, action, expected, actual, evidence và **PASS/FAIL/NOT RUN**.
- [ ] Không mở rộng kết luận của unit fake thành tuyên bố đã kiểm chứng Keychain/Keystore/IdP/backend production.

### 19.6. Các câu hỏi duyệt phát hành

Trước khi xuất bản bản build, người chịu trách nhiệm phát hành nên trả lời rõ:

1. **A logout hoặc chuyển sang B khi có R-101 chưa sync:** E-7 được giữ, khóa, xóa hay yêu cầu đồng bộ trước? Có đường phục hồi hợp lệ không?
2. **Admin bỏ quyền T1:** backend chặn API sau bao lâu, kể cả với JWT cũ và cache permission tại gateway?
3. **D1 mất mạng tại thời điểm revoke:** offline policy cho phép xem gì, trong khoảng thời gian nào và có rủi ro nào không thể loại bỏ hoàn toàn?
4. **D2 revoke D1:** D1 có thể dùng token cũ/refresh lại không, D2 có còn hoạt động không?
5. **Refresh A về muộn sau B đăng nhập:** secure store và UI giữ phiên nào, làm sao chứng minh?
6. **App khôi phục sau process death:** route và cached data được mở sau bước kiểm tra nào?
7. **Có kết quả test thực với Android/iOS và server phù hợp không?** Những ca nào còn NOT RUN?

Nếu không thể trả lời một câu hỏi then chốt, hãy ghi thành **rủi ro/điều kiện chưa đạt** cho release thay vì đánh dấu toàn bộ “identity feature PASS”.

## 20. Tài liệu tham khảo và định hướng học tiếp

Các API và cơ chế bên dưới cần đối chiếu với **Android SDK, AndroidX, Kotlin Coroutines, iOS/Xcode/Swift, backend OAuth/OIDC và chính sách doanh nghiệp** đang sử dụng. URL là điểm bắt đầu đọc **tài liệu chính thức/tiêu chuẩn**, không phải khẳng định mọi bản SDK có cùng hàm/behavior.

### 20.1. Android và kiến trúc ứng dụng

- [Android Developers – App architecture](https://developer.android.com/topic/architecture) — phân tách UI, data layer và single source of truth.
- [Android Developers – UI layer](https://developer.android.com/topic/architecture/ui-layer) — state holder, unidirectional data flow và cách kết hợp vòng đời.
- [Android Developers – StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow) — phát trạng thái và những lưu ý khi collect/replay.
- [Android Developers – Coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines) — viewModelScope, lifecycleScope, repeatOnLifecycle.
- [Android Developers – Android Keystore](https://developer.android.com/privacy-and-security/keystore) — khóa mật mã, giới hạn của bảo vệ bằng thiết bị.
- [Android Developers – Back up user data](https://developer.android.com/identity/data/backup) — các tình huống sao lưu/khôi phục và quy tắc tách bí mật.
- [Android Developers – WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — công việc bền vững, constraints, retry/background.
- [Android Developers – Credential Manager](https://developer.android.com/identity/sign-in/credential-manager) — tích hợp credential/passkey, không thay thế server session validation.
- [Android Developers – App Links](https://developer.android.com/training/app-links) — deep link được xác minh, route guard vẫn cần authorization.
- [Android Developers – Security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — dữ liệu cá nhân, quyền hạn, lưu trữ và mạng.

### 20.2. Apple và Swift

- [Apple Developer – Keychain Services](https://developer.apple.com/documentation/security/keychain-services) — lưu secret và accessibility/access groups.
- [Apple Developer – AuthenticationServices](https://developer.apple.com/documentation/authenticationservices) — authorization, passkeys, ASWebAuthenticationSession.
- [Apple Developer – ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession) — đăng nhập qua hệ thống với IdP và callback.
- [Apple Developer – Swift Concurrency](https://developer.apple.com/documentation/swift/concurrency) — actor isolation, async/await, cancellation.
- [Apple Developer – MainActor](https://developer.apple.com/documentation/swift/mainactor) — UI actor và cập nhật trạng thái.
- [Apple Developer – SwiftUI scene](https://developer.apple.com/documentation/swiftui/scene) — vòng đời nhiều cửa sổ và khôi phục state.
- [Apple Developer – URLSession](https://developer.apple.com/documentation/foundation/urlsession) — callback mạng và background transfers theo API.
- [Apple Developer – BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — cơ hội công việc nền và giới hạn OS.
- [Apple Developer – Data Protection](https://developer.apple.com/documentation/security/protecting-data-with-data-protection) — cơ chế bảo vệ dữ liệu lưu trữ trên Apple platforms.

### 20.3. Tiêu chuẩn xác thực, token và quyền

- [RFC 8252 – OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252) — user agent và redirect cho ứng dụng native.
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636) — chống chiếm authorization code.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) — các biện pháp bảo mật OAuth cập nhật.
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) — giao thức yêu cầu thu hồi token.
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) — kiểm tra trạng thái token trên server.
- [RFC 7519 – JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519) — JWT claims và sự khác biệt với session status.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html) — định danh, ID token, nonce và xác minh kết quả.
- [W3C – WebAuthn](https://www.w3.org/TR/webauthn-3/) — passkey/public-key credentials và backend verification.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — xác thực, lỗi và bảo vệ tài khoản.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session lifecycle, expiry, revocation, cookie và token handling.
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền, least privilege và object-level enforcement.
- [OWASP – MASVS](https://mas.owasp.org/MASVS/) và [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/) — yêu cầu và kỹ thuật kiểm thử bảo mật ứng dụng di động.

### 20.4. Năm nguyên tắc cần nhớ

1. **Phiên và quyền khác nhau:** access token hợp lệ không đồng nghĩa mọi resource đều được truy cập.
2. **Chuyển account là thay đổi ranh giới dữ liệu:** không chỉ đổi avatar mà phải tách UI, cache, tệp và outbox.
3. **Thu hồi phải được backend cưỡng chế:** UI/push chỉ phản ánh quyền, không thể vô hiệu một JWT tự chứa ở mọi nơi nếu server không thiết kế khả năng này.
4. **Khôi phục phải kiểm tra lại:** navigation state và secret trong storage chưa đủ chứng minh phiên hiện tại hợp lệ; offline cần policy rõ.
5. **Test bằng thứ tự nguy hiểm:** giữ response cũ, chuyển phiên, revoke và thả callback; kiểm tra UI, repository và server cùng nhau.

**Kết luận:** Kiểm thử danh tính và phiên trong ứng dụng di động là kiểm thử **ranh giới dữ liệu và quyền tại mọi chuyển tiếp**: đăng nhập, đổi tài khoản/tenant, logout, refresh token, thu hồi ở server, mất kết nối và mở app trở lại. Android cần kết hợp **lifecycle-aware state, Keystore/protected storage, Room/WorkManager và cơ chế refresh có coordination**; iOS cần **MainActor/actors, Keychain, scene lifecycle và background URLSession/BGTask theo điều kiện**. Trên cả hai nền tảng, chỉ backend mới có thẩm quyền cuối cùng về quyền truy cập và phiên từ xa. Khi có **bất biến rõ, session generation, scope cô lập, offline policy có giới hạn, test race có điều khiển và bằng chứng server-side**, ứng dụng có thể chuyển tài khoản, tiếp nhận thay đổi quyền và khôi phục phiên mà không lộ dữ liệu của người dùng khác hoặc khẳng định sai rằng một phiên đã được thu hồi.
