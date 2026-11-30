# Thu thập qua web, mobile và API

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Nhận diện **điểm thu thập dữ liệu cá nhân** trên website, ứng dụng mobile và API, bao gồm những luồng người dùng không chủ động nhập vào biểu mẫu.
2. Phân biệt **dữ liệu được cung cấp trực tiếp, dữ liệu quan sát tự động, dữ liệu nhận từ hệ thống khác và dữ liệu suy luận**; xác định dữ liệu đi tới hệ thống và bên nhận nào.
3. Thiết kế hoạt động thu thập theo **mục đích cụ thể, tính cần thiết, minh bạch và điều kiện xử lý phù hợp**, thay vì thu trước rồi mới tìm cách sử dụng.
4. Áp dụng **Privacy by Design/Privacy by Default** cho web form, cookies, analytics, SDK, quyền thiết bị, telemetry, webhook và API ingest.
5. Hiểu vì sao **quyền truy cập do hệ điều hành cấp, xác thực API và việc mã hóa đường truyền** không tự thay thế các điều kiện bảo vệ quyền riêng tư.
6. Dùng **schema allowlist, kiểm soát phía máy chủ, cấu hình SDK, cơ chế lựa chọn theo mục đích, giới hạn truy cập và retention** để giảm dữ liệu được thu và lưu.
7. Kiểm chứng luồng dữ liệu thực tế bằng kiểm thử trình duyệt, ứng dụng, request/response API, sự kiện bất đồng bộ và log mà không tạo thêm bản sao dữ liệu nhạy cảm không cần thiết.
8. Kết nối điểm thu thập ban đầu với các hoạt động **chia sẻ, lưu giữ, xóa, yêu cầu quyền chủ thể và đánh giá tác động privacy**.

> **Thông điệp cốt lõi:** “Người dùng không điền thông tin” không có nghĩa hệ thống không thu dữ liệu. Trình duyệt, ứng dụng di động, SDK, API gateway và hệ thống giám sát đều có thể tạo hoặc gửi dữ liệu liên quan đến cá nhân. Mỗi điểm thu cần trả lời: **thu cái gì, nhằm mục đích nào, có thật sự cần không, ai nhận, được giữ bao lâu, người dùng biết và thực hiện quyền ra sao?**

**Phạm vi pháp lý:** Bài học trình bày phương pháp thiết kế và quản trị chung; các yêu cầu về thông báo, căn cứ xử lý, đồng ý, cookies, thiết bị, trẻ em, dữ liệu nhạy cảm và chuyển dữ liệu phụ thuộc **pháp luật, phạm vi và hoạt động thực tế**. Không coi một quy tắc của GDPR, một cơ chế hệ điều hành hay một tiêu chuẩn kỹ thuật là kết luận pháp lý chung cho mọi nước. Khi triển khai tại Việt Nam hoặc các thị trường khác, phải đối chiếu **quy định hiện hành và quy định chuyên ngành có hiệu lực**.

## 2. Thu thập dữ liệu là gì?

**Thu thập dữ liệu (data collection)** là hoạt động tiếp nhận, ghi nhận hoặc hình thành dữ liệu để hệ thống có thể sử dụng. Trong bối cảnh quyền riêng tư, điều cần quan tâm không chỉ là lúc ghi vào database; ngay khi hệ thống **nhận, truy cập, quan sát, tạo log hoặc truyền dữ liệu tới bên nhận**, một hoạt động xử lý liên quan có thể đã xảy ra.

### 2.1. Bốn nguồn dữ liệu thường gặp

| Nguồn | Ví dụ trên web | Ví dụ trên mobile | Ví dụ qua API |
| --- | --- | --- | --- |
| **Cá nhân cung cấp trực tiếp** | Email đăng ký, phản hồi form | Hồ sơ cá nhân, ảnh được chọn tải lên | Người dùng gửi dữ liệu qua client gọi API |
| **Quan sát từ tương tác** | Trang xem, click, IP, cookie ID | Thời điểm mở app, sự kiện màn hình, ID phiên | Request timestamp, client metadata, rate-limit signals |
| **Nhận từ bên khác** | Social login, đối tác đăng ký | Dịch vụ thanh toán, thiết bị hoặc ứng dụng liên kết | Webhook đối tác, server-to-server ingest |
| **Dẫn xuất/suy luận** | Nhóm nội dung quan tâm từ lượt xem | Dự đoán nhu cầu từ hành vi | Điểm rủi ro, thuộc tính hợp nhất từ nhiều API |

**Nguồn dữ liệu** ảnh hưởng cách mô tả xử lý, đối chiếu mục đích, kiểm tra độ chính xác và thực hiện quyền. Một trường không phải do người dùng trực tiếp nhập vẫn có thể là dữ liệu cá nhân nếu có thể liên hệ đến một người theo điều kiện áp dụng.

### 2.2. “Thu thập” khác “được phép sử dụng”

Một nền tảng có thể cần email để phục vụ đăng nhập. Việc email đã nằm trong database **không tự cấp quyền** đưa nó vào đối tượng quảng cáo, bán danh sách hay dùng làm khóa liên kết với mọi dữ liệu từ SDK.

Một luồng thu thập có thể đúng cho mục đích A nhưng không đáp ứng điều kiện cho mục đích B. Cần theo dõi **mục đích ở thời điểm thu** và đánh giá độc lập khi dùng tiếp.

### 2.3. Phân biệt dữ liệu cá nhân và dữ liệu thực sự ẩn danh

Bỏ họ tên khỏi một sự kiện không nhất thiết làm nó ẩn danh nếu còn mã thiết bị ổn định, tài khoản, địa chỉ IP, chuỗi hành vi độc nhất hoặc dữ liệu nối được với một hệ thống khác. **Bút danh hóa** có thể làm giảm rủi ro nhưng không đồng nghĩa dữ liệu không còn liên quan đến cá nhân.

## 3. Ba kênh thu thập và những điểm dễ bỏ sót

| Kênh | Điểm thu chủ động | Điểm thu tự động/gián tiếp | Rủi ro dễ gặp |
| --- | --- | --- | --- |
| **Web** | Form, tải file, tìm kiếm, tài khoản | Cookie, local storage, script bên ngoài, pixel, server access log | Theo dõi trước điều kiện xử lý, PII trong URL, script gửi thừa |
| **Mobile** | Nhập hồ sơ, chọn ảnh, gửi phản hồi | Device ID, push token, crash report, cảm biến, vị trí, SDK, offline queue | Permission quá rộng, thu nền, SDK khó quan sát |
| **API** | Request body tạo tài khoản/đơn | Header, log, tracing, webhook, queue, event ingestion | Mass assignment, log nguyên payload, gửi lại dữ liệu sai mục đích |

Một sản phẩm thường có **cả ba**: web/mobile gửi request đến API, API ghi database, phát sự kiện vào queue rồi ETL đưa dữ liệu sang warehouse và đối tác. Đánh giá từng kênh độc lập nhưng **phải nối lại thành sơ đồ đầu-cuối**.

### 3.1. Minh họa luồng dữ liệu

```mermaid
flowchart TD
    A["Cá nhân"] --> W["Web browser: form, cookie, script"]
    A --> M["Ứng dụng mobile: form, SDK, cảm biến"]
    W --> API["API / backend"]
    M --> API
    W --> T["Third-party web script / pixel"]
    M --> S["Third-party mobile SDK"]
    API --> DB["Database nghiệp vụ"]
    API --> LOG["Log / tracing / crash monitoring"]
    API --> Q["Queue / webhook"]
    Q --> WH["Warehouse / analytics / AI"]
    Q --> V["Đối tác bên ngoài"]
    P["Mục đích + điều kiện xử lý + quyền cá nhân"] -.-> W
    P -.-> M
    P -.-> API
    P -.-> Q
```

Các mũi tên biểu diễn **đường dữ liệu cần kiểm kê** chứ không ngụ ý chúng đều được phép. Điểm thu ở client, backend và vendor có thể cần **kiểm soát khác nhau**.

## 4. Khung đánh giá trước khi bật một điểm thu

Trước khi thêm một trường web form, SDK mobile hay endpoint API, trả lời tối thiểu:

1. **Mục đích:** Kết quả cụ thể nào cần dữ liệu? Có phải mục đích mới không?
2. **Tính cần thiết:** Có thể không thu, thu ít trường, dùng dữ liệu tổng hợp hoặc thu lúc thật sự cần không?
3. **Chủ thể:** Dữ liệu của người nào, có trẻ em hoặc nhóm dễ bị tổn thương không?
4. **Loại dữ liệu:** Định danh, sự kiện, vị trí, nội dung tự do, thiết bị, dữ liệu nhạy cảm, suy luận?
5. **Nguồn:** Người tự nhập, hệ điều hành cấp, quan sát thụ động, SDK hoặc đối tác?
6. **Điều kiện:** Cơ sở/điều kiện pháp lý, thông báo, consent/lựa chọn hoặc điều kiện bổ sung khi áp dụng?
7. **Bên nhận:** Ai sẽ nhận, lưu, truy cập, xử lý tiếp hoặc chia sẻ cho subprocessor?
8. **Vòng đời:** Thu lúc nào, giữ bao lâu, xóa/giảm định danh ra sao, bản sao ở đâu?
9. **Quyền:** Có tìm/sửa/xóa/hạn chế/phản đối hoặc rút lựa chọn trong phạm vi áp dụng được không?
10. **Chứng cứ:** Cách kiểm tra luồng thực tế và ghi nhận quyết định mà không thu thừa?

Nếu chưa xác định được mục đích hoặc người chịu trách nhiệm, **không nên thu “dự phòng”** để rồi xác định sau.

## 5. Thu thập chủ động qua biểu mẫu web

### 5.1. Form là điểm thiết kế quyền riêng tư

Một form đăng ký có thể chỉ cần:
- Thông tin liên hệ hoặc định danh tài khoản thực sự cần.
- Thông tin xác thực được thiết kế an toàn.
- Một vài trường phục vụ chức năng mà người dùng đã chọn.

Không nên mặc định hỏi **ngày sinh, địa chỉ nhà, vị trí chính xác, nghề nghiệp, số giấy tờ và sở thích tiếp thị** nếu chưa chỉ ra nhu cầu và điều kiện.

### 5.2. Phân biệt trường bắt buộc với tùy chọn

| Trường | Mục đích minh họa | Quyết định thiết kế |
| --- | --- | --- |
| Email tài khoản | Đăng nhập/khôi phục tài khoản | Chỉ yêu cầu khi mô hình đăng nhập thật sự cần |
| Tên hiển thị | Hiển thị cho người dùng | Có thể cho bí danh hoặc tùy chọn |
| Ngày sinh đầy đủ | Cá nhân hóa không được xác định | Không thu chỉ để “có sau này dùng” |
| Số điện thoại | Nhắc lịch bằng SMS | Thu khi người dùng bật tính năng liên quan |
| Địa chỉ giao hàng | Giao vật phẩm | Thu khi tạo đơn cần giao, không bắt ở đăng ký |
| Thông tin sức khỏe | Tư vấn chuyên biệt | Đánh giá điều kiện riêng, giới hạn quyền và độ chi tiết |

Tối thiểu hóa không chỉ giảm số trường: còn là giảm **mức chi tiết, tần suất, thời điểm và số bên nhận**.

### 5.3. Progressive profiling và just-in-time collection

**Thu đúng thời điểm** nghĩa là chỉ hỏi dữ liệu khi chức năng thực sự cần. Ví dụ người học không cần cung cấp số điện thoại khi tạo tài khoản; chỉ khi bật nhắc lịch SMS mới hiện form thích hợp.

Điều này giúp tránh **kho dữ liệu chờ dùng** và giảm số bản ghi phát sinh từ người không bao giờ dùng tính năng.

### 5.4. Nội dung tự do và file đính kèm

Các trường “Mô tả vấn đề”, “Ghi chú”, “Tải tài liệu” dễ chứa dữ liệu ngoài dự kiến: bệnh án, giấy tờ, thông tin người thân, tài liệu công ty hoặc dữ liệu của người thứ ba.

