# Telemetry của ứng dụng mobile

## 1. Telemetry là gì và tại sao ảnh hưởng đến quyền riêng tư?

**Telemetry của ứng dụng mobile** là tập dữ liệu ứng dụng hoặc các thư viện tích hợp tự động tạo ra trong quá trình chạy để phản ánh hiệu năng, lỗi, hành vi sử dụng, an ninh và tình trạng vận hành. Ví dụ: thời gian khởi động ứng dụng, số lần một chức năng được mở, loại lỗi khi đồng bộ, thời lượng của một thao tác hoặc số sự cố khiến ứng dụng đóng đột ngột.

Telemetry giúp phát hiện lỗi khó tái hiện, cải thiện trải nghiệm và bảo vệ dịch vụ. Nhưng điện thoại là thiết bị cá nhân: các sự kiện có thể gắn với **tài khoản, thiết bị, thời điểm, địa điểm, thói quen, tình trạng sức khỏe, nội dung nhập liệu và lịch sử hoạt động**. Nhiều sự kiện ít nhạy cảm khi đứng riêng có thể tạo ra hồ sơ hành vi chi tiết khi được nối theo thời gian.

Trong chương **Ứng dụng di động và thiết bị** của module **SECURITY_DATA_PROTECTION_PRIVACY**, telemetry cần tuân theo tư duy **Privacy by Design**: xác định rõ mục đích, hạn chế dữ liệu thu thập, minh bạch, lựa chọn và quyền của chủ thể dữ liệu, phân quyền, chia sẻ có kiểm soát, thời hạn lưu giữ, xóa và đánh giá tác động quyền riêng tư. Không phải mọi sự kiện vận hành đều cần nội dung cá nhân; nhiều mục tiêu có thể đạt được chỉ với số liệu tổng hợp hoặc các giá trị đã chuẩn hóa.

Sau bài học, người học có thể:

1. Phân loại telemetry theo mục đích: độ ổn định, hiệu năng, phân tích sản phẩm, an ninh, thử nghiệm và marketing/attribution.
2. Nhận diện các trường và hành vi SDK có thể thu thập dữ liệu cá nhân ngoài dự kiến.
3. Thiết kế **event schema tối thiểu**, luồng gửi dữ liệu và cơ chế lựa chọn phù hợp với mục đích xử lý.
4. Kiểm tra các trường hợp khó như **offline queue, khởi động lạnh, thay đổi lựa chọn, đăng xuất, xóa tài khoản, crash và SDK bên thứ ba**.
5. Đánh giá dữ liệu thực sự đi qua mạng, hệ thống nhận, khả năng liên kết, lưu giữ/xóa và bằng chứng kiểm thử.

## 2. Những loại telemetry thường gặp

| Loại | Ví dụ sự kiện / chỉ số | Mục đích | Rủi ro riêng tư cần xem xét |
| --- | --- | --- | --- |
| **Crash reporting** | App crash, loại exception, phiên bản ứng dụng | Khắc phục sự cố và cải thiện độ ổn định | Stack trace, breadcrumbs hoặc thông báo lỗi có thể chứa URL, input, ID người dùng và dữ liệu màn hình. |
| **Performance monitoring** | Thời gian khởi động, độ trễ render, mạng lỗi, tỷ lệ ANR | Phát hiện giảm hiệu năng | URL nguyên vẹn, thông tin thiết bị chi tiết, IP và trace có thể cho phép theo dõi cá nhân. |
| **Product analytics** | Mở tính năng, hoàn thành hành động, đường đi giữa màn hình | Hiểu trải nghiệm và ưu tiên cải tiến | Chuỗi sự kiện có thể dựng lại thói quen, lịch sử quan tâm hoặc hành vi nhạy cảm. |
| **Security telemetry** | Đăng nhập thất bại, cấu hình giả mạo, cảnh báo rủi ro | Phát hiện lạm dụng và bảo vệ tài khoản | ID tài khoản, IP, thiết bị, thông tin hành vi cần được giới hạn và bảo vệ. |
| **Experimentation / A/B testing** | Nhóm thử nghiệm, chỉ số hoàn thành luồng | Đánh giá thay đổi sản phẩm | Nhãn nhóm và các sự kiện có thể tạo hồ sơ khi liên kết lâu dài. |
| **Attribution / marketing** | Nguồn cài đặt, hiệu quả chiến dịch, tương tác quảng cáo | Đo hiệu quả hoạt động marketing | Mã quảng cáo, ID liên kết hoặc SDK tracking có thể theo dõi nhiều phiên/ứng dụng. |
| **Diagnostics của SDK nền tảng** | Log kết nối, đẩy thông báo, đồng bộ nền | Vận hành chức năng tích hợp | SDK có thể tự gửi thông tin trước khi ứng dụng gọi hàm track. |

**Mục đích quyết định cách quản trị**, không chỉ tên SDK. Chẳng hạn cùng một sự kiện **app_open** có thể được dùng để theo dõi tính sẵn sàng của dịch vụ hoặc để xây chân dung tiếp thị; hai mục đích cần được đánh giá và kiểm soát riêng.

### 2.1. Telemetry khác dữ liệu nghiệp vụ ở đâu?

