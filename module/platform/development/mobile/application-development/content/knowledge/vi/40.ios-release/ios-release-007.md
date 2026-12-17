# Cung cấp tài khoản hoặc điều kiện thử nghiệm khi cần cho rà soát

## 1. Từ ứng dụng chạy được đến ứng dụng reviewer kiểm được

Một ứng dụng iOS có thể được archive, ký, tải lên App Store Connect và vượt kiểm thử của nhóm phát triển nhưng **vẫn không thể được rà soát đầy đủ** nếu App Review không đăng nhập được, không tìm thấy tính năng nằm sau quyền admin, không truy cập được một API chỉ mở trong mạng doanh nghiệp, không nhận được mã xác thực hoặc không có thiết bị ngoại vi mà ứng dụng bắt buộc kết nối. Đây không chỉ là “thiếu mật khẩu”: đó là thiếu **điều kiện tái hiện trải nghiệm thực của sản phẩm**.

Bài **“Cung cấp tài khoản hoặc điều kiện thử nghiệm khi cần cho rà soát”**, thuộc chương **Phát hành iOS** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module hướng tới thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng khi phù hợp. Bài này tập trung vào **chuẩn bị App Review Information trong App Store Connect, tài khoản demo, vai trò, dịch vụ phụ thuộc, quyền truy cập, thiết bị và hướng dẫn reviewer**; signing, pricing, store listing và CI/CD chỉ được đề cập tại ranh giới cần thiết.