Cần:
- Gợi ý **không gửi nội dung nhạy cảm không cần thiết**.
- Giới hạn loại file, kích thước, mục đích và thời hạn.
- Cấu hình scanner/bảo vệ file và quyền truy cập.
- Không chuyển nguyên file cho analytics/AI chỉ vì form khác dùng chung pipeline.
- Kiểm tra cách xử lý và xóa file khi yêu cầu được giải quyết.

### 5.5. Validation không thay cho mục đích

Một input hợp lệ về định dạng vẫn có thể là **dữ liệu không cần thiết**. Ngược lại, dữ liệu cần thiết vẫn cần kiểm tra độ chính xác và tránh đầu vào bất ngờ.

## 6. Những dữ liệu browser gửi hoặc tạo mà người dùng không gõ

Khi một trang được tải, máy chủ và công cụ tích hợp có thể thấy:
- Địa chỉ IP hoặc metadata kết nối.
- User agent và một số thông tin trình duyệt/thiết bị.
- URL và tham số đường dẫn.
- Referrer theo chính sách trình duyệt và cấu hình.
- Thời điểm, tài nguyên truy cập và mã phản hồi.
- Cookie hoặc token được trình duyệt gửi theo phạm vi áp dụng.
- Dữ liệu do JavaScript tạo: click, cuộn, thời gian ở trang, trường nhìn thấy.
- Lỗi JavaScript, network logs và performance telemetry.

**Không phải mọi dữ liệu đều được gửi giống nhau ở mọi trình duyệt**. Một số giá trị phụ thuộc cấu hình, phiên bản và chính sách. Điều cần làm là **kiểm tra traffic thật trong điều kiện kiểm thử**, thay vì giả định máy chủ “chỉ nhận field form”.

### 6.1. Dữ liệu trong URL là rủi ro đặc biệt

Ví dụ thiết kế không nên dùng:

```http
GET /lookup?email=learner@example.test&health_note=private-note
```

Thông tin trong URL có thể rơi vào **browser history, server/proxy log, analytics, màn hình hoặc referrer tùy cấu hình**. Dùng HTTPS không loại bỏ rủi ro ở endpoint, log hay bản sao.

Với dữ liệu cần gửi, dùng **body của request phù hợp**, giới hạn trường, bảo vệ xử lý và **không log nguyên payload**. Body không tự an toàn: vẫn cần validation, phân quyền, retention và giới hạn bên nhận.

### 6.2. Browser autofill và dữ liệu không yêu cầu

Biểu mẫu có thể được browser hoặc công cụ mở rộng điền trước. Đừng suy rằng vì một field có giá trị thì tổ chức cần lưu field ấy. Phân biệt **giá trị đã xuất hiện ở giao diện** với **trường đã được phê duyệt thu**; backend nên chỉ nhận đúng schema.

## 7. Cookies, local storage và kỹ thuật lưu ở client

### 7.1. Những cơ chế cần phân biệt

| Cơ chế | Mô tả ngắn | Câu hỏi privacy |
| --- | --- | --- |
| **Cookie** | Giá trị nhỏ trình duyệt có thể gửi tới domain theo điều kiện | Dùng để phiên đăng nhập hay theo dõi? Bên nào đọc? Hết hạn khi nào? |
| **Local storage** | Dữ liệu lưu phía trình duyệt, thường không tự gửi trong mỗi HTTP request | Có chứa ID/token hoặc dữ liệu nhạy cảm? Script nào đọc được? |
| **Session storage** | Lưu trong phạm vi phiên/tab theo hành vi trình duyệt | Có tồn tại lâu hơn nhu cầu, có bị copy sang bên nhận không? |
| **IndexedDB** | Kho dữ liệu cấu trúc trên client | Có cache hồ sơ nhạy cảm và cách dọn khi đăng xuất không? |
| **Service worker/cache** | Phục vụ nội dung và khả năng offline | Có giữ phản hồi có dữ liệu cá nhân hoặc đưa lại sau đổi tài khoản không? |

Một giá trị lưu **chỉ ở client** vẫn cần xem khi nó có liên quan đến cá nhân và ảnh hưởng tới việc sử dụng/tiết lộ dữ liệu; không đồng nghĩa “không thu” chỉ vì chưa về server.

### 7.2. Mục đích không nằm ở tên công nghệ

Không thể kết luận mọi cookie là theo dõi quảng cáo hoặc mọi local storage đều vô hại. Cần xét **thao tác thật, bên đọc, dữ liệu liên kết và điều kiện xử lý theo pháp luật áp dụng**.

Ví dụ cookie giữ phiên đăng nhập có thể phục vụ mục đích khác với cookie tạo hồ sơ truy cập chéo nhiều website.

### 7.3. Vấn đề bên thứ ba

Script analytics/advertising có thể chạy trên trang của tổ chức và gửi dữ liệu trực tiếp tới một bên nhận. Khi đó backend của tổ chức **không phải luôn là nơi nhận dữ liệu đầu tiên**. Kiểm kê phải xem **network request phát ra từ browser**, domain đích và loại dữ liệu trong từng sự kiện.

## 8. Web analytics, pixels và trình quản lý tag

### 8.1. Từ một sự kiện click đến hồ sơ hành vi

Một lệnh ghi nhận “người dùng xem bài học” có thể chứa thêm:
- Mã tài khoản hoặc cookie ID.
- Thời điểm, URL đầy đủ, tên bài.
- Chiến dịch nguồn truy cập.
- IP hoặc device metadata.
- Sự kiện liên tiếp giúp nhận diện hành vi.
- Giá trị custom properties do lập trình viên thêm.

Các thuộc tính này có thể cho phép **liên kết chuỗi hoạt động của một người**, kể cả khi tên thật không được gửi.

### 8.2. Quản lý tag không miễn trách nhiệm cho tích hợp bên ngoài

Tag manager giúp bật/tắt script nhưng cũng có thể cho nhóm marketing thêm vendor nhanh mà không qua đánh giá privacy. Cần:
1. Danh mục script, owner, mục đích và bên nhận.
2. Quy trình phê duyệt tag mới và thay đổi cấu hình.
3. Điều kiện khởi tạo tương ứng với hoạt động xử lý.
4. Payload allowlist và giám sát khi có event mới.
5. Kiểm tra khi người dùng chưa lựa chọn, từ chối hoặc thay đổi lựa chọn.
6. Kiểm tra mobile webview, trang lỗi và trang đăng nhập đặc biệt.

### 8.3. Không gửi dữ liệu nhạy cảm qua tên sự kiện

Ví dụ event `completed_course_X` có thể ít xâm lấn hơn một event chứa **tên bệnh, kết quả tư vấn hoặc thông tin người thân** trong `event_name` hay URL.

Ngay cả mã `course_ref` cũng có thể trở nên nhạy cảm nếu mã thể hiện loại chương trình sức khỏe hoặc hoàn cảnh cá nhân. Hãy xét **khả năng suy luận**, không chỉ định dạng trường.

## 9. Ví dụ event analytics được giảm dữ liệu

Một ứng dụng học tập muốn đo mức hoàn tất bài để cải thiện độ khó. Thay vì gửi nguyên hồ sơ, có thể thiết kế sự kiện rõ mục đích:

```json
{
  "event_name": "lesson_completed",
  "event_version": 2,
  "purpose_id": "OPTIONAL_LEARNING_ANALYTICS",
  "lesson_ref": "LESSON-042",
  "course_ref": "COURSE-07",
  "occurred_at": "2026-11-30T03:15:00Z"
}
```

Đây là **payload minh họa**, không khẳng định mặc nhiên không có dữ liệu cá nhân. Một sự kiện có thể liên kết đến tài khoản tại hệ thống thu; IP, token hoặc request metadata vẫn có thể phát sinh. `purpose_id` trong payload chỉ là **metadata**, không chứng minh điều kiện xử lý đã được đáp ứng.

### 9.1. Những gì nên tránh

- Gửi toàn bộ `user_profile` với mỗi event.
- Gửi text của câu trả lời học viên nếu chỉ cần số lượng hoàn thành.
- Tự động thêm email, số điện thoại, vị trí hoặc mã thiết bị bền vững.
- Dùng event analytics như cơ chế thu dữ liệu “để dành” cho một AI chưa xác định.
- Bật tất cả loại event theo cấu hình SDK mặc định mà không kiểm tra.

### 9.2. Tổng hợp tại nguồn khi phù hợp

Nếu mục đích chỉ cần biết **mỗi khóa có bao nhiêu lượt hoàn thành**, cân nhắc tính tại nguồn rồi gửi tổng số theo ngưỡng phù hợp. Tuy nhiên, bước tính có thể vẫn xử lý dữ liệu cá nhân, và **nhóm quá nhỏ** có thể khiến kết quả suy ra một người cụ thể.

## 10. Thiết kế mã web không gửi event trước điều kiện áp dụng

Ví dụ JavaScript sau thể hiện **cổng kiểm soát sự kiện phụ trợ**. Nó chỉ là mô hình; việc một hoạt động có cần consent hay dựa vào điều kiện khác phải được xác định trước bằng đánh giá pháp lý và sản phẩm.

```javascript
const analyticsEvents = new Set([
  "lesson_completed",
  "learning_dashboard_opened"
]);

function canSendOptionalAnalytics(context) {
  // context phải đến từ trạng thái đã được hệ thống quản trị;
  // không tự coi một cờ phía client là bằng chứng pháp lý duy nhất.
  return context.purpose === "OPTIONAL_LEARNING_ANALYTICS" &&
    context.processingConditionsSatisfied === true &&
    context.choiceState === "granted" &&
    context.restrictionApplies !== true;
}

function trackOptionalEvent(name, fields, context, send) {
  if (!analyticsEvents.has(name)) return false;
  if (!canSendOptionalAnalytics(context)) return false;

  // Lập payload mới từ allowlist, không spread toàn bộ fields/user.
  const payload = {
    event_name: name,
    event_version: 2,
    purpose_id: "OPTIONAL_LEARNING_ANALYTICS"
  };
  if (typeof fields.course_ref === "string") {
    payload.course_ref = fields.course_ref;
  }
  if (typeof fields.lesson_ref === "string") {
    payload.lesson_ref = fields.lesson_ref;
  }
  send(payload);
  return true;
}
```

**Giới hạn quan trọng:**
- Với tích hợp có SDK gửi dữ liệu **ngay khi import hoặc khởi tạo**, gọi hàm `trackOptionalEvent` sau khi SDK đã chạy là quá muộn. Phải kiểm soát **thời điểm load/init**.
- Frontend có thể bị sửa hoặc không đáng tin; backend và hệ thống downstream cần kiểm tra điều kiện liên quan khi thực thi.
- Không dùng cờ `choiceState=granted` để thay thế việc xác định **căn cứ/điều kiện pháp luật**.
- Nếu mục đích không dựa trên consent, **không ép dùng logic này như quy tắc toàn cầu**; thay bằng chính sách tương ứng đã được phê duyệt.
- Không nên log nguyên tham số `fields` khi gửi bị từ chối.

## 11. Thu thập qua ứng dụng mobile: những khác biệt quan trọng

Mobile có thể thu dữ liệu từ:
- Form người dùng nhập.
- Camera, microphone, gallery/ảnh, danh bạ, vị trí, Bluetooth hoặc cảm biến.
- Device information, app instance ID, push token, sự kiện sử dụng.
- SDK quảng cáo, analytics, crash reporting hoặc attribution.
- Nền tảng hệ điều hành, nhà cung cấp push notification hoặc kho ứng dụng.
- Cache, local database và offline queue trước khi đồng bộ.
- Deep link, webview, liên kết từ ứng dụng khác.

Cùng một mục đích nghiệp vụ trên mobile có thể tạo **nhiều đường dữ liệu và bên nhận hơn** trên web.

### 11.1. Permission của hệ điều hành khác điều kiện privacy

Một hộp thoại “Cho phép truy cập vị trí” có thể là **cơ chế cấp quyền kỹ thuật**. Nó không tự chứng minh cá nhân đã được thông báo đầy đủ về mọi mục đích, bên nhận, retention, điều kiện xử lý hoặc quyền theo pháp luật áp dụng.