**Dữ liệu nghiệp vụ** có thể là nội dung đơn hàng, tin nhắn hoặc kết quả khám mà người dùng chủ động tạo để nhận dịch vụ. **Telemetry** phản ánh cách phần mềm hoạt động hoặc cách người dùng tương tác. Tuy nhiên telemetry vẫn có thể là **dữ liệu cá nhân** nếu liên quan đến một cá nhân có thể được nhận diện trực tiếp hoặc gián tiếp.

Ví dụ một log lỗi có dòng **failed to load order/12345?email=...** đã sao chép nội dung nghiệp vụ sang kênh giám sát. Không nên coi kênh telemetry là an toàn chỉ vì nó được đặt tên “diagnostics”.

## 3. Dữ liệu nào thường bị thu thập ngoài ý muốn?

### 3.1. Nhận diện trực tiếp, gián tiếp và kết hợp theo thời gian

| Nhóm | Ví dụ thường thấy trên mobile | Tác động |
| --- | --- | --- |
| **Định danh trực tiếp** | Email, số điện thoại, tên tài khoản, số khách hàng | Có thể nối ngay sự kiện với một người. |
| **Mã ổn định** | App instance ID, installation ID, user ID, advertising identifier, vendor identifier | Cho phép nối sự kiện thành lịch sử, kể cả khi đã bỏ họ tên. |
| **Quasi-identifier** | IP, phiên bản OS, loại thiết bị, múi giờ, thời điểm chính xác, ngôn ngữ, thông số thiết bị | Tổ hợp có thể phân biệt một thiết bị/người và liên kết với nguồn khác. |
| **Dữ liệu nhạy cảm** | Vị trí chính xác, sức khỏe, tài chính, dữ liệu trẻ em, lịch sử tương tác riêng tư | Có thể gây ảnh hưởng đáng kể nếu bị lộ hoặc dùng sai mục đích. |
| **Bí mật** | Access/refresh token, session cookie, API key, mật khẩu, OTP | Có thể bị sử dụng để truy cập trái phép; không được ghi vào telemetry. |
| **Dữ liệu tự do** | Từ khóa tìm kiếm, tên file, nội dung form, exception message, deep link, push payload | Dễ lọt thông tin cá nhân vì không giới hạn cấu trúc nội dung. |

**Hash một định danh không tự động làm nó vô danh.** Hash của email, số điện thoại hoặc ID ổn định vẫn có thể được nối giữa các sự kiện; một số đầu vào có thể bị đoán hoặc đối chiếu. Giả danh hóa giúp giảm lộ định danh trực tiếp nhưng vẫn đòi hỏi quản trị dữ liệu cá nhân khi khả năng liên kết/tái định danh còn tồn tại.

### 3.2. Những nơi dễ bị bỏ sót

- **SDK tự động thu thập:** một thư viện có thể gửi app launch, thông số thiết bị, địa chỉ IP thấy ở đầu nhận, dấu hiệu định danh hoặc crash ngay khi được khởi tạo.
- **Crash breadcrumbs:** tên màn hình, thao tác cuối, request URL hoặc thông điệp lỗi có thể lẫn dữ liệu người dùng.
- **Network tracing:** ghi nguyên URL và query string có token hoặc thông tin cá nhân, kể cả khi request body không được log.
- **Push và deep link:** nội dung thông báo, tham số điều hướng hoặc đường dẫn đến hồ sơ riêng tư có thể được gửi kèm sự kiện “notification_opened”.
- **Analytics event tùy ý:** developer truyền nguyên object người dùng hoặc tự do ghép ID, email, tên sản phẩm nhạy cảm vào event properties.
- **Thiết bị dùng chung:** liên kết install ID với nhiều tài khoản liên tiếp nếu không tách ngữ cảnh khi logout/login.
- **Bộ đệm offline:** sự kiện thu thập ở thời điểm người dùng chưa đồng ý có thể được gửi hàng loạt sau khi mạng trở lại.
- **Xuất và dashboard:** nhà cung cấp SDK, hệ thống phân tích, báo cáo CSV, alert và support ticket có thể tạo bản sao của dữ liệu ban đầu.

Các dữ liệu này phải được kiểm kê theo **đường đi thực tế**, không dựa duy nhất trên lời mô tả của SDK.

## 4. Luồng dữ liệu telemetry cần được thiết kế và kiểm tra

~~~mermaid
flowchart TD
    A[Người dùng và hệ điều hành] --> B[Ứng dụng: sự kiện, crash, performance]
    B --> C[Kiểm tra mục đích, lựa chọn và schema]
    C --> D[Giảm chi tiết, loại dữ liệu không cần]
    D --> E[Hàng đợi local có giới hạn]
    E --> F[Truyền an toàn đến nơi nhận]
    F --> G[Ingestion và kiểm tra schema]
    G --> H[Kho sự kiện và xử lý tổng hợp]
    H --> I[Dashboard, cảnh báo, phân tích]
    H --> J[Export, vendor, backup]
    K[Thay đổi lựa chọn hoặc quyền dữ liệu] --> C
    K --> E
    K --> H
    L[Chính sách lưu giữ và xóa] --> E
    L --> H
    L --> J
~~~