Apple yêu cầu cung cấp **full access** để App Review kiểm được ứng dụng. Theo [App Review Guidelines, mục 2.1 App Completeness](https://developer.apple.com/app-store/review/guidelines/), nếu app có đăng nhập cần cung cấp tài khoản demo và đảm bảo backend đang hoạt động. Nếu không thể cung cấp tài khoản do nghĩa vụ pháp lý/bảo mật, chỉ dùng **built-in demo mode đầy đủ với sự chấp thuận trước của Apple**; không được giả định demo mode là ngoại lệ tự chọn cho mọi ứng dụng. [Apple — Provide information for a complete review](https://developer.apple.com/help/app-review/before-submitting-for-review/complete-review/) cũng yêu cầu mô tả tính năng, điều kiện vùng, dịch vụ liên quan và tài liệu cần thiết.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao **demo login + backend hoạt động + quyền/role chính xác + hướng dẫn** mới tạo được đường review khả dụng.
2. Phân biệt **App Store App Review Information** với **TestFlight Beta App Review/Test Information**, Apple Developer Team credentials và tài khoản người dùng trong app.
3. Chuẩn bị tài khoản demo **còn hiệu lực, đủ dữ liệu, không yêu cầu thanh toán hoặc phê duyệt thủ công**, theo scope đã định cho reviewer.
4. Xử lý **OTP/MFA, SSO, Sign in with Apple, passkey, doanh nghiệp và tài khoản được mời** mà không hạ bảo mật cho người dùng thật.
5. Chuẩn bị đường review cho **role admin/employee, subscription/IAP, free/expired entitlement, feature flags và paywalls**, với chứng cứ kiểm được.
6. Cung cấp giải thích và bằng chứng cho **phụ thuộc phần cứng, Bluetooth, camera, vị trí, QR, vùng địa lý, quyền OS và tác vụ nền**.
7. Bảo vệ dữ liệu thật khi seed tài khoản review, tài nguyên offline, ảnh, hồ sơ và logs.
8. Viết **Notes for Review** súc tích, trong giới hạn trường theo Apple, chỉ rõ người liên hệ, bước bắt đầu và ngoại lệ.
9. Tổ chức kiểm thử “**fresh install → đăng nhập → đi qua luồng lõi → kiểm mất mạng/phục hồi**” bằng môi trường giống review, không lấy QA đã đăng nhập sẵn làm bằng chứng.
10. Ứng phó khi reviewer báo không truy cập được: đọc App Review messages, sửa đúng nguyên nhân và phản hồi có bằng chứng.

### 1.2. Bài toán xuyên suốt

Ứng dụng giả **Sổ tay hiện trường**, mã **APP-101**, bundle ID giả `com.example.fieldnotes`, phát bản **REL-42** cho iPhone/iPad. Nhân viên tạo báo cáo kiểm tra có ảnh, vị trí tùy quyền, lưu nháp offline và đồng bộ khi có kết nối. Mỗi doanh nghiệp có tenant, nhân viên thường và quản lý. Gói `PRO-101` mở chức năng xuất báo cáo PDF. Một tính năng `AI-999` chưa phát hành. Backend gồm API identity/tenant, dữ liệu ghi chú và hệ thống push; có một điểm cần review đòi quét **QR fixture**. Nhóm cũng có dự án phụ kết nối cảm biến Bluetooth `SENSOR-201` để minh họa tình huống phần cứng bắt buộc.

| Ký hiệu | Định nghĩa sử dụng trong bài |
|---|---|
| `APP-101` | Ứng dụng Sổ tay hiện trường; **sản phẩm hư cấu**. |
| `REL-42` | Candidate build iOS cần App Store Review. |
| `TENANT-REVIEW` | Tenant giả biệt lập chứa dữ liệu thử, không phải dữ liệu khách hàng. |
| `REV-STAFF` | Tài khoản review vai trò nhân viên; tạo/xem ghi chú của mình. |
| `REV-MANAGER` | Tài khoản review quản lý; xem/duyệt dữ liệu synthetic đúng quyền. |
| `REV-EXPIRED` | Tài khoản review có quyền subscription đã hết hạn để kiểm purchase flow. |
| `PRO-101` | Nhóm quyền trả phí gắn product/entitlement đã phát hành. |
| `DRAFT-101` | Bản nháp offline giả của REV-STAFF. |
| `OP-301` | Operation ID giả để kiểm đồng bộ/idempotency sau retry. |
| `QR-TEST-101` | QR fixture không chứa secrets, trỏ tác vụ trong TENANT-REVIEW. |
| `SENSOR-201` | Thiết bị Bluetooth giả định cho nhánh bắt buộc có phần cứng. |
| `AI-999` | Feature **chưa phát hành**, không tạo lối review giả cho nó. |
| `RNOTE-42` | Bản Notes for Review dự kiến, không phải submission thật. |

**SPECIAL_NOTE** được giao rỗng; không có **PRACTICE_CONTEXT** riêng. Mọi mã tài khoản, URL, thời gian, tiền, phiên bản và điều kiện thử trong bài đều là **fixture đào tạo**, không phải credentials hoặc giao dịch App Store thực tế. Phần bài tập C1–C20 về sau **độc lập hoàn toàn** với nhau.

## 2. Apple thực sự cần xem gì: App Completeness và Accurate Metadata

### 2.1. Ba lớp phải đúng đồng thời

~~~mermaid
flowchart LR
    BUILD[Signed and uploaded iOS build] --> REVIEW[Reviewer on Apple test device]
    ACCESS[Demo account or approved full demo mode] --> REVIEW
    BACKEND[Available backend and external services] --> REVIEW
    NOTES[App Review Information and test steps] --> REVIEW
    REVIEW --> VERIFY[Actual functionality and metadata verified]
    VERIFY --> RESULT[Review outcome]
~~~

Một bộ screenshot đẹp không thay thế account login. Một account hoạt động không thay backend đã tắt. Một video mô phỏng không đương nhiên thay thế thao tác thực nếu Apple yêu cầu chức năng phải dùng được trên device.

### 2.2. Hai mục App Review Guidelines liên quan trực tiếp

- **2.1 App Completeness:** app phải hoàn chỉnh, metadata/URL hoạt động, không crash hoặc chứa placeholder; cung cấp demo account, bật backend; IAP phải hoàn chỉnh, nhìn thấy và test được. Với nghĩa vụ không thể cấp demo account, có thể cần demo mode **được Apple đồng ý trước**.
- **2.3.1 Accurate Metadata:** mô tả chính xác **tính năng mới và thay đổi** trong Notes for Review, chỉ rõ nơi reviewer tìm được, không viết chung chung “bug fixes” nếu có luồng mới cần xem. Không quảng bá năng lực chưa có.

Không coi App Review là chứng nhận mọi tính năng/OS đã được kiểm; nhóm vẫn phải làm QA production, privacy, secure storage, account ownership và update migration riêng.

### 2.3. Trường hợp không cần tài khoản

Nếu APP-101 cho xem/ghi chú cục bộ đầy đủ mà không đăng nhập và **không có chức năng account-based nào cần reviewer kiểm**, có thể đánh dấu `Sign-in required` theo đúng khả năng truy cập thực. Nhưng nếu một nút “Đồng bộ” hoặc “Quản lý đội” yêu cầu đăng nhập, phải cung cấp đường truy cập phần đó; không cố tuyên bố app “không yêu cầu sign-in” chỉ vì màn đầu có guest mode.

### 2.4. Bản cập nhật cũng phải mở được nội dung mới

App đã qua review trước không có nghĩa release mới khỏi phải khai demo account. Nếu `REL-42` thêm `PRO-101`/QR/Bluetooth/background sync, Notes phải mô tả cụ thể những gì thay đổi, ở đâu và cần điều kiện nào. Tài khoản demo cũ có thể không có role mới hoặc entitlement tương ứng; đó là lỗi **review readiness**.

## 3. App Store Connect: đúng vị trí thông tin và đối tượng đọc

### 3.1. App Review Information của phiên bản iOS

Trong App Store Connect, chọn app và phiên bản iOS được chuẩn bị review, tìm khu vực **App Review Information**. Theo [Apple — Platform version information](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/), các thành phần bao gồm:

| Trường | Vai trò | Lưu ý |
|---|---|---|
| **Contact name** | Người tổ chức có thể trả lời câu hỏi reviewer. | Không để nhân viên đã nghỉ/không trực. |
| **Contact email** | Kênh liên lạc được giám sát. | Thuộc tổ chức, có owner và backup. |
| **Contact phone** | Kênh gọi khi review cần giải thích. | Apple yêu cầu định dạng quốc tế, có ký tự `+` và country code. |
| **Sign-in required** | Cho biết reviewer cần login để dùng app. | Đặt theo ứng dụng thực, không chọn “No” để bỏ trường. |
| **Username / Password** | Credentials của **tài khoản app demo**. | Không dùng Apple Account hoặc App Store Connect API key. |
| **Notes** | Hướng dẫn, account phụ, vùng/role/thiết bị/OTP, thay đổi mới. | Apple hiện nêu tối đa **4.000 bytes**; không nhầm là 4.000 Unicode chars. |
| **Attachment (nếu cần)** | Hỗ trợ thao tác/giải thích bằng ảnh, video, tài liệu. | Có kiểm bản quyền, bảo mật và giới hạn định dạng hiện hành. |

Apple nói **App Review Information không hiển thị với khách hàng trên App Store**, tuy nhiên vẫn phải coi trường chứa demo credentials là dữ liệu nhạy cảm ở mức phù hợp: có quyền truy cập của team/App Store Connect và hệ thống lưu trữ, không đưa credentials thật vào repository công khai, screenshot store hoặc ticket public. Hãy xác nhận quyền chia sẻ dữ liệu với Apple trong quy trình phát hành của tổ chức.

### 3.2. Notes theo version

Nếu submission có **app version**, reviewer dùng App Review Information của version đó. Nếu submission không bao gồm app version, Apple mô tả việc dùng thông tin từ version được duyệt gần nhất của platform được chọn. Vì vậy phải đối chiếu **phiên bản app đang thực sự được review**, không chỉnh Notes ở một bản nháp khác rồi nghĩ review sẽ thấy.

### 3.3. 4.000 bytes không phải 4.000 ký tự tiếng Việt

Chuỗi tiếng Việt có dấu trong UTF-8 có thể sử dụng nhiều bytes/character. Nếu Notes đạt 3.900 code points nhưng 5.400 UTF-8 bytes, **vượt giới hạn 4.000 bytes** mà Apple công bố. Đọc byte count trong tool kiểm nội bộ và kiểm giao diện App Store Connect. Sử dụng link tài liệu/tệp đính kèm phù hợp khi hướng dẫn dài, tránh dồn nội dung không cần vào Notes.

### 3.4. Phân biệt ba loại “tài khoản”

1. **Tài khoản app** `REV-STAFF`/`REV-MANAGER`: reviewer dùng để đăng nhập vào APP-101.
2. **Apple Developer/App Store Connect user**: người của tổ chức dùng cấu hình listing/submission, không cấp cho reviewer bằng cách chia sẻ mật khẩu Apple Account.
3. **TestFlight tester Apple Account**: tài khoản tester nhận beta build; không nhất thiết là cùng account trong backend APP-101. Nội dung TestFlight có phần thông tin thử nghiệm riêng.

Một lỗi phổ biến là điền email đăng nhập App Store Connect của release manager vào ô Demo Account rồi reviewer không thể đăng nhập ứng dụng. Quyền App Store Connect và app-user login là hai hệ thống khác nhau.

### 3.5. Contact luôn có người trả lời

Ghi contact có quyền giải thích product và điều phối kỹ thuật trong giờ review Apple có thể liên lạc. Không hứa reviewer sẽ gọi đúng múi giờ hoặc luôn gọi để xin OTP: họ có thể yêu cầu thông tin bằng App Review messages và một cuộc gọi có thể làm review chậm. Tài khoản thử nên tự phục vụ được, không cần developer đứng chờ.

## 4. Chọn chiến lược truy cập: tài khoản demo, guest mode hay demo mode

### 4.1. Bậc quyết định thực tế

| Kiểu ứng dụng | Phương án đề xuất để reviewer truy cập | Điều phải chứng minh |
|---|---|---|
| Không cần login cho bất kỳ chức năng review nào | Đường guest/public đầy đủ nếu đúng app. | Tất cả chức năng/claim thực sự dùng được. |
| Có login cơ bản | **Demo user đang hoạt động** + password và hướng dẫn. | Fresh install login, backend, dữ liệu seed. |
| Nhiều role | Demo user chính và **tài khoản role phụ** trong Notes. | Mỗi route/chức năng quan trọng truy cập được. |
| Subscription/IAP | Demo state phù hợp, kể cả **subscription đã hết hạn** khi cần kiểm purchase flow. | Paywall và StoreKit production/sandbox conditions. |
| SSO hoặc MFA | Tài khoản/review authentication path khả dụng, code/steps trong Notes nếu cần. | Không cần điện thoại cá nhân/chấp thuận thủ công. |
| Bị cấm cấp account vì nghĩa vụ luật/bảo mật | Trao đổi với Apple và xin **chấp thuận trước** cho built-in fully featured demo mode. | Không dựng demo mode giả thiếu chức năng, không bỏ qua legal constraints. |
| Phần cứng/địa lý đặc biệt | Demo account + resources/video/hardware, hướng dẫn setup. | App chạy tương tác thật với điều kiện được mô tả. |

**Không đánh tráo khái niệm:** guest mode trong app là một tính năng bình thường; “built-in demo mode thay tài khoản khi không thể cấp demo” là ngoại lệ cần Apple chấp thuận theo Guideline 2.1(a). Một guest mode chỉ hiển thị hai màn marketing không phải full access.

### 4.2. Tiêu chí quyết định “đủ chức năng”

Reviewer có thể đi qua **create → edit → save → view → sync/share/export** trong giới hạn quyền, vùng, phần cứng hoặc IAP áp dụng. Nếu tệp PDF chỉ xuất khi role manager/PRO-101, phải chuẩn bị credential/entitlement và hướng dẫn cách xem chứ không chỉ seed một nhân viên free. Đừng tắt paywall cho reviewer theo cách che IAP flow cần kiểm.

### 4.3. Không cấp tài khoản production của khách hàng

Apple cần thử app, không cần dữ liệu khách hàng thật. Tạo **TENANT-REVIEW** với dữ liệu tổng hợp, quyền thu hẹp, resource quotas, logout/reset và backend isolation. Một account reviewer có quyền xem danh sách toàn bộ tenants là thiết kế sai; một tài khoản review có thể được cấp đúng các role **trong tenant demo** mà không cấp admin toàn hệ thống.

## 5. Thiết kế tài khoản demo tồn tại được đến khi Apple thử

### 5.1. Thuộc tính bắt buộc ở cấp nghiệp vụ

Tài khoản review phải **đăng nhập được khi Apple bắt đầu kiểm**, không chỉ vào ngày submit. Apple nêu demo account **không được hết hạn trong quá trình review**. Vì submission có thể đợi nhiều ngày hoặc được rà soát lại sau khi nhóm sửa lỗi, không tạo `REV-STAFF` với TTL cố định 24 giờ rồi hy vọng Apple mở ngay.

| Thuộc tính | Yêu cầu review readiness | Lý do |
|---|---|---|
| Trạng thái | Active, không pending invitation/email verification. | Reviewer không sở hữu inbox để hoàn tất signup. |
| Mật khẩu | Giá trị thực được lưu/cấp **chỉ qua App Review Information phù hợp**. | Không dùng placeholder/expired password. |
| Tenant | `TENANT-REVIEW` có dữ liệu tổng hợp và chính sách truy cập giới hạn. | Không được lộ dữ liệu sản xuất. |
| Role | `REV-STAFF`, `REV-MANAGER`, `REV-EXPIRED` nếu có tính năng tương ứng. | Mỗi luồng cần được review. |
| MFA/SSO | Có đường xác thực thực sự tự phục vụ hoặc code/steps hợp lệ trong Notes. | Không phụ thuộc người trực điện thoại. |
| Entitlements | Free/paid/expired theo đúng kịch bản, không che purchase flow. | Apple kiểm đầy đủ sản phẩm. |
| Backend | API auth/data/media/receipt services hoạt động trong quá trình review. | Tài khoản đúng vẫn login fail nếu backend tắt. |
| Dữ liệu | Có ít nhất một bản ghi mẫu có thể xem/sửa/xuất theo role. | Tránh trang trống khiến feature không thể tìm thấy. |
| Khôi phục | Owner có thể reset dữ liệu/credential khi bị lỗi mà không phá bài review đang chạy. | Không tạo account dùng một lần. |
| Quan sát | Telemetry an toàn, lỗi phân loại được nhưng không ghi password/OTP/PII. | Triage khi reviewer báo vấn đề. |

### 5.2. Không dùng tài khoản quá đặc quyền

Một account “super-admin all tenants” có thể giúp Apple nhìn thấy nhiều màn nhưng đồng thời cho phép thao tác với người dùng thật. **Full feature access** trong review không đồng nghĩa **bỏ authorization**; hãy tạo synthetic tenant, scope thích hợp và các role giả có quyền đúng nghiệp vụ. Nếu manager phải duyệt note của staff, chuẩn bị hai account đã được gắn quan hệ đó và nói rõ trình tự.

### 5.3. Gói seed data tối thiểu

~~~yaml
reviewFixture: APP-101-REL-42
tenant: TENANT-REVIEW
accounts:
  - handle: REV-STAFF
    role: staff
    entitlement: basic
    status: active
  - handle: REV-MANAGER
    role: manager
    entitlement: pro
    status: active
  - handle: REV-EXPIRED
    role: staff
    entitlement: expired
    status: active
records:
  - id: DRAFT-101
    owner: REV-STAFF
    kind: offline-note
    text: Synthetic inspection note
    synced: false
  - id: NOTE-201
    owner: REV-STAFF
    status: awaiting-manager-review
  - id: NOTE-202
    owner: REV-MANAGER
    status: complete
policy:
  noRealCustomers: true
  externalMessaging: disabledForFixture
  payments: storekitTestPathOnly
~~~

Đây là mô tả dữ liệu **chưa chạy** và không được tự tạo thành file ngoài hai tệp bài học. `payments: storekitTestPathOnly` là mục tiêu policy của fixture, **không** phải một switch có thể bảo đảm Apple thanh toán test chỉ bằng YAML. Cần kiểm cơ chế StoreKit sandbox khi review trên bản phân phối phù hợp.

### 5.4. Không seed dữ liệu dễ gây hiểu lầm

Tên “Công trình Trần Văn A” trên screenshot có thể vô tình trùng người thật; nên dùng tên giả rõ như “Demo – Hạng mục 01”. Ảnh camera có thể dùng đồ vật/khung cảnh có bản quyền được phép; không mang ảnh một công trường khách hàng vào review tenant. Đơn hàng/thanh toán không giả tạo giao dịch tài chính thật; dùng entitlement/subscription sandbox hoặc fixture backend an toàn theo loại nghiệp vụ.

### 5.5. Thử trên phiên mới hoàn toàn

QA phải thử **fresh install/clear app state theo quy trình cho test device**, không dùng simulator đã có Keychain token cũ. Với iOS, gỡ app rồi cài lại **không luôn là biện pháp xóa mọi Keychain item**; test “fresh user” cần đảm bảo trạng thái account/auth thật, không dựa suy luận “uninstall = sạch 100%”. Làm bài test không có cached credentials, không VPN developer-only, không account đã whitelist theo thiết bị.

### 5.6. Không tự xóa account khi hết release

Sau khi bản được duyệt có thể còn review lại hoặc khi gửi update mới, nên tài khoản reviewer cần lifecycle/quy trình rotate có thông báo cập nhật App Review Information. Không để credential mặc định dễ đoán lâu dài; account test cô lập, được giám sát, rate-limited và không có quyền xem dữ liệu thật. Đóng/rotate theo governance sau khi kết thúc nhu cầu review và có replacement được xác nhận.

## 6. OTP, MFA, SSO và passkey: mở review không đồng nghĩa bỏ bảo mật

### 6.1. Apple yêu cầu cung cấp auth code khi cần

[Apple — Provide information for a complete review](https://developer.apple.com/help/app-review/before-submitting-for-review/complete-review/) yêu cầu: nếu app cần **mã xác thực thay cho hoặc bổ sung mật khẩu**, cung cấp code/cách phù hợp trong Notes **trước khi review**. Việc Apple phải gọi developer để lấy mã có thể làm quá trình chậm. Tuy nhiên nhiều OTP theo thời gian không thể đưa một mã tĩnh hôm nay dùng cho tuần sau, vì vậy cần chuẩn bị **đường test auth hợp lệ trong hệ thống sản phẩm** mà không rò/giảm bảo mật production.

### 6.2. Ma trận lựa chọn theo cơ chế

| Auth flow | Vấn đề thực tế | Chiến lược review phù hợp cần kiểm |
|---|---|---|
| Email/password | Reviewer không có user active. | Tài khoản `REV-STAFF` đã active, không cần xác minh inbox. |
| Email OTP | Mã gửi vào inbox mà reviewer không kiểm. | Demo account có luồng auth do chính sách hỗ trợ; cung cấp code/đường nhận mã được chấp thuận trong Notes. |
| TOTP 30 giây | Mã thời điểm submit sẽ hết hạn. | Một cơ chế review-specific an toàn và được đội bảo mật phê duyệt, không hứa mã tĩnh dùng mãi. |
| Push approve | Notification đến máy developer đang nghỉ. | Chuyển sang review auth path độc lập/hợp lệ; không yêu cầu manual approval không có người trực. |
| SMS quốc gia cụ thể | Apple reviewer có thể không dùng số điện thoại nội địa đó. | Sandbox test identity không cần SIM thật, hoặc auth route hợp lệ/Apple-approved demo mode. |
| SAML/OIDC SSO | Enterprise IdP chặn user ngoài domain/VPN. | Demo IdP/test organization hoặc accepted alternative được mô tả; không chia password admin IdP. |
| Passkey | Reviewer không sở hữu credential từ máy developer. | Cho phép credential enrollment trong demo tenant hoặc account path khác có policy; không gửi private passkey. |
| Sign in with Apple | Tài khoản thực gắn Apple Account reviewer. | Kiểm account linking/onboarding và access; không yêu cầu reviewer dùng Apple Account nhân viên. |

### 6.3. Không đưa secrets thật vào tài liệu công khai

Mẫu bài chỉ viết `<REVIEW_USERNAME>`, `<REVIEW_PASSWORD>`, `<REVIEW_OTP_METHOD>`. **Không** điền giá trị thật vào Markdown repo, bản QA public, issue tracker, video/screenshot, source code hoặc câu trả lời gửi user. Nếu một code tĩnh dành riêng cho demo thực sự được sử dụng theo chính sách của ứng dụng, phải bảo đảm **chỉ có hiệu lực trong tenant/review identity**, giới hạn scope, audit và rate limit; không triển khai “master OTP” dùng được cho mọi account.

### 6.4. Một luồng OTP “bypass cho Apple” dễ gây lỗi bảo mật

Ví dụ anti-pattern: backend nhận header `X-APP-REVIEW: true` do client tự gửi rồi bỏ qua OTP cho mọi user. Kẻ tấn công có thể giả header và chiếm account; đây là **lỗ hổng xác thực**, không là phương án hỗ trợ review. Nếu có bypass theo review-specific identity, server phải xác thực người gọi/tenant, scope và chỉ bypass yếu tố được phê duyệt, vẫn tuân mục đích bảo mật; ưu tiên giải pháp chuẩn hơn như IdP test fixture/approved demo-mode.

### 6.5. Review code không phải service account credential

Nếu Apple yêu cầu “authentication code” cho đăng nhập, không trả lời bằng `ASC API private .p8`, APNs key hoặc Apple Developer login. App Reviewer đang thực hiện **end-user workflow**; API code-signing/publisher secrets của tổ chức không cần và không nên cung cấp.

### 6.6. Thời gian hiệu lực

Đừng đặt giới hạn OTP/session mà renderer trình bày không cho reviewer biết. Nếu review account có refresh/session revocation theo bảo mật, đường **đăng nhập lại** vẫn phải hoạt động khi session hết hạn. Cần test cold start, clock skew, app suspend/resume, device restart và login từ IP/quốc gia không phải công ty, nhưng không hạ defenses cho tài khoản production.

## 7. Sign in with Apple, passkey và tài khoản doanh nghiệp

### 7.1. Sign in with Apple không phải cách “cho Apple tự đăng nhập”

App có **Sign in with Apple** vẫn phải cho reviewer sử dụng chức năng thực. App Store reviewer không có nghĩa tự động thuộc Team của ứng dụng hoặc tự có tài khoản backend đã được seed. Kiểm first-time Apple ID consent, email relay, chuyển credential Apple→app user, unlink/delete account và recovery khi token không có. Không yêu cầu reviewer đăng nhập bằng Apple ID cá nhân của developer vì đó là chia sẻ quyền không an toàn.

### 7.2. Trường hợp app đòi invite

Nếu nhân viên chỉ tham gia workspace khi manager mời, cấp `REV-STAFF` **đã gia nhập TENANT-REVIEW**. Nếu sản phẩm cần review **onboarding invite**, có thể cung cấp một account thử khác và invitation route chưa dùng, nhưng tránh email invitation hết hạn trước review hoặc invitation bị “tiêu thụ” bởi QA. Với invite một lần, chuẩn bị cơ chế reset, không làm reviewer phải chờ team thủ công.

### 7.3. SSO nội bộ và quản trị domain

Doanh nghiệp có thể giới hạn IdP theo device compliance/VPN, CA certificates hoặc địa chỉ mạng. Nếu Apple không có thiết bị MDM của công ty, reviewer không thể tái hiện. Không tắt enforcement global để “cho qua review”; chuẩn bị **test IdP, demo tenant, sandbox hardware, hướng dẫn và tài liệu** theo luật và App Review Guidelines; nếu không thể cho account do nghĩa vụ legal/security, trao đổi và xin prior approval cho full demo mode.

### 7.4. Passkey không có password để gửi

Passkey dựa khóa riêng được lưu trong authenticator và assertion được server verify; không cung cấp “password passkey” hay khóa riêng cho Apple. Có thể hỗ trợ first-time passkey enrollment cho demo tenant hoặc login alternative có phạm vi, nếu đó là hành vi sản phẩm thực và phù hợp bảo mật. Đừng dựng màn “demo passkey” chỉ hiển thị animation nhưng không tạo tài khoản/không truy cập phần chức năng khác.

### 7.5. Account deletion và quyền của reviewer

Apple có quy định về account deletion với ứng dụng cho phép tạo account; reviewer có thể kiểm đường xóa tài khoản. Review user/tenant cần data lifecycle cho phép thử mà không vô tình xóa toàn bộ môi trường cho các ca sau; chuẩn bị **account fixture có thể tái tạo**, backup seed script và quyền tách staff/manager. Không ẩn nút delete account chỉ khi nhận ra reviewer đang dùng app.

## 8. Nhiều role, subscription/IAP và kịch bản tài khoản đã hết hạn

### 8.1. Một credential không thể đại diện mọi quyền

REL-42 có `REV-STAFF` để tạo ghi chú và `REV-MANAGER` để duyệt/đọc báo cáo của staff; reviewer cần **hai role hoặc một cách chuyển role hợp lệ**. Nếu tính năng Export PDF nằm sau `PRO-101`, chuẩn bị phương án reviewer thấy **cả trạng thái entitlement có quyền** lẫn **luồng mua/khôi phục khi chưa có quyền**. Không để tài khoản duy nhất là “superuser” làm biến mất paywall và authorization checks.

### 8.2. Lưu ý đặc biệt của Apple về subscription

Apple hiện yêu cầu trong [Provide information for a complete review](https://developer.apple.com/help/app-review/before-submitting-for-review/complete-review/): nếu app có **auto-renewable subscriptions**, hãy cung cấp **demo account có subscription đã hết hạn** để App Review kiểm toàn bộ purchase flow. `REV-EXPIRED` là tài khoản này trong fixture. Đừng chỉ cung cấp account “Pro trọn đời” làm mọi IAP biến mất.

### 8.3. StoreKit không đồng nghĩa backend giả entitlement tùy tiện

App Store review có sandbox và quy trình thiết lập IAP khác so với mua thật. Trạng thái `expired` trong backend chỉ giúp trình bày paywall, nhưng Apple có thể kiểm **StoreKit product listing, purchase/restore và server entitlement sync** thực. Đọc [Apple — Configure In-App Purchases for review in the sandbox](https://developer.apple.com/help/app-review/before-submitting-for-review/configure-in-app-purchases/) và [App Review Guidelines 2.1(b)](https://developer.apple.com/app-store/review/guidelines/). Không tạo “đã mua” giả để lách StoreKit hoặc giấu sản phẩm in-app purchase đang chờ review.

### 8.4. Các account states nên có

| Review identity | Role | Entitlement | Lối kiểm |
|---|---|---|---|
| `REV-STAFF` | Staff | Basic | Ghi note, chụp ảnh, lưu offline, xem pending sync. |
| `REV-MANAGER` | Manager | Pro active | Duyệt note, truy cập Export PDF khi đó là feature thật. |
| `REV-EXPIRED` | Staff | Pro expired | Thấy paywall, kiểm purchase/restore path theo StoreKit environment. |
| `REV-NEW` *(tùy chọn)* | New user chưa có tenant | None | Kiểm onboarding nếu app có signup/invite thật. |

**Không** cần tạo tất cả role nếu app không có chúng. Nhưng nếu app có chúng, lập ma trận để không bỏ sót chức năng review. Mọi credentials bổ sung được mô tả trong **Notes**; không public email/mật khẩu trên listing.

### 8.5. Paywall có điều kiện quốc gia

Nếu `PRO-101` không sẵn có ở vùng mà Apple reviewer đang thử, giải thích regional pricing/availability và quyền test; tốt nhất kiểm **sản phẩm IAP đã Approved/Ready for Review theo đúng state** và available theo quy trình Apple. Đừng đổi region/price trái policy để mở reviewer mà sản phẩm thật vẫn chặn. Nếu một IAP configured nhưng reviewer không thấy hoặc không kiểm được, ghi lý do cụ thể trong review notes theo Guideline 2.1(b), không im lặng.

### 8.6. Trạng thái expired khác revoked account

`REV-EXPIRED` hết **subscription** nhưng tài khoản đăng nhập phải **vẫn hoạt động**. Nếu auth account tự hết hạn cùng subscription, reviewer không thể vào paywall. Đây là thiết kế dữ liệu test rất phổ biến sai: entitlement expiry không được đồng nhất với account expiry.

## 9. Backend và các hệ thống ngoài: reviewer phải thử được từ mạng của họ

### 9.1. “Bật backend” gồm nhiều thành phần

REL-42 phụ thuộc:

~~~mermaid
flowchart LR
  APP[iOS APP-101 reviewed build] --> AUTH[Identity and session API]
  APP --> DATA[Notes / media API]
  APP --> SYNC[Offline queue reconciliation]
  APP --> IAP[StoreKit and entitlement service]
  APP --> PUSH[APNs registration and server]
  APP --> GEO[Geolocation permissions and optional map service]
  AUTH --> TENANT[TENANT-REVIEW]
  DATA --> TENANT
  SYNC --> TENANT
~~~

Chỉ kiểm `GET /health == 200` trên máy CI không đủ: DNS/TLS trust, network egress, login token exchange, account roles, media upload, review tenant data, subscription service và permission handling có thể thất bại độc lập. QA cần thử từ **mạng không phải LAN/VPN công ty**, trên một iPhone/iPad tương thích với build gửi Apple.

### 9.2. Các loại blocker phải phát hiện trước

| Điều kiện | Triệu chứng reviewer nhìn thấy | Hướng xử lý |
|---|---|---|
| IP allowlist chỉ cho văn phòng | Login spinner/403/time-out. | Dùng review/test service được truy cập hợp pháp, không whitelist bừa mạng Internet. |
| VPN hoặc MDM bắt buộc | Không vào được API hoặc ứng dụng yêu cầu chứng chỉ doanh nghiệp. | Đánh giá test tenant/demo mode và gửi setup/hardware info được Apple chấp thuận. |
| Backend tự sleep vì “sau giờ làm” | Reviewer nhận 5xx ban đêm. | Đảm bảo availability trong cửa sổ review không có lịch cố định. |
| TLS chain/certificate bị lỗi | App Transport Security/network request fail. | Sửa TLS đúng, không tắt ATS toàn app để qua review. |
| CDN/media test URLs hết hạn | Ảnh không hiển thị hoặc download fail. | Cấp nội dung tồn tại/reissuable, review notes nêu luồng test. |
| Email/SMS OTP vào mailbox private | Reviewer không thể xác minh. | Review-specific auth access/notes hợp lệ. |
| Feature flag theo user/IP | Chức năng không hiện khi reviewer dùng account. | Release-cohort mapping rõ, seed review role/flags. |
| Server receipt/IAP environment sai | Paywall không tải, restore purchase fail. | Kiểm StoreKit sandbox/production dispatch đúng. |
| API rate limit khóa demo sau QA | Reviewer bị 429/locked account. | Giới hạn hợp lý, reset/test load và contact owner. |
| Thời gian test dữ liệu quá ngắn | Note/QR/token đã expire. | Seed tài nguyên có tuổi thọ phù hợp review, reset dễ. |

### 9.3. Sandbox và production không được giả giống nhau

Sandbox có thể hỗ trợ tạo demo records và simulate payments, nhưng reviewer phải dùng **app build gửi Apple**, chứ không phải developer build có flag `skipAuthentication` hay URL local. Nếu ứng dụng được phát hành gọi production backend, cần một review tenant **cách ly trong môi trường tương thích production**; nếu dùng staging endpoint riêng, phải giải thích và kiểm rằng đó là đường Apple thực được phép kiểm, không tạo app review-only chứa khác biệt cốt lõi so với bản đến người dùng.

### 9.4. Review không có lịch giờ cố định

Không thiết kế support theo “mở tài khoản hôm submit rồi tắt sau 6 tiếng”. Các lần review/resubmit có thể xảy ra sau đó, ở múi giờ khác. Owner có nghĩa vụ theo dõi availability/credentials và phản hồi có kiểm soát. Nếu backend outage phát sinh khi review, sửa nguyên nhân và thông tin Apple qua kênh App Store Connect phù hợp; không đổ lỗi cho reviewer.

### 9.5. Không phá bảo mật để tiện review

Đừng tắt ATS/pinning/security headers, disable authorization toàn API, hardcode “Apple reviewer secret” trong IPA hoặc cho phép mọi client truy cập TENANT-REVIEW. Đường demo phải tuân cùng xác thực/giới hạn tài nguyên cần thiết, có exception phạm vi hẹp khi thực sự được kiểm duyệt nội bộ.

## 10. Feature flags, rollout và cách tìm chức năng mới

### 10.1. Tính năng phải **hiển thị** với reviewer

REL-42 có thể chứa code Export PDF nhưng server flag chỉ bật cho một số tenants. Apple guideline **2.3.1(a)** yêu cầu mô tả tính năng và thay đổi mới cụ thể trong Notes for Review, đồng thời phải truy cập được để kiểm. Vì vậy cần định nghĩa **review tenant availability** trước submit:

~~~yaml
release: REL-42
reviewTenant: TENANT-REVIEW
featureAvailability:
  notesCreate: enabled
  mediaAttachment: enabled
  offlineDrafts: enabled
  optionalLocation: enabledWithPermission
  exportPdf: enabledForManagerPro
  aiReport: disabledNotShipped
rollout:
  regionRestrictions: noneForShippedCapabilities
  employeeOnlyFeature: false
  paidFeatureAccessibleVia: REV-MANAGER
  expiredPurchaseFlowVia: REV-EXPIRED
~~~

Đây chỉ là **inventory minh họa**, không phải flags đã được cấu hình trong backend thật.

### 10.2. Feature flags không tạo lối tắt gian dối

Nếu production user sẽ không có `exportPdf` trong vùng X, không nên bật nó riêng cho review chỉ để Apple đánh giá feature khác thực tế. Review tenant có thể cần được cấp role/subscription hợp lệ để xem tính năng **thực đã ship**, nhưng không giả một màn UI thiếu backend hoặc bypass purchase/permissions. Cần minh bạch regional availability và trạng thái rollout trong Notes.

### 10.3. Tên tính năng trong Notes phải dẫn đến một đường UI

Ví dụ tốt: “Sign in as REV-MANAGER → Workspace → Notes → Open NOTE-201 → Approve → Export PDF”. Ví dụ yếu: “Some new functions are available in the app.” Một reviewer không biết menu nằm trong tab nào, có thể không tìm thấy dù account đủ quyền.

### 10.4. AI-999 chưa phát hành

Không đưa `AI-999` vào screenshot, bản mô tả App Store hoặc Notes như tính năng dùng được. Nếu một build chứa nút vô hiệu “AI coming soon”, xem nó có đáp ứng policy về placeholder app và accurate metadata không; nên loại khỏi release nếu không hoàn thiện, không gợi reviewer dùng tính năng chưa hoạt động.

### 10.5. Cohort theo region/OS/version

Nếu iPadOS có chức năng drag-and-drop nhưng iPhone không có, Notes phải nêu thiết bị/OS kiểm được. Nếu availability phụ thuộc quốc gia hoặc chính sách doanh nghiệp, mô tả rõ và cung cấp đường test phù hợp; Apple yêu cầu thông tin **regional differences** khi cần. Không hứa cùng trải nghiệm ở mọi nước khi app chỉ tích hợp dịch vụ địa phương.

## 11. Phần cứng ngoài, QR, Bluetooth, camera: cung cấp điều kiện thực

### 11.1. Trường hợp cần thiết bị thật

Apple [Provide information for a complete review](https://developer.apple.com/help/app-review/before-submitting-for-review/complete-review/) nêu: ứng dụng phụ thuộc phần cứng bắt buộc cần video **quay app chạy trên thiết bị Apple vật lý đang ghép nối/tương tác với thiết bị ngoại vi**, không chỉ một **screen recording**. Việc cung cấp video/hardware documentation không tự miễn các điều kiện khác; khi Apple yêu cầu thêm tài nguyên/thiết bị, cần chuẩn bị theo hướng dẫn.

### 11.2. Minh họa SENSOR-201

~~~text
Fixture:
  App APP-101 + test Bluetooth sensor SENSOR-201
  Sensor sample data: 24.5 degC, battery 87% (synthetic)
  iPhone test device paired to SENSOR-201

Evidence video:
  show physical iPhone and sensor in one scene
  open real app screen with expected permissions
  initiate scan/pairing, show connection confirmation
  capture one sample value and its app display
  demonstrate disconnect/retry behavior when applicable

Review Notes:
  model, supported OS/region, prerequisites, review contact
  link/attachment handling according to Apple guidance
~~~

Không quay màn app rồi ghép ảnh sensor stock thành “đã pair”; điều đó không chứng minh phần cứng tương tác thực. Nếu Apple cần mượn thiết bị/hardware, phối hợp qua App Review trước khi submit/when requested, theo cách được Apple chấp nhận.

### 11.3. QR fixture

Nếu một chức năng yêu cầu quét QR nhưng reviewer không có mã, cung cấp **QR-TEST-101** ở Notes/attachment **nếu Apple cho phép định dạng** hoặc mô tả đường tạo/mã mẫu qua UI. QR không chứa production API keys, tên khách hàng, địa chỉ nhạy cảm hay token cho phép thao tác admin ngoài tenant demo. Nếu QR là one-time/expiring, cần đảm bảo có thể tạo lại hoặc có mã review hợp lệ trong thời gian chưa biết trước; không in mã one-time được QA tiêu thụ rồi gửi Apple.

### 11.4. Camera/microphone/Photos access

Reviewer có thể từ chối permission ở lần đầu. App phải không crash và cho biết vì sao một chức năng cần camera/media/mic. Ghi rõ cách dùng ảnh tổng hợp hoặc ảnh demo được cho phép. Đừng cố kích hoạt/ghi âm người dùng ngoài ý muốn; không gửi sample ảnh có mặt người thật hoặc thông tin thiết bị cá nhân.

### 11.5. NFC, BLE, external accessory, CarPlay, Watch

Các thiết bị/entitlements có yêu cầu platform và quyền riêng. App chỉ có đường kiểm khi hardware đã ghép/cấu hình đúng; mô tả device model, supported protocol, setup và permission prompt trong Notes. Với ứng dụng Watch/extension, build cần ký/entitlement đúng, nhưng đây là một điều kiện riêng với tài khoản login; không nhầm “test demo login PASS” thành “external hardware PASS”.

### 11.6. Tình huống không thể giao phần cứng

Nếu không thể cung cấp hardware hợp lý vì giới hạn vật lý/pháp lý, trao đổi với Apple sớm; có thể gửi video bắt buộc và tài liệu đầy đủ, nhưng **không hứa Apple nhất định chấp nhận thay thiết bị**. Thiết kế demo mode khi thực sự không thể dùng demo account phải theo yêu cầu **prior approval**, không tự thay bằng video mô phỏng không kiểm chứng.

## 12. Vị trí, quyền OS, vùng địa lý và các hạn chế nền iOS

### 12.1. Bắt đầu từ các state permission

Với `FEATURE-103`, review flow cần kiểm:

| OS state | Kỳ vọng app | Đầu vào Notes cần cung cấp nếu khó thấy |
|---|---|---|
| Not determined | App hỏi quyền theo ngữ cảnh, có explanation. | “Mở Notes → Add location” chứ không bắt bật Settings trước. |
| Denied | Vẫn dùng ghi chú không cần vị trí nếu product hỗ trợ. | Mô tả fallback thay vì yêu cầu reviewer cấp quyền trái ý. |
| Authorized approximate | Xử lý accuracy theo quyền, không giả tọa độ chính xác tuyệt đối. | Nêu khác biệt nếu UX chính xác có điều kiện. |
| Authorized precise | Cho phép attach location khi có tín hiệu và feature thật. | Không hứa tọa độ cố định trên mọi thiết bị. |
| Restricted / Location Services disabled | Có thông báo và cách thử lại phù hợp, không crash. | Không giả đây là “permission denied” có thể bật trong app. |

Một phép thử không thể yêu cầu reviewer đang ở đúng công trường của công ty nếu app chỉ hoạt động trong geofence khép kín. Cần môi trường test/location fixture hợp lệ, mô tả điều kiện region và evidence thật. Không thêm code bí mật “if Apple reviewer then fake GPS success” để che việc geofencing không sử dụng được.

### 12.2. Background tasks không có SLA tức thì

iOS có hạn chế BGTaskScheduler, background URLSession, power/network/locked device. Nếu app xử lý offline sync theo OS, Notes nên hướng dẫn:

~~~text
1. Sign in as REV-STAFF.
2. Disable network, create and save DRAFT-101.
3. Re-enable network and reopen app.
4. Observe pending/synced state; allow iOS scheduling as applicable.
5. Verify the server record only after actual acknowledgement.
~~~

Không hứa “đợi đúng 5 giây, task nền sẽ chạy” nếu scheduler không bảo đảm. Với demo có background feature, cung cấp video/chứng cứ thực khi khó tái tạo trong review, đồng thời phải có UI phản hồi đúng khi chưa đồng bộ.

### 12.3. Camera/Photos sandbox và privacy usage strings

App cần `Info.plist` purpose strings khi truy cập APIs có yêu cầu; ngoài ra phải test permission denied, limited/selected photos và scene lifecycle. Reviewer có thể dùng ảnh trong Photos trên thiết bị riêng; đừng yêu cầu họ cung cấp ảnh cá nhân hoặc quyền full photo library nếu app thực chỉ cần picker một ảnh.

### 12.4. Geo restrictions và dịch vụ địa phương

Nếu API công trình chỉ trả dữ liệu cho công ty tại Việt Nam hoặc cần phép kiểm tài khoản doanh nghiệp, reviewer bên ngoài có thể không thấy. Cần **tenant demo với geodata giả và backend đáp ứng từ nhiều vùng**, hoặc quy trình hợp lệ/approved demo/hardware evidence. Trong Notes, mô tả rõ restrictions và giải pháp review; không tắt Geo/IP checks trên toàn hệ thống để bypass.

### 12.5. Khi reviewer không cấp quyền

Không coi một bài test permission denial là lý do từ chối reviewer, cũng không ép họ bật mọi quyền để xem chức năng khác. Những feature không phụ thuộc camera/location phải tiếp tục hoạt động; nếu product thực sự không thể chạy thiếu một quyền, cần giải thích hợp lý và đối chiếu [App Review Guidelines — Privacy, User Data](https://developer.apple.com/app-store/review/guidelines/).

## 13. Lưu trữ offline và tính toàn vẹn khi reviewer đổi tài khoản

### 13.1. Tài khoản demo cần dữ liệu bền để thử

APP-101 có bản nháp `DRAFT-101` của `REV-STAFF`, đính ảnh giả, chưa sync. Review phải có đường kiểm:

1. Login `REV-STAFF` trong `TENANT-REVIEW`.
2. Tắt mạng của thiết bị, tạo ghi chú “Kiểm tra hạng mục số 01”.
3. Save draft, verify UI hiển thị trạng thái đã lưu offline thật.
4. Thoát/restart app theo test; mở lại cùng user, draft vẫn tồn tại.
5. Có mạng → cho phép sync theo điều kiện; kiểm server acknowledged.
6. Logout staff, login manager; manager chỉ xem dữ liệu **được chia sẻ/duyệt đúng quyền**, không xem local private drafts của staff ngoài nghiệp vụ.

Nếu app không thể sync khi offline do thiết kế, không quảng cáo có thể và không seed trạng thái giả. Có thể cung cấp một draft ban đầu cho reviewer, nhưng QA cần kiểm **khả năng tạo mới**, không chỉ mở record có sẵn.

### 13.2. Không reset review data giữa lúc đang review

Nếu cron dọn `TENANT-REVIEW` mỗi 30 phút, reviewer có thể đang sửa note thì mất. Hãy xác định lifecycle data demo phù hợp thời gian review không xác định trước, hoặc có cơ chế reset mà không phá active sessions. Lịch reset phải được điều phối và ghi release owner. Tách dữ liệu mẫu bất biến và dữ liệu reviewer có thể tạo thay đổi; tránh một shared account mà hai reviewer cùng sửa một note khiến state không xác định.

### 13.3. Multi-account và stale async callbacks

Trên một thiết bị iOS, user A logout, user B login; response mạng cũ cho A có thể đến sau. Test callback không được ghi token/note A vào cache/database của B, nhất là khi hai role khác nhau. Chữ ký iOS/App Store approval không tự đảm bảo điều này; cần owner/session generation guard và phân vùng data theo user/tenant.

### 13.4. Idempotency và trình bày dữ liệu

`OP-301` là operation ID giả. Nếu server đã nhận tạo note nhưng client timeout, retry sau khi có mạng không được tạo report trùng. Apple reviewer có thể thực hiện cùng bước nhiều lần, nên backend fixture phải chịu retry hợp lệ, có trạng thái “pending”/“synced” rõ; nếu yêu cầu reviewer bấm chính xác một lần, review environment quá mong manh.

### 13.5. Dữ liệu thử vẫn cần bảo vệ

Mặc dù dùng synthetic data, hành vi reviewer tạo record vẫn cần access logs phù hợp, idempotency và retention policy. Không thêm backend analytics theo dõi reviewer quá mức hoặc lưu password/OTP trong logging. Debug bằng identifiers/latency/error category, không dùng full payload chứa ảnh/token.

## 14. Ứng dụng lĩnh vực quản lý, quyền riêng tư và tài liệu pháp lý/hỗ trợ

### 14.1. App Review cần tài liệu theo loại sản phẩm

[Apple — Provide information for a complete review](https://developer.apple.com/help/app-review/before-submitting-for-review/complete-review/) nhấn mạnh lĩnh vực **chịu quản lý pháp lý** và nội dung được bảo hộ phải có chứng cứ quyền/giấy phép thích hợp. Ví dụ gồm ứng dụng medical có chẩn đoán/điều trị, cryptocurrency exchange, một số lĩnh vực tài chính và phần mềm dùng nội dung có bản quyền. APP-101 chỉ giả lĩnh vực kiểm tra công trình; nếu sau này claim chứng nhận an toàn hoặc hành nghề, phải xem luật/giấy phép từng vùng, không coi demo account thay giấy phép.

### 14.2. Liệt kê phụ thuộc ngoài app

Một Notes tốt có thể nêu:

- Dịch vụ auth/API quản lý dữ liệu để đăng nhập và sync.
- Quyền camera, photo picker, location, notification và mục đích trong app.
- IAP/StoreKit và backend entitlement, nếu tồn tại.
- SSO/third-party IdP, QR scanner hoặc Bluetooth sensor cần setup.
- Vùng được hỗ trợ, iPhone/iPad và OS versions QA đã kiểm.
- Bất kỳ content provider/AI service thật sự dùng; không liệt kê AI-999 chưa ship như đang có.

Không đính kèm admin cloud console, VPN root certificate, API secret hay database dump. Nếu tài liệu nhạy cảm cần gửi qua cơ chế Apple hỗ trợ và được phép, chỉ cung cấp tối thiểu dữ liệu cần review.

### 14.3. App Privacy và data collection

Nếu APP-101 thu ảnh, vị trí, diagnostics, account identifiers và sử dụng SDK analytics, App Privacy details phải phản ánh data collection/sharing thực. Demo tenant không thay trách nhiệm công khai chính sách dữ liệu. Không viết “không thu thập gì” vì reviewer chỉ nhìn thấy sample data; production có thể khác.

### 14.4. Quyền tạo/xóa tài khoản

Nếu app cho tạo account, kiểm đường **account deletion** theo App Review Guidelines. Reviewer cần thấy chức năng đúng, kể cả khi account review bị xóa; chuẩn bị rebuild fixture để resubmit. Không ẩn nút delete account với role demo vì sợ mất account; có thể khiến reviewer không kiểm được compliance.

### 14.5. UGC, nội dung giao tiếp và moderation

Nếu app cho người dùng upload nội dung người khác xem được, cần controls UGC phù hợp (moderation/report/block khi policy yêu cầu). Reviewer cần dữ liệu giả để xem hành vi chính, không bị ép mở nội dung có hại hoặc PII thật. Đừng tắt moderation backend trong review tenant khiến flow khác production.

## 15. Built-in demo mode: trường hợp ngoại lệ có **chấp thuận trước**

### 15.1. Điều kiện nêu trong Guideline 2.1(a)

Apple cho phép **built-in demo mode thay cho account** khi không thể cung cấp demo account vì nghĩa vụ **pháp lý hoặc bảo mật**, với **prior approval** của Apple và demo mode thể hiện **đầy đủ chức năng**. Đây không phải “một guest homepage” hoặc lý do chung “công ty không thích chia mật khẩu”; nhóm phải đánh giá rào cản thực sự và trao đổi với App Review.

### 15.2. Ba mức “demo” không tương đương

| Mẫu | Có đủ điều kiện thay account? | Vấn đề |
|---|---|---|
| Landing screen với ba ảnh minh họa. | **Không.** | Không thực hiện chức năng. |
| Video thao tác đầy đủ nhưng app không thể dùng. | Không tự đủ; có thể là chứng cứ bổ sung hardware. | Không thay full interactivity theo mặc định. |
| Built-in sandbox mode đầy đủ có create/edit/delete, camera/QR, role, permission, export, offline. | **Chỉ khi được Apple chấp thuận trước và phù hợp nghĩa vụ không thể cấp account.** | Cần tránh bypass data/auth/purchase không tương đương production. |

### 15.3. Feature parity và backend behavior

Nếu demo mode không dùng production auth vì pháp lý, vẫn phải cho reviewer quan sát nghiệp vụ cốt lõi bằng data giả và chính sách bảo mật rõ. Tránh xây nhánh code hardcode return success cho mọi API khi user thực có thể fail; đó là misleading “full functionality”. Demo mode phải đủ để Apple đánh giá sản phẩm mà không trở thành cửa hậu vào dữ liệu thật.

### 15.4. Xin chấp thuận và lưu quyết định

Ghi nghĩa vụ không cấp được account, loại chức năng, phạm vi demo, cách thao tác và evidence; trao đổi qua [App Review help](https://developer.apple.com/app-store/review/) và kênh Apple phù hợp. Lưu quyết định/điều kiện Apple đưa ra cùng release ID. Không tự nộp dựa trên giả định “Apple từng chấp nhận demo mode của app khác”.

### 15.5. Không hứa bảo đảm

Không viết “chỉ cần làm demo mode là được duyệt” hoặc “video đủ thay mọi phần cứng”. Apple quyết định review outcome theo guideline và điều kiện từng app. Nếu không có prior approval và không thể cung cấp account, đánh dấu **BLOCKED** cho submission, thay vì làm liều.

## 16. Dữ liệu bí mật, phân quyền và kiểm soát truy cập tài khoản review

### 16.1. Phân vùng dữ liệu

~~~mermaid
flowchart TB
  PROD[Production tenants and user data] -->|strict isolation| BOUNDARY[Authorization boundary]
  REVIEW[TENANT-REVIEW synthetic users and records] --> BOUNDARY
  APP[APP-101 reviewed build] --> AUTH[Auth service]
  AUTH --> SCOPE{Verified account and tenant}
  SCOPE -->|REV-STAFF| STAFF[Only permitted staff records]
  SCOPE -->|REV-MANAGER| MANAGER[Permitted manager reviews]
  STAFF --> REVIEW
  MANAGER --> REVIEW
~~~

Sơ đồ mô tả **điều kiện muốn đạt**, không phải bảo đảm bảo mật. Phải test server-side authorization với test identities thật; kiểm UI che button không đủ nếu API vẫn cho user A đọc data B.

### 16.2. Credential treatment

| Thông tin | Nơi phù hợp để cung cấp/giữ | Không làm |
|---|---|---|
| Demo username/password | App Review Information có quyền trong App Store Connect; secret vault nội bộ cho owner. | Commit vào repo, ticket public, in screenshot App Store. |
| Tài khoản role bổ sung | Notes for Review theo quy định Apple và access governance. | Cung cấp admin production. |
| OTP/mã review | Kênh Notes/approved workflow hợp lệ, scope demo user và TTL phù hợp. | Master bypass code dùng cho mọi user. |
| QR sample | Notes/attachment approved với synthetic payload. | QR chứa token toàn quyền hoặc customer identifier. |
| API secrets/Apple Developer credentials | Secure backend/vault/key service, không cần đưa reviewer. | Nhúng IPA, đưa vào Notes. |
| Audit logs | Server-side privacy-safe event metadata. | Password, OTP, session token, nội dung ảnh thật. |

### 16.3. Retention không biến demo account thành tài khoản yếu vĩnh viễn

“Demo account không hết hạn trong review” không có nghĩa giữ mật khẩu yếu nhiều năm. Dùng account có password mạnh/rotation owner, lifecycle gắn submission và khả năng truy cập cho reviewer. Trước khi rotate, cập nhật App Review Information và thử fresh login; không rotate bất ngờ khi Apple đang review. Sau khi kết thúc, đánh giá nhu cầu resubmission/update trong tương lai.

### 16.4. Account lockout và abuse

Review account có thể bị brute force/DoS nếu credentials lộ. Không public credentials, rate limit phù hợp, alert anomalies và recovery owner. Nếu account bị khóa, không tắt rate limits toàn hệ thống; unlock/reset tài khoản review và cập nhật thông tin qua App Store Connect.

### 16.5. Bảo vệ dữ liệu khi có nhánh xuất PDF/chia sẻ

Nếu reviewer tạo/chia sẻ PDF, đảm bảo nội dung thuộc TENANT-REVIEW, không gửi email/SMS thực tới khách hàng hoặc upload cloud bucket public chứa tên người. Có thể dùng sink email sandbox cho fixture nếu không làm sai chức năng cần review; giải thích khác biệt. Không đổi behavior app production để che tính năng chia sẻ thực có rủi ro.

## 17. Viết Notes for Review để reviewer làm theo không cần đoán

### 17.1. Một cấu trúc dễ đọc trong giới hạn 4.000 bytes

1. **Tóm tắt:** mục đích app, đối tượng, thay đổi mới từ bản trước.
2. **Bắt đầu:** login credentials trong trường chính; tài khoản role phụ nếu cần.
3. **Thao tác:** 3–7 bước UI ngắn để kiểm mỗi feature quan trọng.
4. **Điều kiện:** mạng, location, camera, QR/video, hardware, OS/device, backend và vùng.
5. **IAP/subscription:** expired account/paywall, purchase/restore steps nếu có.
6. **Ngoại lệ/hỗ trợ:** contact/email/phone, permissions, limitations thật và đường giải quyết.

Apple nêu Notes **tối đa 4.000 bytes**. Không nhét source code logs, thông tin doanh nghiệp riêng tư hoặc giấy phép dài hàng nghìn dòng vào trường text; dùng attachment/cơ chế Apple cho phép và tóm tắt tối thiểu.

### 17.2. Mẫu Notes bằng tiếng Anh (placeholders, không phải credentials thật)

~~~text
APP-101 / iOS / REL-42
Purpose: A field-inspection notebook for authorized staff and managers.
New in this version: Offline draft recovery and manager PDF export.

Primary demo login:
Use the Sign-in required username/password fields in App Store Connect.
Tenant: TENANT-REVIEW (synthetic records only).

Staff workflow:
1. Sign in as the primary staff demo user.
2. Open Notes -> New -> Add a sample photo -> Save.
3. Disable network, create an offline note and reopen it.
4. Restore connectivity; inspect Pending/Sync status.

Manager workflow:
Use the separate manager demo account provided in Review Notes.
Open Workspace -> Approvals -> NOTE-201 -> Approve -> Export PDF.
No real customer data or external messages are involved.

Subscriptions:
Use the separate demo account with an expired subscription to review
the paywall, StoreKit purchase and Restore Purchases flow.

Optional permissions:
Camera/photos for attachments; location only when explicitly requested.
Denial does not prevent basic note-taking.

QR/Hardware:
QR-TEST-101 is a synthetic test resource provided in an attachment.
If SENSOR-201 hardware is required, see the physical-device
demonstration video and pairing notes.

Backend:
The review tenant and required endpoints remain available during review.
Contact: use the organization contact fields in App Store Connect.
~~~

Đây là **mẫu viết** có account names/paths giả, không được dán thẳng vào App Store Connect trước khi owner cung cấp **credentials có thực**, kiểm Notes byte count và xác minh đường UI. Nếu release không có phần cứng, bỏ đoạn đó; không quảng cáo hardware chỉ để Notes trông đầy đủ. Review information phải mô tả đúng chức năng và tên menu hiện tại trong app.

### 17.3. Không tạo email/phone giả cho reviewer thật

Trường Contact phải có tên/email/phone **của người trực được tổ chức ủy quyền**. Trong bài học không có địa chỉ và số thực, nên không chế một email giống địa chỉ công ty rồi giả đã được giám sát. Không yêu cầu người học đăng credentials vào học liệu.

### 17.4. Bảo vệ thông tin trong Notes

Apple thiết kế ô credentials và Notes để hỗ trợ review; vẫn phải giới hạn đúng dữ liệu cần thiết. Không đưa database password, cloud admin, private signing key, API publisher token, APNs private key, production SSH/VPN credentials hoặc customer PII. Nếu QR fixture được cung cấp, payload phải synthetic và privilege thấp. Xem [Apple — App Store review details API](https://developer.apple.com/documentation/appstoreconnectapi/app-store-review-details) để quản lý tự động dưới quyền phù hợp.

### 17.5. Gắn Notes với build/role/proof

Notes có thể nói “Export PDF new in REL-42” nhưng build phải thực hỗ trợ; nếu `REV-MANAGER` không có `PRO-101` sẽ chỉ thấy paywall, reviewer tưởng feature missing. Owner cần thực hành từng bước trên **đúng build được gửi Apple**, record expected screen, account, entitlement, network state và evidence.

### 17.6. Đừng cho contact là điều kiện bắt buộc của mọi bước

Tránh câu “Email support để được kích hoạt account mỗi khi đăng nhập”. Contact là kênh giải quyết khó khăn, không thay một demo login tự dùng được. Với backend cảnh báo abuse, review user có thể cần unlock; nên chuẩn bị owner và kiểm trước thay vì cố yêu cầu reviewer chờ người trực.

## 18. Hướng dẫn reviewer theo role và theo đường đi trong app

### 18.1. Nhân viên

~~~text
Login: REV-STAFF (actual credentials in official App Review fields)
Home -> Workspace TENANT-REVIEW -> Notes -> New
Title: "Demo inspection item"
Take/choose a synthetic picture -> Save draft
See list/details; if offline, see Pending Sync state
Logout when finished
~~~

Không yêu cầu reviewer tìm màn “Add note” bằng suy đoán nếu app có nhiều navigation tabs. Mô tả path ngắn và trạng thái expected, không dài dòng hướng dẫn từng pixel.

### 18.2. Quản lý

~~~text
Login: REV-MANAGER (separate demo role in Notes)
Workspace TENANT-REVIEW -> Approvals -> NOTE-201
Approve -> Open report -> Export PDF
Expected: synthetic report with no real customer data
~~~

Không cấp manager quyền xem toàn bộ user accounts production. Nếu approval làm record biến mất khỏi danh sách sau thao tác, QA cần seed đủ fixtures cho các lượt review; nêu nếu reset state cần thực hiện, không để reviewer rơi vào màn rỗng.

### 18.3. Thuê bao hết hạn

~~~text
Login: REV-EXPIRED (authentication active, subscription expired)
Open Export PDF -> Paywall / subscription offer
Review purchase eligibility in the supported StoreKit test environment
Review Restore Purchases behavior where applicable
~~~

Không yêu cầu Apple reviewer nhập số thẻ thật; app phải tuân StoreKit và sandbox controls do Apple cung cấp. Apple yêu cầu subscription expired account để thấy entire purchase flow; product states và StoreKit transactions phải test thực.

### 18.4. Luồng permission bị từ chối

~~~text
Login: REV-STAFF
Open New Note -> Add location
Choose Don't Allow in the iOS permission prompt
Expected: location omitted; note can still be saved
If this is not actual behavior, fix the build before submitting.
~~~

**Permission denied là một trạng thái hợp lệ.** Đừng viết Notes ép “hãy luôn bấm Allow” để tránh crash; sửa app trước submit.

### 18.5. Đường đi từ deep link

Nếu app yêu cầu mở universal link/App Clip, cung cấp **test URL hợp lệ, public HTTPS và không chứa auth token cá nhân**. Đảm bảo iPhone/iPad ở trạng thái fresh install vẫn mở được đúng route, không cần Safari đã đăng nhập tài khoản công ty. Khi link chỉ có hiệu lực một lần hoặc có expiration, cung cấp phương án tái tạo theo quy trình review.

### 18.6. Bảo đảm mỗi tài khoản đủ dữ liệu

`REV-STAFF` có một note draft và một note pending, `REV-MANAGER` thấy pending approval, `REV-EXPIRED` không bị khóa đăng nhập. Nếu dữ liệu đã bị consume bởi QA, reset fixture trước submit. Một hướng dẫn đúng cú pháp nhưng record `NOTE-201` không tồn tại vẫn là review blocker.

## 19. TestFlight Beta App Review khác với App Store review production

### 19.1. Hai bề mặt thông tin

| Thuộc tính | TestFlight external beta | App Store app version |
|---|---|---|
| Kênh | TestFlight, external tester distribution. | App Store submission/release. |
| Review | TestFlight Beta App Review theo điều kiện Apple. | App Review cho app version và các item. |
| Information | **TestFlight → Test Information**, beta description, features to test, feedback email, review notes khi cần. | **App Review Information** của version, contact, sign-in, Notes. |
| Tài khoản trong app | Cần nếu beta có account-based features. | Cần nếu app review có account-based features. |
| Trạng thái & chính sách | Beta không thay App Store production approval. | App version phải qua review và release workflow. |

[Apple — Provide test information](https://developer.apple.com/help/app-store-connect/test-a-beta-version/provide-test-information) mô tả quy trình TestFlight Test Information và lưu ý thông tin beta có thể khác thông tin để submit lên App Store. Không copy TestFlight credentials của beta đã hết hạn rồi tin production review vẫn login được.

### 19.2. Internal và external testers

TestFlight internal testers thuộc quyền App Store Connect và external testers có bước beta review theo điều kiện Apple. Việc **internal tester đã dùng thành công** không bảo đảm reviewer của Apple có account/tenant/SSO/peripheral cần thiết. Ngược lại, Apple có thể kiểm bản beta và bản production ở các thời điểm khác; phải theo dõi từng submitted build.

### 19.3. Sự khác biệt của dữ liệu môi trường

TestFlight app có thể dùng môi trường backend khác production nếu app được cấu hình như vậy, nhưng review notes phải nêu đúng và không che capabilities. Quan trọng là bản reviewer cài **thực** gọi endpoint/feature flags nào, không phải chỉ tên track “Beta”.

### 19.4. App Store release không phải “beta tiếp theo”

Guideline 2.2 nói demo/beta/trial versions không thuộc App Store theo cách thông thường; dùng TestFlight cho beta. Không gửi ứng dụng chỉ là prototype không hoàn chỉnh, rồi đính lời giải thích “reviewer hãy bỏ qua crash” trong Notes. Product phải được test ổn định và có đủ metadata/URLs.

### 19.5. TestFlight test instructions là dữ liệu versioned

Nếu bản beta có chức năng QR SENSOR-201 nhưng bản production đã bỏ, thay test notes/attachments tương ứng. Nếu bản iOS chính thức có thêm Pro Export, không giữ beta notes cũ chỉ giải thích Note Create. Theo dõi bundle ID/build number/capabilities, không chỉ so screenshot.

## 20. Kiểm trên thiết bị thật và bản build đúng kênh

### 20.1. Người review không dùng môi trường developer của bạn

Apple khuyến nghị test app trên compatible devices; trong App Review Notes có thể nêu thiết bị/OS đã kiểm. App Store distribution khác run từ Xcode debug: code signing, StoreKit, push environment, entitlement, Keychain access, App Transport Security, background behavior, privacy prompt và app startup có thể thay đổi.

### 20.2. Một ma trận cốt lõi

| Cấu hình | Điều cần chứng minh |
|---|---|
| iPhone, app fresh install | Login bằng account review mà không dùng cached Keychain. |
| iPad, landscape/split view nếu hỗ trợ | UI route/permissions không mất nút, các role vẫn truy cập. |
| iOS mới trong supported range | Auth prompt, permission flow, upload, BGTasks không crash. |
| iOS cũ trong supported range | Không dùng API mới mà không có availability guard. |
| Wi‑Fi/cellular (nếu phù hợp) | Backend không chỉ hoạt động trên mạng cơ quan. |
| Offline→online | DRAFT-101 tồn tại, sync state đúng, không duplicate OP-301. |
| Login A→B | Account/tenant data isolation. |
| IAP sandbox | Product visible, paywall, purchase/restore flow và expired entitlement. |
| Denied location/camera | Fallback đúng, không bắt buộc mọi quyền cho notes basic. |
| Bluetooth SENSOR-201 | Video physical device + peripheral, pairing/permission thật. |

### 20.3. Kết quả “đã kiểm” phải có nguồn

Nếu đội chưa có iPad hoặc thiết bị Bluetooth thì ghi **NOT TESTED**, không khai “đã test iPadOS” vì screenshot giả lập. Nếu unit mock báo success nhưng production build có endpoint sai, đó không đủ evidence. Test report cần build ID, bundle ID, device/iOS, tenant, user role, timestamps và expected/observed; không log password/OTP/PII.

### 20.4. Không đòi reviewer làm việc của QA

Reviewer cần truy cập chức năng và app hoàn chỉnh; không gửi build crash, bảo “vui lòng thử ba lần vì backend đang deploy” hoặc yêu cầu họ bật developer mode. Notes là hướng dẫn đường đi chứ không là danh sách bug đã biết chưa xử lý.

### 20.5. Chứng minh review readiness trước submit

Một QA không tham gia phát triển nhận **chỉ** những thông tin mà reviewer sẽ thấy: build candidate, credentials qua channel được phép, Notes và QR/hardware docs. Nếu QA không thể hoàn thành luồng chính trong điều kiện đó, Apple cũng có nguy cơ không thể. Đây là rehearsal quan trọng hơn việc developer đã đăng nhập bằng account admin từ nhiều tháng.

## 21. Preflight trước submit và giám sát trong thời gian review

### 21.1. “Green build” chỉ là một trong các tín hiệu

~~~mermaid
flowchart TD
  CANDIDATE[REL-42 archive and App Store submission] --> INVENTORY[Review identities, roles and tenant inventory]
  INVENTORY --> REHEARSAL[Independent QA fresh device rehearsal]
  REHEARSAL --> SERVICES[Backend, SSO, StoreKit, QR, hardware readiness]
  SERVICES --> NOTE[Version-specific App Review Information / Notes]
  NOTE --> GATE{All review access gates pass?}
  GATE -->|No| FIX[Fix identity, data, build, services or notes]
  FIX --> REHEARSAL
  GATE -->|Yes| SUBMIT[Submit authorized items to App Review]
  SUBMIT --> MONITOR[Monitor service health and App Review messages]
  MONITOR --> OUTCOME[Approved or issue-response workflow]
~~~

### 21.2. RACI trước và trong review

| Đầu việc | Owner chính | Backup/đầu mối |
|---|---|---|
| Test accounts, role, tenant, lifecycle | Identity/backend owner | Security/on-call |
| Build và iOS capability/permission parity | iOS release engineer | QA iOS |
| StoreKit items, subscription states | Monetization engineer | App Store Connect manager |
| Network/APIs/uptime/QR service | Backend/SRE | Incident response |
| Hardware demo evidence, quyền sử dụng video | Product QA/hardware owner | Legal/privacy |
| Notes, Contact và App Review messages | Release manager/App Manager | Account Holder/Admin |
| App Privacy/regulated docs | Privacy/legal owner | Product owner |

Một người có thể giữ nhiều vai trò ở đội nhỏ, nhưng vẫn phải ghi ai có quyền **sửa thông tin trong App Store Connect** và ai trực khi Apple cần thêm thông tin.

### 21.3. Khả dụng của dịch vụ không phải “bật một lần”

Tài khoản demo không được expire trong khi chờ review; backend/IdP/QR/media/services phải khả dụng trong khoảng chưa xác định. SRE giám sát lỗi theo categories và test định kỳ bằng synthetic login có scope được kiểm soát. Không nhắn hứa thời điểm Apple bắt đầu review để tắt môi trường ngoài khoảng đó.

### 21.4. Rehearsal độc lập có giá trị lớn

Giao Notes và test login cho một QA **chưa từng đăng nhập tenant**, cung cấp đúng artifact được phân phối và dùng Wi‑Fi khác mạng văn phòng. QA thử cả role staff/manager/expired, cold start, account switch, denied permissions, QR và StoreKit; ghi các bước không tái hiện. Nếu QA chỉ hoàn tất nhờ dùng dev admin console, đó là **FAIL** review readiness.

### 21.5. App Store Connect trạng thái là nguồn sự thật

Build uploaded/processed không đồng nghĩa đã submit App Review. “Waiting for Review”, “In Review”, “Unresolved Issues”, “Rejected”, “Approved/Ready for Distribution” có nghĩa khác nhau; cần đọc [Apple — App and submission statuses](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-submission-statuses/). Đừng nói “review đã pass” vì có một internal TestFlight build thành công.

## 22. Khi Apple báo không thể kiểm: phản hồi theo nguyên nhân

### 22.1. Xem App Review messages và Guideline cụ thể

Apple gửi thông báo lỗi/chưa chấp thuận trong **App Store Connect → App Review**; có thể reply và đính kèm screenshots/documentation. [Apple — Reply to App Review messages](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/) và [Contact App Review](https://developer.apple.com/help/app-review/after-submitting-for-review/contact-app-review/) nêu quy trình. Nếu disagree với outcome, có App Review Board appeal workflow riêng; không dùng reply text thông thường để thay thủ tục appeal.

### 22.2. Chẩn đoán đúng tầng

| Reviewer báo | Kiểm trước | Phản hồi phù hợp |
|---|---|---|
| “Invalid credentials” | Username/password, account active, tenant role, backend auth. | Reset đúng review account; cập nhật field/Notes, test fresh. |
| “Requires verification code” | Email/SMS/TOTP/SSO MFA, code TTL, reviewer access. | Cung cấp auth path/code hợp lệ trong Notes, không lộ production bypass. |
| “Feature not visible” | Role, subscription, flag, locale/device, exact build. | Hướng dẫn UI cụ thể hoặc sửa app/entitlement. |
| “Blank screen” | API/TLS/network, data seed, account permission, app crash. | Reproduce trên external network, fix root cause. |
| “Purchase cannot be tested” | StoreKit sandbox, Paid Apps Agreement, product state, expired account. | Sửa IAP config/flows; nêu steps và account. |
| “External hardware unavailable” | Sensor compatibility, video physical device, resource delivery. | Bổ sung video/thiết bị tài liệu theo Apple. |
| “App inaccessible in region” | Country/region flags, backend IP restrictions, content rules. | Giải thích hạn chế và cung cấp authorized review access. |
| “Insufficient notes” | Missing path, roles, new-feature info, contact. | Notes version-specific, ngắn và có bước tái hiện. |
| “Crash after login” | Device/OS, app lifecycle/Keychain, backend responses. | Fix binary và submit updated build nếu cần. |

### 22.3. Mẫu phản hồi theo evidence

~~~text
Hello App Review,

Thank you for the report about login on APP-101 / REL-42.
We reproduced the issue using a clean installation on a supported iPhone.
The review account had a missing tenant assignment; this has been corrected.

The demo credentials in App Review Information are current.
Please sign in using the primary demo account, then open
Workspace -> Notes -> New.
For the manager role, the separate account and steps are in Notes.

The backend is currently accessible over the public test path.
Our review contact can provide additional details through App Store Connect.
~~~

**Đây là template giả, chỉ dùng khi các khẳng định “đã reproduce/đã sửa” thật sự được kiểm.** Không gửi Apple một email “vấn đề đã sửa” khi chưa làm gì. Không chèn password/OTP vào reply nếu kênh chính thức/field phù hợp đã hỗ trợ và không cần thiết; bảo vệ secrets.

### 22.4. Sửa metadata và sửa binary khác nhau

Nếu thiếu một hướng dẫn trong Notes, có thể cập nhật review information theo tính khả dụng App Store Connect và reply mà không bắt buộc build lại. Nếu binary crash, endpoint hardcoded sai, permission prompt sai hay feature không tồn tại, cần sửa app/build/submission theo quy trình. Apple có thể cho resubmit cùng build sau **metadata rejection** khi đã sửa metadata; không xem đó là quyền lách một lỗi binary.

### 22.5. Không phản hồi khi chưa biết root cause

Khi reviewer báo không vào được nhưng đội chưa reproduce, trả lời lịch sự, yêu cầu thông tin cần thiết (device/OS/step), cung cấp account đã được xác minh và hướng dẫn; không khẳng định “chắc lỗi mạng của Apple” hoặc xin Apple tắt security của họ. Nếu live backend outage, kích hoạt incident owner và khôi phục thật.

### 22.6. Appeal và expedited review là quy trình khác

Nếu phản đối quyết định, dùng [App Review Board appeal](https://developer.apple.com/help/app-review/after-submitting-for-review/appeal-to-the-app-review-board/) theo yêu cầu Apple. Yêu cầu expedited review theo [Apple — Request an expedited review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-an-expedited-review/) dành trường hợp đặc biệt, không là cách bù cho tài khoản demo bị khóa hoặc thiếu Notes.

## 23. Quản trị thay đổi của tài khoản review qua nhiều phiên bản

### 23.1. Review fixture cần version và người sở hữu

~~~yaml
reviewManifestId: APP-101-REVIEW-REL-42
platform: ios
bundleIdentifier: com.example.fieldnotes
build: REL-42
reviewTenant: TENANT-REVIEW
auth:
  primaryHandle: REV-STAFF
  roles: [staff, manager, expired-subscription]
  passwordValue: NOT_STORED_IN_MANIFEST
  mfaPath: approved-review-fixture
features:
  - notes
  - offline-draft
  - manager-approval
  - export-pdf
hardware:
  qrFixture: QR-TEST-101
  bluetoothSensor: OPTIONAL_BY_BUILD
owners:
  release: release-manager
  identity: backend-auth-owner
  privacy: privacy-reviewer
status: proposal-not-submitted
~~~

Đây là **đoạn code minh họa trong bài học**, không thêm file ngoài phạm vi được giao. Các giá trị `NOT_STORED_IN_MANIFEST` và `proposal-not-submitted` cố ý ngăn hiểu nhầm là credentials/submit thật. Manifest có thể giữ role/asset handles/public metadata, **không giữ password/OTP hoặc API keys**.

### 23.2. Bản update có thể làm credential cũ không còn phù hợp

Nếu REL-43 đổi login sang passkey-only, `REV-STAFF` username/password của REL-42 có thể không còn đăng nhập được; phải chuẩn bị enrollment hoặc Apple-approved path trước submit mới. Nếu tenancy backend đổi, seed lại đúng tổ chức; nếu StoreKit subscription product identifiers thay, kiểm expired account/paywall. Không copy/paste Notes cũ một cách máy móc.

### 23.3. Offboarding người quản lý tài khoản demo

Nếu account/tenant chỉ có developer đã nghỉ biết cách reset, review có thể dừng. Tài sản không phải private signing key, nhưng vẫn là **operational release dependency**. Cần runbook, owner, backup, logs và recovery qua tài khoản tổ chức. Không công khai root credentials để giảm phụ thuộc cá nhân.

### 23.4. Tránh để account review thành backdoor

Review identity không phải người dùng ngoại lệ vượt mọi policy. Quyền hạn trong tenant demo, rate limit, monitoring và revoke rotation được kiểm soát. Một custom header `review=true` do app tự gửi để bypass auth là nguy cơ bảo mật, không dùng. Hạn review account phải đủ thời gian, nhưng không tồn tại mã tĩnh yếu không quản lý mãi mãi.

### 23.5. Lịch thay đổi dữ liệu mẫu

Nếu QA làm cạn `NOTE-201` bằng việc duyệt và export, cần có seed/rebuild có quyền. Đừng tự reset giữa lúc review; chọn cách tạo nhiều sample records, idempotent operations, reset on request và owner monitor. Một bài review phải **có thể thử lại** mà không yêu cầu developer trực máy.

## 24. Quyết định Go/No-Go cho “đã sẵn sàng rà soát”

### 24.1. Các điều kiện cứng

| Gate | Điểm dừng |
|---|---|
| **G1: App completeness** | Binary crash, placeholder, nonfunctional URLs hoặc chức năng chính chưa ship → **NO-GO**. |
| **G2: Login/access** | Reviewer không đăng nhập được, account hết hạn, MFA code không có path → **NO-GO**. |
| **G3: Data/role** | Demo có thể đọc dữ liệu khách hàng hoặc role không được kiểm đầy đủ → **NO-GO**. |
| **G4: Services** | Backend/IdP/StoreKit/QR không truy cập được qua network phù hợp → **NO-GO**. |
| **G5: Hardware** | Bắt buộc SENSOR-201 nhưng thiếu video/điều kiện review theo Apple → **BLOCKED**. |
| **G6: StoreKit** | IAP không hiện, expired account không có, sandbox config sai → **NO-GO**. |
| **G7: Review info** | Notes thiếu chức năng mới/roles/contact hoặc vượt bytes → **NO-GO**. |
| **G8: Legal/policy** | Không thể cung cấp demo account mà chưa có prior Apple approval cho demo mode → **BLOCKED**. |
| **G9: Evidence** | Không ai từng thử fresh install bằng thông tin như reviewer → **INCONCLUSIVE**. |

### 24.2. Không “PASS hết” bằng đường test giả

Không tạo một secret flag để bật tính năng chưa phát hành riêng cho Apple; không sửa UI hiển thị success nếu API không gọi được; không tự gán `subscription=active` thay StoreKit nếu Apple cần kiểm purchase; không share customer accounts để tránh seed data. Gate chỉ PASS khi **hành vi thật** được tái hiện với đúng build và review setup.

### 24.3. Kế hoạch điều phối khi lỗi giữa review

Khi account bị khóa, service outage, IAP price/config thay đổi hoặc sample QR hết hạn, owner xác minh, sửa đúng phạm vi, cập nhật Notes/App Review messages và test lại từ fresh state. Việc team chủ động liên hệ không có nghĩa Apple sẽ chấp nhận không kiểm; không hứa ETA review nếu chưa có thông tin.

### 24.4. Nguyên tắc ghi trạng thái

**PASS** = có observed evidence. **FAIL** = đường đã thử vi phạm oracle. **BLOCKED** = bị cấm/không có điều kiện được phép. **INCONCLUSIVE** = thiếu bằng chứng hoặc test sai phạm vi. **NOT TESTED** = chưa chạy. “Notes đã soạn” chỉ chứng minh documentation progress, không là full access.

## 25. Ma trận 48 ca kiểm thử cho tài khoản và điều kiện App Review

**T01–T48 là kế hoạch kiểm thử, chưa được chạy trong tác vụ soạn bài này.** Mỗi ca cần setup, trigger, expected, observed, build/role/OS, proof và cleanup. Không thử App Review bằng mật khẩu người dùng thật; dùng account/tenant synthetic và kênh chính thức.

### 25.1. T01–T12: account/role/MFA/SSO

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T01** | Clean install REL-42, login `REV-STAFF` bằng credentials trong App Review fields. | Vào TENANT-REVIEW, tạo note được, không cần cached session. |
| **T02** | Tài khoản demo hết hạn sau 24h, reviewer bắt đầu ngày thứ ba. | **FAIL** review readiness; account phải còn hiệu lực trong review. |
| **T03** | Tài khoản pending email verification. | Không tự động coi login hợp lệ; hoàn tất activation trước submit. |
| **T04** | `REV-MANAGER` có role nhưng tenant chưa gán. | Không thấy approvals; fixture/authorization check fail. |
| **T05** | `REV-STAFF` cố đọc private draft của user khác. | Server deny, không lộ note/token. |
| **T06** | `REV-EXPIRED` hết subscription nhưng auth account active. | Login thành công, paywall hiển thị. |
| **T07** | MFA gửi OTP vào số cá nhân của dev đã nghỉ. | FAIL; reviewer không thể tự truy cập. |
| **T08** | TOTP 30 giây lấy từ thời điểm submit nhiều ngày trước. | Không coi là valid code cho thời điểm review. |
| **T09** | Sandbox IdP cần VPN công ty. | Từ public network login fail; chuẩn bị authorized review path. |
| **T10** | Passkey được seed trên máy developer, reviewer dùng thiết bị khác. | Private key không tự chuyển; cần supported registration/alternative. |
| **T11** | Sign in with Apple user lần đầu chưa gắn backend account. | Onboarding/link flow chính xác, không đòi Apple Developer login. |
| **T12** | Logout staff, login manager; late staff callback trả về. | Không ghi dữ liệu/token staff vào manager state. |

### 25.2. T13–T24: dịch vụ, feature flags, quyền OS và dữ liệu

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T13** | API health=200 nhưng login endpoint 403 từ mạng ngoài. | FAIL; full path chưa available. |
| **T14** | Backend tắt ngoài giờ VN, reviewer mở ở múi giờ khác. | FAIL readiness; dịch vụ cần available suốt review. |
| **T15** | TLS certificate expired trên API media. | Upload/download fail; sửa TLS, không tắt ATS. |
| **T16** | Reviewer role có Pro nhưng `exportPdf` flag off. | Claim-to-flag mismatch; fix trước submit. |
| **T17** | Reviewer ở vùng không được service map hỗ trợ. | Notes nêu regional differences; chuẩn bị review route hợp lệ. |
| **T18** | QR test token đã hết hạn hoặc dùng một lần bởi QA. | FAIL resource readiness; cung cấp regenerable QR. |
| **T19** | Camera permission denied ở Note Create. | App xử lý fallback đúng, không crash. |
| **T20** | Location Services disabled. | Không giả có GPS, UI nêu trạng thái phù hợp. |
| **T21** | Save `DRAFT-101` khi offline, kill/restart app. | Draft bền và đúng owner. |
| **T22** | Sync timeout sau server commit rồi retry `OP-301`. | Server chỉ tạo đúng một logical operation. |
| **T23** | Manager duyệt `NOTE-201`, chạy review lại. | Có fixture/đường tái tạo, không kẹt màn rỗng. |
| **T24** | App dùng background task, reviewer đợi đúng 5 giây rồi kết luận fail. | Test phải dùng điều kiện OS thật, không giả SLA tức thì. |

### 25.3. T25–T36: IAP, phần cứng, pháp lý và demo mode

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T25** | Chỉ cấp manager Pro active, không có subscription expired user. | FAIL Apple complete-review recommendation for auto-renewable flow. |
| **T26** | `REV-EXPIRED` login được nhưng app luôn bỏ qua paywall. | FAIL purchase flow visibility. |
| **T27** | Paid Apps Agreement không Active, IAP sandbox không hiện. | NO-GO; owner xử lý agreement/config. |
| **T28** | StoreKit product ID khác App Store Connect. | Product fetch/purchase không hợp lệ; sửa config. |
| **T29** | IAP only available US, reviewer region khác, Notes trống. | FAIL; nêu restriction/test path. |
| **T30** | Backend gắn `pro=true` nhưng StoreKit purchase thực bị lỗi. | Fake entitlement PASS không đủ; StoreKit path FAIL. |
| **T31** | Bluetooth sensor bắt buộc nhưng chỉ đính screen recording. | Thiếu physical Apple-device interaction video theo Apple help. |
| **T32** | Video có cảnh iPhone và SENSOR-201 thật pair/read dữ liệu. | Evidence phần cứng có thể xem xét, chưa tự bảo đảm approval. |
| **T33** | QR chứa customer token có quyền admin. | BLOCKED privacy/security; thay synthetic scoped fixture. |
| **T34** | Medical claims nhưng không có giấy phép vùng phân phối. | BLOCKED regulated documentation. |
| **T35** | App bị cấm cấp demo account vì nghĩa vụ pháp lý, dùng demo mode không xin Apple prior approval. | BLOCKED theo Guideline 2.1(a). |
| **T36** | Demo mode chỉ chiếu một video, app thực không dùng được. | FAIL full-feature functionality requirement. |

### 25.4. T37–T48: review notes, TestFlight, publishing và incident

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T37** | Notes 4.001 UTF-8 bytes theo bộ đếm; Apple limit 4.000 bytes. | FAIL Notes length; rút gọn không mất thông tin thiết yếu. |
| **T38** | Notes thiếu thay đổi PDF export mới trong REL-42. | FAIL Guideline 2.3.1 feature disclosure. |
| **T39** | Contact phone thiếu `+` country code. | Trường không đúng định dạng Apple yêu cầu. |
| **T40** | Demo credentials đặt ở bản iOS khác version đang review. | FAIL mapping; cập nhật đúng review info được dùng. |
| **T41** | TestFlight external test info có beta credentials cũ; production dùng auth mới. | Không tự dùng lại; kiểm riêng TestFlight/App Store. |
| **T42** | App Review login lỗi, developer trả lời “Apple network issue” khi chưa reproduce. | Không có evidence; cần triage bằng bản build/tenant/logs. |
| **T43** | App chỉ sửa Notes, binary không thay đổi, metadata issue. | Xác minh quy trình edit/reply/resubmit theo trạng thái Apple. |
| **T44** | Binary crash sau login, team chỉ đổi account password. | FAIL root-cause; phải sửa binary/submit build phù hợp. |
| **T45** | App Review account chứa dữ liệu sản xuất của khách hàng. | BLOCKED; thay synthetic tenant, kiểm leakage và policy. |
| **T46** | Release manager rời nhóm, contact/owner không còn. | FAIL governance; thay authorized contact và backup. |
| **T47** | QA internal đã login từ cached session, không test fresh install. | INCONCLUSIVE cho full review access. |
| **T48** | Notes và user fixture PASS, chưa submit hoặc chạy trên App Review thật. | **NOT TESTED** cho outcome Apple, không nói “đã được duyệt”. |

### 25.5. Bằng chứng cần đính kèm nội bộ

~~~text
Test case: T01
Build: APP-101 / REL-42 / iOS
Device: <real supported model and iOS version>
Network: external Wi-Fi / no corporate VPN
Account handle: REV-STAFF (password not logged)
Tenant: TENANT-REVIEW
Expected: login, create note, see saved state
Observed: <record only after running the test>
Privacy: no real user data or authentication code in evidence
Verdict: NOT TESTED until executed
~~~

Không thu thập screen recording chứa mật khẩu/MFA QR/hồ sơ người thật. Nếu cần gửi evidence cho Apple, tuân Apple App Review attachment channel và chỉ gửi tài liệu được quyền chia sẻ.

## 26. Bài thực hành: chuẩn bị APP-101 cho App Review

### 26.1. Dữ kiện dùng chung

Học viên đóng vai release owner của **APP-101 / REL-42**. Các tính năng đã ship: ghi chú + ảnh, lưu nháp offline, đồng bộ, thêm vị trí theo quyền, duyệt manager, xuất PDF trong `PRO-101`. `AI-999` chưa ship. App có `TENANT-REVIEW` biệt lập, `REV-STAFF`, `REV-MANAGER`, `REV-EXPIRED`. Review Notes dự kiến `RNOTE-42`. App Store Connect credentials/Apple API keys khác tài khoản người dùng app. Hardware `SENSOR-201` là nhánh có phần cứng bắt buộc **chỉ khi ca riêng nêu**.

**Các ca C1–C20 độc lập tuyệt đối:** mỗi ca khởi tạo lại account, quota, quyền, subscription, backend, OS, timestamp và review status theo riêng dữ kiện của ca, không lấy kết quả C trước làm trạng thái đầu vào C sau. Không có username/password/OTP/private key thật; không sử dụng môi trường production để giải. Không chạy submit Apple thực.

### 26.2. Đề C1–C20

| Ca | Dữ kiện riêng độc lập | Câu hỏi/hành động yêu cầu |
|---|---|---|
| **C1 — Cần đăng nhập?** | App cho đọc FAQ guest, nhưng tạo/duyệt note cần account. | Có thể ghi “Sign-in required: No” để bỏ trường credentials không? |
| **C2 — Hạn tài khoản** | Demo account active lúc submit 09:00 ngày 01/03/2027, tự hết hạn sau 48 giờ; reviewer thử 09:00 ngày 06/03/2027. | Account còn hợp lệ không, hết hạn trước bao nhiêu giờ/ngày? |
| **C3 — TOTP** | Developer lưu một TOTP 30 giây ở Notes vào ngày submit; Apple thử sau 2 ngày. | TOTP có giá trị không; hướng thiết kế an toàn? |
| **C4 — Role** | Chỉ cấp `REV-STAFF`; nút Approval/PDF đòi manager Pro. | Cần thông tin/tài khoản nào bổ sung? |
| **C5 — Thuê bao** | Có auto-renewable `PRO-101`, chỉ cấp user Pro active, paywall luôn bị ẩn. | Làm sao cho reviewer kiểm toàn bộ purchase flow? |
| **C6 — Agreement** | StoreKit sandbox product có metadata đúng nhưng Paid Apps Agreement không Active. | Có nên kết luận IAP ready không, ai cần xử lý? |
| **C7 — QR một lần** | `QR-TEST-101` dùng được một lần và hết hạn 15 phút; QA quét trước khi submit. | Có thể gửi mã đó cho reviewer không? |
| **C8 — Phần cứng** | SENSOR-201 cần Bluetooth; video chỉ là screen recording, không quay iPhone và sensor vật lý. | Có đáp ứng Apple hardware evidence không? |
| **C9 — Geo restriction** | API login chỉ cho IP/vùng ở VN; reviewer kiểm từ mạng ngoài VN, không có VPN công ty. | Phân loại blocker và phương án an toàn? |
| **C10 — Offline** | User A có `DRAFT-101` chưa đồng bộ, sau restart note biến mất; ảnh chụp marketing ghi “Offline drafts preserved”. | Chỉ cần mô tả lại Notes hay phải sửa app? |
| **C11 — Notes bytes** | Review Notes có 4.180 UTF-8 bytes; giới hạn 4.000 bytes. | Vượt bao nhiêu bytes và rút gọn theo ưu tiên nào? |
| **C12 — Backend giờ hành chính** | API chỉ hoạt động 09:00–17:00 Asia/Ho_Chi_Minh; reviewer thử 04:00 cùng múi giờ giả định. | Service ready không, thiết kế availability thế nào? |
| **C13 — Downtime** | API gián đoạn từ 08:30 đến 10:15 cùng ngày, múi giờ cố định. | Gián đoạn bao nhiêu phút/giờ-phút, ảnh hưởng review ra sao? |
| **C14 — QA coverage** | Có 16 critical access test cases, 12 PASS, 2 FAIL, 2 NOT TESTED. | Tỷ lệ PASS/coverage được quan sát là bao nhiêu, GO/NO-GO? |
| **C15 — MFA bypass** | Developer đề xuất thêm header client `X-Review: true` để bỏ OTP cho mọi user. | Tại sao không chấp nhận? Phương án khác? |
| **C16 — Demo mode** | Pháp luật không cho cấp demo account, nhưng team tự làm guest mode chỉ xem video; chưa liên hệ Apple. | Có thể nộp ngay không? |
| **C17 — Review contact** | Email và số điện thoại trong review info thuộc nhân viên đã nghỉ, không ai nhận. | Sửa những gì trước submission? |
| **C18 — TestFlight** | TestFlight beta notes đầy đủ nhưng App Store production version review information trống; login bắt buộc. | Reviewer production có tự nhận beta credentials không? |
| **C19 — Rejection** | Apple báo login crash sau nhập password. Team chỉ đổi Notes và nói đã sửa. | Cần xử lý thế nào để resubmit trung thực? |
| **C20 — Data isolation** | `REV-MANAGER` từ tenant demo có thể gọi API đọc dữ liệu tenant khách hàng X bằng ID đoán được. | Có thể cấp account này cho Apple không? Cần sửa gì? |

### 26.3. Kết quả học viên cần nộp

1. **Review readiness matrix** cho `REV-STAFF`/`REV-MANAGER`/`REV-EXPIRED`: login method, role, subscription state, feature access, fixture data, owner, reset conditions.
2. **Notes for Review** hoàn chỉnh, chính xác cho REL-42 với các đường UI, account bổ sung, QR/hardware permissions và contact field (chỉ dùng placeholders trong bài, không viết credentials thật).
3. **Sơ đồ request flow** từ iOS build → auth/IdP → tenant → API/StoreKit → UI, chỉ rõ những phụ thuộc reviewer có thể không có.
4. Giải C1–C20, ghi cho mỗi ca verdict và remediation, tách **auth** với **backend**, **feature flags**, **StoreKit**, **permissions**, **policy/legal**.
5. Phép tính C2/C11/C13/C14 có **đơn vị**; ghi rõ các mốc độc lập, không cộng số liệu từ ca khác.
6. Chọn ít nhất 10 ca T01–T48 lập kế hoạch QA: setup/trigger/oracle/device/network, test nào dùng fake và test nào buộc thật.
7. Đề xuất runbook cho contact/offboarding, credential rotation, tenant reset và App Review messages, không làm lộ private keys/customer data.
8. Ra quyết định `GO/NO-GO` theo đủ nine gates mục 24, không chỉ vì TestFlight internal test PASS.

### 26.4. Tiêu chí chấm gợi ý

| Nhóm | Trọng số |
|---|---:|
| Truy cập account/role/SSO/MFA và Apple review fields | 30% |
| StoreKit, phần cứng, OS/network/region conditions | 25% |
| Bảo mật, quyền riêng tư, data isolation và legal | 20% |
| Notes, reviewer journey và vận hành khi gặp lỗi | 15% |
| QA evidence và phép tính | 10% |

**Điều kiện không đạt:** sử dụng customer account thật, đề nghị master OTP bypass production, chèn Apple Developer/API signing secrets trong Notes hoặc cho manager demo đọc tenant khách hàng. Một lời giải chỉ nói “Apple reviewer tự xử lý” cũng không đạt yêu cầu full access.

## 27. Đáp án C1–C20 và phép tính chi tiết

### 27.1. Bảng kết luận nhanh

| Ca | Kết quả | Hành động đúng |
|---|---|---|
| **C1** | Có account-based chức năng, **phải cung cấp review access**. | Đánh dấu sign-in theo thực tế và cấp demo credentials. |
| **C2** | Account hết hạn trước reviewer **72 giờ = 3 ngày**. | Không dùng TTL 48h; đảm bảo login hoạt động suốt review. |
| **C3** | TOTP 30 giây vô hiệu sau 2 ngày. | Thiết kế review auth path hợp lệ, không dùng master bypass. |
| **C4** | Staff account không thấy Manager/Pro. | Cấp `REV-MANAGER` role/entitlement đúng, hướng dẫn trong Notes. |
| **C5** | Pro active che paywall. | Cấp `REV-EXPIRED` (auth active/subscription expired) và kiểm StoreKit flow. |
| **C6** | Paid Apps Agreement không Active → IAP review readiness **FAIL**. | Account Holder xử lý agreement; test sandbox lại. |
| **C7** | QR dùng một lần đã bị QA tiêu thụ. | Tạo/reseed sample QR an toàn, có thể tái tạo trong review. |
| **C8** | Screen recording **không đủ** physical hardware evidence được Apple hướng dẫn. | Quay iPhone thật tương tác sensor thật; gửi theo Apple. |
| **C9** | Reviewer không đến được auth API. | Test region-independent demo path hoặc approved approach, không tắt protection toàn hệ thống. |
| **C10** | Offline draft bị mất là defect nghiêm trọng. | Sửa persistence/migration, QA lại; Notes không sửa được app. |
| **C11** | Vượt **180 UTF-8 bytes**. | Rút còn ≤4.000 bytes, giữ credentials/steps/hardware info cốt lõi. |
| **C12** | 04:00 nằm ngoài 09:00–17:00. | Backend phải available qua review, không ép Apple giờ văn phòng. |
| **C13** | **105 phút = 1 giờ 45 phút** downtime. | Incident response, availability monitoring, review messages nếu affected. |
| **C14** | PASS 12/16 = **75%**; đã thực thi 14/16 = **87,5%**. | **NO-GO** vì 2 FAIL + 2 NOT TESTED critical. |
| **C15** | Client header bypass là lỗ hổng auth. | Server-side verified demo identity/IdP sandbox/prior-approved demo. |
| **C16** | Thiếu prior approval và demo không đủ chức năng. | **BLOCKED**; trao đổi với Apple, xây full-feature approved mode. |
| **C17** | Contact invalid. | Chỉ định contact/backup thật, phone quốc tế + country code, verify inbox. |
| **C18** | TestFlight info **không** tự thay App Store review info. | Cập nhật đúng production version App Review Information. |
| **C19** | Crash trong binary không được sửa bằng Notes. | Reproduce/fix/upload build mới nếu cần, phản hồi thật. |
| **C20** | Cross-tenant data disclosure. | **NO-GO/security blocker**; server-side auth, isolation và test regression. |

### 27.2. C1–C4: login, thời hạn và quyền

**C1:** Guest FAQ chỉ là một phần nhỏ; create/approve note yêu cầu account nên phải cấp full review access. Không khai “Sign-in required: No” để né demo credentials. Nếu app thực có phần login, reviewer phải có cách vào tất cả luồng cần review.

**C2:** Account active lúc **09:00 ngày 01/03/2027** và có TTL **48 giờ**:

~~~text
2027-03-01 09:00  account active
        + 48h
2027-03-03 09:00  account expired
2027-03-06 09:00  reviewer tries
        - expired at Mar 3 09:00
        = 72h / 3 days after expiry
~~~

\[
T_{\mathrm{expired\ before\ review}}
=3\times24=\boxed{72\ \mathrm{giờ}}.
\]

Apple yêu cầu demo credentials **hoạt động đến khi review**, không biết trước review date. Phép tính này độc lập với giờ backend C12/C13; không cộng dồn.

**C3:** TOTP 30 giây từ lúc submit hết hiệu lực từ lâu sau 2 ngày. Đừng cung cấp một giá trị tĩnh của TOTP và bảo reviewer dùng mã đó. Thiết kế cơ chế auth phù hợp: account demo với IdP test, code/đường cung cấp mã theo Apple guidance, hoặc prior-approved full demo mode nếu có nghĩa vụ luật. Tránh master OTP skip toàn production.

**C4:** `REV-STAFF` không có entitlement manager; cần thêm `REV-MANAGER` và chỉ dẫn path tới Note Approval/Export PDF. Nếu manager phải thuộc cùng TENANT-REVIEW, seed quan hệ đúng, không cấp global superadmin. Đừng mở quyền staff để giúp reviewer thấy nút.

### 27.3. C5–C8: StoreKit và thiết bị

**C5:** Apple yêu cầu **demo account với auto-renewable subscription đã hết hạn** để kiểm toàn bộ purchase flow. `REV-EXPIRED` phải còn quyền đăng nhập nhưng expired entitlement để thấy paywall và mua/restore theo StoreKit. Tài khoản Pro active riêng vẫn hữu ích để thử export thành công.

**C6:** Nếu Paid Apps Agreement chưa Active, Apple nêu **paid IAP không hoạt động trong sandbox review**. Account Holder xử lý ở Business/App Store Connect và QA phải kiểm lại StoreKit product fetch/purchase/entitlement; không kết luận “IAP đã sẵn sàng” chỉ vì product ID đúng. Xem [Apple — Configure IAP for review](https://developer.apple.com/help/app-review/before-submitting-for-review/configure-in-app-purchases/).

**C7:** QR được QA dùng một lần, lại có TTL 15 phút, nên không thể gửi cùng cho reviewer. Cần tạo mã review khác, fixture có thể tái tạo, scope hạn chế TENANT-REVIEW và đính kèm/hướng dẫn theo Apple. Không tăng TTL vô hạn cho một token toàn quyền rồi gửi ra ngoài.

**C8:** Apple đòi video cho thấy **physical Apple device tương tác với hardware thật**, không chỉ screen recording, khi hardware required. Quay cảnh iPhone + SENSOR-201 pair/read sample và ghi setup; nếu Apple yêu cầu hardware/resources khác thì phối hợp tiếp, không bảo đảm video tự đủ.

### 27.4. C9/C10: backend access và data integrity

**C9:** Login API giới hạn IP/region VN, reviewer ngoài vùng sẽ bị 403/timeout. Không whitelist “mọi địa chỉ” hay tắt auth production; tạo test tenant/IdP hợp lệ có thể truy cập toàn chức năng từ mạng bên ngoài, nêu restrictions/steps trong Notes. Nếu nghĩa vụ pháp lý ngăn account, xin prior-approved demo mode theo Apple.

**C10:** DRAFT-101 bị mất sau restart là lỗi persistence/data integrity; sửa SQLite/Core Data/file/owner/transaction và test lại trên iPhone/iPad. Nếu sản phẩm thực không hỗ trợ offline persistence, sửa claim đúng, nhưng nếu đó là tính năng cốt lõi đã phát hành thì không được dùng Notes để che defect. Dữ liệu A phải không rơi sang B khi đổi account.

### 27.5. C11–C14: byte count, thời gian và QA coverage

**C11:** Review Notes 4.180 UTF-8 bytes, Apple giới hạn 4.000 bytes:

\[
4\,180 - 4\,000=\boxed{180\ \mathrm{bytes\ vượt}}.
\]

Rút bớt phần giới thiệu lặp/chi tiết không cần, giữ **login, role accounts, steps, OTP path, hardware, paid subscription, contact**. Không loại các điều kiện thiết yếu chỉ để đạt số bytes; dùng attachments/Apple-supported resources phù hợp.

**C12:** API chỉ chạy 09:00–17:00 VN; reviewer thử **04:00 cùng timezone**, ngoài giờ nên không truy cập được. Cần hỗ trợ 24h trong review window chưa biết trước, hoặc dịch vụ có availability thực được Apple chấp nhận; không ép reviewer đúng giờ văn phòng.

**C13:** Khoảng 08:30 → 10:15 cùng ngày:

\[
(10\times60+15)-(8\times60+30)=615-510
=\boxed{105\ \mathrm{phút}}.
\]

\[
105\ \mathrm{phút}=\boxed{1\ \mathrm{giờ}\ 45\ \mathrm{phút}}.
\]

Đây là số đo giả của **một incident**; không suy Apple SLA/cửa sổ review hoặc cộng vào C2. Nếu sự cố trùng review, cần khôi phục và phản hồi theo App Review messages.

**C14:** Trong 16 critical cases:

\[
PassRate=\frac{12}{16}\times100\%=\boxed{75\%}.
\]

\[
ExecutionCoverage=\frac{12+2}{16}\times100\%
=\frac{14}{16}\times100\%=\boxed{87{,}5\%}.
\]

Vẫn có **2 FAIL và 2 NOT TESTED** critical; không cho GO dù tỷ lệ pass 75% hoặc đã chạy 87,5%. Không gọi 75% là coverage; phân biệt pass rate trên tổng và pass rate trên executed \(12/14\approx85{,}71\%\) nếu báo metric đó.

### 27.6. C15/C16: không bypass bảo mật, không bypass prior approval

**C15:** Header do client gửi `X-Review: true` không đáng tin; attacker có thể tự thêm để bỏ OTP. Nếu backend bỏ auth cho mọi user, đây là một cửa hậu. Giải pháp là review-specific identity/IdP test có validation server-side, hợp lệ theo bảo mật và Apple Notes, hoặc Apple prior-approved full demo mode khi thật sự không thể cấp account.

**C16:** Luật ngăn demo account có thể là lý do hợp lệ **để xin** demo mode, nhưng cần **Apple chấp thuận trước** và mode **đủ chức năng**. Guest video-only thiếu create/edit/export/offline, không đủ. Status BLOCKED cho submission hiện tại.

### 27.7. C17–C20: contact, kênh review, crash và data leak

**C17:** Người liên hệ đã nghỉ không trả lời được; cần contact được ủy quyền và backup, email inbox giám sát, số điện thoại quốc tế có dấu `+`, cập nhật trên đúng version. Không đặt email giả vào bài nộp.

**C18:** TestFlight Test Information và App Store App Review Information là **các phần riêng**; Apple có thể dùng version-specific info khi review production. Cần cập nhật credentials, Notes, app changes và contact cho đúng version, không trông chờ beta info tự chuyển.

**C19:** Crash sau login là binary/runtime defect. Team phải reproduce trên build/OS, lấy privacy-safe logs, sửa code/config và tạo build mới nếu cần, thử fresh login, rồi phản hồi App Review bằng các bước đã thực sự hoàn thành. Sửa Notes không sửa crash.

**C20:** API cho manager demo đọc tenant X là **cross-tenant authorization vulnerability**, không thể cấp account đó cho Apple hay public. Phải dừng submission, sửa server-side tenant ownership/authorization, regression test staff/manager/different user và đảm bảo dữ liệu khách hàng không thể nhìn thấy qua bất kỳ API. Sau đó mới seed account review scope thấp và test lại.

## 28. Test harness minh họa: chính sách review, không cần secrets thật

### 28.1. Tách policy khỏi tài khoản và SDK thật

Test unit phù hợp để kiểm **role-to-capability**, expiry state, required account coverage và Notes byte count. Nhưng **unit fake không chứng minh** Apple App Review thực có thể login, StoreKit sandbox trả transaction, server có TLS hợp lệ hoặc Bluetooth pairing trên iPhone. Phải có integration tests, build review rehearsal và Apple review outcome.

### 28.2. Swift: một bộ rule đơn giản cho quyền

~~~swift
import Foundation

enum DemoRole: String, CaseIterable {
    case staff
    case manager
}

enum SubscriptionState {
    case none
    case active
    case expired
}

enum ReviewFeature {
    case createNote
    case approveNote
    case exportPdf
    case purchaseSubscription
}

struct ReviewAccountDescriptor {
    let handle: String
    let role: DemoRole
    let subscription: SubscriptionState
    let isAuthActive: Bool
    let tenant: String
}

func mayUse(_ feature: ReviewFeature, account: ReviewAccountDescriptor) -> Bool {
    guard account.isAuthActive, account.tenant == "TENANT-REVIEW" else {
        return false
    }
    switch feature {
    case .createNote:
        return true
    case .approveNote:
        return account.role == .manager
    case .exportPdf:
        return account.role == .manager &&
               account.subscription == .active
    case .purchaseSubscription:
        return account.subscription == .none ||
               account.subscription == .expired
    }
}
~~~

Hàm này mô tả **policy fixture riêng của APP-101**, không phải toàn bộ App Store rules; app khác có thể cho staff Pro export. Nó không phải server authorization implementation và **không được dùng như bằng chứng ngăn vượt quyền**. Việc kiểm ở client/UI phải đi kèm server-side tenant/role authorization.

### 28.3. Swift unit test bằng XCTest

~~~swift
import XCTest

final class ReviewFixturePolicyTests: XCTestCase {
    func testExpiredSubscriptionKeepsLoginAndShowsPurchase() {
        let account = ReviewAccountDescriptor(
            handle: "REV-EXPIRED",
            role: .staff,
            subscription: .expired,
            isAuthActive: true,
            tenant: "TENANT-REVIEW"
        )
        XCTAssertTrue(mayUse(.createNote, account: account))
        XCTAssertTrue(mayUse(.purchaseSubscription, account: account))
        XCTAssertFalse(mayUse(.exportPdf, account: account))
    }

    func testReviewManagerHasExportWhenPro() {
        let account = ReviewAccountDescriptor(
            handle: "REV-MANAGER",
            role: .manager,
            subscription: .active,
            isAuthActive: true,
            tenant: "TENANT-REVIEW"
        )
        XCTAssertTrue(mayUse(.approveNote, account: account))
        XCTAssertTrue(mayUse(.exportPdf, account: account))
    }

    func testAnotherTenantCannotUseReviewFixtureFeatures() {
        let account = ReviewAccountDescriptor(
            handle: "REV-STAFF",
            role: .staff,
            subscription: .none,
            isAuthActive: true,
            tenant: "CUSTOMER-X"
        )
        XCTAssertFalse(mayUse(.createNote, account: account))
    }
}
~~~

Đây là mã minh họa, **chưa biên dịch hoặc chạy trong bài**. Tên tenant được hardcode cho đơn giản trong test fake; hệ thống production cần lấy tenant từ authenticated server claims/session và xác thực quyền tại backend, không tin một chuỗi do client tự gửi.

### 28.4. Swift: đếm UTF-8 bytes của Notes

~~~swift
import Foundation

struct ReviewNoteValidation {
    let bytes: Int
    let overLimitBy: Int
    let withinLimit: Bool
}

func validateReviewNotes(_ notes: String, maxBytes: Int = 4_000)
    -> ReviewNoteValidation {
    let actual = notes.utf8.count
    return ReviewNoteValidation(
        bytes: actual,
        overLimitBy: max(actual - maxBytes, 0),
        withinLimit: actual <= maxBytes
    )
}

let example = "Kiểm thử chức năng tạo ghi chú và đăng nhập."
let result = validateReviewNotes(example)
print("Notes UTF-8 bytes:", result.bytes)
print("Within Apple limit:", result.withinLimit)
~~~

So sánh `notes.count` (Swift Character/grapheme clusters) với `notes.utf8.count` để thấy **bytes khác graphemes**. Nội dung thực còn phải review grammar, sự đầy đủ của steps, đúng contact/role/OTP và chấp nhận của App Store Connect. Code đếm bytes không chứng minh Apple Notes field đã được lưu.

### 28.5. Swift: preflight checklist theo danh mục chứng cứ

~~~swift
enum EvidenceState: String {
    case pass, fail, blocked, inconclusive, notTested
}

struct ReviewGate {
    let id: String
    let critical: Bool
    let state: EvidenceState
}

func isReadyToSubmit(_ gates: [ReviewGate]) -> Bool {
    guard !gates.isEmpty else { return false }
    return gates.allSatisfy {
        $0.state == .pass ||
        (!$0.critical && $0.state == .notTested)
    }
}
~~~

Policy trên cho phép `notTested` ở mục không critical (quy tắc nội bộ fixture); **không** có nghĩa Apple cho bỏ bất cứ requirement nào. Trong sản phẩm thật, các gate bắt buộc của policy/legal không được đánh là noncritical. Nên bảo thủ hơn khi một case thiếu bằng chứng.

### 28.6. Giao thức test role auth không lưu password vào logs

~~~text
Internal test manifest:
  tenant: TENANT-REVIEW
  accounts: REV-STAFF, REV-MANAGER, REV-EXPIRED
  credentials: pointers to approved internal secrets / ASC input, NOT VALUES
  build: REL-42, installed via intended distribution
  network: outside corporate VPN
  device: supported physical iPhone and supported iOS

Preflight:
  account credentials not expired
  tenant and permissions active
  staff create/edit/offline note works
  manager approve/PDF export works
  expired subscription sees purchase flow
  QR test resource can be regenerated
  required hardware video is prepared
  review notes are within 4000 UTF-8 bytes
  contact channels monitored

Report:
  only handle, pass/fail, error category, time, build, owner
  never raw username/password/OTP/bearer tokens/customer data
~~~

Đừng tự “test login” bằng cách giữ session từ máy developer. Hãy kiểm đường Apple có thể dùng, đi qua auth endpoints và session refresh từ lần đầu.

### 28.7. Test account đã hết hạn qua clock injection

~~~swift
import Foundation

struct DemoAccountValidity {
    let allowedUntil: Date? // nil means governed by active review lifecycle.
    let revoked: Bool

    func isUsable(at now: Date) -> Bool {
        guard !revoked else { return false }
        guard let allowedUntil else { return true }
        return now < allowedUntil
    }
}
~~~

Đây chỉ là một phần logic **fixture**. `nil` không chứng minh một account có thể sống mãi: còn disable user, tenant policy, password rotation, IdP state, backend availability. Đừng dùng client clock làm nguồn duy nhất cho server token expiry hoặc compliance; inject time cho unit test, xác minh server thật trong integration.

### 28.8. Test lỗi theo tầng

| Tầng | Có thể test bằng fake? | Phải kiểm thực thêm? |
|---|---|---|
| Notes bytes/coverage matrix | Có. | Play/App Store Connect form correctness và version mapping. |
| Role semantics của domain | Có. | Backend auth/tenant rules và UI role. |
| MFA/SSO | Fake giúp branch coverage. | External IdP, real login/redirect, timeouts. |
| StoreKit purchase/restore | StoreKit Test/sandbox hỗ trợ. | Review build/sandbox receipts/server entitlements. |
| Bluetooth pairing | Fake cho UI states. | iPhone + real accessory physical demonstration. |
| Offline persistence | DB/fault injection hỗ trợ. | Process death, locked device, real sync. |
| Review verdict | **Không thể mô phỏng để khẳng định Apple đã duyệt.** | App Store Connect official status. |

### 28.9. Cập nhật runbook sau test FAIL

Một failure phải có owner, root cause, evidence, remediation, retest và quyết định release. Đừng xoá record failure chỉ vì sau khi đổi mật khẩu một developer có thể login; phải test lại fresh install và role/StoreKit/permissions trên **đúng build và tenant**.

### 28.10. Cảnh báo về tự động hóa App Store Connect

App Store Connect API có thể quản lý review details theo quyền phù hợp, nhưng đưa demo password vào script CI/fork PR là rủi ro. Ưu tiên protected workflow, secrets manager và tổ chức quản lý access. **Không** dùng tool gọi API trong tác vụ Knowledge này; mọi code là minh họa, không thực thi và không tạo credential.

## 29. Anti-pattern: reviewer không thể dùng app dù bản build vẫn xanh

| Cách làm sai | Hậu quả | Hướng điều chỉnh |
|---|---|---|
| Đánh “No sign-in required” vì màn FAQ mở được. | Chức năng cần tài khoản bị khóa với reviewer. | Khai đúng access và cấp demo account. |
| Dùng Apple Developer Account Holder làm demo login. | Chia sẻ tài khoản quản trị không liên quan backend. | Tạo app-user login riêng trong tenant giả. |
| Gửi demo username nhưng không gửi password. | Reviewer không thể login. | Điền đầy đủ field review info phù hợp. |
| Tạo account chỉ có tuổi thọ 24 giờ. | Hết hạn trước khi Apple mở review. | Đảm bảo active xuyên suốt review/retetst. |
| Account pending invitation/email validation. | Login bị chặn ở bước không ai nhận được. | Hoàn tất activation và rehearsal. |
| Dùng account cá nhân của khách hàng để làm demo. | Rò dữ liệu/vượt quyền. | Synthetic tenant/data/roles. |
| Seed data thật rồi chỉ mờ ảnh trong Notes. | Backend vẫn chứa PII; có thể bị reviewer truy cập. | Seed synthetic từ đầu, giữ tenant isolation. |
| Cho review account global super-admin toàn doanh nghiệp. | Cross-tenant data disclosure. | Least-privilege role riêng trong tenant test. |
| Chỉ tạo một user free khi app có Manager Pro. | Feature bị ẩn. | Tài khoản role bổ sung + UI steps. |
| Cấp Pro active nhưng không có expired subscription account. | Apple không thấy purchase flow. | Chuẩn bị account auth active/entitlement expired. |
| Giả Pro entitlement để không cần kiểm StoreKit. | Purchase/restore/receipt vẫn có thể sai. | Test StoreKit sandbox và agreement. |
| Không kiểm Paid Apps Agreement status. | Paid IAP có thể không hiển thị trong review. | Account Holder kiểm Active và sandbox tests. |
| Đăng IAP nhưng không mô tả lý do không thấy trong app. | Guideline 2.1(b) issue. | Giải thích chính xác trong Notes và fix availability. |
| Lưu một TOTP hiện tại vào Notes cho tuần sau. | OTP hết hạn. | Thiết kế auth code path phù hợp và được phê duyệt. |
| Đòi reviewer gọi số di động developer để lấy OTP. | Review đình trệ/không ổn định. | Self-service review auth hợp lệ. |
| Bỏ MFA cho mọi user nếu header client `X-Review`. | Cửa hậu bảo mật. | Server-authenticated demo identity/approved alternative. |
| Gửi private passkey vào Notes. | Không đúng mô hình passkey và nguy cơ lộ secret. | Enrollment/auth alternative được support. |
| SSO chỉ chấp nhận VPN công ty. | Reviewer bên ngoài không truy cập. | Demo IdP/test route hợp lệ hoặc prior-approved mode. |
| Sign in with Apple yêu cầu Apple Account của nhân viên công ty. | Chia sẻ account, không test first-time user. | Reviewer tự dùng được supported flow với backend demo. |
| App review login API chỉ mở trên LAN. | 403/time-out. | Kiểm public/external access với bảo mật thích hợp. |
| Backend tự sleep sau giờ hành chính. | Review có thể chạy ngoài giờ. | Giám sát availability xuyên suốt. |
| Một health endpoint 200 ⇒ kết luận full app ready. | Auth/media/StoreKit các đường khác có thể fail. | End-to-end review rehearsal. |
| Tắt ATS để chữa TLS certificate lỗi. | Giảm bảo mật app để qua review. | Sửa server TLS/trust/compatibility. |
| Dùng staging fake khác mọi chức năng production. | Review trải nghiệm không trung thực. | Review tenant trong môi trường tương thích build. |
| Feature flag tắt với review tenant. | Apple không thấy tính năng mới. | Kiểm flags/role/region và Notes. |
| Mở feature chưa ship riêng cho reviewer. | Deceptive product behavior. | Chỉ trình bày capability đã phát hành. |
| QR sample dùng một lần bị QA tiêu thụ. | Reviewer quét không còn tác dụng. | Test fixture có thể tái tạo. |
| QR chứa API token quyền admin ngoài tenant demo. | Rò secrets và dữ liệu. | Synthetic short-scope payload. |
| Video ghép UI với ảnh cảm biến stock. | Không chứng minh hardware interaction. | Video iPhone thật + hardware thật. |
| Chỉ quay screen recording cho required hardware. | Không đáp ứng Apple hardware video guidance. | Quay physical device tương tác với accessory. |
| Sensor Bluetooth unavailable nhưng chỉ viết “please try later”. | Không cung cấp điều kiện thử. | Test hardware/resources và trao đổi Apple. |
| Hứa iOS BGTask luôn chạy sau 5 giây. | Sai OS scheduling semantics. | Thể hiện UX pending sync và điều kiện thực. |
| Nhấn “Allow location” là cách duy nhất để app không crash. | Permission denial handling lỗi. | Sửa fallback, nêu permissions rõ. |
| Bắt reviewer gửi ảnh riêng tư để test camera. | Vi phạm quyền riêng tư. | Synthetic media/sample QR. |
| Dữ liệu nháp mất khi app bị kill. | Claim offline bị sai. | Fix persistence và regression. |
| User A logout, callback cũ ghi data A vào user B. | Account isolation risk. | Owner/generation guard, server authz. |
| Reset TENANT-REVIEW mỗi giờ. | Reviewer mất dữ liệu giữa lúc test. | Fixture lifecycle/regen điều phối. |
| Gửi account staff không thể xem manager approval. | Không full access. | Multiple role credentials trong Notes. |
| Ghi “everything works” trong Notes. | Reviewer không biết nơi tìm tính năng. | Các bước rõ theo role. |
| Ghi “bug fixes” cho thay đổi lớn. | Không tuân accuracy 2.3.1. | Nêu feature mới, đường kiểm cụ thể. |
| Đặt Notes 4.000 Unicode characters và coi đúng. | Có thể vượt 4.000 UTF-8 bytes. | `utf8.count`/Console validation. |
| Đặt reviewer account ở phần TestFlight nhưng bỏ production version. | Sai nơi App Review Information được dùng. | Cập nhật đúng version/platform. |
| Dùng beta build success làm bằng chứng App Store approved. | Kết luận sai review status. | Track submission chính thức. |
| Cấp tài khoản demo không có quyền cần thiết vì sợ “Apple xem hết”. | Không kiểm được app. | Scoped role/test accounts và hướng dẫn, không dữ liệu thật. |
| Đổi metadata để che binary crash. | Vẫn fail runtime. | Sửa build, test lại đúng binary. |
| Khi Apple báo fail, đổ lỗi ngay cho mạng Apple. | Không có bằng chứng/root cause. | Reproduce, logs privacy-safe, hỗ trợ. |
| Dùng reply để thay thủ tục appeal. | Sai workflow. | App Review Board appeal khi applicable. |
| Tưởng demo mode mặc nhiên thay được login. | Vi phạm yêu cầu prior approval. | Xin Apple đồng ý trước và full-feature. |
| Demo mode chỉ có video/demo screens. | Không kiểm được app thực. | Full functionality hoặc account thật. |
| Không có contact đang trực. | Apple không được phản hồi khi cần. | App Manager/release owner + backup. |
| Gửi publisher signing private key trong Notes. | Lộ secret không liên quan reviewer. | Chỉ cung cấp app demo credentials. |
| Dùng customer payment/credit card thật để test. | Rủi ro tài chính/quyền riêng tư. | StoreKit sandbox theo Apple. |
| Tick PASS cho mọi trường Notes mà chưa dùng real device. | False confidence. | Phân loại NOT TESTED/INCONCLUSIVE. |
| Quên kiểm lại account sau rotate password. | Reviewer nhận credential cũ. | Update App Review fields, fresh login rehearsal. |
| Sau được duyệt, xoá audit/review manifest. | Lần update sau khó tái hiện. | Owner/review history và chuẩn bị account rotation. |

## 30. Checklist chuẩn bị tài khoản và điều kiện thử cho App Review

### 30.1. Quyền truy cập và App Review Information

- [ ] Đã xác định đúng APP-101, bundle ID, platform và **version đang submit**.
- [ ] App Review Information gắn đúng iOS version theo Apple workflow.
- [ ] Sign-in required phản ánh đúng account-based features.
- [ ] Primary username/password **còn hoạt động**, không chỉ password placeholder.
- [ ] Không dùng Apple Developer/ASC account/API credentials làm demo user.
- [ ] Additional role credentials được đưa vào Notes khi cần.
- [ ] Contact name/email/phone thuộc tổ chức, có người trực và backup.
- [ ] Số phone có `+` và country code theo yêu cầu Apple.
- [ ] Notes ≤4.000 **UTF-8 bytes**, không nhầm giới hạn ký tự.
- [ ] Notes nêu mục đích, thay đổi mới, audience, device/OS tested, external services.
- [ ] Reviewer journey ghi rõ tap path, kết quả và tình trạng permission.
- [ ] Thông tin cho App Review không đặt trong public App Store description/screenshots.
- [ ] App Review attachments/QR/video đã qua quyền sử dụng và security review.

### 30.2. Demo accounts, MFA và role coverage

- [ ] Review accounts active, không pending email/invite/approval.
- [ ] Account không tự expire trước/khi App Review diễn ra.
- [ ] Password/OTP/SSO/passkey path có thể thao tác từ device của reviewer.
- [ ] Không phụ thuộc mã TOTP gửi hôm submit cho nhiều ngày sau.
- [ ] Không cần developer nhấc máy mới cho mỗi lần login.
- [ ] Không tắt MFA toàn user-base hoặc dùng client-supplied bypass header.
- [ ] Tenant REVIEW cô lập khỏi dữ liệu khách hàng.
- [ ] Review user không phải global superadmin.
- [ ] Staff/manager đúng roles, account switch không leak data.
- [ ] Review tenant có sample notes/approvals không rỗng.
- [ ] Fixture có thể được khôi phục khi reviewer dùng lặp nhiều lần.
- [ ] Account deletion/logout/recovery được kiểm khi có liên quan.
- [ ] Sign in with Apple/SSO onboarding có đường hợp lệ, không mượn Apple Account cá nhân.
- [ ] Password rotate chỉ khi có kế hoạch cập nhật Notes/fields và retest.

### 30.3. Thuê bao và In-App Purchases

- [ ] Product IDs, storefront/availability, StoreKit UI khớp App Store Connect.
- [ ] Paid Apps Agreement Active khi cần theo Apple.
- [ ] IAP được cấu hình cho review/sandbox và trải qua test thật.
- [ ] Tính năng trả phí có account đúng entitlement để reviewer xem kết quả.
- [ ] Có **demo account subscription đã hết hạn** nếu app có auto-renewable subscription.
- [ ] Account expired subscription vẫn login active để thấy paywall.
- [ ] Purchase/restore/cancel/renew state theo StoreKit sandbox, không fake transaction.
- [ ] IAP configured nhưng không review được có giải thích cụ thể trong Notes.
- [ ] Không gửi customer payment data/credit card thật cho App Review.
- [ ] Item review submission status và app version được kiểm riêng.

### 30.4. Backend và điều kiện vận hành

- [ ] Identity API, data/media API, receipt/entitlement services có health thực.
- [ ] Login tested từ external network, không cần developer-only VPN.
- [ ] TLS/ATS/certificate chain đúng, không bypass security để test.
- [ ] Backend available xuyên qua review window chưa biết trước.
- [ ] No IP/region allowlist cản reviewer không có test path.
- [ ] QR/reference data chưa hết hạn hoặc tạo lại được.
- [ ] Rate limits không khóa account sau vài test nhưng vẫn bảo vệ chống abuse.
- [ ] Feature flags/roles/region của review tenant đúng shipped features.
- [ ] `AI-999` chưa ship không bị hiện như có chức năng.
- [ ] API/permissions/access audit không log password/OTP/token.
- [ ] Contact/SRE có khả năng xử lý outage và App Review messages.

### 30.5. iOS device, quyền và hardware

- [ ] Fresh install/launch trên iPhone/iPad được hỗ trợ đã kiểm.
- [ ] Tested on actual supported iOS versions, không chỉ simulator stale session.
- [ ] Camera/Photos/Location permissions prompt/fallback hoạt động đúng.
- [ ] Location denied/restricted/approximate không crash hoặc leak dữ liệu.
- [ ] Không yêu cầu reviewer cung cấp ảnh/location cá nhân.
- [ ] Offline draft sống qua process death và có server sync status rõ.
- [ ] Idempotent sync, không duplicate OP-301 sau retry.
- [ ] Hardware SENSOR-201 cần real physical Apple-device interaction video.
- [ ] External accessory model/setup/OS/capability được mô tả.
- [ ] QR fixture synthetic, không dùng token khách hàng/secret.
- [ ] Không hứa BGTask/background sync có SLA tức thì.
- [ ] Region-dependent feature/content có Notes và test path.

### 30.6. Legal, privacy và reviewer communication

- [ ] Regulated field documents/rights/certification chuẩn bị khi applicable.
- [ ] App Privacy và data collection/sharing đúng cả SDK/backend.
- [ ] Account deletion và UGC moderation được test khi policy áp dụng.
- [ ] Không upload chứng cứ khách hàng/PII ngoài phạm vi.
- [ ] Review Notes/attachments có quyền, đúng nội dung, không chứa credentials quản trị.
- [ ] Nếu không thể cấp demo account do legal/security: **prior Apple approval** trước demo mode.
- [ ] Built-in demo mode được duyệt phải đủ functionality, không chỉ hình/video.
- [ ] Contact email/phone nhận được thông báo/thắc mắc ở giờ khác múi giờ.
- [ ] App Review messages được theo dõi, có owner quyết định binary vs metadata fix.
- [ ] Appeal/expedited review dùng kênh riêng khi phù hợp, không giả guaranteed approval.

### 30.7. Release verification và audit

- [ ] Independent QA hoàn thành review journey chỉ bằng info reviewer nhận.
- [ ] Exact build/version, device/OS, role/tenant/endpoint được lưu trong test report.
- [ ] Critical tests FAIL/BLOCKED/NOT TESTED không bị gộp vào PASS.
- [ ] Binary/App Store metadata và Notes mô tả features thật đang ship.
- [ ] TestFlight info và App Store version info được phân biệt/đối chiếu.
- [ ] Review status được đọc từ App Store Connect, không từ CI log.
- [ ] Trước submit đã chốt account owner/credential reset/fixture re-seed playbook.
- [ ] Khi sửa từ chối, remediation được chứng minh trên build thật hoặc ASC form thật.
- [ ] Reviewer secrets chỉ nằm trong channels được phê duyệt; repo/issue public không chứa.
- [ ] Sau release ghi lessons learned, account rotation và kế hoạch update Notes tương lai.

## 31. Bộ 40 câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao App Review có thể không kiểm được ứng dụng dù IPA đã ký đúng và upload thành công?

**Câu 2.** App Review Guideline 2.1(a) yêu cầu gì đối với ứng dụng có login?

**Câu 3.** Khi nào built-in demo mode có thể thay demo account theo Apple?

**Câu 4.** Vì sao một màn guest chỉ cho xem FAQ không đủ chứng minh full access?

**Câu 5.** Apple App Review Information khác TestFlight Test Information thế nào?

**Câu 6.** Tài khoản demo trong app khác tài khoản Apple Developer và ASC API key ở đâu?

**Câu 7.** App Review Information gồm những trường thông tin nào cần chú ý?

**Câu 8.** Giới hạn Notes là 4.000 ký tự hay 4.000 bytes, đếm bằng gì?

**Câu 9.** Vì sao số điện thoại contact cần có dấu `+` và mã quốc gia?

**Câu 10.** Vì sao Notes phải gắn đúng app version đang được Apple review?

**Câu 11.** Một demo account “sống 24 giờ” có đủ cho review không?

**Câu 12.** Những đặc tính nào quan trọng của một review tenant synthetic?

**Câu 13.** Vì sao nên cấp staff và manager accounts riêng khi app có cả hai role?

**Câu 14.** SSO/enterprise IdP có thể cản reviewer thế nào?

**Câu 15.** Vì sao TOTP hiện tại không thể dùng làm code được lưu cho ngày review chưa biết?

**Câu 16.** Một header từ client để bypass MFA trên mọi account có chấp nhận được không?

**Câu 17.** Với Sign in with Apple, reviewer có tự là user backend của app không?

**Câu 18.** Passkey có private key/password nào nên gửi cho Apple qua Notes không?

**Câu 19.** Apple khuyên cung cấp account subscription trạng thái nào để review auto-renewable purchase flow?

**Câu 20.** Subscription expired account có nên đồng thời hết quyền đăng nhập không?

**Câu 21.** Paid Apps Agreement ảnh hưởng StoreKit sandbox review ra sao?

**Câu 22.** Vì sao backend `pro=true` không chứng minh IAP đã hoạt động?

**Câu 23.** Guideline 2.3.1 yêu cầu Notes phản ánh tính năng mới như thế nào?

**Câu 24.** Một API health trả 200 có đủ chứng minh reviewer login/sync được không?

**Câu 25.** Vì sao review tenant chỉ hoạt động qua VPN văn phòng là rủi ro?

**Câu 26.** App dựa Bluetooth sensor bắt buộc cần video thế nào theo Apple Help?

**Câu 27.** Vì sao một screenshot/quay màn hình sensor đẹp chưa chứng minh hardware flow?

**Câu 28.** QR dùng một lần có thể gây lỗi gì cho review, cách giảm rủi ro?

**Câu 29.** Nếu reviewer từ chối location/camera permission, app nên xử lý thế nào?

**Câu 30.** Vì sao không được cam kết BGTaskScheduler chạy chính xác sau 5 giây?

**Câu 31.** Cần kiểm gì để tin chức năng offline draft của app thực?

**Câu 32.** Trong mô hình hai account, stale callback A đến sau B login có nguy cơ gì?

**Câu 33.** Khi nào regulated app cần tài liệu giấy phép/bằng chứng khác demo account?

**Câu 34.** Vì sao không thể dùng prior-approved demo mode từ app khác làm quy tắc cho app này?

**Câu 35.** Nếu Apple báo reviewer thiếu quyền manager, team cần sửa gì trước tiên?

**Câu 36.** Trong C2, tài khoản hết hạn 03/03/2027 09:00 và review 06/03/2027 09:00: chênh bao nhiêu?

**Câu 37.** Trong C11, Notes 4.180 bytes so giới hạn 4.000: vượt bao nhiêu?

**Câu 38.** Trong C13, downtime 08:30–10:15 cùng ngày dài bao nhiêu phút?

**Câu 39.** C14 có 12 PASS, 2 FAIL, 2 NOT TESTED trong 16 critical tests: pass rate và execution coverage là bao nhiêu?

**Câu 40.** “TestFlight QA PASS, Notes đã Save, backend health=200” đã đủ khẳng định Apple approved hoặc GO release chưa?

### 31.2. Đáp án và lý do

1. Signing/upload chỉ xác minh một phần phân phối; reviewer còn cần login, quyền/role, backend, IAP, device/OS, permissions, data fixtures, hardware và hướng dẫn.

2. Đưa app hoàn chỉnh, metadata/URL hoạt động, demo account đang active và backend bật để App Review có full access; app không crash/placeholder.

3. Khi không thể cung cấp demo account do **nghĩa vụ pháp lý/bảo mật**, có **prior Apple approval** và built-in demo mode thể hiện đầy đủ functionality, không chỉ slideshow.

4. FAQ guest không cho tạo/duyệt note, test subscription, offline hoặc các tính năng cần login; Apple không thể đánh giá phần chính.

5. TestFlight → Test Information dành beta/external test review; App Review Information của iOS app version dành App Store submission. Có thể khác nhau và cần quản lý riêng.

6. Demo account là user của APP-101 trong TENANT-REVIEW; Apple Developer/ASC account quản trị publishing. Không giao Apple Account hoặc ASC private API key làm app-user login.

7. Contact name/email/phone, sign-in required và demo credentials, Notes, attachments nếu cần; phải đúng version, quyền tổ chức và dữ liệu cần review.

8. Apple hiện nêu **4.000 UTF-8 bytes**. Có thể dùng `notes.utf8.count` trong Swift, xác nhận cuối tại App Store Connect; `notes.count` chưa chắc cùng số.

9. Apple yêu cầu định dạng số điện thoại quốc tế, có dấu `+` rồi mã nước (ví dụ một country code hợp lệ) để reviewer liên hệ đúng người.

10. Submission có app version dùng information của version tương ứng; nhập ở draft/version khác có thể reviewer không thấy, dù thông tin đó đúng.

11. Không. Thời điểm Apple bắt đầu review không cố định; account đã expire sẽ gây rejection/delay. Phải active xuyên suốt review và retest.

12. Dữ liệu tổng hợp, không customer PII, role/tenant isolation, API permissions thật, fixture có thể tạo lại, availability lâu đủ và không cần private VPN/admin account.

13. Staff và manager có chức năng/authorization khác nhau, một account free/staff thường không thấy approval/paid export; cần các credential được cấp quyền đúng và path trong Notes.

14. IdP có thể bắt VPN, device compliance, corporate domain, invitation hoặc manual approval; Apple reviewer thường không có những quyền nội bộ này. Cần review auth path hợp lệ.

15. TOTP theo thời gian sống ngắn (ví dụ 30 giây); sau vài ngày mã không còn valid. Phải chuẩn bị auth/test mechanism phù hợp, không ghi static OTP tạm.

16. Không. Client có thể giả header và attacker bypass MFA trên production; server phải xác thực identity/tenant, giữ scope và chính sách.

17. Không. Apple ID của reviewer không tự trở thành APP-101 user có tenant/permissions; cần first-time onboarding/linking/seed phù hợp.

18. Không. Private passkey nằm trong authenticator và không được chia sẻ; cho reviewer dùng enrollment hoặc auth path khác được support, không gửi secrets.

19. **Demo account có auto-renewable subscription đã hết hạn**, để reviewer thấy paywall/purchase flow. Một tài khoản active Pro riêng có thể dùng kiểm thành quả trả phí.

20. Không. **Entitlement** hết hạn nhưng authentication account vẫn phải active để reviewer login và xem flow mua/restore.

21. Apple nêu Paid Apps Agreement phải Active để paid IAP hoạt động trong sandbox App Review; nếu chưa Active, Account Holder xử lý, rồi test lại.

22. Fake Pro flag không kiểm product fetch, StoreKit transaction, receipt/server notification, restore hoặc sandbox state; cần test IAP qua Apple-supported sandbox.

23. Nêu cụ thể tính năng mới/thay đổi, vị trí trong app và cách truy cập; không viết chung “bug fixes” rồi giấu chức năng mới sau feature flag.

24. Không. Auth/SSO, media, role, tenant, StoreKit, network/country, permission và data APIs cần kiểm riêng theo review journey.

25. Reviewer không có corporate VPN/MDM nên login time-out/403; phải chuẩn bị đường review hợp lệ và giữ security, không tắt firewall/auth toàn hệ thống.

26. **Video quay thiết bị Apple vật lý chạy app và tương tác với hardware bắt buộc**, không chỉ screen recording; cung cấp thêm resources/hardware theo Apple khi cần.

27. Screenshot hoặc screen recording không chứng minh pairing, kết nối Bluetooth và dữ liệu đọc từ sensor thực; phải có bằng chứng physical interaction và test.

28. QR có thể bị QA dùng mất/hết hạn trước review; cần synthetic QR scoped, cách tạo mới và trạng thái có thể dùng lặp theo kịch bản.

29. App không crash, hiển thị lý do và fallback đúng nếu feature cho phép; quyền tùy chọn không được chặn các chức năng không liên quan. Không giả GPS chính xác khi denied.

30. iOS background scheduling do OS quyết định theo network/power/usage/constraints; không có SLA 5 giây. Review test trạng thái pending, sync sau khi có điều kiện và server ack.

31. Tạo note khi offline, save thật, process death/restart, reopen cùng user, kiểm dữ liệu bền và retry sync idempotent. Không chỉ xem toast “saved” giả.

32. Có thể rò token/note của A vào state/cache của B. Dùng owner/session generation guard, phân vùng data và server authz.

33. Với medical, financial/crypto, regulated services hoặc content bản quyền, Apple có thể cần giấy phép/chứng cứ quốc gia hay quyền sử dụng; account demo không thay tài liệu pháp lý.

34. Apple prior approval là quyết định theo **ứng dụng/tình huống và nghĩa vụ**; không tự chuyển quyền chấp thuận của app trước sang APP-101.

35. Kiểm role, tenant assignment, Pro entitlement và feature flags, seed data; cấp `REV-MANAGER` với quyền đúng, hướng dẫn Notes. Không đổi account staff thành superadmin toàn hệ thống.

36. \(06/03\ 09{:}00-03/03\ 09{:}00=\boxed{72\ \mathrm{giờ}}=\boxed{3\ \mathrm{ngày}}\).

37. \(4\,180-4\,000=\boxed{180\ \mathrm{UTF8\ bytes\ vượt}}\). Rút Notes nhưng giữ các bước cần thiết.

38. \(10{:}15-08{:}30=\boxed{105\ \mathrm{phút}}=\boxed{1\ \mathrm{giờ}\ 45\ \mathrm{phút}}\).

39. PASS trên tổng \(12/16=\boxed{75\%}\). Đã thực thi \(14/16=\boxed{87{,}5\%}\). Vì có 2 FAIL/2 NOT TESTED critical nên **NO-GO**.

40. **Chưa đủ.** TestFlight internal không tương đương App Store Review, Notes Save chưa chứng minh account active/Apple received, health 200 chưa chứng minh login/StoreKit, và Apple approval chỉ xác nhận qua App Store Connect official statuses.

## 32. Tài liệu chính thức và giới hạn áp dụng

### 32.1. Apple App Review Guidelines và thông tin hoàn chỉnh

- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): **2.1 App Completeness**, yêu cầu demo account/backend, ngoại lệ prior-approved full demo mode, IAP availability và **2.3.1** mô tả cụ thể thay đổi trong review notes. Policy có thể thay đổi, hãy đối chiếu ngày submit.
- [Apple — App Review overview](https://developer.apple.com/app-store/review/): checklist access, account/configuration/hardware, app completeness và quyền/giấy phép.
- [Apple — Provide information for a complete review](https://developer.apple.com/help/app-review/before-submitting-for-review/complete-review/): app concept/business model, demo account, multi-role accounts, **expired auto-renewable subscription account**, verification codes, hardware interaction video, regional differences và giấy tờ regulated.
- [Apple — Test your app on compatible devices](https://developer.apple.com/help/app-review/before-submitting-for-review/test-your-app-on-compatible-devices/): thiết bị/OS/quality preflight trước submit.
- [Apple — Configure In-App Purchases for review in the sandbox](https://developer.apple.com/help/app-review/before-submitting-for-review/configure-in-app-purchases/): Paid Apps Agreement, StoreKit product fetch, sandbox review, storefront restrictions và IAP submission.
- [Apple — App Store Review Guideline 5.1.1](https://developer.apple.com/app-store/review/guidelines/#privacy): quyền riêng tư, user data, account deletion và purpose strings; đọc toàn bộ guideline khi áp dụng.

### 32.2. App Store Connect reference: fields, versions và APIs

- [Apple — Platform version information](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/): **App Review Information**, contact international phone, sign-in required, demo username/password, **Notes tối đa 4.000 bytes**, mapping thông tin với app version.
- [Apple — App Store review details API](https://developer.apple.com/documentation/appstoreconnectapi/app-store-review-details): tạo/đọc/sửa review details và attachments qua App Store Connect API với quyền được cấp.
- [Apple — Overview of submitting for review](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/overview-of-submitting-for-review/): app version và items trong submission, review status workflow.
- [Apple — App and submission statuses](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-submission-statuses/): Waiting for Review, In Review, Unresolved Issues, Accepted, Rejected, Ready for Distribution.
- [Apple — Reply to App Review messages](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/): phản hồi lý do rejection/đính kèm tài liệu cho review.
- [Apple — Manage a submission with unresolved issues](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/manage-a-submission-with-unresolved-issues/): sửa/xóa item rejected, resubmit và trạng thái từng item.
- [Apple — Contact App Review for help](https://developer.apple.com/help/app-review/after-submitting-for-review/contact-app-review/): trao đổi với reviewer về issue cụ thể, phân biệt contact/appeal/expedited review.
- [Apple — Appeal to App Review Board](https://developer.apple.com/help/app-review/after-submitting-for-review/appeal-to-the-app-review-board/): quy trình appeal riêng khi có bất đồng.

### 32.3. TestFlight, StoreKit và an toàn dữ liệu

- [Apple — TestFlight Overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/): internal/external beta distribution và Beta App Review.
- [Apple — Provide Test Information for TestFlight](https://developer.apple.com/help/app-store-connect/test-a-beta-version/provide-test-information): TestFlight → Test Information, beta app description, feedback contact, review info khác production.
- [Apple — Submit an In-App Purchase](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-in-app-purchase): item/subscription group submissions và điều kiện nộp lần đầu với app version.
- [Apple — Overview for configuring In-App Purchases](https://developer.apple.com/help/app-store-connect/configure-in-app-purchase-settings/overview-for-configuring-in-app-purchases): bốn loại IAP, product metadata, sandbox/StoreKit/paid agreement.
- [Apple — Core Location documentation](https://developer.apple.com/documentation/corelocation): authorization/accuracy/lifecycle, không giả location result.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): nền iOS OS-scheduled/expiration constraints; không hứa thời điểm cố định.
- [Apple — AuthenticationServices](https://developer.apple.com/documentation/authenticationservices): Sign in with Apple/passkey and credential flows.
- [Apple — StoreKit](https://developer.apple.com/documentation/storekit): products, entitlement, purchase, restore và sandbox behavior.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): kiểm mobile auth, storage, network, platform và privacy; không thay App Review rules.

### 32.4. Giới hạn trung thực của bài học

1. **Đây là Knowledge STEP 4.** Không tạo/đăng nhập account thật, không mở App Store Connect, TestFlight hoặc Apple Developer account, không gửi demo credentials, không tạo IAP/QR/hardware demo, không đăng app để Apple review, không qua Content QA STEP 6.
2. Các mã `APP-101`, `REL-42`, `REV-STAFF`, `REV-MANAGER`, `REV-EXPIRED`, `TENANT-REVIEW`, `PRO-101`, `DRAFT-101`, `OP-301`, `QR-TEST-101` và `SENSOR-201` là **fixture giả**, không phải tài khoản/thiết bị/giấy phép thật.
3. Mẫu Notes tiếng Anh, YAML inventory và Swift/XCTest chỉ minh họa; **chưa chạy compiler, database tests, StoreKit sandbox tests hoặc nghiệm thu thực trên thiết bị**. Không đem placeholders/password giả vào trường App Review Information production.
4. Theo nguồn Apple được đối chiếu khi soạn **ngày 15/12/2026**, Notes có giới hạn 4.000 bytes, Apple yêu cầu demo account đang active/full access và account subscription expired cho auto-renewable subscription. Apple có thể cập nhật policies/menu/API/role permissions; luôn xác minh bản tài liệu đang hiệu lực trước submission.
5. **4.000 bytes** không phải 4.000 ký tự tiếng Việt. Dùng `utf8.count` chỉ cho bước kiểm sơ bộ; App Store Connect là nơi chấp nhận cuối.
6. Demo mode thay account là ngoại lệ cần **Apple prior approval** khi không thể cấp account vì luật/bảo mật; một demo video hoặc guest marketing page không tự đủ quyền được duyệt.
7. Phần cứng bắt buộc có hướng dẫn **physical device interaction video**, nhưng Apple vẫn có thể yêu cầu hardware/resources khác. Không suy video một mình bảo đảm reviewer chấp nhận mọi tính năng.
8. StoreKit App Review sandbox không dùng giao dịch tài chính thật; hướng dẫn về paid agreement/product IDs/available storefront đúng **product category/app version state** và phải test theo Apple tại ngày submit.
9. Những ca như C2/C11/C13/C14 là số liệu bài tập **độc lập**. Không suy từ downtime 105 phút ra SLA Apple, không lấy pass rate 75% làm mức đạt production và không cộng thời gian các ca.
10. Đường mạng/geo/SSO có thể bị ràng buộc luật/privacy; bài không đề xuất lách các điều kiện đó để qua review. Nếu không có đường full access hợp lệ, cần thảo luận với Apple và chặn submission cho tới khi giải quyết.
11. Reviewer QA có thể kiểm app theo cách Apple khác cách team đã test; **một review approval không chứng minh mọi edge case/security được bảo đảm**. Server authorization, storage isolation, account deletion, GDPR/privacy và thiết bị supported vẫn cần QA riêng.
12. Không được báo Apple approved hoặc TestFlight external review PASS nếu không có trạng thái chính thức. Trong bài mọi trạng thái thực đều là **NOT TESTED**.

## 33. Tổng kết: App Review cần một con đường kiểm thực sự, không chỉ một tài khoản

### 33.1. Bảy nguyên tắc cần nhớ

1. **Cung cấp full access:** nếu có account features, phải có account demo hoạt động hoặc ngoại lệ full-feature demo mode đã được Apple chấp thuận trước.
2. **Tài khoản là một phần của release:** role, entitlement, seed data, MFA, SSO, expiry, reset và owner phải được quản lý như những phụ thuộc của việc phát hành.
3. **Đúng nơi, đúng version:** App Review Information của App Store version khác TestFlight Test Information; Contact và Notes phải cập nhật đúng.
4. **Giữ bản chất sản phẩm:** backend hoạt động, tính năng có thật, region/flag/permission không được che, IAP qua StoreKit chứ không fake.
5. **Tài nguyên không thể suy đoán:** QR, Bluetooth, hardware/physical iPhone video, local/legal documents phải sẵn sàng khi cần.
6. **An toàn dữ liệu:** synthetic tenant, roles thấp, không khách hàng thật, không bypass MFA/cross-tenant, không gửi private keys/API secrets.
7. **Có bằng chứng:** chạy fresh-install rehearsal, kiểm thiết bị/OS/backend và App Review messages; không báo PASS vì đơn thuần Notes đã viết.

### 33.2. Sơ đồ ra quyết định trước submission

~~~mermaid
flowchart TD
  START[REL-42 ready for review?] --> NEED{Account-based app features?}
  NEED -->|No| GUEST[Test full guest app functionality]
  NEED -->|Yes| CAN{Can provide lawful, safe demo account?}
  CAN -->|Yes| ACC[Active credentials, tenant, roles, MFA, expired-subscription state]
  CAN -->|No| APPLE{Prior Apple approval for full demo mode?}
  APPLE -->|No| STOP[BLOCKED - obtain guidance and authorization]
  APPLE -->|Yes| MODE[Build and verify fully featured demo mode]
  ACC --> CONDITIONS[Backend, StoreKit, QR, hardware, OS/region conditions]
  GUEST --> CONDITIONS
  MODE --> CONDITIONS
  CONDITIONS --> TEST[Independent fresh-device reviewer rehearsal]
  TEST --> GATE{Privacy, full access, notes and quality gates pass?}
  GATE -->|No| FIX[Fix the root cause and repeat evidence]
  FIX --> TEST
  GATE -->|Yes| SUBMIT[Provide App Review Information and submit]
  SUBMIT --> WATCH[Monitor App Review messages and real status]
~~~

### 33.3. Mười câu hỏi tự kiểm cuối cùng

~~~text
Does the exact iOS build support every feature described in Review Notes?
Can a new reviewer sign in without our developer VPN or cached session?
Are staff, manager and expired-subscription flows demonstrably accessible?
Do MFA, SSO, Apple login and passkey flows have a safe review path?
Is the review tenant isolated and populated with synthetic reusable data?
Are StoreKit products, purchase/restore and paid agreements ready?
Can reviewers access sample QR, external hardware and region-specific content?
Have we supplied a real-device hardware video when Apple requires it?
Are Notes, contact information, OTP method and attachments current and safe?
Did independent QA run the full review journey on the submitted build?
~~~

**Kết luận:** cung cấp tài khoản hoặc điều kiện thử nghiệm cho App Review không chỉ là điền một cặp username/password. Đó là việc chuẩn bị **một môi trường kiểm tra hoàn chỉnh, an toàn và có thể tái hiện**: các tài khoản với quyền chính xác, mã xác thực hoạt động, dữ liệu thử không nhạy cảm, backend và StoreKit sẵn sàng, hướng dẫn UI rõ, QR/thiết bị ngoại vi có bằng chứng, các giới hạn vùng/quyền nền tảng được giải thích và người liên hệ thật sự có thể phản hồi. Khi thực hiện đủ các việc này, nhóm phát hành iOS giúp Apple kiểm đúng sản phẩm **mà không đánh đổi bảo mật xác thực, quyền riêng tư, tính toàn vẹn dữ liệu ngoại tuyến hoặc sự trung thực của bản ứng dụng đến tay người dùng**.