Tương tự, người dùng nhấn “Allow camera” để chụp ảnh hồ sơ **không tự cho phép** ứng dụng quét toàn bộ gallery, dùng ảnh để huấn luyện mô hình hoặc gửi cho mọi vendor.

### 11.2. Thu theo hành động cụ thể

Đối với tính năng xác định địa điểm, ưu tiên:
- Hỏi vị trí khi người dùng **thực sự chọn chức năng cần vị trí**.
- Chọn mức độ chính xác cần thiết; nhiều chức năng chỉ cần **khu vực thô**.
- Có phương án nhập địa điểm thủ công nếu phù hợp.
- Không duy trì tracking nền chỉ vì tính năng một lần cần tọa độ.
- Không giữ lịch sử vị trí đầy đủ nếu chỉ cần câu trả lời tại thời điểm đó.

Không có một cách xin permission giống nhau cho mọi nền tảng và phiên bản OS; đội kỹ thuật cần kiểm tra API/điều kiện thực tế.

## 12. Mobile permissions và nguyên tắc “đúng lúc, đúng mức”

| Khả năng thiết bị | Nhu cầu hợp lý có thể có | Rủi ro nếu thu quá mức |
| --- | --- | --- |
| Camera | Chụp ảnh tài liệu người dùng chọn | Lưu ảnh không cần, truy cập rộng, metadata ngoài dự kiến |
| Microphone | Thu âm khi người dùng bấm ghi | Ghi âm nền, giữ file dài hơn mục đích |
| Vị trí | Gợi ý địa điểm gần nhất | Theo dõi liên tục, suy luận nhà/địa điểm nhạy cảm |
| Danh bạ | Chọn người nhận cụ thể nếu thực sự cần | Đưa cả danh bạ người thứ ba lên server |
| Thư viện ảnh | Chọn một file để tải lên | Lấy toàn bộ media hoặc metadata không cần |
| Bluetooth/nearby | Kết nối thiết bị cho tính năng đã chọn | Theo dõi thiết bị xung quanh |
| Push notification | Gửi thông báo chức năng | Token liên kết định danh hoặc dùng để quảng cáo ngoài phạm vi |
| Motion/sensors | Đo chức năng chuyên biệt | Suy luận thói quen hoặc dữ liệu sức khỏe |

### 12.1. Dữ liệu của người thứ ba trên thiết bị

Danh bạ, ảnh nhóm và tin nhắn có thể chứa dữ liệu của người **không dùng ứng dụng**. Khi người dùng cấp quyền truy cập thiết bị, không tự suy ra họ có thẩm quyền cho mọi mục đích xử lý dữ liệu của người khác.

Nếu chỉ cần chọn một liên hệ, thiết kế nên cân nhắc **bộ chọn của hệ điều hành hoặc cơ chế chọn mục tiêu** để tránh sao chép toàn bộ danh bạ.

### 12.2. Từ chối permission không nên chặn vô lý mọi chức năng

Nếu tính năng không thực sự cần GPS, ứng dụng có thể cung cấp cách nhập địa chỉ thủ công hoặc hiển thị nội dung chung. **Privacy by Default** không nên biến một quyền phụ trợ thành điều kiện bắt buộc cho hoạt động không liên quan.

## 13. Mã định danh mobile và suy luận danh tính

### 13.1. Các loại ID khác nhau

Trên thiết bị có thể có:
- Mã tài khoản nội bộ.
- Mã phiên sử dụng.
- Mã cài đặt ứng dụng.
- Push token.
- Advertising identifier khi có và trong điều kiện nền tảng cho phép.
- Mã thiết bị hoặc thông tin cấu hình.
- Mã từ SDK attribution hoặc chống gian lận.

Không mặc định các mã này **vĩnh viễn, duy nhất trên mọi hệ điều hành hoặc sẵn có cho tất cả ứng dụng**. Cần nghiên cứu và kiểm thử hành vi nền tảng tương ứng.

### 13.2. ID bút danh vẫn có thể là dữ liệu cá nhân

Một mã ngẫu nhiên ổn định có thể cho phép ghép các tương tác trong nhiều ngày. Nếu tổ chức hoặc vendor có thể liên kết về một người, rủi ro nhận diện và profiling vẫn tồn tại.

### 13.3. Rotation và hạn giữ

Nếu mục đích chỉ cần phiên lỗi kỹ thuật, cân nhắc ID theo phiên hoặc thời hạn ngắn thay cho ID ổn định vô hạn. Cần kiểm tra mục tiêu thực tế: một ID được thay đổi liên tục có thể không phù hợp cho ngăn gian lận, nhưng ID cố định toàn bộ vòng đời thiết bị cũng không mặc nhiên cần cho analytics.

### 13.4. Push token không phải địa chỉ “vô hại”

Push token có thể liên kết một cài đặt ứng dụng hoặc thiết bị. Phải bảo vệ, thu hồi khi phù hợp và không tùy tiện dùng token làm mã tracking chung cho marketing hoặc chia sẻ rộng.

## 14. SDK mobile và nguy cơ thu thập ngoài dự kiến

### 14.1. SDK tự động phát sinh dữ liệu

Một SDK có thể tự thu:
- App launch, screen view, installation/referral.
- Crash report và stack trace.
- Thông tin thiết bị, bản OS, ngôn ngữ.
- Metadata mạng và địa chỉ IP.
- Event hoặc custom properties do app gửi.
- Dữ liệu cần để khôi phục phiên hoặc đồng bộ trạng thái.

Một số SDK còn có **bên nhận tiếp theo**, cấu hình logging, hỗ trợ từ xa và mục đích dùng dữ liệu riêng.

### 14.2. Quy trình kiểm kê SDK

1. Xác định **tên, phiên bản, owner, mục đích**.
2. Liệt kê **dữ liệu và metadata** SDK thu/nhận; đánh giá cả mặc định.
3. Kiểm tra **thời điểm init**, trạng thái offline và trước khi người dùng chọn.
4. Quan sát endpoint và payload thực tế trong môi trường kiểm thử.
5. Xác định **bên nhận, nơi xử lý, subprocessor, retention và quyền sử dụng lại**.
6. Xem lựa chọn, thông báo và điều kiện xử lý tương ứng.
7. Tắt những loại event/trường không cần; giới hạn logging.
8. Kiểm thử khi người dùng **từ chối, rút lựa chọn, đổi tài khoản hoặc đăng xuất**.
9. Kiểm soát thay đổi phiên bản SDK, schema và thư viện phụ thuộc.

### 14.3. SDK được nhúng trong app không đồng nghĩa là “bên thứ nhất”

Người dùng chỉ thấy tên ứng dụng nhưng dữ liệu có thể được gửi trực tiếp tới công ty khác. Tên domain, mã SDK và thực thể nhận dữ liệu cần được xem theo vai trò thực tế, không chỉ theo thương hiệu hiển thị.

## 15. Mobile background collection và offline sync

### 15.1. Offline không có nghĩa không thu

Một ứng dụng có thể ghi dữ liệu vào local database hoặc queue khi không có mạng rồi **gửi hàng loạt lúc kết nối lại**. Cần xác định:
- Loại dữ liệu nào được lưu cục bộ.
- Có thực sự cần thiết khi offline không?
- Được bảo vệ/giới hạn truy cập thế nào?
- Hết hạn lúc nào và dọn khi logout/uninstall theo khả năng thực tế ra sao?
- Khi gửi lại, điều kiện xử lý có còn hiệu lực không?
- Dữ liệu có bị nhân đôi hoặc gửi tới endpoint cũ không?

### 15.2. Tác động của thay đổi consent khi đang offline

Ví dụ người dùng tắt analytics khi offline, nhưng queue còn 50 event analytics đã ghi. Không được mặc định gửi toàn bộ queue khi có mạng chỉ vì **event đã tồn tại trước lựa chọn mới**.

Cần xác định điều kiện pháp lý và thiết kế xử lý phù hợp: có thể phải **ngừng gửi, lọc hoặc xóa queue thuộc mục đích đã bị rút**. Không tự đồng bộ bằng trạng thái stale.

### 15.3. Background location cần đánh giá nghiêm ngặt

Thu vị trí liên tục có thể tạo lịch sử di chuyển và suy luận nhà ở, bệnh viện hoặc thói quen. Phải xem **tính cần thiết, mức chính xác, tần suất, thời gian, minh bạch, quyền/lựa chọn và phương án ít xâm lấn hơn**. Một permission một lần không đồng nghĩa được theo dõi vô hạn.

### 15.4. Đăng xuất hoặc đổi người dùng

Một thiết bị dùng chung có thể giữ cache bài học, ảnh hoặc lịch sử từ tài khoản trước. Thu thập và lưu cục bộ cần đi kèm **phân vùng tài khoản, xóa cache phù hợp và kiểm tra không trộn dữ liệu** khi người khác đăng nhập.

## 16. Ví dụ luồng mobile thu đúng thời điểm

Pseudocode kiểu Kotlin dưới đây nhấn mạnh tách **hành động của người dùng**, **quyền thiết bị** và **điều kiện xử lý**. Không phải mã tích hợp Android hoàn chỉnh.

```kotlin
suspend fun getNearbyStudyLocations(
    userRequestedFeature: Boolean,
    devicePermissionGranted: Boolean,
    purposeConditionsSatisfied: Boolean,
    locationProvider: suspend () -> ApproximateLocation?,
    sendLookup: suspend (ApproximateLocation) -> Unit
): Boolean {
    if (!userRequestedFeature) return false
    if (!devicePermissionGranted) return false
    if (!purposeConditionsSatisfied) return false

    val approximate = locationProvider() ?: return false
    sendLookup(approximate)
    return true
}
```

Điều cần hiểu:
- Chỉ chạy khi người dùng **chủ động chọn tính năng**.
- Quyền hệ điều hành là **một điều kiện kỹ thuật**, không thay thẩm định pháp lý.
- Ưu tiên **dữ liệu vị trí gần đúng** nếu đủ mục đích.
- Không tự ghi lịch sử vị trí hoặc thêm vào pipeline analytics.
- Hàm `sendLookup` ở hệ thống thật cần endpoint, auth, payload tối thiểu, retention và bên nhận được quản trị.
- Nếu người dùng từ chối vị trí, có thể cung cấp tùy chọn **nhập địa điểm thủ công**.

## 17. API là một điểm thu độc lập

API không chỉ là đường truyền nối form web/mobile với database. Một endpoint có thể:
- Nhận nội dung do client gửi.
- Ghi request metadata và log tự động.
- Gọi hệ thống xác thực hoặc chống gian lận.
- Phát event sang message broker.
- Sao chép dữ liệu vào data lake/warehouse.
- Chuyển thông tin tới hệ thống đối tác.
- Nhận dữ liệu của **người không trực tiếp dùng client** từ bên thứ ba.
- Sinh dữ liệu dẫn xuất để chấm điểm hoặc ra quyết định.

API đã xác thực thành công **không chứng minh** dữ liệu thu phù hợp mục đích, người gửi có thẩm quyền cung cấp dữ liệu của người khác hay bên nhận được phép dùng cho mọi hoạt động.

### 17.1. Ba kiểu luồng API

| Kiểu | Ví dụ | Điều cần quản trị |
| --- | --- | --- |
| **Client → backend** | Web/mobile gửi form đăng ký | Input allowlist, mục đích, quyền truy cập, không log thừa |
| **Server → server** | Hệ thống bán hàng gửi dữ liệu giao dịch | Vai trò hai bên, schema, hợp đồng/điều kiện và nơi nhận |
| **Webhook/event ingest** | Đối tác gửi cập nhật trạng thái | Nguồn và chữ ký, loại dữ liệu, idempotency, quyền/lựa chọn |

### 17.2. API có thể thu cả dữ liệu không yêu cầu

Client đôi khi gửi một object quá lớn như `userProfile`, toàn bộ address book hoặc danh sách event lỗi. Backend cần **không lưu hoặc chuyển dữ liệu thừa**; tốt hơn nữa, hợp đồng API phải ngăn client gửi từ đầu.

## 18. Thiết kế hợp đồng API tối thiểu

### 18.1. Dữ liệu theo mục đích, không theo cấu trúc bảng gốc