Với mỗi mũi tên, hãy trả lời: **ai sở hữu dữ liệu, mục đích nào được phép, trường gì được gửi, nơi xử lý ở đâu, ai được đọc và khi nào bị xóa?** Trường hợp app có nhiều SDK, có thể có nhiều luồng gửi trực tiếp đến vendor mà không qua backend của tổ chức; phải đưa những luồng đó vào bản đồ.

### 4.1. Những nguyên tắc thiết kế luồng

1. **Giảm thiểu ngay tại nguồn:** tạo sự kiện từ các giá trị được chọn trước; không gửi payload thô với hy vọng sẽ mask ở server.
2. **Chặn theo mục đích trước khi đưa vào queue:** không ghi lại sự kiện tùy chọn khi trạng thái lựa chọn không cho phép.
3. **Hạn chế tự động thu thập của SDK:** kiểm tra cơ chế tắt/bật trước khởi tạo, danh sách trường mặc định và khả năng SDK gửi dữ liệu ngoài wrapper.
4. **Bảo vệ queue và đường truyền:** giới hạn kích thước và thời gian lưu tại thiết bị, phân quyền sandbox, mã hóa phù hợp và TLS khi truyền.
5. **Kiểm tra lại ở đầu nhận:** xác minh schema/kiểu dữ liệu, loại trường không hợp lệ, kiểm soát quyền truy cập và tách mục đích sử dụng.
6. **Quản trị bản sao:** áp dụng lưu giữ/xóa cho kho gốc, bảng tổng hợp, export, archive, backup và dữ liệu tại bên thứ ba theo chính sách.

## 5. Privacy by Design: từ câu hỏi nghiệp vụ đến một event

### 5.1. Chỉ ghi dữ liệu giúp trả lời câu hỏi đã xác định

Ví dụ nhóm sản phẩm muốn biết **màn hình thanh toán tải có chậm không**. Họ có thể cần:

- Tên màn hình trong **danh mục cố định** như **CHECKOUT**, không cần URL hoặc nội dung giỏ hàng.
- Thời gian tải theo **khoảng** hoặc độ trễ kỹ thuật cần thiết, không cần tên hoặc email.
- Phiên bản ứng dụng ở mức đủ chẩn đoán lỗi.
- Thời điểm tương đối hoặc ngày/giờ đã làm tròn theo nhu cầu phân tích; không mặc định gắn timestamp chính xác và ID người dùng.

Nếu muốn biết **tỷ lệ hoàn tất checkout**, event **checkout_completed** có thể đủ; không cần gửi giá trị từng sản phẩm, địa chỉ giao hoặc nội dung phương thức thanh toán. Nếu một phân tích thực sự cần ID tài khoản để đo lặp lại giữa các phiên, cần phân tích riêng mục đích, căn cứ xử lý, mức rủi ro liên kết, quyền truy cập và thời hạn liên kết.

### 5.2. Phân loại mục đích trước khi cấu hình thu thập

| Mục đích | Ví dụ telemetry | Thiết kế lựa chọn và kiểm soát |
| --- | --- | --- |
| **Vận hành thiết yếu đã được xác định hợp lệ** | Số lỗi đồng bộ, sự kiện an ninh tối thiểu | Thu thập phần thật sự cần, giới hạn truy cập và thời hạn; phải xác định căn cứ xử lý áp dụng. |
| **Phân tích sản phẩm tùy chọn** | Luồng màn hình, tương tác, tỷ lệ dùng chức năng | Tách mục đích; khi dựa trên sự đồng ý thì chỉ bật sau đồng ý hợp lệ, cho phép rút lại. |
| **Cá nhân hóa** | Quan tâm đến danh mục tính năng, nội dung ưu tiên | Xác định rõ phạm vi sử dụng, tránh tái dùng dữ liệu ngoài mục đích đã công bố. |
| **Marketing và attribution** | Sự kiện chiến dịch, mã quảng cáo hoặc tín hiệu theo dõi | Đánh giá riêng quy định/cơ chế lựa chọn của nền tảng và khu vực; không dùng cùng công tắc với diagnostics một cách mặc định. |

**Không có quy tắc rằng mọi telemetry đều cần một loại consent giống nhau**, và cũng không nên tự cho rằng mọi telemetry kỹ thuật đều được miễn mọi nghĩa vụ. Việc chọn căn cứ xử lý, yêu cầu sự đồng ý, thông báo và quyền của người dùng phụ thuộc mục đích, loại dữ liệu, quy định áp dụng và đặc điểm nền tảng.

### 5.3. Phân biệt quyền hệ điều hành với lựa chọn cho telemetry

Quyền truy cập **vị trí, camera, micro, ảnh hoặc danh bạ** do hệ điều hành quản lý cho phép ứng dụng sử dụng tài nguyên tương ứng trong phạm vi được cấp. Quyền đó **không tự động cho phép** chuyển toàn bộ dữ liệu lấy được sang nền tảng analytics hoặc marketing.

Tương tự, lời đồng ý cho phân tích sản phẩm trong ứng dụng không thay thế cơ chế quyền, cài đặt riêng tư hoặc yêu cầu minh bạch của hệ điều hành và cửa hàng ứng dụng. Nên đối chiếu hành vi thực tế với chính sách quyền riêng tư và khai báo dữ liệu ứng dụng trên nền tảng phân phối tương ứng.

## 6. Thiết kế event schema tối thiểu và có thể kiểm thử

