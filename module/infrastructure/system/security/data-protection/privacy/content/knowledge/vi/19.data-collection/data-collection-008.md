# Thu thập qua telemetry và thiết bị

> **Chương:** Thu thập dữ liệu  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.  
> **Trọng tâm:** Cách phần mềm thu dữ liệu qua **telemetry**, trình duyệt, hệ điều hành, thiết bị, cảm biến và SDK; cách xác định mục đích, thu tối thiểu, thực thi lựa chọn và kiểm chứng những gì thực sự rời thiết bị. Không coi dữ liệu máy hoặc log kỹ thuật là tự động “vô danh” hay được phép dùng cho mọi mục đích.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **telemetry vận hành**, **telemetry bảo mật**, **analytics sản phẩm**, **dữ liệu thiết bị**, **dữ liệu cảm biến** và **dữ liệu suy luận**.
2. Xác định khi nào một dữ liệu kỹ thuật có thể là **dữ liệu cá nhân** vì nhận diện hoặc liên kết được với một người, kể cả khi không có họ tên/email.
3. Lập bản đồ **nguồn thu → SDK/client → collector → broker → consumer → warehouse/vendor → retention**, bao gồm bộ đệm và luồng phát sinh trước khi có lựa chọn.
4. Phân biệt **quyền truy cập thiết bị do hệ điều hành/trình duyệt cấp**, **lựa chọn/consent cho mục đích xử lý**, **căn cứ pháp lý** và **quyền của chủ thể dữ liệu**.
5. Thiết kế event contract có **purpose ID, field allowlist, loại dữ liệu, mức chi tiết, thời hạn và người nhận** rõ ràng.
6. Áp dụng **privacy by default**, giảm chi tiết/sampling/tổng hợp theo ngữ cảnh, và tránh fingerprinting hoặc định danh bền vững không cần thiết.
7. Kiểm soát SDK và sự kiện **trước khi lựa chọn hợp lệ**, khi người dùng từ chối, rút lại, đổi tài khoản hoặc hoạt động offline.
8. Thiết kế kiểm tra tại **client, API, queue worker, batch, cache và vendor**, không phụ thuộc duy nhất vào một công tắc UI.
9. Xây dựng test và bằng chứng xác nhận dữ liệu thu thực tế, đánh giá rủi ro, DPIA/PIA khi cần và xử lý sự cố thu thập vượt phạm vi.

## 1. Tình huống mở đầu: “Chúng tôi chỉ ghi telemetry”

Một ứng dụng học trực tuyến ra mắt màn hình **“Không tham gia phân tích sử dụng”**. Người học A tắt lựa chọn này. Nhóm Product cho rằng đã bảo vệ quyền riêng tư vì giao diện hiển thị **OFF**.

Nhưng SDK analytics được khởi tạo ngay khi app mở và đã tự gửi:

- thời gian mở ứng dụng, màn hình đã xem và sự kiện click;
- mã cài đặt ứng dụng có thể duy trì qua nhiều phiên;
- địa chỉ IP do server hoặc nhà cung cấp quan sát;
- phiên bản hệ điều hành, mẫu thiết bị, ngôn ngữ và kích thước màn hình;
- sự kiện lỗi kèm một phần URL hoặc nội dung nhập;
- mã người dùng sau khi đăng nhập;
- dữ liệu trong queue được gửi lại khi có mạng.

Nhóm phát triển phản hồi: “Đó chỉ là **telemetry**, không phải hồ sơ cá nhân”. Kết luận này **không an toàn**. Kết hợp nhiều tín hiệu có thể liên kết các phiên hoặc nhận ra cùng một người. Một số SDK còn có cơ chế tự thu thập mà đội sản phẩm chưa cấu hình rõ.

> **Bài học quan trọng:** Tên gọi “telemetry”, “diagnostics”, “device metadata” hay “anonymous events” không quyết định bản chất dữ liệu hoặc điều kiện xử lý. Hãy xem **giá trị thực, khả năng liên kết, mục đích, bên nhận, thời hạn và tác động với cá nhân**.

Vấn đề cần giải không phải xóa toàn bộ logging. Hệ thống vẫn có thể cần số liệu về lỗi và bảo mật một cách có căn cứ, tối thiểu và an toàn. Vấn đề là **không trộn một cách vô hình các mục đích khác nhau vào cùng pipeline**.

## 2. Telemetry và dữ liệu thiết bị là gì?

**Telemetry** là thông tin được phần mềm hoặc thiết bị ghi nhận để hiểu trạng thái, hiệu năng, lỗi, cách sử dụng hoặc hành vi hệ thống. Thuật ngữ này mô tả **nguồn/cách ghi nhận** chứ không phải căn cứ pháp lý.

**Dữ liệu thiết bị** là những thông tin liên quan tới thiết bị hoặc môi trường chạy ứng dụng: nền tảng, cấu hình, thông số kỹ thuật, định danh, mạng, khả năng truy cập cảm biến và tín hiệu từ phần cứng.

### 2.1. Các nhóm cần tách

| Nhóm | Ví dụ | Câu hỏi privacy |
| --- | --- | --- |
| **Operational telemetry** | API latency, lỗi, CPU, số request, phiên bản app | Có cần ID người dùng hoặc raw payload để đo trạng thái không? |
| **Security telemetry** | Lần đăng nhập thất bại, tín hiệu bất thường, audit quyền truy cập | Có giới hạn mục đích bảo mật, dữ liệu và thời hạn không? |
| **Product analytics** | Màn hình được xem, nút được nhấn, funnel học tập | Mục đích, điều kiện thu thập và quyền lựa chọn được xác định chưa? |
| **Crash diagnostics** | Crash stack, lỗi thread, phiên bản máy, breadcrumbs | Stack/log có chứa token, URL, nội dung bài học hay dữ liệu riêng tư không? |
| **Device metadata** | Loại máy, hệ điều hành, ngôn ngữ, múi giờ, cấu hình | Tổ hợp có thể giúp fingerprinting hoặc suy ra thông tin cá nhân không? |
| **Sensor data** | Vị trí, camera, micro, cảm biến vận động, sức khỏe | Có thực sự cần tín hiệu chi tiết, liên tục và lưu giữ không? |
| **Network metadata** | IP, hostname, user-agent, request IDs | Ai thấy thông tin? Có liên kết được với tài khoản/phiên không? |
| **Derived telemetry** | Điểm tương tác, nhóm hành vi, dự đoán bỏ học | Hồ sơ suy luận có ảnh hưởng đến cá nhân và cần quyền/kiểm soát riêng không? |

Những nhóm này **có thể giao nhau**. Một event mở bài học phục vụ báo cáo vận hành có thể đồng thời được gửi cho quảng cáo nếu không có kiểm soát. Khi đó cần tách theo **mục đích** và **quyền của bên nhận**, không lấy nhãn “vận hành” để bao phủ hành vi khác.

### 2.2. Telemetry có thể được tạo ở đâu?

- Trình duyệt: page view, network timing, JavaScript error, cookie/local storage, API trình duyệt trong phạm vi cho phép.
- Ứng dụng mobile: sự kiện UI, crash reporter, SDK, mã cài đặt, permission API, tín hiệu hệ điều hành.
- Desktop/thiết bị chuyên dụng: tiến trình, lỗi, cấu hình và tín hiệu phần cứng.
- Gateway và server: IP/headers, trace, request metadata, authentication events, exception.
- Message broker và worker: retry, queue lag, consumer outcome, nội dung message nếu logging sai.
- Nhà cung cấp: analytics, error monitoring, push notification, CDN, anti-abuse và cloud observability.

Dữ liệu thu từ phía server vẫn có thể là dữ liệu thiết bị hoặc dữ liệu cá nhân; việc client không gọi một SDK không đồng nghĩa server không quan sát IP hoặc user-agent.

## 3. Vì sao metadata kỹ thuật có thể là dữ liệu cá nhân?

Một giá trị không cần trực tiếp chứa tên để nhận diện hoặc liên kết tới cá nhân. Cần xem **khả năng định danh bằng những phương tiện hợp lý trong ngữ cảnh** và luật áp dụng.

### 3.1. Những trường có rủi ro liên kết

| Trường hoặc nhóm | Rủi ro khi kết hợp | Ghi chú thiết kế |
| --- | --- | --- |
| `account_id`, `learner_id` | Liên kết trực tiếp với hồ sơ người học | Chỉ gửi khi mục đích thực sự cần |
| Cookie ID, installation ID, advertising ID | Nối nhiều sự kiện/phiên thành lịch sử dài hạn | Xem phạm vi, khả năng reset và điều kiện áp dụng |
| IP hoặc network metadata | Có thể hỗ trợ xác định mạng, khu vực hoặc truy vết phiên | Không mặc nhiên vô danh; có thể cần phục vụ an ninh trong phạm vi riêng |
| User-agent, model máy, màn hình, font, ngôn ngữ | Tổ hợp có thể hỗ trợ fingerprinting | Không thu và kết hợp trường chỉ để tạo ID ổn định nếu không cần |
| GPS và lịch sử thời gian | Suy luận nhà, nơi học/làm, thói quen, địa điểm nhạy cảm | Ưu tiên độ chi tiết tối thiểu và không giữ lịch sử khi không cần |
| Crash stack, URL, query params | Có thể vô tình chứa email, token, tên khóa học hoặc nội dung riêng | Sanitization và allowlist trước khi ghi |
| Tín hiệu sử dụng liên tục | Tạo hồ sơ hành vi, suy luận sở thích hoặc đặc điểm nhạy cảm | Phải xác định mục đích, quyền và hậu quả đối với cá nhân |

**Mã giả danh (pseudonymous ID)** giúp giảm hiển thị định danh trực tiếp trong một số trường hợp, nhưng vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết trở lại. **Hash một email** cũng không tự biến dữ liệu thành ẩn danh.

### 3.2. Suy luận có thể nhạy cảm hơn trường nguồn