Một endpoint tạo nhắc lịch học có thể chỉ cần:

```json
{
  "course_ref": "COURSE-12",
  "reminder_time": "2026-12-03T02:00:00Z",
  "delivery_channel": "in_app"
}
```

Không nên nhận cả:
- Email/số điện thoại nếu kênh `in_app` không cần.
- Địa chỉ nhà, ngày sinh, điểm số hoặc ghi chú sức khỏe.
- Toàn bộ `user_profile` để “phòng khi cần”.
- Trường `purpose=ANY` do client tự khai để bypass policy.
- `user_id` mà không kiểm tra sự liên hệ với actor đã xác thực.

### 18.2. Trường dữ liệu không phải chỉ cần đúng kiểu

API contract nên định nghĩa:
- Trường **được phép**, bắt buộc và tùy chọn.
- Định dạng, độ dài, giới hạn số lượng.
- Quan hệ với người gọi, loại dữ liệu người thứ ba.
- Mục đích của endpoint và cách downstream dùng.
- Thời hạn hoặc tiêu chí lưu.
- Quy tắc logging và lỗi.
- Phiên bản schema và tác động của thay đổi.

### 18.3. Unknown fields nên được xử lý an toàn

Trong nhiều tình huống, **từ chối trường ngoài schema** giúp phát hiện client gửi thừa và giảm mass assignment. Đừng nhận mọi khóa bằng cách rải `...req.body` vào entity/database.

Tuy nhiên, **từ chối ở backend không làm các bytes chưa từng được gửi**: dữ liệu vẫn có thể tới reverse proxy, log hoặc WAF trước khi bị từ chối. Cần giảm dữ liệu từ **thiết kế client** và kiểm soát log ở điểm ingress.

## 19. Ví dụ API validation và schema allowlist

Đây là ví dụ Node.js/JavaScript rút gọn cho một endpoint mà actor đã được xác thực ở middleware đáng tin. Nó minh họa **không nhận thêm trường và không lưu payload ngoài mục đích**.

```javascript
const allowedReminderKeys = new Set([
  "course_ref",
  "reminder_time",
  "delivery_channel"
]);

function validateReminderRequest(input) {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return { ok: false, reason: "INVALID_BODY" };
  }

  const keys = Object.keys(input);
  if (keys.some((key) => !allowedReminderKeys.has(key))) {
    return { ok: false, reason: "UNEXPECTED_FIELD" };
  }

  if (typeof input.course_ref !== "string" ||
      input.course_ref.length > 80 ||
      typeof input.reminder_time !== "string" ||
      input.reminder_time.length > 40 ||
      !["in_app", "email"].includes(input.delivery_channel)) {
    return { ok: false, reason: "INVALID_FIELD" };
  }

  return {
    ok: true,
    value: {
      course_ref: input.course_ref,
      reminder_time: input.reminder_time,
      delivery_channel: input.delivery_channel
    }
  };
}

function handleCreateReminder({ actor, body, allowedCourses }) {
  if (!actor?.authenticated) {
    return { status: 401, error: "UNAUTHORIZED" };
  }
  const parsed = validateReminderRequest(body);
  if (!parsed.ok) return { status: 400, error: parsed.reason };

  if (!allowedCourses.has(parsed.value.course_ref)) {
    return { status: 403, error: "COURSE_OUT_OF_SCOPE" };
  }
  // Cần thêm các điều kiện mục đích, lựa chọn, retention và
  // quyền thực thi trước khi ghi hoặc gửi một reminder thật.
  return { status: 202, reminder: parsed.value };
}
```

### 19.1. Những kiểm soát còn thiếu trong ví dụ

- Xác thực mạnh và phân quyền với tài khoản/khóa học.
- Xác minh timestamp và các giá trị nội dung đúng nghiệp vụ.
- Chống spam/rate-limit, replay và giới hạn số request.
- Kiểm tra điều kiện xử lý theo **mục đích thực tế**.
- Giới hạn retention, log và bên nhận.
- Phân biệt tín hiệu dịch vụ cốt lõi với phân tích hoặc tiếp thị tùy chọn.
- Kiểm tra đồng bộ trạng thái mới nếu request sinh tác vụ bất đồng bộ.
- Bảo vệ chống đầu vào độc hại và lỗi không tiết lộ thông tin người khác.

**Mã minh họa không phải giải pháp pháp lý hoặc production-ready.** Hợp đồng dữ liệu phải được xác lập trước khi vận hành.

## 20. API gateway, reverse proxy và log có thể tự thu dữ liệu

Một request có thể đi qua:
1. CDN hoặc edge gateway.
2. WAF/reverse proxy.
3. API gateway.
4. Middleware xác thực.
5. Application server.
6. Service mesh, tracing và error monitoring.
7. Database, queue, event/warehouse.

Mỗi lớp có thể ghi:
- URL, header, IP, timestamp.
- Client/device metadata.
- Request ID, actor ID hoặc session ID.
- Body/response nếu bật debug.
- Stack trace, exception và custom context.
- Mã định danh/giá trị tự do được đưa vào log.

### 20.1. Không log mọi thứ để “dễ debug”

Không ghi nguyên **Authorization header, session cookie, mật khẩu, OTP, access token, số giấy tờ, file, nội dung chat hoặc thông tin sức khỏe** vào log chỉ vì lỗi xảy ra.

Có thể ghi:
- Mã tương quan không tự tiết lộ danh tính.
- Loại endpoint và loại lỗi.
- Kích thước request, mã phản hồi.
- Mã mục đích hoặc version schema.
- Thông tin tối thiểu để điều tra có phân quyền.

### 20.2. Redaction phải hoạt động trước khi log được xuất

Nếu dữ liệu nhạy cảm đã được gửi tới một dịch vụ logging bên ngoài, việc xóa nó khỏi dashboard sau đó **không tự bảo đảm** các bản sao, retention hoặc quyền truy cập trước đó đã được xử lý.

Nên **loại/trích xuất tối thiểu ở nguồn** và kiểm thử với dữ liệu giả chứa các mẫu nhạy cảm để phát hiện lộ qua log.

### 20.3. Thông báo lỗi không nên tiết lộ dữ liệu

Không trả trong API error một bản ghi đầy đủ chứa email hoặc nội dung hồ sơ của người khác. Với lỗi validation, phản hồi loại trường bị sai hoặc mã lỗi, không lặp lại toàn bộ giá trị nhạy cảm người dùng gửi.

## 21. Webhook, message queue và đồng bộ bên thứ ba

### 21.1. Webhook là kênh thu dữ liệu

Một đối tác có thể gửi sự kiện tự động:
- Thanh toán thành công.
- Cập nhật đăng ký học.
- Thay đổi trạng thái giao hàng.
- Phản hồi hỗ trợ khách hàng.
- Kết quả xác minh hoặc đánh giá rủi ro.

Cần đánh giá:
- Đối tác được phép gửi **loại dữ liệu nào**?
- Dữ liệu có liên quan người không sử dụng sản phẩm không?
- Mục đích nhận và retention là gì?
- Có idempotency, replay protection và kiểm tra nguồn không?
- Payload có được chuyển vào log, queue và warehouse không?
- Sự kiện nào cập nhật trạng thái quyền hay lựa chọn của cá nhân?

### 21.2. Kiểm tra chữ ký không đủ cho privacy

Chữ ký webhook/secret giúp xác minh nguồn và tính toàn vẹn, nhưng **không chứng minh dữ liệu bên gửi có quyền chia sẻ** hoặc bên nhận được phép dùng cho mọi mục đích. Cần thỏa thuận/đánh giá vai trò và loại dữ liệu, giới hạn payload, retention và thông báo khi phù hợp.

### 21.3. Queue có thể làm chậm hiệu lực thay đổi quyền

Một sự kiện có thể nằm trong hàng đợi lâu sau khi người dùng rút lựa chọn hoặc có yêu cầu hạn chế. Consumer không nên chỉ tin rằng “event được tạo khi còn quyền”; với thao tác phụ thuộc trạng thái hiện hành, cần kiểm tra lại điều kiện tại **điểm xử lý thích hợp**.

### 21.4. DLQ và retry không được thành kho dữ liệu vĩnh viễn

Dead-letter queue, retry log và debug dumps có thể lưu nguyên payload rất lâu. Cần định nghĩa thời hạn, phân quyền, che dữ liệu và cách xử lý những sự kiện không còn phù hợp để gửi lại.

## 22. Thu thập dữ liệu nhiều nguồn và hợp nhất định danh

### 22.1. Từ event rời rạc tới hồ sơ cá nhân

Một sản phẩm có thể nối:
- Cookie web.
- App instance ID.
- Email tài khoản.
- Push token.
- Lịch sử thanh toán từ API đối tác.
- Dữ liệu hành vi trên nhiều thiết bị.

Việc liên kết này **tạo thêm khả năng suy luận về một người**, ngay cả khi mỗi nguồn riêng lẻ chỉ có dữ liệu ít nhận diện.

### 22.2. Hợp nhất định danh là hoạt động cần mục đích

Không nên mặc định nối tất cả ID chỉ vì tiện analytics. Cần xác định:
- Kết quả nghiệp vụ cụ thể là gì.
- Có thể dùng dữ liệu tổng hợp hoặc ID theo phiên không.
- Phạm vi người/thiết bị và điều kiện kết hợp.
- Nguy cơ gán nhầm dữ liệu của hai người dùng chung thiết bị.
- Bên nhận có thực hiện liên kết giữa nhiều khách hàng không.
- Khi người dùng xóa tài khoản hoặc thay đổi lựa chọn, các liên kết được xử lý thế nào.

### 22.3. Tránh nhầm dữ liệu từ thiết bị dùng chung

Một máy tính ở thư viện hoặc điện thoại gia đình có thể có nhiều người dùng. Cookie hoặc app ID **không tự đồng nghĩa một người cụ thể**. Các kết luận suy luận, profiling và thao tác quyền cần tránh gán nhầm.

## 23. Mục đích thu thập và căn cứ/điều kiện xử lý

### 23.1. Mục đích phải có trước hoạt động thu

Ví dụ:
- `ACCOUNT_LOGIN`: thông tin xác thực cần cho đăng nhập.
- `LESSON_PROGRESS`: lưu trạng thái bài đã hoàn thành.
- `USER_REQUEST_SUPPORT`: tiếp nhận nội dung yêu cầu hỗ trợ.
- `OPTIONAL_LEARNING_ANALYTICS`: đo hiệu quả nội dung theo phạm vi đã đánh giá.
- `REMINDER_DELIVERY`: gửi nhắc khi người dùng chọn.
- `FRAUD_PREVENTION`: kiểm soát hành vi rủi ro trong phạm vi cần và hợp lệ.

**Một tên mục đích trong config không làm mục đích tự hợp pháp.** Cần đánh giá căn cứ/điều kiện xử lý, mức cần thiết, minh bạch và quyền của cá nhân theo chế độ pháp lý.

### 23.2. Không dùng “cải thiện trải nghiệm” làm mục đích vô hạn

Mục đích quá rộng khiến mọi sự kiện có thể được giữ và sử dụng lại. Hãy hỏi **cụ thể cải thiện yếu tố nào, đo bằng tín hiệu gì, có cần định danh không và dữ liệu sẽ bị xóa khi nào**.

### 23.3. Mục đích có thể giống tên nhưng khác hệ quả

Thu tiến độ học để **hiển thị bài chưa hoàn thành** khác thu tiến độ để **xếp hạng học viên, quảng cáo hoặc quyết định học bổng**. Cùng nguồn dữ liệu không đồng nghĩa cùng mục đích hoặc điều kiện xử lý.

## 24. Đồng ý, quyền lựa chọn và trạng thái theo từng mục đích

### 24.1. Consent không thay mọi căn cứ và điều kiện

Trong các trường hợp hoạt động dựa vào đồng ý, cần kiểm tra **đúng mục đích, nội dung, trạng thái và phạm vi**. Nhưng không nên coi mọi hoạt động thu dữ liệu đều có cùng điều kiện là một checkbox consent.

**Quyền cho phép camera/vị trí của OS**, **checkbox chấp nhận điều khoản dịch vụ** và **sự đồng ý xử lý theo luật** là những cơ chế có thể khác nhau. Phải xác định cái nào phục vụ nghĩa vụ nào.