### 6.1. Lựa chọn tên sự kiện và thuộc tính

Một schema tốt dùng **tên sự kiện được định nghĩa trước, thuộc tính có kiểu rõ ràng, giá trị hữu hạn và chủ sở hữu mục đích**.

| Event | Mục tiêu | Trường nên cân nhắc giữ | Trường cần tránh |
| --- | --- | --- | --- |
| **app_started** | Theo dõi lỗi khởi động | app_version, os_family, startup_duration_bucket | user_email, advertising_id, device fingerprint |
| **screen_viewed** | Đo số lần dùng các màn hình được phép | screen_enum, app_version | URL chứa user ID, tên hồ sơ, nội dung nhập liệu |
| **sync_failed** | Tìm nguyên nhân đồng bộ lỗi | error_code chuẩn hóa, network_type mức rộng, app_version | request/response body, bearer token, nội dung file |
| **checkout_completed** | Tính tỷ lệ hoàn tất luồng | flow_enum, outcome, thời gian theo khoảng nếu cần | địa chỉ, danh sách hàng nhạy cảm, số thẻ |
| **security_action_denied** | Phát hiện thao tác trái quyền | action_type, outcome, tín hiệu kỹ thuật tối thiểu; ID có kiểm soát nếu cần điều tra | password, OTP, mã phiên, dữ liệu hồ sơ nguyên vẹn |

Ví dụ **dữ liệu giả lập** cho một sự kiện về hiệu năng:

~~~json
{
  "event_name": "screen_rendered",
  "schema_version": 1,
  "screen": "CHECKOUT",
  "duration_bucket": "500-999ms",
  "app_version": "3.2.x",
  "os_family": "android"
}
~~~

Ở đây không có email, ID tài khoản hay nội dung thanh toán vì câu hỏi chỉ là **hiệu năng ở màn hình checkout**. Nếu hệ thống truyền thêm IP, user agent, timestamp hoặc installation ID ở tầng transport/SDK, các trường đó vẫn thuộc phạm vi đánh giá; **JSON ví dụ không tự đại diện cho toàn bộ payload thực**.

### 6.2. Vì sao enum tốt hơn chuỗi tự do?

Nếu truyền **screen_name = tên màn hình**, chỉ chọn từ các giá trị cố định như **HOME**, **SETTINGS**, **CHECKOUT**. Tránh dùng text tự do như tên sản phẩm, tên phòng khám, người nhận tin nhắn hoặc URL có tham số chứa dữ liệu cá nhân.

Tương tự, với lỗi đồng bộ, thay **exception.message** bằng **error_code = NETWORK_TIMEOUT**. Định nghĩa schema và kiểm tra phiên bản giúp phát hiện thay đổi khi SDK hoặc code mới vô tình thêm trường ngoài danh sách cho phép.

### 6.3. Ví dụ Kotlin: gateway telemetry cho sự kiện tùy chọn

Mẫu sau minh họa cách **chặn telemetry phân tích tùy chọn ngay tại điểm gửi**. Không truyền Map tùy ý từ tính năng đến SDK; event và thuộc tính được giới hạn bởi kiểu dữ liệu. Đây là mã minh họa cho lớp wrapper, chưa phải ứng dụng Android hoàn chỉnh.

~~~kotlin
enum class AnalyticsScreen { HOME, SETTINGS, CHECKOUT }

interface TelemetryTransport {
    fun enqueueOptionalAnalytics(payload: Map<String, String>)
    fun clearQueuedOptionalAnalytics()
}

class PrivacyTelemetry(
    private val transport: TelemetryTransport
) {
    // Giá trị khởi đầu là từ chối cho đến khi có trạng thái hợp lệ.
    private var analyticsAllowed = false

    fun setAnalyticsPreference(allowed: Boolean) {
        analyticsAllowed = allowed
        if (!allowed) {
            // Tránh gửi sự kiện tùy chọn còn nằm trong hàng đợi offline.
            transport.clearQueuedOptionalAnalytics()
        }
    }

    fun onScreenViewed(screen: AnalyticsScreen) {
        if (!analyticsAllowed) return

        val payload = mapOf(
            "event_name" to "screen_viewed",
            "schema_version" to "1",
            "screen" to screen.name
        )
        transport.enqueueOptionalAnalytics(payload)
    }
}

// Nơi gọi phải nạp trạng thái lựa chọn được lưu hợp lệ trước khi bật SDK.
// Khi người dùng rút lại lựa chọn, gọi setAnalyticsPreference(false).
~~~

Giới hạn của mẫu:

- Trong ứng dụng thật, trạng thái lựa chọn cần được quản lý một cách nhất quán, có lưu trạng thái phù hợp; **không** coi biến trong bộ nhớ là bằng chứng đồng ý lâu dài.
- Wrapper chỉ bảo vệ đường gửi **đi qua wrapper**. Phải kiểm tra SDK có tự khởi tạo, tự thu thập hoặc gửi network request trước khi wrapper chặn hay không.
- Rút lại lựa chọn phải **dừng thu thập và gửi tiếp**, xóa dữ liệu tùy chọn còn trong queue theo chính sách, và xử lý yêu cầu đối với dữ liệu đã chuyển tới server/vendor theo quy trình và quyền áp dụng. Xóa queue trên thiết bị không xóa bản đã gửi trước đó.
- Nếu có nhiều mục đích (analytics, marketing, crash diagnostics), cần trạng thái và chính sách **riêng cho từng mục đích**, không dùng một boolean cho mọi loại sự kiện.
- Với ứng dụng đa luồng, phải bảo đảm cập nhật lựa chọn và enqueue được đồng bộ để không có thao tác gửi “lọt” sau khi rút lại.