Một chuỗi sự kiện “mở khóa học X lúc 23:00, xem bài Y, học lại chương Z” có thể cho phép suy luận tình trạng học tập hoặc sở thích nhạy cảm. Một bảng điểm “nguy cơ bỏ học” được tạo từ telemetry có thể ảnh hưởng cơ hội của người học nếu dùng cho quyết định quan trọng.

Do đó đánh giá privacy không chỉ xem **raw event** mà còn xem **dữ liệu dẫn xuất và quyết định downstream**.

## 4. Bắt đầu từ mục đích trước khi chọn công cụ đo

Câu hỏi thiết kế đầu tiên không phải “SDK nào dễ tích hợp?” mà là **“Cần biết điều gì để thực hiện mục đích nào?”**

### 4.1. Ví dụ nền tảng học tập

| Nhu cầu | Dữ liệu có thể đủ | Dữ liệu có thể dư | Giải pháp ít xâm phạm |
| --- | --- | --- | --- |
| Đo tỷ lệ API lỗi | Endpoint dạng template, status, latency, thời điểm gần đúng | Nội dung request, email, token, lịch sử bài học | Metric tổng hợp theo route/status |
| Xác định tính năng hay lỗi | Mã lỗi, build version, trạng thái module | Crash dump không lọc, toàn bộ màn hình và text người dùng | Sanitized stack và error category |
| Đo số lượt hoàn thành khóa học tổng thể | Số lượng theo khóa học/thời gian đủ lớn | ID ổn định của từng người trong báo cáo cuối | Tổng hợp tại nguồn hoặc xử lý có giới hạn |
| Gợi ý lộ trình tùy chọn | Chủ đề đã học, sở thích tự chọn | Vị trí GPS, lịch sử email, mọi tương tác | Purpose-specific event/feature store |
| Đặt thời gian nhắc bài theo múi giờ | Múi giờ của hệ thống hoặc lựa chọn thủ công | GPS chính xác liên tục | Không xin quyền vị trí |
| Bảo vệ tài khoản | Sự kiện xác thực, tín hiệu rủi ro thích hợp | Toàn bộ dữ liệu cảm biến và nội dung học | Tối thiểu hóa theo threat model và căn cứ phù hợp |

Một mục đích có thể có căn cứ xử lý độc lập, hoặc yêu cầu sự đồng ý/điều kiện khác theo luật áp dụng. **Không giả định mọi telemetry đều cần consent, cũng không giả định mọi telemetry được miễn consent vì có tính kỹ thuật.**

### 4.2. Mô tả mục đích đủ cụ thể

**Không rõ:** “Thu thập dữ liệu để cải thiện trải nghiệm và bảo đảm chất lượng”.

**Rõ hơn:** “Thu các mã lỗi và thời gian phản hồi đã được giảm chi tiết để phát hiện API đang lỗi, giữ theo chính sách giám sát dịch vụ”; hoặc “thu sự kiện sử dụng tính năng tùy chọn khi điều kiện xử lý được đáp ứng, phục vụ phân tích cách dùng ứng dụng”.

Mục đích khác nhau dẫn tới **nguồn, trường, bên nhận, retention và quyền kiểm soát khác nhau**.

### 4.3. Không mở rộng mục đích bằng cách đổi tên event

Một event `security.login_failed` được thu để phát hiện bất thường không nên tự được chuyển sang hệ thống nhắm quảng cáo chỉ bằng việc đổi `event_type`. Tái sử dụng dữ liệu cần được đánh giá theo mục đích ban đầu, luật áp dụng và điều kiện thực tế.

## 5. OS permission, sự đồng ý và quyền dữ liệu: ba lớp riêng biệt

Một ứng dụng xin quyền camera, micro hoặc vị trí thông qua hộp thoại hệ điều hành. Việc người dùng chọn **Allow** ở hộp thoại đó **không tự chứng minh** họ đã đồng ý hợp lệ cho mọi mục đích xử lý tiếp theo.

| Lớp | Điều được kiểm soát | Ví dụ |
| --- | --- | --- |
| **OS/browser permission** | Quyền kỹ thuật để ứng dụng truy cập API, phần cứng hoặc một nhóm dữ liệu | Cho phép dùng micro trong tính năng ghi âm phát âm. |
| **Lựa chọn hoặc consent theo mục đích** | Quyết định của cá nhân đối với hoạt động xử lý trong phạm vi luật/thiết kế áp dụng | Cho phép gửi bản ghi âm tới dịch vụ chấm phát âm trực tuyến thay vì xử lý cục bộ, khi có điều kiện tương ứng. |
| **Căn cứ và nghĩa vụ pháp lý** | Điều kiện tổ chức được xử lý, thông báo, lưu, chia sẻ và đáp ứng quyền | Bên nào quyết định mục đích, dữ liệu được giữ bao lâu, yêu cầu xóa xử lý ra sao. |

### 5.1. Ví dụ camera

Người học mở bài tập quét mã QR chứng chỉ và cấp quyền camera. App chỉ cần đọc mã QR trong phiên; **không tự có quyền**:

- ghi video liên tục;
- gửi ảnh nền tới analytics;
- lưu toàn bộ khung hình;
- bật camera ở các màn hình khác;
- dùng hình ảnh để xây mô hình nhận dạng người.

Thiết kế nên thu **kết quả đã quét** khi đủ cho chức năng, đóng tài nguyên camera sau khi sử dụng và tránh lưu khung hình thừa.

### 5.2. Ví dụ vị trí

Nếu mục đích chỉ là đặt múi giờ, hãy ưu tiên múi giờ hệ thống hoặc lựa chọn người dùng. Nếu một chức năng thật sự cần vị trí, phải phân biệt **vị trí chính xác/gần đúng**, tần suất, thời gian theo dõi và cách xử lý khi người dùng từ chối.

### 5.3. Từ chối quyền không có nghĩa được “lách” bằng fingerprinting

Nếu người dùng từ chối quyền vị trí, không nên âm thầm dựng vị trí tương đương bằng các tín hiệu khác cho cùng một mục đích mà chưa đánh giá điều kiện xử lý. Một thiết kế hỗ trợ người dùng phải cung cấp **phương án phù hợp, thông báo đúng và giới hạn thu** thay vì tìm cách vượt quyết định.

## 6. Các nguồn telemetry trên thiết bị và bề mặt rủi ro

### 6.1. Trình duyệt

Các công cụ có thể thu page URL, referrer, viewport, tương tác UI, lỗi JavaScript hoặc timing. Một số thông tin có thể tự phát sinh trong request mạng. Cookies/storage và các kỹ thuật truy cập/ghi thông tin trên thiết bị có thể chịu **quy định riêng tùy khu vực**.

Rủi ro thực tế: URL hoặc query string chứa mã truy cập/tên email; form autocapture lấy nội dung gõ; session replay ghi thông tin không cần; third-party script thu trước khi người dùng quyết định.

### 6.2. Mobile

SDK có thể phát lifecycle events, crash breadcrumbs, installation identifier, push token hoặc metadata thiết bị. Permission API điều khiển một số nguồn, nhưng **không phải mọi telemetry đều hiện hộp thoại hệ điều hành**.

Rủi ro: SDK khởi tạo trước màn hình quyền riêng tư; app gửi event đã buffer sau khi OFF; trạng thái analytics không đồng bộ khi đổi tài khoản; push token bị dùng sai mục đích.

### 6.3. Desktop và thiết bị chuyên dụng

Ứng dụng có thể đọc môi trường máy, phiên bản hệ điều hành, thành phần phần cứng và thông tin crash. Nếu không cần chẩn đoán chi tiết, chỉ giữ **nhóm cấu hình** thay vì liệt kê định danh phần cứng ổn định.

### 6.4. Backend và hạ tầng

Gateway, CDN, reverse proxy và APM có thể quan sát IP, user-agent, trace ID, route, request body hoặc error stack. Dù người dùng tắt client analytics, một số log kỹ thuật vẫn có thể được xử lý cho mục đích độc lập đã đánh giá; không được vì vậy tái sử dụng chúng làm hồ sơ hành vi tùy chọn.

## 7. Cảm biến và tín hiệu nhạy cảm: thu ở độ chi tiết thấp nhất có ích

| Tín hiệu | Có thể cần cho | Rủi ro nếu thu quá mức | Phương án thiết kế |
| --- | --- | --- | --- |
| **Vị trí** | Chức năng theo địa điểm hoặc múi giờ | Theo dõi nhà, nơi làm việc, địa điểm nhạy cảm | Chọn múi giờ, chỉ lấy vùng/địa điểm khi thật sự cần, không lưu lịch sử mặc định |
| **Micro** | Ghi âm luyện phát âm | Bắt tiếng người khác hoặc nội dung riêng | Kích hoạt theo thao tác, hiển thị trạng thái, hạn thời gian, xử lý cục bộ khi phù hợp |
| **Camera** | Quét mã, chụp bài tập | Thu khuôn mặt, bối cảnh xung quanh | Chỉ lấy ảnh/kết quả cần, không upload frame liên tục |
| **Gia tốc/chuyển động** | Tương tác học tập chuyên biệt | Tạo tín hiệu nhận diện thiết bị hoặc hoạt động | Giảm tần suất, xử lý cục bộ, không gửi raw stream nếu chỉ cần kết quả |
| **Tín hiệu sức khỏe/sinh trắc** | Tính năng y tế/tiếp cận đặc thù | Nhóm dữ liệu nhạy cảm và tác động nghiêm trọng | Đánh giá chuyên sâu, hạn phạm vi, quyền/điều kiện tương ứng |
| **Bluetooth/thiết bị gần** | Ghép nối thiết bị học tập | Suy ra vị trí, quan hệ, chuyển động | Chỉ quét khi cần, tránh lưu danh sách thiết bị không liên quan |
| **Bộ nhớ/dung lượng/cấu hình** | Tối ưu hiệu năng | Tổ hợp hỗ trợ fingerprinting | Dùng nhóm/bucket thay vì các giá trị quá chi tiết |

**Không thu cảm biến chỉ vì API sẵn có.** Với dữ liệu nhạy cảm, trẻ em hoặc hoạt động theo dõi liên tục, mức xem xét pháp lý và đánh giá tác động có thể cao hơn.