### 24.2. Trạng thái cần đủ chi tiết

Thay vì `privacy_allowed=true` cho mọi hoạt động, có thể quản lý lựa chọn theo mục đích:

| Mục đích | Trạng thái giả lập | Ý nghĩa kỹ thuật |
| --- | --- | --- |
| `OPTIONAL_LEARNING_ANALYTICS` | refused | Không khởi tạo/gửi hoạt động phụ thuộc đồng ý chưa có |
| `SMS_REMINDER` | enabled | Người dùng đã bật tính năng; vẫn cần điều kiện xử lý tương ứng |
| `MARKETING_MESSAGES` | withdrawn | Dừng xử lý tiếp thị thuộc phạm vi đã rút theo điều kiện áp dụng |
| `ACCOUNT_LOGIN` | không mô hình hóa bằng consent marketing | Dùng chính sách xử lý riêng đã được đánh giá |

### 24.3. Không tự động gửi dữ liệu trước khi kiểm tra

Đối với hoạt động có điều kiện phải được đáp ứng trước khi thu, SDK hoặc script cần được **gating trước init**, không chỉ ngừng event sau khi dữ liệu đã gửi.

### 24.4. Ghi bằng chứng ở mức phù hợp

Có thể cần lưu:
- Mục đích.
- Phiên bản nội dung lựa chọn.
- Hành động cấp/từ chối/rút.
- Thời điểm và kênh.
- ID tham chiếu hoặc bằng chứng phù hợp.
- Việc đồng bộ tới các đích.

Không cần lưu toàn bộ IP, fingerprint và nội dung thiết bị **chỉ để làm bằng chứng** nếu không cần cho mục đích và nghĩa vụ cụ thể.

## 25. Kiến trúc Privacy by Design cho các điểm thu

### 25.1. Kiểm soát cần ở nhiều lớp

```mermaid
flowchart TD
    A["Ý tưởng tính năng và mục đích"] --> B["Đánh giá necessity / legal conditions / privacy"]
    B --> C["Data schema và purpose registry"]
    C --> D["Web form / Mobile feature / API contract"]
    D --> E{"Điều kiện thu đã đáp ứng?"}
    E -- "Không" --> F["Không thu / không khởi tạo SDK / phương án ít dữ liệu"]
    E -- "Có" --> G["Thu đúng trường và kiểm tra dữ liệu"]
    G --> H["Backend authorization + allowlist"]
    H --> I["Lưu/định tuyến đúng mục đích"]
    I --> J["Retention / rights / deletion / audit"]
    J --> K["Giám sát và kiểm thử drift"]
```

### 25.2. Tối thiểu hóa ở nguồn quan trọng nhất

Nếu dữ liệu không cần **không bao giờ rời thiết bị**, tổ chức tránh được nhiều bản sao, log, vendor và yêu cầu xóa phức tạp. Nếu chỉ xóa sau khi đã gửi cho hàng loạt hệ thống, rủi ro đã phát sinh.

### 25.3. Default privacy trên kênh mới

Khi một kênh web/mobile/API mới được thêm, không nên mặc định kế thừa tất cả event và tracking của kênh cũ. Mỗi kênh có **điểm thu tự động và điều kiện riêng** phải được kiểm tra.

### 25.4. Quyền có thể thay đổi theo thời gian

Một pipeline chỉ cần một quyết định permit tại thời điểm ghi dữ liệu chưa chắc đủ. Nếu dữ liệu sẽ còn được chuyển, phân tích hoặc gửi đi sau đó, cần thiết kế **kiểm tra trạng thái quyền và mục đích khi hành động tiếp theo xảy ra**.

## 26. Danh mục thu thập và hợp đồng dữ liệu có phiên bản

Một **collection inventory** cho mỗi điểm thu nên chứa:

| Metadata | Ví dụ | Mục đích |
| --- | --- | --- |
| `collection_point_id` | `WEB_SIGNUP_FORM` | Xác định nơi dữ liệu phát sinh |
| `channel` | web/mobile/api | Định tuyến kiểm thử đúng |
| `purpose_id` | `ACCOUNT_LOGIN` | Liên kết đánh giá mục đích |
| `data_fields` | email, account_ref | Giới hạn schema |
| `source_type` | direct/observed/third_party | Biết dữ liệu đến từ đâu |
| `condition_ref` | `ASSESSMENT-042` | Liên kết kết luận điều kiện xử lý |
| `recipient_refs` | app-db, auth-provider | Biết dữ liệu đi tới ai |
| `retention_ref` | `RETENTION-AUTH-v3` | Giới hạn vòng đời |
| `rights_support` | access, rectify, delete review | Xác định đường thực hiện quyền |
| `owner` | identity-team | Có người chịu trách nhiệm |
| `schema_version` | 2 | Kiểm soát thay đổi trường |
| `sdk_or_api_version` | release ref | Đối chiếu runtime với tài liệu |

### 26.1. Ví dụ YAML cho điểm thu

```yaml
collection_point_id: MOBILE_LESSON_REMINDER
channel: mobile
purpose_id: REMINDER_DELIVERY
owner: learner_experience_team
schema_version: 3
source_type: user_initiated
trigger: user_enables_in_app_reminders
data_fields:
  - course_ref
  - reminder_time
  - delivery_channel
excluded_fields:
  - date_of_birth
  - precise_location
  - health_notes
recipient_refs:
  - reminder_api
retention_ref: retention-reminders-approved
legal_assessment_ref: purpose-reminder-assessment
third_party_review: required_if_external_delivery_enabled
reassessment_triggers:
  - new_field
  - background_collection
  - new_sdk
  - new_recipient
  - new_processing_purpose
```

Đây là **cấu trúc học tập**, không phải bằng chứng hệ thống đã hợp lệ. `legal_assessment_ref` chỉ hữu ích khi trỏ tới đánh giá có thật; `excluded_fields` chỉ có tác dụng nếu client/server **thực sự ngăn nhận và chuyển các trường ấy**.

## 27. Theo dõi nguồn gốc dữ liệu (data lineage)

Một giá trị có thể đi theo nhiều bước:

```mermaid
flowchart LR
    A["Web form hoặc mobile"] --> B["API ingest"]
    B --> C["Database nghiệp vụ"]
    B --> D["Log / queue"]
    C --> E["ETL / warehouse"]
    E --> F["Feature store / AI"]
    E --> G["Báo cáo / export"]
    D --> H["Nhà cung cấp / webhook"]
    I["Data lineage và mục đích"] -.-> B
    I -.-> E
    I -.-> F
    I -.-> H
```

**Lineage** cho biết dữ liệu đến từ đâu, đi đâu và tạo ra đầu ra nào. Nó cần hỗ trợ:
- Điều tra khi một SDK thu trường ngoài dự kiến.
- Xác định bản sao sau khi người dùng yêu cầu xóa.
- Biết dữ liệu nguồn sai có ảnh hưởng điểm AI hoặc báo cáo nào.
- Thực hiện giới hạn mục đích trong warehouse.
- Đánh giá vendor và nơi lưu khác.
- Chứng minh việc khắc phục sự cố không chỉ ở bản ghi chính.

Không nên chỉ tạo một sơ đồ tĩnh rồi không cập nhật khi pipeline hoặc schema thay đổi.

## 28. Giới hạn dữ liệu trong log, analytics và nội dung tự do

### 28.1. Những điểm thu thứ cấp

Dữ liệu ban đầu từ form có thể được **thu lần hai** trong:
- Frontend error tracking.
- Server logs và APM.
- Session replay.
- Support ticket.
- Crash report.
- ETL error dump.
- Dead-letter queue.
- BI export và notebook.
- AI prompt, vector store hoặc output.

Cần đánh giá các điểm này **như các hoạt động xử lý có mục đích và retention riêng**, không mặc định “chỉ là log”.

### 28.2. Session replay đặc biệt dễ thu vượt phạm vi

Công cụ phát lại phiên có thể nhìn thấy thao tác nhập, màn hình, hành vi và dữ liệu nhạy cảm nếu không cấu hình che. Cần xác định **mục đích, phạm vi màn hình, masking, điều kiện xử lý và nhà cung cấp**, rồi kiểm thử thao tác thật bằng dữ liệu giả.

### 28.3. Không giữ nguyên file để debug nếu không cần

Khi một upload lỗi, việc sao chép file thô vào log hoặc kho hỗ trợ có thể phát sinh bản sao khó xóa. Ưu tiên mã lỗi, loại file, kích thước và tham chiếu bảo vệ hơn là nội dung đầy đủ.

## 29. Thu thập an toàn không đồng nghĩa thu thập phù hợp

Bảo vệ kỹ thuật tối thiểu có thể gồm:
- TLS cho truyền dữ liệu.
- Xác thực và phân quyền.
- CSRF protection cho các luồng phù hợp.
- Input validation và kiểm soát độ lớn request.
- Rate limiting, chống abuse và replay.
- Mã hóa dữ liệu khi lưu ở mức rủi ro cần.
- Quản lý token/secret, phân quyền log.
- Kiểm soát upload và chống mã độc.
- Kiểm toán truy cập và thay đổi cấu hình.

Tuy nhiên:
- **Mã hóa** không chứng minh dữ liệu cần thiết.
- **Đăng nhập thành công** không chứng minh mục đích dùng lại phù hợp.
- **Cấp quyền OS** không tự là consent cho mọi hoạt động.
- **API trả 200** không chứng minh mọi bản sao được giữ đúng hạn.
- **Bên nhận có chứng nhận bảo mật** không cho phép gửi dữ liệu ngoài mục đích.

**Privacy và security bổ sung nhau**: một hoạt động có thể bảo mật tốt nhưng vẫn thu thừa hoặc thiếu minh bạch.

## 30. Thu thập từ đối tác và dữ liệu của người thứ ba

### 30.1. Không nhận mọi trường từ đối tác chỉ vì họ gửi được

Một trường hợp server-to-server: nhà cung cấp dịch vụ liên kết chuyển danh sách người dùng và các thuộc tính chi tiết, trong khi mục đích của ứng dụng chỉ cần **xác nhận người dùng đủ điều kiện tham gia**.

Có thể thiết kế API chỉ nhận **trạng thái đủ điều kiện** và mã tham chiếu, thay vì toàn bộ hồ sơ dùng để đưa ra trạng thái đó, nếu đủ cho mục đích và điều kiện.

### 30.2. Phải kiểm tra nguồn và vai trò

- Ai quyết định mục đích và cách thu ban đầu?
- Bên gửi có thẩm quyền cung cấp dữ liệu trong phạm vi nào?
- Bên nhận được dùng cho mục đích gì?
- Cá nhân được thông tin/được lựa chọn theo điều kiện nào?
- Có dữ liệu của người khác, trẻ em hoặc dữ liệu nhạy cảm không?
- Cơ chế sửa và xóa khi nguồn phát hiện lỗi là gì?
- Dữ liệu có đi tới subprocessor hoặc khu vực khác không?

### 30.3. API integration là hoạt động mới, không phải phép “đồng bộ vô hại”

Việc dữ liệu tồn tại ở đối tác không có nghĩa doanh nghiệp được **kéo toàn bộ hồ sơ về hệ thống của mình**. Cần đánh giá tính cần thiết, mục đích, vai trò và vòng đời riêng.

## 31. Lưu giữ và xóa sau khi thu thập

### 31.1. Retention bắt đầu từ thiết kế điểm thu

Một event web/mobile/API cần có:
- Mục đích.
- Loại dữ liệu và mức nhận diện.
- Nơi lưu.
- Thời hạn hoặc tiêu chí hết nhu cầu.
- Cách xóa/giảm định danh.
- Quy tắc dành cho log, backup và nhà cung cấp (kiểm tra riêng).
- Chủ sở hữu và khả năng đối soát.

**Đừng thu trước rồi để bảng không có ngày hết hạn** chỉ vì chưa ai thiết kế retention.

### 31.2. Thời hạn khác nhau theo mục đích