## 7. Điểm khó trên mobile: offline, vòng đời ứng dụng và định danh

### 7.1. Hàng đợi offline và gửi lại

Điện thoại có thể offline nhiều ngày. SDK thường ghi sự kiện vào bộ đệm để gửi khi kết nối phục hồi. Vì thế, cần giới hạn:

- **Thời gian sống và dung lượng queue**; tránh giữ lịch sử hành vi vô hạn trên thiết bị.
- **Phân loại theo mục đích**, để chỉ xóa đúng các sự kiện tùy chọn khi người dùng từ chối/rút lại.
- **Không queue sự kiện trước khi có căn cứ xử lý phù hợp**, rồi “đợi” đến khi người dùng đồng ý mới gửi.
- **Quyền truy cập dữ liệu local**, mã hóa phù hợp, cách dọn dữ liệu khi đăng xuất, chuyển tài khoản hoặc gỡ cài đặt.
- **Retry và batching:** việc gửi lại phải bảo đảm không đưa payload đã bị chặn sang đích không được phép.

**Ví dụ:** người dùng tắt analytics lúc 10:00 khi đang offline. Lúc 12:00 có mạng trở lại. Các sự kiện analytics tùy chọn còn trong queue từ trước cần được xử lý theo chính sách rút lại, không tự động phát đi chỉ vì chúng được tạo ở một thời điểm trước đó.

### 7.2. Khởi động lạnh, chạy nền và crash

Thử cả trường hợp ứng dụng **cold start**, hoạt động foreground/background, bị hệ điều hành kết thúc hoặc crash khi người dùng chưa chọn tùy chọn. Một SDK được khởi tạo ở Application/Startup Provider có thể thu thập tự động **trước khi màn hình lựa chọn xuất hiện**. Phải xem tài liệu SDK và kiểm chứng bằng luồng mạng thực tế.

Crash report có thể hữu ích để phục hồi dịch vụ nhưng **không nên chứa tự do toàn bộ trạng thái UI, nội dung form, thông báo push hoặc request body**. Nếu hệ thống có chế độ chẩn đoán nâng cao yêu cầu lựa chọn riêng, phải ràng buộc sự kiện với mục đích và thời hạn phù hợp.

### 7.3. Đăng nhập, đăng xuất, đổi tài khoản

Khi một thiết bị được nhiều người dùng:

- Không mặc định **install ID** đại diện cho một cá nhân duy nhất.
- Đánh giá có cần gắn **user ID** vào telemetry hay không; nếu cần, hạn chế phạm vi, mục đích, tuổi thọ và nơi lưu bảng ánh xạ.
- Xóa hoặc tách dữ liệu context/queue khi đăng xuất và chuyển tài khoản; tránh gắn sự kiện của người A với người B.
- Tránh ghép các dữ liệu trước khi đăng nhập với tài khoản về sau nếu chưa có mục đích và căn cứ xử lý phù hợp.

### 7.4. ID của hệ điều hành và thiết bị

Các nền tảng có giới hạn riêng đối với mã quảng cáo, quyền theo dõi và dữ liệu thiết bị; những yêu cầu này có thể thay đổi theo phiên bản OS và chính sách cửa hàng ứng dụng. Không xây cơ chế **fingerprinting** bằng tổ hợp các thuộc tính phần cứng để đi vòng lựa chọn hoặc giới hạn nền tảng. Khi không cần liên kết xuyên phiên, ưu tiên sự kiện tổng hợp hoặc định danh ngắn hạn được xoay vòng.

## 8. SDK bên thứ ba, minh bạch và chia sẻ

Trước khi tích hợp analytics, crash reporting, attribution hay APM SDK, cần xác định **SDK thực sự thu gì và gửi cho ai**, kể cả dữ liệu tự động phát sinh trước khi ứng dụng gọi hàm theo dõi.

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| SDK có tự gửi sự kiện khi khởi tạo không? | Tài liệu cấu hình và kiểm tra network trên bản build thực tế. |
| Mặc định SDK lấy các trường nào? | Danh sách thuộc tính tự động: thiết bị, IP ở phía server, ID, URL, crash data, metadata. |
| Có thể tắt theo từng mục đích không? | Cấu hình lựa chọn, cơ chế opt-out và thử thực tế trước/sau thay đổi lựa chọn. |
| Dữ liệu được gửi tới những endpoint nào? | Network destinations, nhà cung cấp, mục đích xử lý và việc chuyển tiếp. |
| Ai được xem hoặc xuất dữ liệu? | Phân quyền dashboard, API key, export, truy cập của bên xử lý. |
| Lưu bao lâu, xóa bằng cách nào? | Retention, cơ chế xóa theo yêu cầu, backup và giới hạn của nhà cung cấp. |
| SDK thay đổi theo phiên bản không? | Changelog, kiểm tra SDK update, thay đổi schema/auto-capture và kiểm tra hồi quy. |