### 7.1. Event-level thay vì raw stream

Nếu cần biết người học đã hoàn thành một bài luyện phát âm, có thể chỉ cần `practice_completed`, thời lượng làm tròn và một kết quả phù hợp. Không mặc định cần lưu toàn bộ audio, spectrogram, chi tiết cường độ âm hoặc video môi trường học.

### 7.2. Xử lý trên thiết bị

Khi chức năng cho phép, xử lý tín hiệu **cục bộ** rồi chỉ gửi kết quả tối thiểu có thể giảm dữ liệu gửi tới server/vendor. Nhưng cần kiểm tra liệu kết quả đó còn là dữ liệu cá nhân, được lưu bao lâu và có thể suy luận gì từ nó.

## 8. Device identifier, session identifier và fingerprinting

Một tổ chức thường muốn đo số thiết bị, chống gian lận hoặc liên kết phiên học. Tuy nhiên định danh có thể tạo khả năng **theo dõi xuyên thời gian hoặc xuyên ngữ cảnh**.

### 8.1. Phân biệt các loại ID

| Loại | Ý nghĩa | Điều cần kiểm soát |
| --- | --- | --- |
| `request_id` | Tương quan một lần gọi API | Không dùng làm định danh người dùng lâu dài |
| `session_id` | Tương quan một phiên đã định nghĩa | TTL, giới hạn scope và thay khi đăng xuất |
| `installation_id` | Tương quan một bản cài đặt/app instance | Khả năng reset, phạm vi và retention |
| `account_id` | Liên kết trực tiếp với tài khoản | Chỉ dùng ở mục đích cần xác thực/liên kết tài khoản |
| `advertising_id` | Mã dùng cho một số chức năng quảng cáo tùy nền tảng | Điều kiện nền tảng/pháp luật và lựa chọn; không coi có thể truy cập mọi lúc |
| `device_fingerprint` | Tổ hợp nhiều tín hiệu tạo nhận diện | Nguy cơ theo dõi bền vững, phải đánh giá tính cần thiết và điều kiện áp dụng |
| `trace_id` | Tương quan giao dịch qua service | Không để trace trở thành khóa hồ sơ người dùng lâu dài |

### 8.2. Random ID không đồng nghĩa anonymous

Một chuỗi ngẫu nhiên như `install-8f7...` vẫn có thể là **pseudonymous identifier** nếu nó theo người dùng qua nhiều phiên và được nối với lịch sử hoạt động.

Xóa tên/email khỏi event nhưng giữ cùng một ID ổn định không tự loại bỏ khả năng tạo hồ sơ cá nhân. Hash cũng có giới hạn tương tự.

### 8.3. Tránh định danh bền vững khi không cần

Một nhóm chỉ muốn biết “số lượt crash theo phiên bản app” có thể dùng đếm sự kiện tổng hợp theo phiên bản và mã lỗi, không cần giữ định danh thiết bị qua nhiều tháng.

Với bài toán phòng chống lạm dụng thực sự cần ID/tín hiệu, xác định **phạm vi bảo mật, thời hạn, hạn quyền và kênh phản đối/quyền tương ứng**, không tái sử dụng chúng cho marketing mặc định.

### 8.4. Không dùng fingerprinting để vượt lựa chọn

Việc kết hợp font, độ phân giải, ngôn ngữ, thời gian, thông số phần cứng hoặc network để theo dõi một người đã hạn chế cookie/analytics có thể tạo rủi ro đặc biệt. Không tự thay cookie bằng fingerprint rồi tuyên bố ứng dụng “không theo dõi bằng cookie”.

## 9. Mục đích, căn cứ và trạng thái lựa chọn cần được mô hình hóa

Một cờ `telemetry_enabled=true` không thể hiện đầy đủ các mục đích xử lý.

### 9.1. Ví dụ purpose registry

| `purpose_id` | Mục đích | Đầu ra | Cần xác định riêng |
| --- | --- | --- | --- |
| `service_reliability` | Phát hiện lỗi và độ trễ thiết yếu | Error count, latency distribution | Căn cứ/điều kiện, dữ liệu tối thiểu, retention |
| `security_monitoring` | Bảo vệ tài khoản và hạ tầng | Authentication anomaly, access audit | Kiểm soát truy cập, giới hạn mục đích, nghĩa vụ liên quan |
| `optional_product_analytics` | Phân tích cách sử dụng tính năng | Feature engagement metrics | Consent/lựa chọn và các điều kiện áp dụng |
| `personalized_learning` | Gợi ý bài học dựa trên tiến độ | Recommendation output | Tín hiệu tối thiểu, lựa chọn, dữ liệu dẫn xuất |
| `marketing_measurement` | Đo chuyển đổi chiến dịch | Attribution metrics | Điều kiện quảng cáo/tracking, bên nhận, mục đích riêng |
| `diagnostic_upload` | Hỗ trợ debug trường hợp lỗi cụ thể | Sanitized diagnostics bundle | Phạm vi, quyền/điều kiện, thu theo tình huống |

Không có quy tắc phổ quát rằng **service reliability** luôn miễn consent hoặc **optional analytics** luôn cần cùng một cơ chế ở mọi nơi. Hãy xác định theo luật áp dụng, thực tế thu thập và loại công nghệ, trong đó có quy tắc riêng về thiết bị/cookie khi phù hợp.

### 9.2. Ba nguồn quyết định

**Purpose policy:** hoạt động nào, dữ liệu và bên nhận nào, căn cứ nào, retention nào.  
**User choice:** người dùng đã chọn điều gì, phạm vi/phiên bản và thời điểm nào.  
**Enforcement:** tại điểm thu/xử lý có đáp ứng các điều kiện theo policy không.

Không cho phép client tự gửi `legal_basis=consent` rồi server tin rằng hoạt động hợp lệ.

## 10. Privacy by Default: trước khi người dùng chọn

Nếu một mục đích cần lựa chọn hợp lệ trước khi được thực hiện, **việc khởi tạo SDK tự động trước lựa chọn** có thể đã tạo ra quá trình thu thập trái kỳ vọng hoặc không đáp ứng điều kiện.

### 10.1. Trình tự khởi động khuyến nghị

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Web/Mobile App
    participant POLICY as Purpose Policy
    participant CHOICE as Choice State
    participant SDK as Optional Analytics SDK
    participant API as Collector
    U->>APP: Mở ứng dụng
    APP->>POLICY: Tải cấu hình mục đích
    APP->>CHOICE: Xác định lựa chọn có hiệu lực
    alt Chưa đủ điều kiện tùy chọn
        APP->>APP: Không khởi tạo hoặc không phát SDK tùy chọn
        APP-->>U: Cung cấp chức năng không phụ thuộc analytics
    else Có điều kiện hợp lệ
        APP->>SDK: Khởi tạo theo field allowlist
        SDK->>API: Gửi event tối thiểu được phép
    end
    U->>APP: Thay đổi lựa chọn
    APP->>CHOICE: Ghi quyết định mới
    CHOICE-->>APP: Xác nhận + revision
    APP->>SDK: Dừng thu/gửi theo phạm vi
    APP->>APP: Xử lý buffer chưa gửi theo policy
~~~

Sơ đồ chỉ là kiến trúc minh họa. Cần áp dụng đúng loại hoạt động thực tế: những log kỹ thuật cần thiết và có căn cứ riêng có thể vận hành theo quy tắc khác, nhưng **không được trộn mục đích phụ vào pipeline đó**.

### 10.2. “Không gửi” khác “không thu”

Một SDK có thể **ghi vào bộ nhớ hoặc local storage** trước rồi mới upload. Khi chặn request mạng, dữ liệu vẫn có thể đã được truy cập hoặc lưu cục bộ. Cần đánh giá việc ghi trên thiết bị và công nghệ liên quan theo điều kiện áp dụng.

Kiểm thử không chỉ nhìn số request ở thời điểm đầu; còn phải xem **buffer, cache, disk, retry sau khi reconnect và hook autocapture**.

### 10.3. Thiết kế không phụ thuộc dashboard SDK

Không dùng mặc định “vendor bật chức năng autocapture” nếu nhóm chưa kiểm soát được những trường và bề mặt nó thu. Tắt các module không cần thiết từ cấu hình, rà lại mỗi lần nâng cấp SDK và kiểm tra theo môi trường production.

## 11. Thiết kế event contract: purpose, schema và field allowlist

Sự kiện telemetry thường đi qua nhiều hệ thống. Một event contract nên nói rõ **trường nào được phép**, tại sao, mức chi tiết nào, ai có thể nhận và thời hạn ra sao.

### 11.1. Ví dụ event được giảm dữ liệu

~~~json
{
  "event_id": "evt-example-003",
  "event_name": "lesson_completed",
  "event_version": "2.1",
  "purpose_id": "optional_product_analytics",
  "occurred_at": "2026-11-30T03:00:00Z",
  "course_category": "software-security",
  "duration_bucket": "10-20m",
  "app_platform": "mobile",
  "app_major_version": "6",
  "account_identifier": null,
  "precise_location": null
}
~~~

Mẫu này **chỉ minh họa giảm trường**. Tùy mục đích và khả năng kết hợp với log/metadata mạng, event vẫn có thể thuộc phạm vi dữ liệu cá nhân. Một field `account_identifier=null` không chứng minh toàn bộ dòng sự kiện vô danh nếu collector còn gắn cookie, IP hoặc token khác.

### 11.2. Ví dụ schema policy

~~~yaml
event_name: lesson_completed
event_version: "2.1"
processing_activity_id: optional_analytics
purpose_id: optional_product_analytics

legal_context:
  applicable_conditions_ref: APPROVED_ASSESSMENT_REQUIRED
  source_notice_ref: APPROVED_NOTICE_VERSION_REQUIRED

collection:
  default_when_choice_required: disabled
  require_valid_choice_at_collection: true
  require_valid_choice_at_processing: true