Dữ liệu cần cho tài khoản, giao dịch, hỗ trợ, telemetry, phân tích và sự cố có thể có những tiêu chí lưu khác nhau theo luật và mục đích. Không nên lấy một số ngày tùy ý làm chuẩn chung cho mọi loại dữ liệu và quốc gia.

### 31.3. Xóa một nơi không chứng minh xóa toàn chuỗi

Khi xử lý yêu cầu xóa hợp lệ hoặc hết hạn, xem:
- Database nguồn và replica.
- Web/client cache hoặc local database mobile khi phù hợp.
- Warehouse, export và notebook.
- Log, queue, DLQ, backup.
- Dữ liệu dẫn xuất, feature store hoặc kết quả AI còn liên quan.
- Nhà cung cấp SDK và đối tác.

Tùy kiến trúc và điều kiện giữ hợp lệ, các kho có thể có quy trình và mốc xử lý riêng. Phải **phân biệt đã yêu cầu xóa, đã thực thi và đã kiểm chứng**.

### 31.4. Restore không được khôi phục xử lý không còn phù hợp

Một bản backup cũ có thể chứa dữ liệu hoặc trạng thái consent/hạn chế trước khi thay đổi. Quy trình phục hồi cần **tái áp dụng trạng thái quyền hiện hành và quy tắc retention** trước khi tiếp tục những hoạt động phụ thuộc.

## 32. Quyền của chủ thể dữ liệu liên quan điểm thu

Người dùng có thể muốn biết **dữ liệu nào đã được thu** hoặc yêu cầu thực hiện các quyền theo chế độ pháp lý áp dụng.

Một quy trình thực thi cần liên kết:
1. **Điểm thu**: web form, SDK, API đối tác, sensor hoặc log.
2. **Mục đích và điều kiện**: vì sao dữ liệu được nhận/xử lý.
3. **Nguồn và độ chính xác**: người dùng tự nhập hay hệ thống quan sát/suy luận.
4. **Nơi lưu/bên nhận**: database, vendor, warehouse, backup.
5. **Quyền cụ thể**: truy cập, chỉnh sửa, xóa, hạn chế, phản đối, rút đồng ý hoặc quyền khác khi có.
6. **Cơ chế thực thi**: ai phải sửa/dừng/xóa và chứng minh kết quả.
7. **Phản hồi**: thông tin đúng phạm vi, không tiết lộ dữ liệu của người khác.

### 32.1. Consent đã rút khác việc dữ liệu lập tức biến mất

Rút lại đồng ý cho hoạt động đang dựa trên đồng ý có thể yêu cầu **ngừng xử lý theo phạm vi**, nhưng xử lý dữ liệu đã thu, mục đích khác, nghĩa vụ giữ hoặc quyền xóa cần được đánh giá riêng. Không nên tự suy rằng rút consent nghĩa là mọi bản ghi trong mọi hệ thống đều phải biến mất ngay hoặc đều được tiếp tục giữ.

### 32.2. Dữ liệu suy luận cũng cần được kiểm kê

Một hệ thống có thể sinh “nguy cơ bỏ học” từ sự kiện web và mobile. Khi xem quyền chỉnh sửa hoặc hạn chế dữ liệu nguồn, cần đánh giá **điểm suy luận còn liên quan và được dùng để làm gì**, không chỉ sửa form hiển thị.

## 33. Trẻ em, dữ liệu nhạy cảm và quyết định tự động

### 33.1. Trẻ em cần cách thiết kế phù hợp

Đối với dịch vụ học tập có trẻ em:
- Không tự thu hành vi chi tiết chỉ vì SDK có sẵn.
- Thông tin thu thập cần dễ hiểu theo nhóm sử dụng.
- Xem điều kiện đại diện/đồng ý và quyền của chính trẻ theo luật áp dụng.
- Giới hạn mức công khai điểm, thứ hạng và nội dung cá nhân.
- Tránh khuyến khích chia sẻ thêm thông tin riêng tư để nhận điểm thưởng nếu không cần.
- Đánh giá việc bên thứ ba nhận dữ liệu của trẻ em.

Không có một ngưỡng tuổi hoặc cơ chế đại diện **chung cho mọi nước**; cần thẩm định cụ thể.

### 33.2. Thu thập dữ liệu có thể dẫn tới suy luận nhạy cảm

Tần suất học vào ban đêm, nội dung khóa, thời gian vắng mặt hoặc vị trí có thể tạo suy luận về **sức khỏe, hoàn cảnh gia đình hoặc thói quen**. Đừng chỉ xét “tên trường không nhạy cảm” mà bỏ qua **kết quả xử lý và khả năng liên kết**.

### 33.3. Quyết định có ảnh hưởng đáng kể

Nếu các event được dùng để **xếp hạng cơ hội, từ chối ưu đãi hoặc quyết định tương tự**, mục đích và tác động đã khác việc đo số lượt học. Có thể cần sàng lọc chuyên sâu các điều kiện về minh bạch, độ chính xác, đánh giá tác động và quyền cá nhân theo luật áp dụng.

## 34. Đánh giá tác động quyền riêng tư cho hoạt động thu thập

Một **PIA/DPIA hoặc đánh giá tương đương** có thể cần được cân nhắc hoặc bắt buộc trong các tình huống nhất định theo luật áp dụng, đặc biệt khi:
- Theo dõi hành vi/vị trí quy mô lớn.
- Thu dữ liệu trẻ em hoặc dữ liệu nhạy cảm.
- Kết hợp web/mobile/API để lập hồ sơ cá nhân.
- Thu dữ liệu từ nhiều nguồn mà người dùng khó dự đoán.
- Dùng AI/điểm dự đoán tạo hậu quả đáng kể.
- Dữ liệu ra nhiều vendor hoặc nhiều khu vực xử lý.
- Không rõ cách thực hiện quyền hoặc xóa dữ liệu dẫn xuất.
- Có khả năng thu tự động trước khi thông báo/điều kiện được đáp ứng.

### 34.1. Câu hỏi PIA trọng tâm

1. Mục đích có cụ thể và phù hợp không?
2. Có thể đạt kết quả mà **không thu dữ liệu cá nhân** không?
3. Kênh nào thực tế thu, kể cả SDK, log và queue?
4. Ai có dữ liệu, có người thứ ba/trẻ em không?
5. Dữ liệu nào không cần và có thể bỏ ngay từ nguồn?
6. Căn cứ/điều kiện, minh bạch và lựa chọn nào áp dụng?
7. Dữ liệu đi tới bên nhận và môi trường nào?
8. Khả năng bị theo dõi/suy luận/lộ/ra quyết định sai ra sao?
9. Kiểm soát nào đã được **kiểm chứng bằng test**, không chỉ dự định?
10. Rủi ro còn lại và quyết định triển khai do ai chịu trách nhiệm?

Không dùng một điểm rủi ro thấp tự tạo để bỏ qua nghĩa vụ pháp lý bắt buộc.

## 35. Kiểm thử thực tế trước khi phát hành

### 35.1. Web

- Dùng **tài khoản/dữ liệu giả** trong môi trường kiểm thử.
- Kiểm tra network request **ngay khi tải trang**, trước và sau thao tác lựa chọn.
- Quan sát script/tag, cookie, storage và endpoint bên thứ ba.
- Test form với trường ngoài schema và nội dung nhạy cảm giả lập.
- Kiểm tra URL, referrer, analytics và error reporting không mang thông tin không cần.
- Kiểm tra logout, đổi tài khoản và xóa local cache khi phù hợp.

### 35.2. Mobile

- Theo dõi SDK init, event tự động, request mạng và background behavior.
- Test quyền vị trí/camera/microphone được từ chối hoặc chỉ cấp mức hạn chế.
- Test offline queue và trạng thái lựa chọn thay đổi trước khi sync.
- Test đăng xuất, thiết bị dùng chung, push token và identifier rotation khi liên quan.
- Test phiên bản app cũ và nâng cấp SDK.
- Không dùng dữ liệu cá nhân thật trong log/screenshot kiểm thử nếu không cần.

### 35.3. API và backend

- Test schema allowlist, giới hạn trường/số lượng và nested object.
- Test actor không có quyền hoặc dữ liệu của người khác.
- Test request URL/header/body bị lỗi **không xuất hiện nguyên nội dung trong log**.
- Test webhook giả mạo, gửi trùng, quá hạn và replay.
- Test queue, DLQ, retry và các hệ thống downstream.
- Test trạng thái quyền thay đổi trong lúc job chờ.
- Test export/warehouse/AI không thu lại những trường ngoài mục đích.
- Kiểm tra các vendor, endpoint và bản sao thực tế.

### 35.4. Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Trang web mở khi chưa đáp ứng điều kiện cho analytics tùy chọn | Không khởi tạo/gửi luồng thuộc mục đích đó |
| Form đăng ký có trường `health_notes` không được phép | Không lưu/đẩy tiếp; xem log ingress có bị lộ không |
| Người dùng không cho vị trí mobile | Ứng dụng có đường thay thế nếu chức năng không cần vị trí bắt buộc |
| Ứng dụng offline rồi người dùng tắt analytics | Queue không tự gửi những event không còn được phép |
| API nhận `user_profile` ngoài schema | Từ chối hoặc xử lý chỉ theo schema đã phê duyệt; không log toàn bộ |
| Webhook gửi lại cùng event | Không tạo dữ liệu trùng ngoài nhu cầu |
| Đối tác thêm trường `device_id` | Change control/schema test phát hiện trước khi lưu/chia sẻ |
| API debug lỗi khi request có token | Token không xuất hiện trong log/response |
| Người dùng thực hiện quyền hạn chế | Pipeline liên quan không xử lý trái phạm vi trong thời gian hiệu lực |
| Tắt tính năng nhắc lịch | Dừng thu/gửi dữ liệu thuộc tính năng, xử lý dữ liệu đã có đúng chính sách |
| Khôi phục backup sau yêu cầu xóa | Không mở lại xử lý sai trạng thái quyền |
| Bản nâng cấp SDK gửi endpoint mới | Được phát hiện và đưa vào đánh giá trước rollout |

## 36. Giám sát sau phát hành và phát hiện drift

**Collection drift** xảy ra khi ứng dụng bắt đầu thu dữ liệu khác với schema, mục đích hoặc bên nhận đã duyệt.

Nguyên nhân thường gặp:
- Một nhà phát triển thêm thuộc tính event để debug.
- Tag manager bật script mới.
- SDK đổi phiên bản và thêm endpoint.
- API chuyển từ explicit fields sang `spread user object`.
- Crash monitoring bắt đầu chụp request body.
- Một vendor bật reuse/training.
- ETL export cả cột mới do thay schema.
- Mobile background job gửi event offline cũ.

### 36.1. Các chỉ số nên quan sát

| Chỉ số | Điều muốn nhận biết |
| --- | --- |
| Điểm thu chưa có owner/mục đích | Lỗ hổng quản trị |
| Số trường ngoài schema | Thu dữ liệu vượt thiết kế |
| Endpoint bên thứ ba chưa duyệt | Luồng chia sẻ mới |
| SDK/tag thay đổi mà chưa đánh giá | Nguy cơ scope creep |
| Event gửi trước điều kiện cần | Sai kiểm soát thời điểm thu |
| Log chứa mẫu dữ liệu nhạy cảm | Thu thứ cấp không kiểm soát |
| Số yêu cầu quyền không truy được dữ liệu nguồn | Thiếu data lineage |
| Độ trễ ngừng xử lý sau thay đổi quyền | Downstream dùng trạng thái cũ |
| Bản sao/queue quá retention | Hệ thống lưu giữ vượt nhu cầu |

Ưu tiên **thống kê tổng hợp và metadata kiểm thử**, không tạo thêm hồ sơ hành vi từng cá nhân chỉ để theo dõi chất lượng privacy.

### 36.2. Không coi giám sát là thay thế kiểm soát

Giám sát phát hiện sai lệch, còn **điểm kiểm soát trước khi thu** mới giúp ngăn dữ liệu không cần rời client hoặc đi tới bên thứ ba. Hai lớp cần phối hợp.

## 37. Tình huống thực hành 1: Form web đăng ký khóa học

### 37.1. Bối cảnh