Kiểm tra điều khoản xử lý dữ liệu với nhà cung cấp và các hoạt động chia sẻ/chuyển dữ liệu phù hợp quy định áp dụng. Trong thông báo quyền riêng tư, mô tả mục đích và bên nhận một cách tương xứng với hoạt động thực tế; nếu app store yêu cầu biểu mẫu công bố dữ liệu hoặc privacy label, phải cập nhật theo **hành vi của toàn bộ SDK và hệ thống**, không chỉ code ứng dụng.

**Ranh giới quan trọng:** API hoặc khóa của vendor được ứng dụng gọi không có nghĩa tổ chức kiểm soát đầy đủ bản sao, retention hay việc vendor dùng dữ liệu. Cần rà soát hợp đồng, cấu hình, quyền dashboard và khả năng đáp ứng yêu cầu dữ liệu.

## 9. Bảo vệ dữ liệu telemetry khi vận chuyển, lưu trữ và phân tích

### 9.1. Trên thiết bị và khi truyền

- Dùng kết nối bảo vệ bằng **TLS** tới endpoint đúng; không đưa token, ID nhạy cảm hoặc payload vào query string chỉ để tiện debug.
- Không ghi payload telemetry thô chứa PII vào **console, crash report, hệ thống log khác** hoặc support ticket.
- Giới hạn quyền truy cập queue trong sandbox, cân nhắc mã hóa dữ liệu lưu trên thiết bị theo mức nhạy cảm và đặc tính nền tảng.
- Cần bảo vệ cấu hình/khóa truy cập ở mức phù hợp; không đặt credential máy chủ có quyền rộng trong ứng dụng có thể bị giải mã.
- Với batch upload, tách dữ liệu theo mục đích/quyền và bảo đảm endpoint không nhận trường ngoài allowlist.

### 9.2. Ở ingestion, kho dữ liệu và dashboard

- Áp dụng **schema validation ở server**; bỏ hoặc từ chối event mang trường không được phép.
- Tách event phục vụ vận hành, an ninh và phân tích sản phẩm nếu chúng có quyền và thời hạn lưu khác nhau.
- Kiểm soát **RBAC**, truy vấn ad hoc, download CSV, API export và việc chia sẻ báo cáo.
- Ưu tiên số liệu tổng hợp, mức nhóm phù hợp; đánh giá rủi ro từ nhóm quá nhỏ và phép lấy hiệu giữa các truy vấn.
- Giảm thời gian lưu bản thô; định nghĩa thời hạn cho bản tổng hợp, backup và bản sao của vendor.
- Theo dõi thay đổi schema hoặc trường mới như một phần của review bảo vệ dữ liệu.

### 9.3. Xóa dữ liệu, rút lại lựa chọn và quyền của chủ thể dữ liệu

Cần thiết kế đủ đường xử lý từ **thiết bị → queue → server → kho phân tích → bên nhận**. Có thể có yêu cầu truy cập, xóa hoặc hạn chế xử lý liên quan tới telemetry gắn với người dùng, tùy dữ liệu và quy định áp dụng. Trường hợp phải giữ một số audit/security telemetry theo căn cứ hợp lệ cũng cần được phân loại và giải thích trong quy trình thích hợp.

Không thể kết luận dữ liệu đã biến mất khi xóa bộ đệm ở client. Nếu giữ định danh để phục vụ yêu cầu xóa ở server, hãy cân nhắc cách lưu ánh xạ **có kiểm soát và có hạn**, tránh tạo thêm một kho theo dõi lâu dài không cần thiết chỉ để hỗ trợ xóa.

## 10. Kiểm thử telemetry trên ứng dụng thật và bản phát hành

### 10.1. Chuẩn bị môi trường kiểm tra

Sử dụng **thiết bị/tài khoản thử được cho phép**, dữ liệu giả lập và phiên bản app đúng với cấu hình phát hành. Kiểm tra luồng mạng và bộ nhớ local bằng công cụ chẩn đoán được cấp phép; không thu thập traffic hoặc dữ liệu người dùng thật ngoài phạm vi.

Ghi lại bản build, OS, phiên bản SDK, cấu hình remote, mục đích kiểm tra, người phê duyệt và nơi lưu bằng chứng đã biên tập. Nếu cơ chế kiểm tra không thể quan sát được dữ liệu do SDK gửi, phải ghi rõ giới hạn, không tự kết luận “không thu thập”.

### 10.2. Ma trận kiểm thử tối thiểu