allowed_fields:
  - event_id
  - event_name
  - event_version
  - purpose_id
  - occurred_at
  - course_category
  - duration_bucket
  - app_platform
  - app_major_version

prohibited_fields_for_this_event:
  - raw_email
  - raw_auth_token
  - precise_gps
  - microphone_sample
  - full_url_query
  - typed_form_content
  - persistent_device_fingerprint

destinations:
  - approved_analytics_collector

retention:
  source_events: APPROVED_POLICY_REQUIRED
  derived_metrics: SEPARATE_POLICY_REQUIRED

governance:
  accountable_owner: analytics_data_owner
  privacy_review_on_schema_change: true
~~~

Mẫu không có nghĩa tất cả trường `allowed_fields` đều luôn cần. Cần **field-by-field necessity review** trước khi đưa vào production. `APPROVED_*` là điểm phải điền quyết định và hồ sơ thực tế.

### 11.3. Event name cũng có thể nhạy cảm

Tên event như `view_sensitive_course_type_X` có thể tiết lộ sở thích hoặc đặc điểm của người học ngay cả khi payload không chứa account ID. Khi tạo hệ thống đo lường, xem xét **taxonomy sự kiện** cùng khả năng nhận diện lại từ thời điểm/khóa học hiếm.

## 12. Giảm độ chi tiết và tần suất trước khi thu

Data minimization không chỉ là xóa cột khỏi database. Với telemetry, còn phải xét **độ phân giải theo thời gian, độ chính xác cảm biến, tần suất, khả năng liên kết và số nơi nhận**.

| Thay đổi thiết kế | Ví dụ | Lợi ích | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Bucket hóa thời gian** | 14 phút → nhóm 10–20 phút | Giảm độ chính xác hành vi | Nhóm nhỏ vẫn có thể nhận diện qua các trường khác |
| **Làm tròn thời điểm** | Theo ngày/giờ khi không cần millisecond | Giảm khả năng nối chuỗi chi tiết | Vẫn liên kết khi có ID ổn định |
| **Giảm vị trí** | Múi giờ/vùng → không lưu GPS | Tránh lịch sử tọa độ | Múi giờ và IP vẫn có thể suy luận vùng |
| **Tổng hợp theo nhóm** | Đếm completion per course/day | Giảm dữ liệu từng người tại đầu ra | Nhóm nhỏ hoặc truy vấn chênh lệch có thể lộ cá nhân |
| **Lấy mẫu có kiểm soát** | Chỉ một phần event phục vụ hiệu năng | Giảm khối lượng dữ liệu | Không tự làm dữ liệu vô danh hoặc hợp lệ |
| **Event tối thiểu** | Chỉ gửi error code thay vì full request | Tránh payload thừa | Cần xác minh code/stack không chứa PII |
| **Xử lý trên thiết bị** | Tính metric cục bộ, chỉ gửi thống kê phù hợp | Giảm raw stream lên server | Vẫn cần xem output và metadata vận chuyển |
| **Giới hạn retention** | Dữ liệu thô giữ ngắn, metric tổng hợp theo mục đích | Giảm rủi ro tích lũy | Backup, warehouse, vendor cần có cùng cơ chế phù hợp |

### 12.1. Sampling không phải căn cứ pháp lý

Thu 10% sự kiện không tự biến hoạt động ngoài mục đích thành hợp lệ. Nó chỉ là một kỹ thuật giảm lượng dữ liệu; cần đánh giá quyền, căn cứ và tính đại diện của mẫu.

### 12.2. Tổng hợp cần kiểm tra nhận diện lại

Một báo cáo “số người học chủ đề đặc biệt theo lớp” với nhóm 1–2 người có thể cho phép người quản lý suy ra dữ liệu cá nhân. Có thể cần **ngưỡng nhóm, hạn bộ lọc, kiểm tra phép so sánh giữa báo cáo, phân quyền và retention**.

### 12.3. Differential privacy hoặc kỹ thuật nâng cao

Một số hệ thống cân nhắc nhiễu thống kê, aggregation an toàn hoặc các phương pháp bảo vệ nâng cao. Chúng đòi **tham số, mô hình đe dọa và triển khai chuyên môn**; không tự dán nhãn “differential privacy” cho phép làm tròn số hoặc thêm nhiễu tùy ý.

## 13. Pipeline telemetry: điểm thu thập không nằm một chỗ

~~~mermaid
flowchart LR
    S["Thiết bị / Trình duyệt<br/>UI, lỗi, cảm biến"] --> SDK["SDK / Client Collector"]
    SDK --> BUF[("Local Buffer<br/>offline/retry")]
    SDK --> EDGE["Network / API Gateway"]
    BUF --> EDGE
    EDGE --> ING["Ingestion Service<br/>schema + purpose check"]
    ING --> BUS["Event Broker"]
    BUS --> OPS["Reliability/Security<br/>consumer"]
    BUS --> ANA["Optional Analytics<br/>consumer"]
    BUS --> REC["Personalization<br/>consumer"]
    ANA --> WH[("Warehouse")]
    REC --> FS[("Feature Store / Cache")]
    ANA --> V["Approved Vendor"]
    ING --> LOG[("Sanitized Logs")]
    WH --> RET["Retention / Rights Workflow"]
    V --> RET
    FS --> RET
~~~

Sơ đồ cho thấy nhiều nơi có thể phát sinh **bản sao, dữ liệu dẫn xuất và nghĩa vụ vòng đời**. Mỗi mũi tên cần có lý do và điều kiện xử lý.

### 13.1. Trước và sau gateway

Một gateway có thể thấy IP, headers và đường dẫn ngay cả khi payload đã giảm. Vì vậy danh mục dữ liệu phải bao gồm **metadata do hạ tầng tự tạo hoặc quan sát**, không chỉ JSON mà developer gửi.

### 13.2. Broker có thể khuếch đại mục đích

Một event `lesson_completed` ban đầu phục vụ tính năng học tập, nhưng consumer analytics/marketing được thêm sau có thể mở rộng sử dụng ngoài mục đích. Cần **consumer registry, recipient allowlist, kiểm soát đăng ký topic và review thay đổi**.

### 13.3. Warehouse không phải “vùng trung lập”

Dữ liệu ở warehouse có thể ghép nhiều bảng để tạo hồ sơ chi tiết hơn từng event. Cần xét khả năng kết hợp, quyền truy vấn/export, thời hạn giữ và dữ liệu dẫn xuất. Không coi dữ liệu an toàn chỉ vì đã chuyển khỏi ứng dụng.

## 14. Enforcement tại client, collector và consumer

Một hệ thống chỉ chặn thu ở client có thể vẫn lỗi khi app cũ hoặc SDK gửi event ngoài phạm vi. Một hệ thống chỉ chặn tại server có thể đã ghi dữ liệu trên thiết bị khi chưa có điều kiện. Cần nhiều lớp tương xứng.

### 14.1. Mã giả phía client

~~~text
function trackOptionalEvent(event):
    policy = getApprovedPolicy(event.purposeId)
    choice = getCurrentChoiceForCurrentScope()

    if policy is missing:
        return SKIPPED_UNKNOWN_PURPOSE

    if policy.requiresValidChoice and not choice.isValidFor(policy):
        return SKIPPED_NO_VALID_CHOICE

    sanitized = applyFieldAllowlist(event, policy)
    if sanitized contains unexpected_sensitive_field:
        return BLOCKED_INVALID_PAYLOAD

    return sendOrBufferAccordingToApprovedPolicy(sanitized)
~~~

Đây là **mã giả**, không phải hàm kiểm chứng consent hợp lệ. Logic thực tế phải xác định phạm vi tài khoản/thiết bị, policy version, điều kiện hợp pháp và khả năng cập nhật trạng thái.

### 14.2. Mã giả tại collector

~~~text
function ingestTelemetry(authContext, incoming):
    policy = loadApprovedEventPolicy(incoming.eventName, incoming.purposeId)

    if policy not found:
        reject(UNKNOWN_EVENT_OR_PURPOSE)

    if not schemaMatchesStrictAllowlist(incoming, policy):
        reject(UNAPPROVED_FIELDS)

    if policy.requiresValidChoice:
        subject = resolveAuthorizedSubjectOrDeviceScope(authContext)
        if not authoritativeChoiceAllows(subject, policy):
            reject(NO_VALID_CHOICE)

    accepted = stripOrMinimizeTransportMetadata(incoming, policy)
    routeOnlyToApprovedDestinations(accepted, policy)
    return ACK_ACCEPTED_FOR_INGESTION
~~~

Lưu ý: ACK của ingestion **không chứng minh** tất cả consumer và vendor đã xử lý đúng. Nếu collector cần xử lý identifier để xác thực trạng thái, phải quản lý chính metadata đó theo căn cứ và retention riêng.

### 14.3. Mã giả tại consumer

~~~text
function consumeOptionalAnalytics(message):
    policy = getCurrentPolicy("optional_product_analytics")
    state = getCurrentEffectiveChoice(message.subjectReference, policy)

    if policy requires choice and state is not valid:
        return SKIPPED_POLICY

    if message.revision is stale or message.scope is invalid:
        return SKIPPED_STALE_OR_INVALID

    if message.fields exceed allowlist:
        return QUARANTINED_UNAPPROVED_SCHEMA

    persistMinimalApprovedData(message, policy.retentionRule)
    return APPLIED
~~~

**Đã vào queue từ trước** không đồng nghĩa luôn được tiếp tục xử lý sau khi lựa chọn đổi. Khi có yêu cầu dừng một mục đích, worker cần kiểm tra lại theo policy hiện hành và luật áp dụng.

### 14.4. Không tự triển khai chế độ fail-open

Đối với hoạt động tùy chọn phụ thuộc consent, nếu không xác minh được điều kiện xử lý, không nên mặc định “cho phép để tránh mất số liệu”. Có thể trì hoãn hoặc chặn theo thiết kế được phê duyệt và xử lý lỗi minh bạch.

## 15. Offline, buffer, retry và event đến trễ

Ứng dụng học có thể chạy offline. Telemetry được tạo và giữ tạm trên thiết bị, sau đó gửi khi kết nối lại.