Một website yêu cầu tên đầy đủ, email, ngày sinh, địa chỉ, số điện thoại và nghề nghiệp ngay khi người dùng muốn học thử một bài miễn phí. Đội sản phẩm nói “thu đầy đủ để khi mở chức năng mới không phải hỏi lại”.

### 37.2. Phân tích theo mục đích

| Trường | Có cần lúc học thử? | Hướng xử lý |
| --- | --- | --- |
| Mã phiên hoặc tài khoản tạm | Có thể đủ | Xem cách truy cập bài học và chống lạm dụng tối thiểu |
| Email | Tùy mô hình tài khoản | Chỉ hỏi khi cần lưu tiến độ/khôi phục |
| Họ tên đầy đủ | Không mặc định | Có thể dùng tên hiển thị hoặc bỏ |
| Ngày sinh chính xác | Chưa được chứng minh | Không thu để dành; nếu cần nhóm tuổi phải xác định cách ít dữ liệu hơn |
| Địa chỉ nhà | Không cho bài học thử | Không thu |
| Số điện thoại | Không cho bài học thử | Thu khi bật nhắc SMS, nếu đủ điều kiện |
| Nghề nghiệp | Không rõ mục đích | Không thu nếu không có nhiệm vụ cụ thể |

### 37.3. Thiết kế lại

- Chọn hành trình học thử **ít dữ liệu nhất**.
- Dùng progressive profiling cho chức năng sau này.
- Phân biệt tài khoản cần thiết với thu thập phục vụ marketing tùy chọn.
- Backend từ chối field ngoài hợp đồng và không log thừa.
- Kiểm tra script analytics có thu event/ID trước điều kiện liên quan không.
- Nêu rõ retention, quyền và cách xóa lịch sử thử học.

**Bài học:** Khả năng thu được dữ liệu không đồng nghĩa **nhu cầu thu ngay bây giờ**.

## 38. Tình huống thực hành 2: Ứng dụng mobile yêu cầu vị trí

### 38.1. Bối cảnh

Ứng dụng học ngôn ngữ muốn gợi ý sự kiện ngoại khóa gần người dùng. Ngay khi mở app, ứng dụng yêu cầu **vị trí chính xác luôn luôn**, lưu tọa độ mỗi vài phút và gửi sang SDK analytics.

### 38.2. Rủi ro

- Theo dõi hành vi địa lý ngoài nhu cầu tìm sự kiện.
- Quyền truy cập quá rộng và thu nền.
- Khả năng suy luận nhà ở và nơi nhạy cảm.
- Không rõ dữ liệu có tới vendor analytics hay không.
- Lưu lịch sử mà không có mục đích hoặc hạn dùng.
- Người dùng không thể khám phá ứng dụng nếu từ chối.

### 38.3. Phương án tốt hơn

1. Chỉ yêu cầu dữ liệu vị trí **khi người dùng chọn “Sự kiện gần tôi”**.
2. Ưu tiên khu vực thô hoặc thành phố nếu đủ để trả kết quả.
3. Cho nhập địa điểm thủ công.
4. Không bật tracking nền nếu không được chứng minh cần.
5. Không thêm vị trí vào event analytics tùy tiện.
6. Giới hạn retention, cache và truy cập.
7. Kiểm thử permission từ chối, chỉ cấp một lần hoặc mức gần đúng khi nền tảng hỗ trợ.

**Bài học:** Permission của OS là một lớp kiểm soát, nhưng **mức độ/tần suất thu và mục đích** vẫn do thiết kế sản phẩm quyết định.

## 39. Tình huống thực hành 3: API gửi quá nhiều dữ liệu sang CRM

### 39.1. Bối cảnh

Khi một học viên liên hệ hỗ trợ, backend gửi nguyên object `user` sang CRM: email, số điện thoại, tiến độ, điểm học tập, ghi chú sức khỏe tùy chọn và lịch sử thanh toán. Nhân viên chỉ cần mã case, thông tin liên hệ cần thiết và nội dung khiếu nại.

### 39.2. Những rủi ro cần ghi

- Vượt phạm vi mục đích hỗ trợ.
- Nhà cung cấp CRM và nhân viên có thể thấy dữ liệu không cần.
- Log, backup và AI tóm tắt ticket có thể sao chép thông tin thừa.
- Khó thực hiện xóa/hạn chế vì bản sao lan rộng.
- Thay schema `user` tự thêm trường mới vào CRM khi dùng spread object.

### 39.3. Kiểm soát

- Thiết kế **DTO riêng theo mục đích**, allowlist trường cần.
- Tách hồ sơ hỗ trợ khỏi nội dung nhạy cảm/thuộc mục đích khác.
- Bảo đảm actor và case scope đúng.
- Kiểm tra hợp đồng, vai trò, retention và việc dùng AI của vendor.
- Test schema change và payload thực tế.
- Xác định đường thực hiện quyền, đối soát xóa/giới hạn xử lý.
- Bảo vệ log trước khi gửi đến monitoring ngoài.

**Bài học:** Chia sẻ toàn bộ object vì tiện kỹ thuật tạo **kho dữ liệu thứ cấp** khó kiểm soát.

## 40. Tình huống thực hành 4: Thu event offline rồi đổi lựa chọn

### 40.1. Bối cảnh

Mobile app ghi sự kiện học tập để phân tích khi không có mạng. Người dùng tắt phân tích tùy chọn trong lúc offline, rồi kết nối lại sau hai ngày. Queue vẫn chứa hàng trăm event cũ.

### 40.2. Câu hỏi xử lý

- Event thuộc **mục đích** nào?
- Điều kiện xử lý tương ứng yêu cầu gì khi thu và khi gửi?
- Queue có lưu dữ liệu cá nhân/ID liên kết không?
- Thao tác rút lựa chọn có được **ưu tiên đồng bộ** không?
- Consumer có kiểm tra trạng thái mới ở thời điểm gửi không?
- Dữ liệu đã gửi trước đó còn ở bên nhận và được xử lý thế nào?

### 40.3. Thiết kế có kiểm soát

Tách queue theo mục đích, giảm payload, đánh dấu/kiểm tra trạng thái đáng tin và không gửi lại event thuộc hoạt động không còn được phép. Kiểm thử các trường hợp **thay đổi lựa chọn, thời gian máy sai, retry, gửi trùng và đổi tài khoản**.

**Bài học:** **Thời điểm thu, thời điểm lưu cục bộ và thời điểm truyền** có thể khác nhau; không dùng một trạng thái cũ làm quyền xử lý vô hạn.

## 41. Tình huống thực hành 5: Webhook từ đối tác chứa hồ sơ trẻ em

### 41.1. Bối cảnh

Một đối tác chương trình học bổng gửi webhook xác nhận học viên đủ điều kiện. Thay vì chỉ gửi `eligible=true/false`, đối tác gửi **bảng điểm đầy đủ, địa chỉ, thông tin gia đình và ghi chú sức khỏe**.

### 41.2. Phân tích

- Tổ chức có cần mọi trường để xử lý **quyền lợi học bổng** không?
- Đối tác có cơ sở/điều kiện phù hợp để chia sẻ?
- Hệ thống nhận có cho phép unknown/nested fields tùy ý không?
- Dữ liệu có vào log, DLQ, data lake hoặc dashboard không?
- Trẻ em/người đại diện có quyền và thông tin phù hợp theo luật không?
- Cách xử lý dữ liệu thừa đã nhận và bản sao phát sinh?
- Có đầu ra quyết định tự động gây tác động không?

### 41.3. Hướng khắc phục

- Đàm phán lại **hợp đồng dữ liệu** chỉ nhận trường cần.
- Áp dụng schema allowlist, bảo vệ webhook, không log nguyên payload.
- Giảm số bên được truy cập và retention.
- Xử lý dữ liệu đã nhận ngoài phạm vi theo đánh giá, không lặng lẽ giữ lại.
- Kiểm thử bên gửi tuân thủ schema ở mọi bản phát hành.
- Sàng lọc PIA/DPIA khi có tác động đáng kể.

**Bài học:** API nhận dữ liệu **không chủ động yêu cầu** vẫn có thể làm tổ chức trở thành nơi xử lý dữ liệu cá nhân ngoài nhu cầu ban đầu.

## 42. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm minh họa |
| --- | --- |
| **Product owner** | Xác định mục đích, luồng người dùng, tính cần thiết và phương án ít dữ liệu |
| **Frontend/web developer** | Form tối thiểu, script/tag gating, storage và kiểm tra request |
| **Mobile developer** | Permission đúng lúc, SDK init, background/offline, cache và token |
| **Backend/API developer** | Schema, authz, purpose binding, log và event handling |
| **Data engineer** | Queue, warehouse, lineage, retention, bản sao và đồng bộ quyền |
| **Privacy/legal** | Thẩm định mục đích, căn cứ/điều kiện, minh bạch, quyền, bên nhận |
| **DPO khi có** | Tư vấn/giám sát rủi ro, PIA/DPIA và quản trị tuân thủ theo chức năng |
| **Security** | Bảo mật API, SDK, lưu trữ, truy cập và phản ứng sự cố |
| **Vendor management** | Vai trò nhà cung cấp, hợp đồng, subprocessor và exit |
| **SRE/observability** | Log, tracing, cache, secret, backup và kiểm soát lỗi |
| **Support/rights team** | Tiếp nhận yêu cầu cá nhân và đối soát thực thi trên các nguồn |

Không thể chỉ giao privacy cho legal rồi để kỹ thuật tự quyết các sự kiện được thu: **quyền riêng tư phải được thể hiện ở schema, client, API và vòng đời dữ liệu**.

## 43. Checklist trước khi mở điểm thu web/mobile/API

- [ ] Mục đích thu cụ thể, được đánh giá và có owner.
- [ ] Đã xem có thể **không thu** hoặc thay bằng dữ liệu tổng hợp không.
- [ ] Đã xác định **mức độ chi tiết và thời điểm thu** phù hợp.
- [ ] Có danh mục các trường và giới hạn số lượng/định dạng.
- [ ] Dữ liệu người thứ ba, trẻ em hoặc nhạy cảm đã được sàng lọc.
- [ ] Đã đánh giá căn cứ/điều kiện xử lý và minh bạch theo luật áp dụng.
- [ ] Trên web, form không yêu cầu trường phụ trợ ngay khi đăng ký.
- [ ] Cookies, tag, analytics và pixels có mục đích/bên nhận rõ.
- [ ] JavaScript/SDK không tự thu trước khi điều kiện của mục đích liên quan được đáp ứng.
- [ ] Trên mobile, quyền thiết bị được yêu cầu **đúng lúc và đúng mức**.
- [ ] Đã xét background collection và giải pháp không cần permission khi phù hợp.
- [ ] Mã thiết bị, push token và ID phiên có nhu cầu và thời hạn rõ.
- [ ] Offline queue có quy tắc khi quyền/lựa chọn thay đổi.
- [ ] API contract dùng schema allowlist, tránh nhận `user_profile` tràn lan.
- [ ] Endpoint được xác thực, phân quyền và có kiểm tra actor–resource.
- [ ] Không đưa PII/secret vào URL, log, query string hoặc error response không cần.
- [ ] Webhook xác minh nguồn, payload, idempotency và điều kiện xử lý.
- [ ] Không tin `purpose` hoặc `consent` do client tự khai là nguồn thẩm quyền duy nhất.
- [ ] Vendor/subprocessor, nơi xử lý và sử dụng lại dữ liệu đã được xem xét.
- [ ] Có data map cho API, log, queue, warehouse, AI và bản sao.
- [ ] Các dữ liệu dẫn xuất và hoạt động profiling được đánh giá riêng.
- [ ] Retention/xóa/backup/restore được thiết kế ngay từ bước thu.
- [ ] Quyền chủ thể có thể truy vết tới nguồn thu và từng nơi lưu/bên nhận.
- [ ] Các bản nâng cấp SDK, tag, schema và API đều có change control.
- [ ] Đã kiểm thử cả trường hợp từ chối permission, rút lựa chọn, offline và lỗi mạng.
- [ ] Test không tạo hoặc lưu dữ liệu nhạy cảm thật ngoài nhu cầu.
- [ ] Có giám sát collection drift và owner xử lý khi phát hiện bất thường.
- [ ] Đã sàng lọc PIA/DPIA hoặc đánh giá tương đương khi phù hợp.
- [ ] Các luồng không đủ điều kiện vẫn ở trạng thái an toàn; không “thu tạm”.
- [ ] Có thể chứng minh **điểm thu đang vận hành đúng thiết kế**, không chỉ sơ đồ trên giấy.