| Kịch bản | Thao tác với dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| **Cài mới, chưa chọn** | Cold start và mở các màn hình | Telemetry tùy chọn chưa phát sinh/gửi khi chưa có căn cứ phù hợp; các luồng thiết yếu theo chính sách riêng. |
| **Không đồng ý analytics** | Từ chối, mở màn hình, thao tác chức năng | Không gửi event analytics tùy chọn; app vẫn cung cấp chức năng không phụ thuộc vào consent tùy chọn. |
| **Đồng ý theo mục đích** | Bật analytics, thực hiện vài sự kiện | Chỉ trường trong schema và chỉ endpoint đã phê duyệt; không có PII ngoài mục tiêu. |
| **Rút lại lựa chọn** | Gửi một phần khi online, tạo sự kiện khi offline rồi tắt | Dừng gửi tiếp, xử lý queue theo chính sách, quy trình dữ liệu đã gửi có thể thực hiện được. |
| **Offline → online** | Mất mạng, tạo event được phép, kết nối lại | Queue có giới hạn; không phát lại dữ liệu bị chặn sau khi lựa chọn thay đổi. |
| **Crash/error** | Dùng lỗi thử đã kiểm soát | Report không chứa form, credential, URL nhạy cảm hoặc payload nghiệp vụ. |
| **Push/deep link** | Mở thông báo thử với payload giả lập | Telemetry không sao chép nội dung push hoặc tham số chứa PII. |
| **Login/logout/chuyển tài khoản** | Đổi từ tài khoản test A sang B | Context, queue và ID không vô tình nối hành vi A với B ngoài mục đích đã xác định. |
| **Thay quyền nền tảng** | Tắt quyền vị trí/thiết bị hoặc lựa chọn tracking liên quan | Thu thập tuân theo quyền và mục đích mới; không tìm cách lấy dữ liệu tương đương qua đường khác. |
| **Nâng phiên bản SDK** | Kiểm tra trước và sau cập nhật | Không xuất hiện field, endpoint, sự kiện tự động mới ngoài phạm vi được duyệt. |
| **Xóa tài khoản / yêu cầu dữ liệu** | Thực hiện qua tài khoản test | Các bước xóa/giữ dữ liệu có thể xác minh ở queue, backend và vendor theo chính sách. |

### 10.3. Kiểm tra theo từng lớp

1. **Tầng instrumentation:** đối chiếu code và event catalog; thử dữ liệu input có ký tự đặc biệt hoặc trường tự do để đảm bảo không bị chèn vào thuộc tính.
2. **Tầng SDK:** xem cấu hình auto collection, trạng thái trước khi khởi tạo, tính năng gán user ID, session và crash breadcrumbs.
3. **Tầng network:** quan sát endpoint, request/response metadata và payload giả lập đã được phép; kiểm tra dữ liệu gửi khi cold start, background, offline/online và sau khi opt-out.
4. **Tầng backend/vendor:** xác minh schema thật được lưu, quyền người xem, dữ liệu export, aggregation và retention.
5. **Tầng quyền riêng tư:** xác minh thông báo và lựa chọn người dùng khớp với hành vi thực; kiểm tra cách xử lý quyền dữ liệu và tình huống sự cố.

Một lần không quan sát được request không chứng minh hệ thống không gửi dữ liệu: SDK có thể batch theo thời gian, gửi khi chạy nền hoặc thay đổi hành vi theo remote configuration. Cần thử nhiều trạng thái phù hợp và so sánh dữ liệu lưu ở đích.

## 11. Tình huống ứng dụng

### Tình huống A — Analytics ghi lại tên thuốc

Ứng dụng sức khỏe tạo event **search_performed** với property là từ khóa đầy đủ người dùng nhập. Khi họ tìm tên thuốc hoặc triệu chứng, dữ liệu tìm kiếm được gửi đến SDK analytics.

**Vấn đề:** Từ khóa tự do có thể tiết lộ thông tin sức khỏe và được nối thành hồ sơ hành vi. Chỉ đổi email sang hash không giải quyết việc nội dung tìm kiếm bị lộ.

**Cách xử lý:** Xác định mục đích thống kê, ưu tiên số đếm theo nhóm tính năng hoặc danh mục đã được duyệt, tránh lưu nguyên từ khóa; đánh giá việc xử lý dữ liệu sức khỏe, quyền truy cập, lựa chọn và thỏa thuận với nhà cung cấp.

### Tình huống B — Người dùng rút lại analytics khi offline

Một ứng dụng đã tạo 300 event analytics trong queue. Người dùng tắt tùy chọn khi đang không có mạng. Sau đó ứng dụng kết nối lại và gửi toàn bộ queue.

**Vấn đề:** Cơ chế opt-out chỉ chặn event mới, nhưng **không xử lý các sự kiện còn chờ gửi**, khiến thao tác của người dùng không được thực thi đầy đủ theo chính sách.

**Cách xử lý:** Phân loại queue theo mục đích, bảo đảm trạng thái lựa chọn mới chặn quá trình retry và dọn queue liên quan; kiểm tra tình huống race condition và xử lý dữ liệu đã gửi trước đó theo quy trình áp dụng.

### Tình huống C — SDK crash report tự gửi dữ liệu đầu vào

Một ứng dụng thanh toán không ghi thông tin tài chính trong analytics, nhưng khi exception xảy ra, thư viện báo lỗi tự động gửi **thông báo lỗi, URL và breadcrumbs** chứa tham số giao dịch.

**Vấn đề:** Phạm vi thu thập rộng hơn event schema. Công cụ crash reporting trở thành nơi lưu dữ liệu nhạy cảm.

**Cách xử lý:** Kiểm tra cấu hình SDK và exception, thay thông điệp tự do bằng mã lỗi, redaction tại nguồn, hạn chế breadcrumbs, rà soát dữ liệu đã tồn tại ở vendor và quyền truy cập báo cáo.

### Tình huống D — Một thiết bị, nhiều tài khoản