### 15.1. Dòng thời gian điển hình

~~~text
09:00  Người dùng đã cho phép analytics tùy chọn
09:05  App offline; SDK đưa event E1 vào buffer
09:06  Người dùng vào Privacy Center và chọn rút lại
09:07  App ngừng thu/gửi analytics cục bộ theo policy
09:20  App online; server ghi quyết định WITHDRAW có hiệu lực
09:21  SDK chuẩn bị gửi buffer E1
09:21  Trước khi gửi, SDK kiểm tra policy và lựa chọn hiện hành
09:21  Event E1 được xử lý theo quy tắc withdrawal/buffer đã duyệt
~~~

**Không mặc định rằng event phát sinh trước withdrawal luôn được quyền gửi về sau.** Cần đánh giá theo mục đích, luật, mốc hiệu lực, notice, trạng thái offline và chính sách đối với dữ liệu đã ghi cục bộ.

### 15.2. Những trường hợp phải định nghĩa rõ

- Người dùng bấm rút lại khi offline: app có thể dừng mục đích cục bộ ngay, nhưng **không báo server đã commit** nếu chưa nhận xác nhận.
- App bị kill trước khi gửi event: dữ liệu buffer có được giữ không? Trong bao lâu?
- Một event được retry: có trùng và bị xử lý nhiều lần không?
- Event đến sau khi account bị xóa: có được phép gán lại vào tài khoản mới không?
- Người dùng đổi tài khoản trên cùng thiết bị: buffer của tài khoản A có bị gửi như của B không?
- Policy/notice thay đổi khi thiết bị offline: event cũ được xét theo phiên bản và điều kiện nào?
- SDK/collector trả HTTP Accepted: kết quả còn phải được kiểm tra ở consumer/vendor không?

### 15.3. Revision và idempotency

Event thay đổi lựa chọn nên có `revision` hoặc cơ chế xác định thứ tự authoritative. Một yêu cầu GRANT cũ bị retry không được tự ghi đè WITHDRAW mới. Event telemetry nên có `event_id` phù hợp để hạn chế xử lý trùng, tránh nhân bản dữ liệu và làm sai kết quả thống kê.

## 16. Thu dữ liệu crash và diagnostics mà không lộ bí mật

Crash reporter có vẻ là telemetry vận hành, nhưng một bản stack trace có thể chứa:

- URL với query chứa token/địa chỉ email;
- body của request;
- tên tệp hoặc đường dẫn máy chứa tên cá nhân;
- thông báo lỗi phản chiếu dữ liệu người dùng nhập;
- nội dung màn hình/breadcrumbs trước crash;
- khóa API, header xác thực hoặc session cookie.

### 16.1. Thiết kế sạch từ nguồn

1. **Không log secrets**: token, password, API key, OTP, khóa phiên.
2. **Không log full request/response body mặc định**.
3. Dùng route template như `/courses/{id}/progress` thay vì URL thực có query cá nhân.
4. Định nghĩa nhóm lỗi và mã lỗi đủ để gỡ lỗi mà không chứa nội dung nhạy cảm.
5. Giảm breadcrumbs: giữ loại thao tác, không giữ nội dung form.
6. Hạn thời gian giữ crash artifacts và phân quyền truy cập.
7. Kiểm tra cấu hình tự thu của SDK mỗi khi nâng cấp.
8. Có cơ chế hỗ trợ người dùng gửi thêm diagnostics **theo tình huống** khi cần và được thông tin phù hợp.

### 16.2. Ví dụ log trước và sau

**Không phù hợp:**

~~~text
ERROR login failed url=/login?email=user@example.test&token=SECRET_EXAMPLE
body={"password":"EXAMPLE_SECRET","device":"full-device-fingerprint"}
~~~

**Đúng hướng hơn:**

~~~json
{
  "error_code": "AUTH_VALIDATION_FAILED",
  "route_template": "/login",
  "app_major_version": "6",
  "platform_category": "mobile",
  "server_time": "2026-11-30T03:15:00Z",
  "correlation_ref": "trace-example-07"
}
~~~

Giá trị là ví dụ giả. `correlation_ref` cũng cần có retention và giới hạn liên kết; không vì dùng mã ngẫu nhiên mà mặc định vô danh.

### 16.3. Sanitization phải diễn ra trước khi ghi và chuyển tiếp

Một log thô đã được gửi sang vendor rồi mới che ở dashboard là **quá muộn** đối với việc thu/gửi dữ liệu không cần. Ưu tiên giảm tại nguồn, kết hợp lọc ở collector và kiểm soát downstream.

## 17. Telemetry vận hành và analytics: không trộn purpose

Một công ty có thể cần biết dịch vụ có lỗi nghiêm trọng để duy trì an ninh và độ tin cậy, đồng thời muốn phân tích cách người dùng tương tác để phát triển tính năng.

Hai nhu cầu có thể chia sẻ một số hạ tầng nhưng không nên chia sẻ **quyền dùng dữ liệu vô hạn**.

### 17.1. Bảng tách luồng

| Yếu tố | Reliability/Security | Optional Product Analytics |
| --- | --- | --- |
| Mục đích | Phát hiện lỗi, bảo vệ/duy trì dịch vụ | Phân tích cách dùng tính năng |
| Dữ liệu tối thiểu | Route template, status, latency, lỗi, security signal cần thiết | Event được chọn, nhóm tính năng, dữ liệu hợp lệ theo mục đích |
| Định danh | Chỉ khi có nhu cầu điều tra/ứng phó được đánh giá | Tránh ID bền vững nếu không cần |
| Lựa chọn | Xác định căn cứ/điều kiện riêng, không tự gọi là consent | Kiểm tra consent hoặc cơ chế phù hợp khi luật yêu cầu |
| Bên nhận | Operations, Security, nhà xử lý giám sát được duyệt | Analytics owner, vendor được duyệt theo phạm vi |
| Thời hạn | Phụ thuộc mục đích an ninh/vận hành đã đánh giá | Hạn thô/tổng hợp theo mục đích và nghĩa vụ |
| Quyền truy cập | Vai trò vận hành và điều tra phù hợp | Vai trò phân tích được cấp tối thiểu |
| Nguy cơ tái sử dụng | Dùng log an ninh để marketing | Tích hợp analytics với hồ sơ nhạy cảm |

### 17.2. Một broker chung vẫn cần kiểm soát riêng

Có thể cùng dùng hạ tầng stream, nhưng schema, topic, recipient, policy gate và quyền truy cập phải hỗ trợ phân tách. Một người dùng tắt analytics không nên bị hiểu là đã tắt bảo mật tài khoản; ngược lại, không nên dùng nhãn “an ninh” để ngụy trang tracking tùy chọn.

## 18. Nhà cung cấp SDK và telemetry bên thứ ba

Khi cài một SDK, nhóm phát triển thường không tự viết từng event SDK gửi. Điều đó **không loại bỏ trách nhiệm đánh giá**.

### 18.1. Checklist trước khi thêm SDK

- SDK tự phát những event nào khi khởi tạo?
- Có tự thu IP, device ID, URL, màn hình, form hoặc crash breadcrumbs không?
- Có chế độ tắt **autocapture**, advertising attribution hoặc session replay không?
- Có thể dùng chế độ mặc định không gửi trước khi đủ điều kiện không?
- SDK có local buffer, retry, background upload và persistence riêng không?
- Khi người dùng từ chối/rút lại, có API **stop/disable/reset/delete** với ngữ nghĩa nào?
- Vendor nhận dữ liệu cho mục đích gì, có nhà thầu phụ hoặc bên nhận khác không?
- Có thể xác minh payload outbound không?
- Có chính sách retention, hỗ trợ thực hiện quyền và xác nhận kết quả phù hợp không?
- Khi nâng cấp SDK, hành vi và cấu hình mặc định có đổi không?
- Những quy định của nền tảng/pháp luật về identifiers, tracking hoặc thiết bị có áp dụng không?

### 18.2. Một phản hồi API không chứng minh toàn bộ việc xử lý

Nếu vendor trả `202 Accepted` khi yêu cầu dừng/xóa, bằng chứng chỉ xác nhận mức tiếp nhận theo API, không tự xác nhận kết quả đã áp dụng. Cần lưu `vendor_request_id`, trạng thái, cơ chế đối soát và trách nhiệm khi vendor không phản hồi.

### 18.3. Data Processing Agreement không thay kiểm thử SDK

Hợp đồng là một phần quản trị vai trò/trách nhiệm, nhưng **hành vi thực tế** của SDK cần được kiểm tra bằng cấu hình, data map, network test và việc xử lý yêu cầu quyền.

## 19. Data map và data lineage cho telemetry

Một sơ đồ ghi “client → analytics” thường thiếu những bản sao và biến đổi quan trọng.

### 19.1. Danh mục các điểm cần kiểm kê

| Điểm | Câu hỏi điều tra |
| --- | --- |
| **SDK/client** | Thu tự động khi nào, lưu ở đâu, ai bật/tắt được? |
| **Device local buffer** | Dữ liệu gì, giữ bao lâu, mã hóa/thao tác xóa thế nào? |
| **Proxy/CDN/API Gateway** | Metadata nào được sinh hoặc lưu ngoài payload? |
| **Ingestion** | Schema/purpose/choice được kiểm tra ở đâu? |
| **Broker/DLQ** | Có bản sao message, retry, reprocessing và retention nào? |
| **Consumer** | Mục đích nào, quyền nào và có thêm dữ liệu vào event không? |
| **Warehouse** | Có bảng thô, bảng dẫn xuất, feature store, snapshot và export không? |
| **Vendor** | Những trường nào được nhận, giữ, suy luận và chia sẻ? |
| **Log/APM** | Có lưu request body, query params hoặc token không? |
| **Backup/restore** | Có thể làm sống lại dữ liệu hoặc lựa chọn đã xóa/rút không? |

### 19.2. Mô hình lineage minh họa