## 44. Những hiểu nhầm thường gặp

**“Không có form thì không thu dữ liệu.”** Sai. Browser, mobile SDK, network logs và API có thể ghi dữ liệu tự động.

**“IP hoặc device ID không phải tên nên chắc chắn không phải dữ liệu cá nhân.”** Chưa chắc. Khả năng liên kết hoặc nhận diện cần được đánh giá.

**“Người dùng bấm Allow vị trí nghĩa là được theo dõi mọi lúc.”** Không đúng. Quyền OS không tự hợp thức hóa mọi mục đích, độ chính xác và thời hạn.

**“Một cookie luôn cần cùng một cách xử lý ở mọi nước.”** Không có quy tắc phổ quát như vậy; cần xem công nghệ, mục đích và pháp luật áp dụng.

**“Có consent chung thì mọi SDK được chạy.”** Không đúng. Cần mục đích, phạm vi và điều kiện cụ thể; không ép mọi xử lý vào một căn cứ.

**“HTTPS khiến dữ liệu trong URL không thể lộ.”** Không đúng. URL có thể vào history, log, monitoring và những nơi khác tùy luồng.

**“Backend từ chối trường thừa nghĩa là dữ liệu chưa từng được gửi.”** Không đúng. Bytes đã tới ingress; cần giảm tại client và kiểm soát log.

**“Một API xác thực thành công thì có thể nhận tất cả trường.”** Không đúng. Authentication khác authorization, mục đích và minimization.

**“SDK analytics chỉ thu số liệu trên dashboard.”** Không thể suy từ dashboard; phải quan sát request thực tế.

**“Mobile offline nên chưa có hoạt động thu.”** Không đúng. Dữ liệu có thể đã được ghi ở local store hoặc queue.

**“Một ID ngẫu nhiên không thể dùng để theo dõi.”** Không đúng nếu ID ổn định và liên kết nhiều sự kiện.

**“Đã có data map một lần là đủ.”** Không đúng. Schema, SDK và vendor thay đổi làm bản đồ cũ thiếu.

**“Log chỉ để debug nên không cần retention và quyền.”** Không đúng. Log có thể chứa dữ liệu cá nhân và có mục đích, rủi ro riêng.

**“Dữ liệu đã thu để hiển thị bài học thì tự dùng được huấn luyện AI.”** Không mặc định. Phải đánh giá mục đích và điều kiện sử dụng tiếp.

**“Rút consent phải tự xóa ngay mọi dữ liệu bất kể mục đích.”** Không thể kết luận chung. Phải tách phạm vi ngừng xử lý, quyền xóa và nghĩa vụ giữ.

**“Một webhook có chữ ký hợp lệ thì dữ liệu bên gửi chắc chắn được chia sẻ hợp pháp.”** Không đúng. Chữ ký bảo vệ kỹ thuật, không tạo căn cứ chia sẻ.

**“Đã gửi lệnh xóa tới vendor nghĩa là vendor đã xóa.”** Không đúng. Cần đối soát và bằng chứng theo phạm vi.

**“Ẩn dữ liệu trên UI nghĩa là backend không thu.”** Không đúng. Request, log và warehouse vẫn có thể chứa giá trị.

**“Quyền của người dùng chỉ cần hỗ trợ trên database chính.”** Không đúng khi dữ liệu đã sang cache, export, vendor hoặc AI.

**“Privacy by Design làm giảm chức năng sản phẩm.”** Không nhất thiết. Thu đúng lúc, chia mục đích và lựa chọn ít dữ liệu thường vẫn đạt nhiệm vụ mà giảm rủi ro.

## 45. Câu hỏi tự kiểm tra

1. Nêu ba kênh thu chính và hai điểm thu **không thông qua form** trên mỗi kênh.
2. Phân biệt dữ liệu người dùng nhập, dữ liệu quan sát và dữ liệu nhận từ đối tác.
3. Vì sao một ID bút danh ổn định vẫn có thể là dữ liệu cá nhân?
4. Một form học thử cần địa chỉ nhà để làm gì? Nếu chưa có nhu cầu, nên thiết kế ra sao?
5. Web server có thể ghi những thông tin gì khi chỉ tải trang?
6. Vì sao không nên gửi email/ghi chú sức khỏe trong URL query?
7. Cookie, local storage và IndexedDB khác nhau thế nào về cơ chế lưu/truyền?
8. Tại sao một tag manager có thể làm phát sinh rủi ro từ vendor ngoài dự kiến?
9. Việc OS cấp quyền camera hoặc vị trí có tự cho phép huấn luyện AI từ dữ liệu đó không?
10. Một app cần vị trí để tìm sự kiện gần nhất. Nêu ba cách giảm mức thu.
11. Vì sao push token không nên dùng làm tracking ID chung?
12. Một SDK tự gửi event khi app khởi động. Nút tắt analytics ở màn hình Settings đã đủ chưa?
13. Khi offline queue chứa event trước lúc rút consent, cần xem điều kiện nào ở thời điểm đồng bộ?
14. API contract nên xử lý những trường ngoài schema thế nào?
15. Tại sao backend từ chối request thừa vẫn chưa đủ bảo vệ dữ liệu ở ingress?
16. So sánh xác thực API với đánh giá mục đích và quyền xử lý.
17. Webhook có chữ ký hợp lệ có nghĩa dữ liệu chia sẻ hợp pháp không?
18. Vì sao DLQ/retry log có thể trở thành kho lưu dữ liệu cá nhân ngoài mục đích?
19. Một tài khoản dùng chung thiết bị có thể gây lỗi gì khi ghép browser/mobile ID?
20. Sự cho phép thu tiến độ để hỗ trợ học tập có tự cho phép xếp hạng học bổng không?
21. Nêu những nơi khác ngoài database chính cần xem khi thực hiện xóa dữ liệu.
22. Vì sao session replay cần đánh giá riêng?
23. Một nhân viên bật debug và log nguyên request body. Rủi ro là gì?
24. Nêu các trigger khiến cần đánh giá lại SDK và API.
25. Khi nào nên sàng lọc PIA/DPIA cho một tính năng thu mới?
26. Làm thế nào kiểm thử web/mobile/API bằng dữ liệu giả mà vẫn phát hiện được việc thu ngoài dự kiến?
27. Một đối tác gửi dữ liệu sức khỏe của trẻ qua webhook dù chỉ cần trạng thái đủ điều kiện. Nên làm gì?
28. Một event analytics không chứa email nhưng có IP và lesson_ref. Có thể kết luận đã ẩn danh không?
29. Vì sao kiểm thử quyền rút lựa chọn phải bao gồm cả queue và vendor?
30. Những bằng chứng nào giúp chứng minh điểm thu đang chạy đúng phạm vi?

**Gợi ý trả lời:**

1. Web: cookie, script, access log; mobile: SDK, sensor, local queue; API: header/log, webhook, tracing.
2. Một nguồn do người gửi trực tiếp, một nguồn từ quan sát tương tác, nguồn khác do tổ chức/bên ngoài cung cấp.
3. Có thể nối chuỗi sự kiện hoặc liên kết về một người.
4. Không thu nếu chưa cần; hỏi đúng thời điểm và mục đích khi phát sinh chức năng thật.
5. IP, thời điểm, URL, user agent, cookie, metadata mạng tùy cấu hình.
6. URL có thể lưu trong browser history, log, referrer hoặc công cụ monitoring.
7. Cookie có thể tự gửi theo request phù hợp; local storage/IndexedDB lưu phía client và chỉ gửi khi mã thực hiện.
8. Có thể thêm script nhận dữ liệu ngoài quy trình đánh giá và gửi trực tiếp từ browser.
9. Không; quyền OS là điều kiện kỹ thuật, còn mục đích và pháp luật phải được xét riêng.
10. Hỏi khi người dùng chọn chức năng, dùng vị trí thô, cho nhập thủ công, tránh tracking nền.
11. Token có thể liên kết thiết bị; dùng lại ngoài mục đích làm tăng khả năng theo dõi.
12. Chưa, nếu SDK đã gửi trước khi người dùng mở cài đặt.
13. Mục đích, căn cứ/điều kiện và trạng thái quyền/lựa chọn có hiệu lực ở bước xử lý liên quan.
14. Dùng allowlist, từ chối hoặc chỉ xử lý schema được duyệt với quy tắc rõ, không spread object.
15. Proxy, gateway và log có thể đã thấy dữ liệu trước khi application từ chối.
16. Authentication biết ai gọi; authorization/mục đích/điều kiện quyết định được xử lý gì và vì sao.
17. Không; còn vai trò, mục đích, quyền gửi, điều kiện và retention.
18. Giữ nguyên payload lỗi, có thể tồn tại lâu và nhiều người truy cập.
19. Gán nhầm dữ liệu/người dùng, suy luận sai và tiết lộ cache tài khoản cũ.
20. Không mặc định; đó là mục đích và hậu quả khác.
21. Replica, cache, queue, warehouse, export, log, backup, AI/vectors, vendor.
22. Có thể thu màn hình và nội dung nhập nhạy cảm ngoài nhu cầu debug.
23. Lộ mật khẩu, token, PII; tạo bản sao ở monitoring/đối tác và kéo dài retention.
24. New field, endpoint, SDK version, bên nhận, mục đích, retention hoặc logging thay đổi.
25. Khi có theo dõi lớn, trẻ em, nhạy cảm, AI, liên kết nhiều nguồn hoặc rủi ro đáng kể; căn cứ bắt buộc tùy luật.
26. Quan sát network, SDK init, request/log/schema và trạng thái từ chối/offline ở môi trường kiểm thử.
27. Thương lượng hợp đồng schema, chặn/log tối thiểu, xử lý phần đã nhận và kiểm tra điều kiện chia sẻ.
28. Không; khả năng liên kết với tài khoản hoặc suy luận cá nhân còn cần đánh giá.
29. Dữ liệu có thể được chuyển bất đồng bộ hoặc vendor vẫn dùng bản sao.
30. Schema và mục đích được duyệt, traffic thực, runtime config, log giảm dữ liệu, kết quả kiểm thử và đối soát vendor.

## 46. Ghi nhớ

- **Thu thập qua web, mobile và API có cả phần chủ động lẫn tự động.** Form không phải nguồn duy nhất; SDK, cookies, permissions, log, queue và webhooks đều cần kiểm kê.
- **Mục đích và tính cần thiết phải dẫn dắt thiết kế điểm thu.** Không thu “để dành”, không chuyển nguyên object khi chỉ cần vài trường.
- **Quyền hệ điều hành, đăng nhập API và mã hóa không tự chứng minh điều kiện privacy.** Tính hợp lệ phụ thuộc hoạt động, dữ liệu, chủ thể và pháp luật áp dụng.
- **Client và server đều phải được kiểm soát.** Gating trước khi SDK chạy, schema allowlist ở ingress, purpose binding và kiểm tra quyền ở chặng downstream.
- **Dữ liệu chỉ rời client một lần nhưng có thể tạo rất nhiều bản sao.** Log, monitoring, warehouse, AI, backup và vendor phải có mục đích, retention và cơ chế xử lý quyền.
- **Quyền riêng tư thay đổi theo thời gian.** Offline sync, queue, SDK và job không nên tiếp tục xử lý sai trạng thái hiện hành.
- **Privacy by Design** cần kiểm thử luồng thực tế và giám sát drift, không chỉ dựa vào văn bản chính sách hoặc cấu hình dự định.

Câu hỏi kết thúc: **“Nếu một người hỏi hôm nay ứng dụng đã thu gì về họ qua trình duyệt, điện thoại và API, chúng ta có thể chỉ ra đầy đủ mục đích, nguồn, bên nhận, thời hạn, những dữ liệu không cần đã được chặn và cách thực hiện quyền trên từng bản sao hay không?”**