Điện thoại gia đình lần lượt đăng nhập tài khoản A rồi B. Analytics dùng install ID không đổi và tự gắn user ID của người mới vào các sự kiện đã queue trước đó.

**Vấn đề:** Lịch sử sử dụng của A có thể bị nối hoặc gán nhầm cho B.

**Cách xử lý:** Tách ranh giới tài khoản, làm sạch context và queue theo chính sách khi logout/login, hạn chế sử dụng install ID ổn định; kiểm tra cả dữ liệu server đã liên kết.

## 12. Checklist triển khai và giám sát

Trước khi phát hành hoặc nâng cấp công cụ telemetry:

- [ ] Có **event catalog**, mục đích, người chịu trách nhiệm và dữ liệu thật sự cần cho từng event.
- [ ] Đã phân loại telemetry thiết yếu, analytics, marketing và các mục đích khác với căn cứ xử lý và lựa chọn phù hợp.
- [ ] Tất cả event dùng trường có kiểu, allowlist và danh mục giá trị, tránh lấy input tự do.
- [ ] SDK tự động thu thập được kiểm soát, đặc biệt trước khi người dùng có thể chọn.
- [ ] Không gửi mật khẩu, OTP, token, cookie, dữ liệu hồ sơ hoặc nội dung thông báo riêng tư.
- [ ] ID, IP, timestamp, thông số thiết bị và dữ liệu vị trí được đánh giá cả về khả năng **liên kết qua thời gian**.
- [ ] Queue offline giới hạn dung lượng và TTL; rút lại lựa chọn tác động tới dữ liệu chưa gửi.
- [ ] Phân tích và crash reporting được kiểm tra ở cold start, background, offline/online, logout và cập nhật SDK.
- [ ] Các endpoint/vendor, vùng xử lý, quyền dashboard, API export và bên nhận được kiểm kê.
- [ ] Có chính sách lưu giữ/xóa và khả năng xử lý dữ liệu đã chuyển tới server/vendor.
- [ ] Thông báo riêng tư, màn hình lựa chọn và khai báo dữ liệu ứng dụng phù hợp với hành vi thực.
- [ ] Có ma trận kiểm thử bằng dữ liệu giả lập, kết quả readback và kế hoạch theo dõi phát hiện mới.

### Chỉ số theo dõi có ích

Theo dõi **số event type và trường mới**, tỷ lệ sự kiện tuân thủ schema, số SDK/endpoint phát sinh mới, số lần phát hiện dữ liệu ngoài allowlist, tỷ lệ queue quá hạn, mức lệch giữa lựa chọn người dùng và sự kiện thực gửi, thời gian khắc phục và kết quả kiểm tra lại. Báo cáo các chỉ số ở mức tổng hợp, không tạo thêm kho dữ liệu nhạy cảm bằng cách ghi nguyên mẫu vi phạm.

## 13. Câu hỏi tự kiểm tra

1. Vì sao một event chỉ gồm install ID, thời gian và tên màn hình vẫn có thể là dữ liệu cá nhân?
2. Người dùng cấp quyền vị trí cho chức năng bản đồ có đồng nghĩa ứng dụng được gửi vị trí chính xác tới SDK quảng cáo không?
3. Điều gì có thể xảy ra nếu SDK phân tích khởi tạo trước khi ứng dụng khôi phục trạng thái lựa chọn?
4. Vì sao xóa queue telemetry trên điện thoại không đủ để xác nhận dữ liệu đã xóa hoàn toàn?
5. Với mục tiêu đo thời gian tải checkout, có nên gửi nội dung giỏ hàng và địa chỉ giao không?

**Gợi ý đáp án:**

1. Install ID có thể ổn định và chuỗi hoạt động có thể được nối để nhận diện gián tiếp hoặc xây hồ sơ hành vi.
2. Không; quyền OS và mục đích chia sẻ/marketing phải được đánh giá, quản lý và thông báo riêng phù hợp.
3. SDK có thể tự gửi sự kiện hoặc định danh khi trạng thái chưa được áp dụng.
4. Dữ liệu có thể đã tồn tại ở server, vendor, dashboard, export hoặc backup và có quy trình xử lý riêng.
5. Thường không; schema có thể chỉ cần tên màn hình chuẩn hóa, phiên bản app và khoảng thời gian tải hoặc số liệu kỹ thuật tương đương.

## 14. Ghi nhớ

**Telemetry của ứng dụng mobile là một luồng xử lý dữ liệu có thể ảnh hưởng trực tiếp đến quyền riêng tư**, kể cả khi tên gọi của nó chỉ là analytics, diagnostics hoặc performance. Các SDK, ID ổn định, dữ liệu tự do, crash breadcrumbs, bộ đệm offline và bản sao tại vendor có thể mở rộng phạm vi thu thập ngoài mục đích ban đầu.

Thực hành **Privacy by Design** bằng cách xác định mục đích trước, chỉ gửi sự kiện và trường cần thiết, kiểm soát lựa chọn phù hợp trước khi thu thập, bảo vệ queue và mạng, quản trị vendor, lưu giữ/xóa xuyên suốt vòng đời và **kiểm tra dữ liệu thực sự được gửi** ở các trạng thái quan trọng của ứng dụng. Một event được gọi là “anonymous” hay một ID đã được hash không tự động thay thế đánh giá rủi ro nhận diện và liên kết.