~~~text
user_action: completed_lesson
    -> client event (purpose: optional_product_analytics)
    -> device buffer (if allowed by policy)
    -> ingestion schema v2.1 (field allowlist)
    -> topic optional_analytics (authorized consumers only)
    -> analytics worker (choice recheck)
    -> warehouse daily summary
    -> dashboard with small-group suppression
    -> retention/deletion workflow
~~~

Mỗi mũi tên phải có **owner, mục đích, nhóm dữ liệu, điều kiện, bên nhận và bằng chứng**. Một nhánh mới sang quảng cáo cần đánh giá riêng trước khi kích hoạt.

### 19.3. Dữ liệu suy luận và export ngoài pipeline

Bản CSV xuất từ dashboard, một notebook phân tích hoặc bản export tới đối tác có thể làm dữ liệu tồn tại ngoài hệ thống chính. Data map cần có cách quản trị **đường xuất và nơi nhận**, không chỉ các service tự động.

## 20. Quyền của chủ thể dữ liệu áp dụng thế nào với telemetry?

Khi telemetry là dữ liệu cá nhân, các quyền và nghĩa vụ tương ứng cần được đánh giá theo luật áp dụng và loại xử lý.

### 20.1. Những yêu cầu thường gặp

| Người dùng yêu cầu | Điều cần xác định | Bằng chứng cần có |
| --- | --- | --- |
| “Cho tôi biết đã thu những gì từ thiết bị” | Data categories, nguồn, mục đích, người nhận, dữ liệu có thể gắn người dùng | Data map và bản giải thích đúng thực tế |
| “Tắt phân tích tùy chọn” | Đây là rút consent, thay đổi preference hay quyền khác? | Choice event và kiểm thử enforcement |
| “Xuất dữ liệu của tôi” | Telemetry nào thuộc phạm vi truy cập/cung cấp, có dữ liệu của người khác không? | Decision scope, result export có lọc và giao an toàn |
| “Sửa dữ liệu thiết bị sai” | Có ảnh hưởng quyền, bản ghi nguồn/dẫn xuất nào cần cập nhật? | Quyết định và task ở đích |
| “Xóa dữ liệu theo yêu cầu” | Có căn cứ giữ lại/ngoại lệ, log/warehouse/vendor/backup nào? | Task per target và đối soát kết quả |
| “Tôi không muốn dùng telemetry để lập hồ sơ” | Mục đích/căn cứ, quyền phản đối/rút lại/hạn chế theo điều kiện | Policy decision và kết quả ngừng xử lý |

### 20.2. Định danh để thực hiện quyền có thể khó

Một installation ID không phải lúc nào cũng gắn với một tài khoản, và dữ liệu server có thể không còn khả năng xác định cá nhân. Không tự **thu thêm dấu vân tay thiết bị** chỉ để “có thể tìm toàn bộ telemetry” nếu không cần và không phù hợp.

Cần thiết kế trước cách tra cứu hợp lý, tránh tiết lộ dữ liệu cho người giả mạo, và **không khẳng định đã xóa mọi dữ liệu** nếu hệ thống chưa xác định được tất cả bản sao thuộc phạm vi.

### 20.3. Đừng đồng nhất withdrawal với erasure

Rút lại sự đồng ý cho analytics có thể buộc dừng xử lý theo consent đã rút; việc xử lý dữ liệu trước đó và yêu cầu xóa cần đánh giá **mục đích, căn cứ, retention và ngoại lệ**. Một số telemetry bảo mật có căn cứ riêng cần được phân loại riêng, không bị tự gộp vào một nút “Xóa tất cả dấu vết”.

## 21. Retention, xóa, backup và dữ liệu dẫn xuất

Telemetry có xu hướng tạo khối lượng lớn, nhiều bản sao và nhiều kho tạm. Nếu không có thiết kế vòng đời, “giữ vài ngày” ở collector có thể trở thành **giữ vô hạn** ở warehouse hoặc vendor.

### 21.1. Lớp retention khác nhau

| Lớp | Câu hỏi bắt buộc |
| --- | --- |
| **Device cache/buffer** | TTL và xóa khi người dùng đổi lựa chọn/đổi tài khoản? |
| **Collector raw events** | Có cần giữ dữ liệu thô sau khi tạo metric? Bao lâu và tại sao? |
| **Event broker/DLQ** | Replay/truy cập lại được trong bao lâu? |
| **Operational logs** | Có payload không cần, ai có quyền xem, khi nào dọn? |
| **Analytics warehouse** | Dữ liệu người dùng, bảng tổng hợp và dữ liệu dẫn xuất giữ theo mục đích nào? |
| **Feature store** | Hồ sơ suy luận/cá nhân hóa có được xóa/hạn chế khi cần? |
| **Vendor** | Có chính sách và bằng chứng retention/xóa theo hợp đồng và nghĩa vụ? |
| **Backup** | Có thể khôi phục lựa chọn hoặc bản ghi cũ trái với yêu cầu đã có hiệu lực? |

### 21.2. Dừng thu mới chưa xử lý xong dữ liệu lịch sử

Sau khi mục đích tùy chọn bị tắt, nhóm cần xem dữ liệu thô, dẫn xuất, cache và vendor đã có từ trước; không mặc định chúng được giữ mãi hoặc phải xóa ngay trong mọi trường hợp. Phân tích căn cứ/điều kiện cụ thể và quyền áp dụng.

### 21.3. Restore không làm sống lại quyền đã rút

Nếu restore backup cũ có `analytics_choice=GRANTED`, hệ thống cần đối soát/replay quyết định mới hơn hoặc cơ chế tương đương **trước khi khởi động các job phụ thuộc lựa chọn**. Kiểm thử phải gồm trường hợp restore và event replay.

## 22. Telemetry với trẻ em và nhóm người dễ bị tổn thương

Trong nền tảng đào tạo, dữ liệu từ thiết bị của trẻ em có thể tiết lộ thời khóa biểu, nơi sinh hoạt, khó khăn học tập hoặc quan hệ xã hội. Một SDK “đo engagement” có thể tạo dấu vết hành vi dài hạn.

### 22.1. Nguyên tắc tăng cường bảo vệ

- Chỉ thu dữ liệu cần cho chức năng và mục đích đã đánh giá, không mặc định theo dõi sâu.
- Chọn cấu hình bảo vệ quyền riêng tư mạnh theo bối cảnh và quy định áp dụng.
- Thông báo rõ, phù hợp độ tuổi và đối tượng đọc.
- Xem điều kiện đồng ý của người đại diện và quyền của trẻ khi có quy định.
- Tránh dùng device fingerprint, vị trí liên tục hoặc hồ sơ hành vi ngoài mục đích.
- Hạn chia sẻ ra nhà cung cấp và khả năng export/liên kết dữ liệu.
- Có cơ chế thực hiện quyền, xóa/hạn chế và xử lý khi sai mục đích.
- Cân nhắc PIA/DPIA hoặc đánh giá chuyên sâu khi hoạt động và luật áp dụng yêu cầu.

### 22.2. Đừng dùng telemetry để kết luận nhạy cảm khi không cần

Một hệ thống có thể suy luận “học viên mất tập trung” từ thời gian nhìn màn hình, thời điểm tương tác hoặc cảm biến. Những suy luận này có thể sai hoặc gây ảnh hưởng bất lợi nếu dùng để đánh giá thành tích. Cần đánh giá **độ chính xác, quyền lựa chọn, minh bạch, tác động đối với cá nhân và biện pháp tránh gây hại**, không xem đây chỉ là một metric kỹ thuật.

## 23. PIA/DPIA và đánh giá rủi ro cho hoạt động thu thập

Thu telemetry có thể mang rủi ro cao hơn khi mở rộng **quy mô, độ chi tiết, thời gian theo dõi, liên kết định danh hoặc bên nhận**.

### 23.1. Những thay đổi cần xem xét

- Thu vị trí chính xác liên tục hoặc dữ liệu camera/micro.
- Tạo ID bền vững để theo dõi nhiều ứng dụng, dịch vụ hoặc thiết bị.
- Thêm SDK quảng cáo/analytics mới có autocapture.
- Ghi session replay, toàn bộ màn hình, form hoặc nội dung người dùng nhập.
- Liên kết telemetry với thông tin sức khỏe, danh tính, trẻ em hoặc nhóm nhạy cảm.
- Dùng telemetry để quyết định quyền lợi, xếp hạng hoặc phân loại người học.
- Chuyển dữ liệu tới vendor/vùng lưu mới.
- Kéo dài retention hoặc mở dữ liệu thô cho nhóm truy cập rộng hơn.
- Chuyển từ metric tổng hợp sang giám sát theo từng người.
- Không còn khả năng thực hiện rút lại, phản đối, xóa hoặc hạn chế khi quyền áp dụng.

### 23.2. Ma trận rủi ro minh họa

| Rủi ro | Hậu quả đối với cá nhân | Biện pháp |
| --- | --- | --- |
| SDK gửi event trước lựa chọn hợp lệ | Thu/xử lý ngoài điều kiện hoặc kỳ vọng | Chặn khởi tạo, policy gate, network test |
| Crash reporter thu token/form | Tiết lộ bí mật, tài khoản hoặc nội dung riêng | Sanitization tại nguồn, allowlist, test stack |
| GPS chính xác được dùng chỉ để lấy múi giờ | Theo dõi địa điểm không cần thiết | Dùng timezone hệ thống hoặc cho chọn thủ công |
| Installation ID tồn tại quá lâu | Hồ sơ sử dụng liên tục qua nhiều phiên | Xem có cần ID không, giới hạn phạm vi/TTL/reset |
| Consumer mới dùng event cho marketing | Mở rộng mục đích không được đánh giá | Consumer allowlist, change review, purpose boundary |
| Offline buffer gửi sau withdrawal | Quyết định của người dùng không được thực thi | Dừng/đánh giá buffer, recheck tại gửi và consumer |
| Báo cáo có nhóm quá nhỏ | Suy ra dữ liệu một học viên | Ngưỡng nhóm, kiểm tra truy vấn chênh lệch |
| Vendor giữ raw event lâu | Tăng rủi ro liên kết và lộ dữ liệu | Hợp đồng, retention, đối soát xóa |
| Backup phục hồi ID/trạng thái cũ | Quyền đã thực hiện bị đảo ngược | Restore test, replay/đối soát |
| Log telemetry bị dùng để kỷ luật nhân viên | Tái sử dụng vượt kỳ vọng, tác động quan hệ lao động | Purpose review, phân quyền, kiểm soát mục đích và minh bạch |

**Ma trận hỗ trợ ưu tiên, không tự kết luận hoạt động hợp pháp.** Thiếu điều kiện pháp lý bắt buộc không được xử lý bằng cách ký “chấp nhận rủi ro”.

### 23.3. Ghi nhận quyết định thiết kế thay vì chỉ ký đánh giá

Một đánh giá có chất lượng cần cho thấy **phương án ít xâm phạm đã được xem**, biện pháp đã triển khai và bằng chứng vận hành. Một file DPIA có chữ ký nhưng SDK vẫn tự gửi dữ liệu không chứng minh được sự tuân thủ thực tế.

## 24. Kiểm thử privacy cho telemetry và dữ liệu thiết bị

Test phải kiểm tra **dữ liệu thực sự được thu, lưu và gửi**, không chỉ nhãn OFF trên UI.

### 24.1. Ma trận tình huống

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Người dùng mới chưa chọn analytics tùy chọn | Không có SDK/autocapture/đệm sự kiện thuộc mục đích cần lựa chọn khi chưa đủ điều kiện |
| Người dùng từ chối trước khi vào khóa học | Không phát event tùy chọn từ Web/Mobile và các đường liên quan |
| Người dùng chỉ bật gợi ý | Analytics/marketing độc lập không tự bật theo |
| Người dùng rút analytics khi app đang mở | SDK và buffer xử lý đúng phạm vi; backend/consumer không tiếp tục xử lý phụ thuộc consent |
| User OFF khi offline | UI thể hiện trạng thái chưa xác nhận ở server; dừng xử lý cục bộ theo policy |
| Event GRANT cũ bị retry sau withdrawal | Revision authoritative không bị ghi đè |
| Queue có event cũ | Consumer kiểm tra lại quyền/điều kiện trước xử lý |
| App đổi tài khoản | Buffer và identifiers không nối nhầm lịch sử của hai tài khoản |
| App bị restart | Không khởi tạo SDK với trạng thái mặc định sai |
| Nâng cấp SDK | Không có trường mới, autocapture, ID mới hoặc endpoint mới ngoài review |
| Crash chứa URL có token | Không ghi/gửi token hoặc nội dung riêng |
| Người dùng từ chối quyền camera/micro/location | App không lách qua nguồn khác cho cùng mục đích; có hành vi dự phòng phù hợp |
| API event có field ngoài allowlist | Collector chặn hoặc xử lý theo policy, không lưu raw lỗi chứa dữ liệu |
| Third-party endpoint nhận metadata | Bản đồ outbound phản ánh đúng đích và payload thực tế |
| Report nhóm nhỏ | Không tiết lộ dữ liệu người học từ nhóm/so sánh nhiều bộ lọc |
| Quy trình xóa dữ liệu telemetry | Task bao phủ collector, warehouse, feature store, vendor và backup theo phạm vi |
| Restore snapshot cũ | Không kích hoạt lại analytics trái lựa chọn còn hiệu lực |
| Thiết bị của trẻ em | Cấu hình thu, thông báo và thẩm quyền đáp ứng điều kiện được đánh giá |

### 24.2. Kiểm tra trên từng lớp

- **Client:** network inspection, SDK lifecycle, local buffer/storage, permission API.
- **Gateway/collector:** schema strict, field allowlist, purpose state, metadata log.
- **Broker/worker:** retry, reordering, late event, DLQ, policy recheck.
- **Warehouse/vendor:** đúng bên nhận, loại trường, retention và quyền dữ liệu.
- **UI:** từ chối, thay đổi, rút lại có thể tìm thấy và sử dụng; thông báo đúng thực tế.
- **Restore:** sự kiện/decision mới hơn không bị đảo ngược bởi backup.
- **Observability:** log kiểm tra không vô tình tạo bản sao dữ liệu không cần.

### 24.3. Bằng chứng tốt phải có phạm vi

Một kết quả “PASS” cần ghi: app/build/SDK version, môi trường, loại thiết bị, trạng thái lựa chọn, event/endpoint đã kiểm tra, thời gian, cách quan sát, kết quả và những đường chưa được kiểm tra. Test trên Android không tự chứng minh iOS đã đạt; test staging không tự bảo đảm cấu hình production.

## 25. Các bất biến kỹ thuật nên kiểm thử

~~~text
INVARIANT 1:
  Nếu hoạt động cần lựa chọn hợp lệ trước xử lý,
  không thu/gửi/thực hiện mục đích đó khi điều kiện chưa đáp ứng.

INVARIANT 2:
  Event chỉ chứa trường và mức chi tiết được duyệt
  theo purpose_id, schema_version và recipient.

INVARIANT 3:
  Lựa chọn của mục đích A không tự bật mục đích B.

INVARIANT 4:
  SDK, queue và worker không xử lý theo GRANT cũ
  nếu đã có WITHDRAW mới hơn có hiệu lực cho cùng phạm vi.

INVARIANT 5:
  Việc đổi tài khoản không trộn buffer, session ID
  hoặc trạng thái consent của hai chủ thể.

INVARIANT 6:
  Log và crash artifact không chứa secrets hoặc raw payload
  ngoài cấu hình đã duyệt.

INVARIANT 7:
  "Không thấy event" chỉ là bằng chứng khi phạm vi
  quan sát đủ và hệ thống đo được kiểm thử đối chứng.

INVARIANT 8:
  Không tuyên bố dữ liệu đã xóa tại mọi nơi chỉ từ
  kết quả thành công ở một collector/database.
~~~

Đây là các **quy tắc kiểm thử định hướng**, không phải chuẩn pháp lý chung. Cần điều chỉnh theo luật áp dụng, hợp đồng xử lý, phương pháp thu và bối cảnh sản phẩm.

## 26. Tình huống xuyên suốt: thiết kế telemetry cho LearningHub

### 26.1. Bối cảnh

Nền tảng giả định **LearningHub** có Web, Android, iOS, Learning API, Recommendation Service, Analytics Collector, Event Broker, Warehouse, nhà cung cấp email và crash monitoring.

Nhóm Product muốn đo:

1. App crash bao nhiêu lần theo phiên bản.
2. Có bao nhiêu người hoàn thành bài học theo tuần.
3. Người dùng có dùng chức năng gợi ý lộ trình không.
4. Email quảng cáo có dẫn tới việc mở khóa học không.
5. Có thể tự phát hiện múi giờ để nhắc bài không.

Phương án ban đầu dùng một SDK tổng hợp, bật autocapture, thu URL đầy đủ, installation ID, model máy, GPS và các sự kiện học chi tiết cho tất cả mục đích.

### 26.2. Vấn đề của thiết kế ban đầu

- Không phân biệt telemetry vận hành và phân tích tùy chọn.
- Thu GPS cho nhu cầu chỉ cần múi giờ.
- Không có field allowlist; URL có thể chứa thông tin cá nhân.
- SDK gửi dữ liệu trước khi người dùng lựa chọn.
- ID bền vững nối cả crash event, marketing và học tập.
- Broker cho consumer mới đăng ký mà không có purpose review.
- Offline buffer gửi event cũ sau withdrawal.
- Warehouse giữ raw event không có retention cụ thể.
- Vendor nhận dữ liệu từ app nhưng chủ sở hữu tích hợp chưa kiểm tra payload thực tế.

### 26.3. Thiết kế lại theo từng mục đích

| Mục đích | Dữ liệu và cách xử lý tối thiểu | Cách kiểm soát |
| --- | --- | --- |
| Đếm crash theo phiên bản | Error code đã sanitize, major build, platform category | Crash policy riêng, không full payload, giới hạn truy cập/retention |
| Báo cáo hoàn thành tuần | Tổng hợp số hoàn thành theo nhóm đủ lớn | Giảm dữ liệu mức cá nhân ở đầu ra, kiểm tra nhóm nhỏ |
| Gợi ý tùy chọn | Chủ đề đã hoàn thành và sở thích cần thiết | Policy/lựa chọn riêng, không gộp analytics |
| Đo marketing | Sự kiện/nguồn chuyển đổi được đánh giá riêng | Điều kiện truyền thông/tracking, kênh và vendor rõ |
| Nhắc bài theo múi giờ | Múi giờ thiết bị hoặc nhập thủ công | Không thu GPS chính xác |

### 26.4. Triển khai theo bước

**Bước 1 — Purpose register:** mỗi hoạt động có purpose ID, căn cứ/điều kiện xử lý đã đánh giá, dữ liệu cần và owner.

**Bước 2 — Data map:** ghi mọi chỗ sinh/nhận dữ liệu từ client, SDK, gateway, broker, data warehouse, vendor, log và backup.

**Bước 3 — SDK inventory:** tắt autocapture không cần, kiểm tra auto-generated metadata và callback/background upload.

**Bước 4 — Privacy by Default:** với mục đích cần lựa chọn trước, không kích hoạt bộ thu khi chưa đủ điều kiện. Cung cấp trải nghiệm học cơ bản theo phạm vi xử lý có căn cứ riêng.

**Bước 5 — Field allowlist:** giới hạn event name, thời gian, category, định danh, dữ liệu dẫn xuất và bên nhận.

**Bước 6 — Server/consumer gate:** không chỉ tin client; kiểm tra tại collector và điểm xử lý, gồm event offline/replay.

**Bước 7 — Retention:** TTL cụ thể theo nhóm dữ liệu, dọn raw event và quản trị warehouse/vendor/backup.

**Bước 8 — Quyền dữ liệu:** có cách thực hiện yêu cầu khi áp dụng mà không tự thu thêm fingerprint để tìm dữ liệu.

**Bước 9 — Kiểm thử:** đo network/SDK/buffer, analytics after withdrawal, crash scrubbing, vendor outbound và restore.

**Bước 10 — Đánh giá lại:** khi thay SDK, thêm event, tăng thời hạn, dùng mô hình suy luận hoặc bổ sung vendor.

### 26.5. Bằng chứng đối soát minh họa

| Kiểm soát | Bằng chứng | Tình trạng giả định |
| --- | --- | --- |
| SDK không gửi trước lựa chọn | Network test Web/Android/iOS và buffer inspection | PASS ở build được kiểm tra |
| Crash log không chứa token/raw form | Sanitization test và kiểm tra sample đã ẩn danh phù hợp | PASS trong tập case định nghĩa |
| Collector chặn field ngoài contract | Strict schema test | PASS |
| Queue kiểm tra trạng thái mới | Test event cũ đến sau WITHDRAW | FAIL — cần sửa trước kết luận |
| Vendor không nhận GPS | Outbound payload test + vendor config | IN_PROGRESS |
| Warehouse retention | TTL job và đối soát dữ liệu quá hạn | INCONCLUSIVE |
| Backup không làm sống lại lựa chọn | Restore test | CHƯA CHẠY |

**Kết luận đúng:** chưa thể khẳng định toàn bộ xử lý analytics đã được kiểm soát khi queue còn lỗi, cấu hình vendor chưa đối soát và retention/restore chưa được xác minh. Sửa kỹ thuật và thu bằng chứng trước khi xác nhận tuân thủ trong phạm vi.

## 27. Bài tập thực hành

### Đề bài A — Kiểm kê SDK

Một nhóm thêm SDK “Product Insights” với các mặc định:

- tự thu page view và tap;
- giữ installation ID;
- ghi user-agent, IP qua endpoint nhận dữ liệu;
- lưu event offline rồi gửi lại;
- tự gửi error stack;
- có chế độ session replay tùy chọn.

Hãy xác định:

1. Những trường nào có thể là dữ liệu cá nhân, kể cả không có email?
2. Mục đích nào khác nhau cần tách?
3. Có nên bật autocapture và session replay ngay khi app mở không?
4. Chỗ nào cần thu dữ liệu để debug crash, chỗ nào chỉ cần metric tổng hợp?
5. Làm sao bảo đảm OFF trên UI đồng nghĩa dữ liệu không tiếp tục bị thu/xử lý theo mục đích liên quan?
6. Cần test trên thiết bị, collector, queue, vendor và warehouse những gì?
7. Bằng chứng gì chứng minh SDK version mới không thu thêm trường?

### Đề bài B — Chuyển một event thô thành hợp đồng tối thiểu

Event ban đầu:

~~~json
{
  "event": "video_progress",
  "email": "learner@example.test",
  "user_id": "learner-example-9",
  "full_url": "/learn/lesson?session_token=EXAMPLE_SECRET",
  "gps_lat": 10.0001,
  "gps_lng": 106.0002,
  "device_fingerprint": "demo-fingerprint",
  "watched_seconds": 783,
  "course": "course-rare-topic",
  "occurred_at": "2026-11-30T03:05:08.123Z"
}
~~~

**Mục đích giả định:** tính **thời lượng xem video trung bình theo nhóm khóa học trong tuần**, không theo cá nhân.

Hãy thiết kế một hoặc nhiều bước xử lý phù hợp để:

- Không đưa email, token, GPS hoặc fingerprint vào metric cuối.
- Chỉ giữ thời lượng ở mức chi tiết cần thiết.
- Xem có thể tổng hợp trên thiết bị hoặc theo lô ở nguồn trước khi gửi không.
- Hạn báo cáo nhóm nhỏ và giảm khả năng suy ngược cá nhân.
- Xác định mục đích, điều kiện xử lý, bên nhận, retention và bằng chứng test.
- Trình bày giới hạn: giảm cột không tự biến dữ liệu thành anonymous nếu còn ID, IP hoặc khả năng nối từ nguồn.

### Gợi ý

Tách mục đích và nguồn, không bắt đầu bằng “giữ mọi field rồi lọc trong dashboard”. Thiết kế phương án **aggregate tại nguồn**, giảm độ chi tiết, dùng event contract allowlist, tránh nhận định tuyệt đối về ẩn danh, và kiểm tra cả metadata do collector/vendor bổ sung.

## 28. Checklist triển khai thu thập qua telemetry và thiết bị

### Mục đích, dữ liệu và điều kiện

- [ ] Có inventory theo purpose ID cho security/reliability, diagnostics, analytics, marketing và personalization.
- [ ] Xác định căn cứ/điều kiện xử lý và luật áp dụng, kể cả quy định liên quan thiết bị/cookie khi phù hợp.
- [ ] Mỗi event/SDK có nhóm dữ liệu, bên nhận, owner và thời hạn được duyệt.
- [ ] Không tự coi IP, device ID, pseudonymous ID và crash metadata là dữ liệu vô danh.
- [ ] Đã đánh giá dữ liệu dẫn xuất, khả năng liên kết và ảnh hưởng tới cá nhân.

### Thu thập tại thiết bị

- [ ] Không xin quyền cảm biến hoặc thu raw stream khi có phương án ít xâm phạm hơn.
- [ ] OS permission và consent/lựa chọn theo mục đích được phân biệt rõ.
- [ ] SDK tùy chọn không tự khởi tạo/thu/gửi trước khi có điều kiện hợp lệ.
- [ ] Đã kiểm tra autocapture, session replay, background upload, local storage và retry.
- [ ] Không tạo fingerprint hoặc mã bền vững chỉ để thay tracking đã bị từ chối.
- [ ] Có hành vi phù hợp khi người dùng đổi tài khoản, offline hoặc rút lại lựa chọn.

### Pipeline và vendor

- [ ] Event contract dùng field allowlist và version, không chỉ blocklist tùy hứng.
- [ ] Collector và consumer kiểm tra đúng purpose/choice khi luật và policy yêu cầu.
- [ ] Consumer registry, topic permission và outbound destinations được quản lý.
- [ ] Log, trace, error stack và DLQ không vô tình lưu token hoặc nội dung riêng tư.
- [ ] Vendor được đánh giá về dữ liệu tự thu, retention, subprocessor và khả năng dừng/xóa.
- [ ] Không coi một HTTP Accepted hoặc hợp đồng là bằng chứng thực thi hoàn tất.

### Vòng đời, quyền và bằng chứng

- [ ] Raw telemetry, aggregated metrics và dữ liệu dẫn xuất có retention riêng phù hợp.
- [ ] Có quy trình thực hiện quyền dữ liệu khi áp dụng, bao gồm dữ liệu ở vendor và backup.
- [ ] Restore không làm sống lại trạng thái quyền đã rút hoặc bản ghi đã xử lý theo yêu cầu.
- [ ] Network/SDK/API/broker/warehouse test phản ánh đúng phiên bản và môi trường.
- [ ] Thử các trường hợp DENY, WITHDRAW, retry, offline, account switch và SDK upgrade.
- [ ] Test artifacts được giảm dữ liệu, phân quyền và giữ đúng thời hạn.
- [ ] Có privacy/risk review khi thêm thiết bị, cảm biến, vendor, định danh hoặc mục đích mới.
- [ ] Đã cân nhắc PIA/DPIA khi có rủi ro cao hoặc nghĩa vụ đánh giá theo luật áp dụng.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) để nghiên cứu định nghĩa dữ liệu cá nhân, nguyên tắc xử lý, điều kiện consent, Privacy by Design, an ninh và đánh giá tác động trong phạm vi GDPR.
- **EDPB:** [Tài liệu và hướng dẫn chính thức](https://www.edpb.europa.eu/). Tham khảo khi tìm hiểu consent, minh bạch, vai trò controller/processor và đánh giá tác động.
- **Quy định về thiết bị/cookie/tracking:** Ở những thị trường chịu khung quy định tương ứng, cần xem quy tắc riêng về lưu hoặc truy cập thông tin trên thiết bị, cùng luật bảo vệ dữ liệu. Không tự cho rằng GDPR là căn cứ duy nhất điều chỉnh SDK hoặc cookie.
- **OWASP:** Tài liệu kỹ thuật liên quan đến mobile security, logging, bảo vệ dữ liệu và kiểm thử quyền truy cập có thể hỗ trợ triển khai. Tiêu chí kỹ thuật không thay thế đánh giá privacy.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, các văn bản hướng dẫn và pháp luật có liên quan **theo hiệu lực tại thời điểm triển khai**, bao gồm quy định về dữ liệu cá nhân, thiết bị, thông tin mạng và ngành nghề nếu áp dụng.

Các nguồn là định hướng học thuật. Điều kiện sử dụng vị trí, micro, device ID, cookies, analytics SDK, log bảo mật hoặc dữ liệu trẻ em **phụ thuộc phạm vi pháp luật, mục đích thực tế và người quyết định xử lý**; không có một nút consent hay một cấu hình SDK bảo đảm mọi hoạt động đều hợp lệ.

## Ghi nhớ

**Thu thập qua telemetry và thiết bị vẫn là hoạt động xử lý dữ liệu cần được thiết kế có mục đích và giới hạn rõ ràng.** Hãy bắt đầu bằng câu hỏi “cần biết gì?”, chọn **dữ liệu ít nhất và độ chi tiết thấp nhất**, phân biệt telemetry vận hành/bảo mật với analytics tùy chọn, và kiểm soát cả **SDK tự thu, quyền cảm biến, định danh, metadata mạng, bộ đệm offline, queue và vendor**. Đặt điều kiện xử lý ở **nguồn thu lẫn điểm sử dụng**, bảo đảm từ chối/rút lại được áp dụng đúng phạm vi, và xử lý dữ liệu lịch sử theo quyền và retention. Privacy by Design không kết thúc ở công tắc trên màn hình: phải có **data map, field allowlist, kiểm thử network/runtime, bằng chứng đối soát và cơ chế xóa/giảm dữ liệu** để những gì hệ thống thật sự thu thập phù hợp với những gì người dùng được thông tin và có quyền kiểm soát.
